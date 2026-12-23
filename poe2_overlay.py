"""Craft odds overlay: exact outcomes of one currency use on a copied item (what it can add, remove or lock, with
chances), and the game's own currency/omen icons, loaded from the official trade site while the app runs and kept
in a small cache. Same rules as poe2_tools.Planner.apply; weights are the estimates in the mod pool."""
import json
import os
import re
import threading
import time
import urllib.request

from poe2_affixes import eligible, ladders
from poe2_tools import TIER_MIN, STEP_OMENS, side_of

CURRENCIES = ("Transmutation", "Augmentation", "Regal", "Exalted", "Chaos", "Annulment", "Fracturing", "Vaal")
HAS_TIERS = ("Transmutation", "Augmentation", "Regal", "Exalted", "Chaos")
TIERS = ("Orb", "Greater", "Perfect")
BASE_NAME = {"Transmutation": "Orb of Transmutation", "Augmentation": "Orb of Augmentation", "Regal": "Regal Orb",
             "Exalted": "Exalted Orb", "Chaos": "Chaos Orb", "Annulment": "Orb of Annulment",
             "Fracturing": "Fracturing Orb", "Vaal": "Vaal Orb"}


BLURB = {"Transmutation": "Turns a normal item magic with one modifier",
         "Augmentation": "Adds a modifier to a magic item with one",
         "Regal": "Turns a magic item rare and adds a modifier",
         "Exalted": "Adds a new random modifier to a rare item",
         "Chaos": "Removes a random modifier and adds a new one",
         "Annulment": "Removes a random modifier",
         "Fracturing": "Fractures a random modifier on a rare with 4+",
         "Vaal": "Corrupts the item: one random outcome"}
TIER_LABEL = {"Orb": "Normal", "Greater": "Greater", "Perfect": "Perfect"}


def tier_hint(kind, tier):
    """'35+' etc.: the lowest modifier level a Greater/Perfect orb adds."""
    mn = TIER_MIN.get(kind, {}).get(tier, 0)
    return f"{mn}+" if mn else ""


def currency_name(kind, tier="Orb"):
    """'Greater Exalted Orb' etc.: the game's name, used for the icon and in the overlay."""
    base = BASE_NAME[kind]
    return base if tier in ("Orb", "", None) or kind not in HAS_TIERS else f"{tier} {base}"


def omen_name(label):
    """'Dextral Exaltation (suffix)' -> 'Omen of Dextral Exaltation'."""
    return "Omen of " + re.sub(r"\s*\(.*\)$", "", label or "")


def omens_for(kind):
    return [o for o in STEP_OMENS.get(kind, ()) if o != "None"]


# ---------------------------------------------------------------------------------------------------------------
# the item
# ---------------------------------------------------------------------------------------------------------------
def item_from(res, pool_one):
    """Analyzed item (poe2_affixes.analyze_item) -> {"rarity", "mods": [(family, id, level, weight, groups, kind)],
    "locked": ids of fractured mods, "slots": (prefixes, suffixes) it can hold as a rare}. A mod the data doesn't know
    keeps its line as its family and blocks nothing."""
    by_id = {m[1]: m for k in ("prefix", "suffix") for m in pool_one.get(k, [])}
    mods, locked, row_ids = [], set(), {}
    for i, r in enumerate(res.get("mods", [])):
        kind = (r.get("kind") or "").lower()
        if kind not in ("prefix", "suffix"):
            continue
        m = by_id.get(r.get("mid"))
        t = tuple(m[:4]) + (tuple(m[4]), kind) if m else (r.get("family") or " / ".join(r.get("lines") or []),
                                                          f"?{i}", 0, 0, (), kind)
        mods.append(t)
        row_ids[i] = t[1]
        if "fractured" in (r.get("flags") or "").lower():
            locked.add(t[1])
    return {"rarity": (res.get("rarity") or "").lower(), "mods": mods, "locked": locked, "row_ids": row_ids,
            "slots": res.get("slots") or FULL}


FULL = (3, 3)                      # what most rares hold


def side_room(item, side, mods=None, rarity=None):
    """How many more prefixes (or suffixes) the item can take."""
    cap = {"rare": dict(zip(("prefix", "suffix"), item.get("slots") or FULL))[side], "magic": 1}.get(
        rarity or item["rarity"], 0)
    return max(0, cap - sum(1 for m in (item["mods"] if mods is None else mods) if m[5] == side))


def _groups(mods):
    g = set()
    for m in mods:
        g |= set(m[4])
    return g


