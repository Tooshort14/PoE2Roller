"""Rolls of Exile tools without GUI: stash search regex, waystone/tablet checks, craft planner simulation.

Facts used here (checked against the game data export and poe2db):
- Stash search is case-insensitive and takes a regular expression. Quoted groups are ANDed, '|' inside quotes is OR,
  a leading '!' in a group excludes. The box takes 250 characters since 0.5.0 (50 before): settable. How it reads an
  item, with the sources: the top of poe2_regex.py.
- Waystone mods carry bonus stats (waystones found, item rarity, pack size, magic and rare monsters, monster
  effectiveness); the waystone header shows the totals.
"""
import base64
import json
import random
import re
import zlib

from poe2_affixes import template, eligible, target_ids, CHAOS_TIERS, ORB_TIERS

# ---------------------------------------------------------------------------------------------------------------
# regex helpers
# ---------------------------------------------------------------------------------------------------------------


def num_ge(n):
    """Regex for a whole number >= n (no leading zeros), e.g. 150 -> (15\\d|1[6-9]\\d|...)."""
    n = max(0, int(n))
    if n == 0:
        return r"\d+"
    s = str(n)
    alts = [s]
    for i in range(len(s)):
        d = int(s[i])
        if d < 9:
            lo = d + 1
            cls = "9" if lo == 9 else f"[{lo}-9]"
            alts.append(s[:i] + cls + r"\d" * (len(s) - i - 1))
    alts.append(r"\d{%d,}" % (len(s) + 1))
    # n itself also covers values that only differ in later digits being larger (handled by the alternatives)
    return "(" + "|".join(alts) + ")"


def num_ge_dec(x):
    """num_ge for stats that roll decimals: 0.49 -> (0\\.(49|[5-9])|<1 or more>). The digits after a match are left to
    the text that follows, so "0.5" and "0.52" both count."""
    whole, frac = f"{x:.2f}".split(".")
    frac = frac.rstrip("0")
    if not frac:
        return num_ge(int(whole))
    alts = [frac]
    for i, d in enumerate(frac):
        if d != "9":
            alts.append(frac[:i] + ("9" if d == "8" else f"[{int(d) + 1}-9]"))
    return f"({whole}\\.({'|'.join(alts)})|{num_ge(int(whole) + 1)[1:-1]})"


_SAFE = re.compile(r"^[a-z][a-z ]*[a-z]$")


def unique_snippet(text, others, minlen=3, maxlen=24):
    """Shortest piece of `text` (letters and spaces only) that is in none of `others` (all lower case)."""
    t = text.lower()
    words = re.sub(r"[^a-z ]+", " ", t)
    for L in range(minlen, maxlen + 1):
        seen = set()
        for i in range(0, len(words) - L + 1):
            piece = words[i:i + L]
            if piece in seen or not _SAFE.match(piece):
                continue
            seen.add(piece)
            if not any(piece in o for o in others):
                return piece
    return None


def join_groups(groups):
    return " ".join(f'"{g}"' for g in groups if g)


# ---------------------------------------------------------------------------------------------------------------
# waystones and tablets
# ---------------------------------------------------------------------------------------------------------------
BONUS_KEYS = (("waystones", "Waystones"), ("rarity", "Rarity"), ("pack", "Pack size"),
              ("magic_rare", "Magic/Rare"), ("effectiveness", "Effect."))
# header totals on a waystone, and the bonus key that feeds each one
HEADER_LABELS = {"rarity": "Item Rarity", "waystones": "Waystone Drop Chance", "pack": "Pack Size",
                 "magic_rare": "Monster Rarity", "effectiveness": "Monster Effectiveness"}
HEADER_SNIPPET = {"rarity": "item rarity", "waystones": "drop chance", "pack": "pack size",
                  "magic_rare": "monster rarity", "effectiveness": "effectiveness"}


# other text on a waystone or tablet tooltip that a search must not hit
COMMON_LINES = ["item class: waystones", "item class: tablet", "rarity: normal", "rarity: magic", "rarity: rare",
                "waystone (tier", "waystone tier", "revives available", "item level", "requires level", "corrupted",
                "unmodifiable", "can be used in a map device", "modifies the area", "monster level", "precursor tablet",
                "uses remaining", "abyssal", "irradiated", "breach", "delirium", "ritual", "expedition",
                # bonus lines (hidden on most tooltips, but kept out of the search to be safe)
                "more waystones found in area", "increased waystones found in area",
                "more rarity of items found in this area", "more pack size", "more magic and rare monsters",
                "rare monsters have more chance of monster modifiers", "monsters have more effectiveness"]


def waystone_check(mapmods, text, want=(), avoid=(), want_all=False, minimums=None):
    """A copied waystone or tablet against the player's choices (Search regex: wanted mods, no-go mods, minimum
    header totals). verdict: "run" (fits), "reroll" (a no-go mod, a wanted mod missing or a total short),
    "skip" (corrupted with a no-go mod: it can't be fixed), "as_is" (corrupted, only short: run it as it is),
    None when nothing is chosen yet. Totals come from the item's header lines, else its mods' listed bonuses."""
    rd = mapmods.read(text)
    m = re.search(r"Waystone \(Tier (\d+)\)|Waystone Tier:\s*(\d+)", text or "")
    tier = int(m.group(1) or m.group(2)) if m else None
    avoid, want = set(avoid), set(want)
    lines = []
    for key in rd["have"]:
        f = mapmods.by_key[key]
        lines.append({"key": key, "text": f["text"], "kind": f["kind"], "desecrated": f["desecrated"],
                      "bonus": dict(f["bonus"]),
                      "status": "nogo" if key in avoid else "want" if key in want else "other"})
    lines.sort(key=lambda x: ({"nogo": 0, "want": 1, "other": 2}[x["status"]], x["kind"]))
    nogo = [x for x in lines if x["status"] == "nogo"]
    have_want = sum(1 for k in want if k in rd["have"])
    missing_want = bool(want) and (have_want < len(want) if want_all else have_want == 0)
    short = {k: v - rd["totals"].get(k, 0) for k, v in (minimums or {}).items() if v and rd["totals"].get(k, 0) < v}
    chosen = bool(want or avoid or any(v for v in (minimums or {}).values()))
    if not chosen:
        verdict = None
    elif nogo:
        verdict = "skip" if rd["corrupted"] else "reroll"
    elif missing_want or short:
        verdict = "as_is" if rd["corrupted"] else "reroll"
    else:
        verdict = "run"
    return {"tier": tier, "rarity": rd["rarity"], "corrupted": rd["corrupted"], "lines": lines, "nogo": nogo,
            "missing_want": missing_want, "short": short, "totals": rd["totals"], "verdict": verdict}


