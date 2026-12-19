# v0.11 pages with stubbed tkinter: sidebar, prices, sales, chat keys, map tracker, best route, profit finder.
import os
__file__ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "smoke_chaos.py")
exec(open(__file__).read().split("a=m.App()")[0])
import poe2_affixes as AX, poe2_clientlog as LG
a = m.App()
a.clog.enabled = False
ok = 0
def check(c, msg):
    global ok
    if not c:
        print("FAIL", msg); raise SystemExit(1)
    ok += 1
# sidebar: every page is listed in a known section, in build order
names = [a.tabs.tab(i, "text") for i in range(a.tabs.index("end"))]
check(names[0] == "Home" and names[1:9] == ["Chaos spam", "Transmute & Augment", "Craft planner", "Custom route", "Craft queue", "Search regex",
                    "Waystone roller", "Stash scanner"], names)
for n in names:
    check(n in m.NAV_PAGES, f"{n} has a section")
check(names[a.check_tab_index] == "Item check", "check tab index")
for want in ("Prices", "Profit finder", "Net worth", "Sales", "Map tracker", "Hotkeys", "Stash tools", "Settings"):
    check(want in names, want)
# price lines
a.book.cpd, a.book.epc = 25.0, 6.0
t, h, c, l = a._mk_lines({"kind": "exchange", "name": "Chaos Orb", "each_div": 0.04, "stack": 20, "total_div": 0.8})
check(h == "120 Ex" and "Stack of 20" in l[0], (h, l))
t, h, c, l = a._mk_lines({"kind": "unique", "name": "Bushwhack", "floor": {"min": 10, "low": 12, "median": 15, "n": 9},
                           "floor_total": 72, "like": {"min": 50, "low": 75, "median": 80, "n": 5}, "like_total": 6,
                           "used": ["x"], "roll": 0.71})
check(h == "≈ 3.0 Div" and "72 listed" in l[0] and "71%" in l[2], (h, l))
t, h, c, l = a._mk_lines({"kind": "rare", "need": 2, "of": 3, "total": 40, "confidence": "fair",
                           "summary": {"min": 25, "low": 30, "median": 60, "n": 9}})
check(h == "1.2 Div – 2.4 Div" and "2 of its 3" in l[0] and c == m.ACCENT, (h, l))
check(a._mk_lines({"kind": "none"})[1] == "No market price", "none")
# sales + chat lines
a.vars["sale_alert"].set(False)
I = "2026/12/17 06:40:43 3360671 2caa05ff [INFO Client 2448] "
ev = LG.parse_line(I + '@From Buyer_One: Hi, I would like to buy your Golem Nail, Emerald Ring listed for 1 divine in Conquerors of Wraeclast (stash tab "~price"; position: left 3, top 5)')
a._log_event(ev)
check(a.sales and a.sales[0]["who"] == "Buyer_One" and a.sales[0]["price"] == "1 divine", "sale added")
a.sl_tree.selection.return_value = ()
check(a._chat_lines("invite") == ["/invite Buyer_One"], a._chat_lines("invite"))
check(a._chat_lines("thanks") == ["@Buyer_One Thanks!", "/kick Buyer_One"], "thanks and kick")
check(a._chat_lines("hideout") == ["/hideout"] and a._chat_lines("exit") == ["/exit"], "plain commands")
a.vars["hk_custom_text"].set("/itemfilter"); check(a._chat_lines("custom") == ["/itemfilter"], "custom line")
# hotkeys: clashes and program keys refused
a.vars["hk_hideout"].set("f2"); a.vars["hk_exit"].set("f2"); a.vars["hk_trade"].set("f9")
a._hk_apply()
check(a.chat_keys == {"f2": "hideout", "f11": "odds"}, a.chat_keys)
a.q.queue.clear() if hasattr(a.q, "queue") else None
class K: name = "f2"
a._on_key(K())
check(a.q.get_nowait() == ("chat_key", "hideout"), "chat key queued")
# map tracker through the app's log events
area = lambda name, seed: LG.parse_line(f'2026/12/17 06:40:43 1 x [DEBUG Client 1] Generating level 79 area "{name}" with seed {seed}')
a._log_event(area("MapEpitaph", "11"))
check(a.maps.cur and a.maps.cur["name"] == "Epitaph", "map started")
a._log_event(LG.parse_line(I + ": Me has been slain."))
check(a.maps.cur["deaths"] == 1, "death counted")
# best route on real data
cls = "Boots"
fams = a.affixes.families(cls)
t1 = [AX.Target(f, ("T1",)) for f in fams if "Movement Speed" in f.label()][:1]
a.set_targets(cls, t1, a.pool.best_variant(cls, t1), None)
cls_, base, pool = a._pl_base_pool()
r = a._pl_eval(pool, t1, 1, 82, None, [{"kind": "Transmutation"}, {"kind": "Augmentation"}], 300, None, 0.0)
check(0 < r["p"] < 1 and r["finished_div"] is None or r["finished_div"] >= 0, r)
cands = a._pf_candidates(cls, pool, False)
check(len(cands) > 10 and any("Movement Speed" in t.family.label() for t in cands), len(cands))
rows = [("A", [{"kind": "Transmutation"}], {"p": 0.5, "finished_div": 2.0, "missing": set()}),
        ("B", [{"kind": "Regal"}], {"p": 0.2, "finished_div": 1.0, "missing": {"x"}}),
        ("C", [{"kind": "Chaos"}], {"p": 0.0, "finished_div": None, "missing": set()})]
