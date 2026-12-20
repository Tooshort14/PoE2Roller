"""Vaal corruption for Rolls of Exile: the corruption enchantments each item type and base can get (from the 1.0 game
data in data/PoE2_corruption.json), what a Vaal Orb can do to an item and how likely each result is, the new
ranges of a unique's modifiers, and the Vaal enchantments on a copied item.

Outcomes (poe2wiki "Corrupted", 1.0): every outcome of an item's list is equally likely; inside "adds a Vaal
enchantment" every enchantment the item type can have is equally likely (all have item level 1 and weight 1).
outcomes(omen=True) models the Omen of Corruption (no "No change" outcome). It can't be obtained since 0.5.0
(poe2wiki), so the app doesn't offer it; the option stays for the planner's own tests."""
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
DATA_FILE = os.path.join(HERE, "data", "PoE2_corruption.json")

WEAPONS = {"Bows", "Claws", "Crossbows", "Daggers", "Flails", "One Hand Axes", "One Hand Maces", "One Hand Swords",
           "Quarterstaves", "Sceptres", "Spears", "Staves", "Talismans", "Traps", "Two Hand Axes", "Two Hand Maces",
           "Two Hand Swords", "Wands"}
ARMOUR = {"Body Armours", "Boots", "Gloves", "Helmets", "Bucklers", "Crest Shields", "Targes", "Tower Shields", "Foci"}
JEWELLERY = {"Amulets", "Rings", "Belts", "Quivers"}
FLASKS = {"Life Flasks", "Mana Flasks", "Charms"}
MULT_LO, MULT_HI = 78, 122                  # unique outcome: values x0.78 .. x1.22 in 0.01 steps

_RANGE = r"[+-]?\d+(?:\.\d+)?"


def fix_text(t):
    """'(20-10)% reduced' -> '(10-20)% reduced' (the game data writes reduced ranges high to low)."""
    def sw(m):
        a, b = float(m.group(1)), float(m.group(2))
        return f"({m.group(2)}-{m.group(1)})" if a > b else m.group(0)
    return re.sub(r"\((%s)-(%s)\)" % (_RANGE, _RANGE), sw, t or "")


def template(line):
    """A line with its numbers taken out, for matching: '+38(36-40)% to Cold Resistance (enchant)' ->
    '+#% to cold resistance'."""
    t = re.sub(r"\s*\((?:enchant|implicit|rune|augmented|crafted|fractured|desecrated)\)\s*$", "", line.strip(), flags=re.I)
    t = re.sub(r"\(%s-%s\)" % (_RANGE, _RANGE), "#", t)
    t = re.sub(r"%s" % _RANGE.replace("[+-]?", ""), "#", t)
    t = re.sub(r"#(?:#)+", "#", t)
    return t.strip().lower()


def sort_key(text):
    """Sort enchantments by their words, not their numbers: 'increased damage' before 'to strength'."""
    return re.sub(r"\s+", " ", re.sub(r"[^a-z ]+", " ", (text or "").lower())).strip()


