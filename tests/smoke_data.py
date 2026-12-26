# The game data tools: old game files are never taken for a new patch, and GGG's announced drop-rate changes reach the odds once.
import io, json, os, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "tools")]
import poe2_affixes as AX
import rebuild_data as RD
import patch_weights as PW
ok = 0


def check(c, msg):
    global ok
    if not c:
        print("FAIL", msg); raise SystemExit(1)
    ok += 1


# --- the source names a new version before its files are made (23 Dec 2026: version.txt 1.0.1.1.2, files still 1.0.0.5.3)
class Web:
    def __init__(self, live, made):
        self.live, self.made, self.asked = live, made, []

    def __call__(self, url, timeout=0):
        name = url[len(RD.SOURCE):]
        self.asked.append(name)
        return io.BytesIO({"version.txt": self.live, "exported-version.txt": self.made}.get(name, "{}").encode())


real = RD.urllib.request.urlopen, RD.GAME
with tempfile.TemporaryDirectory() as d:
    RD.GAME = d
    try:
        web = RD.urllib.request.urlopen = Web("1.0.1.1.2\n", "1.0.0.5.3\n")
        try:
            RD.fetch(); stopped = ""
        except SystemExit as e:
            stopped = str(e)
        check("1.0.1.1.2" in stopped and "1.0.0.5.3" in stopped, "files of an older version are refused, and both versions named")
        check("data/mods.json" not in web.asked and not os.path.exists(os.path.join(d, "version.txt")), "nothing is saved then")
        web = RD.urllib.request.urlopen = Web("1.0.1.1.2\n", "1.0.1.1.2\n")
        RD.fetch()
        check("data/mods.json" in web.asked and os.path.exists(os.path.join(d, "data", "mods.json")), "matching files are fetched")
        check(open(os.path.join(d, "version.txt")).read().strip() == "1.0.1.1.2", "with their version")
        check("data/Korean/mods.json" in web.asked and "data/Traditional%20Chinese/item_classes.json" in web.asked and
              os.path.exists(os.path.join(d, "data", "Traditional Chinese", "mods.json")) and "build_lang_mods.py" in RD.STEPS, ("and the game's other languages", web.asked))
    finally:
        RD.urllib.request.urlopen, RD.GAME = real

# --- 1.0.1 (GGG's notes, 23 Dec 2026): ring damage about 50% more often, cast speed 25% more, life regeneration 20% less
raw = json.load(open(os.path.join(ROOT, "data", "PoE2_mod_weights.json"), encoding="utf-8"))
ring, amulet = raw["weights"]["Ring"], raw["weights"]["Amulet"]
for el in ("Fire", "Cold", "Lightning", "Chaos"):
    check({ring[f"{el}DamagePercent{n}"] for n in (1, 2, 3, 4)} == {750}, f"ring {el} damage: 500 -> 750")
check(ring["CastSpeedJewellery1"] == 1250 and amulet["CastSpeedJewellery1"] == 1000, "cast speed: 1000 -> 1250 and 800 -> 1000")
check(ring["LifeRegeneration3"] == 800 and amulet["LifeRegeneration3"] == 800, "life regeneration: 1000 -> 800")
check(ring["NearbyAlliesLifeRegeneration3"] == 1000 and amulet["SpellDamage1"] == 1000, "other mods keep their weight")
check(raw["patches"] == ["1.0.1"] and "1.0.1" in raw["source"], "the file and the app's note say so")

# it reaches the odds of a real ring, and the rest of the ring's stats keep their share
pool = AX.ModPool()
rows = [m for k in ("prefix", "suffix") for m in pool.data["Rings"]["Ruby Ring"][k]]
w = {m[1]: m[3] for m in rows}
check(w["FireDamagePercent1"] == 750 and w["LifeRegeneration1"] == 800 and w["CastSpeedJewellery1"] == 1250, "Ruby Ring rolls with them")

