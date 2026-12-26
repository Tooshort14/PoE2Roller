"""
Upgrades (no GUI): the player's own character next to the guide he follows. What each place of gear has to keep, what to go for there, which items
for sale fit, and how far it still is to the guide.

- Two builds. The guide is the planner's My build (a Path of Building code or pobb.in link; a build file has gear but no numbers). The player's own is
  the file Path of Building 2 saves after an import (GGG takes no new apps, so this one can't log in and read a character), or a pasted code.
  same_fight(): both are calculated with the guide's settings (enemy, charges, flasks), so that it's like with like.
- needs(): what a new item has to bring, as amounts: the numbers with a bare item of that base against what the build has to have. Attributes for gear
  and gems, resistances up to the build's own maximum (75% to 90%, as it is now), Spirit that is reserved, movement speed on boots. goals: the player's
  own, for example 82% fire resistance or 20% to spare. When a build is short already, an item has to bring what the old one did. counting(),
  on_item(): what the item's lines have to say for that, where a point on it counts more than once (Kalandra's Touch copies the other ring, increased
  attributes) or for more than one need (Smith of Kitava: fire resistance and its maximum count for cold and lightning, too).
- plan(): a good rare for a place: the needed stats at the lowest tier that covers them, then the stats that bring the most, one by one, at the third
  best tier the character's level can use, in the middle of their rolls. Gains there put the places in order.
- search(), offers(): what the app asks the trade site: items with as many as possible of the stats that help most (three, then more or fewer by how many
  items there are), and the needs as "at least". The engine then says which of them is best. best_first() is the site's weighted sum, what one point
  of each stat brought: it puts everything in order, but only for somebody who is logged in, so it opens in the browser. Then the site takes 200
  points: 54 for the sum, 4 for each stat. Both and the price filter (without a currency it counts in Exalted Orbs, whatever was asked for) as in Path
  of Building's TradeQueryGenerator.lua, 0.27.
- listing_text(): a listed item the way Path of Building reads it (its TradeQueryRequests.lua), so the engine can put it on.
- fix(): an attribute that falls short can come from attribute passives instead (+5 each): changing one costs Gold.

Every gain is an estimate by Path of Building's engine (poe2_engine), prices are what sellers ask.
"""
import html
import itertools
import json
import math
import os
import re
import time
import xml.etree.ElementTree as ET

import poe2_engine as EN
import poe2_pobcraft as PC
import poe2_trade as TR
from poe2_affixes import template

ATTRIBUTES = (("Str", "Strength"), ("Dex", "Dexterity"), ("Int", "Intelligence"))
ELEMENTS = ("Fire", "Cold", "Lightning")
RESISTANCES = ELEMENTS + ("Chaos",)
WEIGHTS = {"damage": (1.0, 0.0), "both": (1.0, 1.0), "survivability": (0.0, 1.0)}
SLOTS = ("Weapon 1", "Weapon 2", "Helmet", "Body Armour", "Gloves", "Boots", "Amulet", "Ring 1", "Ring 2", "Ring 3", "Belt")
GOOD_TIER = 3             # a good rare: the third best tier of a stat (or better)
GOOD_MODS = 5             # and so many mods, the needed ones among them
LEAST = 0.004             # a stat that brings less than 0.4% isn't worth looking for

# the trade site's names of the item types
CATEGORY = {"Rings": "accessory.ring", "Amulets": "accessory.amulet", "Belts": "accessory.belt", "Helmets": "armour.helmet", "Body Armours": "armour.chest",
            "Gloves": "armour.gloves", "Boots": "armour.boots", "Quivers": "armour.quiver", "Foci": "armour.focus", "Bucklers": "armour.buckler",
            "Tower Shields": "armour.shield", "Crest Shields": "armour.shield", "Targes": "armour.shield", "Bows": "weapon.bow",
            "Crossbows": "weapon.crossbow", "Traps": "weapon.trap", "Talismans": "weapon.talisman", "Quarterstaves": "weapon.warstaff",
            "Staves": "weapon.staff", "Two Hand Swords": "weapon.twosword", "Two Hand Axes": "weapon.twoaxe", "Two Hand Maces": "weapon.twomace",
            "One Hand Swords": "weapon.onesword", "Spears": "weapon.spear", "Flails": "weapon.flail", "One Hand Axes": "weapon.oneaxe",
            "One Hand Maces": "weapon.onemace", "Sceptres": "weapon.sceptre", "Wands": "weapon.wand", "Daggers": "weapon.dagger", "Claws": "weapon.claw"}
JEWELLERY = ("Rings", "Amulets", "Belts")
# bases to choose from for a new item. Weapons: only those whose base gives no skill (a wand's, staff's or sceptre's does: the build may live from it).
# Jewellery: the plain ones, without those of a league, with a drawback, or that only a unique has.
SWING = ("Bows", "Crossbows", "Quarterstaves", "Spears", "Flails", "Claws", "Daggers", "One Hand Maces", "Two Hand Maces", "One Hand Swords", "Two Hand Swords",
         "One Hand Axes", "Two Hand Axes", "Quivers")
PLAIN = {"Rings": ("Iron", "Lazuli", "Ruby", "Sapphire", "Topaz", "Amethyst", "Emerald", "Pearl", "Prismatic", "Gold"),
         "Amulets": ("Crimson", "Azure", "Amber", "Jade", "Lapis", "Lunar", "Bloodstone", "Stellar", "Solar", "Gold"),
         "Belts": ("Rawhide", "Linen", "Wide", "Long", "Plate", "Ornate", "Mail", "Double", "Heavy", "Utility", "Fine")}


# ---------------------------------------------------------------------------------------------------------------
# two builds
# ---------------------------------------------------------------------------------------------------------------
def documents():
    """The player's Documents folder: it can be on another drive or in OneDrive."""
    found = []
    try:
        import ctypes
        buf = ctypes.create_unicode_buffer(260)
        if not ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, buf) and buf.value:
            found.append(buf.value)
    except Exception:                                            # not on Windows
        pass
    home = os.path.expanduser("~")
    return found + [d for d in (os.path.join(home, "Documents"), os.path.join(home, "OneDrive", "Documents")) if d not in found]


def build_folders(docs=None):
    """Where Path of Building 2 keeps its builds: the folder from its settings first, then the usual one. Only folders that are there."""
    out = []
    for d in docs or documents():
        home = os.path.join(d, "Path of Building (PoE2)")
        try:
            with open(os.path.join(home, "Settings.xml"), encoding="utf-8", errors="replace") as f:
                m = re.search(r'\bbuildPath="([^"]+)"', f.read())
            if m:
                out.append(html.unescape(m.group(1)))
        except OSError:
            pass
        out.append(os.path.join(home, "Builds"))
    return [d for d in dict.fromkeys(os.path.normpath(d) for d in out) if os.path.isdir(d)]


def newest_build(folder):
    """The build saved last in this folder or one below it, or ""."""
    best = ("", 0.0)
    for d, _dirs, names in os.walk(folder):
        for n in names:
            if n.lower().endswith(".xml") and not n.startswith("~~"):
                p = os.path.join(d, n)
                try:
                    t = os.path.getmtime(p)
                except OSError:
                    continue
                if t > best[1]:
                    best = (p, t)
    return best[0]


def read_file(path):
    """A build file's text. ValueError says in the player's words what is wrong with it."""
    try:
        with open(path, "rb") as f:
            raw = f.read(30_000_000)
    except OSError as e:
        raise ValueError(f"Couldn't open {os.path.basename(path)} ({e.strerror or type(e).__name__}).") from None
    text = raw.decode("utf-8-sig", errors="replace").strip()
    if text.startswith("<PathOfBuilding>"):
        raise ValueError("That build is from Path of Building for the first Path of Exile.")
    if not text.startswith("<"):
        raise ValueError(f"{os.path.basename(path)} isn't a Path of Building file.")
    try:
        root = EN.tree(text)
    except ET.ParseError:
        raise ValueError(f"{os.path.basename(path)} can't be read (it may just be being saved).") from None
    if root.tag != "PathOfBuilding2" or root.find("Build") is None:
        raise ValueError(f"{os.path.basename(path)} isn't a Path of Building 2 file.")
    return text


def _clean(title):
    return re.sub(r"\s*\{[^}]*\}\s*", " ", title or "").strip()


def _links(title):
    return set(re.findall(r"\w+", " ".join(re.findall(r"\{([^}]*)\}", title or ""))))


def at_stage(xml, title):
    """The guide with this stage's gear, and the passives, skills and settings that go with it: Path of Building links sets by the same title or by
    the same letters in {braces}. A stage it doesn't have: as it is."""
    root = EN.tree(xml)
    items = root.find("Items")
    sets = items.findall("ItemSet") if items is not None else []
    name = lambda s, n: _clean(s.get("title")) or ("Default" if len(sets) == 1 else f"Set {s.get('id') or n}")
    mine = next((s for n, s in enumerate(sets, 1) if name(s, n) == title), None)
    if mine is None:
        return xml
    items.set("activeItemSet", mine.get("id") or "1")
    links = _links(mine.get("title"))
    for part, one, active in (("Tree", "Spec", "activeSpec"), ("Skills", "SkillSet", "activeSkillSet"), ("Config", "ConfigSet", "activeConfigSet")):
        box = root.find(part)
        for n, s in enumerate(box.findall(one) if box is not None else [], 1):
            if (_clean(s.get("title")) or "Default") == title or links & _links(s.get("title")):
                box.set(active, str(n) if part == "Tree" else s.get("id") or str(n))
                break
    return ET.tostring(root, encoding="unicode")


def _settings(root, make=False):
    """The settings in use of a build, or None."""
    cfg = root.find("Config")
    if cfg is None:
        if not make:
            return None
        cfg = ET.SubElement(root, "Config", {"activeConfigSet": "1"})
    sets = cfg.findall("ConfigSet")
    if not sets:
        return ET.SubElement(cfg, "ConfigSet", {"id": "1"}) if make else cfg
    return next((s for s in sets if s.get("id") == cfg.get("activeConfigSet")), sets[0])


OWN_SETTINGS = re.compile(r"^(quest|resistancePenalty$)")        # the character's own: rewards he picked, how far the campaign is


