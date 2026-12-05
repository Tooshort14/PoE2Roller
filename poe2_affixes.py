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
_TAG_RE = re.compile(r"\s*\((fractured|crafted|desecrated|enchant|implicit|rune|augmented|unrevealed)\)\s*$", re.I)


def template(line):
    """Mod text with every number or (min-max) range replaced by #, so the data text
    '+(200-214) to maximum Life' and the item text '+207(200-214) to maximum Life' or
    '+207 to maximum Life' all become '+# to maximum life'."""
    s = _TAG_RE.sub("", line.strip())
    s = _VAL_THEN_RANGE_RE.sub("#", s)    # item text: 207(200-214)
    s = _RANGE_RE.sub("#", s)             # data text: (200-214)
    s = _PLAIN_NUM_RE.sub("#", s)         # plain numbers: 207
    s = re.sub(r"\s+", " ", s)
    return s.lower()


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
        self.error = None
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                for r in csv.DictReader(f):
                    r = {k: (v[1:] if isinstance(v, str) and v.startswith("'") else v) for k, v in r.items()}
                    key = (r["Affix"], r["Mod family"])
                    fam = self.classes[r["Item class"]].get(key)
                    if fam is None:
                        fam = self.classes[r["Item class"]][key] = Family(r["Item class"], r["Affix"], r["Mod family"])
                    fam.add(r)
        except Exception as e:
            self.error = f"Could not read {self.path}: {e}"
        # names that more than one family of the same affix kind uses on an item class
        self.shared = defaultdict(set)
        for cls, fams in self.classes.items():
            seen = defaultdict(set)
            for (affix, family), fam in fams.items():
                for n in fam.all_names():
                    seen[(affix, n)].add(family)
            self.shared[cls] = {k for k, v in seen.items() if len(v) > 1}

    def class_names(self):
        return sorted(self.classes)

    def families(self, cls):
        return sorted(self.classes.get(cls, {}).values(), key=lambda f: (f.affix, f.label().lower()))

    def family(self, cls, affix, family):
        return self.classes.get(cls, {}).get((affix, family))


class Family:
    def __init__(self, cls, affix, family):
        self.cls, self.affix, self.family = cls, affix, family
        self.tiers = {t: [] for t in TIERS}   # tier -> rows (one per base variant)
        self.applies = set()
        self.count = 0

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

    def rows(self, tiers):
        return [r for t in tiers for r in self.tiers.get(t, [])]

    def applies_text(self):
        return "All" if self.applies == {"All"} else ", ".join(sorted(self.applies))


# ---- item text ----
_HEADER_RE = re.compile(r'\{\s*(Prefix|Suffix)\s+Modifier\s+"([^"]*)"', re.I)


def parse_item(text):
    """Pull what the matcher needs from copied item text."""
    lines = [l.rstrip() for l in (text or "").replace("\r", "").split("\n")]
    info = {"item_class": "", "rarity": "", "name": "", "blocks": [], "lines": [], "advanced": False}
    for i, l in enumerate(lines):
        if l.startswith("Item Class:"):
            info["item_class"] = l.split(":", 1)[1].strip()
        elif l.startswith("Rarity:"):
            info["rarity"] = l.split(":", 1)[1].strip()
            if i + 1 < len(lines):
                info["name"] = lines[i + 1].strip()
    cur = None
    for l in lines:
        m = _HEADER_RE.search(l)
        if m:
            cur = {"affix": m.group(1).title(), "name": m.group(2), "lines": []}
            info["blocks"].append(cur)
            info["advanced"] = True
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
                "tiers": list(self.tiers)}


def _templates(rows):
    out = set()
    for r in rows:
        for part in r["Mod"].split(" / "):
            out.add(template(part))
    return out


def target_hit(target, info, shared=frozenset()):
    """True if the parsed item has this target's mod at an allowed tier."""
    fam = target.family
    rows = fam.rows(target.tiers)
    if not rows:
        return False
    if info["advanced"]:
        names = fam.names(target.tiers)
        temps = _templates(rows)
        for b in info["blocks"]:
            if b["affix"] != fam.affix or b["name"] not in names:
                continue
            if (fam.affix, b["name"]) not in shared:
                return True
            if any(template(l) in temps for l in b["lines"]):
                return True
        return False
    # plain text: same wording and every number inside an allowed tier's range
    for r in rows:
        parts = r["Mod"].split(" / ")
        first = template(parts[0])
        slots = data_slots(parts[0])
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
    hits = []
    for t in targets:
        shared = data.shared.get(t.family.cls, set()) if data else set()
        if target_hit(t, info, shared):
            hits.append(t)
    return info, hits
