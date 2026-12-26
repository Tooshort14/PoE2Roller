"""
PoE2 affix data and item-text matching. No GUI and no game input here, so it can be tested on its own.

Data: data/PoE2_T1_T2_affixes.csv, the T1 and T2 of every rollable mod, taken from the game files.
Matching: an item copied with Ctrl+Alt+C lists each mod under a header such as
    { Prefix Modifier "Prime" (Tier: 1) - Life }
    +207(200-214) to maximum Life
The affix name ("Prime") identifies the exact tier, so a target matches when the item has a mod of the same
kind (prefix/suffix) whose name is one of the target's allowed names. The few names that two mod families
share on one item type are told apart by the mod text as well.
Without those headers (plain Ctrl+C) it falls back to the mod text and checks each number against the
T1/T2 value ranges.
"""
import csv
import json
import math
import os
import re
import sys
from collections import defaultdict

TIERS = ("T1", "T2")


def data_path():
    base = getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base, "data", "PoE2_T1_T2_affixes.csv")


# ---- text helpers ----
_NUM = r"[+-]?\d+(?:\.\d+)?"
_UNUM = r"\d+(?:\.\d+)?"
_RANGE_RE = re.compile(r"\((%s)-(%s)\)" % (_NUM, _NUM))
_VAL_THEN_RANGE_RE = re.compile(r"%s\(%s-%s\)" % (_UNUM, _NUM, _NUM))
_PLAIN_NUM_RE = re.compile(_UNUM)
_VAL_WITH_RANGE_RE = re.compile(r"(%s)(?:\(%s-%s\))?" % (_UNUM, _NUM, _NUM))
# what the game writes behind a line: "(fractured)", or behind one without a number "— Unscalable Value"
_TAG_RE = re.compile(r"\s*(?:\((fractured|crafted|desecrated|enchant|implicit|rune|augmented|unrevealed)\)|[—–-]\s+Unscalable Value)\s*$", re.I)


def template(line):
    """Mod text with every number or (min-max) range replaced by #, so the data text
    '+(200-214) to maximum Life' and the item text '+207(200-214) to maximum Life' or
    '+207 to maximum Life' all become '+# to maximum life'."""
    s = _TAG_RE.sub("", line.strip())
    s = _VAL_THEN_RANGE_RE.sub("#", s)    # item text: 207(200-214)
    s = _RANGE_RE.sub(lambda m: "-#" if m.group(2)[0] == "-" else "#", s)    # data text: (200-214), (-8--6)
    s = _PLAIN_NUM_RE.sub("#", s)         # plain numbers: 207
    s = re.sub(r"\s+", " ", s)
    return s.lower()


def words(stat):
    """What a stat says, numbers left out, as one key: from the data text ('... / ...') or an item's lines."""
    return frozenset(template(l) for l in (stat.split(" / ") if isinstance(stat, str) else stat))


def data_slots(line):
    """The (low, high) of each number slot in a data line, in order. A fixed number gives (n, n)."""
    out = []
    pos = 0
    tok = re.compile(r"\((%s)-(%s)\)|(%s)" % (_NUM, _NUM, _NUM))
    for m in tok.finditer(line):
        if m.group(3) is not None:
            v = abs(float(m.group(3)))
            out.append((v, v))
        else:
            a, b = abs(float(m.group(1))), abs(float(m.group(2)))
            out.append((min(a, b), max(a, b)))
    return out


def item_values(line):
    """The rolled numbers in an item line (the value before any '(min-max)')."""
    s = _TAG_RE.sub("", line.strip())
    return [abs(float(m.group(1))) for m in _VAL_WITH_RANGE_RE.finditer(s)]


# ---- data ----
class AffixData:
    """rows grouped by item class, then by (affix, family)."""

    def __init__(self, path=None):
        self.path = path or data_path()
        self.classes = defaultdict(dict)     # cls -> {(affix, family): Family}
        self.category = {}                   # cls -> Weapons, Armour, ...
        self.error = None
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                for r in csv.DictReader(f):
                    r = {k: (v[1:] if isinstance(v, str) and v.startswith("'") else v) for k, v in r.items()}
                    self.category.setdefault(r["Item class"], r.get("Category") or "Other")
                    key = (r["Affix"], r["Mod family"])
                    fam = self.classes[r["Item class"]].get(key)
                    if fam is None:
                        fam = self.classes[r["Item class"]][key] = Family(r["Item class"], r["Affix"], r["Mod family"])
                    fam.add(r)
        except Exception as e:
            self.error = f"Could not read {self.path}: {e}"
        for r in load_runes(os.path.join(os.path.dirname(self.path), RUNE_FILE)).get("rows", []):
            r = {k: str(v) for k, v in r.items()}               # rune modifiers: their own families
            key = (r["Affix"], r["Mod family"])
            fam = self.classes[r["Item class"]].get(key)
            if fam is None:
                fam = self.classes[r["Item class"]][key] = Family(r["Item class"], r["Affix"], r["Mod family"])
            fam.add(r)
        # stats only an essence gives (Perfect essences, alloys, Hysteria...): kept apart, only the Craft planner
        # lists them (an orb can never roll them)
        self.essence = load_essence_families(os.path.join(os.path.dirname(self.path), ESSENCE_FILE), self.classes)
        self.desecr = {}                      # stats only the Well of Souls offers: add_des_families()
        # whose lines are whose under each name: {cls: {(affix, name): {words: {families}}}}. One name can be several stats':
        # "Medved's" is 16 rune prefixes, "Fecund" is T1 Life on a belt and T3 flask charges. learn() adds what T1 and T2 lack
        self.named, self.souls = defaultdict(dict), {}
        for cls, fams in self.classes.items():
            for (affix, family), fam in fams.items():
                for r in fam.rows(TIERS):
                    self._name(cls, affix, r["Affix name"], r["Mod"], family)
        # for items whose tier names the data doesn't know (renamed in a patch): every known name, and the
        # line patterns that more than one family of the same affix kind has (those can't tell families apart)
        self.known, self.ambiguous = {}, {}
        for cls, fams in self.classes.items():
            self.known[cls] = {(affix, n) for (affix, _), fam in fams.items() for n in fam.all_names()}
            seen = defaultdict(set)
            for (affix, family), fam in fams.items():
                for t in fam.template_sets():
                    seen[(affix, t)].add(family)
            self.ambiguous[cls] = {k for k, v in seen.items() if len(v) > 1}

    def _name(self, cls, affix, name, stat, family):
        if name:
            self.named[cls].setdefault((affix, name), {}).setdefault(words(stat), set()).add(family)

    def learn(self, pool, extra):
        """Adds every mod an item can show to `named`, not only T1 and T2 ones: the lower tiers, runes, Bloodmarks and the
        Well of Souls, whose names go in `souls` as well."""
        names, sides = {**extra.names, **pool.rune_names}, ("prefix", "suffix")
        for cls, bases in pool.data.items():
            souls = [(k, x) for p in extra.des_pools.get(cls, {}).values() for k in sides for x in p.get(k, [])]
            others = {id(p): p for p in [*bases.values(), *pool.rune_pools.get(cls, {}).values()]}.values()
            blood = [("suffix", x) for key in set(extra.blood_bases.get(cls, {}).values()) for x in extra.blood_pools.get(key, [])]
            mods = {(k, x[0], x[1]) for k, x in souls + blood + [(k, x) for p in others for k in sides for x in p.get(k, [])]}
            for k, family, mid in mods:
                name, stat = (names.get(mid) or ["", ""])[:2]
                self._name(cls, k.title(), name, stat, family)
            self.souls[cls] = {(k.title(), names[x[1]][0]) for k, x in souls if x[1] in names}

    def class_names(self):
        return sorted(self.classes)

    CATEGORY_ORDER = ("Weapons", "Off-hand", "Armour", "Jewellery", "Jewels", "Flasks & charms", "Endgame",
                      "Sanctum relics", "Other")

    def by_category(self):
        """[(category, [item classes])] in a fixed order."""
        out = defaultdict(list)
        for c in self.class_names():
            out[self.category.get(c, "Other")].append(c)
        order = list(self.CATEGORY_ORDER) + sorted(k for k in out if k not in self.CATEGORY_ORDER)
        return [(k, out[k]) for k in order if out.get(k)]

    def families(self, cls, essence=False):
        """The stats of an item type. essence=True adds the ones only an essence gives (after the others)."""
        out = sorted(self.classes.get(cls, {}).values(), key=lambda f: (f.affix, bool(f.rune), f.label().lower()))
        if essence:
            out += sorted(self.essence.get(cls, {}).values(), key=lambda f: (f.affix, f.label().lower()))
            out += sorted(self.desecr.get(cls, {}).values(), key=lambda f: (f.affix, f.label().lower()))
            out += sorted(getattr(self, "blood", {}).get(cls, {}).values(), key=lambda f: f.label().lower())
        return out

    def add_des_families(self, extra):
        """Stats only the Well of Souls offers (Amanamu / Kurgal / Ulaman and other desecrated-only mods), per
        item type, from the desecration pools: listed by the Craft planner only."""
        self.desecr = {}
        for cls, pools in (getattr(extra, "des_pools", None) or {}).items():
            fams = {}
            for one in pools.values():
                for side in ("prefix", "suffix"):
                    affix = "Prefix" if side == "prefix" else "Suffix"
                    for fam_name, mid, lvl, _w, groups in one.get(side, []):
                        key = (affix, fam_name)
                        if key in self.classes.get(cls, {}) or key in fams and any(
                                r["Mod ID"] == mid for r in fams[key].rows(fams[key].tier_names())):
                            continue
                        nm, text = (extra.names.get(mid) or ["", fam_name])[:2]
                        fam = fams.get(key)
                        if fam is None:
                            fam = fams[key] = Family(cls, affix, fam_name)
                            fam.desecrated = True
                            fam.tiers = {}
                        t = f"T{len(fam.tiers) + 1}"
                        fam.add({"Tier": t, "Mod": text, "Item level": str(lvl), "Affix name": nm, "Mod ID": mid,
                                 "Applies to": "Well of Souls", "Tiers in family": "1", "Groups": list(groups)})
                        fam.groups = tuple(sorted(set(fam.groups) | set(groups)))
            if fams:
                self.desecr[cls] = fams

    def add_blood_families(self, extra):
        """Bloodforged stats (a Bloodmark turns a suffix into one at the Reforging Bench), per item type: listed by
        the Craft planner only."""
        self.blood = {}
        for cls, per in (getattr(extra, "blood_bases", None) or {}).items():
            fams = {}
            for key in set(per.values()):
                for fam_name, mid, lvl, _w, groups, facs in extra.blood_pools.get(key, []):
                    k = ("Suffix", fam_name)
                    if k in fams:
                        continue
                    nm, text = (extra.names.get(mid) or ["", fam_name])[:2]
                    fam = fams[k] = Family(cls, "Suffix", fam_name)
                    fam.bloodforged = True
                    fam.tiers = {}
                    fam.add({"Tier": "T1", "Mod": text, "Item level": str(lvl), "Affix name": nm, "Mod ID": mid,
                             "Applies to": "Bloodmark", "Tiers in family": "1", "Groups": list(groups)})
                    fam.groups = tuple(sorted(groups))
            if fams:
                self.blood[cls] = fams

    def families_from_text(self, cls, text, ids=None, essence=False):
        """The stats of this item type that pasted text names, numbers ignored: one line ('+38% to Fire
        Resistance'), several lines, or a whole copied item (its header lines are skipped). A two-line stat
        matches when all its lines are there. ids: only families with a mod in this set (the base's pool).
        Returns [Family] in the order the text names them, each once."""
        lines = []
        for raw in (text or "").replace("\r", "").split("\n"):
            for part in raw.split(" / "):
                part = part.strip()
                if not part or part.startswith(("{", "--", "Item Class:", "Rarity:", "Item Level:", "Requires")):
                    continue
                lines.append(template(part))
        have = set(lines)
        found = []
        for fam in self.families(cls, essence):
            if ids is not None and not (fam.essence or fam.desecrated or fam.bloodforged) and \
                    not any(r["Mod ID"] in ids for r in fam.rows(TIERS)):
                continue
            sets = fam.template_sets(fam.tier_names())
            hits = [s for s in sets if s and s <= have]
            if hits:
                first = min(lines.index(t) for t in max(hits, key=len))
                found.append((first, -max(len(h) for h in hits), fam, max(hits, key=len)))
        found.sort(key=lambda x: (x[0], x[1]))
        multi = [h for _f, n, _fm, h in found if n < -1]
        out, used = [], set()
        for first, neg, fam, hit in found:
            key = (fam.affix, fam.family)
            if key in used:
                continue
            # a one-line stat that is only part of a two-line stat already matched on the same lines: skip it
            if neg == -1 and any(hit <= h for h in multi):
                continue
            used.add(key)
            out.append(fam)
        return out

    def family(self, cls, affix, family, essence=False):
        if cls not in self.classes:                       # a saved stat of a class a patch renamed or split
            for new in CLASS_RENAMES.get(cls, ()):
                found = self.family(new, affix, family, essence)
                if found:
                    return found
        if essence and (affix, family) in self.essence.get(cls, {}) and (affix, family) not in self.classes.get(cls, {}):
            return self.essence[cls][(affix, family)]
        if essence and (affix, family) in self.desecr.get(cls, {}) and (affix, family) not in self.classes.get(cls, {}):
            return self.desecr[cls][(affix, family)]
        bl = getattr(self, "blood", {}).get(cls, {})
        if essence and (affix, family) in bl and (affix, family) not in self.classes.get(cls, {}):
            return bl[(affix, family)]
        fams = self.classes.get(cls, {})
        if not any(k[1] == family for k in fams):
            family = next((f for f in FAMILY_RENAMES.get(family, ()) if any(k[1] == f for k in fams)), family)
        # a saved stat whose mod moved between prefix and suffix in a patch (1.0: caster gem levels)
        return fams.get((affix, family)) or fams.get(({"Prefix": "Suffix", "Suffix": "Prefix"}.get(affix), family))