a.pl_best_tree.get_children.return_value = ("i1",)
a._pl_best_show(rows)
order = [c.kwargs["values"][0] if c.kwargs else c.args[2]["values"][0] for c in a.pl_best_tree.insert.call_args_list[-3:]]
check(order == ["B", "A", "C"], order)
# auto-calibration on the owner's screen size: measured values come back exactly
a.cal_screen = (3440, 1440)
a.vars["calib_ui"].set(100); a.vars["est_chaos_tier"].set("Orb"); a.vars["ta_trans_tier"].set("Greater")
a.calibrate_all()
check((a._num("inventory_x1"), a._num("inventory_y1"), a._num("quad_x2"), a._num("quad_y2")) == (2613, 819, 845, 992), "grids")
check((a._num("orb_x"), a._num("orb_y")) == (87, 598) and (a._num("ta_trans_x"), a._num("ta_trans_y")) == (167, 243), "orbs")
a.cal_screen = (1920, 1080)
a.calibrate_all()
check((a._num("inventory_x1"), a._num("inventory_y1")) == (1300, 614), "1080p inventory")
# automation rules
import poe2_automation as AU
an = lambda t: AX.analyze_item(t, a.affixes, a.pool, a.extra)
JUNK = "Item Class: Rings\r\nRarity: Rare\r\nDoom Loop\r\nSapphire Ring\r\n--------\r\nItem Level: 80\r\n--------\r\n+5 to Strength\r\n"
UNI2 = "Item Class: Boots\r\nRarity: Unique\r\nBushwhack\r\nLizardscale Boots\r\n"
FRAC = JUNK + "--------\r\nFractured Item\r\n"
UNID = "Item Class: Rings\r\nRarity: Rare\r\nSapphire Ring\r\n--------\r\nUnidentified\r\n"
check(AU.junk(JUNK, an, 1) and not AU.junk(UNI2, an, 1) and not AU.junk(FRAC, an, 1), "junk rules")
check(AU.unidentified(UNID) and not AU.unidentified(JUNK), "unidentified")
check(AU.matches(JUNK, {"rarities": ["Rare"], "cls": "ring"}) and not AU.matches(JUNK, {"rarities": ["Magic"]}), "rarity/class rule")
check(AU.matches(JUNK, {"text": "strength"}) and not AU.matches(JUNK, {"text": "dexterity"}), "text rule")
check(not AU.matches(JUNK, {"keepers": True, "min_t1": 1}, an), "keepers need T1")
# queue: add the planner's setup, grid positions, round trip through settings
a.qu_jobs = []
a.vars["inventory_x1"].set(2613); a.vars["inventory_y1"].set(819); a.vars["inventory_x2"].set(3383); a.vars["inventory_y2"].set(1100)
a.pl_steps = [{"kind": "Transmutation"}, {"kind": "Augmentation"}]
a.pl_grid.selected = lambda area=None: {(0, 0), (0, 1)}
a._qu_add()
check(len(a.qu_jobs) == 1 and a.qu_jobs[0]["cells"] == [[0, 0], [0, 1]] and a.qu_jobs[0]["targets"], a.qu_jobs)
check(AU.load_jobs(a.vars["queue_jobs"].get()) == a.qu_jobs, "jobs saved")
xy = a._grid_xy("inventory", {(0, 0), (4, 11)})
check(xy == [(0, 0, 2613, 819), (4, 11, 3383, 1100)], xy)
# fracturing + quick sell position
import poe2_tools as TL
check(TL.can_use({"kind": "Fracturing"}, {"rarity": "rare", "prefix": 2, "suffix": 2, "free_prefix": 2, "free_suffix": 2})[0], "fracture ok")
check(not TL.can_use({"kind": "Fracturing"}, {"rarity": "rare", "prefix": 1, "suffix": 2, "free_prefix": 1, "free_suffix": 2})[0], "fracture needs 4 mods")
a.vars["stash_x1"].set(41); a.vars["stash_y1"].set(189); a.vars["stash_x2"].set(845); a.vars["stash_y2"].set(992)
check(a._sale_cell({"left": 1, "top": 1}) == (41, 189) and a._sale_cell({"left": None, "top": 3}) is None, "sale cell")
# loot filter
import tempfile, poe2_filter as FL
d = tempfile.mkdtemp()
open(os.path.join(d, "Mine.filter"), "w").write("Show\n    Rarity Unique\n")
pth = FL.write("Mine", {"Luxurious Slippers", "Sapphire Ring"}, 80, d)
txt = open(pth).read()
check(pth.endswith("Mine + PoE2Roller.filter") and 'BaseType == "Luxurious Slippers" "Sapphire Ring"' in txt
      and txt.index("ItemLevel >= 80") < txt.index("Rarity Unique"), "filter block first")
