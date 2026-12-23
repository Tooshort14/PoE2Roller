# Socket-bound runes that add a mod pool (Uhtred's Sidereus = Chronomancy on boots, ...): data, pools with the
# game's base restrictions, families, reading a copied item with the rune in it, the planner, the odds window.
import os, json
__file__ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "smoke_chaos.py")
exec(open(__file__).read().split("a=m.App()")[0])
import poe2_affixes as AX, poe2_tools as TL
ok = 0
def check(c, msg):
    global ok
    if not c:
        print("FAIL", msg); raise SystemExit(1)
    ok += 1

P, D = AX.ModPool(), AX.AffixData()
check(set(P.runes) == {"Uhtred's Sidereus", "Kolr's Hunt", "Vorana's Carnage", "Thrud's Might", "Medved's Tending",
                       "Katla's Gloom"}, sorted(P.runes))
check(P.runes_for("Boots") == ["Uhtred's Sidereus"] and P.runes_for("Gloves") == ["Katla's Gloom", "Kolr's Hunt"],
      "which item types take which rune")
check(P.runes_for("Rings") == [] and "Bows" in P.runes["Thrud's Might"]["classes"], "rings take none, bows Thrud's")
check(P.rune_named("chronomancy") == "Uhtred's Sidereus" and P.rune_named("nope") == "", "rune by kind")
boot = P.variants("Boots")[0]
plain, rp = P.data["Boots"][boot], P.with_rune("Boots", boot, "Uhtred's Sidereus")
added = [m for k in ("prefix", "suffix") for m in rp[k] if m[1].startswith("TimeInfluence")]
check(len(added) == 17 and all(m[3] > 0 for m in added), len(added))
check(P.with_rune("Boots", boot, "Kolr's Hunt") is plain and P.with_rune("Boots", boot, "") is plain, "wrong rune: plain")
check(sum(len(plain[k]) for k in ("prefix", "suffix")) + 17 == sum(len(rp[k]) for k in ("prefix", "suffix")), "only adds")
# Medved's hybrid defences follow the armour type, like the game's spawn weights
groups = {b: P.group("Body Armours", b) for b in P.variants("Body Armours")}
strb = next(b for b, g in groups.items() if g == "Armour (Str)")
esb = next(b for b, g in groups.items() if g == "Energy Shield (Int)")
def hybrids(b):
    return {m[1] for m in P.with_rune("Body Armours", b, "Medved's Tending")["prefix"] if "DefencesHybrid" in m[1]}
check(hybrids(strb) == {"SoulInfluenceSpiritDefencesHybridArmour", "SoulInfluenceManaDefencesHybridArmour"}, hybrids(strb))
check(hybrids(esb) == {"SoulInfluenceSpiritDefencesHybridEnergyShield", "SoulInfluenceManaDefencesHybridEnergyShield"},
      hybrids(esb))
sw = P.variants("One Hand Swords")[0]
check(not any(m[1] == "DestructionInfluenceManaModifierEffect"
              for m in P.with_rune("One Hand Swords", sw, "Thrud's Might")["suffix"]), "no mana mod on martial weapons")
# families
fams = [f for f in D.families("Boots") if f.rune]
cool = next(f for f in fams if "Cooldown Recovery" in f.label())
check(len(fams) == 7 and cool.rune == "Uhtred's Sidereus" and cool.text("T1") == "(24-30)% increased Cooldown Recovery Rate",
      (len(fams), cool.text("T1")))
check(not any(f.rune for f in D.families("Rings")), "no rune families on rings")
check(all("(" not in f.text("T1") or not any(float(a) > float(b) for a, b in
          __import__("re").findall(r"\((-?[\d.]+)-(-?[\d.]+)\)", f.text("T1"))) for f in fams), "ranges low to high")
# a copied item with the rune in it
BOOTS = f"""Item Class: Boots
Rarity: Rare
Gale Stride
{boot}
--------
Item Level: 82
--------
Can roll Chronomancy modifiers (rune)
--------
{{ Suffix Modifier "of Chronomancy" (Tier: 1) — Speed }}
27(24-30)% increased Cooldown Recovery Rate
"""
a = m.App()
a.clog.enabled = False
import tempfile, poe2_overlay as OV
a.icons = OV.IconCache(tempfile.mkdtemp(), lambda url: (_ for _ in ()).throw(OSError("offline")))  # no network
res = AX.analyze_item(BOOTS, a.affixes, a.pool, a.extra)
check(res["rune"] == "Uhtred's Sidereus", res.get("rune"))
mod = res["mods"][0]
check(mod["tier"] == 1 and mod["tiers"] == 3 and mod["family"] == "chronomancy:GlobalCooldownRecovery", mod)
res2 = AX.analyze_item(BOOTS.replace("Can roll Chronomancy modifiers (rune)\n--------\n", ""), a.affixes, a.pool, a.extra)
check(res2["rune"] == "" and res2["mods"][0]["tier"] is None, "no rune: the mod isn't one of the boots' own")
check(AX.rune_kind_of("x\nCan roll Marksman modifiers (rune)\n") == "Marksman", "rune line")
# Item check says it
class Lbl:
    def __init__(self): self.text = ""
    def config(self, **k): self.text = k.get("text", self.text)
    configure = config
    def cget(self, key): return self.text