def same_fight(own, guide):
    """The player's build with the guide's settings: enemy, charges, flasks, what counts as always up."""
    a, b = EN.tree(own), EN.tree(guide)
    theirs = _settings(b)
    if theirs is None:
        return own
    mine = _settings(a, make=True)
    for e in list(mine):
        if e.tag == "Placeholder" or e.tag == "Input" and not OWN_SETTINGS.match(e.get("name") or "") or e.tag == "CustomModifierBlock" and e.get("title") != "Campaign":
            mine.remove(e)
    level = None
    for e in theirs:
        name = e.get("name") or ""
        if e.tag == "Input" and not OWN_SETTINGS.match(name) or e.tag == "CustomModifierBlock" and e.get("title") != "Campaign":
            mine.append(e)
        if name == "enemyLevel":
            level = e.tag if e.tag == "Input" else level or e.get("number")
    if level != "Input":                                         # otherwise it goes by the character's level: not the same enemy
        build = b.find("Build")
        level = level or str(min(82, int(float((build.get("level") if build is not None else 0) or 82))))
        ET.SubElement(mine, "Input", {"name": "enemyLevel", "number": level})
    return ET.tostring(a, encoding="unicode")


def wear(xml, slot, raw):
    """The build with this item (Path of Building's text) in this place: the build's own name for it ("at" of the engine's places)."""
    root = EN.tree(xml)
    items = root.find("Items")
    if items is None:
        items = ET.SubElement(root, "Items", {"activeItemSet": "1"})
    sets = items.findall("ItemSet")
    box = next((s for s in sets if s.get("id") == items.get("activeItemSet")), sets[0] if sets else None)
    if box is None:
        box = ET.SubElement(items, "ItemSet", {"id": items.get("activeItemSet") or "1"})
    new = str(max([int(i.get("id") or 0) for i in items.findall("Item") if (i.get("id") or "").isdigit()], default=0) + 1)
    item = ET.Element("Item", {"id": new})
    item.text = "\n" + raw.strip() + "\n"
    items.insert(0, item)
    place = next((s for s in box.findall("Slot") if s.get("name") == slot), None)
    if place is None:
        place = ET.SubElement(box, "Slot", {"name": slot})
    place.set("itemId", new)
    return ET.tostring(root, encoding="unicode")


# ---------------------------------------------------------------------------------------------------------------
# what the build has to have
# ---------------------------------------------------------------------------------------------------------------
def goals_from(text):
    """The player's own goals from the settings (JSON), only what makes sense."""
    try:
        d = json.loads(text or "{}")
    except ValueError:
        return {}
    top = {"Fire": 90, "Cold": 90, "Lightning": 90, "Chaos": 90, "spare": 200, "Str": 2000, "Dex": 2000, "Int": 2000, "Spirit": 1000}
    out = {}
    for k, v in (d.items() if isinstance(d, dict) else ()):
        if k in top and isinstance(v, (int, float)) and not isinstance(v, bool) and 0 <= v <= top[k]:
            out[k] = int(v)
    return out


def _up(v):
    return int(math.ceil(v - 1e-6))


def needs(now, bare, goals=None, speed=0):
    """{what: how much} a new item has to bring. now: the numbers as worn, bare: with an item of the base without any mods. "MaxFire": of the maximum.
    speed: the movement speed on the boots worn now."""
    goals, out = goals or {}, {}

    def put(key, want, have, without, met=None):
        """A build that hasn't got what it should have (met): the new item only has to bring what the old one did."""
        short = _up((want if (have >= want if met is None else met) else have) - without)
        if short > 0:
            out[key] = short
    for k, _name in ATTRIBUTES:
        want = lambda n: max(n.get("Req" + k) or 0, goals.get(k) or 0)
        have = now.get(k) or 0
        put(k, want(bare), have, bare.get(k) or 0, have >= want(now))
    for k in RESISTANCES:
        aim, top, without = goals.get(k), EN.highest(now, k), EN.highest(bare, k)
        if aim is None and k == "Chaos":
            continue
        put("Max" + k, (now.get(k + "Resist") or 0) if aim is None else aim, top, without)                 # above 75%, too: what he has he keeps
        want = (max(top, without) if aim is None else aim) + (0 if k == "Chaos" else goals.get("spare") or 0)
        put(k, want, now.get(k + "ResistTotal") or 0, bare.get(k + "ResistTotal") or 0)
    put("Spirit", goals.get("Spirit") or 0, now.get("SpiritUnreserved") or 0, bare.get("SpiritUnreserved") or 0)
    if speed:
        out["Speed"] = _up(speed)
    return out


def speed_of(lines):
    """The movement speed among an item's lines."""
    return max([TR.line_value(l) or 0 for l in lines or [] if template(l) == NEED_LINE["Speed"]], default=0)


def need_words(key, n):
    """"6 Strength", "16% Cold Resistance"."""
    names = dict(ATTRIBUTES, Spirit="Spirit", Speed="Movement Speed", **{k: k + " Resistance" for k in RESISTANCES},
                 **{"Max" + k: f"maximum {k} Resistance" for k in RESISTANCES})
    return f"{n}{'' if key in ('Str', 'Dex', 'Int', 'Spirit') else '%'} {names[key]}"


def why(key, n, now, bare, goals=None):
    """One sentence for the player: why this item has to bring that."""
    goals = goals or {}
    names = dict(ATTRIBUTES)
    if key in names:
        gear, goal, have, gives = bare.get("Req" + key) or 0, goals.get(key) or 0, now.get(key) or 0, (now.get(key) or 0) - (bare.get(key) or 0)
        need, who = max(gear, goal), "Your gear and gems need" if gear >= goal else "Your goal is"
        if have < need:
            return f"{who} {need:.0f} {names[key]} and you have only {have:.0f}: {gives:.0f} of it comes from this item, so it has to come back."
        return f"{who} {need:.0f} {names[key]}. You have {'exactly ' if round(have) == round(need) else ''}{have:.0f}, and {gives:.0f} of it comes from this item."
    if key in RESISTANCES:
        total, gives = now.get(key + "ResistTotal") or 0, (now.get(key + "ResistTotal") or 0) - (bare.get(key + "ResistTotal") or 0)
        aim, spare = goals.get(key), 0 if key == "Chaos" else goals.get("spare") or 0
        want = (EN.highest(now, key) if aim is None else aim) + spare
        what = f"{'the ' if aim is None else 'your goal of '}{want - spare:.0f}%{' that count' if aim is None else ''}" + (f" and {spare}% to spare" if spare else "")
        if total < want:
            return f"You have {total:.0f}% {key} Resistance, less than {what}: {gives:.0f}% of it comes from this item, so it has to come back."
        return f"You have {total:.0f}% {key} Resistance altogether for {what}, and {gives:.0f}% comes from this item."
    if key.startswith("Max"):
        kind = key[3:]
        if goals.get(kind) is None:
            top = EN.highest(bare, kind)
            return f"Your {kind} Resistance is {now.get(kind + 'Resist') or 0:.0f}%, and without this item it couldn't be more than {top:.0f}%. If that's enough for you, set your own goal to {top:.0f}."
        return f"Your goal is {goals[kind]}% {kind} Resistance, and {n}% of the maximum comes from this item."
    if key == "Spirit":
        return f"{n} of the Spirit you use comes from this item." if not goals.get("Spirit") else f"{n} of your Spirit has to come from this item, to keep {goals['Spirit']} free."
    return f"Your boots have {n}% Movement Speed."


def to_go(now, goals):
    """[(what, how much is missing)] of the player's own goals that the build doesn't reach yet."""
    return [(k, m) for k, m, _goal in _to_go(now, goals)]


def _to_go(now, goals):
    """The same with the goal each belongs to: 82% fire resistance can be short of the maximum and of the resistance."""
    out = []
    for k in RESISTANCES:
        if goals.get(k) is not None:
            spare = 0 if k == "Chaos" else goals.get("spare") or 0
            for key, miss in (("Max" + k, goals[k] - EN.highest(now, k)), (k, goals[k] + spare - (now.get(k + "ResistTotal") or 0))):
                if _up(miss) > 0:
                    out.append((key, _up(miss), k))
    for k in ELEMENTS:
        if goals.get(k) is None and goals.get("spare"):
            miss = EN.highest(now, k) + goals["spare"] - (now.get(k + "ResistTotal") or 0)
            if _up(miss) > 0:
                out.append((k, _up(miss), "spare"))
    for k, have in [(k, now.get(k) or 0) for k, _name in ATTRIBUTES] + [("Spirit", now.get("SpiritUnreserved") or 0)]:
        if goals.get(k) and _up(goals[k] - have) > 0:
            out.append((k, _up(goals[k] - have), k))
    return out


def kind_name(slot, cls):
    """"ring", "helmet", "shield", "weapon": what a player calls the item for this place."""
    if not slot.startswith("Weapon"):
        return cls[:-1].lower() if cls in JEWELLERY else slot.lower()
    return {"Quivers": "quiver", "Foci": "focus", "Bucklers": "buckler", "Tower Shields": "shield", "Crest Shields": "shield", "Targes": "shield"}.get(cls, "weapon")


def raise_words(kind, found, pool, names):
    """Where a higher maximum of a resistance comes from: item types that can roll it (up to how much), and what the engine found (its question
    "raise"): what goes into sockets, and the passives that are the fewest points away."""
    lines = {NEED_LINE["Max" + kind]} | ({"+#% to all maximum elemental resistances"} if kind != "Chaos" else {"+#% to all maximum resistances"})
    best = {}
    for cls, bases in pool.items():
        for m in [m for side in ("prefix", "suffix") for m in next(iter(bases.values()), {}).get(side, [])]:
            text = (names.get(m[1]) or ("", ""))[1]
            if m[3] > 0 and template(text) in lines:
                best[cls] = max(best.get(cls, 0), TR.line_value(text) or 0)
    shields = max([v for c, v in best.items() if CATEGORY.get(c, "").startswith("armour.")], default=0)
    out = [f"a shield (up to +{shields:g}%)"] if shields else []
    out += [f"jewels (+{best['Jewels']:g}% each)"] if best.get("Jewels") else []
    out += [f"{x['name']} in {x['place']} ({x['line'].split(' ')[0]})" for x in (found or {}).get("sockets") or []]
    for x in ((found or {}).get("passives") or [])[:2]:
        out.append(f"the passive {x['name']}, {x['points']} point{'s' if x['points'] != 1 else ''} away ({x['line']})")
    return ", ".join(out)


class Stopped(Exception):
    """The player changed something: this work isn't wanted any more."""


# ---------------------------------------------------------------------------------------------------------------
# what to go for
# ---------------------------------------------------------------------------------------------------------------
NEED_LINE = {"Str": "+# to strength", "Dex": "+# to dexterity", "Int": "+# to intelligence", "Spirit": "+# to spirit", "Speed": "#% increased movement speed"}
NEED_LINE.update({k: f"+#% to {k.lower()} resistance" for k in RESISTANCES})
NEED_LINE.update({"Max" + k: f"+#% to maximum {k.lower()} resistance" for k in RESISTANCES})
ALL_ELEMENTS, ALL_MAXIMUM, ALL_ATTRIBUTES = "+#% to all elemental resistances", "+#% to all maximum elemental resistances", "+# to all attributes"
SHARED = ((tuple("Max" + k for k in ELEMENTS), ALL_MAXIMUM), (ELEMENTS, ALL_ELEMENTS), (tuple(k for k, _n in ATTRIBUTES), ALL_ATTRIBUTES))        # one line for several needs