class Family:
    essence = False                           # True: only an essence gives this stat (see load_essence_families)
    desecrated = False                        # True: only the Well of Souls offers it (AffixData.add_des_families)
    bloodforged = False                       # True: only a Bloodmark gives it (AffixData.add_blood_families)
    essences = ()                             # those essences, best first
    groups = ()                               # its mod groups (essence stats: from the essence data)

    def tier_names(self):
        return tuple(self.tiers) if (self.essence or self.desecrated or self.bloodforged) else TIERS

    def __init__(self, cls, affix, family):
        self.cls, self.affix, self.family = cls, affix, family
        self.tiers = {t: [] for t in TIERS}   # tier -> rows (one per base variant)
        self.applies = set()
        self.count = 0

    @property
    def rune(self):
        """The socket-bound rune that lets this mod roll ("Uhtred's Sidereus"), or ''."""
        a = next(iter(self.applies), "")
        return a[len("Rune: "):] if a.startswith("Rune: ") else ""

    def add(self, r):
        self.tiers.setdefault(r["Tier"], []).append(r)
        self.applies.add(r["Applies to"])
        try:
            self.count = max(self.count, int(float(r["Tiers in family"])))
        except Exception:
            pass

    def text(self, tier="T1"):
        rows = self.tiers.get(tier) or []
        return rows[0]["Mod"] if rows else ""

    def ilvl(self, tier="T1"):
        rows = self.tiers.get(tier) or []
        return rows[0]["Item level"] if rows else ""

    def label(self):
        """The stat with its numbers taken out, for lists: '+# to maximum Life'."""
        t = self.text("T1") or self.text("T2")
        return _RANGE_RE.sub("#", t)

    def names(self, tiers):
        return {r["Affix name"] for t in tiers for r in self.tiers.get(t, []) if r["Affix name"]}

    def all_names(self):
        return self.names(TIERS)

    def one_name(self):
        """The names that T1 and T2 share although their numbers differ (rune stats): they can't tell the tier."""
        texts = [{(r["Affix name"], r["Mod"]) for r in self.rows((t,))} for t in TIERS]
        return {n for n in self.names(("T1",)) & self.names(("T2",)) if len({frozenset(m for a, m in t if a == n) for t in texts}) > 1}

    def template_sets(self, tiers=TIERS):
        """The line patterns of each tier row: {frozenset({'+# to level of all spell skills'})}."""
        return {words(r["Mod"]) for r in self.rows(tiers)}

    def rows(self, tiers):
        return [r for t in tiers for r in self.tiers.get(t, [])]

    def applies_text(self):
        return "All" if self.applies == {"All"} else ", ".join(sorted(self.applies))


# ---- item text ----
# item classes renamed or split by a patch: old name (in saved settings) -> new names, first match wins
CLASS_RENAMES = {"Shields": ("Tower Shields", "Crest Shields", "Targes")}     # 1.0
# mod families renamed by a patch (saved stats keep loading)
FAMILY_RENAMES = {                                                 # 1.0
    "LocalBaseCriticalStrikeChance": ("LocalCriticalStrikeChance",),             # now increased local crit
    "WeaponSpellDamage": ("StaffMoreSpellDamage", "WandMoreSpellDamage", "FocusMoreSpellDamage"),
    "WeaponSpellDamageAndMana": ("StaffMoreSpellDamageManaHybrid", "WandMoreSpellDamageManaHybrid"),
    "FireDamageWeaponPrefix": ("DamageGainedAsFire",), "ColdDamageWeaponPrefix": ("DamageGainedAsCold",),
    "LightningDamageWeaponPrefix": ("DamageGainedAsLightning",),
}
# one stat that became two: what was its T2 (0.18.0 and before: "Leech Life faster" was T2 of "... slower")
FAMILY_SPLITS = {"decay:LeechAndLeechSpeed": "decay:DecayInfluenceFasterLeech1"}
_HEADER_RE = re.compile(r'\{\s*((?:[A-Za-z]+\s+)*?)(Prefix|Suffix)\s+Modifier\s+"([^"]*)"(?:\s*\(Tier:\s*(\d+)\))?', re.I)
# Any "{ ... Modifier ... }" header: the game's Advanced Mod Descriptions are on, even with no tiers
# (uniques: "{ Unique Modifier — Speed }", "{ Implicit Modifier }").
_ANY_HEADER_RE = re.compile(r'^\{\s*([A-Za-z ]*?)\s*Modifier\b\s*(?:[—–-]\s*([^}]*?))?\s*\}', re.I)
# A rolled number with its range, as Advanced Mod Descriptions show it: 25(15-25)
_ROLL_RE = re.compile(r'([+-]?\d+(?:\.\d+)?)\(([+-]?\d+(?:\.\d+)?)\s*[-–]\s*([+-]?\d+(?:\.\d+)?)\)')


def roll_quality(lines):
    """How high the rolled numbers sit in their ranges, 0.0 (lowest) to 1.0 (highest), averaged over every
    number shown with a range. None if the lines show no ranges (fixed values, or no Advanced Mod Descriptions)."""
    fr = []
    for l in lines or ():
        for v, lo, hi in _ROLL_RE.findall(l):
            v, lo, hi = float(v), float(lo), float(hi)
            fr.append(1.0 if hi == lo else max(0.0, min(1.0, (v - lo) / (hi - lo))))
    return sum(fr) / len(fr) if fr else None


def plain_line(line):
    """A mod line without the ranges: '25(15-25)% increased Movement Speed' -> '25% increased Movement Speed'."""
    return _ROLL_RE.sub(lambda m: m.group(1), line)


def tier_of(mod):
    """A mod's tier (1 = best) from analyze_item; the game's own number where the app has no list of its tiers. None: neither says it."""
    return mod["tier"] or int(mod.get("game_tier") or 0) or None


