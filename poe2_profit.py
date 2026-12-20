"""
Craft for profit (no GUI): which crafts pay right now.

Ideas come from a built-in starter list (data/PoE2_profit_ideas.json, crafts players keep buying, per item type)
and from builds or guide stats the player pastes. The app never scans the trade site on its own: prices are
checked only when the player clicks, a few ideas at a time.

Pricing rule (cautious on purpose, so nobody is baited into a craft that doesn't sell):
- Search instant-buyout rares of the same base with at least the crafted stats at the tiers the planner aims for
  (each at its lowest accepted tier's lowest roll). Everything else on the listing is left open: a crafted item's
  other mods are random too.
- One price per seller, cheapest first; the price is the average of the TOP cheapest sellers. The cheapest
  listings are the ones closest to what a craft makes (the stats plus filler); dearer ones usually carry extra
  good stats.
- At least MIN_SELLERS sellers: "solid". Fewer, with 3+ stats: one stat is dropped (a "count" group) and the price
  is labelled "rough". Still too few: "thin" (no recommendation; shown only when the player asks for uncertain
  ones). No match at all never means "valuable".
- A craft is "worth it" only when the price is solid or rough and it beats the average crafting cost by MARGIN
  (the crafting odds are estimates).
"""
import json
import os
import re
import urllib.parse
import urllib.request

import poe2_trade as TR

IDEAS_FILE = "PoE2_profit_ideas.json"
MIN_SELLERS = 4        # different sellers needed before a price counts as solid
TOP = 3                # the price is the average of this many cheapest sellers
MARGIN = 0.30          # sells for at least 30% over the average crafting cost
LISTINGS = 10          # listings fetched per price check, cheapest first: one fetch request (the site's
                       # fetch limit is tight; 20 = two fetches each got the owner paused on 2026-12-19)
UA = "PoE2Roller/{ver} (+https://github.com/Tooshort14/PoE2Roller)"
# Item types where the base only changes the implicit: price the finished item and the white base across every
# base of the type (the trade site's category filter, ids from api/trade2/data/filters, checked 2026-12-19).
ANY_BASE = {"Rings": "accessory.ring", "Amulets": "accessory.amulet", "Belts": "accessory.belt",
            "Wands": "weapon.wand", "Staves": "weapon.staff", "Sceptres": "weapon.sceptre",
            "Foci": "armour.focus", "Quivers": "armour.quiver"}


def any_base(query, cls):
    """The query for any base of the item type instead of one base (only for ANY_BASE types)."""
    cat = ANY_BASE.get(cls)
    if cat:
        query["query"].pop("type", None)
        tf = query["query"].setdefault("filters", {}).setdefault("type_filters", {"filters": {}})
        tf.setdefault("filters", {})["category"] = {"option": cat}
    return query


def base_query(cls, base, ilvl):
    """The white base search: that base, or any base of an ANY_BASE item type."""
    return any_base(TR.base_query(base, ilvl), cls)


def craftable_bases(modpool, cls, fams):
    """Bases (not Runeforged) that can roll every stat, highest level first."""
    targets = [_T(f, d) for f, d in fams]
    out = []
    for b in sorted(modpool.variants(cls), key=lambda b: -modpool.level(cls, b)):
        if "Runeforged" in (modpool.group(cls, b) or "") or b.startswith(("Runeforged ", "Runemastered ")):
            continue
        ids = {m[1] for t in ("prefix", "suffix") for m in modpool.data[cls][b][t]}
        if all({r["Mod ID"] for r in t.family.rows(t.tiers)} & ids for t in targets):
            out.append(b)
    return out


# ---------------------------------------------------------------------------------------------------- ideas
def load_ideas(path):
    """The built-in starter list: [{"id", "cls", "name", "stats": [{"affix", "family", "depth"}], "note"}]."""
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return []
    out = []
    for it in data.get("ideas", []):
        if it.get("cls") and it.get("stats"):
            it = dict(it)
            it.setdefault("source", "starter")
            out.append(it)
    return out


def idea_key(idea):
    """Two ideas with the same item type and stats are the same craft."""
    return (idea["cls"], tuple(sorted((s["affix"], s["family"]) for s in idea["stats"])))


