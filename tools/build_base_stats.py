"""Build data/PoE2_base_stats.json: each released base's defences, requirements and implicit lines, for the Craft
planner's stats box. Source: the RePoE export of the game files (base_items.json, mods.json) in POE2_DATA.
Run after a game patch with the other build_*.py tools: python tools/build_base_stats.py"""
import json
import os

D = os.environ.get("POE2_DATA", "/home/claude/data/poe2_1.0/data/")
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
bases = json.load(open(D + "base_items.json"))
mods = json.load(open(D + "mods.json"))
pool = json.load(open(os.path.join(HERE, "data", "PoE2_mod_pool.json")))
wanted = {b[0] for cls in pool["bases"].values() for b in cls}    # only bases the planner knows

out = {}
for b in bases.values():
    name = b.get("name")
    if name not in wanted or b.get("release_state") != "released" or name in out:
        continue
    p = b.get("properties") or {}
    d = {}
    for key, short in (("armour", "ar"), ("evasion", "ev"), ("energy_shield", "es")):
        v = p.get(key)
        if v and v.get("max"):
            d[short] = v["max"]
    r = b.get("requirements") or {}
    row = {"lvl": b.get("drop_level", 1)}
    if d:
        row["def"] = d
    req = [r.get("level", 0), r.get("strength", 0), r.get("dexterity", 0), r.get("intelligence", 0)]
    if any(req):
        row["req"] = req
    imp = [mods[m]["text"] for m in b.get("implicits") or [] if mods.get(m, {}).get("text")]
    if imp:
        row["imp"] = imp
    out[name] = row

path = os.path.join(HERE, "data", "PoE2_base_stats.json")
json.dump(out, open(path, "w"), separators=(",", ":"), sort_keys=True)
print(len(out), "bases ->", path, os.path.getsize(path), "bytes")