def _adds(item, mods, rarity, pool_one, ilvl, step_kind, tier, side=None):
    """[(mod, chance)] for one mod added to `item` when it holds `mods`, by the estimated weights."""
    kinds = [k for k in ("prefix", "suffix") if side_room(item, k, mods, rarity)]
    if side:
        kinds = [k for k in kinds if k == side]
    taken = _groups(mods)
    mn = TIER_MIN.get(step_kind, {}).get(tier, 0)
    cands = []
    for k in kinds:
        for m in eligible(pool_one.get(k, []), ilvl, mn):
            if not (set(m[4]) & taken):
                cands.append(tuple(m[:4]) + (tuple(m[4]), k))
    tot = sum(m[3] for m in cands)
    return [(m, m[3] / tot) for m in cands] if tot else []


def _removable(item, side=None):
    return [m for m in item["mods"] if m[1] not in item["locked"] and not (side and m[5] != side)]


def check(item, kind):
    """(ok, why): can this currency be used on the item at all (any omen)?"""
    r, n = item["rarity"], len(item["mods"])
    if item.get("corrupted"):
        return False, "The item is corrupted"
    need = {"Transmutation": (r == "normal", "Needs a normal item"),
            "Augmentation": (r == "magic" and n < 2, "Needs a magic item with one mod"),
            "Regal": (r == "magic", "Needs a magic item"),
            "Exalted": (r == "rare" and n < sum(item.get("slots") or FULL), "Needs a rare item with an open slot"),
            "Chaos": (r == "rare" and bool(_removable(item)), "Needs a rare item"),
            "Annulment": (r in ("magic", "rare") and bool(_removable(item)), "Needs a magic or rare item"),
            "Fracturing": (r == "rare" and n >= 4 and not item["locked"], "Needs a rare with 4+ mods, none fractured"),
            "Vaal": (r in ("normal", "magic", "rare", "unique"), "Can't be corrupted")}
    return need.get(kind, (False, "Not supported yet"))


def branches(item, pool_one, ilvl, kind, tier="Orb", omen=None):
    """Every outcome of one use: [(chance, removed mods, added mods, locked mod)] or (None, why)."""
    ok, why = check(item, kind)
    if not ok:
        return None, why
    side = side_of(omen)
    mods, r = list(item["mods"]), item["rarity"]
    tier = tier if kind in HAS_TIERS else "Orb"
    if kind in ("Transmutation", "Augmentation", "Regal"):
        new_r = "rare" if kind == "Regal" else "magic"
        out = [(p, (), (m,), None) for m, p in _adds(item, mods, new_r, pool_one, ilvl, kind, tier)]
        return (out, "") if out else (None, "Nothing can roll on this base at this item level")
    if kind == "Exalted":
        if side and not side_room(item, side):
            return None, f"No open {side}"
        first = _adds(item, mods, r, pool_one, ilvl, kind, tier, side)
        if not first:
            return None, "Nothing can be added"
        if not (omen or "").startswith("Greater"):
            return [(p, (), (m,), None) for m, p in first], ""
        out = []
        for m1, p1 in first:
            second = _adds(item, mods + [m1], r, pool_one, ilvl, kind, tier)
            if not second:
                out.append((p1, (), (m1,), None))
            for m2, p2 in second:
                out.append((p1 * p2, (), (m1, m2), None))
        return out, ""
    if kind in ("Chaos", "Annulment"):
        if (omen or "").startswith("Whittling"):
            cand = _removable(item)
            low = min(m[2] for m in cand)
            gone = [m for m in cand if m[2] == low]
        else:
            gone = _removable(item, side)
        if not gone:
            return None, f"No {side or 'mod'} that can be removed"
        out = []
        for g in gone:
            rest = [m for m in mods if m is not g]
            if kind == "Annulment":
                out.append((1 / len(gone), (g,), (), None))
                continue
            adds = _adds(item, rest, r, pool_one, ilvl, kind, tier)
            if not adds:
                out.append((1 / len(gone), (g,), (), None))
            for m, p in adds:
                out.append((p / len(gone), (g,), (m,), None))
        return out, ""
    if kind == "Fracturing":
        return [(1 / len(mods), (), (), m) for m in mods], ""
    return None, "Not supported yet"


# ---------------------------------------------------------------------------------------------------------------
# what the overlay shows
# ---------------------------------------------------------------------------------------------------------------
_NUM = r"[+-]?\d+(?:\.\d+)?"