def families(idea, affixes):
    """[(Family, depth)] of an idea, or None when a stat isn't in this game version's data."""
    out = []
    for s in idea["stats"]:
        fam = affixes.family(idea["cls"], s["affix"], s["family"])
        if fam is None:
            return None
        out.append((fam, int(s.get("depth", 2))))
    return out


class _T:
    """A target for ModPool.best_variant: a family and its accepted tiers."""
    def __init__(self, fam, depth):
        self.family = fam
        names = fam.tier_names()
        self.tiers = tuple(names[:max(1, depth)])


def pick_base(modpool, cls, fams, wanted=""):
    """The base to craft on: the idea's own base when it can roll every stat, else the highest-level base that can."""
    ok = craftable_bases(modpool, cls, fams)
    if wanted and wanted in ok:
        return wanted
    return ok[0] if ok else modpool.best_variant(cls, [_T(f, d) for f, d in fams], "")


def label(idea, affixes):
    """'+# to maximum Life, +#% to Fire Resistance ...' for the list."""
    fams = families(idea, affixes) or []
    return ", ".join(short(f.label()) for f, _d in fams) or idea.get("name", "?")


def short(text):
    """A stat's label without its numbers' placeholders: '+# to maximum Life' -> 'maximum Life'."""
    t = re.sub(r"^[+#%\s]*(to\s+)?", "", text)
    t = re.sub(r"\s*/\s*", " / ", t)
    t = t.replace("#% ", "").replace("# ", "").replace("+#% ", "").replace("+# ", "")
    return t[:1].upper() + t[1:]


def depth_text(depth):
    return {1: "T1", 2: "T1-T2", 3: "T1-T3"}.get(depth, f"T1-T{depth}")


# ---------------------------------------------------------------------------------------------------- pricing
def target_lines(fams):
    """Each stat at its lowest accepted tier's lowest roll, as trade lines ([[line, ...], ...])."""
    out = []
    for fam, depth in fams:
        names = fam.tier_names()
        rows = fam.tiers.get(names[min(len(names), max(1, depth)) - 1]) or fam.tiers.get("T1") or []
        if not rows:
            return None
        out.append(TR.tier_line(rows[0]["Mod"]))
    return out


def sellers(listings):
    """[(chaos, seller, ...)] -> one price per seller, cheapest first."""
    seen, out = set(), []
    for l in sorted((l for l in listings if l[0] is not None), key=lambda l: l[0]):
        chaos, who = l[0], l[1]
        key = (who or "").lower() or f"?{len(out)}"
        if key in seen:
            continue
        seen.add(key)
        out.append((chaos, who))
    return out


def cheapest_base(listings, ok_bases):
    """(base type, chaos) of the cheapest white listing on a base that can roll the stats, or (None, None)."""
    for l in sorted((l for l in listings if l[0] is not None), key=lambda l: l[0]):
        if len(l) > 2 and l[2] in ok_bases:
            return l[2], l[0]
    return None, None


def price_from(listings):
    """{"n": sellers, "price": average of the TOP cheapest sellers (chaos), "low", "high"} or None."""
    s = sellers(listings)
    if not s:
        return None
    top = [c for c, _w in s[:TOP]]
    return {"n": len(s), "price": sum(top) / len(top), "low": top[0], "high": top[-1]}


