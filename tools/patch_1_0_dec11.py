"""Second 1.0 overlay: the caster weapon numbers GGG added to the patch notes on 11 December 2026.
Run after tools/patch_1_0.py: python tools/patch_1_0_dec11.py  (it refuses to run twice).

Spell Damage prefixes on Wands, Staves and Foci now give "more" Spell Damage (tier names unchanged; values
from the notes' tables, cross-checked on two sites). Foci keep five tiers: Incanter's is gone.
Not applied (values or names not settled in the sources): the "more" Fire/Cold/Lightning/Chaos/Physical
prefixes and the 13 new caster suffixes and 2 sceptre suffixes. Drop with patch_1_0.py once 1.0 game data exists."""
import csv, json, os, re, sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
DATA = os.path.join(ROOT, "data")
RAW = "/home/claude/data/poe2/data/mods.json"
STAMP = "1.0 caster numbers (patch notes 2026-12-11)"

MORE = {  # item class -> tier name -> (more Spell Damage lo, hi[, maximum Mana lo, hi])
    "Wands": {"Apprentice's": (20, 23), "Adept's": (24, 26), "Scholar's": (27, 31), "Professor's": (32, 36),
              "Occultist's": (37, 41), "Incanter's": (42, 46), "Glyphic": (47, 51), "Runic": (52, 57),
              "Caster's": (9, 10, 17, 20), "Conjuror's": (11, 12, 21, 24), "Wizard's": (13, 15, 25, 28),
              "Warlock's": (16, 18, 29, 33), "Mage's": (19, 21, 34, 37), "Archmage's": (22, 24, 38, 41),
              "Lich's": (25, 28, 42, 45)},
    "Staves": {"Apprentice's": (32, 37), "Adept's": (38, 43), "Scholar's": (44, 50), "Professor's": (51, 57),
               "Occultist's": (58, 66), "Incanter's": (67, 76), "Glyphic": (77, 87), "Runic": (88, 99),
               "Caster's": (11, 14, 34, 40), "Conjuror's": (15, 18, 41, 48), "Wizard's": (19, 21, 49, 56),
               "Warlock's": (22, 25, 57, 66), "Mage's": (26, 30, 67, 74), "Archmage's": (31, 34, 75, 82),
               "Lich's": (35, 40, 83, 90)},
    "Foci": {"Apprentice's": (10, 12), "Adept's": (13, 15), "Scholar's": (16, 17), "Professor's": (18, 19),
             "Occultist's": (20, 21)},
}
FAMILIES = ("WeaponSpellDamage", "WeaponSpellDamageAndMana")

mods = json.load(open(RAW, encoding="utf-8"))
pool = json.load(open(os.path.join(DATA, "PoE2_mod_pool.json"), encoding="utf-8"))
extra = json.load(open(os.path.join(DATA, "PoE2_mod_extra.json"), encoding="utf-8"))
csv_path = os.path.join(DATA, "PoE2_T1_T2_affixes.csv")
rows = list(csv.DictReader(open(csv_path, encoding="utf-8")))
fields = list(rows[0])
done = pool.get("patches", [])
if STAMP in done:
    sys.exit("Already applied.")
if pool.get("patch", "").startswith("1.0 overlay") is False:
    sys.exit("Run tools/patch_1_0.py first.")

rng = lambda lo, hi: f"({lo}-{hi})" if lo != hi else str(lo)
text_of, log = {}, []
for cls, tiers in MORE.items():
    for key, p in pool["pools"][cls].items():
        keep = []
        for m in p["prefix"]:
            if m[0] in FAMILIES:
                name = mods[m[1]].get("name", "")
                v = tiers.get(name)
                if v is None:
                    log.append(f"{cls}: {name} {m[0]} removed (not in the 1.0 list)")
                    continue
                txt = f"{rng(v[0], v[1])}% more Spell Damage"
                if len(v) == 4:
                    txt += f" / +{rng(v[2], v[3])} to maximum Mana"
                text_of[m[1]] = txt
            keep.append(m)
        p["prefix"] = keep
    for fam in FAMILIES:
        lad = sorted({(m[2], m[1]) for p in pool["pools"][cls].values() for m in p["prefix"] if m[0] == fam},
                     reverse=True)
        for r in rows:
            if r["Item class"] == cls and r["Mod family"] == fam:
                i = 0 if r["Tier"] == "T1" else 1
                lvl, mid = lad[i]
                r.update({"Mod": text_of[mid], "Affix name": mods[mid]["name"], "Item level": lvl,
                          "Tiers in family": len(lad), "Mod ID": mid})
        if lad:
            log.append(f"{cls}: {fam} now more Spell Damage, {len(lad)} tiers")

for mid, txt in text_of.items():
    if mid in extra["names"]:
        extra["names"][mid][1] = txt
pool["patches"] = done + [STAMP]
json.dump(pool, open(os.path.join(DATA, "PoE2_mod_pool.json"), "w", encoding="utf-8"), separators=(",", ":"))
json.dump(extra, open(os.path.join(DATA, "PoE2_mod_extra.json"), "w", encoding="utf-8"), separators=(",", ":"))
w = csv.DictWriter(open(csv_path, "w", newline="", encoding="utf-8"), fieldnames=fields)
w.writeheader()
w.writerows(rows)
print("\n".join(dict.fromkeys(log)))