a.chk_sum = Lbl()
a.check_text(BOOTS)
txt = a.chk_sum.cget("text")
check("Uhtred's Sidereus is in it" in txt, txt)
# the planner: a rune stat only rolls with the rune
a.vars["item_rune"].set("")
a.set_targets("Boots", [AX.Target(cool, ("T1", "T2"))], boot)
check(a._pl_base_pool()[2] is P.data["Boots"][boot] or "TimeInfluenceCooldownRecovery3" not in
      {x[1] for x in a._pl_base_pool()[2]["suffix"]}, "no rune: not in the pool")
a.vars["item_rune"].set("Uhtred's Sidereus")
cls, base, pool = a._pl_base_pool()
check("TimeInfluenceCooldownRecovery3" in {x[1] for x in pool["suffix"]}, "rune: in the planner's pool")
steps = [{"kind": "Transmutation", "tier": "Orb", "omen": "None", "repeat": "Once", "max": 1},
         {"kind": "Augmentation", "tier": "Orb", "omen": "None", "repeat": "Once", "max": 1},
         {"kind": "Regal", "tier": "Orb", "omen": "None", "repeat": "Once", "max": 1},
         {"kind": "Exalted", "tier": "Orb", "omen": "None", "repeat": "Until done", "max": 3}]
r = TL.Planner(pool, a.targets, 1, 82, {}).run(steps, 800)
check(0 < r["p"] < 1, r["p"])
check(a._rune_label("Uhtred's Sidereus") == "Uhtred's Sidereus  ·  Chronomancy" and
      a._rune_from_label("Uhtred's Sidereus  ·  Chronomancy") == "Uhtred's Sidereus", "labels")
# taking the rune out drops the stat that needs it
a.pl_rune_box = mock.MagicMock(); a.pl_rune_box.get.return_value = m.NO_RUNE
a._pl_rune_pick()
check(a.vars["item_rune"].get() == "" and a.targets == [], (a.vars["item_rune"].get(), a.targets))
# the odds window reads the rune from the item
a.open_odds(BOOTS.replace('{ Suffix Modifier "of Chronomancy" (Tier: 1) — Speed }\n27(24-30)% increased Cooldown '
                          'Recovery Rate\n', '{ Prefix Modifier "Hale" (Tier: 9) — Life }\n+12(10-14) to maximum Life\n'))
ov = a.odds_win
check(ov is not None and any(mm[1].startswith("TimeInfluence") for k in ("prefix", "suffix") for mm in ov.pool_one[k]),
      "odds window uses the rune's pool")
# Craft of Exile's beta weights (keyed by game mod id) for Thrud's mods on claws; a typical-mod guess elsewhere
cl = P.variants("Claws")[0]
thr = {x[1]: x[3] for x in P.with_rune("Claws", cl, "Thrud's Might")["suffix"] if x[1].startswith("Destruction")}
check(thr["DestructionInfluenceElementalModifierEffect"] == 250 and thr["DestructionInfluenceFireModifierEffect"] == 500
      and P.rune_estimated("Claws", cl, "Thrud's Might"), thr)
check(not P.rune_estimated("Boots", boot, "Uhtred's Sidereus"), "boots: no estimates, typical-mod weight")
check("DestructionInfluenceSpeedModifierEffect" not in P.rune_names, "mods switched off in 1.0 stay out")
# the plan's share code carries the rune, and stats that need a rune bring it back
a.vars["item_rune"].set("Uhtred's Sidereus")
a.set_targets("Boots", [AX.Target(cool, ("T1",))], boot)
a.pl_steps = [dict(x) for x in steps]
a.pl_note = mock.MagicMock()
a._clip_put = lambda t: clip.__setitem__("t", t)
a._clip_get = lambda: clip["t"]
clip["t"] = ""
a._pl_copy_code()
code = clip["t"]
check(TL.read_code(code)[1].get("rune") == "Uhtred's Sidereus", TL.read_code(code)[1])
a.vars["item_rune"].set(""); a.targets = []
a._pl_paste_code()
check(a.vars["item_rune"].get() == "Uhtred's Sidereus" and a.targets and a.targets[0].family.rune, a.vars["item_rune"].get())
# stash search list marks rune stats; a rune stat makes search text like any other
a.vars["rx_mode"].set("Gear stats") if "rx_mode" in a.vars else None
check(any(f.rune for f in a.affixes.families("Boots")) and
      a.affixes.families("Boots")[-1].rune, "rune stats listed last")
# two rune stats of one mod group can't be on one item: "Stop at 2" used orbs forever and showed "More than 810,000"
claw = {f.label(): f for f in a.affixes.families("Claws") if f.rune == "Thrud's Might"}
mag = lambda word: next(AX.Target(f, ("T1",)) for l, f in claw.items() if word in l)
check(m.most_at_once([mag("Explicit Fire"), mag("Explicit Elemental")], (3, 3), a.pool) == 1, sorted(claw))
check(m.most_at_once([mag("Explicit Fire"), mag("Explicit Physical")], (3, 3), a.pool) == 2, "these two have a group each")
print(ok, "checks passed")