def parse_item(text):
    """Pull what the matcher needs from copied item text."""
    lines = [l.rstrip() for l in (plain_copy(text) or "").replace("\r", "").split("\n")]
    info = {"item_class": "", "rarity": "", "name": "", "blocks": [], "lines": [], "advanced": False,
            "described": False, "other": []}
    for i, l in enumerate(lines):
        if l.startswith("Item Class:"):
            raw = l.split(":", 1)[1].strip()
            info["item_class"] = raw
        elif l.startswith("Rarity:"):
            info["rarity"] = l.split(":", 1)[1].strip()
            if i + 1 < len(lines):
                info["name"] = lines[i + 1].strip()
    cur = None
    for l in lines:
        m = _HEADER_RE.search(l)
        if m:
            cur = {"affix": m.group(2).title(), "name": m.group(3), "lines": [],
                   "flags": m.group(1).strip().lower(), "game_tier": m.group(4)}
            info["blocks"].append(cur)
            info["advanced"] = info["described"] = True
            continue
        a = _ANY_HEADER_RE.match(l.strip())
        if a:
            # a mod with no tier (unique, implicit...): kept apart, never a prefix or suffix
            info["described"] = True
            cur = {"affix": (a.group(1) or "").strip().title() or "Other", "name": "", "lines": [],
                   "flags": "", "game_tier": None, "label": (a.group(2) or "").strip()}
            info["other"].append(cur)
            continue
        if l.startswith("--------") or l.startswith("{"):
            cur = None
            continue
        t = l.strip()
        if not t or (t.startswith("(") and t.endswith(")")):
            continue
        if cur is not None:
            cur["lines"].append(t)
        info["lines"].append(t)
    return info


class Target:
    """One wanted stat: a mod family and the tiers that count (T1, or T1 and T2)."""

    def __init__(self, family, tiers):
        self.family = family
        self.tiers = tuple(tiers)

    def describe(self):
        t = "T1" if self.tiers == ("T1",) else "T1 or T2"
        return f"{t}  {self.family.affix.lower()}:  {self.family.label()}"

    def to_json(self):
        return {"cls": self.family.cls, "affix": self.family.affix, "family": self.family.family,
                "tiers": [t for t in self.tiers if self.family.rows((t,))] or list(self.tiers)}


def _templates(rows):
    out = set()
    for r in rows:
        for part in r["Mod"].split(" / "):
            out.add(template(part))
    return out


def _fits(stat, lines, over=False):
    """Do an item's lines have this stat, with every number inside the ranges of the data text (over: or above them)?"""
    for part in stat.split(" / "):
        slots = data_slots(part)
        for l in lines:
            vals = item_values(l) if template(l) == template(part) else ()
            if len(vals) == len(slots) and all(lo - 1e-9 <= v and (over or v <= hi + 1e-9) for v, (lo, hi) in zip(vals, slots)):
                break
        else:
            return False
    return True


def target_hit(target, info, data=None):
    """True if the parsed item has this target's mod at an allowed tier.
    data: AffixData, which knows whose a name is: when several stats share it, the lines tell them apart. A name it
    doesn't know (a tier renamed by a patch) still counts when the game's own tier number is allowed and the lines are
    exactly this stat's (and no other stat of the class has the same lines)."""
    fam, cls = target.family, target.family.cls
    rows = fam.rows(target.tiers)
    if not rows:
        return False
    if info["advanced"]:
        names, one_name = fam.names(target.tiers), fam.one_name()
        top = max(int(t[1:]) for t in target.tiers)
        for b in info["blocks"]:
            if b["affix"] != fam.affix:
                continue
            key, said, tier = (fam.affix, b["name"]), words(b["lines"]), int(b.get("game_tier") or 0)
            if b["name"] not in names:
                if not data or key in data.known.get(cls, ()) or said not in fam.template_sets() \
                        or (fam.affix, said) in data.ambiguous.get(cls, ()):
                    continue
                if key not in data.souls.get(cls, ()) and fam.family not in data.named[cls].get(key, {}).get(said, {fam.family}):
                    continue                          # a name it knows as another stat's: a Bloodmark's block chance
                # the Well of Souls has its own version of some stats, better or worse than the tiers here: its numbers tell
                if any(_fits(r["Mod"], b["lines"], over=True) for r in rows) if key in data.souls.get(cls, ()) else 0 < tier <= top:
                    return True
                continue
            whose = data.named[cls].get(key, {}) if data else {}
            if said in whose:
                if fam.family not in whose[said]:
                    continue
            elif len(set().union(*whose.values())) > 1 and not said & _templates(rows):
                continue                              # lines the data words differently: one in common will do
            # rune stats have one name for all their tiers ("of the Hunt" is +1 and +2 to Projectile Skills): the game's tier
            # number tells them apart, or without one the rolled numbers
            if b["name"] in one_name and not (tier <= top if tier else any(_fits(r["Mod"], b["lines"]) for r in rows)):
                continue
            return True
        return False
    # plain text: same wording and every number of the first line inside an allowed tier's range (the game adds equal
    # lines of two mods up, so the other lines only have to be there)
    said = words(info["lines"])
    for r in rows:
        parts = r["Mod"].split(" / ")
        first = template(parts[0])
        slots = data_slots(parts[0])
        if not words(parts) <= said:
            continue
        for l in info["lines"]:
            if template(l) != first:
                continue
            vals = item_values(l)
            if len(vals) == len(slots) and all(lo - 1e-9 <= v <= hi + 1e-9 for v, (lo, hi) in zip(vals, slots)):
                return True
    return False


def check_item(targets, text, data=None):
    """Returns (info, hits): hits is the list of targets that the item has."""
    info = parse_item(text)
    return info, [t for t in targets if target_hit(t, info, data)]


# ---- roll cost estimate ----
RUNE_FILE = "PoE2_rune_mods.json"
_RUNE_CACHE = {}


ESSENCE_FILE = "PoE2_essences.json"
BLOOD_FILE = "PoE2_bloodforged.json"
# essence mods that are not stats you would aim for
_ESSENCE_SKIP = {"AbyssTargetMod"}


def load_essence_families(path, classes):
    """{item class: {(affix, family): Family}} for the stats only an essence gives on that item type: Perfect
    essences, alloys and specials (Hysteria, Horror...), and lesser/normal/greater ones whose stat can't roll on
    that type. Tiers T1, T2... go from the strongest essence down; "Affix name" is the essence."""
    try:
        with open(path, encoding="utf-8") as f:
            ess = json.load(f).get("essences", {})
    except (OSError, ValueError):
        return {}
    found = defaultdict(lambda: defaultdict(dict))     # cls -> (affix, family) -> mod id -> (row, essence)
    for name, e in ess.items():
        for cls, rows in (e.get("classes") or {}).items():
            for row in rows:
                if len(row) > 7 or row[2] in _ESSENCE_SKIP:
                    continue                            # "one of 3" isn't guaranteed
                affix = "Prefix" if row[0] == "prefix" else "Suffix"
                if (affix, row[2]) in classes.get(cls, {}):
                    continue                            # an orb can roll it too: a normal stat
                found[cls][(affix, row[2])].setdefault(row[1], []).append((row, name, e.get("tier", "")))
    out = defaultdict(dict)
    order = {"Perfect": 0, "Special": 0, "Alloy": 0, "Greater": 1, "Normal": 2, "Lesser": 3}
    for cls, fams in found.items():
        for (affix, family), by_id in fams.items():
            fam = Family(cls, affix, family)
            fam.essence = True
            tiers = sorted(by_id.values(), key=lambda v: (-v[0][0][3], min(order.get(t, 4) for _r, _n, t in v)))
            fam.tiers = {}
            names = []
            for i, rows in enumerate(tiers):
                row = rows[0][0]
                ess_names = sorted({n for _r, n, _t in rows}, key=lambda n: (order.get(
                    next(t for _r, nn, t in rows if nn == n), 4), n))
                names += [n for n in ess_names if n not in names]
                text = re.sub(r"(?<=[a-z])(?=[+(]\d|\(\d)", " / ", row[5].replace("\u2014", "-"))
                fam.add({"Tier": f"T{i + 1}", "Mod": text,
                         "Item level": str(row[3]), "Affix name": ess_names[0], "Mod ID": row[1],
                         "Applies to": "Essence", "Tiers in family": str(len(tiers)), "Groups": list(row[4])})
                fam.groups = tuple(sorted(set(fam.groups) | set(row[4])))
            fam.essences = tuple(names)
            out[cls][(affix, family)] = fam
    return out


def load_runes(path):
    """data/PoE2_rune_mods.json (tools/build_rune_mods.py): socket-bound runes that add a mod pool. {} if missing."""
    if path not in _RUNE_CACHE:
        try:
            import json
            with open(path, "r", encoding="utf-8") as f:
                _RUNE_CACHE[path] = json.load(f)
        except Exception:
            _RUNE_CACHE[path] = {}
    return _RUNE_CACHE[path]


_RUNE_LINE_RE = re.compile(r"Can roll (\w+) modifiers", re.I)


def rune_kind_of(text):
    """'Chronomancy' when a copied item has a rune in it that lets it roll Chronomancy modifiers, else ''."""
    m = _RUNE_LINE_RE.search(text or "")
    return m.group(1).title() if m else ""


def pool_path():
    base = getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base, "data", "PoE2_mod_pool.json")