def brings(line):
    """{need: how much}: what a line of an item gives of the things a build can need. "+15% to all Elemental Resistances": 15% of each."""
    t, v = template(line), TR.line_value(line) or 0
    m = re.fullmatch(r"\+#(%?) to (.+)", t)
    if not m:
        return {"Speed": v} if t == NEED_LINE["Speed"] else {}
    if not m.group(1):
        what = m.group(2).split(" and ")
        return {"Spirit": v} if what == ["spirit"] else {k: v for k, name in ATTRIBUTES if name.lower() in what or what == ["all attributes"]}
    m = re.fullmatch(r"(?:all )?(maximum )?(.*?) ?resistances?", m.group(2))
    if not m:
        return {}
    kinds = {"elemental": ELEMENTS, "": RESISTANCES}.get(m.group(2)) or [k for k in RESISTANCES if k.lower() in m.group(2).split(" and ")]
    return {("Max" if m.group(1) else "") + k: v for k in kinds}


def beside(needs_, locks):
    """The needs that the lines he keeps don't cover by themselves."""
    have = {}
    for l in locks or ():
        for k, v in brings(l).items():
            have[k] = have.get(k, 0) + v
    return {k: n for k, n in needs_.items() if have.get(k, 0) < n}


def short_name(text):
    """A stat in few words: "Adds (13-19) to (27-32) Fire damage to Attacks" -> "Fire damage to Attacks", "+(16-19)% to Chaos Resistance" -> "Chaos Resistance"."""
    out = []
    for part in text.split(" / "):
        t = re.sub(r"\(?[+-]?[\d.]+(?:-[\d.]+\))?%?", "#", part.strip())
        t = re.sub(r"^(?:adds |gain |grants |causes )?[+-]?#(?: to #)? (?:to |of )?", "", t, flags=re.I)
        t = re.sub(r"\bto # of ", "to part of ", t)
        t = re.sub(r" [+-]?#(?: of)?(?= |$)", "", t)
        out.append(re.sub(r"^maximum (Life|Mana|Energy Shield)$", r"\1", t))
    return " + ".join(out)


def in_words(names):
    """"Fire and Cold damage to Attacks, increased Armour": a list for the player, the same stat of several elements said once."""
    groups = {}
    for n in names:
        m = re.match(r"(Fire|Cold|Lightning|Chaos|Physical) (.+)$", n)
        groups.setdefault((bool(m), m.group(2) if m else n), []).append(m.group(1) if m else "")
    t = ", ".join((f"{', '.join(kinds[:-1])} and {kinds[-1]} " if len(kinds) > 1 else f"{kinds[0]} ") + rest if of_kind else rest for (of_kind, rest), kinds in groups.items())
    return t[:1].upper() + t[1:]


def rolls(text):
    """(lowest, highest) of what a tier's line can roll, the way the trade site counts it: the average of two numbers ("Adds 14 to 30")."""
    return tuple(TR.line_value(re.sub(r"\((-?[\d.]+)-(-?[\d.]+)\)", part, text.split(" / ")[0])) or 0.0 for part in (r"\1", r"\2"))


class Stat:
    """One stat a base can roll, at the tier to go for. floor: that tier (1 = best), text: with its ranges, lines: in the middle of them."""

    def __init__(self, fam, floor, names):
        self.fam, self.floor, self.side = fam, floor, fam.side
        self.text = names[fam.tiers[floor - 1][0]][1]
        self.lines = EN.middle(self.text)
        self.low = rolls(self.text)[0]
        self.gain, self.least, self.own = 0.0, 0, ""             # least: how much of it is needed, for a stat that has to be there; own: the line he keeps

    @property
    def name(self):
        return short_name(self.text)

    @property
    def value(self):
        return TR.line_value(self.lines) or 0.0

    @property
    def at_least(self):
        """"at least 16% to Cold Resistance": what a new item has to have of a needed stat."""
        line = self.own or re.sub(r"\(?[+-]?[\d.]+(?:-[\d.]+\))?", f"{self.least:g}", self.text.split(" / ")[0], count=1)
        return "at least " + line[:1].lower() + line[1:]

    @property
    def tight(self):
        """Not every roll of the tier is enough: 44% of the best tier's 41 to 45."""
        return self.least > self.low + 1e-6

    def serves(self, kinds):
        """Whether it brings the build closer to one of these (to_go's names)."""
        return any(NEED_LINE[k] in self.fam.temps or any(k in some and line in self.fam.temps for some, line in SHARED) for k in kinds)


def tiers_for(fam, ilvl):
    """The tiers (1 = best) an item of this level can roll, best first."""
    return [i + 1 for i, t in enumerate(fam.tiers) if t[1] <= ilvl and t[2] > 0]


def stats_for(one, names, ilvl, tier=GOOD_TIER):
    """[Stat] of everything a base can roll, each at its third best tier an item of this level can have."""
    out = []
    for fam in PC.families(one, names):
        can = tiers_for(fam, ilvl)
        if can and names.get(fam.tiers[can[min(tier, len(can)) - 1] - 1][0]):
            out.append(Stat(fam, can[min(tier, len(can)) - 1], names))
    return out


def item_level(level):
    """The highest item level that is useful to a character: an item asks for about 80% of the level its best mod needs."""
    return max(1, min(82, int((level or 100) / 0.8)))


def _ways(rest, most):
    """Every way to ask for the needs, the usual one first: [[(line, amount, the needs it is for)]]. Each need with a line of its own, or one line for all
    elements (all attributes) with the most of what they need, or with less of it and what's missing then on top. A higher maximum for all three: in one
    line first. most(line): how much a line can have; what's more than that takes both lines, too."""
    order, out = list(rest), [[(NEED_LINE[k], rest[k], (k,)) for k in rest if not any(k in kinds for kinds, _line in SHARED)]]
    for kinds, line in SHARED:
        some = {k: rest[k] for k in order if k in kinds}
        ways = [[(NEED_LINE[k], n, (k,)) for k, n in some.items()]]
        much = {n - most(NEED_LINE[k]) for k, n in some.items() if n > most(NEED_LINE[k]) > 0} | (set(some.values()) if len(some) > 1 else set())
        one = [[(line, x, tuple(some))] + [(NEED_LINE[k], n - x, (k,)) for k, n in some.items() if n > x] for x in sorted(much, reverse=True)]
        ways = one + ways if line == ALL_MAXIMUM and len(some) > 1 else ways + one
        out = [w + more for w in out for more in ways]
    return [sorted(w, key=lambda x: (order.index(x[2][0]), -len(x[2]))) for w in out]


def cover(must, one, names, ilvl, room, locks=()):
    """The needed stats as lines of a new item: ([Stat], [what doesn't fit, in words], {needs that don't fit}). Each at the lowest tier that is enough. locks:
    the lines he keeps, at the tier they have: what they bring isn't asked for again. When not every need gets a line of its own: one for several of
    them (_ways), so that as little as possible is missing."""
    fams, spans = {}, {}
    for f in PC.families(one, names):
        if len(f.temps) == 1 and tiers_for(f, ilvl):
            fams.setdefault(next(iter(f.temps)), f)

    def can(line):
        """[(tier, lowest, highest roll)] of a line, best first."""
        if line not in spans:
            f = fams.get(line)
            spans[line] = [(t, *rolls(names[f.tiers[t - 1][0]][1])) for t in tiers_for(f, ilvl)] if f else []
        return spans[line]

    def with_(got, line, amount, own=""):
        """got with this line on top, or None: this kind of item can't have so much of it, or there is no room. own: a line he keeps."""
        f = fams.get(line)
        if f is None or any(g.fam is f for g in got) or sum(g.side == f.side for g in got) >= room.get(f.side, 3):
            return None
        enough = [t for t, low, high in can(line) if (high if own else low) >= amount - 1e-6] or [t for t, _low, high in can(line)[:1] if high >= amount - 1e-6]
        if not enough:
            return None
        s = Stat(f, enough[-1], names)                                                        # a good roll of the best tier, when no tier is always enough
        s.least, s.own = amount, own
        if s.value < amount:
            s.lines = own or re.sub(r"[\d.]+", f"{amount:g}", s.lines, count=1)
        return got + [s]
    got, left, rest, others = [], [], dict(must), []
    for l in locks:                                                                           # first the lines he keeps that the build needs as well
        line, v, gives = template(l), TR.line_value(l) or 0, [k for k in brings(l) if k in rest]
        if not gives:
            others.append(l)
            continue
        need = rest[gives[0]] if line in NEED_LINE.values() else 0                            # a line for just this need: all of it at once
        took = 0
        for n, own in ([(need, "")] if need > v else []) + [(v, l)] + ([(need, "")] if 0 < need < v else []):
            new = with_(got, line, n, own)
            if new:
                got, took = new, n
                break
        left += [l] if took < v else []
        rest = {k: n - (took if k in gives else 0) for k, n in rest.items()}
        rest = {k: n for k, n in rest.items() if n > 0}
    best = None
    for way in _ways(rest, lambda line: max([high for _t, _low, high in can(line)], default=0)):
        new, lost = got, {}
        for line, n, keys in way:
            more = with_(new, line, n)
            new = more or new
            for k in () if more else keys:
                lost[k] = lost.get(k, 0) + n
        if best is None or len(lost) < len(best[1]):
            best = new, lost
        if not lost:
            break
    got, lost = best
    left += [need_words(k, n) for k, n in lost.items()]
    for l in others:
        new = with_(got, template(l), TR.line_value(l) or 0, l)
        got, left = (new, left) if new else (got, left + [l])
    return got, left, set(lost)


def counting(ask, slot, base, must):
    """How much a point on an item in this place counts in the build's numbers, for each need: (times, along). {need: times}: twice when Kalandra's Touch copies
    the ring, more with increased attributes; only what isn't once. along: it counts for another need as well (Smith of Kitava: fire resistance and its
    maximum for cold and lightning)."""
    much = {k: n if k.startswith("Max") else max(n, 100) for k, n in must.items() if k != "Speed"}
    if not much:
        return {}, False
    r = ask("rolls", {"slot": slot, "base": base, "with": [], "lines": [NEED_TEXT[k].format(n) for k, n in much.items()]})
    times, along = {}, False
    for (k, n), new in zip(much.items(), r["each"]):
        if r["now"] and new:
            got = {x: _has(new, x) - _has(r["now"], x) for x in much}
            times.update({k: got[k] / n} if got[k] > 0 and abs(got[k] / n - 1) > 0.005 else {})
            along = along or any(abs(v) > 0.5 for x, v in got.items() if x != k)
    return times, along


