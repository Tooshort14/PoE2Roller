"""Build data/PoE2_corruption.json (Vaal corruption enchantments per item type and base, base sizes for the
corruption socket limit, unique items by type) from the RePoE PoE2 export.

Usage: python tools/build_corruption.py [path/to/repoe/poe2/data/]   (default: POE2_DATA or the 1.0 copy)
"""
import json
import os
import re
import sys
from collections import OrderedDict

D = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("POE2_DATA", "/home/claude/data/repoe2/data/")
D = D.rstrip("/") + "/"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "PoE2_corruption.json")

mods = json.load(open(D + "mods.json"))
mbb = json.load(open(D + "mods_by_base.json"))
bases = json.load(open(D + "base_items.json"))
uniques = json.load(open(D + "uniques.json"))
try:
    version = open(os.path.join(D, "..", "version.txt")).read().strip()
except OSError:
    version = "?"


def clean(t):
    return re.sub(r"\[([^\]|]*)\|?([^\]]*)\]", lambda m: m.group(2) or m.group(1), t or "").strip()


def weight(m, tags):
    """RePoE spawn weights: the first listed tag the item has decides."""
    for sw in m.get("spawn_weights", []):
        if sw["tag"] in tags:
            return sw["weight"]
    return 0


corr = {k: v for k, v in mods.items() if v.get("generation_type") == "corrupted" and v.get("domain") in ("item", "misc")
        and v.get("text")}
out_mods = {}
for k, v in sorted(corr.items()):
    out_mods[k] = {"text": clean(v["text"]), "group": (v.get("groups") or [v.get("type")])[0],
                   "stats": [[s["id"], s["min"], s["max"]] for s in v.get("stats", [])],
                   "tags": v.get("implicit_tags") or [], "kind": "jewel" if v["domain"] == "misc" else "gear"}

classes = OrderedDict()
for cls in sorted(mbb):
    if not cls or cls in ("Fishing Rods", "Hidden Items"):
        continue
    pools, blist = OrderedDict(), {}
    for ts, v in mbb[cls].items():
        tags = set(ts.split(",")) | {"default"}
        rel = [bases[x] for x in v["bases"] if bases.get(x, {}).get("release_state") == "released"]
        if not rel:
            continue
        pool = sorted(k for k, m in corr.items()
                      if (m["domain"] == "item" or cls == "Jewels") and weight(m, tags) > 0)
        if cls == "Jewels":
            pool = sorted(k for k, m in corr.items() if m["domain"] == "misc" and weight(m, tags) > 0)
        if not pool:
            continue
        key = ",".join(pool)
        if key not in pools:
            pools[key] = str(len(pools))
        for b in rel:
            n = b["name"]
            if n.startswith("["):
                continue
            blist[n] = [pools[key], b.get("inventory_width") or 1, b.get("inventory_height") or 1]
    if blist:
        classes[cls] = {"pools": {i: k.split(",") for k, i in pools.items()}, "bases": blist}

# uniques: the export names a broad type ("Sword", "Shield"); map it to the app's item types
UNIQUE_CLASSES = {
    "Body Armour": ["Body Armours"], "Helmet": ["Helmets"], "Gloves": ["Gloves"], "Boots": ["Boots"],
    "Ring": ["Rings"], "Amulet": ["Amulets"], "Belt": ["Belts"], "Quiver": ["Quivers"], "Jewel": ["Jewels"],
    "Shield": ["Tower Shields", "Crest Shields", "Targes", "Bucklers"], "Focii": ["Foci"],
    "Mace": ["One Hand Maces", "Two Hand Maces"], "Sword": ["One Hand Swords", "Two Hand Swords"],
    "Axe": ["One Hand Axes", "Two Hand Axes"], "Sceptre": ["Sceptres"], "Bow": ["Bows"], "Staff": ["Staves"],
    "Wand": ["Wands"], "Spear": ["Spears"], "Crossbow": ["Crossbows"], "Warstaff": ["Quarterstaves"],
    "Dagger": ["Daggers"], "Claw": ["Claws"], "Flail": ["Flails"], "Talisman": ["Talismans"],
    "Charm": ["Charms"], "Flask": ["Life Flasks", "Mana Flasks"], "Trap": ["Traps"]}
out_uniques = {}
for u in uniques.values():
    if u.get("is_alternate_art"):
        continue
    out_uniques.setdefault(u["item_class"], set()).add(u["name"])
out_uniques = {k: sorted(v) for k, v in sorted(out_uniques.items())}

data = {"version": version, "mods": out_mods, "classes": classes, "uniques": out_uniques,
        "unique_classes": {k: v for k, v in UNIQUE_CLASSES.items() if k in out_uniques}}
with open(OUT, "w", encoding="utf-8") as f:
    json.dump(data, f, separators=(",", ":"))
print("game", version, "mods", len(out_mods), "item types", len(classes), "uniques",
      sum(len(v) for v in out_uniques.values()), "size", os.path.getsize(OUT))
for cls in ("Rings", "Body Armours", "Wands", "Jewels", "Quivers", "Talismans", "Life Flasks", "Charms"):
    c = classes.get(cls)
    print(" ", cls, {i: len(p) for i, p in c["pools"].items()} if c else "no corruption pool")
