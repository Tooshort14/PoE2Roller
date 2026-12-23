"""Build data/PoE2_rune_mods.json: the socket-bound runes that let an item roll an extra pool of modifiers
(1.0, Runes of Aldur), from the RePoE PoE2 export.

A rune like Uhtred's Sidereus goes into an Augment socket of one item type ("Boots: Can roll Chronomancy
modifiers"). It can't be taken out, and from then on Chaos, Exalted and the other currencies can also roll that
rune's modifiers (their spawn weights only list the rune's tag, e.g. "chronomancy"). Each mod's own spawn weights
still exclude some bases (Medved's hybrid defences need the matching armour type, Thrud's mana mod no martial
weapons): the first spawn tag the base has decides, like every other mod.

Output:
  runes:  {rune name: {"tag", "kind" (Chronomancy...), "goes_in" (Boots...), "classes": [item classes]}}
  pools:  {item class: {rune name: {"prefix": [row], "suffix": [row]}}}
          row = [family, mod id, item level, 1, [groups], [allowed base names] or null (= every base)]
  rows:   tier rows in the T1/T2 CSV's format (T1 and T2 of each family), "Applies to" = "Rune: <name>"
  names:  {mod id: [affix name, mod text]}  (for reading copied items)
Run: python tools/build_rune_mods.py   (POE2_DATA points at the export's data folder)"""
import json
import os
import re
from collections import defaultdict

D = os.environ.get("POE2_DATA", "/home/claude/data/repoe2/data/")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "PoE2_rune_mods.json")
mods = json.load(open(os.path.join(D, "mods.json")))
mbb = json.load(open(os.path.join(D, "mods_by_base.json")))
bases = json.load(open(os.path.join(D, "base_items.json")))
csv_classes = set()
import csv
for r in csv.DictReader(open(os.path.join(ROOT, "data", "PoE2_T1_T2_affixes.csv"), encoding="utf-8")):
    csv_classes.add(r["Item class"])
CATEGORY = {}
for r in csv.DictReader(open(os.path.join(ROOT, "data", "PoE2_T1_T2_affixes.csv"), encoding="utf-8")):
    CATEGORY.setdefault(r["Item class"], r.get("Category", ""))

# the rune's description says which equipment it goes in; the item tag that equipment has
GOES_IN = {"a pair of Boots": ("Boots", "boots"), "a pair of Gloves": ("Gloves", "gloves"),
           "a Helmet": ("Helmets", "helmet"), "a Body Armour": ("Body Armours", "body_armour"),
           "a Weapon": ("Weapons", "weapon")}


def clean(t):
    t = re.sub(r"\[([^\]|]+)\|([^\]]+)\]", r"\2", re.sub(r"\[([^\]|]+)\]", r"\1", t or "")).replace("\n", " / ")
    return re.sub(r"\((-?\d+(?:\.\d+)?)-(-?\d+(?:\.\d+)?)\)",
                  lambda m: "(%s-%s)" % (m.group(2), m.group(1)) if float(m.group(1)) > float(m.group(2))
                  else m.group(0), t)


def weight(m, tags):
    for sw in m.get("spawn_weights", []):
        if sw["tag"] in tags:
            return sw["weight"]
    return 0


# 1. the runes: a mod-pool tag that only these runes give
pool_tags = defaultdict(list)
for mid, m in mods.items():
    if m.get("domain") != "item" or m.get("generation_type") not in ("prefix", "suffix"):
        continue
    sw = [s for s in m.get("spawn_weights", []) if s["weight"] > 0]
    if len(sw) == 1 and sw[0]["tag"] in ("chronomancy", "berserking", "marksman", "decay", "soul", "destruction"):
        pool_tags[sw[0]["tag"]].append(mid)
RUNE_TAG = {"RuneWarpingTimeInfluence": "chronomancy", "RuneWarpingMarksmanInfluence": "marksman",
            "RuneWarpingBerserkerInfluence": "berserking", "RuneWarpingDestructionInfluence": "destruction",
            "RuneWarpingSoulInfluence": "soul", "RuneWarpingDecayInfluence": "decay"}