class Corruption:
    def __init__(self, path=None):
        self.path = path or DATA_FILE
        self.mods, self.classes, self.uniques, self.unique_classes, self.version = {}, {}, {}, {}, ""
        self.error = None
        try:
            d = json.load(open(self.path, encoding="utf-8"))
            self.mods, self.classes = d.get("mods", {}), d.get("classes", {})
            self.uniques, self.unique_classes = d.get("uniques", {}), d.get("unique_classes", {})
            self.version = d.get("version", "")
            for m in self.mods.values():
                m["text"] = fix_text(m["text"])
                m["tpl"] = template(m["text"])
        except (OSError, ValueError) as e:
            self.error = f"Could not read {self.path}: {e}"

    # --- pools
    def item_types(self):
        return sorted(self.classes)

    def bases(self, cls):
        return sorted((self.classes.get(cls) or {}).get("bases", {}))

    def pool(self, cls, base=None):
        """Enchantment ids this item type (and base) can get. Without a base: every one any base of the type can
        get. Second value: True when the bases of this type don't all share one pool (armour types do not)."""
        c = self.classes.get(cls)
        if not c:
            return [], False
        b = c["bases"].get(base) if base else None
        if b:
            return list(c["pools"][b[0]]), False
        ids = sorted({i for p in c["pools"].values() for i in p}, key=lambda i: self.mods[i]["text"])
        return ids, len(c["pools"]) > 1

    def size(self, cls, base):
        b = (self.classes.get(cls) or {}).get("bases", {}).get(base)
        return (b[1], b[2]) if b else None

    def text(self, mid):
        return (self.mods.get(mid) or {}).get("text", mid)

    def unique_types(self):
        return sorted(self.uniques)

    def classes_of_unique_type(self, utype):
        return self.unique_classes.get(utype, [])

    def unique_type_of(self, name):
        return next((t for t, ns in self.uniques.items() if name in ns), None)

    # --- reading a copied item
    def read(self, text, cls, base=None):
        """{"corrupted", "enchants": [(id or None, line)], "sockets": n or None} of copied item text."""
        lines = [l.rstrip() for l in (text or "").replace("\r", "").split("\n")]
        out = {"corrupted": any(l.strip() in ("Corrupted", "Twice Corrupted") for l in lines), "enchants": [],
               "sockets": None}
        pool, _ = self.pool(cls, base)
        by_tpl = {self.mods[i]["tpl"]: i for i in pool}
        in_block = False
        for l in lines:
            s = l.strip()
            if s.startswith("Sockets:"):
                out["sockets"] = len([x for x in s.split(":", 1)[1].split() if x])
            if s.startswith("{"):
                in_block = bool(re.search(r"enchant|corrupt", s, re.I))
                continue
            if s.startswith("--------"):
                in_block = False
                continue
            tagged = bool(re.search(r"\(enchant\)\s*$", s, re.I))
            if not (tagged or in_block) or not s:
                continue
            mid = by_tpl.get(template(s))
            if mid or tagged:
                out["enchants"].append((mid, re.sub(r"\s*\(enchant\)\s*$", "", s, flags=re.I)))
        return out

    # --- what a Vaal Orb does
    def outcomes(self, cls, base=None, unique=False, sockets=None, omen=False):
        """[{"key", "name", "p", "detail"}] for one Vaal Orb on an item of this type."""
        size = self.size(cls, base)
        room = None
        if size and sockets is not None:
            room = size[0] * size[1] - sockets
        pool, varies = self.pool(cls, base)
        if cls in FLASKS:
            rows = [("quality", "Quality changes", "±10% quality, up to 23%")]
        elif cls == "Jewels":
            rows = [("none", "No change", "the item only becomes corrupted"),
                    ("enchant", "Adds a Vaal enchantment", f"one of {len(pool)}, equally likely")]
            if unique:
                rows += [("values", "Rerolls the values", "each modifier ×0.78 to ×1.22"),
                         ("nothing", "Nothing else", "this outcome does nothing on jewels")]
            else:
                rows += [("reroll", "Rerolls up to 3 modifiers", "into new random modifiers"),
                         ("addremove", "Adds or removes a modifier", "may go past 2 prefixes / 2 suffixes")]
        else:
            rows = [("none", "No change", "the item only becomes corrupted"),
                    ("values", "Rerolls the values", "each modifier ×0.78 to ×1.22") if unique else
                    ("reroll", "Rerolls up to 3 modifiers", "into new random modifiers"),
                    ("enchant", "Adds a Vaal enchantment", f"one of {len(pool)}, equally likely")]
            if cls in WEAPONS or cls in ARMOUR:
                if room is not None and room <= 0:
                    rows.append(("nothing", "Socket: no room", "the item has a socket in every space it has"))
                else:
                    rows.append(("socket", "Adds a socket", "past the normal limit"
                                 + (f" ({room} more fit)" if room is not None else "")))
            else:
                rows.append(("nothing", "Nothing else", "the socket outcome does nothing here"))
        if omen:
            rows = [r for r in rows if r[0] != "none"]
        p = 1 / len(rows)
        return [{"key": k, "name": n, "p": p, "detail": d} for k, n, d in rows]

    def enchant_chances(self, cls, base=None, unique=False, sockets=None, omen=False):
        """[(id, text, chance)] of every Vaal enchantment from one Vaal Orb."""
        pool, _ = self.pool(cls, base)
        pe = next((o["p"] for o in self.outcomes(cls, base, unique, sockets, omen) if o["key"] == "enchant"), 0)
        return [(i, self.text(i), pe / len(pool) if pool else 0) for i in pool]


# ---------------------------------------------------------------------------------------------------------------
# uniques: x0.78 .. x1.22
# ---------------------------------------------------------------------------------------------------------------
def _round(v):
    """The game rounds these with trunc(v + 0.5) (poe2wiki)."""
    return int(v + 0.5) if v >= 0 else -int(-v + 0.5)


def value_ranges(line):
    """One unique modifier line -> (new line with each number as its new range, chance it ends higher, chance it
    ends lower). Uses the current value of each number (an advanced copy's '(min-max)' range is ignored)."""
    base = re.sub(r"\(%s-%s\)" % (_RANGE, _RANGE), "", line)
    nums = list(re.finditer(r"(?<![\w.])(\d+(?:\.\d+)?)", base))
    if not nums:
        return line, 0.0, 0.0
    vals = [float(n.group(1)) for n in nums]
    steps = range(MULT_LO, MULT_HI + 1)
    up = sum(1 for k in steps if _round(vals[0] * k / 100) > vals[0])
    down = sum(1 for k in steps if _round(vals[0] * k / 100) < vals[0])
    out, last = [], 0
    for n, v in zip(nums, vals):
        lo, hi = _round(v * MULT_LO / 100), _round(v * MULT_HI / 100)
        if v != int(v):                                   # decimals: keep one place
            lo, hi = round(v * MULT_LO / 100, 1), round(v * MULT_HI / 100, 1)
        out.append(base[last:n.start()])
        out.append(f"{lo}" if lo == hi else f"({lo}-{hi})")
        last = n.end()
    out.append(base[last:])
    total = MULT_HI - MULT_LO + 1
    return "".join(out), up / total, down / total