class MapMods:
    """The waystone or tablet mod table, grouped by mod type (family)."""

    def __init__(self, rows):
        fams = {}
        for r in rows:
            key = (r["kind"], r["family"], r["desecrated"])
            f = fams.get(key)
            if f is None:
                f = fams[key] = {"key": "|".join([r["kind"], r["family"], "d" if r["desecrated"] else ""]),
                                 "kind": r["kind"], "family": r["family"], "desecrated": r["desecrated"],
                                 "name": r["name"], "tiers": [], "bonus": {}, "templates": set()}
            f["tiers"].append(r)
            for k, v in r["bonus"].items():
                f["bonus"][k] = max(f["bonus"].get(k, 0), v)
            for part in r["text"].split(" / "):
                f["templates"].add(template(part))
        self.fams = sorted(fams.values(), key=lambda f: (f["desecrated"], f["kind"], f["tiers"][0]["text"].lower()))
        self.by_key = {f["key"]: f for f in self.fams}
        for f in self.fams:
            f["text"] = _range_union(f["tiers"])
        self._snips = {}

    def snippet(self, key):
        """Shortest search text that finds this mod type and no other one (or a header line)."""
        if key in self._snips:
            return self._snips[key]
        f = self.by_key[key]
        others = [o["tiers"][0]["text"].lower() for o in self.fams if o["key"] != key and
                  not (o["templates"] & f["templates"])]
        others += [v.lower() for v in HEADER_LABELS.values()] + COMMON_LINES
        others += [f'{{ {o["kind"]} modifier "{t["name"]}" (tier:'.lower() for o in self.fams if o["key"] != key
                   for t in o["tiers"]]                       # the game searches the mods' names too (0.5.0)
        best = None
        for part in f["tiers"][0]["text"].split(" / "):
            for seg in re.split(r"[-+\d.()%]+", part):       # never across a number
                seg = re.sub(r"\s+", " ", seg).strip()
                sn = unique_snippet(seg, others, minlen=4) if len(seg) >= 4 else None
                if sn and (best is None or len(sn) < len(best)):
                    best = sn
        self._snips[key] = best or f["tiers"][0]["text"].split(" / ")[0].lower()[:20]
        return self._snips[key]

    def regex(self, want=(), avoid=(), want_all=False, minimums=None):
        """Search string: wanted types (any or all), avoided types, minimum header totals."""
        groups = []
        if avoid:
            groups.append("!" + "|".join(self.snippet(k) for k in avoid))
        if want:
            if want_all:
                groups += [self.snippet(k) for k in want]
            else:
                groups.append("|".join(self.snippet(k) for k in want))
        for k, v in (minimums or {}).items():
            if v and v > 0:
                groups.append(self.total(k, v))
        return join_groups(groups)

    @staticmethod
    def total(key, least):
        """The text for a total at the top of a waystone: "item rarity: \\+(45|...)%"."""
        return HEADER_SNIPPET[key] + r": \+" + num_ge(least) + "%"

    def read(self, text):
        """Which mod types a copied waystone has, its header totals and whether it is corrupted."""
        lines = [l.strip() for l in (text or "").replace("\r", "").split("\n") if l.strip()]
        temps = {template(l) for l in lines}
        have = [f["key"] for f in self.fams if f["templates"] & temps]
        totals = {}
        for k, label in HEADER_LABELS.items():
            m = re.search(re.escape(label) + r"\s*:\s*\+?(-?\d+)%", text or "", re.I)
            if m:
                totals[k] = int(m.group(1))
        summed = {}
        for key in have:
            for k, v in self.by_key[key]["bonus"].items():
                summed[k] = summed.get(k, 0) + v
        for k, v in summed.items():
            totals.setdefault(k, v)           # no header line: the mods' own bonuses (a lower bound)
        rarity = re.search(r"Rarity:\s*(\w+)", text or "")
        return {"have": have, "totals": totals, "corrupted": bool(re.search(r"^Corrupted$", text or "", re.M)),
                "rarity": rarity.group(1).lower() if rarity else "", "mods": len(have)}

    @staticmethod
    def good(read, want=(), avoid=(), want_all=False, minimums=None):
        have = set(read["have"])
        if any(k in have for k in avoid):
            return False
        if want:
            n = sum(1 for k in want if k in have)
            if (want_all and n < len(want)) or (not want_all and n == 0):
                return False
        for k, v in (minimums or {}).items():
            if v and read["totals"].get(k, 0) < v:
                return False
        return True


def _range_union(tiers):
    """'Monsters deal (5-24)% of Damage as Extra Fire': the low end of the worst tier to the top of the best."""
    texts = [t["text"] for t in tiers]
    if len(texts) == 1:
        return texts[0]
    num = re.compile(r"\((-?\d+)-(-?\d+)\)|(-?\d+)")
    parts = [num.findall(t) for t in texts]
    base = texts[0]
    if any(len(p) != len(parts[0]) for p in parts):
        return base
    out, i = [], 0
    for idx, m in enumerate(num.finditer(base)):
        vals = []
        for p in parts:
            a, b, c = p[idx]
            vals += [int(a), int(b)] if a else [int(c)]
        lo, hi = min(vals), max(vals)
        out.append(base[i:m.start()])
        out.append(f"({lo}-{hi})" if lo != hi else str(lo))
        i = m.end()
    out.append(base[i:])
    return "".join(out)


