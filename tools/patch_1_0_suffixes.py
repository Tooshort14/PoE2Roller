"""Third 1.0 overlay: the new caster and sceptre suffixes from the 11 December patch notes update, and the
Stout Crossbow (no longer obtainable). Run after patch_1_0.py and patch_1_0_dec11.py (refuses to run twice).

Names follow GGG's page ("of Collecting") and the two sites that agree with it (poecaddy, mmoso); wording
follows the game's existing lines for the same stats. NOT known yet: item levels (both tiers are set to
level 1, i.e. always available; this only matters below the real level) and Craft of Exile weights (new mods
get their mod type's median, like any mod CoE misses). Drop with the other overlays once 1.0 data exists."""
import csv, json, os, sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
DATA = os.path.join(ROOT, "data")
STAMP = "1.0 caster/sceptre suffixes, Stout Crossbow (patch notes 2026-12-11)"

# family, group, [(name, text) lower tier first]
CASTER = [
    ("CasterCurseMagnitude", "CurseMagnitude", [("of Affliction", "(13-18)% increased Curse Magnitudes"),
                                                 ("of Torment", "(19-25)% increased Curse Magnitudes")]),
    ("CasterDecayInflicted", "DecayInflicted", [("of Rot", "(31-37)% increased Decay inflicted"),
                                                ("of Putrification", "(41-57)% increased Decay inflicted")]),
    ("CasterSpellTwoProjectiles", "SpellAdditionalProjectiles",
     [("of Splintering", "(10-15)% chance for Spell Skills to fire 2 additional Projectiles"),
      ("of Abundance", "(16-20)% chance for Spell Skills to fire 2 additional Projectiles")]),
    ("CasterMaximumInfusions", "MaximumElementalInfusions",
     [("of Collecting", "+1 to maximum number of Elemental Infusions"),
      ("of Hoarding", "+2 to maximum number of Elemental Infusions")]),
    ("CasterExposureEffect", "ExposureEffect", [("of Decline", "(25-40)% increased Exposure Effect"),
                                                ("of the Storms", "(41-55)% increased Exposure Effect")]),
    ("CasterWitheredMagnitude", "WitheredMagnitude", [("of Turmoil", "(19-29)% increased Withered Magnitude"),
                                                      ("of Entropy", "(31-37)% increased Withered Magnitude")]),
    ("CasterAdditionalPowerCharge", "AdditionalPowerCharge",
     [("of Power", "(30-50)% chance when you gain a Power Charge to gain an additional Power Charge")]),
]
SCEPTRE = [
    ("SceptrePuppetMasterStack", "PuppetMasterStack",
     [("of Manipulation", "(20-35)% Surpassing Chance to gain a Puppet Master stack whenever you use a Command Skill"),
      ("of the Master", "(36-50)% Surpassing Chance to gain a Puppet Master stack whenever you use a Command Skill")]),
]
ADD = {"Wands": CASTER, "Staves": CASTER, "Sceptres": SCEPTRE}

pool = json.load(open(os.path.join(DATA, "PoE2_mod_pool.json"), encoding="utf-8"))
extra = json.load(open(os.path.join(DATA, "PoE2_mod_extra.json"), encoding="utf-8"))
csv_path = os.path.join(DATA, "PoE2_T1_T2_affixes.csv")
rows = list(csv.DictReader(open(csv_path, encoding="utf-8")))
fields = list(rows[0])
done = pool.get("patches", [])
if STAMP in done:
    sys.exit("Already applied.")
if "1.0 caster numbers (patch notes 2026-12-11)" not in done:
    sys.exit("Run tools/patch_1_0.py and tools/patch_1_0_dec11.py first.")

log = []
for cls, fams in ADD.items():
    category = next(r["Category"] for r in rows if r["Item class"] == cls)
    for fam, group, tiers in fams:
        ids = [f"{fam}1_0_{i + 1}" for i in range(len(tiers))]
        for p in pool["pools"][cls].values():
            p["suffix"] += [[fam, mid, 1, 1, [group]] for mid in ids]
        for mid, (name, text) in zip(ids, tiers):
            extra["names"][mid] = [name, text]
        for tier, i in (("T1", -1), ("T2", -2)):
            if len(tiers) >= -i:
                name, text = tiers[i]
                rows.append({"Category": category, "Item class": cls, "Applies to": "All", "Affix": "Suffix",
                             "Tier": tier, "Mod": text, "Item level": 1, "Mod family": fam,
                             "Affix name": name, "Tiers in family": len(tiers), "Mod ID": ids[i]})
        log.append(f"{cls}: + {fam} ({', '.join(n for n, _ in tiers)})")

before = len(pool["bases"].get("Crossbows", []))
pool["bases"]["Crossbows"] = [b for b in pool["bases"].get("Crossbows", []) if b[0] != "Stout Crossbow"]
if len(pool["bases"]["Crossbows"]) < before:
    log.append("Crossbows: Stout Crossbow removed")

pool["patches"] = done + [STAMP]
json.dump(pool, open(os.path.join(DATA, "PoE2_mod_pool.json"), "w", encoding="utf-8"), separators=(",", ":"))
json.dump(extra, open(os.path.join(DATA, "PoE2_mod_extra.json"), "w", encoding="utf-8"), separators=(",", ":"))
w = csv.DictWriter(open(csv_path, "w", newline="", encoding="utf-8"), fieldnames=fields)
w.writeheader()
w.writerows(rows)
print("\n".join(log))