class ModPool:
    """Which mods can roll on each base, from data/PoE2_mod_pool.json:
    {"pools": {item class: {key: {"prefix": [[family, mod id, item level, weight, [groups]], ...], "suffix": [...]}}},
     "bases": {item class: [[base name, group, drop level, pool key], ...]}}  (groups: armour type, spell element...)
    data[item class][base name] is that base's pool. The game files only say whether a mod can roll (weight 1/0);
    the real weights are hidden."""

    def __init__(self, path=None, weights_path=None, tier_alpha=None):
        self.path = path or pool_path()
        self.data, self.info, self.error = {}, {}, None
        self.weighted = {}              # (item class, base) -> Craft of Exile item type whose weights are used
        self.weight_source = ""
        self._wtables = {}
        try:
            import json
            with open(self.path, "r", encoding="utf-8") as f:
                raw = json.load(f)
            for cls, blist in raw.get("bases", {}).items():
                pools = raw["pools"].get(cls, {})
                self.data[cls] = {}
                self.info[cls] = {}
                for name, group, lvl, key in blist:
                    if key in pools:
                        self.data[cls][name] = pools[key]
                        self.info[cls][name] = (group, lvl)
        except Exception as e:
            self.error = f"Could not read {self.path}: {e}"
        self.tier_alpha = tier_alpha if tier_alpha is not None else TIER_ALPHA
        if self.tier_alpha is None:
            try:
                import json as _j
                with open(os.path.join(os.path.dirname(self.path), CALIBRATION_FILE), encoding="utf-8") as f:
                    self.tier_alpha = _j.load(f)
            except (OSError, ValueError):
                self.tier_alpha = 1.0             # no calibration file: Craft of Exile's weights as they are
        self._apply_weights(weights_path or os.path.join(os.path.dirname(self.path), "PoE2_mod_weights.json"))
        raw = load_runes(os.path.join(os.path.dirname(self.path), RUNE_FILE))
        self.runes = raw.get("runes", {})          # rune name -> {"tag", "kind", "goes_in", "classes"}
        self.rune_pools = raw.get("pools", {})     # item class -> rune name -> {"prefix": [...], "suffix": [...]}
        self.rune_names = raw.get("names", {})     # mod id -> [affix name, text]
        self._rune_cache = {}

    def _apply_weights(self, path):
        """Use estimated roll weights (data/PoE2_mod_weights.json, built by tools/build_coe_weights.py) where
        they exist. A mod the estimates miss gets the median weight of its own mod type in that pool, or the
        pool's median. Bases without estimates keep weight 1 for every allowed mod (all tiers equally likely)."""
        try:
            import json
            with open(path, "r", encoding="utf-8") as f:
                raw = json.load(f)
        except Exception:
            return
        self.weight_source = raw.get("source", "")
        self._wtables = raw.get("weights", {})      # Craft of Exile type -> {mod id: weight}
        cache = {}

        def median(xs):
            xs = sorted(xs)
            return xs[len(xs) // 2] if xs else 1000

        for cls, plan in raw.get("plan", {}).items():
            for base, pool in self.data.get(cls, {}).items():
                t = plan.get(self.info[cls][base][0])
                table = raw.get("weights", {}).get(t)
                if not table:
                    continue
                key = (id(pool), t)
                if key not in cache:
                    new = {}
                    for kind in ("prefix", "suffix"):
                        rows = pool.get(kind, [])
                        known = [table[m[1]] for m in rows if m[1] in table and m[3] > 0]
                        by_fam = {}
                        for m in rows:
                            if m[1] in table:
                                by_fam.setdefault(m[0], []).append(table[m[1]])
                        out = []
                        for m in rows:
                            w = 0 if m[3] <= 0 else table.get(m[1]) or median(by_fam.get(m[0]) or known)
                            out.append([m[0], m[1], m[2], w, m[4]] + list(m[5:]))
                        new[kind] = flatten_tiers(out, self.tier_alpha)
                    for k, v in pool.items():
                        new.setdefault(k, v)
                    cache[key] = new
                self.data[cls][base] = cache[key]
                self.weighted[(cls, base)] = t

    def runes_for(self, cls):
        """The runes that add a mod pool to this item type, in a fixed order."""
        return sorted(self.rune_pools.get(cls, {}))

    def rune_named(self, kind):
        """'Chronomancy' -> "Uhtred's Sidereus" ('' if unknown)."""
        return next((n for n, r in self.runes.items() if r.get("kind", "").lower() == (kind or "").lower()), "")

    def with_rune(self, cls, base, rune):
        """The base's pool plus a socket-bound rune's mods (when the rune fits the item type), else the base's pool.
        The game files give every rune mod weight 1 like all mods. Craft of Exile's beta tables (keyed by the game's
        mod ids: claws, daggers, flails, axes, swords) estimate Thrud's Destruction mods, and those are used. Every
        other rune mod gets the median weight of its kind on the base: as likely as a typical mod (an estimate)."""
        pool = self.data.get(cls, {}).get(base)
        extra = self.rune_pools.get(cls, {}).get(rune or "")
        if pool is None or not extra:
            return pool
        key = (cls, base, rune)
        if key not in self._rune_cache:
            t = self.weighted.get((cls, base)) or ""
            known = self._wtables.get(t, {}) if t.startswith("beta:") else {}    # keyed by game mod id: exact
            out = {}
            for kind in ("prefix", "suffix"):
                rows = list(pool.get(kind, []))
                ws = sorted(m[3] for m in rows if m[3] > 0)
                w = ws[len(ws) // 2] if ws else 1
                for m in extra.get(kind, []):
                    if m[5] is None or base in m[5]:
                        rows.append([m[0], m[1], m[2], known.get(m[1]) or w, m[4]])
                out[kind] = rows
            for k, v in pool.items():
                out.setdefault(k, v)
            self._rune_cache[key] = out
        return self._rune_cache[key]

    def rune_estimated(self, cls, base, rune):
        """True when Craft of Exile has weights for this rune's mods on this base (not just the typical-mod guess)."""
        t = self.weighted.get((cls, base)) or ""
        table = self._wtables.get(t, {}) if t.startswith("beta:") else {}
        rows = [m for k in ("prefix", "suffix") for m in self.rune_pools.get(cls, {}).get(rune or "", {}).get(k, [])]
        return bool(rows) and all(m[1] in table for m in rows if m[5] is None or base in m[5])

    def is_weighted(self, cls, base):
        return (cls, base) in self.weighted

    def family_groups(self, fam):
        """Mod groups of a stat family (an item never holds two mods of one group), a rune's stats included. A stat that
        isn't in the pool (essence only and so on) counts as its own group."""
        cache = self.__dict__.setdefault("_groups", {})
        if fam.cls not in cache:
            cache[fam.cls] = {m[1]: frozenset(m[4]) for pool in [*self.rune_pools.get(fam.cls, {}).values(),
                                                                 *self.data.get(fam.cls, {}).values()]
                              for k in ("prefix", "suffix") for m in pool.get(k, [])}
        ids = target_ids(Target(fam, TIERS))
        out = frozenset().union(*(cache[fam.cls].get(i, frozenset()) for i in ids))
        return out or frozenset([(fam.affix, fam.family)])

    def _stats(self):
        """data/PoE2_base_stats.json: what the bases themselves have ({} when it can't be read)."""
        stats = self.__dict__.get("_base_stats")
        if stats is None:
            try:
                import json
                with open(os.path.join(os.path.dirname(pool_path()), "PoE2_base_stats.json"), encoding="utf-8") as f:
                    stats = json.load(f)
            except Exception:
                stats = {}
            self._base_stats = stats
        return stats

    def tiers_of(self, fam):
        """Every mod id of a stat on its item type, the highest item level first: all its tiers, not only T1 and T2."""
        side = fam.affix.lower()
        pools = [*self.data.get(fam.cls, {}).values(), *self.rune_pools.get(fam.cls, {}).values()]
        level = {m[1]: m[2] for pool in {id(p): p for p in pools}.values() for m in pool.get(side, []) if m[0] == fam.family}
        return sorted(level, key=lambda i: -level[i])

    def slots(self, cls, base=""):
        """(prefixes, suffixes) a rare of this type can hold: 3 and 3, a jewel or tablet 2 and 2, changed by what the
        base itself says ("+1 Prefix Modifier allowed", data/PoE2_base_stats.json)."""
        return mod_slots(cls, " ".join((self._stats().get(base) or {}).get("imp") or []))

    def own_lines(self, cls, base=""):
        """The lines of the item itself that every item of this base has, with the base's own numbers, as the game writes
        them: 'Physical Damage: 45-75', 'Requires: Level 79, 163 Dex'. Its mods can raise the numbers, never take a line
        away. A tuple is one of several: ("", "Requires: Level 1") for a line only some have. "#": any level. Without a
        base: the lines all bases of the type have."""
        if base:
            stats = self._stats().get(base) or {}
            kinds = [_own_lines(cls, {**v, "gs": stats.get("gs")}) for v in stats.get("var") or [stats]]
            return kinds[0] if len(kinds) == 1 else _one_name(kinds)
        every = [self.own_lines(cls, b) for b in self.data.get(cls, {})]
        if not every:
            return []
        label = _line_label
        out = [l for l in every[0] if label(l) != "Requires" and all(label(l) in map(label, lines) for lines in every)]
        skills = [[x for l in lines if l not in out for x in (l if isinstance(l, tuple) else (l,)) if x.startswith("Grants Skill")]
                  for lines in every]
        if any(skills):                                             # which one is up to the base
            out.append(tuple(dict.fromkeys(([] if all(skills) else [""]) + [x for one in skills for x in one])))
        level = ("", "Requires: Level 1")
        return out + ([level] if level not in out and any("Requires" in str(l) for lines in every for l in lines) else [])

    def implicits(self, base):
        """[(lines, tags)] of the base's implicit mods: (["+(20-30)% to Cold Resistance"], "elemental cold resistance"). []
        for a name with several bases, like the three Two-Stone Rings: which one it is only shows on the item."""
        stats = self._stats().get(base) or {}
        texts = [] if stats.get("imv") else stats.get("imp") or []
        return [([re.sub(r"\[(?:[^\]|]*\|)?([^\]]*)\]", r"\1", l) for l in text.split("\n")], tags)
                for text, tags in zip(texts, stats.get("imt") or [""] * len(texts))]

    def own_mods(self, cls):
        """The implicit mods that the bases of an item type have: {"+(20-30)% to Cold Resistance"}, one of two lines with " / " between them. Of several
        bases with one name only one's."""
        return {" / ".join(re.sub(r"\[(?:[^\]|]*\|)?([^\]]*)\]", r"\1", l).strip() for l in text.split("\n"))
                for base in self.data.get(cls, {}) for text in (self._stats().get(base) or {}).get("imp") or []}

    def variants(self, cls):
        """Base names of an item type, grouped (armour type etc.), best bases first in each group."""
        return list(self.data.get(cls, {}))

    def group(self, cls, base):
        return self.info.get(cls, {}).get(base, ("", 0))[0]

    def level(self, cls, base):
        return self.info.get(cls, {}).get(base, ("", 0))[1]

    def best_variant(self, cls, targets, rune=""):
        """The highest-level base whose pool (with the rune's mods, if any) has every target's mods."""
        vs = sorted(self.variants(cls), key=lambda b: -self.level(cls, b))
        for v in vs:
            pool = self.with_rune(cls, v, rune) if rune else self.data[cls][v]
            ids = {m[1] for t in ("prefix", "suffix") for m in pool[t]}
            if all(target_ids(t) & ids for t in targets):
                return v
        return vs[0] if vs else ""


# How much of Craft of Exile's gap between a stat's tiers to keep (1 = all of it, 0 = every tier equally likely).
# Their estimates make top tiers 10-20x rarer than low ones; counts of listed rares (item level 82+, 2026-12-19:
# wands' "more Spell Damage" T1 818, T2 941, T3 1846, T4 1203, T5 1122, T6 677 listed) show nothing like that.
TIER_ALPHA = None              # None = data/PoE2_tier_calibration.json (default + measured families); a number = all
CALIBRATION_FILE = "PoE2_tier_calibration.json"


def flatten_tiers(rows, alpha):
    """Weights with the ratio between a family's tiers raised to `alpha` (a number, or {"default", "families"}),
    keeping each family's total weight (so the chance to roll the stat at all is unchanged; only which tier it
    lands on moves)."""
    if isinstance(alpha, dict):
        fams, dflt = alpha.get("families", {}), alpha.get("default", 1.0)
        a_of = lambda fam: fams.get(fam, dflt)
    else:
        if alpha is None or alpha >= 0.999:
            return rows
        a_of = lambda fam: alpha
    fam_tot, fam_new = {}, {}
    for m in rows:
        if m[3] > 0:
            fam_tot[m[0]] = fam_tot.get(m[0], 0) + m[3]
            fam_new[m[0]] = fam_new.get(m[0], 0) + m[3] ** a_of(m[0])
    out = []
    for m in rows:
        if m[3] > 0 and fam_new.get(m[0]):
            w = (m[3] ** a_of(m[0])) * fam_tot[m[0]] / fam_new[m[0]]
            out.append([m[0], m[1], m[2], w] + list(m[4:]))
        else:
            out.append(list(m))
    return out


_SLOT_LINE = re.compile(r"([+-]\d+) (Prefix|Suffix) Modifiers? allowed", re.I)


def req_text(req):
    """'Requires: Level 80, 63 Str, 63 Dex' from [level, str, dex, int]."""
    if not req or not any(req):
        return ""
    parts = ([f"Level {req[0]}"] if req[0] else []) + [f"{v} {n}" for v, n in zip(req[1:], ("Str", "Dex", "Int")) if v]
    return "Requires: " + ", ".join(parts)


TWO_ELEMENTS = "Elemental Damage: 3-7 (fire), 2-37 (lightning)"           # a weapon that deals damage of two elements
_NO_LEVEL = ("Jewels", "Relics", "Tablet", "Waystones")                   # these never say "Requires: Level 64"


def _line_label(line):
    """What an own line is about: "Energy Shield". A skill or a line only some items have stands for itself."""
    if isinstance(line, tuple):
        names = {x.split(":")[0] for x in line}
        return names.pop() if len(names) == 1 else line
    return line if line.startswith("Grants Skill") else line.split(":")[0]


def _one_name(kinds):
    """The own lines of several bases with one name: a line they don't all have in the same words is one of several."""
    out = []
    for name in dict.fromkeys(_line_label(l) for lines in kinds for l in lines):
        found = [next((l for l in lines if _line_label(l) == name), "") for lines in kinds]
        texts = tuple(dict.fromkeys(x for l in found for x in (l if isinstance(l, tuple) else (l,))))
        out.append(texts if len(texts) > 1 else texts[0])
    return out


def _own_lines(cls, stats):
    """ModPool.own_lines for one base's entry in data/PoE2_base_stats.json."""
    out, d = [], stats.get("def") or {}
    if stats.get("wpn"):
        low, high, crit, ms = stats["wpn"]
        parts, rest = {}, 1.0
        for k, v in (stats.get("el") or {}).items():               # 30: that much % of it, [28, 64]: on top, or both
            lo, hi, share = (list(v) + [0])[:3] if isinstance(v, list) else (0, 0, v)
            parts[k] = low * share / 100 + lo, high * share / 100 + hi
            rest -= share / 100
        if rest > 0 and high:
            out.append(f"Physical Damage: {low * rest:.0f}-{high * rest:.0f}")
        said = {k: f"{a:.0f}-{b:.0f} ({k.lower()})" for k, (a, b) in parts.items()}
        if "Chaos" in said:
            out.append("Chaos Damage: " + said.pop("Chaos"))
        # fire, cold and lightning get one line, called Elemental Damage as soon as there are two: a mod can bring another
        both = "Elemental Damage: " + ", ".join(said[k] for k in ("Fire", "Cold", "Lightning") if k in said)
        if len(said) == 1:
            out.append((*(f"{k} Damage: {v}" for k, v in said.items()), both + ", 2-3 (other)"))
        else:
            out.append(both if said else ("", TWO_ELEMENTS))
        if crit:
            out.append(f"Critical Hit Chance: {crit / 100:.2f}%")
        out.append(f"Attacks per Second: {1000 / ms:.2f}")
        if cls == "Crossbows":
            out.append("Reload Time: 0.80")
    if stats.get("blk"):
        out.append(f"Block chance: {stats['blk']}%")
    out += [f"{label}: {v}" for label, v in (("Armour", d.get("ar")), ("Evasion Rating", d.get("ev")), ("Energy Shield", d.get("es")),
                                             ("Runic Ward", stats.get("wd")), ("Spirit", 100 if cls == "Sceptres" else 0)) if v]
    req = stats.get("req") or [0]
    if req[0] > 1 or any(req[1:]):
        out.append(req_text(req))
    elif cls not in _NO_LEVEL:
        out.append(("", "Requires: Level 1"))                       # its mods bring the line: most need a level
    if cls in ("Life Flasks", "Mana Flasks", "Charms"):             # a line ends at a number that a mod changed
        kind = cls.split()[0]
        out += [("Lasts # Seconds", "Lasts #") if cls == "Charms" else (f"Recovers # {kind} over # Seconds", "Recovers #"),
                ("Consumes # of # Charges on use", "Consumes #"), "Currently has # Charges"]
    for names in stats.get("gs") or []:                             # "Grants Skill: Level 18 Skeletal Warrior Minion"
        skills = tuple("Grants Skill: " + n for n in names)
        out.append(skills if len(skills) > 1 else skills[0])
    if cls == "Belts":                                              # an implicit the files don't name: the belt rolls how many
        out.append(("Has 1 Charm Slot", "Has 2 Charm Slots", "Has 3 Charm Slots"))
    return out


def mod_slots(cls, text=""):
    """(prefixes, suffixes) a rare can hold, from its item type and the lines on it or its base. Sources:
    docs/crafting_mechanics.md, "Item rules"."""
    n = 2 if cls in ("Jewels", "Tablet") else 3
    room = {"prefix": n, "suffix": n}
    for by, side in _SLOT_LINE.findall(text or ""):
        room[side.lower()] += int(by)
    return max(0, room["prefix"]), max(0, room["suffix"])


def target_ids(target):
    return {r["Mod ID"] for r in target.family.rows(target.tiers)}


CHAOS_TIERS = {"Orb": 0, "Greater": 35, "Perfect": 50}   # minimum modifier level of the added mod


def number(text):
    """A number somebody typed: "27.5", "27,5", "0,125" and "1,234.5" all work. Anything else is a ValueError."""
    t = re.sub(r"\s", "", str(text))
    if "," in t and "." in t:                                      # the last one is the decimal point
        t = t.replace(".", "").replace(",", ".") if t.rfind(",") > t.rfind(".") else t.replace(",", "")
    elif "," in t:
        t = t.replace(",", "" if re.fullmatch(r"[+-]?[1-9]\d{0,2}(?:,\d{3})+", t) else ".")
    if not re.fullmatch(r"[+-]?(?:\d+\.?\d*|\.\d+)(?:e[+-]?\d+)?", t, re.I):
        raise ValueError(f"not a number: {text!r}")
    return float(t)


def plain_copy(text):
    """A copied item without the sentence the game puts above the name when your character can't use the item ("You cannot
    use this item. Its stats will be ignored") and the line below it, so that the name is where it always is. In other
    languages it is a sentence in the same place."""
    lines = (text or "").split("\n")
    cuts = [i for i, l in enumerate(lines) if len(l.strip()) > 3 and set(l.strip()) == {"-"}][:2]
    if len(cuts) < 2:
        return text
    head = [i for i in range(cuts[0]) if lines[i].strip()]
    name = [l.strip() for l in lines[cuts[0] + 1:cuts[1]] if l.strip()]
    if len(head) != 3 or not 1 <= len(name) <= 2 or any(":" in l or l.startswith("{") for l in name) or \
            not re.search(r"[.,\u3002\u3001\uff0c]\s*\S", lines[head[2]]):
        return text
    return "\n".join(lines[:head[2]] + lines[cuts[0] + 1:])


def is_corrupted(text):
    """Does the copied item say so? The game ends its lines with \\r\\n, and an item can be corrupted twice."""
    return bool(re.search(r"^\s*(?:Twice )?Corrupted\s*$", text or "", re.M))


def simulate(pool, targets, need=1, ilvl=82, fractured="Prefix", trials=1500, max_rolls=4000, seed=None,
             min_level=0, avoid=(), budget=None, room=(3, 3), stop=None, start=None):
    """Monte Carlo of Chaos Orbs on a rare. room: its prefix and suffix slots (ModPool.slots).
    Each Chaos Orb removes one random mod that is not fractured, then adds a random mod where there is room, never one
    whose group is already on the item. On a full rare that is the slot that just opened; with more open slots prefixes
    and suffixes are drawn together, as for an Exalted Orb. Every allowed mod is equally likely unless the pool gives
    other weights.
    Every try starts from a random full rare whose fractured mod is never one of the targets' groups, or from `start`:
    the item as it is, [(kind, mod id, groups, fractured)].
    pool: {"prefix": [...], "suffix": [...]} for one item type and base.
    avoid: mod ids that must not be on the item either (with no targets, that is the whole goal).
    budget: stops trying after this many orbs over all runs, so a rare goal can't take minutes. stop: a function that
    says when the answer isn't needed any more.
    Returns {"rolls": sorted list, "capped": runs cut off by max_rolls or the budget (no hit), "cut": how far those got,
    "own": started from `start`, "p_first": chance per orb at the start, "easy": every random rare tried had the goal
    already}. summarize() turns it into the average."""
    import bisect
    import random
    rng = random.Random(seed)
    def table(src):
        ms = [(m[1], frozenset(m[4]), float(m[3]), m[0]) for m in src]
        cum, t = [], 0.0
        for m in ms:
            t += m[2]
            cum.append(t)
        return (ms, cum, t)
    # kinds: what a random item starts with; adds: what a Chaos Orb of this tier can add
    kinds = {k: table([m for m in pool.get(k, []) if m[2] <= ilvl and m[3] > 0]) for k in ("prefix", "suffix")}
    adds = {k: table(eligible(pool.get(k, []), ilvl, min_level)) for k in ("prefix", "suffix")}
    want = [target_ids(t) for t in targets]
    all_want = set().union(*want) if want else set()
    want_groups = set()
    for k in kinds.values():
        for mid, g, w, _f in k[0]:
            if mid in all_want:
                want_groups |= g
    bad = frozenset(avoid)
    need = max(1, min(need, len(targets))) if targets or not bad else 0
    # fractured: "Prefix" / "Suffix" / "None", or (kind, family) for one exact mod type
    frac_family = None
    if isinstance(fractured, (tuple, list)):
        frac_kind, frac_family = (fractured[0] or "").lower() or None, fractured[1]
    else:
        frac_kind = (fractured or "").lower() if (fractured or "").lower() in ("prefix", "suffix") else None
    frac_mod = None
    if frac_kind and frac_family:
        fam_mods = [m for m in kinds[frac_kind][0] if m[3] == frac_family]
        frac_mod = next((m for m in reversed(fam_mods) if m[0] in all_want), fam_mods[-1] if fam_mods else None)

    def draw(kind, groups, avoid_groups=frozenset(), src=None, never=()):
        ms, cum, tot = (src or kinds)[kind]
        if not ms:
            return None
        for _ in range(200):                      # rejection sampling: fast with few blocked groups
            m = ms[bisect.bisect_left(cum, rng.random() * tot)]
            if not (m[1] & groups) and not (m[1] & avoid_groups) and m[0] not in never:
                return m
        cands = [m for m in ms if not (m[1] & groups) and not (m[1] & avoid_groups) and m[0] not in never]
        return rng.choices(cands, weights=[m[2] for m in cands])[0] if cands else None

    space = dict(zip(("prefix", "suffix"), room))

    def draw_open(slots, i):
        """(kind, new mod) for the item without its mod i, on any side with room."""
        groups, count = set(), {"prefix": 0, "suffix": 0}
        for j, s in enumerate(slots):
            if j != i:
                groups |= s[1][1]
                count[s[0]] += 1
        sides = [k for k in count if count[k] < space[k] and adds[k][2] > 0]
        if len(sides) < 2:
            return (sides[0], draw(sides[0], groups, src=adds)) if sides else (None, None)
        weights = [adds[k][2] for k in sides]
        for _ in range(200):
            kind = rng.choices(sides, weights=weights)[0]
            ms, cum, tot = adds[kind]
            m = ms[bisect.bisect_left(cum, rng.random() * tot)]
            if not m[1] & groups:
                return kind, m
        cands = [(k, m) for k in sides for m in adds[k][0] if not m[1] & groups]
        return rng.choices(cands, weights=[m[2] for _k, m in cands])[0] if cands else (None, None)

    def done(slots):
        ids = {s[1][0] for s in slots}
        return sum(1 for w in want if w & ids) >= need and not (bad and ids & bad)

    own = [[k, (mid, frozenset(g), 0.0, None), frac] for k, mid, g, frac in start] if start is not None else None
    gaps = own is not None and len(own) < sum(room)

    def fresh():
        if own is not None:
            return None if done(own) else [list(s) for s in own]
        nonlocal ready, looked
        for _ in range(2000):                     # with only mods to keep out, few rares are left to roll
            looked += 1
            if looked > 60000 or stop and not looked & 1023 and stop():
                return None
            slots, groups = [], set()
            ok = True
            for kind, n in zip(("prefix", "suffix"), room):
                for i in range(n):
                    is_frac = frac_kind == kind and i == 0
                    if is_frac and frac_mod is not None:
                        m = frac_mod
                    else:
                        m = draw(kind, groups, frozenset(want_groups) if is_frac else frozenset(),
                                 never=bad if is_frac else ())       # it never leaves, so not one to keep out
                    if m is None:
                        ok = False
                        break
                    slots.append([kind, m, is_frac])
                    groups |= m[1]
            if ok and not done(slots):
                return slots
            ready += ok
        return None

    rolls, cut, spent, ready, looked = [], [], 0, 0, 0
    for _ in range(trials):
        if budget and spent >= budget or stop and stop():
            break
        limit = min(max_rolls, budget - spent) if budget else max_rolls
        slots = fresh()
        if slots is None:
            break
        free = [i for i, s in enumerate(slots) if not s[2]]
        if not free:
            break
        n, hit = 0, False
        while n < limit:
            n += 1
            if stop and not n & 4095 and stop():
                break
            i = rng.choice(free)
            if gaps:
                kind, m = draw_open(slots, i)
            else:
                kind = slots[i][0]
                groups = set()
                for j, s in enumerate(slots):
                    if j != i:
                        groups |= s[1][1]
                m = draw(kind, groups, src=adds)
            if m is not None:
                slots[i] = [kind, m, False]
            if done(slots):
                hit = True
                break
        if not hit:
            cut.append(n)
        spent += n
        rolls.append(n)
    rolls.sort()
    p_first = 0.0
    if targets and need == 1:
        for kind, n in zip(("prefix", "suffix"), room):
            ms, cum, tot = adds[kind]
            blocked = frac_mod[1] if frac_mod is not None else frozenset()
            ms = [m for m in ms if not (m[1] & blocked)]
            tot = sum(m[2] for m in ms)
            good = sum(m[2] for m in ms if m[0] in all_want)
            free_kind = n - (1 if frac_kind == kind else 0)
            free_all = sum(room) - (1 if frac_kind else 0)
            if tot and free_all > 0:
                p_first += (free_kind / free_all) * good / tot
    return {"rolls": rolls, "capped": len(cut), "cut": cut, "own": own is not None, "p_first": p_first,
            "easy": ready > 0 and not rolls}


def odds_per_orb(pool, family, tiers, ilvl=82, min_level=0, room=(3, 3)):
    """Chance that one Chaos Orb (of this minimum modifier level) on a full rare (no fractured mod) adds this
    stat at these tiers, with every allowed mod equally likely. None if the stat can't roll on this pool.
    room: the rare's prefix and suffix slots (ModPool.slots)."""
    kind = family.affix.lower()
    ms = eligible(pool.get(kind, []), ilvl, min_level)
    tot = sum(m[3] for m in ms)
    ids = {r["Mod ID"] for r in family.rows(tiers)}
    good = sum(m[3] for m in ms if m[1] in ids)
    share = room[kind == "suffix"] / max(1, sum(room))
    if not tot or not good or not share:
        return None
    return share * good / tot


def blocked_by_fracture(pool, targets, kind, family):
    """Targets that a fractured mod of this family makes impossible (same mod group)."""
    ms = pool.get((kind or "").lower(), [])
    groups = set()
    for m in ms:
        if m[0] == family:
            groups |= set(m[4])
    out = []
    for t in targets:
        ids = target_ids(t)
        if any(m[1] in ids and set(m[4]) & groups for k in ("prefix", "suffix") for m in pool.get(k, [])):
            out.append(t)
    return out


# With k hits seen, the real number expected is below this (97.5% sure, Poisson)
_FEW_HITS = (3.69, 5.57, 7.22, 8.77, 10.24, 11.67, 13.06, 14.42, 15.76, 17.08)


def summarize(result):
    """Average, median and 9-in-10 number of orbs. A run that was cut off is no hit, so with cut off runs the average is
    all orbs used / hits, and the median and 9 in 10 follow from it (each orb is about as likely as the last one). From an
    item that may have a part of the goal already the first orbs are likelier than the rest: there the median is read off
    the runs, and only what comes after it goes on at one steady chance.
    Fewer than 10 hits say too little: mean, median and p90 are None, and the average is above "floor".
    "runs": the orbs of each hit, "cut" and "own" as simulate() returns them (poe2_luck.run_share uses all three)."""
    r = result["rolls"]
    if not r:
        return None
    capped, cut = result["capped"], result.get("cut") or []
    hits, total = len(r) - capped, sum(r)
    done = list(r)
    for n in cut:
        done.remove(n)
    out = {"mean": None, "median": None, "p90": None, "floor": None, "capped": capped, "hits": hits,
           "trials": len(r), "p_first": result["p_first"], "runs": done, "cut": cut, "own": bool(result.get("own"))}
    if not capped:
        pick = lambda q: r[min(len(r) - 1, int(q * len(r)))]
        out.update(mean=total / len(r), median=pick(0.5), p90=pick(0.9))
    elif hits < len(_FEW_HITS):
        out["floor"] = total / _FEW_HITS[hits]
    else:
        mean = total / hits
        out.update(mean=mean, median=round(mean * 0.6931), p90=round(mean * 2.3026))
        if out["own"]:
            half = done[len(done) // 2]
            later, more = [n for n in done if n > half], [n for n in cut if n > half]
            if later:
                steady = sum(n - half for n in later + more) / len(later)        # orbs per hit after the first half
                left = (len(later) + len(more)) / (len(done) + len(more))
                out.update(median=half, p90=round(half + steady * math.log(max(1.0, left / 0.1))))
    return out


def about(x, hits=600):
    """A simulated number with only the digits this many hits are good for: 44776 from 57 hits is 45000."""
    if x < 1:
        return 1
    digits = 1 if hits < 30 else 2 if hits < 300 else 3
    return int(round(x, digits - len(str(int(x))))) if x >= 100 else round(x)


# ---- live prices (poe.ninja, PoE2 currency exchange; values are in Divine Orbs) ----
NINJA = "https://poe.ninja/poe2/api/economy"


def fetch_json(url, timeout=10):
    import json
    import urllib.request
    req = urllib.request.Request(url, headers={"User-Agent": "RollsOfExile (crafting helper; on button press only)"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def fetch_leagues():
    return [l.get("id") or l.get("name") for l in fetch_json(f"{NINJA}/leagues") if (l.get("id") or l.get("name"))]


def pick_league(saved, leagues, manual=False):
    """The league to price in: the user's own pick if they chose one and poe.ninja still lists it, otherwise
    poe.ninja's first (current) league, so a new league is followed automatically."""
    if manual and saved in leagues:
        return saved
    return leagues[0] if leagues else (saved or "Standard")


def fetch_rates(league):
    """Returns (chaos per divine, exalted per chaos)."""
    import urllib.parse
    data = fetch_json(f"{NINJA}/exchange/current/overview?league={urllib.parse.quote(league)}&type=Currency")
    core = data.get("core", {})
    names = {}
    for it in core.get("items", []) or []:
        if isinstance(it, dict):
            names[(it.get("name") or "").lower()] = it.get("id")
    ids = {k: names.get(k) or k.split()[0] for k in ("chaos orb", "divine orb", "exalted orb")}
    val = {}
    for line in data.get("lines", []) or []:
        val[line.get("id")] = line.get("primaryValue")
    primary = core.get("primary")
    if primary:
        val.setdefault(primary, 1.0)
    c, d, e = (val.get(ids["chaos orb"]), val.get(ids["divine orb"]), val.get(ids["exalted orb"]))
    if not (c and d and e):
        raise ValueError("Chaos, Divine or Exalted price missing from poe.ninja's answer.")
    return d / c, c / e


# ---- Transmute & Augment odds ----
# minimum modifier level, as the orbs say in game (checked on poe2db, 1.0):
# Transmutation and Augmentation 44 / 70; Regal, Exalted and Chaos 35 / 50 (CHAOS_TIERS).
ORB_TIERS = {"Orb": 0, "Greater": 44, "Perfect": 70}


def eligible(pool_kind, ilvl, min_level=0):
    """Mods that can be added: item level allows them, and they meet the orb's minimum modifier level,
    except that the highest tier of a mod type the item can have is never excluded."""
    ok = [m for m in pool_kind if m[2] <= ilvl and m[3] > 0]
    if not min_level:
        return ok
    top = {}
    for m in ok:
        top[m[0]] = max(top.get(m[0], 0), m[2])
    return [m for m in ok if m[2] >= min_level or m[2] == top[m[0]]]


def transaug_odds(pool, targets, need=1, ilvl=82, trans_min=0, aug_min=0, use_aug=True):
    """Exact chance per normal base of reaching `need` of the targets with one Transmutation and, when it can
    still help, one Augmentation (a magic item holds 1 prefix + 1 suffix). Every allowed mod equally likely.
    Returns {"p": chance per base, "augs": Augmentations used per base} or None."""
    need = max(1, min(need, len(targets), 2))
    if not targets:
        return None
    want = [target_ids(t) for t in targets]
    kinds = ("prefix", "suffix")
    trans = {k: eligible(pool.get(k, []), ilvl, trans_min) for k in kinds}
    aug = {k: eligible(pool.get(k, []), ilvl, aug_min) for k in kinds}
    t_tot = sum(m[3] for k in kinds for m in trans[k])
    if not t_tot:
        return None
    target_kind = [t.family.affix.lower() for t in targets]
    p_hit = 0.0
    augs = 0.0
    for k in kinds:
        other = "suffix" if k == "prefix" else "prefix"
        a_tot = sum(m[3] for m in aug[other])
        for m in trans[k]:
            pm = m[3] / t_tot
            hit_idx = {i for i, w in enumerate(want) if m[1] in w}
            if len(hit_idx) >= need:
                p_hit += pm
                continue
            # can an augment (adds one `other` mod) still reach `need`?
            open_targets = [i for i, kk in enumerate(target_kind) if kk == other and i not in hit_idx]
            if not use_aug or not open_targets or len(hit_idx) + 1 < need or not a_tot:
                continue
            augs += pm
            good = sum(a[3] for a in aug[other] if any(a[1] in want[i] for i in open_targets))
            p_hit += pm * good / a_tot
    return {"p": p_hit, "augs": augs}


# poe.ninja ids that don't spell out the name (most others do, e.g. "perfect-chaos-orb")
NINJA_IDS = {"chaos": "chaos orb", "divine": "divine orb", "exalted": "exalted orb",
             "transmute": "orb of transmutation", "aug": "orb of augmentation", "regal": "regal orb",
             "alch": "orb of alchemy", "annul": "orb of annulment", "chance": "orb of chance", "vaal": "vaal orb"}


def ninja_name(cid, names=None):
    """A lowercase currency name for a poe.ninja id: its item name if given, else from the id."""
    cid = str(cid or "")
    if names and cid in names:
        return names[cid]
    return NINJA_IDS.get(cid) or cid.replace("-", " ").lower()


PRICE_TYPES = ("Currency", "Ritual", "Essences", "Abyss", "Forgemarks", "Expedition", "Breach")
# Ritual = omens, Abyss = bones, Forgemarks = Reforging Bench materials, Expedition = Arcane Fluxes, Breach = Catalysts


def fetch_prices(league, types=PRICE_TYPES, volumes=None):
    """PoE2 prices from poe.ninja, in Divine Orbs: {lowercase name: value}, for currency, omens, essences and
    bones. Only a few items come with a name in core.items; the rest are known by id, such as
    'perfect-chaos-orb', 'omen-of-sinistral-exaltation', 'transmute' or 'aug'. A category that fails is skipped,
    but Currency has to work. volumes: a dictionary that gets how much of each is traded, in Divine Orbs, where the site says it."""
    import urllib.parse
    out = {}
    for i, typ in enumerate(types):
        try:
            data = fetch_json(f"{NINJA}/exchange/current/overview?league={urllib.parse.quote(league)}&type={typ}")
        except Exception:
            if i == 0:
                raise
            continue
        core = data.get("core", {})
        names = {}
        for it in (core.get("items", []) or []) + (data.get("items", []) or []):
            if isinstance(it, dict) and it.get("id"):
                names[it["id"]] = (it.get("name") or it["id"]).lower()
        for line in data.get("lines", []) or []:
            v = line.get("primaryValue")
            if v:
                out.setdefault(ninja_name(line.get("id"), names), float(v))
                if volumes is not None and isinstance(line.get("volumePrimaryValue"), (int, float)):
                    volumes.setdefault(ninja_name(line.get("id"), names), float(line["volumePrimaryValue"]))
        primary = core.get("primary")
        if primary:
            out.setdefault(ninja_name(primary, names), 1.0)
    return out


def orb_name(kind, tier):
    """('Transmutation', 'Greater') -> 'greater orb of transmutation'."""
    base = f"orb of {kind.lower()}"
    return base if tier in ("", "Orb", None) else f"{tier.lower()} {base}"


# ---- item checker ----
def extra_path():
    base = getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base, "data", "PoE2_mod_extra.json")


class ModExtra:
    """Mod names/texts, Desecration pools per base and the waystone/tablet mod table (data/PoE2_mod_extra.json)."""

    def __init__(self, path=None):
        self.names, self.des_pools, self.des_bases, self.maps, self.error = {}, {}, {}, {}, None
        try:
            import json
            with open(path or extra_path(), "r", encoding="utf-8") as f:
                raw = json.load(f)
            self.names = raw.get("names", {})
            self.des_pools = raw.get("desecrated_pools", {})
            self.des_bases = raw.get("desecrated_bases", {})
            self.maps = raw.get("maps", {})
        except Exception as e:
            self.error = f"Could not read the extra mod data: {e}"
        # Bloodforged mods (Bloodmarks at the Reforging Bench), data/PoE2_bloodforged.json
        self.blood_pools, self.blood_bases = {}, {}
        try:
            import json
            bp = os.path.join(os.path.dirname(path or extra_path()), BLOOD_FILE)
            with open(bp, "r", encoding="utf-8") as f:
                braw = json.load(f)
            self.blood_pools, self.blood_bases = braw.get("pools", {}), braw.get("bases", {})
            for mid, nt in braw.get("names", {}).items():
                self.names.setdefault(mid, nt)
        except Exception:
            pass

    def desecrated_pool(self, cls, base):
        key = self.des_bases.get(cls, {}).get(base)
        return self.des_pools.get(cls, {}).get(key) or {"prefix": [], "suffix": []}

    def blood_pool(self, cls, base):
        """Bloodforged suffixes for this base: [family, id, level, weight, groups, factions]."""
        key = self.blood_bases.get(cls, {}).get(base)
        return self.blood_pools.get(key) or []


def find_base(text, info, pool):
    """The base of a copied item: a known base name of its item class found in the text."""
    cls = info["item_class"]
    names = pool.variants(cls)
    if not names:
        return ""
    lines = [l.strip() for l in (plain_copy(text) or "").replace("\r", "").split("\n")]
    for l in lines:
        if l in names:
            return l
    best = ""
    for l in lines[:6]:
        for n in names:
            if n in l and len(n) > len(best):
                best = n
    return best


def ladders(pool_one):
    """{family: [mod ids, best tier first]} for one base's pool (prefix and suffix)."""
    out = {}
    for k in ("prefix", "suffix"):
        fams = {}
        for fam, mid, lvl, w, g in pool_one.get(k, []):
            fams.setdefault(fam, []).append((lvl, mid))
        for fam, lst in fams.items():
            out[(k, fam)] = [mid for lvl, mid in sorted(lst, key=lambda x: -x[0])]
    return out


_ROLLED = re.compile(r"([+-]?)\d+(?:\.\d+)?\((?=[+-]?\d)")
_SPAN = re.compile(r"\(([+-]?\d+(?:\.\d+)?)-([+-]?\d+(?:\.\d+)?)\)")


def _ranges(line):
    """A mod line as the data text has it: '+35(33-41) to maximum Life' -> '+(33-41) to maximum life'. The lower number first: the game turns
    the range of a "reduced" stat around."""
    line = _ROLLED.sub(lambda k: k.group(1) + "(", _TAG_RE.sub("", line.strip()).strip()).lower()
    return _SPAN.sub(lambda k: "(%s-%s)" % tuple(sorted(k.groups(), key=float)), line)


# what a waystone's mod gives on top: the data lists it with the mod, the item only as a total above its mods. And what the game writes behind a line without a range
_MAP_BONUS = re.compile(r"\d+% more (?:Waystones found in Area|Rarity of Items found in this Area|Pack size|Magic and Rare Monsters)$"
                        r"|(?:Rare )?Monsters have \d+% more (?:Effectiveness|chance of Monster Modifiers)$")
_FIXED = re.compile(r"\s*[—–]\s*Unscalable Value\s*$", re.I)


def english_names(text, pool, extra):
    """(text, [lines]) for a copied item from a game in another language that is already in English but for its mods' names ("Kraftvoll"): puts
    the English names in. The ranges on a mod's lines say which one it is; a name that isn't sure stays. The lines: mods that say something no
    mod in the app's data does, so what they are isn't known at all."""
    info = parse_item(text)
    cls, base = info["item_class"], find_base(text, info, pool)
    if not info["blocks"] or cls not in pool.data:
        return text, []
    bare = lambda lines: frozenset(re.sub(r"^(?:\+|-(?=\())", "", _ranges(_FIXED.sub("", x))) for x in lines)            # +(1-2), -(-8--6): the sign stands in the range already
    shown = lambda stat: [x for x in stat.split(" / ") if not _MAP_BONUS.match(x)] or stat.split(" / ")
    if not hasattr(extra, "all_lines"):
        every = [shown(n[1]) for src in (extra.names, getattr(pool, "rune_names", {})) for n in src.values()]
        extra.all_lines, extra.all_words = {bare(x) for x in every}, {words(x) for x in every}
    rune = pool.rune_named(rune_kind_of(text)) if hasattr(pool, "rune_named") else ""
    if rune and base and rune in pool.rune_pools.get(cls, {}):
        ones = [pool.with_rune(cls, base, rune)]
    elif base in pool.data[cls] and cls != "Waystones":       # a waystone that Vaal made one tier higher keeps the mods of its old tier
        ones = [pool.data[cls][base]]
    else:
        ones = list({id(p): p for p in pool.data[cls].values()}.values())
    known, strange = {}, []                          # known: {(from the Well of Souls, side, its lines without a +): {name: its lines}}
    for well, src in [(False, one) for one in ones] + [(True, extra.desecrated_pool(cls, base) if base else {})]:
        for side in ("prefix", "suffix"):
            for r in src.get(side, []):
                name, stat = ((extra.names.get(r[1]) or getattr(pool, "rune_names", {}).get(r[1]) or ["", ""]) + [""])[:2]
                known.setdefault((well, side, bare(shown(stat))), {})[name] = [_ranges(x) for x in shown(stat)]
    out, lines = [], text.split("\n")
    for i, ln in enumerate(lines):
        m = _HEADER_RE.search(ln)
        if m:
            end = next((k for k in range(i + 1, len(lines)) if lines[k].startswith(("{", "--------"))), len(lines))
            mine = [k for k in range(i + 1, end) if lines[k].strip() and not (lines[k].startswith("(") and lines[k].endswith(")"))]
            which = (m.group(2).lower(), bare(lines[k] for k in mine))
            well = "desecrated" in m.group(1).lower()        # it also gives the base's own mods
            names = known.get((well,) + which) or known.get((not well,) + which) or {}
            if len(names) == 1:
                name, said = next(iter(names.items()))
                ln = ln[:m.start(3)] + name + ln[m.end(3):]
                for k in mine:                       # some languages have a + where English has none
                    line = lines[k].strip().lstrip("+")
                    lines[k] = ("+" if "+" + _ranges(line) in said else "") + line
            elif not names and mine and which[1] not in extra.all_lines and (
                    words([_FIXED.sub("", lines[k]) for k in mine]) not in extra.all_words or not any("(" in _ranges(lines[k]) for k in mine)):
                strange.append(lines[mine[0]].strip())       # a known stat with another range is only a patch that changed the numbers
        out.append(ln)
    return "\n".join(out), strange


def analyze_item(text, data, pool, extra):
    """Read copied item text. Returns a dict with item class, base, rarity, item level and for each mod:
    kind, name, lines, tier (1 = best), tiers in its family, flags (fractured, desecrated...), and the open slots
    ("slots": what it can hold as a rare)."""
    info = parse_item(text)
    cls = info["item_class"]
    out = {"item_class": cls, "rarity": info["rarity"], "name": info.get("name", ""), "base": "", "ilvl": None,
           "mods": [], "advanced": info["advanced"], "described": info["described"],
           "other": [{"kind": b["affix"], "label": b.get("label", ""), "lines": b["lines"],
                      "roll": roll_quality(b["lines"])} for b in info["other"] if b["lines"]],
           "known_class": cls in pool.data}
    m = re.search(r"Item Level:\s*(\d+)", text or "")
    out["ilvl"] = int(m.group(1)) if m else None
    base = find_base(text, info, pool)
    out["base"] = base
    if not cls or cls not in pool.data:
        return out
    rune = pool.rune_named(rune_kind_of(text)) if hasattr(pool, "rune_named") else ""
    if rune and rune not in pool.rune_pools.get(cls, {}):
        rune = ""
    out["rune"] = rune
    base_key = base if base in pool.data[cls] else next(iter(pool.data[cls]))
    pool_one = pool.with_rune(cls, base_key, rune) if rune else pool.data[cls][base_key]
    lad = ladders(pool_one)
    names = dict(getattr(pool, "rune_names", {}) or {})
    names.update(extra.names)
    lad_des = ladders(extra.desecrated_pool(cls, base or next(iter(pool.data[cls]))))
    by_name = {}
    for (k, fam), mids in list(lad.items()) + list(lad_des.items()):
        for mid in mids:
            nm = (names.get(mid) or ["", ""])[0]
            by_name.setdefault((k, nm), []).append((fam, mid, mids))
    for b in info["blocks"]:
        k = b["affix"].lower()
        cands = by_name.get((k, b["name"]), [])
        if len(cands) > 1:
            # one name for several stats, or for all tiers of one (rune stats): the lines tell the stat, then the game's
            # tier number the tier, or without one the rolled numbers
            said, stat = words(b["lines"]), {c[1]: (names.get(c[1]) or ["", ""])[1] for c in cands}
            cands = ([c for c in cands if words(stat[c[1]]) == said]
                     or [c for c in cands if template(stat[c[1]].split(" / ")[0]) in said] or cands)
            tiers = [c for c in cands if c[0] == cands[0][0]]
            cands = ([c for c in tiers if str(c[2].index(c[1]) + 1) == b.get("game_tier")]
                     or [c for c in tiers if _fits(stat[c[1]], b["lines"])] or tiers)
        row = {"kind": b["affix"], "name": b["name"], "lines": b["lines"], "flags": b.get("flags", ""),
               "tier": None, "tiers": None, "family": None, "game_tier": b.get("game_tier"),
               "roll": roll_quality(b["lines"])}
        if cands:
            fam, mid, mids = cands[0]
            row.update(tier=mids.index(mid) + 1, tiers=len(mids), family=fam, mid=mid)
        out["mods"].append(row)
    # the item's own lines say how many mods it can hold; in another language only its base can
    out["slots"] = mod_slots(cls, text) if _SLOT_LINE.search(text or "") else pool.slots(cls, base)
    cap = {"rare": out["slots"], "magic": (1, 1)}.get((info["rarity"] or "").lower(), (0, 0))
    npre = sum(1 for r in out["mods"] if r["kind"] == "Prefix")
    nsuf = sum(1 for r in out["mods"] if r["kind"] == "Suffix")
    out["open"] = {"prefix": max(0, cap[0] - npre), "suffix": max(0, cap[1] - nsuf), "cap": max(cap)}
    return out
