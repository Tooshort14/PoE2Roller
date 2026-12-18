# Vaal corruption: data, outcomes, unique ranges, reading items, planner Vaal step, trade enchant filters, the Vaal
# page, Item check and the craft odds window (stubbed tkinter).
import os, json, tempfile
__file__ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "smoke_chaos.py")
exec(open(__file__).read().split("a=m.App()")[0])
import poe2_vaal as V, poe2_tools as TL, poe2_trade as TR, poe2_affixes as AX, poe2_overlay as OV
ok = 0
def check(c, msg):
    global ok
    if not c:
        print("FAIL", msg); raise SystemExit(1)
    ok += 1

c = V.Corruption()
check(c.error is None and c.version.startswith("1.0") and len(c.mods) == 119, (c.error, c.version, len(c.mods)))
check(len(c.pool("Rings", "Sapphire Ring")[0]) == 12 and "Jewels" in c.classes, "ring pool")
pool, varies = c.pool("Body Armours")
check(varies and len(pool) > 9, "armour pools differ by base")
check(len(c.pool("Body Armours", "Rusted Cuirass")[0]) == 9, "one base's pool")
check(c.text("CorruptionReducedLocalAttributeRequirements1") == "(10-20)% reduced Attribute Requirements",
      "reduced range written low to high")
outs = c.outcomes("Body Armours", "Rusted Cuirass", sockets=2)
check([o["key"] for o in outs] == ["none", "reroll", "enchant", "socket"] and abs(sum(o["p"] for o in outs) - 1) < 1e-9
      and "4 more fit" in outs[3]["detail"], outs)
check(c.outcomes("Body Armours", "Rusted Cuirass", sockets=6)[3]["key"] == "nothing", "no room for a socket")
o = c.outcomes("Rings", "Sapphire Ring", omen=True)
check([x["key"] for x in o] == ["reroll", "enchant", "nothing"] and abs(o[0]["p"] - 1 / 3) < 1e-9,
      "omen removes No change, not the jewellery socket dud")
check([x["key"] for x in c.outcomes("Rings", unique=True)][1] == "values", "uniques reroll values")
check([x["key"] for x in c.outcomes("Jewels")] == ["none", "enchant", "reroll", "addremove"], "jewels")
check(c.outcomes("Life Flasks")[0]["key"] == "quality", "flasks: quality")
ch = c.enchant_chances("Rings", "Sapphire Ring")
check(len(ch) == 12 and abs(ch[0][2] - 0.25 / 12) < 1e-9, "each enchant 1/12 of 25%")
check(c.classes_of_unique_type("Sword") == ["One Hand Swords", "Two Hand Swords"] and c.unique_type_of("Astramentis") == "Amulet",
      "uniques by type")

new, up, down = V.value_ranges("+65(60-79) to maximum Life")
check(new == "+(51-79) to maximum Life" and abs(up - 22 / 45) < 1e-9, (new, up))
new, up, down = V.value_ranges("Adds 12 to 19 Cold damage to Attacks")
check(new == "Adds (9-15) to (15-23) Cold damage to Attacks", new)
check(V.value_ranges("1.5% of Life Regenerated per second")[0] == "(1.2-1.8)% of Life Regenerated per second", "decimals")
check(V.value_ranges("Cannot be Frozen") == ("Cannot be Frozen", 0.0, 0.0), "no numbers")

RING = """Item Class: Rings
Rarity: Rare
Vortex Loop
Sapphire Ring
--------
Item Level: 79
--------
+12% to Chaos Resistance (enchant)
--------
{ Implicit Modifier — Elemental, Cold, Resistance }
+24(20-30)% to Cold Resistance (implicit)
--------
{ Prefix Modifier "Robust" (Tier: 3) — Life }
+88(80-99) to maximum Life
{ Suffix Modifier "of the Ice" (Tier: 2) — Elemental, Cold, Resistance }
+38(36-40)% to Cold Resistance
--------
Corrupted
"""
info = c.read(RING, "Rings", "Sapphire Ring")
check(info["corrupted"] and info["enchants"] == [("CorruptionChaosResistance1", "+12% to Chaos Resistance")], info)
check(c.read(RING.replace(" (enchant)", ""), "Rings", "Sapphire Ring")["enchants"] == [], "untagged line isn't Vaal")
check(c.read("Sockets: S S S\n", "Body Armours")["sockets"] == 3, "sockets")

# planner: Vaal step
pl = AX.ModPool()
one = pl.data["Rings"]["Sapphire Ring"]
P = TL.Planner(one, [], 1, 79, seed=7, vaal={"pool": c.pool("Rings", "Sapphire Ring")[0], "targets": []})
got = {"ench": 0, "n": 0}
for _ in range(4000):
    it = {"rarity": "rare", "mods": []}
    check(P.apply(it, {"kind": "Vaal", "omen": "None"}) is True and it.get("corrupted"), "vaal applies")
    got["ench"] += bool(it.get("ench"))
    got["n"] += 1
check(0.21 < got["ench"] / got["n"] < 0.29, got)
it = {"rarity": "rare", "mods": [], "corrupted": True}
check(P.apply(it, {"kind": "Exalted", "tier": "Orb", "omen": "None"}) is False, "corrupted refuses currency")
check(P.apply(it, {"kind": "Vaal", "omen": "None"}) is False, "corrupted refuses a second Vaal")
n = 0
for _ in range(3000):
    it = {"rarity": "rare", "mods": []}
    P.apply(it, {"kind": "Vaal", "omen": "Corruption (removes No change)"})
    n += bool(it.get("ench"))