# ---------------------------------------------------------------------------------------------------------------
# item stat regex
# ---------------------------------------------------------------------------------------------------------------


_NUMBERS = re.compile(r"\((-?\d+(?:\.\d+)?)-(-?\d+(?:\.\d+)?)\)|(\d+(?:\.\d+)?)")


def _own_words(before, after, others):
    """(words before the number, words after it) that no other stat of the item type has around a number, as short as
    can be, or None. others: templates of the other stats' lines."""
    whole, text = after.strip(), before.rstrip("+-")
    for k in range(2 if text else 0, len(text) + 1):           # "h 8(": without the h, "6.8(6-6.9)" would do too
        lead = text[-k:] if k else ""
        if lead.startswith(" "):                               # the game drops a space at the start of a quoted part
            continue
        sign = before[len(text):] if k else ""
        tails = [o[m.end():] for o in others for m in re.finditer(re.escape(lead + sign + "#"), o)]
        if any(whole in x for x in tails):
            continue                                           # even all the words after it aren't enough
        for n in range(min(3, len(whole)), len(whole) + 1):
            for i in range(len(after) - n + 1):
                piece = after[i:i + n]
                if piece == piece.strip() and not any(piece in x for x in tails):
                    return lead + sign, piece
    return None


def stat_regex(fam, tiers, families):
    """Search text for one stat at these tiers: a number at least as high as their lowest roll, then the shortest words
    that tell the stat from the others of this item type (also_finds says which it still can't tell apart).
    The game searches the text with the roll ranges in it since 0.5.0: "+230(225-250) to maximum Life". The ( right
    after the number makes sure it is the roll itself and not the end of its range. None if the stat has no number."""
    rows = fam.rows(tiers)
    if not rows:
        return None
    clash = {template(x) for f in families if f is not fam for r in f.rows(("T1", "T2")) for x in r["Mod"].split(" / ")}
    plain = lambda x: re.escape(x).replace("\\ ", " ")
    best = None
    for li in range(len(rows[0]["Mod"].split(" / "))):
        t = template(rows[0]["Mod"].split(" / ")[li])
        if "#" not in t:
            continue
        slot = 1 if "# to #" in t else 0          # "Adds 1 to 202 Lightning Damage": the second number tells tiers apart
        lows, ranges, decimal = [], [], "per second" in t
        for r in rows:
            parts = r["Mod"].split(" / ")
            nums = _NUMBERS.findall(parts[li]) if li < len(parts) and template(parts[li]) == t else []
            if len(nums) <= slot:
                lows = None
                break
            a, b, one = nums[slot]
            ranges.append(bool(a))
            decimal = decimal or "." in a + b + one
            lows.append(min(abs(float(a)), abs(float(b))) if a else float(one))
        if not lows:
            continue
        words = t.split("#")
        before, after = words[slot], words[slot + 1]
        found = _own_words("" if slot else before, after, clash - {t})
        lead, piece = found or ("" if slot else before[-2:].lstrip(), after.strip())
        number = num_ge_dec(min(lows))
        if all(ranges) and not decimal:
            rx = plain(lead) + number + r"\(.*" + plain(piece)
        else:                                     # a tier without a range, or 0.52(0.5-0.6): the sign or start holds it
            if not lead:
                lead = before[-1:] if before[-1:] in ("+", "-") else "to " if slot else ""
            start = plain(lead) if lead else "\\s" if before else "^"
            rx = start + number + ".*" + plain(piece)
        score = (not found, len(rx))
        if best is None or score < best[0]:
            best = (score, rx)
    return best[1] if best else None


def finds(rx, text):
    """Can this stat_regex text light up a mod, by its best roll? text: its lines, "Adds (16-24) to (28-42) Fire Damage"."""
    top = _NUMBERS.sub(lambda m: f"{m.group(2)}{m.group(0)}" if m.group(1) else m.group(0), text)
    return any(re.search(rx, line, re.I) for line in top.split(" / "))


def also_finds(rx, fam, families):
    """The other stats of the item type that a stat_regex text can light up too, by the best roll of their T1 and T2."""
    return [f for f in families if f is not fam and any(finds(rx, r["Mod"]) for r in f.rows(("T1", "T2")))]


# ---------------------------------------------------------------------------------------------------------------
# share codes: a craft route or a search as one line of text to paste on Discord/Reddit
# ---------------------------------------------------------------------------------------------------------------
SHARE_PREFIX = "P2R1"
SHARE_KINDS = {"plan": "P", "search": "S", "guide": "G"}


def make_code(kind, payload):
    """'P2R1-P-<base64>' for a planner route, 'P2R1-S-...' for a search. Short (compressed JSON)."""
    raw = zlib.compress(json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8"), 9)
    return (f"{SHARE_PREFIX}-{SHARE_KINDS[kind]}-" + base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")
            + "~")                           # end mark: text pasted after the code is ignored


def read_code(text):
    """(kind, payload) from a share code (spaces, line breaks and surrounding text are ignored).
    Raises ValueError with a plain message when it isn't one."""
    m = re.search(SHARE_PREFIX + r"-([A-Z])-([A-Za-z0-9_\-\s]+?)(?:~|$)", text or "")
    if not m:
        raise ValueError("That isn't a Rolls of Exile code (they start with " + SHARE_PREFIX + "-).")
    kind = {v: k for k, v in SHARE_KINDS.items()}.get(m.group(1))
    body = re.sub(r"\s+", "", m.group(2))
    try:
        payload = json.loads(zlib.decompress(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4))))
    except Exception:
        raise ValueError("The code is cut off or damaged: copy all of it.")
    if kind is None or not isinstance(payload, dict):
        raise ValueError("Unknown kind of code: update Rolls of Exile.")
    return kind, payload


