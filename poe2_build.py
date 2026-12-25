"""
Path of Building 2 import: read a build's export code (base64 of zlib-compressed XML), list its equipped items,
and compare a copied item with the one the build wears in that slot, stat by stat.
"""
import base64
import re
import xml.etree.ElementTree as ET
import zlib

from poe2_trade import WEAPON_CLASSES

SLOT_FOR_CLASS = {"Boots": ["Boots"], "Gloves": ["Gloves"], "Helmets": ["Helmet"], "Body Armours": ["Body Armour"],
                  "Belts": ["Belt"], "Amulets": ["Amulet"], "Rings": ["Ring 1", "Ring 2"],
                  "Shields": ["Weapon 2"], "Tower Shields": ["Weapon 2"], "Crest Shields": ["Weapon 2"],
                  "Targes": ["Weapon 2"], "Bucklers": ["Weapon 2"], "Foci": ["Weapon 2"], "Quivers": ["Weapon 2"]}
KEY_STATS = ("Life", "EnergyShield", "Mana", "Spirit", "FireResist", "ColdResist", "LightningResist", "ChaosResist",
             "Armour", "Evasion", "TotalDPS", "CombinedDPS")
_NUM = re.compile(r"[+-]?\d+(?:\.\d+)?")
_SKIP = re.compile(r"^(Rarity|Unique ID|Item Level|Quality|Sockets|Rune|LevelReq|Implicits|Requires|Radius|"
                   r"Limited to|Selected Variant|Variant|Prefix|Suffix|Catalyst|Has Alt Variant|Armour|Evasion|"
                   r"Energy Shield|Ward|Spirit|Corrupted|Mirrored|Item Class|Crafted|Talisman)", re.I)


def decode(code):
    """The build XML from an export code (also accepts the XML itself)."""
    code = (code or "").strip()
    if code.startswith("<"):
        return code
    raw = code.replace("-", "+").replace("_", "/")
    raw += "=" * (-len(raw) % 4)
    return zlib.decompress(base64.b64decode(raw)).decode("utf-8", errors="replace")


def encode(xml):
    return base64.b64encode(zlib.compress(xml.encode("utf-8"))).decode().replace("+", "-").replace("/", "_")


def mod_lines(item_text):
    """A PoB item's mod lines, without PoB's {tags:..}{range:..} prefixes."""
    lines = [l.strip() for l in (item_text or "").splitlines() if l.strip()]
    out, after_impl = [], False
    for i, l in enumerate(lines):
        if l.lower().startswith("implicits:"):
            after_impl = True
            continue
        if not after_impl:
            continue
        l = re.sub(r"^(\{[^}]*\})+", "", l).strip()
        if l and not _SKIP.match(l) and l != "--------":
            out.append(l)
    return out


class Build:
    def __init__(self, code):
        root = ET.fromstring(decode(code))
        b = root.find("Build")
        self.level = int((b.get("level") if b is not None else 0) or 0)
        names = [b.get("ascendClassName"), b.get("className")] if b is not None else []
        self.cls = next((n for n in names if n and n not in ("None", "nil")), "")       # "None": no ascendancy yet
        self.stats = {}
        if b is not None:
            for ps in b.findall("PlayerStat"):
                try:
                    self.stats[ps.get("stat")] = float(ps.get("value"))
                except (TypeError, ValueError):
                    pass
        items = root.find("Items")
        self.items, self.slots = {}, {}
        if items is not None:
            for it in items.findall("Item"):
                self.items[it.get("id")] = it.text or ""
            sets = items.findall("ItemSet")
            active = items.get("activeItemSet")
            chosen = next((s for s in sets if s.get("id") == active), sets[0] if sets else None)
            for sl in (chosen.findall("Slot") if chosen is not None else []) + items.findall("Slot"):
                iid = sl.get("itemId")
                if iid and iid != "0" and iid in self.items:
                    self.slots.setdefault(sl.get("name"), self.items[iid])

    def item_name(self, slot):
        t = self.slots.get(slot, "")
        lines = [l.strip() for l in t.splitlines() if l.strip()]
        if len(lines) > 2 and re.match(r"Unique ID:|Item Level:|Quality:|LevelReq:|Implicits:", lines[2]):
            return lines[1]                               # magic and normal items: the name has the base in it
        return " · ".join(lines[1:3]) if len(lines) > 2 else (lines[1] if len(lines) > 1 else "")

    def slots_for(self, item_class):
        return [s for s in SLOT_FOR_CLASS.get(item_class, []) if s in self.slots] or (
            ["Weapon 1"] if "Weapon 1" in self.slots and item_class in WEAPON_CLASSES else [])

    def wears(self, item_class):
        """Is this a kind of item for the build? A jewel is, too: its places are in the tree, the engine finds them."""
        return item_class == "Jewels" or bool(self.slots_for(item_class))


def _stats(lines):
    """{template: total} of mod lines: 'Adds 5 to 10 Fire' counts as the average."""
    out = {}
    for l in lines:
        l = re.sub(r"\s*\((?:fractured|desecrated|rune|crafted|enchant|implicit)\)$", "", l, flags=re.I)
        l = re.sub(r"(\d)\([+-]?\d+(?:\.\d+)?-[+-]?\d+(?:\.\d+)?\)", r"\1", l)     # 25(15-25) -> 25
        nums = [float(n) for n in _NUM.findall(l)]
        key = _NUM.sub("#", l).replace("+#", "#").strip()
        if not nums:
            out[key] = out.get(key, 0) + 1
            continue
        v = sum(nums) / len(nums) if "#" in key and " to #" in key and len(nums) == 2 else nums[0]
        out[key] = out.get(key, 0) + v
    return out


def compare(new_lines, old_lines):
    """[(stat template, new value, old value, difference)] for every stat on either item, biggest changes first."""
    a, b = _stats(new_lines), _stats(old_lines)
    rows = [(k, a.get(k), b.get(k), (a.get(k) or 0) - (b.get(k) or 0)) for k in set(a) | set(b)]
    rows.sort(key=lambda r: (-(abs(r[3]) > 0), -abs(r[3])))
    return rows