def on_item(ask, slot, base, plain, now, must, goals, times, along, speed=0):
    """{need: how much of it the item's line has to say}, where a point counts more than once or for more than one need (counting). One line after the other
    goes on a bare item, fire's first, and only what is still missing then takes the next one. A few percent (10 at most) more of a line are better than
    another line. plain: what the old item gave, without the base's own line, and without those few percent more."""
    if not times and not along:
        return dict(must)
    left, lines, out = {k: n for k, n in must.items() if k != "Speed"}, [], {}

    def then(k, n):
        r = ask("rolls", {"slot": slot, "base": base, "plain": plain, "with": lines + [NEED_TEXT[k].format(n)], "lines": []})["now"]
        return needs(now, r, goals, speed) if r else {}
    while left:
        k, n = next(iter(left.items()))
        n = max(1, int(n / times[k])) if k in times else n
        still = then(k, n)
        for _ in range(2):                                                                    # Path of Building rounds, up or down
            if k in still:
                n += 1
                still = then(k, n)
        out[k] = n
        left.pop(k)
        more = [_up(still[x] * n / (left[x] - still[x])) for x in left if x in still and still[x] < left[x]]
        if more and max(more) <= 10:
            n += max(more)
            still = then(k, n)
            out[k] = out[k] if plain else n
        left = {x: still[x] for x in left if x in still}
        lines.append(NEED_TEXT[k].format(n))
    return {k: out.get(k, n) for k, n in must.items() if k in out or k == "Speed"}


GOAL = 0.25               # reaching one of the player's own goals counts like 25% more damage or survivability


def _has(n, key):
    """How much of a goal's stat a build has: to_go's names."""
    if key.startswith("Max"):
        return EN.highest(n, key[3:])
    return (n.get("SpiritUnreserved" if key == "Spirit" else key + "ResistTotal" if key in RESISTANCES else key) or 0)


def valuer(now, goals=None, weight="both"):
    """A function: how good a build's numbers are, as one number. 0.1 more is about 10% more damage or survivability. What brings the player closer to a
    goal he set and hasn't reached counts, too."""
    wd, ws = WEIGHTS.get(weight, WEIGHTS["both"])
    parts = _to_go(now, goals or {})
    each = {g: GOAL / sum(x[2] == g for x in parts) for _k, _m, g in parts}               # "20% to spare" is one goal, not three

    def value(n):
        a, b = EN.damage(n), n.get("TotalEHP") or 0
        v = (wd * math.log(a) if a > 0 else 0.0) + (ws * math.log(b) if b > 0 else 0.0)
        return v + sum(each[g] * min(1.0, (_has(n, k) - _has(now, k)) / m) for k, m, g in parts)
    return value


def choose(found, got, room, total=GOOD_MODS):
    """The stats that bring the most, on top of the needed ones: never two of one kind, no more than fit, and nothing that brings
    next to nothing beside the best one."""
    out, taken = [], {t for g in got for t in g.fam.temps}
    groups = set().union(*[g.fam.groups for g in got]) if got else set()
    free = {side: room.get(side, 3) - sum(g.side == side for g in got) for side in ("prefix", "suffix")}
    best = max([s.gain for s in found], default=0)
    for s in sorted(found, key=lambda s: -s.gain):
        if s.gain < max(LEAST, best / 8) or len(got) + len(out) >= max(total, len(got) + 2):
            break
        if free[s.side] < 1 or s.fam.temps & taken or s.fam.groups & groups:
            continue
        out.append(s)
        free[s.side] -= 1
        taken |= s.fam.temps
        groups |= s.fam.groups
    return out


def bases_for(worn, guide, bases, stats, level, now):
    """The bases to choose from for a new item for this place, the first one if nothing speaks for another: the guide's alone when the character can wear it.
    Else his own; for armour the best one of its kind he can wear; for weapons and jewellery every other one, too (SWING, PLAIN). bases: {base: item
    class}, stats: poe2_pobcraft.load_base_stats(). []: there is none we know."""
    mine, about = (worn or {}).get("base"), lambda b: stats.get(b) or {}

    def can(base):
        lvl, *attr = about(base).get("req") or [0, 0, 0, 0]
        return max(lvl or 0, about(base).get("lvl") or 0) <= level and all((a or 0) <= max(now.get(k) or 0, now.get("Req" + k) or 0) for a, (k, _n) in zip(attr, ATTRIBUTES))
    if guide in bases and (mine not in bases or bases[mine] == bases[guide]) and can(guide):
        return [guide]
    if mine not in bases:
        return []
    usual = lambda b: not b.startswith(("Runeforged ", "Runemastered ", "Refined ", "Enriched "))        # made in a league, not found
    cls, kind = bases[mine], set(about(mine).get("def") or ())
    if kind:
        same = [b for b, c in bases.items() if c == cls and usual(b) and set(about(b).get("def") or ()) == kind and can(b)]
        total = lambda b: sum(about(b)["def"].values())
        if same and total(max(same, key=total)) > 1.1 * total(mine):
            return [max(same, key=total)]
        return [mine]
    if cls in PLAIN:
        return [mine] * (len(mine.split()) > 1) + [b for b in (f"{n} {cls[:-1]}" for n in PLAIN[cls]) if b in bases and b != mine and can(b)]
    if cls in SWING:
        return [mine] + [b for b, c in bases.items() if c == cls and b != mine and usual(b) and can(b)]
    return [mine]


def plan(ask, job, tell=lambda kind, data: None, stopped=lambda: False):
    """Work out every place of gear, one after the other. ask(what, with): the engine's answer. job: {"worn": the engine's slots of the player's build,
    "guide": {slot: {"text", "name", "base", "rarity"}}, "level", "goals", "weight", "keep": {slot: [lines]}, "skip": [slots], "pool": {class: {base:
    mods}}, "names": mod texts, "bases": base stats, "slots": (class, base) -> (prefixes, suffixes), "now": the build's numbers}.
    tell("slots", the engine's answer), then tell("row", one place) for each."""
    of = {b: c for c, bs in job["pool"].items() for b in bs}
    guide, now, goals, weight = job["guide"], job["now"], job["goals"], job["weight"]
    ilvl = item_level(job["level"])
    places = [s for s in SLOTS if s in job["worn"] or s in guide]
    theirs = lambda s: (guide.get(s) or {}).get("base") if (guide.get(s) or {}).get("rarity") != "unique" or s not in job["worn"] else None      # a unique's base says nothing
    use, value = {}, valuer(now, goals, weight)
    for s in places:
        some = bases_for(job["worn"].get(s), theirs(s), of, job["bases"], job["level"], now)
        if len(some) > 1:                                        # the one that does most for him, his own when it's as good
            worth = [value(n) if n else -9.0 for n in ask("bases", {"slot": s, "bases": some})["each"]]
            worth[0] += LEAST
            some = [some[worth.index(max(worth))]]
        use[s] = some[0] if some else None
    all_ = ask("slots", {"bases": {s: b for s, b in use.items() if b}, "guide": {s: g["text"] for s, g in guide.items() if g.get("text")}})
    tell("slots", all_)
    now, rows = all_["now"], []                                  # of the skill he picked, with its weapons
    job, value = dict(job, now=now, passives=all_["passives"]), valuer(now, goals, weight)
    for slot in places:
        if stopped():
            return rows
        at, his = all_["slots"].get(slot), guide.get(slot) or {}
        if at is None:
            continue
        worn = at.get("item")
        row = {"slot": slot, "at": at.get("at") or slot, "worn": worn, "base": use.get(slot), "cls": of.get(use.get(slot)), "needs": {}, "along": False, "why": [], "go": [], "keep": [], "left": [], "cant": set(), "bad": [], "new": None,
               "bare": None, "score": None, "weights": [], "good": [], "sum": 0, "guide": None, "same": False, "skip": slot in job["skip"], "ilvl": ilvl}
        if his:
            row["guide"] = {"name": his["name"], "base": his["base"], "rarity": his["rarity"], "text": his.get("text"), "hand": at.get("guide_hand"), "new": at.get("guide"),
                            "bad": _broken(his.get("text"), now, at["guide"], goals, job["keep"].get(slot), speed_of((worn or {}).get("lines"))) if at.get("guide") else []}
            if his["rarity"] == "unique" and at.get("guide") and not row["guide"]["bad"]:
                row["guide"]["score"] = value(at["guide"]) - value(now)
            row["same"] = bool(worn) and his["rarity"] == "unique" and worn["rarity"] == "UNIQUE" and worn["title"] == his["name"]
        if row["cls"] and at.get("bare") and not row["skip"] and not row["same"]:
            work_out(ask, job, row, at)
        rows.append(row)
        tell("row", row)
    return rows


def work_out(ask, job, row, at):
    """What to go for in one place, and what a good rare would bring."""
    now, goals, slot, base, ilvl = job["now"], job["goals"], row["slot"], row["base"], row["ilvl"]
    one, names, locks = job["pool"][row["cls"]][base], job["names"], job["keep"].get(slot) or []
    room = dict(zip(("prefix", "suffix"), job["slots"](row["cls"], base)))
    speed = speed_of((row["worn"] or {}).get("lines"))
    row["bare"] = at["bare"]
    all_ = needs(now, at["bare"], goals, speed)                                               # whatever it is that gives it: the base's own line counts, too
    times, along = counting(ask, slot, base, all_)
    row["needs"] = on_item(ask, slot, base, True, now, all_, goals, times, along, speed)
    row["along"] = len(row["needs"]) < len(all_)                                              # fire that counts for cold and lightning
    row["why"] = [(k, n, why(k, all_[k], now, at["bare"], goals) + (f" Each point of it on the item counts {round(times[k], 1):g} times on your build." if n != all_[k] and k in times else ""))
                  for k, n in row["needs"].items()]
    must = needs(now, at.get("base") or at["bare"], goals, speed)                             # what the mods have to bring
    must = on_item(ask, slot, base, False, now, must, goals, times, along, speed)
    row["keep"], row["left"], row["cant"] = cover(must, one, names, ilvl, room, locks)
    with_ = [l for s in row["keep"] for l in s.lines.split("\n")]
    least, found = {(s.side, s.fam.family): s.least for s in row["keep"]}, stats_for(one, names, ilvl)
    r = ask("rolls", {"slot": slot, "base": base, "with": with_, "lines": [s.lines for s in found]})
    if not r["now"]:
        return
    value = valuer(now, goals, job["weight"])
    start = value(r["now"])
    for s, new in zip(found, r["each"]):
        s.gain = value(new) - start if new else 0.0
    # he keeps 40 life: every item there has that, but more of it still helps. A second mod of the kind can't be on it
    row["weights"], row["good"] = weights(found), good_lines([s for s in found if s.low > least.get((s.side, s.fam.family), -1)])
    row["go"] = choose([s for s in found if (s.side, s.fam.family) not in least], row["keep"], room)
    row["sum"] = sum(1000 * s.gain for s in row["go"])
    r = ask("rolls", {"slot": slot, "base": base, "with": with_ + [l for s in row["go"] for l in s.lines.split("\n")], "lines": []})
    row["new"], row["text"] = r["now"] or None, r["text"]
    if row["new"]:
        row["bad"] = EN.warnings(now, row["new"], goals)
        spare = spare_passives(now, at["bare"], row["needs"], job["passives"], goals) if row["bad"] and row["cant"] else {}
        f = fix(ask, slot, r["text"], now, row["new"], spare, goals) if spare else None
        if f:                                                                                 # an attribute this kind of item can't have, from a few passives
            row.update(fix=f, new=f["new"], bad=[])
        row["score"] = value(row["new"]) - value(now)