# ---------------------------------------------------------------------------------------------------------------
# craft planner
# ---------------------------------------------------------------------------------------------------------------
STEP_KINDS = ("Transmutation", "Augmentation", "Regal", "Exalted", "Chaos", "Annulment", "Essence", "Fracturing",
              "Desecrate", "Reforge", "Upgrade (Forgemark)", "Vaal")
# 1.0 league (Conquerors of Wraeclast): Forgemark materials. Reforge marks every mod that isn't one of your stats;
# the Reforging Bench turns each mark into a random fractured mod (same prefix/suffix kind, from the item's normal
# pool; Greater = mod level 35+, Perfect = 50+). An Upgrading Forgemark raises one of your stats a tier and
# fractures it. Neither works on an item that already has a fractured mod. One material per mark.
# The Upgrading Forgemark materials (4th) were renamed in 1.0.0.5 (Crimson Copper/Leather/Silver -> Sanguar ...)
FORGE_MATERIALS = {"Weapons": ("Crimson Iron", "Sanguine Iron", "Sovereign Iron", "Sanguar Resin"),
                   "Armour": ("Scarlet Hide", "Incurable Hide", "Undying Hide", "Sanguar Thread"),
                   "Jewellery": ("Vermilion Gold", "Auric Gold", "Eternal Gold", "Sanguar Oil"),
                   "Jewels": ("Raw Bloodstone", None, None, None)}
STEP_TIERS = {"Transmutation": ("Orb", "Greater", "Perfect"), "Augmentation": ("Orb", "Greater", "Perfect"),
              "Regal": ("Orb", "Greater", "Perfect"), "Exalted": ("Orb", "Greater", "Perfect"),
              "Chaos": ("Orb", "Greater", "Perfect"), "Annulment": ("Orb",),
              "Essence": ("Magic → rare", "Perfect (on a rare)"),
              "Desecrate": ("Bone (any)",),
              "Reforge": ("Forgemark", "Greater", "Perfect"), "Upgrade (Forgemark)": ("Upgrading",), "Fracturing": ("Orb",), "Vaal": ("Orb",)}
# minimum modifier level by orb tier: Transmutation/Augmentation 44/70, Regal/Exalted/Chaos 35/50
TIER_MIN = {"Chaos": CHAOS_TIERS, "Transmutation": ORB_TIERS, "Augmentation": ORB_TIERS, "Regal": CHAOS_TIERS,
            "Exalted": CHAOS_TIERS, "Reforge": {"Forgemark": 0, "Greater": 35, "Perfect": 50}}
TYPED_PRICE_STEPS = ("Essence", "Desecrate", "Reforge", "Upgrade (Forgemark)")   # prices typed by the user
# only omens that can still be obtained in the current league (Coronation, Alchemy and Greater Annulment omens
# stopped dropping in 0.3.0; Homogenising omens are Standard-only since 0.5.0)
STEP_OMENS = {"Exalted": ("None", "Sinistral Exaltation (prefix)", "Dextral Exaltation (suffix)",
                          "Greater Exaltation (2 mods)"),
              "Chaos": ("None", "Sinistral Erasure (removes a prefix)", "Dextral Erasure (removes a suffix)",
                        "Whittling (removes the lowest level mod)"),
              "Annulment": ("None", "Sinistral Annulment (removes a prefix)", "Dextral Annulment (removes a suffix)"),
              "Essence": ("None", "Sinistral Crystallisation (removes a prefix)",
                          "Dextral Crystallisation (removes a suffix)"),
              "Desecrate": ("None", "Sinistral Necromancy (prefix)", "Dextral Necromancy (suffix)"),
              "Vaal": ("None",)}   # Omen of Corruption: no longer obtainable since 0.5.0 (poe2wiki), so not offered
OMEN_PRICE_NAME = {                   "Whittling (removes the lowest level mod)": "omen of whittling","Sinistral Exaltation (prefix)": "omen of sinistral exaltation",
                   "Dextral Exaltation (suffix)": "omen of dextral exaltation",
                   "Greater Exaltation (2 mods)": "omen of greater exaltation",
                   "Sinistral Erasure (removes a prefix)": "omen of sinistral erasure",
                   "Dextral Erasure (removes a suffix)": "omen of dextral erasure",
                   "Sinistral Annulment (removes a prefix)": "omen of sinistral annulment",
                   "Dextral Annulment (removes a suffix)": "omen of dextral annulment",
                   "Sinistral Crystallisation (removes a prefix)": "omen of sinistral crystallisation",
                   "Dextral Crystallisation (removes a suffix)": "omen of dextral crystallisation",
                   "Sinistral Necromancy (prefix)": "omen of sinistral necromancy",
                   "Dextral Necromancy (suffix)": "omen of dextral necromancy"}
REPEATS = ("Once", "Until a stat lands", "Until done")


# ---------------------------------------------------------------------------------------------------------------
# running a route in the game (Craft planner "Run in game")
# ---------------------------------------------------------------------------------------------------------------
RUN_AUTO = ("Transmutation", "Augmentation", "Regal", "Exalted", "Chaos", "Annulment", "Essence", "Fracturing",
            "Vaal")
RUN_BY_HAND = ("Desecrate", "Reforge", "Upgrade (Forgemark)")   # need a bench or a choice: the run pauses


def run_slot(st, i=0):
    """The currency position a step uses, as a name (one Pick per name). Essences get one slot per step, since
    each step's essence can differ. None for steps done by hand."""
    k, tier = st.get("kind"), st.get("tier", "Orb")
    if k not in RUN_AUTO:
        return None
    if k == "Essence":
        return f"Essence (step {i + 1})"
    name = {"Transmutation": "Orb of Transmutation", "Augmentation": "Orb of Augmentation", "Regal": "Regal Orb",
            "Exalted": "Exalted Orb", "Chaos": "Chaos Orb", "Annulment": "Orb of Annulment",
            "Fracturing": "Fracturing Orb", "Vaal": "Vaal Orb"}[k]
    return name if tier in ("Orb", "", None) else f"{tier} {name}"