def stat_label(mid, family, names):
    """'+(60-79) to maximum Life' -> '+# to maximum Life'; falls back to the family name."""
    t = (names.get(mid) or ["", ""])[1] if mid else ""
    t = t.split(" / ")[0] if t else ""
    if not t:
        return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", str(family))
    return re.sub(r"\(%s-%s\)|%s" % (_NUM, _NUM, _NUM), "#", t)


def outcomes(item, pool_one, ilvl, kind, tier, omen, names, targets=(), need=1, top=9):
    """Rows for the overlay and the chance to end up with `need` of the target stats (target = a set of mod ids).
    top=None: every addable mod, no "N other mods" row."""
    if kind == "Vaal":
        ok, why = check(item, kind)
        return {"ok": ok, "why": why, "rows": [], "hit": None, "what": BLURB["Vaal"], "remove_p": {}, "lock_p": {}}
    out, why = branches(item, pool_one, ilvl, kind, tier, omen)
    if out is None:
        return {"ok": False, "why": why, "rows": [], "hit": None}
    lad = ladders(pool_one)
    tier_of = {mid: i + 1 for mids in lad.values() for i, mid in enumerate(mids)}
    targets = [set(t) for t in targets]

    def is_target(mid):
        return any(mid in t for t in targets)

    removed, added, locked = {}, {}, {}
    hit = 0.0
    for p, gone, new, lock in out:
        for g in gone:
            removed[g[1]] = (removed.get(g[1], (0, g))[0] + p, g)
        seen = set()
        for m in new:
            key = (m[5], m[0])
            if key in seen:
                continue
            seen.add(key)
            row = added.setdefault(key, {"p": 0.0, "tiers": set(), "mod": m, "best": m})
            row["p"] += p
            row["tiers"].add(tier_of.get(m[1], 0))
            if m[2] > row["best"][2]:
                row["best"] = m
        if lock is not None:
            locked[lock[1]] = (locked.get(lock[1], (0, lock))[0] + p, lock)
        end = [m for m in item["mods"] if m not in gone] + list(new)
        ids = {m[1] for m in end}
        if targets and sum(1 for t in targets if t & ids) >= need:
            hit += p
    rows = []
    for p, g in sorted(removed.values(), key=lambda x: -x[0]):
        rows.append({"text": "Removes " + stat_label(g[1], g[0], names), "tier": f"T{tier_of[g[1]]}" if g[1] in
                     tier_of else "", "p": p, "target": False, "kind": "remove"})
    for p, g in sorted(locked.values(), key=lambda x: -x[0]):
        rows.append({"text": "Locks " + stat_label(g[1], g[0], names), "tier": f"T{tier_of[g[1]]}" if g[1] in
                     tier_of else "", "p": p, "target": is_target(g[1]), "kind": "lock"})
    adds = []
    for (k, fam), a in added.items():
        ts = sorted(t for t in a["tiers"] if t)
        tier_txt = (f"T{ts[0]}" if ts[0] == ts[-1] else f"T{ts[0]}–T{ts[-1]}") if ts else ""
        tgt = any(is_target(m[1]) for m in pool_one.get(k, []) if m[0] == fam) and targets
        best = (names.get(a["best"][1]) or ["", ""])[1]
        adds.append({"text": ("Adds " if removed else "") + stat_label(a["mod"][1], fam, names), "tier": tier_txt,
                     "p": a["p"], "target": bool(tgt), "kind": k,
                     "range": best.replace(" / ", "\n") if best else stat_label(a["mod"][1], fam, names)})
    adds.sort(key=lambda r: (not r["target"], -r["p"]))
    if top is None:
        top = len(adds)
    if len(adds) > top:
        rest = adds[top:]
        adds = adds[:top] + [{"text": f"{len(rest)} other mods", "tier": "", "p": sum(r["p"] for r in rest),
                              "target": False, "kind": "rest"}]
    rows += adds
    now = sum(1 for t in targets if t & {m[1] for m in item["mods"]})
    return {"ok": True, "why": "", "rows": rows, "hit": hit if targets else None, "have": now,
            "what": describe(kind, omen, bool(removed), len(out)),
            "remove_p": {mid: p for mid, (p, g) in removed.items()},
            "lock_p": {mid: p for mid, (p, g) in locked.items()}}


ADD_KINDS = ("Transmutation", "Augmentation", "Regal", "Exalted", "Chaos")   # currencies that put a mod on