def guide_gear(slots):
    """The guide's gear as the engine read it ("worn" of its look()), for plan()."""
    return {s: {"text": i["raw"], "name": i["title"], "base": i["base"], "rarity": {"RELIC": "unique"}.get(i["rarity"], i["rarity"].lower())} for s, i in slots.items()}


def craft_choices(ask, row, now, goals=None, weight="both"):
    """What a crafted item brings that has everything it has to keep and n of the stats to go for, whichever they are, n = 1, 2 ... all of them:
    [{"n", "damage": (lowest, highest) in %, "survivability": the same, "score": the weakest choice's, "mean"}]"""
    value, out = valuer(now, goals, weight), []
    with_ = [l for s in row["keep"] for l in s.lines.split("\n")]
    for n in range(1, len(row["go"]) + 1):
        lines = ["\n".join(s.lines for s in some) for some in itertools.combinations(row["go"], n)]
        got = [x for x in ask("rolls", {"slot": row["slot"], "base": row["base"], "with": with_, "lines": lines})["each"] if x]
        if got:
            gains, scores = [EN.verdict(now, x) for x in got], [value(x) - value(now) for x in got]
            span = lambda k: (min(g[k] for g in gains), max(g[k] for g in gains)) if gains[0][k] is not None else (None, None)
            out.append({"n": n, "damage": span(0), "survivability": span(1), "score": min(scores), "mean": sum(scores) / len(scores)})
    return out


def easiest(choices):
    """The one with the fewest stats that is always better than what he wears, whichever come, and brings a good part (40%) of what all of them would, on average."""
    return next((c for c in choices if c["score"] >= LEAST and c["mean"] >= 0.4 * choices[-1]["mean"]), choices[-1] if choices else None)


def order(rows):
    """(what to upgrade, best first, and what is fine as it is): a place where a good rare or the guide's own unique brings nothing isn't an upgrade. One
    where a new item can't give back what the build needs comes last."""
    best = lambda r: max([r["score"] if r["score"] is not None else -9.0] + ([r["guide"]["score"]] if r["guide"] and r["guide"].get("score") is not None else []))
    todo = [r for r in rows if not r["skip"] and not r["same"] and best(r) >= LEAST]
    costs = lambda r: bool(r["bad"]) and not (r["guide"] and r["guide"].get("score") is not None)
    return sorted(todo, key=lambda r: (costs(r), -best(r))), [r for r in rows if r not in todo]


# ---------------------------------------------------------------------------------------------------------------
# the trade site
# ---------------------------------------------------------------------------------------------------------------
def weights(found):
    """[(line, what one point of it brings, times 1000)], the most useful stats first. Only stats of one line: the others are made of the same ones."""
    out = [(s.lines, 1000 * s.gain / s.value, s.gain) for s in found if s.gain >= LEAST and "\n" not in s.lines and s.value]
    return [(line, w) for line, w, _g in sorted(out, key=lambda x: -x[2])]


NEED_ID = {"Str": "pseudo.pseudo_total_strength", "Dex": "pseudo.pseudo_total_dexterity", "Int": "pseudo.pseudo_total_intelligence",
           "Fire": "pseudo.pseudo_total_fire_resistance", "Cold": "pseudo.pseudo_total_cold_resistance", "Lightning": "pseudo.pseudo_total_lightning_resistance",
           "Chaos": "pseudo.pseudo_total_chaos_resistance", "Speed": "pseudo.pseudo_increased_movement_speed"}
NEED_TEXT = {"Str": "+{} to Strength", "Dex": "+{} to Dexterity", "Int": "+{} to Intelligence", "Spirit": "+{} to Spirit", "Speed": "{}% increased Movement Speed"}
NEED_TEXT.update({k: "+{}% to " + k + " Resistance" for k in RESISTANCES})
NEED_TEXT.update({"Max" + k: "+{}% to Maximum " + k + " Resistance" for k in RESISTANCES})


def _need_groups(needs_, index, locks, local, leave_out=(), lean=0):
    """The needs and the lines he keeps as "at least": groups for the query. lean: 1: without the site's totals (they take the most points), 2: only the first two
    needs. local: poe2_trade.own_lines(), which of its lines are the item's own and another stat on the site than the character's."""
    needs_, out = {k: n for k, n in beside(needs_, locks).items() if k not in leave_out}, []
    all_ = [needs_.pop(k) for k in SHARED[0][0] if k in needs_] if sum(k in needs_ for k in SHARED[0][0]) > 1 else []
    if all_ and index.find(f"+{max(all_)}% to all Maximum Elemental Resistances"):
        out.append({"id": index.find(f"+{max(all_)}% to all Maximum Elemental Resistances"), "value": {"min": max(all_)}, "disabled": False})
    for k, n in needs_.items():
        sid = None if lean else NEED_ID.get(k)
        if sid is None:                                          # Spirit and the maximum of a resistance have no total on the site
            sid = index.find(NEED_TEXT[k].format(n))
        if sid:
            out.append({"id": sid, "value": {"min": n}, "disabled": False})
    out, either = out[:2] if lean > 1 else out, []
    for line in locks or []:
        v, ids, sign = TR.line_value(line), index.find_all(line, "explicit", local), 1
        if not ids:
            ids, sign = index.other_words(line, "explicit", local)
        same = [{"id": sid, "disabled": False, **({"value": {"min": _least(v)} if sign > 0 else {"max": -_least(v)}} if v else {})} for sid in ids]
        if len(same) > 1:                                        # two stats with the same words: either will do
            either.append({"type": "count", "value": {"min": 1}, "filters": same})
        out += same if len(same) == 1 else []
    return ([{"type": "and", "filters": out}] if out else []) + either


def _least(v):
    return int(v) if v >= 1 else v


def _most(price):
    """The highest price as the site takes it. Rounded up: an item for exactly that much is among them."""
    return math.ceil(price * 10 - 1e-6) / 10 if price < 10 else math.ceil(price - 1e-6)


def _filters(row, level, most, attributes, lean=0, least=0):
    """The site's own filters: the kind of item, nothing the character is too low for, armour of the same kind and not a much worse one, the price."""
    local, worn = row["cls"] not in JEWELLERY, row["worn"] or {}
    out = {"type_filters": {"filters": {"category": {"option": CATEGORY[row["cls"]]}, "rarity": {"option": "nonunique"}}},
           "req_filters": {"filters": {"lvl": {"max": int(level)}}}}
    if local and attributes and not lean:
        for k, short in (("Str", "str"), ("Dex", "dex"), ("Int", "int")):
            out["req_filters"]["filters"][short] = {"max": int(max(attributes.get(k) or 0, attributes.get("Req" + k) or 0))}
    armour = {k: int(0.6 * v) for k, v in ((k, worn.get(k) or 0) for k in ("ar", "ev", "es")) if v >= 50}
    if armour and worn.get("base") and row["cls"] in TR.LOCAL_CLASSES and lean < 2:
        out["equipment_filters"] = {"filters": {k: {"min": v} for k, v in armour.items()}}
    if most:
        out["trade_filters"] = {"filters": {"price": {**({"min": int(least)} if least else {}), "max": _most(most)}}}
    return out


def good_lines(found):
    """The stats that help most, best first, each at the lowest roll of its good tier. Only stats of one line."""
    return [TR.tier_line(s.text)[0] for s in sorted(found, key=lambda s: -s.gain) if s.gain >= LEAST and " / " not in s.text]


def search(row, index, level, most=None, locks=(), leave_out=(), attributes=None, enough=2, lean=0, least=0):
    """The trade query for a place, one the site takes without a login: items with at least `enough` of the stats that help most (each at its good tier or
    better) and with the needs. A weighted sum would be the better question, but without a login the site refuses every one ("Query is too complex", even
    with a single stat: measured by another tool's author on 22 Dec 2026), so that one is for the browser: best_first().
    most, least: the highest and the lowest price in Exalted Orbs (the site counts every currency at its rate). leave_out: needs that come from somewhere else. attributes: the
    character's, for armour and weapons. lean: 1 or 2 for a simpler question. None: there aren't that many stats to look for."""
    good, seen = [], set()
    for line in row["good"]:
        ids = [i for i in index.find_all(line, "explicit", TR.own_lines(row["cls"]))[:2] if i not in seen]
        if ids and len(good) < (6, 5, 4)[lean]:
            seen.update(ids)
            good.append([{"id": i, "value": {"min": _least(TR.line_value(line) or 1)}, "disabled": False} for i in ids])
    if not good or enough > len(good):
        return None
    stats = [{"type": "count", "value": {"min": enough}, "filters": [f for g in good for f in g]}] + \
        _need_groups(row["needs"], index, locks, TR.own_lines(row["cls"]), set(leave_out) | set(row.get("cant") or ()), lean)
    return {"query": {"status": {"option": TR.MARKET_STATUS}, "filters": _filters(row, level, most, attributes, lean, least), "stats": stats},
            "sort": {"price": "asc"} if enough > 2 else {f"stat.{good[0][0]['id']}": "desc"}}       # three good ones: the cheapest of them first; fewer: the best rolls