# --- the rest of 1.0.1: values (GGG's notes), and what is new (poe2db, 23 Dec 2026)
x = AX.ModExtra()
check([x.names[f"FireDamagePercent{n}"][1] for n in (1, 2, 3, 4)] == [f"({r})% increased Fire Damage" for r in ("12-14", "15-18", "19-23", "24-28")],
      "ring fire damage tiers")
check([x.names[f"SpellDamage{n}"][1][:7] for n in range(1, 7)] == ["(14-18)", "(19-23)", "(24-28)", "(29-34)", "(35-41)", "(42-48)"], "amulet spell damage tiers")
for base in ("Enriched Crimson Amulet", "Enriched Bloodstone Amulet"):
    check(pool.data["Amulets"][base] and pool.is_weighted("Amulets", base) and pool.own_lines("Amulets", base), f"{base} can be crafted")
check(any(m[1] == "PuppetMasterChance2" and m[3] > 0 for m in next(iter(pool.data["Sceptres"].values()))["suffix"]), "Puppet Master on sceptres")
ids = lambda cls: {r[1] for base in pool.data[cls] for r in x.blood_pool(cls, base)}
check({x.names[i][1] for i in ids("Foci")} == {"+1 to maximum number of Summoned Totems", "(20-30)% increased Cooldown Recovery Rate",
                                                     "Hits against you have (75-100)% reduced Critical Damage Bonus"}, "Eldra on foci")
check(ids("Bucklers") == ids("Foci") | {"ConquerorsShieldMaxBlock1"} == ids("Tower Shields") == ids("Targes") == ids("Crest Shields"), "Eldra on shields")
check(len(ids("Sceptres")) == 2, "Komaki on sceptres")
ess = json.load(open(os.path.join(ROOT, "data", "PoE2_essences.json"), encoding="utf-8"))["essences"]
check(set(ess["Essence of the Sanguar"]["classes"]) == {"Staves", "Wands"} and len(ess["Bloodbound Essence"]["classes"]) == 14, "the two new essences")
check(all(ess[e]["on"] == "rare" for e in ("Essence of the Sanguar", "Bloodbound Essence")), "used on a rare item")

# --- a Bloodmark stat never shares its name with another stat of that item type (1.0.1's "+(2-4)% to maximum Block chance" on shields
# and the Well of Souls' "+(1-2)%"): a pick is saved by name, so the planner would make the other one
aff = AX.AffixData(); aff.add_des_families(x); aff.add_blood_families(x)
for cls, fams in aff.blood.items():
    for (affix, family), fam in fams.items():
        check(aff.family(cls, affix, family, True) is fam, f"{cls}: the Bloodmark's {fam.label()} is found again by its name")
block = [f for f in aff.families("Bucklers", True) if f.label() == "+#% to maximum Block chance"]
check(sorted((f.desecrated, f.bloodforged) for f in block) == [(False, True), (True, False)], "both block stats can be picked")

# --- once only, and not on top of a newer Craft of Exile file
again = json.loads(json.dumps(raw))
check(PW.apply(again) == [] and again == raw, "running it twice changes nothing")
fresh = {"source": "Craft of Exile community estimates (craftofexile.com), imported 2026-12-14",
         "weights": {"Ring": {"FireDamagePercent1": 500, "Strength1": 1000}, "Belt": {"LifeRegeneration1": 1000}}}
check(PW.apply(fresh) == ["1.0.1"] and fresh["weights"] == {"Ring": {"FireDamagePercent1": 750, "Strength1": 1000},
                                                          "Belt": {"LifeRegeneration1": 1000}}, "rings only, and only what GGG named")
newer = {"source": "Craft of Exile community estimates (craftofexile.com), imported 2027-01-05",
         "weights": {"Ring": {"FireDamagePercent1": 750}}}
check(PW.apply(newer) == [] and newer["weights"]["Ring"]["FireDamagePercent1"] == 750, "a file from after the patch is left alone")

print(f"data ok ({ok} checks)")