def price_idea(cls, base, ilvl, fams, index, ask, local):
    """The selling price of a craft. ask(query) -> (total, [(chaos, seller)]). Returns
    {"confidence": "solid" | "rough" | "thin" | "none" | "unpriceable", "price" (chaos or None), "sellers",
     "total", "need", "of", "skipped"}."""
    lines = target_lines(fams)
    if not lines:
        return {"confidence": "unpriceable", "price": None, "sellers": 0, "total": 0, "need": 0, "of": 0,
                "skipped": []}
    n = len(lines)
    q, used, skipped = TR.finished_query(cls, base, ilvl, lines, n, index, local)
    any_base(q, cls)
    if not used or len(used) < n:
        return {"confidence": "unpriceable", "price": None, "sellers": 0, "total": 0, "need": n, "of": n,
                "skipped": skipped}
    q["sort"] = {"price": "asc"}
    total, ls = ask(q)
    p = price_from(ls)
    res = {"price": p["price"] if p else None, "sellers": p["n"] if p else 0, "total": total, "need": n, "of": n,
           "skipped": skipped, "low": p and p["low"], "high": p and p["high"]}
    if p and p["n"] >= MIN_SELLERS:
        res["confidence"] = "solid"
        return res
    if n >= 3:
        q2, used2, _sk = TR.finished_query(cls, base, ilvl, lines, n - 1, index, local)
        any_base(q2, cls)
        if used2:
            q2["sort"] = {"price": "asc"}
            total2, ls2 = ask(q2)
            p2 = price_from(ls2)
            if p2 and p2["n"] >= MIN_SELLERS:
                return {"confidence": "rough", "price": p2["price"], "sellers": p2["n"], "total": total2,
                        "need": n - 1, "of": n, "skipped": skipped, "low": p2["low"], "high": p2["high"]}
    res["confidence"] = "thin" if p else "none"
    return res


def verdict(cost, price, confidence, margin=MARGIN):
    """'worth' | 'close' | 'loss' | 'unsure' for a craft costing `cost` that sells for `price` (same unit)."""
    if confidence not in ("solid", "rough") or price is None or not cost or cost == float("inf"):
        return "unsure"
    if price >= cost * (1 + margin):
        return "worth"
    if price >= cost:
        return "close"
    return "loss"


# ---------------------------------------------------------------------------------------------------- builds
BUILD_HOSTS = {
    "pobb.in": "https://pobb.in/{id}/raw",
    "poe2db.tw": "https://poe2db.tw/pob/{id}/raw",
    "pastebin.com": "https://pastebin.com/raw/{id}",
}


def build_url(text):
    """(raw URL to fetch, None) for a supported build link, (None, reason) for one we may not read, or
    (None, None) when the text isn't a link (then it is a PoB code or stat lines)."""
    t = (text or "").strip()
    m = re.match(r"^(?:https?://)?(?:www\.)?([a-z0-9.-]+)/(.+)$", t, re.I)
    if not m or " " in t or "\n" in t:
        return None, None
    host, path = m.group(1).lower(), m.group(2).strip("/")
    if host.endswith("poe.ninja"):
        return None, ("poe.ninja doesn't let apps read its builds. Open the build on poe.ninja, use its "
                      "Path of Building export (copy the code), and paste that code here.")
    for h, fmt in BUILD_HOSTS.items():
        if host == h or host.endswith("." + h):
            parts = [x for x in path.split("/") if x and x not in ("raw", "pob", "u")]
            bid = re.sub(r"[^A-Za-z0-9_-]", "", parts[-1]) if parts else ""
            if not bid:
                return None, "That link has no build id in it."
            return fmt.format(id=bid), None
    return None, f"Links from {host} aren't supported: paste a pobb.in, poe2db or pastebin link, or the code."


def fetch_build(url, version, opener=None, timeout=15):
    """The PoB export code behind a raw build link (one request, made when the player clicks)."""
    req = urllib.request.Request(url, headers={"User-Agent": UA.format(ver=version)})
    with (opener or urllib.request.urlopen)(req, timeout=timeout) as r:
        return r.read().decode("utf-8", errors="replace").strip()


def class_of_base(modpool, base):
    for cls, bases in modpool.data.items():
        if base in bases:
            return cls
    return None


def pob_item(text):
    """(rarity, name, base, [explicit mod lines]) of one PoB item."""
    lines = [l.strip() for l in (text or "").splitlines() if l.strip()]
    rarity = ""
    if lines and lines[0].lower().startswith("rarity:"):
        rarity = lines[0].split(":", 1)[1].strip().lower()
        lines = lines[1:]
    name = lines[0] if lines else ""
    base = lines[1] if len(lines) > 1 and rarity in ("rare", "unique") else name
    mods, implicits, after = [], 0, False
    for l in lines:
        if l.lower().startswith("implicits:"):
            try:
                implicits = int(l.split(":", 1)[1])
            except ValueError:
                implicits = 0
            after = True
            continue
        if not after:
            continue
        if implicits > 0:
            implicits -= 1
            continue
        l = re.sub(r"^(\{[^}]*\})+", "", l).strip()
        if l and l != "--------" and not re.match(r"^(Corrupted|Mirrored|Sanctified|Unidentified)$", l, re.I):
            mods.append(l)
    return rarity, name, base, mods