def some(ids, most):
    """As many of a list sorted by price as can be tried: the cheapest ones and the dearest ones, because the best are often at the top of what he wants to pay."""
    return ids if len(ids) <= most else ids[:most - most // 2] + ids[len(ids) - most // 2:]


def pick(ids, most, enough):
    """Which ones of a search() for `enough` good stats to try: it is sorted by price for three and more, by the best rolls for fewer."""
    return some(ids, most) if enough > 2 else ids[:most]


def offers(client, league, make, lean=0, want=20):
    """Ask the trade site for items to try, those with the most of the good stats, in as few requests as possible: it allows 30 in ten minutes. First for
    four of the stats; with hundreds of those for five, with under ten for three, two, one. The ones with a stat less are only taken when there are under ten:
    of a hundred real items (25 Dec 2026) none of those came near the best ones. make(enough, lean): the query or None.
    The answer: {"found": the site's entries, those with more of the stats first, "total": how many the last search they are from found, "least": how many of
    the good stats that one asked for, "enough": the most any of them has, "by": the last ones are the cheapest and the dearest ("price") or have the best
    "rolls" (search's order), "lean": how simple the questions had to be, "cut": why there is more it didn't get to see, or ""}. Mostly one search and two
    times ten items."""
    hits, few, cut = {}, want // 2, ""

    def search_(enough):
        nonlocal lean
        while make(enough, lean) is not None:
            try:
                hits[enough] = client.search(make(enough, lean), league)
                return hits[enough][0]
            except TR.TooComplex:
                if lean > 1:
                    raise
                lean += 1
        return 0
    try:
        n = search_(4)
        if n > 15 * want:                                            # one in 60 or fewer has one more of them: with less the answer is "none"
            search_(5)
        for enough in (3, 2, 1):
            n = n if n >= few else search_(enough)
    except (TR.RateLimited, TR.TooComplex, OSError) as e:            # what it said before that counts
        if not any(ids for _n, ids, _q in hits.values()):
            raise
        cut = "" if isinstance(e, TR.TooComplex) else f"{e}" if isinstance(e, TR.RateLimited) else "it didn't answer"
    found, seen, last = [], set(), min(hits, default=0)
    for enough in sorted(hits, reverse=True):
        _n, ids, which = hits[enough]
        most = 0 if len(seen) >= few else few if seen else want
        ids = [i for i in ids if i not in seen]
        ids = pick(ids, most, enough)
        if ids:
            seen.update(ids)
            last = enough
        for i in range(0, len(ids), 10):
            try:
                found += client.fetch(ids[i:i + 10], which)
            except (TR.RateLimited, OSError) as e:
                if not found:
                    raise
                cut = cut or (f"{e}" if isinstance(e, TR.RateLimited) else "it didn't answer")
    return {"found": found, "total": hits[last][0] if hits else 0, "least": last, "enough": max([k for k, h in hits.items() if h[1]], default=0),
            "by": "price" if last > 2 or not found else "rolls", "lean": lean, "cut": cut}


def jobs(rows, index, level, most, keep, attributes):
    """What a budget plan asks the trade site for: [(slot, make, query)] for stock(). rows: the places, the best first. most: his money in Exalted Orbs.
    keep: {slot: lines he keeps}. query: the guide's unique, where that one is better than a good rare. make(enough, lean, low): with low, only from a tenth of
    what every place gets when all get the same; None when that is less than 100 Exalted Orbs."""
    out, least = [], most / max(len(rows), 1) / 10
    for row in rows:
        his, known = row["guide"], bool(row["weights"]) and row["cls"] in CATEGORY
        better = bool(his) and his["rarity"] == "unique" and not row["same"] and his.get("score") is not None and his["score"] > (row["score"] or 0)
        make = (lambda enough, lean, low=0, row=row: None if low and least < 100 else
                search(row, index, level, most, keep.get(row["slot"], ()), attributes=attributes, enough=enough, lean=lean, least=low and least)) if known else lambda *_: None
        if known or better:
            out.append((row["slot"], make, unique_search(his["name"], his["base"], most) if better else None))
    return out


def question(q):
    """What a search asks for, as text: the same for two that only name their stats in another order."""
    what = dict(q.get("query") or q)
    what["stats"] = [dict(g, filters=sorted(g["filters"], key=lambda f: f["id"])) for g in what.get("stats") or ()]
    return json.dumps(what, sort_keys=True)


ASKS = 18                 # questions for one budget plan: the site allows 30 in ten minutes, and each item he opens in his browser afterwards takes two


def stock(client, league, jobs, asks, lean=0, tell=lambda slot, at, of: None):
    """What is for sale for a budget plan: one question and ten items (mixed()) for every place; what is left of `asks` questions goes to ten more of the places
    that can bring the most. jobs: [(slot, make, query)] as from jobs(), the best first; query: the search for the guide's unique item, or
    None. Two places with the same question (two maces, and nothing they have to keep) share the answer. tell: the place, which one of how many (0: ten more).
    {"found": {slot: the site's entries}, "late": the places it didn't get to because the site was busy, "hard": those whose question is too complex for it however simple it
    gets, "lean": how simple the questions had to be}"""
    found, lists, seen, late, hard, used, broke, first, same = {}, {}, {}, [], [], 0, None, {}, {}
    for slot, make, query in jobs:
        twin = first.setdefault((next((question(q) for q in (make(n, lean) for n in (4, 3, 2, 1)) if q), slot), json.dumps(query)), slot)
        if twin != slot:
            same[slot] = twin
    jobs = [j for j in jobs if j[0] not in same]

    def search_(slot, make, enough, low):
        nonlocal lean, used
        while make(enough, lean, low) is not None:
            used += 1
            try:
                n, ids, which = client.search(make(enough, lean, low), league)
                lists[slot].append((ids, which))
                return n
            except TR.TooComplex:
                if lean > 1:
                    raise
                lean += 1
        return 0

    def take(slot, most=10):
        nonlocal used
        for ids, which in lists[slot]:
            ids = mixed([i for i in ids if i not in seen[slot]], most)
            if ids:
                used, most = used + 1, most - len(ids)
                seen[slot].update(ids)
                found[slot] += client.fetch(ids, which)
    for at, (slot, make, query) in enumerate(jobs, 1):
        if broke:
            late.append(slot)
            continue
        tell(slot, at, len(jobs))
        found[slot], lists[slot], seen[slot], n = [], [], set(), 0
        try:
            for enough, low in ((4, 1), (4, 0), (3, 1), (3, 0), (2, 0), (1, 0)):             # five to choose from are enough; low: without the ones for pennies
                n = n if n >= 5 else search_(slot, make, enough, low)
            take(slot)
            if query:
                used += 1
                _n, ids, which = client.search(query, league)
                if ids:
                    used += 1
                    found[slot] += client.fetch(ids[:10], which)
        except (TR.RateLimited, TR.TooComplex, OSError) as e:
            broke = broke if isinstance(e, TR.TooComplex) else e
            if not found[slot]:
                (hard if isinstance(e, TR.TooComplex) else late).append(slot)
                del found[slot]
    if not found and (broke or hard):
        raise broke or TR.TooComplex("every question")
    try:
        for slot, _make, _query in jobs if not broke else ():
            if used < asks and any(i not in seen[slot] for ids, _which in lists[slot] for i in ids):
                tell(slot, 0, len(jobs))
                take(slot)
    except (TR.RateLimited, OSError):                                # every place had its turn
        pass
    found.update({slot: found[twin] for slot, twin in same.items() if twin in found})
    also = lambda some_: some_ + [slot for slot, twin in same.items() if twin in some_]
    return {"found": found, "late": also(late), "hard": also(hard), "lean": lean}


MOST = 200                # points the site takes for one query of somebody who is logged in
SUM, STAT, FILTER = 54, 4, 3


def best_first(row, index, level, most=None, locks=(), attributes=None):
    """The trade query for the player's browser: every stat with what a point of it brings, the site puts the best first. Only for somebody who is logged
    in there. None when there is nothing to look for."""
    must, filters = _need_groups(row["needs"], index, locks, TR.own_lines(row["cls"]), row.get("cant") or ()), _filters(row, level, most, attributes)
    left = MOST - SUM - 2 * STAT - STAT * sum(len(g["filters"]) for g in must) - 8 - FILTER * sum(len(f["filters"]) for k, f in filters.items() if k != "type_filters")          # 8: to spare
    sums, seen = [], set()
    for line, w in row["weights"]:
        for sid in index.find_all(line, "explicit", TR.own_lines(row["cls"]))[:2]:
            if left < STAT:
                break
            if sid not in seen:
                seen.add(sid)
                sums.append({"id": sid, "value": {"weight": round(w, 2)}, "disabled": False})
                left -= STAT
    if not sums:
        return None
    return {"query": {"status": {"option": TR.MARKET_STATUS}, "filters": filters,
                      "stats": [{"type": "weight", "value": {"min": max(1, int(row["sum"] / 4))}, "filters": sums}] + must},
            "sort": {"statgroup.0": "desc"}}


def unique_search(name, base, most=None):
    """The trade query for the guide's own unique, cheapest first."""
    f = {"type_filters": {"filters": {"rarity": {"option": "unique"}}}}
    if most:
        f["trade_filters"] = {"filters": {"price": {"max": _most(most)}}}
    q = {"status": {"option": TR.MARKET_STATUS}, "name": name, "filters": f, "stats": [{"type": "and", "filters": []}]}
    if base and base != name:
        q["type"] = base
    return {"query": q, "sort": {"price": "asc"}}


def seller_search(row):
    """The trade page with one listed item: this seller's items of that base."""
    f = {"trade_filters": {"filters": {"account": {"input": row["seller"]}}}}
    return {"query": {"status": {"option": "any"}, "type": row["base"], "filters": f, "stats": [{"type": "and", "filters": []}]}, "sort": {"price": "asc"}}


def words(text):
    """The game's text without its marks: "[Resistances|Cold Resistance]" is "Cold Resistance"."""
    return TR.mod_line({"description": text})[0]


def _mod(line, before=""):
    """One listed mod with Path of Building's marks. The site sends {"description", "flags": {"fractured": true}}; until 1.0 it was only the text."""
    if not isinstance(line, dict):
        return before + words(str(line or ""))
    return before + "".join("{%s}" % k for k, v in (line.get("flags") or {}).items() if v) + words(line.get("description") or "")


def listing_text(item):
    """A listed item as Path of Building reads it, so that the engine can put it on."""
    value = lambda p: str(p["values"][0][0]) if p.get("values") else ""
    props = {words(p.get("name") or ""): value(p) for p in item.get("properties") or []}
    out = ["Rarity: " + (item.get("rarity") or "Rare")]
    if item.get("name"):
        out.append(words(item["name"]))
    out.append(words(item.get("typeLine") or item.get("baseType") or ""))
    for theirs, ours in (("Charm Slots", "Charm Slots"), ("Spirit", "Spirit"), ("Armour", "Armour"), ("Evasion Rating", "Evasion"), ("Energy Shield", "Energy Shield")):
        if props.get(theirs):
            out.append(f"{ours}: {props[theirs]}")
    if item.get("ilvl"):
        out.append(f"Item Level: {item['ilvl']}")
    if props.get("Quality"):
        out.append("Quality: " + props["Quality"].strip("+%"))
    if item.get("sockets"):
        out.append("Sockets: " + " ".join("S" for _s in item["sockets"]))
    for r in item.get("requirements") or []:
        if words(r.get("name") or "") == "Level":
            out.append("LevelReq: " + value(r))
    above = [_mod(l, "{enchant}") for l in item.get("enchantMods") or []] + [_mod(l, "{enchant}{rune}") for l in item.get("runeMods") or []] + \
        [_mod(l) for l in item.get("implicitMods") or []]
    out += [f"Implicits: {len(above)}"] + above
    mods = [_mod(l) for l in item.get("explicitMods") or []]
    plain = {re.sub(r"\{[a-z]+\}", "", m) for m in mods}
    for key, mark in (("fracturedMods", "{fractured}"), ("desecratedMods", "{desecrated}"), ("craftedMods", "{crafted}")):     # listed apart, or among the others
        mods += [m for m in (_mod(l, mark) for l in item.get(key) or []) if re.sub(r"\{[a-z]+\}", "", m) not in plain]
    out += mods
    for key, line in (("mirrored", "Mirrored"), ("doubleCorrupted", "Twice Corrupted"), ("corrupted", "Corrupted"), ("sanctified", "Sanctified")):
        if item.get(key) and not (key == "corrupted" and item.get("doubleCorrupted")):
            out.append(line)
    return "\n".join(out)


def readable(text):
    """listing_text() as a player reads an item."""
    title, props, own, lines, left = [], {}, [], [], None
    for l in text.split("\n"):
        key, _, value = l.partition(": ")
        if left is None:
            if key == "Implicits":
                left = int(value)
            elif value:
                props[key] = value
            else:
                title.append(l)
            continue
        marks, l = set(re.findall(r"\{([a-z]+)\}", l)), re.sub(r"\{[a-z]+\}", "", l)
        (own if left else lines).append(("Rune: " if "rune" in marks else "") + l + "".join(f" ({m})" for m in ("fractured", "crafted", "desecrated") if m in marks))
        left -= bool(left)
    sockets = len(props.get("Sockets", "").split())
    say = lambda key, words: [words.format(props[key])] if key in props else []
    parts = [[x for k in ("Armour", "Evasion", "Energy Shield", "Spirit", "Charm Slots") for x in say(k, k + " {}")],
             say("Item Level", "Item level {}") + say("LevelReq", "requires level {}"),
             say("Quality", "Quality +{}%") + ([f"{sockets} socket{'s' if sockets > 1 else ''}"] if sockets else [])]
    return "\n\n".join("\n".join(x) for x in (title + [", ".join(p) for p in parts if p], own, lines) if x)


def plain(n):
    """A number the way somebody types it: 5, 2.5, 1,234,567."""
    return f"{n:,.10g}"


def listing(entry, to_div):
    """One listing of the site: {"name", "base", "price" (Divine Orbs, None: a currency without a rate), "asks", "cost" (as the site has it), "seller", "text"}, or None."""
    item, lst = (entry or {}).get("item") or {}, (entry or {}).get("listing") or {}
    if not item or not lst:
        return None
    p = lst.get("price") or {}
    asks = f"{plain(p['amount'])} {p['currency']}" if isinstance(p.get("amount"), (int, float)) and p.get("currency") else ""
    return {"name": words(item.get("name") or item.get("typeLine") or ""), "base": words(item.get("baseType") or item.get("typeLine") or ""), "price": to_div(p) if asks else None,
            "asks": asks, "cost": p, "seller": ((lst.get("account") or {}).get("name") or ""), "text": listing_text(item), "corrupted": bool(item.get("corrupted"))}


def priced(found, to_div):
    """The same listing at the rates of now."""
    return dict(found, price=to_div(found["cost"]) if found["asks"] else None)


# ---- what he counts his money in: {its name: (the trade site's word, the one on the page)}
COINS = {"Divine": ("divine", "div"), "Chaos": ("chaos", "chaos"), "Exalted": ("exalted", "ex")}


def per_divine(coin, cpd, epc):
    """How many of these orbs a Divine Orb is worth. cpd: Chaos per Divine, epc: Exalted per Chaos."""
    return {"Chaos": cpd, "Exalted": cpd * epc}.get(coin, 1)


def amount(divine, coin="Divine", rate=1):
    """So many Divine Orbs in the orb he counts in: "7.0 div", "2,380 ex". rate: per_divine()."""
    n, word = divine * rate, COINS.get(coin, COINS["Divine"])[1]
    if n < 0.05:
        return f"< 0.1 {word}"
    text = f"{n:,.0f}" if n >= (100 if word == "div" else 10) else f"{n:,.1f}"          # nobody pays a tenth of a Chaos Orb
    return f"{text[:-2] if text.endswith('.0') and word != 'div' else text} {word}"


def asking(asks, worth, coin="Divine", rate=1):
    """What the seller asks. In another orb than the one he counts in: that one in brackets. worth: in Divine Orbs, None: unknown."""
    own = next((name for name, (site, _word) in COINS.items() if asks.endswith(" " + site)), "")
    if own:
        asks = asks[:-len(COINS[own][0])] + COINS[own][1]
    return (asks or "no price") + (f" (≈ {amount(worth, coin, rate)})" if worth is not None and own != coin and worth * rate >= 0.1 else "")


def has_line(raw, line):
    """Whether an item (Path of Building's text) has this line, at least as high. His runes don't count: they are on every item that is tried."""
    it, want, t = PC.PobItem("", raw), TR.line_value(line) or 0, template(line)
    same = [TR.line_value(text) or 0 for text, f in it.mods + it.implicits if template(text) == t and "rune" not in f]
    return bool(same) and sum(same) >= want - 1e-6


def rate(ask, slot, found, now, goals, weight="both", locks=(), speed=0):
    """Put every listed item on and say what it brings: the same rows, best first, those that break something at the end. An item that can't be worn or
    read is left out."""
    if not found:
        return []
    r = ask("try", {"slot": slot, "items": [f["text"] for f in found]})
    out, value = [], valuer(now, goals, weight)
    for f, got in zip(found, r["each"]):
        if not got:
            continue
        new = got["new"]
        d, s = EN.verdict(now, new)
        out.append(dict(f, raw=got["raw"], damage=d, survivability=s, score=value(new) - value(now), bad=_broken(got["raw"], now, new, goals, locks, speed), rows=EN.rows(now, new), unread=got["left"],
                        lost=got["lost"], hand=got.get("hand"), new=new))
    return sorted(out, key=lambda x: (bool(x["bad"]), -x["score"]))


def rate_again(rows, now, goals, weight="both", locks=(), speed=0):
    """The same items after the player changed what he wants: no question to the engine or the trade site."""
    value, out = valuer(now, goals, weight), []
    for r in rows:
        out.append(dict(r, bad=_broken(r["raw"], now, r["new"], goals, locks, speed), score=value(r["new"]) - value(now)))
    return sorted(out, key=lambda x: (bool(x["bad"]), -x["score"]))


def fixed_again(rows, now, goals, weight="both", locks=(), speed=0):
    """The same for the ones that fit after a few passives are switched: those that still do, the best first."""
    value = valuer(now, goals, weight)
    return sorted((dict(r, score=value(r["fix"]["new"]) - value(now)) for r in rows if not _broken(r["raw"], now, r["fix"]["new"], goals, locks, speed)), key=lambda r: -r["score"])


def _broken(raw, now, new, goals, locks, speed, beside_=None):
    """What the player would lose with an item that he needs or wants to keep, and whether he can wear it yet. beside_: the numbers with his old item and everything
    else that is new, when a budget plan has more than this one."""
    req = re.search(r"^LevelReq: (\d+)", raw or "", re.M)
    bad = [f"It needs level {req[1]}: you are {now['Level']:.0f}."] if req and now.get("Level") and int(req[1]) > now["Level"] else []
    bad += EN.warnings(now, new, goals) + [f"It doesn't have what you want to keep: {l}." for l in locks or [] if not has_line(raw, l)]
    slower = round((((beside_ or now).get("EffectiveMovementSpeedMod") or 1) - (new.get("EffectiveMovementSpeedMod") or 1)) * 100)
    return bad + ([f"It makes you {slower}% slower."] if speed and slower > 0 else [])


def best_value(rows):
    """The one that brings the most for its price, among those that are better and break nothing. None when nothing has a price."""
    able = [r for r in rows if not r["bad"] and r["price"] and r["score"] >= LEAST]
    return max(able, key=lambda r: r["score"] / r["price"], default=None)


# ---------------------------------------------------------------------------------------------------------------
# the budget plan: what to buy with so many Divine Orbs, and in which order
# ---------------------------------------------------------------------------------------------------------------
def evenly(ids, most):
    """So many of a list sorted by price, from all over it."""
    return ids if len(ids) <= most else ids[:max(most, 0)] if most < 2 else [ids[i * (len(ids) - 1) // (most - 1)] for i in range(most)]


def mixed(ids, most):
    """So many of a list sorted by price for a budget plan: one half are the cheapest, the others from all over the rest. Of seven ways to choose ten, tried with the
    real items of nine places (25 Dec 2026), it's the one without a weak spot: the cheapest ten fall behind for 100 Divine, ten from all over the list for 10."""
    return ids[:most - most // 2] + evenly(ids[most - most // 2:], most // 2)


def shopping(ask, places, now, money, goals=None, weight="both", locks=None, speeds=None, tick=lambda: None, told=None, start=None):
    """What to buy with `money` Divine, one item a place. places: {place: [listing()]}; locks, speeds: {place: ...} as in rate(). The engine tries the
    items together: one more fire resistance ring doesn't help when the first one was enough, and two items that each leave just enough resistance can be
    short together. tick() is called between two questions and may raise. start: {place: item} of an earlier plan; when the money is enough for it, this one
    isn't worse.
    [{"slot", "item", "paid", "damage", "survivability", "bad", "rows"}] in the order to buy them: what brings the most for its price first, and never something
    that breaks the build until the next one is there (if there is no such order, bad says what). paid and the percentages are for everything up to that line,
    rows says what this one changes.
    told gets {"tried": how many different items went on, "odd": how many couldn't be counted (no price, a base the engine doesn't know), "rest": {place: why it isn't on
    the list: "none" for sale for that money, "odd" ones only, "no" better one, no "money" left}}."""
    value, plan, seen, useless = valuer(now, goals, weight), {}, {}, set()
    who = lambda r: (r["seller"], r["text"])
    rows = {slot: [r for r in found if r["price"] is not None and r["price"] <= money + 1e-9] for slot, found in places.items()}
    strange = {who(r) for found in places.values() for r in found if r["price"] is None}

    def look(slot, items, others):
        """These items on his build, one at a time, with others = {place: text} on as well: what can be worn, and in sight[slot] the numbers without any of them."""
        tick()
        a = ask("try", {"slot": slot, "items": [r["text"] for r in items], "worn": others})
        base, sight[slot] = value(a["now"]), a["now"]
        if not others:                                               # with nothing else on, one that can't be worn can't be read
            strange.update(who(r) for r, g in zip(items, a["each"]) if not g)
        return [dict(r, raw=g["raw"], new=g["new"], unread=g["left"], lost=g["lost"], hand=g.get("hand"), gain=value(g["new"]) - base,
                     bad=_broken(g["raw"], now, g["new"], goals, (locks or {}).get(slot), (speeds or {}).get(slot) or 0, a["now"])) for r, g in zip(items, a["each"]) if g]
    sight = {}

    def around(slot):
        return {s_: r["raw"] for s_, r in plan.items() if s_ != slot}

    def step(slot):
        """The best next move in this place, as far as it was looked at: (gain for the price, item)."""
        had, left, taken = plan.get(slot), money - sum(r["price"] for r in plan.values()), {who(r) for s_, r in plan.items() if s_ != slot}
        had = next((r for r in seen[slot][1] if had and who(r) == who(had)), None)
        gain, paid = (had["gain"], had["price"]) if had else (0.0, 0.0)
        able = [r for r in seen[slot][1] if not r["bad"] and r["gain"] >= gain + LEAST and r["price"] - paid <= left + 1e-9 and who(r) not in taken and (slot, who(r)) not in useless]
        return max(((r["gain"] - gain) / max(r["price"] - paid, 0.001), i) for i, r in enumerate(able)) + (able,) if able else None

    def fresh(slot):
        others = around(slot)
        if seen.get(slot, (None,))[0] != others:
            seen[slot] = others, look(slot, rows[slot], others)
            return True
        return False

    def drop():
        """One that brings nothing any more beside what came after it (the ring for the resistance that the belt has as well): off the list, unless the build
        breaks without it. Its money is free again."""
        for slot, r in sorted(plan.items(), key=lambda x: -x[1]["price"]):
            mine = next((x for x in seen[slot][1] if who(x) == who(r)), None)
            if mine is None or mine["gain"] < LEAST and not EN.warnings(now, sight[slot], goals):
                useless.add((slot, who(r)))
                del plan[slot]
                return True
        return False

    def clash(some_):
        """Two places that can't go together: the same item, or a weapon for both hands and something in the other one."""
        if some_ and some_.get("Weapon 1", {}).get("hand") and "Weapon 2" in some_:
            return "Weapon 1", "Weapon 2"
        return next(((a, b) for a in some_ or () for b in some_ if a < b and who(some_[a]) == who(some_[b])), None)

    def another():
        """Step by step can end beside the best choice, with money left that is too little for the next step anywhere. So the best sum of all places is worked
        out as if the items didn't change each other, and taken when the engine agrees that it's better."""
        parts, barred, new = 200, set(), None
        while new is None or clash(new):
            if new:                                                  # two rings can pick the same one: it stays where it brings more
                a, b = clash(new)
                worse = a if new[a]["gain"] < new[b]["gain"] else b
                barred.add((worse, who(new[worse])))
            table = [(0.0, {})] * (parts + 1)
            for slot in seen:
                able = [(r, math.ceil(r["price"] / money * parts - 1e-6)) for r in seen[slot][1] if not r["bad"] and r["gain"] >= LEAST and (slot, who(r)) not in barred | useless]
                table = [max([table[m]] + [(table[m - c][0] + r["gain"], dict(table[m - c][1], **{slot: r})) for r, c in able if c <= m], key=lambda x: x[0]) for m in range(parts + 1)]
            best, new = table[-1]
        return best >= sum(next(r["gain"] for r in seen[slot][1] if who(r) == who(r_)) for slot, r_ in plan.items()) + 2 * LEAST and better(new)

    def better(new):
        """Take these instead, when the engine agrees that they bring more together."""
        whole = lambda some_: [x for slot, r in some_.items() for x in look(slot, [r], {s_: x["raw"] for s_, x in some_.items() if s_ != slot})[:1]]
        tried = whole(new)
        if len(tried) < len(new) or any(r["bad"] for r in tried) or value(tried[0]["new"]) < (value(whole(plan)[0]["new"]) if plan else value(now)) + LEAST:
            return False
        plan.clear()
        plan.update(new)
        return True
    for slot in rows:
        if rows[slot]:
            fresh(slot)
    tries = 3
    while True:                                                      # always the move that brings the most for its price, also a better one in a place that has one
        moves = sorted(((m[0], slot, m[2][m[1]]) for slot in seen for m in [step(slot)] if m), key=lambda x: -x[0])
        if not moves:
            if any([fresh(slot) for slot in seen]) or drop():         # nothing left to do: seen with everything else on, too?
                continue
            tries -= 1
            if tries >= 0 and another():
                continue
            old = {s_: r for s_, x in (start or {}).items() for r in seen.get(s_, ((), ()))[1] if who(r) == who(x)}
            if not old or clash(old) or sum(r["price"] for r in old.values()) > money + 1e-9 or not better(old):
                break
            start, tries = None, 1                                   # from there on, with the money that is left
            continue
        _ratio, slot, item = moves[0]
        if not fresh(slot):
            plan[slot] = item
            if clash(plan) == ("Weapon 1", "Weapon 2"):              # it takes both hands
                del plan["Weapon 2"]
    if told is not None:
        left = money - sum(r["price"] for r in plan.values())
        better = lambda slot: any(not r["bad"] and r["gain"] >= LEAST and r["price"] > left + 1e-9 for r in seen.get(slot, ((), ()))[1])
        told.update(tried=len({who(r) for found in rows.values() for r in found} - strange), odd=len(strange), rest={
            slot: "none" if all(r["price"] is not None and r["price"] > money + 1e-9 for r in found) else "odd" if all(who(r) in strange for r in found if r["price"] is None or r["price"] <= money + 1e-9)
            else "money" if better(slot) else "no" for slot, found in places.items() if slot not in plan and not (slot == "Weapon 2" and plan.get("Weapon 1", {}).get("hand"))})
    out, on, paid, before = [], {}, 0.0, now
    while plan:
        tried = [(slot, look(slot, [r], on)[0]) for slot, r in plan.items()]
        slot, r = min(tried, key=lambda x: (len(x[1]["bad"]), -x[1]["gain"] / max(x[1]["price"], 0.001)))
        paid, on = paid + r["price"], dict(on, **{slot: r["raw"]})
        d, s = EN.verdict(now, r["new"])
        out.append({"slot": slot, "item": r, "paid": paid, "damage": d, "survivability": s, "bad": r["bad"], "rows": EN.rows(before, r["new"])})
        before = r["new"]
        del plan[slot]
    return out


# ---------------------------------------------------------------------------------------------------------------
# attributes from passives instead
# ---------------------------------------------------------------------------------------------------------------
def spare_passives(now, bare, needs_, passives, goals=None):
    """{attribute this item gives: the one with passives to spare}: for a need that a few attribute passives could cover instead."""
    goals, out = goals or {}, {}
    for k, n in needs_.items():
        if k not in dict(ATTRIBUTES):
            continue
        count = -(-n // 5)
        best = max(((bare.get(o) or 0) - max(bare.get("Req" + o) or 0, goals.get(o) or 0), o) for o, _name in ATTRIBUTES if o != k)
        if best[0] >= 5 * count and (passives.get(best[1]) or 0) >= count and count <= 8:
            out[k] = best[1]
    return out


def fix(ask, slot, text, now, new, spare, goals=None):
    """{"n", "from", "to", "new"}: how many attribute passives to change so that this item fits, tried with the engine. None when that isn't it."""
    goals = goals or {}
    names = dict(ATTRIBUTES)
    lack = lambda n, k: max(0, max(n.get("Req" + k) or 0, goals.get(k) or 0) - (n.get(k) or 0))
    short = {k: _up(lack(new, k) - lack(now, k)) for k in names}                        # more than he is short anyway
    short = {k: n for k, n in short.items() if n > 0}
    others = [w for w in EN.warnings(now, new, goals) if not any(name in w for name in names.values())]
    if others or len(short) != 1 or next(iter(short)) not in spare:
        return None
    to, n = next(iter(short.items()))
    first = max(1, -(-n // 6))                                   # increased attributes can make one of them worth more than 5
    for count in range(first, first + 4):
        r = ask("switch", {"slot": slot, "text": text, "from": spare[to], "to": to, "n": count})
        if not r.get("new"):
            return None
        if not EN.warnings(now, r["new"], goals):
            return {"n": count, "from": spare[to], "to": to, "new": r["new"]}
    return None


# ---------------------------------------------------------------------------------------------------------------
# progress
# ---------------------------------------------------------------------------------------------------------------
def progress(mine, guide):
    """[(name, mine, the guide's, percent of it or None)]"""
    out = []
    for name, get in (("Damage", EN.damage), ("Survivability", lambda n: n.get("TotalEHP") or 0)):
        a, b = get(mine), get(guide) if guide else 0
        out.append((name, a, b, 100 * a / b if a > 0 and b > 0 else None))
    return out


def remember(log, key, now, level, when=None):
    """(the log with this step, {"Damage": % since the step before, "Survivability": ...} or {}). A step is written when a number changed. key: the guide, its
    stage and the skill: only steps with the same are compared."""
    steps = [s for s in log if isinstance(s, dict) and {"k", "d", "s"} <= set(s)]
    d, s = round(EN.damage(now), 1), round(now.get("TotalEHP") or 0, 1)
    mine = [x for x in steps if x["k"] == key]
    if not mine or (mine[-1]["d"], mine[-1]["s"]) != (d, s):
        steps.append({"k": key, "t": int(when or time.time()), "l": int(level or 0), "d": d, "s": s})
        mine.append(steps[-1])
    since = {}
    if len(mine) > 1:
        since = {"Damage": EN.change(mine[-1]["d"], mine[-2]["d"]), "Survivability": EN.change(mine[-1]["s"], mine[-2]["s"])}
    return steps[-200:], {k: v for k, v in since.items() if v is not None}