def run_omen_slot(st):
    """Position name of the step's omen, or None."""
    o = st.get("omen") or "None"
    if o == "None" or st.get("kind") not in RUN_AUTO:
        return None
    return OMEN_PRICE_NAME.get(o, o).title().replace("Omen Of", "Omen of")


def run_slots(steps):
    """Every position a route needs, in order of first use: [(name, what it is)]. The item comes first."""
    out, seen = [("Item", "the item being crafted")], {"Item"}
    for i, st in enumerate(steps):
        for name, what in ((run_omen_slot(st), "omen (in your inventory)"), (run_slot(st, i), "stack")):
            if name and name not in seen:
                seen.add(name)
                out.append((name, what))
    return out


def omen_on(data, size):
    """Does the game's red border lie around the middle of this picture, so is the omen there switched on? data: size x size points of 4
    bytes (blue, green, red, nothing), row by row. Looks left, right, up and down for a red line; with a neighbour's border only one of
    them is there. Measured in the game (docs/crafting_mechanics.md, "Omens")."""
    mid, near = size // 2, 8

    def red(x, y):
        i = (y * size + x) * 4
        return data[i + 2] > 95 and data[i + 2] - data[i + 1] > 50 and data[i + 2] - data[i] > 60      # orange above, dark red below

    def line(dx, dy):
        for d in range(4, mid):
            if sum(red(mid + dx * d + k * abs(dy), mid + dy * d + k * abs(dx)) for k in range(-near, near + 1)) >= 12:
                return d
        return 0

    left, right, up, down = line(-1, 0), line(1, 0), line(0, -1), line(0, 1)
    if not (left and right and down):
        return False
    wide = left + right                              # a cell is a square; the item's own text box can hide the upper line
    return abs(up + down - wide) <= wide * 0.15 if up else down <= wide


