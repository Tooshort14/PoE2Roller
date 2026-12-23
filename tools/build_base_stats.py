"""Build data/PoE2_base_stats.json: each released base's defences, weapon numbers, requirements and implicit lines, for
the Craft planner's stats box and for the lines every item of a base has (poe2_affixes.ModPool.own_lines). Source: the
RePoE export of the game files (base_items.json, mods.json) in POE2_DATA.
Run after a game patch with the other build_*.py tools: python tools/build_base_stats.py"""
import itertools
import json
import os
import re

from shown_tags import shown_tags

D = os.environ.get("POE2_DATA", "/home/claude/data/poe2_1.0/data/")
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
bases = json.load(open(D + "base_items.json"))
mods = json.load(open(D + "mods.json"))
pool = json.load(open(os.path.join(HERE, "data", "PoE2_mod_pool.json")))
wanted = {b[0] for cls in pool["bases"].values() for b in cls}    # only bases the planner knows


def elements(b):
    """A weapon's own elemental or chaos damage: {"Fire": 30} (30% of the base damage), {"Chaos": [28, 64]} (on top) or both:
    {"Lightning": [0, 67, 85]}."""
    shares, plus = {}, {}
    for m in b.get("implicits") or []:
        for s in mods.get(m, {}).get("stats") or []:
            share = re.fullmatch(r"local_weapon_implicit_hidden_%_base_damage_is_(\w+)", s["id"])
            added = re.fullmatch(r"local_weapon_implicit_hidden_added_(minimum|maximum)_(\w+)_damage", s["id"])
            if share:
                shares[share[1].title()] = s["max"]
            elif added:
                plus.setdefault(added[2].title(), [0, 0])[added[1] == "maximum"] = s["max"]
    return {**shares, **{k: v + [shares[k]] if k in shares else v for k, v in plus.items()}}


def own(b):
    """What the lines of the item itself say: defences, weapon numbers, block, Runic Ward, requirements."""
    p, r, d, row = b.get("properties") or {}, b.get("requirements") or {}, {}, {}
    for key, short in (("armour", "ar"), ("evasion", "ev"), ("energy_shield", "es")):
        v = p.get(key)
        if v and v.get("max"):
            d[short] = v["max"]
    if d:
        row["def"] = d
    if p.get("attack_time"):                      # physical damage, critical hit chance in 1/100 %, milliseconds per attack
        row["wpn"] = [p["physical_damage_min"], p["physical_damage_max"], p["critical_strike_chance"], p["attack_time"]]
        if elements(b):
            row["el"] = elements(b)
    if p.get("block"):
        row["blk"] = p["block"]
    if (p.get("ward") or {}).get("max"):
        row["wd"] = p["ward"]["max"]
    req = [r.get("level", 0), r.get("strength", 0), r.get("dexterity", 0), r.get("intelligence", 0)]
    if any(req):
        row["req"] = req
    return row


def implicits(b):
    return [mods[m] for m in b.get("implicits") or [] if mods.get(m, {}).get("text")]


# what "Grants Skill: Level 18 Skeletal Warrior Minion" says where the file has another name (the owner's sceptre, 22 Dec 2026)
SKILL_NAMES = {"Skeletal Warrior": "Skeletal Warrior Minion"}


def skills(b):
    """The skills a base grants, each as the names it can be: [["Shrapnel Trap"], ["Level # Release Toxins"]]. A base with
    several in the file has one of them (some amulets)."""
    out = [["Shrapnel Trap"]] if "TrapImplicitDisplayShrapnelTrap1" in (b.get("implicits") or []) else []
    names = [bases[g]["name"] for g in b.get("skills_granted") or [] if bases.get(g, {}).get("name")]
    return out + ([["Level # " + SKILL_NAMES.get(n, n) for n in names]] if names else [])


# names of more than one base, with other implicits each ("Two-Stone Ring"): only the item itself says which one it is
kinds, granted, lines = {}, {}, {}
for b in bases.values():
    if b.get("release_state") == "released":
        kinds.setdefault(b.get("name"), set()).add(tuple(m["text"] for m in implicits(b)))
        granted.setdefault(b.get("name"), []).append(skills(b))
        if own(b) not in lines.setdefault(b.get("name"), []):
            lines[b.get("name")].append(own(b))

out = {}
for b in bases.values():
    name = b.get("name")
    if name not in wanted or b.get("release_state") != "released" or name in out:
        continue
    row = {"lvl": b.get("drop_level", 1), **own(b)}
    if len(lines[name]) > 1:                      # four bases are called Runemastered Grasping Mail: one of these
        row["var"] = lines[name]
    imp = implicits(b)
    if imp:
        row["imp"] = [m["text"] for m in imp]
        if len(kinds[name]) > 1:
            row["imv"] = 1
        elif any(map(shown_tags, imp)):
            row["imt"] = [shown_tags(m) for m in imp]             # the tags above each of them
    if any(granted[name]):                                            # four bases are called Shrine Sceptre: one of their skills
        row["gs"] = [sorted({n for one in at if one for n in one}) for at in itertools.zip_longest(*granted[name])]
    out[name] = row

path = os.path.join(HERE, "data", "PoE2_base_stats.json")
json.dump(out, open(path, "w"), separators=(",", ":"), sort_keys=True)
print(len(out), "bases ->", path, os.path.getsize(path), "bytes")