def tier_of(fam, line):
    """The tier ('T1'...) a mod line rolls in, by its first number, or None."""
    nums = [float(x) for x in re.findall(r"-?\d+(?:\.\d+)?", line)]
    if not nums:
        return None
    v = nums[0]
    for t in fam.tier_names():
        for r in fam.tiers.get(t, []):
            rng = re.findall(r"\((-?[\d.]+)-(-?[\d.]+)\)", r["Mod"])
            if rng:
                lo, hi = float(rng[0][0]), float(rng[0][1])
                if min(lo, hi) - 0.01 <= v <= max(lo, hi) + 0.01:
                    return t
            else:
                fixed = re.findall(r"-?\d+(?:\.\d+)?", r["Mod"])
                if fixed and abs(float(fixed[0]) - v) < 0.01:
                    return t
    return None


def ideas_from_build(code, affixes, modpool, source="build", max_stats=4):
    """Craft ideas from a Path of Building export code: one per rare item the build wears, with up to max_stats of
    its stats that orbs can craft (its best-tier ones first). Uniques and unknown bases are skipped."""
    import poe2_build as BD
    b = BD.Build(code)
    out = []
    for slot, text in b.slots.items():
        rarity, name, base, mods = pob_item(text)
        if rarity != "rare":
            continue
        cls = class_of_base(modpool, base)
        if not cls:
            continue
        ids = {m[1] for t in ("prefix", "suffix") for m in modpool.data[cls][base][t]}
        fams = [f for f in affixes.families_from_text(cls, "\n".join(mods), ids=ids)
                if not (f.essence or f.desecrated or f.bloodforged) and f.affix in ("Prefix", "Suffix")]
        if not fams:
            continue
        ranked = []
        for f in fams:
            tmpls = set().union(*[set(x) for x in f.template_sets(f.tier_names()) if x])
            line = next((m for m in mods if _tmpl(m) in tmpls), "")
            t = tier_of(f, line) if line else None
            rank = int(t[1:]) if t else 9
            ranked.append((rank, f))
        ranked.sort(key=lambda x: x[0])
        stats = [{"affix": f.affix, "family": f.family, "depth": max(2, min(3, r))} for r, f in ranked[:max_stats]]
        out.append({"id": f"{source}:{slot}", "cls": cls, "base": base, "name": f"{slot}: {name}",
                    "stats": stats, "note": f"From a build you pasted ({slot}, {base}).", "source": source})
    return out


def _tmpl(line):
    import poe2_affixes as AX
    return AX.template(line)


def base_from_text(text):
    """The base type of a copied item (the line after the name for rares, the name line otherwise), or ''."""
    lines = [l.strip() for l in (text or "").replace("\r", "").split("\n") if l.strip()]
    for i, l in enumerate(lines):
        if l.lower().startswith("rarity:"):
            rar = l.split(":", 1)[1].strip().lower()
            rest = [x for x in lines[i + 1:i + 3] if not x.startswith("--")]
            if rar in ("rare", "unique") and len(rest) > 1:
                return rest[1]
            return rest[0] if rest else ""
    return ""


def ideas_from_text(text, cls, affixes, modpool, base=""):
    """One idea from pasted stat lines (a guide's list): every stat the item type can craft, T1-T2."""
    ids = None
    if base and base in modpool.data.get(cls, {}):
        ids = {m[1] for t in ("prefix", "suffix") for m in modpool.data[cls][base][t]}
    fams = [f for f in affixes.families_from_text(cls, text, ids=ids)
            if not (f.essence or f.desecrated or f.bloodforged) and f.affix in ("Prefix", "Suffix")]
    if not fams:
        return None
    return {"id": f"text:{cls}:{'|'.join(f.family for f in fams)}", "cls": cls, "base": base,
            "name": "Pasted stats", "stats": [{"affix": f.affix, "family": f.family, "depth": 2} for f in fams[:6]],
            "note": "From stats you pasted.", "source": "pasted"}