def points_changed(a, b, size):
    """How many points of the lower half are different in two pictures of the same spot (the item's text box is above it)."""
    return sum(abs(a[i] - b[i]) > 60 for i in range(size // 2 * size * 4 + 2, min(len(a), len(b)), 4))


def item_state(text):
    """What a step needs to know about the copied item: rarity, prefixes/suffixes, how many of each can be
    removed (not fractured), how many a rare of it can hold, corrupted."""
    from poe2_affixes import mod_slots, parse_item
    info = parse_item(text)
    st = {"rarity": (info.get("rarity") or "").lower(), "prefix": 0, "suffix": 0,
          "slots": dict(zip(("prefix", "suffix"), mod_slots(info.get("item_class"), text))),
          "free_prefix": 0, "free_suffix": 0, "advanced": info.get("advanced", False),
          "corrupted": any(l.strip() == "Corrupted" for l in (text or "").splitlines())}
    for b in info.get("blocks", []):
        k = b["affix"].lower()
        if k not in ("prefix", "suffix"):
            continue
        st[k] += 1
        if "fractured" not in (b.get("flags") or ""):
            st["free_" + k] += 1
    return st


def can_use(st, item):
    """(True, "") if the step can be used on the item now, else (False, why). Mirrors Planner.apply, so a run
    never spends currency the game would refuse or that the plan didn't mean (it moves on to the next step)."""
    k, tier, side = st.get("kind"), st.get("tier", "Orb"), side_of(st.get("omen"))
    r, slots = item["rarity"], item.get("slots") or {"prefix": 3, "suffix": 3}
    n = item["prefix"] + item["suffix"]
    free = item["free_prefix"] + item["free_suffix"]
    if item.get("corrupted"):
        return False, "the item is corrupted"
    if k == "Transmutation":
        return (r == "normal", "Transmutation needs a normal item")
    if k == "Augmentation":
        if r != "magic":
            return False, "Augmentation needs a magic item"
        return (n < 2, "the magic item already has 2 mods")
    if k == "Regal":
        return (r == "magic", "Regal needs a magic item")
    if k == "Exalted":
        if r != "rare":
            return False, "Exalted needs a rare item"
        if side:
            return (item[side] < slots[side], f"no open {side} slot")
        return (n < sum(slots.values()), f"the item already has {n} mods")
    if k in ("Chaos", "Annulment"):
        if k == "Chaos" and r != "rare":
            return False, "Chaos needs a rare item"
        if k == "Annulment" and r not in ("magic", "rare"):
            return False, "Annulment needs a magic or rare item"
        if side:
            return (item["free_" + side] > 0, f"no {side} that can be removed (fractured ones can't)")
        return (free > 0, "no mod that can be removed (fractured ones can't)")
    if k == "Essence":
        if str(tier).startswith("Perfect"):
            if r != "rare":
                return False, "a Perfect essence needs a rare item"
            if side:
                return (item["free_" + side] > 0, f"no {side} that can be removed")
            return (free > 0, "no mod that can be removed")
        return (r == "magic", "this essence needs a magic item")
    if k == "Fracturing":
        if r != "rare" or n < 4:
            return False, "Fracturing needs a rare item with at least 4 mods"
        return (free == n, "the item already has a fractured mod")
    if k == "Vaal":
        return (r in ("normal", "magic", "rare", "unique"), "a Vaal Orb needs an item")
    return False, f"{k} is done by hand"


# ---------------------------------------------------------------------------------------------------------------
# problem reports
# ---------------------------------------------------------------------------------------------------------------
REPORT_SECRET_KEYS = ("alert_discord", "shop_account")          # never in a report: it's pasted on a public page
_HOME = re.compile(r"((?:\b[A-Za-z]:)?[\\/]+(?:Users|home)[\\/]+)[^\\/\n\"'|<>]+", re.I)          # C:\Users\Jane Doe\..., /home/jane/...


def problem_report(info, settings, log_lines, item_text="", max_log=150):
    """Plain-text report for a GitHub issue. info: {name: value} about the program and PC; settings: the saved
    config (secret keys left out); log_lines: newest last (the last max_log are kept). The player's account and his name in
    Windows are taken out everywhere."""
    out = ["Rolls of Exile problem report", ""]
    out += [f"{k}: {v}" for k, v in info.items()]
    out += ["", "Settings:"]
    for k in sorted(settings):
        if k in REPORT_SECRET_KEYS or "webhook" in k.lower():
            continue
        v = settings[k]
        v = v if isinstance(v, (int, float, bool)) else str(v)
        if isinstance(v, str) and len(v) > 300:
            v = v[:300] + f"... ({len(settings[k])} characters)"
        out.append(f"  {k} = {v}")
    if item_text:
        out += ["", "Last item:", item_text.replace("\r\n", "\n").replace("\r", "\n").strip()]
    out += ["", f"Log (last {min(max_log, len(log_lines))} lines):"] + list(log_lines)[-max_log:]
    text, account = _HOME.sub(r"\1(you)", "\n".join(out)), str(settings.get("shop_account") or "").strip()
    return re.sub(re.escape(account), "(your account)", text, flags=re.I) if account else text


def issue_url(title, body, repo="Tooshort14/RollsOfExile"):
    """A GitHub 'new issue' link with the title and a short body filled in."""
    from urllib.parse import urlencode
    return f"https://github.com/{repo}/issues/new?" + urlencode({"title": title, "body": body})


# ---------------------------------------------------------------------------------------------------------------
# stash scanner
# ---------------------------------------------------------------------------------------------------------------
def scan_row(res, min_t1=1, cls_filter=""):
    """One scanned item as a result row, from poe2_affixes.analyze_item. keep: rare or magic, of the wanted item
    type (if any), with at least min_t1 tier-1 mods. top: its T1/T2 mods as short text, best first. The last tier a mod has
    is none of them: every mod of a jewel, a tablet and a waystone is "tier 1" because it has no other."""
    mods = res.get("mods", [])
    is_top = lambda m, tier: m.get("tier") == tier and m.get("tiers") != tier
    t1, t2 = (sum(is_top(m, tier) for m in mods) for tier in (1, 2))
    rarity = (res.get("rarity") or "").lower()
    op = res.get("open") or {}
    good = sorted([m for m in mods if m.get("tier") in (1, 2)], key=lambda m: m["tier"])
    top = "; ".join((f"T{m['tier']} " if is_top(m, m["tier"]) else "") + " / ".join(m.get("lines") or [m.get("name") or "?"]) for m in good)
    keep = (rarity in ("rare", "magic") and t1 >= max(0, int(min_t1))
            and (not cls_filter or res.get("item_class") == cls_filter) and bool(mods))
    return {"cls": res.get("item_class") or "?", "base": res.get("base") or "", "rarity": res.get("rarity") or "",
            "name": res.get("name") or "",
            "ilvl": res.get("ilvl"), "t1": t1, "t2": t2, "mods": len(mods), "keep": keep,
            "open": f"{op.get('prefix', 0)}p {op.get('suffix', 0)}s" if op.get("cap") else "", "top": top,
            "advanced": res.get("advanced", False)}


def keeper_searches(rows, limit=250):
    """[(stash search text, how many keepers it lights up)]: by their item names (a rare's name is its own; a magic item's name carries
    its mods), the best keepers first (most T1, then T2), each text within the character limit. A name that is too long alone is left out. A name
    with other letters than a-z stays as the game has it: nobody has tried whether its search box takes small ones for large ones there."""
    names = {}
    for r in sorted((r for r in rows if r.get("keep") and r.get("name")), key=lambda r: (-r.get("t1", 0), -r.get("t2", 0))):
        n = re.sub(r"([.*+?()\[\]{}|^$\\])", r"\\\1", r["name"].lower() if r["name"].isascii() else r["name"])
        names[n] = names.get(n, 0) + 1
    out, now = [], []
    for n in [n for n in names if len(n) + 2 <= limit] + [None]:
        if now and (n is None or len("|".join(now + [n])) + 2 > limit):
            out.append(('"' + "|".join(now) + '"', sum(names[x] for x in now)))
            now = []
        now.append(n)
    return out


def keeper_search(rows, limit=250):
    """The first of keeper_searches: (text, how many keepers it covers, how many keepers there are)."""
    parts = keeper_searches(rows, limit)
    return (parts[0] if parts else ("", 0)) + (sum(1 for r in rows if r.get("keep") and r.get("name")),)


def craft_picks(rows, most=5):
    """The few scanned items most worth crafting on, the best first. level, wants, room: what Appraise's built-in lists say about each
    (App._sc_judge): "look" before "maybe", then more stats players want, better tiers, more room."""
    ok = [r for r in rows if r.get("level") in ("look", "maybe")]
    return sorted(ok, key=lambda r: (r["level"] != "look", -len(r["wants"]), sum(r["wants"]), -r["room"]))[:most]


def same_item(cell, text, seen):
    """True if the item at cell (row, col) is the one already read in a cell beside it: an item bigger than one cell is read once. (To the right and below only
    when this cell comes once more at the end.) seen: {(row, col): text}."""
    r, c = cell
    return bool(text) and text in (seen.get((r, c - 1)), seen.get((r - 1, c)), seen.get((r, c + 1)), seen.get((r + 1, c)))


def side_of(omen):
    o = (omen or "").lower()
    return "prefix" if o.startswith("sinistral") else "suffix" if o.startswith("dextral") else None


def orb_price_name(kind, tier):
    """Price lookup name (poe.ninja, lower case) of a step's orb."""
    base = {"Transmutation": "orb of transmutation", "Augmentation": "orb of augmentation", "Regal": "regal orb",
            "Exalted": "exalted orb", "Chaos": "chaos orb", "Annulment": "orb of annulment",
            "Fracturing": "fracturing orb", "Vaal": "vaal orb"}.get(kind)
    if not base:
        return None
    return base if tier in ("Orb", "", None) else f"{tier.lower()} {base}"


class Planner:
    """Monte Carlo of a crafting route on one base. Every allowed mod is equally likely (the real weights are
    hidden), so results are a best case. steps: [{"kind", "tier", "omen", "repeat", "max", "essence"}],
    where essence is the index of the target stat the essence guarantees. slots: (prefixes, suffixes) a rare of this
    base can hold (ModPool.slots)."""

    def __init__(self, pool_one, targets, need, ilvl=82, des_pool=None, seed=None, vaal=None, slots=(3, 3)):
        self.rng = random.Random(seed)
        self.slots = dict(zip(("prefix", "suffix"), slots))
        # Vaal step: {"pool": enchantment ids this base can get, "targets": wanted ids, "socket": weapon/armour}
        self.vaal = vaal or {}
        self.vaal_targets = set(self.vaal.get("targets") or ())
        self.ilvl = ilvl
        self.targets = list(targets)
        self.need = max(1, min(need, len(self.targets) or 1))
        self.want = [target_ids(t) for t in self.targets]
        self.pool = {k: [m for m in pool_one.get(k, []) if m[2] <= ilvl and m[3] > 0] for k in ("prefix", "suffix")}
        self.des = {k: [m for m in (des_pool or {}).get(k, []) if m[2] <= ilvl] for k in ("prefix", "suffix")}
        self._adds = {}
        # essence mod per target: the best allowed tier of that target in the pool
        self.ess = []
        for t, ids in zip(self.targets, self.want):
            kind = t.family.affix.lower()
            ms = [m for m in self.pool[kind] if m[1] in ids]
            self.ess.append((kind, max(ms, key=lambda m: m[2])) if ms else None)

    def adds(self, kind, step_kind, tier):
        key = (kind, step_kind, tier)
        if key not in self._adds:
            mn = TIER_MIN.get(step_kind, {}).get(tier, 0)
            self._adds[key] = eligible(self.pool[kind], self.ilvl, mn) or self.pool[kind]
        return self._adds[key]

    def hits(self, item):
        ids = {m[1] for m in item["mods"]}
        return sum(1 for w in self.want if w & ids)

    def goal(self, item):
        """The route's goal: `need` of the stats, and a wanted Vaal enchantment when some are picked."""
        if self.hits(item) < self.need:
            return False
        return not self.vaal_targets or item.get("ench") in self.vaal_targets

    def _add(self, item, step_kind, tier, side=None, src=None):
        cap = self.slots if item["rarity"] == "rare" else {"prefix": 1, "suffix": 1}
        kinds = [k for k in ("prefix", "suffix") if sum(1 for m in item["mods"] if m[5] == k) < cap[k]]
        if side:
            kinds = [k for k in kinds if k == side]
        groups = set()
        for m in item["mods"]:
            groups |= set(m[4])
        cands = []
        for k in kinds:
            pool = (src or {}).get(k) if src else self.adds(k, step_kind, tier)
            for m in pool or []:
                if not (set(m[4]) & groups):
                    cands.append((m, k))
        if not cands:
            return False
        if src is not None:                # desecration: reveal 3, keep the best (a target if offered)
            picks = self.rng.choices(cands, weights=[max(c[0][3], 0) or 1 for c in cands], k=3)
            want_all = set().union(*self.want) if self.want else set()
            pick = next((p for p in picks if p[0][1] in want_all), picks[0])
        else:
            pick = self.rng.choices(cands, weights=[c[0][3] for c in cands])[0]   # estimated roll weights
        m, k = pick
        item["mods"].append(tuple(m) + (k,))
        return True

    @staticmethod
    def locked(item):
        """Mod ids that can't be removed: the starting fractured mod and reforged (fractured) ones."""
        return {item.get("frac")} | set(item.get("locked", ()))

    def _remove(self, item, side=None):
        lock = self.locked(item)
        free = [i for i, m in enumerate(item["mods"]) if not (side and m[5] != side) and m[1] not in lock]
        if not free:
            return False
        item["mods"].pop(self.rng.choice(free))
        return True

    def apply(self, item, st):
        """One use of a step. Returns False if it can't be used on this item (nothing happens). Sets self._units
        to the number of materials the use took (Reforge: one per mark)."""
        self._units = 1
        k, tier, side = st["kind"], st.get("tier", "Orb"), side_of(st.get("omen"))
        r = item["rarity"]
        n = len(item["mods"])
        if item.get("corrupted"):
            return False                    # nothing works on a corrupted item
        if k == "Vaal":
            # four equally likely outcomes (poe2wiki, 1.0); the Omen of Corruption takes away "no change"
            item["corrupted"] = True
            outs = ["none", "reroll", "enchant", "socket"]
            if (st.get("omen") or "").startswith("Corruption"):
                outs.remove("none")
            o = self.rng.choice(outs)
            if o == "reroll" and r in ("magic", "rare"):
                for _ in range(self.rng.randint(1, 3)):          # up to three mods become new random mods
                    if self._remove(item):
                        self._add(item, "Chaos", "Orb")
            elif o == "enchant" and self.vaal.get("pool"):
                item["ench"] = self.rng.choice(list(self.vaal["pool"]))
            return True
        if k == "Transmutation":
            if r != "normal":
                return False
            item["rarity"] = "magic"
            return self._add(item, k, tier) or True
        if k == "Augmentation":
            if r != "magic" or n >= 2:
                return False
            return self._add(item, k, tier)
        if k == "Regal":
            if r != "magic":
                return False
            item["rarity"] = "rare"
            return self._add(item, k, tier, side) or True
        if k == "Exalted":
            if r != "rare" or n >= sum(self.slots.values()):
                return False
            ok = self._add(item, k, tier, side)
            if st.get("omen", "").startswith("Greater"):
                self._add(item, k, tier)
            return ok
        if k == "Chaos":
            if r != "rare" or not n:
                return False
            if (st.get("omen") or "").startswith("Whittling"):
                lock = self.locked(item)
                cands = [m for m in item["mods"] if m[1] not in lock]
                if not cands:
                    return False
                low = min(m[2] for m in cands)
                lows = [i for i, m in enumerate(item["mods"]) if m[2] == low and m[1] not in lock]
                item["mods"].pop(self.rng.choice(lows))
            elif not self._remove(item, side):
                return False
            self._add(item, k, tier)
            return True
        if k == "Annulment":
            if r not in ("magic", "rare") or not n:
                return False
            return self._remove(item, side)
        if k == "Essence":
            i = st.get("essence", 0) or 0
            e = self.ess[i] if 0 <= i < len(self.ess) else None
            perfect = str(tier).startswith("Perfect")
            if perfect:
                if r != "rare" or not n:
                    return False
                self._remove(item, side)
            else:
                if r != "magic":
                    return False
                item["rarity"] = "rare"
            if e is None:
                return True
            kind, m = e
            groups = set()
            for x in item["mods"]:
                groups |= set(x[4])
            if set(m[4]) & groups or sum(1 for x in item["mods"] if x[5] == kind) >= self.slots[kind]:
                return True                 # can't add (the game would refuse; counted as a wasted try)
            item["mods"].append(tuple(m) + (kind,))
            return True
        if k in ("Reforge", "Upgrade (Forgemark)"):
            if r != "rare" or not n or any(self.locked(item) - {None}):
                return False                # the game refuses Forgemarks on an item with a fractured mod
            want_all = set().union(*self.want) if self.want else set()
            if k == "Reforge":
                marked = [m for m in item["mods"] if m[1] not in want_all]
                if not marked:
                    return False
                item["mods"] = [m for m in item["mods"] if m[1] in want_all]
                item["locked"] = set()
                for m in marked:
                    before = len(item["mods"])
                    self._add(item, k, tier, side=m[5])
                    if len(item["mods"]) > before:
                        item["locked"].add(item["mods"][-1][1])
                self._units = len(marked)
                return True
            # Upgrading Forgemark: one of your stats one tier up (pool tiers this item level allows), fractured
            for i, m in enumerate(item["mods"]):
                lad = sorted([x for x in self.pool[m[5]] if x[0] == m[0]], key=lambda x: -x[2])
                pos = next((j for j, x in enumerate(lad) if x[1] == m[1]), None)
                if pos and any(m[1] in w or lad[pos - 1][1] in w for w in self.want):
                    up = lad[pos - 1]
                    item["mods"][i] = tuple(up) + (m[5],)
                    item["locked"] = {up[1]}
                    return True
            return False
        if k == "Fracturing":
            # a rare with 4+ mods and none fractured: one random mod becomes fractured (can't be removed)
            if r != "rare" or n < 4 or any(self.locked(item) - {None}):
                return False
            item.setdefault("locked", set())
            item["locked"] = set(item["locked"]) | {self.rng.choice(item["mods"])[1]}
            return True
        if k == "Desecrate":
            if r != "rare" or n >= sum(self.slots.values()):
                return False
            return self._add(item, k, tier, side, src=self.des if (self.des["prefix"] or self.des["suffix"])
                             else {"prefix": self.pool["prefix"], "suffix": self.pool["suffix"]})
        return False

    def frac_mod(self, kind, family, tier=1):
        """The pool entry of a fractured mod: tier 1 = the best tier this item level allows."""
        lad = sorted([m for m in self.pool.get(kind, []) if m[0] == family], key=lambda m: -m[2])
        if not lad:
            return None
        return lad[min(max(1, int(tier)), len(lad)) - 1]

    def start_item(self, start):
        """A fresh item: normal, or with a fractured mod as magic (that mod only) or rare (plus `extra` random mods)."""
        if not start or not start.get("frac"):
            return {"rarity": "normal", "mods": []}
        kind, family, tier = start["frac"]
        m = self.frac_mod(kind, family, tier)
        if m is None:
            return {"rarity": "normal", "mods": []}
        item = {"rarity": start.get("rarity", "magic"), "mods": [tuple(m) + (kind,)], "frac": m[1]}
        if item["rarity"] == "rare":
            for _ in range(int(start.get("extra", 0))):
                self._add(item, "Chaos", "Orb")
        return item

    def run(self, steps, trials=3000, safety=500, start=None):
        """Returns {"p": chance the route ends with `need` stats, "uses": [mean uses per step], "hits_after":
        [chance the goal is reached after each step]}. start: see start_item (None = a normal base)."""
        uses = [0.0] * len(steps)
        reached = [0] * len(steps)
        ok = 0
        for _ in range(trials):
            item = self.start_item(start)
            done = False
            for i, st in enumerate(steps):
                if done:
                    reached[i] += 1
                    continue
                rep = st.get("repeat", "Once")
                try:
                    mx = max(1, int(float(st.get("max", 1) or 1))) if rep != "Once" else 1
                except (TypeError, ValueError):
                    mx = 1
                before = self.hits(item)
                for _n in range(min(mx, safety)):
                    if not self.apply(item, st):
                        break
                    uses[i] += self._units
                    h = self.hits(item)
                    if self.goal(item):
                        done = True
                        break
                    if h >= self.need and st.get("kind") != "Vaal":
                        break                   # stats are in: the rest (a Vaal step) is still to come
                    if rep == "Until a stat lands" and h > before:
                        break
                if self.goal(item):
                    done = True
                if done:
                    reached[i] += 1
            if done:
                ok += 1
        return {"p": ok / trials, "uses": [u / trials for u in uses], "hits_after": [r / trials for r in reached],
                "trials": trials}


# ---- best route finder ----
TIERED_STEPS = ("Transmutation", "Augmentation", "Regal", "Exalted", "Chaos")


def route_variants(presets):
    """Every preset as it is and with all its orbs Greater or Perfect: [(label, steps)]. Presets without orbs
    that have tiers appear once."""
    out = []
    for name, steps in presets.items():
        tiered = any(s.get("kind") in TIERED_STEPS for s in steps)
        for tier, tag in (("Orb", ""), ("Greater", " · Greater orbs"), ("Perfect", " · Perfect orbs")):
            if tier != "Orb" and not tiered:
                continue
            new = []
            for s in steps:
                s = dict(s)
                if s.get("kind") in TIERED_STEPS and tier != "Orb":
                    s["tier"] = tier
                new.append(s)
            out.append((name + tag, new))
    return out