def still_roll(item, pool_one, ilvl, names, targets=(), need=1, price_of=None, essences=None, cls=None):
    """What can still roll on an item. Options: each currency that fits it (plain, and with each omen that has a
    price), and each essence for the item type (`essences`: poe2_guide.load_essences()), with the chance to finish
    the target stats in one use, the cost per hit (price / chance, an estimate; None when the price is unknown) and
    the best one (lowest cost per hit), best first. Omens and essences only when there are target stats. Also,
    per open prefix/suffix, every mod that can land with the first fitting currency that adds without removing
    (Exalted, Augmentation, Regal, Transmutation; Chaos when the item is full).
    price_of(option) -> Divine Orbs or None; an option is {"kind", "tier", "omen", "essence", ...}."""
    open_ = {side: side_room(item, side) for side in ("prefix", "suffix")}
    if item.get("corrupted"):
        return {"open": open_, "options": [], "best": None, "adds": {"prefix": [], "suffix": []},
                "adds_with": None, "why": "The item is corrupted: no currency changes it."}
    options = []

    def add(opt, hit):
        opt["hit"] = hit if targets else None
        opt["price"] = price_of(opt) if price_of else None
        if (opt["omen"] or opt["essence"]) and opt["price"] is None:
            return                               # only omens and essences poe.ninja has a price for
        if opt["essence"] and not hit:
            return                               # an essence that can't finish the stats is only noise
        opt["cost_per_hit"] = (opt["price"] / hit) if (hit and opt["price"]) else None
        options.append(opt)

    for kind in ADD_KINDS:
        if not check(item, kind)[0]:
            continue
        for tier in TIERS:
            for omen in [None] + (omens_for(kind) if targets else []):
                r = outcomes(item, pool_one, ilvl, kind, tier, omen, names, targets, need, top=None)
                if not r["ok"]:
                    continue
                name = currency_name(kind, tier) + (f" + {omen_name(omen)}" if omen else "")
                add({"kind": kind, "tier": tier, "omen": omen, "essence": None, "name": name}, r.get("hit"))
    if targets and essences and cls:
        for opt, hit in essence_options(item, pool_one, cls, essences, targets, need):
            add(opt, hit)
    options.sort(key=lambda o: (o["cost_per_hit"] is None, o["cost_per_hit"] or 0.0, -(o["hit"] or 0.0)))
    best = options[0] if options and options[0]["cost_per_hit"] is not None else None
    adds, adds_with = {"prefix": [], "suffix": []}, None
    for kind in ("Exalted", "Augmentation", "Regal", "Transmutation", "Chaos"):
        if check(item, kind)[0]:
            r = outcomes(item, pool_one, ilvl, kind, "Orb", None, names, targets, need, top=None)
            if r["ok"]:
                adds_with = (kind, "Orb")
                for row in r["rows"]:
                    if row["kind"] in adds:
                        adds[row["kind"]].append(row)
                break
    why = "" if options else "Nothing can be added: the item is full or can't take currency."
    return {"open": open_, "options": options, "best": best, "adds": adds, "adds_with": adds_with, "why": why}


CRYSTAL = {"prefix": "Sinistral Crystallisation (removes a prefix)", "suffix": "Dextral Crystallisation (removes a suffix)"}


def essence_options(item, pool_one, cls, essences, targets, need):
    """[(option, chance to finish the targets)] for each essence of this item type (docs/crafting_mechanics.md):
    Lesser / normal / Greater turn a magic item rare with the guaranteed mod; Perfect, Alloys and the specials remove
    a random mod of a rare (from the essence's side when that side is full; a Crystallisation omen picks the side;
    fractured mods stay) and add the guaranteed mod. Never when the item has a mod of the same group already."""
    mods, rarity = item["mods"], item["rarity"]
    have = _groups(mods)
    targets = [set(t) for t in targets]

    def done(ids):
        return sum(1 for t in targets if t & ids) >= need

    def counts_as(row):
        side, mid, _fam, lvl, grps = row[:5]
        if any(mid in t for t in targets):
            return mid
        same = [m for m in pool_one.get(side, []) if m[2] == lvl and set(grps) & set(m[4])]
        return same[0][1] if len(same) == 1 else mid

    out = []
    for name, e in essences.items():
        rows = (e.get("classes") or {}).get(cls) or []
        if not rows:
            continue
        row = rows[0]
        side, grps = row[0], set(row[4])
        if grps & have:
            continue
        new_id = counts_as(row)
        base = {"kind": "Essence", "tier": e.get("tier", ""), "omen": None, "essence": name, "name": name}
        if e.get("on") == "magic":
            if rarity == "magic" and len(mods) <= 2:
                out.append((base, 1.0 if done({m[1] for m in mods} | {new_id}) else 0.0))
            continue
        if rarity != "rare":
            continue
        removable = [m for m in mods if m[1] not in item["locked"]]
        side_full = not side_room(item, side)
        for omen_side in (None, "prefix", "suffix"):
            if omen_side is None:
                pick = [m for m in removable if m[5] == side] if side_full else removable
            else:
                if side_full and omen_side != side:
                    continue                     # the essence's side must lose a mod to make room
                pick = [m for m in removable if m[5] == omen_side]
            if not pick:
                continue
            hit = sum(1 for m in pick if done({x[1] for x in mods if x is not m} | {new_id})) / len(pick)
            opt = dict(base, omen=CRYSTAL[omen_side] if omen_side else None)
            if omen_side:
                opt["name"] = f"{name} + {omen_name(CRYSTAL[omen_side])}"
            out.append((opt, hit))
    return out