KIND = {"chronomancy": "Chronomancy", "marksman": "Marksman", "berserking": "Berserking", "destruction": "Destruction",
        "soul": "Soul", "decay": "Decay"}
runes = {}
for key, b in bases.items():
    rid = key.rsplit("/", 1)[-1]
    if rid not in RUNE_TAG or b.get("release_state") != "released":
        continue
    desc = b["properties"]["description"]
    where = next((v for k, v in GOES_IN.items() if k in desc), None)
    if not where:
        raise SystemExit(f"{b['name']}: can't tell where it goes: {desc}")
    runes[b["name"]] = {"tag": RUNE_TAG[rid], "kind": KIND[RUNE_TAG[rid]], "goes_in": where[0],
                        "item_tag": where[1], "classes": []}

# the game files "Leech Life (15-25)% faster" and "... slower" as one type at one item level: two stats, not two tiers of one.
# The last one keeps the type's name (it was T1 while they counted as tiers, so saved stats still load), the other gets its own
twins = defaultdict(list)
for mids in pool_tags.values():
    for mid in mids:
        twins[(mods[mid]["type"], mods[mid]["required_level"])].append(mid)
FAMILY = {mid: mods[mid]["type"] if mid == max(mids) else mid for mids in twins.values() for mid in mids}

# 2. per item class and rune: every rune mod the class's bases can roll
pools, rows, names = {}, [], {}
for cls in sorted(csv_classes):
    groups = mbb.get(cls) or {}
    for rname, r in runes.items():
        per_mod = defaultdict(set)
        all_bases = set()
        for ts, v in groups.items():
            tags = set(ts.split(","))
            rel = [bases[x]["name"] for x in v["bases"] if bases.get(x, {}).get("release_state") == "released"]
            if not rel or r["item_tag"] not in tags:
                continue
            all_bases.update(rel)
            for mid in pool_tags[r["tag"]]:
                if weight(mods[mid], tags | {r["tag"]}) > 0:
                    per_mod[mid].update(rel)
        if not per_mod:
            continue
        r["classes"].append(cls)
        pool = {"prefix": [], "suffix": []}
        fams = defaultdict(list)
        for mid, ok in sorted(per_mod.items()):
            m = mods[mid]
            fam = f"{r['tag']}:{FAMILY[mid]}"
            pool[m["generation_type"]].append([fam, mid, m["required_level"], 1, m.get("groups") or [fam],
                                               None if ok == all_bases else sorted(ok)])
            fams[(m["generation_type"], fam)].append(mid)
            names[mid] = [m.get("name", ""), clean(m.get("text", ""))]
        pools.setdefault(cls, {})[rname] = pool
        for (gt, fam), mids in fams.items():
            order = sorted(mids, key=lambda k: (mods[k]["required_level"], k), reverse=True)
            for i, mid in enumerate(order[:2]):
                m = mods[mid]
                rows.append({"Category": CATEGORY.get(cls, ""), "Item class": cls, "Applies to": f"Rune: {rname}",
                             "Affix": gt.title(), "Tier": f"T{i + 1}", "Mod": clean(m["text"]),
                             "Item level": m["required_level"], "Mod family": fam, "Affix name": m.get("name", ""),
                             "Tiers in family": len(order), "Mod ID": mid})
for r in runes.values():
    r.pop("item_tag")
version = open(os.path.join(os.path.dirname(D.rstrip("/")), "version.txt")).read().strip() \
    if os.path.exists(os.path.join(os.path.dirname(D.rstrip("/")), "version.txt")) else ""
json.dump({"game": version, "runes": runes, "pools": pools, "rows": rows, "names": names},
          open(OUT, "w", encoding="utf-8"), indent=0, ensure_ascii=False)
print(OUT, os.path.getsize(OUT), "bytes;", {n: (r["kind"], len(r["classes"])) for n, r in runes.items()},
      len(rows), "tier rows,", len(names), "mods")