FL.write("Mine", {"Sapphire Ring"}, 70, d)
check(open(pth).read().count(FL.MARK_START) == 1 and FL.list_filters(d) == ["Mine"], "rewrites, original kept")
check(open(os.path.join(d, "Mine.filter")).read() == "Show\n    Rarity Unique\n", "original untouched")
# build import
import poe2_build as BD
XML = """<PathOfBuilding2><Build level="92" className="Witch" ascendClassName="Lich"><PlayerStat stat="Life" value="2100"/>
<PlayerStat stat="FireResist" value="75"/></Build><Items activeItemSet="1"><Item id="1">Rarity: RARE
Gloom Tread
Luxurious Slippers
Item Level: 80
Implicits: 0
{tags:life}+60 to maximum Life
{range:0.5}+30% to Fire Resistance
20% increased Movement Speed</Item><ItemSet id="1"><Slot name="Boots" itemId="1"/></ItemSet></Items></PathOfBuilding2>"""
code = BD.encode(XML)
b = BD.Build(code)
check(b.level == 92 and b.cls == "Lich" and b.stats["Life"] == 2100 and "Boots" in b.slots, "build parsed")
check(BD.mod_lines(b.slots["Boots"]) == ["+60 to maximum Life", "+30% to Fire Resistance", "20% increased Movement Speed"], "pob mod lines")
rows = BD.compare(["+80 to maximum Life", "25(15-25)% increased Movement Speed"], BD.mod_lines(b.slots["Boots"]))
d = {r[0]: r[3] for r in rows}
check(d["# to maximum Life"] == 20 and d["#% increased Movement Speed"] == 5 and d["#% to Fire Resistance"] == -30, d)
a._bd_load(code)
check(a.build and a.vars["build_code"].get() == code, "app loads build")
BOOT = "Item Class: Boots\r\nRarity: Rare\r\nX\r\nLuxurious Slippers\r\n--------\r\nItem Level: 80\r\n--------\r\n+80 to maximum Life\r\n"
a.check_text(BOOT)
vt = a.vs_title.config.call_args_list[-1][1]["text"]
check("Against your Boots" in vt and "1 better" in vt, vt)
# languages (word lists from the real French/German trade data, 2026-12-17)
import json as _j, poe2_lang as LN
FX = _j.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "lang_fixture.json"), encoding="utf-8"))
tr = LN.Translator(FX["fr"]["maps"])
FR = "Classe d'objet: Bottes\nRareté: Rare\nPas Sombres\nSouliers luxueux\n--------\nNiveau de l'objet: 80\n--------\n+60 de Vie maximale\n+30% à la Résistance au feu\n25% d'Augmentation de la Vitesse de déplacement"
out = tr.translate(FR)
check("Rarity: Rare" in out and "Item Level: 80" in out and "+60 to maximum Life" in out and "+30% to Fire Resistance" in out
      and "25% increased Movement Speed" in out and "Pas Sombres" in out, out)
check(tr.translate("Item Class: Boots\nRarity: Rare") == "Item Class: Boots\nRarity: Rare", "English unchanged")
de = LN.Translator(FX["de"]["maps"], {"Stiefel": "Boots"})
check(de.translate("Gegenstandsklasse: Stiefel\nSeltenheit: Magisch\nX\n--------\nFügt Angriffen 5 bis 10 physischen Schaden hinzu")
      .endswith("Adds 5 to 10 Physical Damage to Attacks") and "Item Class: Boots" in de.translate("Gegenstandsklasse: Stiefel\nSeltenheit: Selten"), "german + learned type")
a.translator = tr
a.check_text(a._tr(FR))
q = [c for c in a.chk_teach.winfo_children.return_value] if hasattr(a.chk_teach.winfo_children, "return_value") else []
a._lang_teach("Bottes", "Boots")
check(a._lang_learned() == {"Bottes": "Boots"} and "Item Class: Boots" in a.chk_text, a.chk_text[:40])
a.translator = None
print(f"{ok} checks passed")