def describe(kind, omen, removes, n):
    side = side_of(omen)
    if kind == "Exalted":
        if (omen or "").startswith("Greater"):
            return "Adds two mods"
        return f"Adds one {side}" if side else "Adds one random mod"
    if kind == "Chaos":
        if (omen or "").startswith("Whittling"):
            return "Removes the lowest-level mod, adds one"
        return f"Removes a {side}, adds one" if side else "Removes one mod, adds one"
    if kind == "Annulment":
        return f"Removes a {side}" if side else "Removes one random mod"
    if kind == "Fracturing":
        return "Locks one random mod for good"
    if kind == "Regal":
        return "Makes it rare and adds one mod"
    if kind == "Transmutation":
        return "Makes it magic with one mod"
    if kind == "Augmentation":
        return "Adds the second mod"
    return ""


# ---------------------------------------------------------------------------------------------------------------
# the game's icons (official trade site, cached on this PC)
# ---------------------------------------------------------------------------------------------------------------
STATIC_URL = "https://www.pathofexile.com/api/trade2/data/static"
IMAGE_HOST = "https://web.poecdn.com"
UA = "RollsOfExile (+https://github.com/Tooshort14/RollsOfExile)"


def icon_index(static):
    """trade2 data/static answer -> {lower-case item name: image url}."""
    out = {}
    for cat in (static or {}).get("result", []):
        for e in cat.get("entries", []):
            img, text = e.get("image"), (e.get("text") or "").strip()
            if img and text:
                out.setdefault(text.lower(), img if img.startswith("http") else IMAGE_HOST + img)
    return out


def icon_file(name):
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_") + ".png"


class IconCache:
    """Icons by game name. get(name) gives a local PNG path, or None while it isn't here yet: ask(names, done)
    fetches the missing ones in the background (the item list once a week, each picture once)."""

    def __init__(self, folder, fetch=None):
        self.dir = os.path.join(folder, "icons")
        self.fetch = fetch or self._fetch
        self.index, self.busy, self.failed = None, False, ""

    @staticmethod
    def _fetch(url):
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.read()

    def get(self, name):
        p = os.path.join(self.dir, icon_file(name))
        return p if os.path.exists(p) else None

    def _load_index(self):
        path = os.path.join(self.dir, "index.json")
        try:
            if os.path.exists(path) and time.time() - os.path.getmtime(path) < 7 * 86400:
                return json.load(open(path, encoding="utf-8"))
        except (OSError, ValueError):
            pass
        idx = icon_index(json.loads(self.fetch(STATIC_URL).decode("utf-8")))
        os.makedirs(self.dir, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(idx, f)
        return idx

    def ask(self, names, done=None):
        missing = [n for n in names if not self.get(n)]
        if not missing or self.busy:
            return False

        def work():
            got = 0
            try:
                if self.index is None:
                    self.index = self._load_index()
                os.makedirs(self.dir, exist_ok=True)
                for n in missing:
                    url = self.index.get(n.lower())
                    if not url:
                        continue
                    data = self.fetch(url)
                    if data[:8] == b"\x89PNG\r\n\x1a\n":
                        with open(os.path.join(self.dir, icon_file(n)), "wb") as f:
                            f.write(data)
                        got += 1
                self.failed = ""
            except Exception as e:
                self.failed = str(e)[:120]
            finally:
                self.busy = False
                if done:
                    done(got)
        self.busy = True
        threading.Thread(target=work, daemon=True).start()
        return True