check(0.29 < n / 3000 < 0.38, n / 3000)
check(TL.can_use({"kind": "Vaal"}, TL.item_state(RING))[0] is False, "can't Vaal a corrupted item")
check(TL.can_use({"kind": "Vaal"}, TL.item_state(RING.replace("Corrupted\n", "")))[0], "can Vaal")
check(TL.run_slot({"kind": "Vaal"}) == "Vaal Orb" and TL.orb_price_name("Vaal", "Orb") == "vaal orb", "slot, price")
check("Vaal" in TL.STEP_KINDS and TL.STEP_OMENS["Vaal"][1].startswith("Corruption"), "planner step")

# trade: enchantment lines become enchant filters
class Index:
    def find_all(self, line, kind="explicit", local=False):
        return ["enchant.stat_123"] if kind == "enchant" and "Chaos Resistance" in line else (
            ["explicit.stat_9"] if kind != "enchant" else [])
q, used, skipped = TR.build_query(RING, Index())
ids = [f["id"] for g in q["query"]["stats"] for f in g.get("filters", [])]
check("enchant.stat_123" in ids and "+12% to Chaos Resistance" in used, (ids, used))

class Lbl:
    def __init__(self): self.text = ""
    def config(self, **k): self.text = k.get("text", self.text)
    configure = config
    def cget(self, key): return self.text
class Ent:
    def __init__(self): self.v = ""
    def get(self): return self.v
    def delete(self, *x): self.v = ""
    def insert(self, i, t): self.v += t
# the app
a = m.App()
a.vl_sum, a.vl_rx, a.chk_sum, a.vl_note, a.vl_rx_note, a.vl_count = Lbl(), Ent(), Lbl(), Lbl(), Lbl(), Lbl()
a.clog.enabled = False
a.icons = OV.IconCache(tempfile.mkdtemp(), lambda url: (_ for _ in ()).throw(OSError("offline")))
names = [a.tabs.tab(i, "text") for i in range(a.tabs.index("end"))]
check("Vaal" in names and m.NAV_PAGES["Vaal"] == "items", "Vaal page listed")
a.vars["vaal_omen"].set(False); a.vars["vaal_targets"].set("[]"); a.vaal_targets = []
a.vars["vaal_cls"].set("Rings"); a._vaal_pick("vaal_cls")
a.vars["vaal_base"].set("Sapphire Ring"); a._vaal_pick("vaal_base")
a.vl_tree.insert.reset_mock(); a._vaal_refresh()
check(a.vl_tree.insert.call_count == 12, "12 rows")
a.vaal_targets = ["CorruptionChaosResistance1", "CorruptionIncreasedSkillSpeed1"]
a._vaal_refresh()
check("4.2% per Vaal Orb" in a.vl_sum.cget("text"), a.vl_sum.cget("text"))
rx = a.vl_rx.get()
check(rx == '"skill|to ch"', rx)
a.vars["vaal_omen"].set(True); a._vaal_refresh()
check("5.6% per Vaal Orb" in a.vl_sum.cget("text"), a.vl_sum.cget("text"))
a.vars["vaal_omen"].set(False); a._vaal_refresh()
check("Andvarius" in a._vaal_uniques("Rings"), "ring uniques")
# Item check
a.check_text(RING)
check(any(l.startswith("[VAAL] +12% to Chaos Resistance") for l in a.chk_lines), a.chk_lines)
a.check_text(RING.replace("+12% to Chaos Resistance (enchant)\n--------\n", "").replace("Corrupted\n", ""))
check("Vaal Orb: 25% to add one of 12" in a.chk_sum.cget("text"), a.chk_sum.cget("text"))
# the craft odds window
a.open_odds(RING.replace("Corrupted\n", "").replace("+12% to Chaos Resistance (enchant)\n--------\n", ""))
ov = a.odds_win
ov.pick("Vaal")
check(ov.kind == "Vaal" and len(ov._vaal_rows()) == 12, "Vaal in the window")
check(set(ov._vaal_wanted()) == {"CorruptionChaosResistance1", "CorruptionIncreasedSkillSpeed1"}, "wanted from page")
ov.pick_omen("Corruption (removes No change)")
check(ov.omen and abs(sum(p for _i, _t, p in ov._vaal_rows()) - 1 / 3) < 1e-9, "omen: enchant 1/3")
UNIQ = """Item Class: Rings
Rarity: Unique
Andvarius
Gold Ring
--------
Item Level: 80
--------
{ Unique Modifier — Damage }
(80-100)% increased Rarity of Items found
{ Unique Modifier — Elemental, Resistance }
-20% to all Elemental Resistances
"""
a.open_odds(UNIQ)
ov = a.odds_win
check(ov.unique and ov.kind == "Vaal", (ov.unique, ov.kind))
check([x["key"] for x in a.vaal.outcomes(ov.cls, ov.base, True)][1] == "values", "unique outcomes")
# planner with a Vaal step and a wanted enchantment
a.vars["item_class"].set("Rings")
vd = a._pl_vaal([{"kind": "Vaal"}], "Rings", "Sapphire Ring")
check(len(vd["pool"]) == 12 and set(vd["targets"]) == set(a.vaal_targets), vd)
check(a._pl_vaal([{"kind": "Chaos"}]) is None, "no Vaal step: nothing")
print(f"{ok} checks passed")
