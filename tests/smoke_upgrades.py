"""The Upgrades page's logic (poe2_upgrades.py): the player's build next to the guide, what a new item has to keep, what to go for, the trade query,
listed items on the build, attribute passives instead, and the page itself (window_upgrades.py). The characters and items are made up. Without the library
"lupa" the engine's part is left out.
Usage: python tests/smoke_upgrades.py"""
import json, os, sys, tempfile, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.dont_write_bytecode = True
import poe2_affixes as AX, poe2_build as BD, poe2_engine as EN, poe2_pobcraft as PC, poe2_trade as TR, poe2_upgrades as U
checks = 0
def check(ok, what):
    global checks
    checks += 1
    if not ok:
        print("FAILED:", what); sys.exit(1)
P, X, BASES = AX.ModPool(), AX.ModExtra(), PC.load_base_stats()
NEW = open(os.path.join(ROOT, "tests", "builds", "spark_027.xml"), encoding="utf-8").read()

# ---- the player's build file
tmp = tempfile.mkdtemp(); docs = os.path.join(tmp, "Documents"); pob = os.path.join(docs, "Path of Building (PoE2)"); other = os.path.join(tmp, "my & builds")
os.makedirs(os.path.join(pob, "Builds", "League")); os.makedirs(other)
check(U.build_folders([docs]) == [os.path.join(pob, "Builds")] and U.build_folders([os.path.join(tmp, "nothing")]) == [], U.build_folders([docs]))
open(os.path.join(pob, "Settings.xml"), "w").write(f'<PathOfBuilding2><Misc buildPath="{other.replace("&", "&amp;")}/" x="1"/></PathOfBuilding2>')
check(U.build_folders([docs]) == [other, os.path.join(pob, "Builds")], ("the folder he chose first", U.build_folders([docs])))
a, b = os.path.join(pob, "Builds", "old.xml"), os.path.join(pob, "Builds", "League", "mine.xml")
for p, t in ((a, 1000), (b, 2000)):
    open(p, "w", encoding="utf-8").write(NEW); os.utime(p, (t, t))
open(os.path.join(pob, "Builds", "~~temp~~.xml"), "w").write("x")
check(U.newest_build(os.path.join(pob, "Builds")) == b and U.newest_build(other) == "", "the one saved last, not Path of Building's own temporary file")
check(BD.Build(U.read_file(b)).cls == "Ranger", "a build file")
def says(text, *words, name="x.xml"):
    p = os.path.join(tmp, name); open(p, "w", encoding="utf-8").write(text)
    try:
        U.read_file(p)
    except ValueError as e:
        return all(w in str(e) for w in words) or check(False, str(e))
    return False
check(says("<PathOfBuilding>x</PathOfBuilding>", "first Path of Exile") and says("hello", "isn't a Path of Building file") and says(NEW[:2000], "being saved") and says("<a/>", "isn't a Path of Building 2 file"), "what's wrong with a file")
try: U.read_file(os.path.join(tmp, "gone.xml")); check(False, "no error")
except ValueError as e: check("Couldn't open gone.xml" in str(e), str(e))

# ---- stages, the guide's settings, a new item in the build
guide = """<PathOfBuilding2><Build level="97"/><Tree activeSpec="1"><Spec title="Early"/><Spec title="Late {2}"/></Tree><Skills activeSkillSet="1"><SkillSet id="1" title="Early"/><SkillSet id="7" title="Bossing {2,3}"/></Skills>
<Items activeItemSet="1"><ItemSet id="1" title="Early"/><ItemSet id="4" title="Late gear {2}"/></Items><Config activeConfigSet="1"><ConfigSet id="1" title="Early"><Input name="enemyIsBoss" string="Boss"/></ConfigSet><ConfigSet id="2" title="x {2}">
<Input name="conditionEnemyShocked" boolean="true"/><Input name="questAct 1" string="+5 to Dexterity"/><Input name="resistancePenalty" number="-60"/><Placeholder name="enemyLevel" number="80"/><CustomModifierBlock title="More">10% more Damage</CustomModifierBlock><CustomModifierBlock title="Campaign">+30 to Spirit</CustomModifierBlock></ConfigSet></Config></PathOfBuilding2>"""
late = EN.tree(U.at_stage(guide, "Late gear"))
check([late.find(t).get(k) for t, k in (("Items", "activeItemSet"), ("Tree", "activeSpec"), ("Skills", "activeSkillSet"), ("Config", "activeConfigSet"))] == ["4", "2", "7", "2"], "a stage's gear with its passives, skills and settings")
check(EN.tree(U.at_stage(guide, "Early")).find("Tree").get("activeSpec") == "1" and U.at_stage(guide, "nothing") == guide, "the same title, and a stage that isn't there")
own = """<PathOfBuilding2><Build level="60"/><Config activeConfigSet="1"><ConfigSet id="1"><Input name="questAct 2" string="30% increased Charm Effect Duration
	+1 Charm Slot"/><Input name="resistancePenalty" number="-40"/><Input name="conditionLowLife" boolean="true"/><Placeholder name="enemyLevel" number="60"/><CustomModifierBlock title="Campaign">+30 to Spirit</CustomModifierBlock><CustomModifierBlock title="Mine">x</CustomModifierBlock></ConfigSet></Config></PathOfBuilding2>"""
cfg = EN.tree(U.same_fight(own, U.at_stage(guide, "Late gear"))).find("Config/ConfigSet")
got = {(e.tag, e.get("name") or e.get("title")): e.get("string") or e.get("number") or e.get("boolean") or e.text for e in cfg}
check(got == {("Input", "questAct 2"): "30% increased Charm Effect Duration\n\t+1 Charm Slot", ("Input", "resistancePenalty"): "-40", ("CustomModifierBlock", "Campaign"): "+30 to Spirit",
              ("Input", "conditionEnemyShocked"): "true", ("CustomModifierBlock", "More"): "10% more Damage", ("Input", "enemyLevel"): "80"}, ("his own rewards, the guide's fight, the same enemy", got))
check("enemyIsBoss" in U.same_fight("<PathOfBuilding2><Build level='60'/></PathOfBuilding2>", guide) and U.same_fight(own, "<PathOfBuilding2/>") == own, "no settings of his own, and a guide without any")
check(EN.tree(U.same_fight(own, guide)).find("Config/ConfigSet/Input[@name='enemyLevel']").get("number") == "82", "a guide that doesn't say: the endgame's enemy")
moved = EN.carry_over('<PathOfBuilding2><Config><ConfigSet id="1"><Input name="questX" string="30% increased Charm Effect Duration\n\t+1 Charm Slot"/></ConfigSet></Config></PathOfBuilding2>', [["questX", ""]])
check("Duration\n+1 Charm Slot" in moved, ("a reward of two lines stays two", moved))
RING = "Rarity: RARE\nNew Loop\nTopaz Ring\nItem Level: 80\nImplicits: 0\n+99 to maximum Life"
b2 = BD.Build(U.wear(NEW, "Ring 1", RING)); check(b2.item_name("Ring 1") == "New Loop · Topaz Ring" and b2.item_name("Boots") == BD.Build(NEW).item_name("Boots"), b2.slots)
check(BD.Build(U.wear(U.wear(NEW, "Belt", RING), "Belt", RING.replace("New", "Newer"))).item_name("Belt").startswith("Newer Loop"), "a place that was empty, twice")
check(BD.Build(U.wear("<PathOfBuilding2><Build level='1'/></PathOfBuilding2>", "Belt", RING)).slots.keys() == {"Belt"}, "a build without items")
check("Weapon 1" not in BD.Build(U.wear(NEW, "Weapon 1 Swap", RING)).slots and "Weapon 1 Swap" in BD.Build(U.wear(NEW, "Weapon 1 Swap", RING)).slots, "a weapon of the second set")
gear = U.guide_gear({"Belt": {"title": "Mageblood", "name": "Mageblood, Utility Belt", "base": "Utility Belt", "rarity": "RELIC", "raw": "x"}, "Ring 1": {"title": "Old Loop", "base": "Topaz Ring", "rarity": "RARE", "raw": "y"}})
check(gear == {"Belt": {"text": "x", "name": "Mageblood", "base": "Utility Belt", "rarity": "unique"}, "Ring 1": {"text": "y", "name": "Old Loop", "base": "Topaz Ring", "rarity": "rare"}}, ("the guide's gear as the engine read it", gear))

# ---- what the build has to have
now = {"Str": 163, "ReqStr": 163, "Dex": 77, "ReqDex": 25, "Int": 12, "ReqInt": 10, "FireResist": 76, "MissingFireResist": 0, "FireResistTotal": 91, "ColdResist": 76, "MissingColdResist": 0, "ColdResistTotal": 86,
       "LightningResist": 60, "MissingLightningResist": 16, "LightningResistTotal": 60, "ChaosResist": 16, "MissingChaosResist": 59, "ChaosResistTotal": 16, "SpiritUnreserved": 5, "TotalEHP": 1000, "CombinedDPS": 100}
bare = dict(now, Str=157, FireResistTotal=77, ColdResist=60, MissingColdResist=16, ColdResistTotal=60, LightningResist=48, MissingLightningResist=28, LightningResistTotal=48, ChaosResist=4, MissingChaosResist=71, ChaosResistTotal=4, SpiritUnreserved=-25)
check(U.needs(now, bare) == {"Str": 6, "Cold": 16, "Lightning": 12, "Spirit": 25}, ("exactly what's missing; under the cap: what the old one gave; no chaos resistance", U.needs(now, bare)))
check(U.needs(now, now) == {} and U.needs(now, bare, speed=25)["Speed"] == 25, "an item nobody needs, and boots")
check(U.needs(dict(now, Str=150), dict(bare, Str=144))["Str"] == 6 and U.needs(dict(now, SpiritUnreserved=-10), dict(bare, SpiritUnreserved=-40))["Spirit"] == 30, "short already: it only has to bring what the old one did")
check(U.needs(now, dict(bare, ReqStr=170))["Str"] == 13, "a base that asks for more Strength itself")
g = {"Fire": 82, "spare": 10, "Str": 160, "Chaos": 10, "Spirit": 0}
check(U.needs(now, bare, g) == {"Str": 6, "Fire": 14, "Cold": 26, "Lightning": 12, "Chaos": 6, "Spirit": 25}, ("his own goals", U.needs(now, bare, g)))
hot = dict(now, FireResist=82, FireResistTotal=100); cold = dict(bare, FireResist=79, MissingFireResist=0, FireResistTotal=90)
check(U.needs(hot, cold, {"Fire": 82}) == dict(U.needs(hot, cold), MaxFire=3) and "Fire" in U.needs(hot, dict(cold, FireResistTotal=70), {"Fire": 82}), ("3% of the maximum come from it", U.needs(hot, cold, {"Fire": 82})))
check(U.needs(hot, cold)["MaxFire"] == 3 and U.needs(hot, dict(cold, FireResistTotal=70))["Fire"] == 12 and "MaxFire" not in U.needs(hot, cold, {"Fire": 79}) and U.needs(hot, dict(cold, FireResistTotal=70), {"Fire": 75})["Fire"] == 5,
      ("a maximum above 75% that comes from this item is kept, until he asks for less", U.needs(hot, cold), U.needs(hot, cold, {"Fire": 79})))
check("Your Fire Resistance is 82%, and without this item it couldn't be more than 79%. If that's enough for you, set your own goal to 79." == U.why("MaxFire", 3, hot, cold), U.why("MaxFire", 3, hot, cold))
near = dict(hot, FireResist=80, MissingFireResist=2, FireResistTotal=80); check(U.needs(near, cold)["MaxFire"] == 1 and "is 80%, and without this item it couldn't be more than 79%" in U.why("MaxFire", 1, near, cold) and "MaxFire" not in U.needs(near, cold, {"Fire": 79}), ("below his maximum", U.why("MaxFire", 1, near, cold)))
check([U.need_words(k, n) for k, n in (("Str", 6), ("Cold", 16), ("Spirit", 25), ("Speed", 30), ("MaxFire", 3))] == ["6 Strength", "16% Cold Resistance", "25 Spirit", "30% Movement Speed", "3% maximum Fire Resistance"], "words")
check(U.why("Str", 6, now, bare) == "Your gear and gems need 163 Strength. You have exactly 163, and 6 of it comes from this item.", U.why("Str", 6, now, bare))
check(U.why("Cold", 16, now, bare) == "You have 86% Cold Resistance altogether for the 76% that count, and 26% comes from this item.", U.why("Cold", 16, now, bare))
check("less than the 76% that count" in U.why("Lightning", 12, now, bare) and "your goal of 82% and 10% to spare" in U.why("Fire", 14, now, bare, g) and "3% of the maximum" in U.why("MaxFire", 3, hot, cold, {"Fire": 82}), U.why("Fire", 14, now, bare, g))
check(U.to_go(now, g) == [("MaxFire", 6), ("Fire", 1), ("Lightning", 26)], ("how far to his goals", U.to_go(now, g)))
check(U.to_go(now, {}) == [] and U.to_go(now, {"Str": 200, "Spirit": 30}) == [("Str", 37), ("Spirit", 25)], "nothing asked, and other goals")
check(U.to_go(dict(now, SpiritUnreserved=-30, Str=-5), {"Dex": 5}) == [], "a build that uses more Spirit than it has, and no goal for it")
check(U.goals_from('{"Fire": 82, "Cold": 95, "Str": -1, "spare": true, "x": 3, "Chaos": 60.0}') == {"Fire": 82, "Chaos": 60} and U.goals_from("no") == U.goals_from("[1]") == U.goals_from("") == {}, U.goals_from('{"Fire": 82}'))

# ---- what to go for
check([U.short_name(t) for t in ("Adds (13-19) to (27-32) Fire damage to Attacks", "+(16-19)% to Chaos Resistance", "(39-42)% increased Armour / +(42-49) to maximum Life", "+2 to Level of all Melee Skills", "+(26-31)% of Armour also applies to Elemental Damage", "Leech (6-6.9)% of Physical Attack Damage as Life", "Gain (19-28) Life per enemy killed", "(40-60) to (61-92) Physical Thorns damage")]
      == ["Fire damage to Attacks", "Chaos Resistance", "increased Armour + Life", "Level of all Melee Skills", "Armour also applies to Elemental Damage", "Leech Physical Attack Damage as Life", "Life per enemy killed", "Physical Thorns damage"], [U.short_name(t) for t in ("(39-42)% increased Armour / +(42-49) to maximum Life",)])
ring = P.data["Rings"]["Sapphire Ring"]
S = {s.name: s for s in U.stats_for(ring, X.names, 82)}
check(len(S) > 20 and S["Life"].floor == 3 and S["Fire damage to Attacks"].side == "prefix" and "\n" not in S["Chaos Resistance"].lines and all(n and "#" not in n for n in S), sorted(S)[:9])
low = {s.name: s for s in U.stats_for(ring, X.names, 20)}
check(low["Life"].fam.tiers[low["Life"].floor - 1][1] <= 20 and U.item_level(60) == 75 and U.item_level(97) == 82 and U.item_level(0) == 82, "a low character gets tiers he can use")
for cls, bases in P.data.items():
    for one in list(bases.values())[:1]:
        for s in U.stats_for(one, X.names, 82):
            check(cls not in U.CATEGORY or s.name and "#" not in s.name and s.lines and "(" not in s.lines, (cls, s.name, s.text, s.lines))
wall = {s.name: s for s in U.stats_for(P.data["Targes"][next(iter(P.data["Targes"]))], X.names, 82)}
check([wall["all Maximum Elemental Resistances"].serves(k) for k in (["MaxCold"], ["Cold"], ["MaxChaos"])] == [True, False, False] and S["all Elemental Resistances"].serves(["Fire"]) and S["all Attributes"].serves(["Int"]) and not S["Life"].serves(["Int"]), "what brings him closer to a goal")
check(U.in_words(["increased Armour", "Life"]) == "Increased Armour, Life" and U.in_words([]) == "", "a list for the player")
check(U.in_words(["Fire damage to Attacks", "Chaos Resistance", "Lightning damage to Attacks", "Cold damage to Attacks"]) == "Fire, Lightning and Cold damage to Attacks, Chaos Resistance"
      and U.in_words(["Fire Resistance (your goal)", "Cold Resistance", "Lightning Resistance (your goal)", "Fire Damage"]) == "Fire and Lightning Resistance (your goal), Cold Resistance, Fire Damage",
      ("the same stat of several elements once", U.in_words(["Fire damage to Attacks", "Chaos Resistance", "Lightning damage to Attacks", "Cold damage to Attacks"])))
check([U.kind_name(*x) for x in (("Ring 2", "Rings"), ("Weapon 2", "Targes"), ("Weapon 1", "Bows"), ("Body Armour", "Body Armours"))] == ["ring", "shield", "weapon", "body armour"], "what a player calls it")
check(U.words("+(20-30)% to [Resistances|Cold Resistance]") == "+(20-30)% to Cold Resistance", "a base's own line without the game's marks")
room = {"prefix": 3, "suffix": 3}
got, left, cant = U.cover({"Str": 6, "Cold": 16}, ring, X.names, 82, room)
check([s.text for s in got] == ["+(9-12) to Strength", "+(16-20)% to Cold Resistance"] and not left, ([s.text for s in got], left))
got, left, cant = U.cover({"Str": 6, "Fire": 10, "Cold": 12, "Lightning": 8}, ring, X.names, 82, room)
check([s.name for s in got] == ["Strength", "all Elemental Resistances"] and got[1].low >= 12 and not left, ("one line for three resistances when they don't all fit", [s.text for s in got], left))
got, left, cant = U.cover({"Str": 6, "Fire": 40, "Cold": 40, "Lightning": 40, "Speed": 25}, ring, X.names, 82, room)
check(len(got) == 3 and left == ["40% Lightning Resistance", "25% Movement Speed"], ("what a ring can't hold", left))
# a line he wants to keep that is needed as well: on the new item once, and what it brings isn't asked for again
check([U.brings(l) for l in ("+31% to Lightning Resistance", "+15% to all Elemental Resistances", "+12% to Fire and Chaos Resistances", "+9 to all Attributes", "+2% to all Maximum Elemental Resistances", "+3% to Maximum Chaos Resistance", "30% increased Movement Speed", "+30 to Spirit", "+40 to maximum Life", "Allies in your Presence have +5% to all Elemental Resistances")]
      == [{"Lightning": 31}, {"Fire": 15, "Cold": 15, "Lightning": 15}, {"Fire": 12, "Chaos": 12}, {"Str": 9, "Dex": 9, "Int": 9}, {"MaxFire": 2, "MaxCold": 2, "MaxLightning": 2}, {"MaxChaos": 3}, {"Speed": 30}, {"Spirit": 30}, {}, {}], "what a line gives of what a build can need")
least = lambda got: [(s.name, s.least) for s in got]
got, left, cant = U.cover({"Lightning": 25, "Str": 6}, ring, X.names, 82, room, ["+31% to Lightning Resistance"])
check(least(got) == [("Lightning Resistance", 31), ("Strength", 6)] and got[0].low >= 31 and not left and not cant, ("needed and kept: once", least(got), left))
got, left, cant = U.cover({"Lightning": 40}, ring, X.names, 82, room, ["+31% to Lightning Resistance"]); check(least(got) == [("Lightning Resistance", 40)] and not left, ("the build needs more than the line he keeps", least(got)))
got, left, cant = U.cover({"Fire": 35, "Cold": 15, "Lightning": 15}, ring, X.names, 82, room, ["+15% to all Elemental Resistances"])
check(least(got) == [("all Elemental Resistances", 15), ("Fire Resistance", 20)] and not left, ("what the line for all three brings doesn't have to come again", least(got), left))
got, left, cant = U.cover({"Lightning": 25}, ring, X.names, 82, room, ["+60% to Lightning Resistance"]); check(least(got) == [("Lightning Resistance", 25)] and left == ["+60% to Lightning Resistance"] and not cant, ("a line no new one can have, but what the build needs of it", least(got), left))
got, left, cant = U.cover({"Fire": 30, "Cold": 30, "Lightning": 30}, ring, X.names, 82, room, ["+33% to Lightning Resistance", "+10 to Strength"])
check(sorted(least(got)) == [("Cold Resistance", 30), ("Fire Resistance", 30), ("Lightning Resistance", 33)] and left == ["+10 to Strength"], ("three suffixes, all of them used", least(got), left))
kept = lambda l, one=ring: U.cover({}, one, X.names, 82, room, [l])
got, left, cant = kept("Adds 14 to 30 Fire damage to Attacks"); check(not left and got[0].text == "Adds (13-19) to (27-32) Fire damage to Attacks" and got[0].at_least == "at least adds 14 to 30 Fire damage to Attacks" and got[0].tight and got[0].value >= 22, ("a line of two numbers: the tier it has", got[0].text if got else None, left))
got, left, cant = kept("+33% to Lightning Resistance"); check(got[0].text == "+(31-35)% to Lightning Resistance" and got[0].tight and got[0].value == 33 and got[0].at_least == "at least +33% to Lightning Resistance", ("the tier he has", got[0].text, got[0].lines, got[0].at_least))
got, left, cant = kept("+31% to Lightning Resistance"); check(got[0].text == "+(31-35)% to Lightning Resistance" and not got[0].tight, ("every roll of that tier is as good", got[0].text))
got, left, cant = U.cover({"Lightning": 33}, ring, X.names, 82, room); check(got[0].low >= 33 and not got[0].tight, ("what the build needs: a tier whose every roll is enough", got[0].text))
got, left, cant = U.cover({"Int": 10, "Fire": 42, "Cold": 12, "Lightning": 12}, ring, X.names, 82, room)
check(sorted(least(got)) == [("Fire Resistance", 30), ("Intelligence", 10), ("all Elemental Resistances", 12)] and not left and not cant, ("a ring like his own has it all", least(got), left))
got, left, cant = U.cover({"Fire": 58, "Int": 5}, ring, X.names, 82, room); check(sorted(least(got)) == [("Fire Resistance", 45), ("Intelligence", 5), ("all Elemental Resistances", 13)] and not left, ("more than one line can have: two lines", least(got), left))
got, left, cant = U.cover({"Fire": 70}, ring, X.names, 82, room); check(left and cant == {"Fire"}, ("more than two can have", least(got), left))
got, left, cant = U.cover({"Int": 10, "Str": 25, "Fire": 42, "Cold": 12, "Lightning": 30}, ring, X.names, 82, room); check(len(got) == 3 and len(left) == len(cant) == 2, ("too much for any ring: as little as possible is missing", least(got), left))
# the best tier goes from 41 to 45: 44 is possible, and the item to go for has that much
got, left, cant = U.cover({"Fire": 44, "Str": 5}, ring, X.names, 82, room); check(got[0].floor == 1 and got[0].value == 44 and got[0].least == 44 and not left, ("a good roll of the best tier", got[0].text, got[0].lines, left))
gloves = P.data["Gloves"]["Massive Mitts"]
got, left, cant = U.cover({"Fire": 46}, gloves, X.names, 82, room); check(left == ["46% Fire Resistance"] and cant == {"Fire"} and not got, ("more than any roll, and gloves have no line for all three", left, cant))
amulet = P.data["Amulets"]["Amber Amulet"]
got, left, cant = U.cover({"Fire": 12, "Cold": 12, "Str": 6, "Spirit": 30}, amulet, X.names, 82, room); check(sorted(least(got)) == [("Cold Resistance", 12), ("Fire Resistance", 12), ("Spirit", 30), ("Strength", 6)] and not left, ("Spirit is a prefix: everything fits as it is", least(got), left))
got, left, cant = U.cover({"Fire": 40, "Cold": 40, "Str": 6, "Int": 9}, amulet, X.names, 82, room); check(sorted(least(got)) == [("Cold Resistance", 40), ("Fire Resistance", 40), ("all Attributes", 9)] and not left, ("one line for two attributes", least(got), left))
targe = next(iter(P.data["Targes"].values()))
got, left, cant = U.cover({"MaxFire": 1, "MaxCold": 1, "MaxLightning": 1, "Fire": 20}, targe, X.names, 82, room); check(least(got) == [("all Maximum Elemental Resistances", 1), ("Fire Resistance", 20)] and not left, ("one line for the maximum of all three", least(got), left))
got, left, cant = U.cover({"MaxFire": 3}, targe, X.names, 82, room); check(least(got) == [("Maximum Fire Resistance", 3)] and not left, least(got))
got, left, cant = U.cover({}, ring, X.names, 82, room, ["+15% increased Rarity of Items found".replace("+", ""), "Something odd"])
check([s.name for s in got] == ["increased Rarity of Items found"] and left == ["Something odd"], ("lines he wants to keep", [s.name for s in got], left))
for n, gain in (("Fire damage to Attacks", .16), ("Lightning damage to Attacks", .14), ("Cold damage to Attacks", .12), ("Physical Damage to Attacks", .1), ("Chaos Resistance", .15), ("Dexterity", .01), ("Life", .05), ("Mana", 0)): S[n].gain = gain
keep, _l, _c = U.cover({"Str": 6}, ring, X.names, 82, room)
pick = U.choose(list(S.values()), keep, room)
check([s.name for s in pick] == ["Fire damage to Attacks", "Chaos Resistance", "Lightning damage to Attacks", "Cold damage to Attacks"], ("three prefixes at most, five mods, nothing tiny", [s.name for s in pick]))
of = {b: c for c, bs in P.data.items() for b in bs}
bases = lambda worn, g, level=90, n=now: U.bases_for({"base": worn} if worn else None, g, of, BASES, level, n)
base = lambda *a, **k: (bases(*a, **k) or [None])[0]
got = bases("Sapphire Ring", None); check(got[0] == "Sapphire Ring" and {"Ruby Ring", "Topaz Ring", "Amethyst Ring", "Prismatic Ring"} <= set(got) and not {"Ring", "Breach Ring", "Unset Ring"} & set(got), ("rings: his own and the plain ones", got))
check("Ring" not in bases("Ring", None) and "Prismatic Ring" not in bases("Iron Ring", None, level=20) and bases("Sapphire Ring", "Ruby Ring") == ["Ruby Ring"], ("a base only a unique has is no base for a rare, none he is too low for, and the guide's when it has one", bases("Ring", None)))
for b, level in (("Rawhide Boots", 100), ("Massive Mitts", 100), ("Iron Hat", 100)): check(b not in of or not base(b, None, level, dict(now, Str=400, Dex=400, Int=400)).startswith("Rune"), ("no base that can't be found", base(b, None, level)))
strong = dict(now, Str=200); got = bases("Wooden Club", None, n=strong); check({"Marauding Mace", "Fortified Hammer", "Wooden Club"} <= set(got) and not any(b.startswith("Rune") for b in got), got)
check("Fortified Hammer" not in bases("Wooden Club", None, level=78, n=strong) and "Marauding Mace" not in bases("Wooden Club", None, n=dict(now, Str=100, ReqStr=90)) and len(bases("Attuned Wand", None, n=dict(now, Int=300))) == 1, "a mace he can swing; a wand's base also gives a skill, so it stays")
check(base("Sapphire Ring", "Topaz Ring") == "Topaz Ring" and base("Sapphire Ring", "Rawhide Boots") == "Sapphire Ring" and base("Sapphire Ring", None) == "Sapphire Ring" and base(None, "Topaz Ring") == "Topaz Ring" and base(None, "Nobody knows") is None, "the guide's base when it's the same kind of item")
top = max((b for b in P.data["Boots"] if set((BASES.get(b) or {}).get("def") or ()) == {"ar"}), key=lambda b: BASES[b]["req"][0])
check(base("Rawhide Boots", top, level=20) != top and base("Rawhide Boots", top, n=dict(now, Str=20, ReqStr=10)) != top and base("Rawhide Boots", top) == top, "not one he can't wear")
better = base("Rawhide Boots", None, n=dict(now, Dex=300)); check(set(BASES[better]["def"]) == {"ev"} and sum(BASES[better]["def"].values()) > 3 * sum(BASES["Rawhide Boots"]["def"].values()), ("old boots: the best ones of their kind", better))

# ---- the trade site
STATS = {"entries": [{"id": i, "text": t, "type": "explicit"} for i, t in (("explicit.life", "# to maximum Life"), ("explicit.fire", "Adds # to # Fire damage to Attacks"), ("explicit.chaos", "#% to Chaos Resistance"),
                     ("explicit.spirit", "# to Spirit"), ("explicit.maxfire", "#% to Maximum Fire Resistance"), ("explicit.maxall", "#% to all Maximum Elemental Resistances"), ("explicit.str", "# to Strength"), ("explicit.cold", "#% to Cold Resistance"), ("explicit.rarity", "#% increased Rarity of Items found"), ("explicit.ar", "#% increased Armour"), ("explicit.arlocal", "#% increased Armour (Local)"))]}
index = TR.StatIndex(STATS)
W = U.weights(list(S.values()))
check([l for l, _w in W][:2] == [S["Fire damage to Attacks"].lines, S["Chaos Resistance"].lines] and abs(W[0][1] - 160 / S["Fire damage to Attacks"].value) < 1e-9 and not any("Mana" in l for l, _w in W), W[:3])
row = {"cls": "Rings", "needs": {"Str": 6, "Cold": 16, "Spirit": 30, "MaxFire": 2}, "weights": W, "sum": 400, "worn": {"base": "Sapphire Ring", "ar": 0}, "good": U.good_lines(list(S.values()))}
check(row["good"][:2] == ["Adds 13 to 27 Fire damage to Attacks", "+16% to Chaos Resistance"] and "Mana" not in " ".join(row["good"]), ("the stats that help most, each at the lowest roll of its good tier", row["good"]))
# without a login the site refuses every weighted sum: at least so many of the good stats instead
q = U.search(row, index, 90, most=1234.5, locks=["15% increased Rarity of Items found"], attributes=now, enough=2); Q = q["query"]
check(Q["stats"][0]["type"] == "count" and Q["stats"][0]["value"] == {"min": 2} and [(f["id"], f["value"]) for f in Q["stats"][0]["filters"]] == [("explicit.fire", {"min": 20}), ("explicit.chaos", {"min": 16}), ("explicit.life", {"min": 80})], (Q["stats"][0], row["good"]))
check("weight" not in json.dumps(q) and q["sort"] == {"stat.explicit.fire": "desc"} and U.search(row, index, 90, enough=3)["sort"] == {"price": "asc"} and U.search(row, index, 90, enough=4) is None, "two of them: the best rolls first; three: the cheapest first; four: there are only three")
check([(f["id"], f["value"]["min"]) for f in Q["stats"][1]["filters"]] == [("pseudo.pseudo_total_strength", 6), ("pseudo.pseudo_total_cold_resistance", 16), ("explicit.spirit", 30), ("explicit.maxfire", 2), ("explicit.rarity", 15)], Q["stats"][1])
F = Q["filters"]; check(F["type_filters"]["filters"] == {"category": {"option": "accessory.ring"}, "rarity": {"option": "nonunique"}} and F["trade_filters"]["filters"]["price"] == {"max": 1235} and F["req_filters"]["filters"] == {"lvl": {"max": 90}} and Q["status"]["option"] == "securable", F)
plain = U.search(row, index, 90, enough=2, lean=1); check("pseudo" not in json.dumps(plain) and [(f["id"], f["value"]["min"]) for f in plain["query"]["stats"][1]["filters"]] == [("explicit.str", 6), ("explicit.cold", 16), ("explicit.spirit", 30), ("explicit.maxfire", 2)], plain["query"]["stats"][1])
check(len(U.search(row, index, 90, enough=2, lean=2)["query"]["stats"][1]["filters"]) == 2, "simpler still: the first two needs, the engine looks at the rest")
check("strength" not in json.dumps(U.search(dict(row, cant={"Str"}), index, 90, enough=1)) and "strength" not in json.dumps(U.best_first(dict(row, cant={"Str"}), index, 90)), "never for a stat this kind of item can't have")
check(U.search(dict(row, good=[]), index, 90) is None and U.search(dict(row, good=["+5 to Nothing"]), index, 90, enough=1) is None, "nothing to look for")
# the whole list for the browser, best first: that takes a login on the site
q = U.best_first(row, index, 90, most=1234.5, locks=["15% increased Rarity of Items found"], attributes=now); Q = q["query"]
check(q["sort"] == {"statgroup.0": "desc"} and Q["stats"][0]["type"] == "weight" and Q["stats"][0]["value"] == {"min": 100} and [f["id"] for f in Q["stats"][0]["filters"]] == ["explicit.fire", "explicit.chaos", "explicit.life"], Q["stats"][0])
check([(f["id"], f["value"]["min"]) for f in Q["stats"][1]["filters"]] == [("pseudo.pseudo_total_strength", 6), ("pseudo.pseudo_total_cold_resistance", 16), ("explicit.spirit", 30), ("explicit.maxfire", 2), ("explicit.rarity", 15)], Q["stats"][1])
F = Q["filters"]; check(F["type_filters"]["filters"] == {"category": {"option": "accessory.ring"}, "rarity": {"option": "nonunique"}} and F["trade_filters"]["filters"]["price"] == {"max": 1235} and F["req_filters"]["filters"] == {"lvl": {"max": 90}} and Q["status"]["option"] == "securable", F)
asks = lambda needs, **k: [(f["id"], f["value"]["min"]) for f in U.search(dict(row, needs=needs), index, 90, enough=1, **k)["query"]["stats"][1]["filters"]]
check(asks({"Str": 6, "Cold": 16}, locks=["+20% to Cold Resistance"]) == [("pseudo.pseudo_total_strength", 6), ("explicit.cold", 20)] and asks({"Cold": 26}, locks=["+20% to Cold Resistance"]) == [("pseudo.pseudo_total_cold_resistance", 26), ("explicit.cold", 20)],
      ("a need that a kept line covers isn't asked for twice", asks({"Str": 6, "Cold": 16}, locks=["+20% to Cold Resistance"])))
# a line kept on armour or a weapon is the item's own armour or damage, not the character's
own_ = TR.StatIndex({"entries": [{"id": i, "text": t, "type": "explicit"} for i, t in (("explicit.life", "# to maximum Life"), ("explicit.armour", "#% increased Armour"), ("explicit.armour_local", "#% increased Armour (Local)"), ("explicit.crit1", "#% increased Critical Hit Chance"), ("explicit.crit2", "#% increased Critical Hit Chance"))]})
def kept_(cls, line): q = [U.search(dict(row, cls=cls, needs={}, good=["+90 to maximum Life"]), own_, 90, locks=[line], enough=1), U.best_first(dict(row, cls=cls, needs={}, weights=[("+90 to maximum Life", 1.0)]), own_, 90, locks=[line])]; return [x["query"]["stats"][1:] for x in q]
for cls, sid in (("Body Armours", "explicit.armour_local"), ("Amulets", "explicit.armour")): check(all(g == [{"type": "and", "filters": [{"id": sid, "disabled": False, "value": {"min": 81}}]}] for g in kept_(cls, "81% increased Armour")), (cls, kept_(cls, "81% increased Armour")))
# a kept line that the site has in other words: "25% reduced Attribute Requirements" is -25 of "increased" there (its own items say so, 25 Dec 2026), and two bolts stand under one
odd_ = TR.StatIndex({"entries": [{"id": i, "text": t, "type": "explicit"} for i, t in (("explicit.life", "# to maximum Life"), ("explicit.req", "#% increased Attribute Requirements"), ("explicit.bolt", "Loads an additional bolt"), ("explicit.uses", "Grenade Skills have +# Cooldown Use"),
                     ("explicit.freeze", "#% reduced Freeze Duration on you"))]})
def odd_kept(cls, line): return [q["query"]["stats"][1:] for q in (U.search(dict(row, cls=cls, needs={}, good=["+90 to maximum Life"]), odd_, 90, locks=[line], enough=1), U.best_first(dict(row, cls=cls, needs={}, weights=[("+90 to maximum Life", 1.0)]), odd_, 90, locks=[line]))]
for cls, line, sid, value in (("Gloves", "15% reduced Attribute Requirements", "req", {"max": -15}), ("Bows", "15% increased Attribute Requirements", "req", {"min": 15}), ("Crossbows", "Loads 2 additional bolts", "bolt", {"min": 2}),
                              ("Crossbows", "Grenade Skills have +2 Cooldown Uses", "uses", {"min": 2}), ("Boots", "38% reduced Freeze Duration on you", "freeze", {"min": 38})):
    check(all(g == [{"type": "and", "filters": [{"id": "explicit." + sid, "disabled": False, "value": value}]}] for g in odd_kept(cls, line)), (line, odd_kept(cls, line)))
fast_ = TR.StatIndex({"entries": [{"id": i, "text": t, "type": "explicit"} for i, t in (("explicit.life", "# to maximum Life"), ("explicit.speed", "#% increased Attack Speed"), ("explicit.speed_local", "#% increased Attack Speed (Local)"))]})
for cls, sid in (("Gloves", "speed"), ("Quivers", "speed"), ("Rings", "speed"), ("Bows", "speed_local")):       # on gloves and quivers it's the character's
    qs = [U.search(dict(row, cls=cls, needs={}, good=["8% increased Attack Speed"]), fast_, 90, locks=["5% increased Attack Speed"], enough=1), U.best_first(dict(row, cls=cls, needs={}, weights=[("+1% increased Attack Speed", 7.55)]), fast_, 90, locks=["5% increased Attack Speed"])]
    check([[f["id"] for g in q["query"]["stats"] for f in g["filters"]] for q in qs] == [["explicit." + sid] * 2] * 2, (cls, "to go for, kept, and the whole list", [q["query"]["stats"] for q in qs]))
check(all(g == [{"type": "count", "value": {"min": 1}, "filters": [{"id": i, "disabled": False, "value": {"min": 50}} for i in ("explicit.crit1", "explicit.crit2")]}] for g in kept_("Wands", "50% increased Critical Hit Chance")), ("the site has two stats with these words: either will do", kept_("Wands", "50% increased Critical Hit Chance")))
check(asks({"MaxFire": 1, "MaxCold": 2, "MaxLightning": 1, "Str": 6}) == [("explicit.maxall", 2), ("pseudo.pseudo_total_strength", 6)] and asks({"MaxFire": 3}) == [("explicit.maxfire", 3)], asks({"MaxFire": 1, "MaxCold": 2, "MaxLightning": 1, "Str": 6}))
check([f["id"] for f in U.search(row, index, 90, leave_out={"Str"}, enough=1)["query"]["stats"][1]["filters"]][0] == "pseudo.pseudo_total_cold_resistance", "a need that comes from passives")
helm = dict(row, cls="Helmets", needs={}, weights=[("90% increased Armour", 2.0)], good=["80% increased Armour"], worn={"base": "Iron Hat", "ar": 1000, "ev": 20, "es": 0})
for lean, reqs, gear in ((0, {"lvl", "str", "dex", "int"}, True), (1, {"lvl"}, True), (2, {"lvl"}, False)):
    Q = U.search(helm, index, 90, attributes=now, enough=1, lean=lean)["query"]
    check(set(Q["filters"]["req_filters"]["filters"]) == reqs and ("equipment_filters" in Q["filters"]) == gear and len(Q["stats"]) == 1 and Q["stats"][0]["filters"][0]["id"] == "explicit.arlocal", (lean, Q))
Q = U.best_first(helm, index, 90, attributes=now)["query"]
check(Q["filters"]["equipment_filters"]["filters"] == {"ar": {"min": 600}} and Q["filters"]["req_filters"]["filters"] == {"lvl": {"max": 90}, "str": {"max": 163}, "dex": {"max": 77}, "int": {"max": 12}} and Q["stats"][0]["filters"][0]["id"] == "explicit.arlocal" and len(Q["stats"]) == 1, Q)
check(U.best_first(dict(row, weights=[]), index, 90) is None and U.best_first(dict(row, weights=[("+5 to Nothing", 1)]), index, 90) is None, "nothing to look for")
many = TR.StatIndex({"entries": [{"id": f"explicit.s{i}", "text": f"# to Thing{'x' * i}", "type": "explicit"} for i in range(60)]})
check(len(U.search(dict(row, good=[f"+5 to Thing{'x' * i}" for i in range(60)]), many, 90, enough=3)["query"]["stats"][0]["filters"]) == 6, "never too many")
Q = U.best_first(dict(row, weights=[(f"+5 to Thing{'x' * i}", 1) for i in range(60)]), many, 90, most=5)["query"]
check(54 + 4 * len(Q["stats"][0]["filters"]) + 4 * len(Q["stats"][1]["filters"]) + 3 * 2 + 8 <= 200 and len(Q["stats"][0]["filters"]) > 25, len(Q["stats"][0]["filters"]))
check([U.pick(list(range(50)), 4, n) for n in (4, 3, 2, 1)] == [[0, 1, 48, 49]] * 2 + [[0, 1, 2, 3]] * 2, "a list by price: both ends. By rolls: the best ones")
check([U.some(list(range(9)), n) for n in (0, 1, 2, 5, 9, 20)] == [[], [0], [0, 8], [0, 1, 2, 7, 8], list(range(9)), list(range(9))], [U.some(list(range(9)), n) for n in (0, 1, 2, 5, 9, 20)])
# four good stats first, more of them while there are plenty of items, fewer when there are under ten. Every question counts: the site allows 30 in ten minutes
class Shop:
    def __init__(self, have, simple=0): self.have, self.simple, self.asked, self.got = have, simple, [], []       # have: {so many good stats: so many items}, each one also has fewer
    def search(self, q, league):
        self.asked.append(q)
        if q["lean"] < self.simple: raise TR.TooComplex("Query is too complex.")
        ids = [f"{n}-{i}" for n in range(9, q["enough"] - 1, -1) for i in range(self.have.get(n, 0))]
        return len(ids), sorted(ids, key=lambda x: -int(x.split("-")[1]))[:50], f"q{q['enough']}"                  # by price, whatever stats they have
    def fetch(self, ids, search): self.got.append((search, list(ids))); return [{"id": i} for i in ids]
def look(have, simple=0, lean=0, top=6):
    shop = Shop(have, simple); got = U.offers(shop, "x", lambda enough, lean: {"enough": enough, "lean": lean} if enough <= top else None, lean)
    ids = [x["id"] for x in got["found"]]; check(len(ids) == len(set(ids)) <= 20 and len(shop.got) <= 3, ("each once", ids))
    return [q["enough"] for q in shop.asked], [sum(i.startswith(f"{n}-") for i in ids) for n in range(6, 0, -1)], got["total"], (got["enough"], got["least"], got["by"], got["lean"])
check(look({3: 900, 4: 14}) == ([4], [0, 0, 14, 0, 0, 0], 14, (4, 4, "price", 0)), ("ten or more with four of them: those with three never came near them (tonight's 100 real items)", look({3: 900, 4: 14})))
check(look({3: 900, 4: 295, 5: 5}) == ([4], [0, 0, 20, 0, 0, 0], 300, (4, 4, "price", 0)), ("on the real site one in 60 or fewer of them has five: 107 helmets, none", look({3: 900, 4: 295, 5: 5})))
check(look({4: 400, 5: 26, 6: 1}) == ([4, 5], [1, 19, 0, 0, 0, 0], 27, (5, 5, "price", 0)), ("plenty: those with five", look({4: 400, 5: 26, 6: 1})))
check(look({4: 400, 5: 6}) == ([4, 5], [0, 6, 10, 0, 0, 0], 406, (5, 4, "price", 0)), ("and ten more with four when there are few", look({4: 400, 5: 6})))
check(look({3: 900, 4: 4}) == ([4, 3], [0, 0, 4, 10, 0, 0], 904, (4, 3, "price", 0)) and look({3: 49}) == ([4, 3], [0, 0, 0, 20, 0, 0], 49, (3, 3, "price", 0)) and look({3: 900}, top=3) == ([3], [0, 0, 0, 20, 0, 0], 900, (3, 3, "price", 0)), ("few with four", look({3: 900, 4: 4})))
check(look({3: 4, 2: 90}) == ([4, 3, 2], [0, 0, 0, 4, 10, 0], 94, (3, 2, "rolls", 0)) and look({3: 14, 2: 500}) == ([4, 3], [0, 0, 0, 14, 0, 0], 14, (3, 3, "price", 0)), ("few with three: also with two, those with the best rolls first", look({3: 4, 2: 90})))
check(look({2: 2, 1: 7}) == ([4, 3, 2, 1], [0, 0, 0, 0, 2, 7], 9, (2, 1, "rolls", 0)) and look({}) == ([4, 3, 2, 1], [0] * 6, 0, (0, 1, "price", 0)), (look({2: 2, 1: 7}), look({})))
check(look({2: 90}, top=2) == ([2], [0, 0, 0, 0, 20, 0], 90, (2, 2, "rolls", 0)) and look({1: 9}, top=1) == ([1], [0, 0, 0, 0, 0, 9], 9, (1, 1, "rolls", 0)) and look({}, top=0) == ([], [0] * 6, 0, (0, 0, "price", 0)), "fewer good stats than four")
check(look({4: 20}, simple=1) == ([4, 4], [0, 0, 20, 0, 0, 0], 20, (4, 4, "price", 1)) and look({4: 20}, simple=2, lean=1) == ([4, 4], [0, 0, 20, 0, 0, 0], 20, (4, 4, "price", 2)), ("too complex: asked again in a simpler way, and it says which way worked", look({4: 20}, simple=1)))
try: look({4: 50}, simple=3); check(False, "no error")
except TR.TooComplex: check(True, "")
shop = Shop({4: 40}); U.offers(shop, "x", lambda enough, lean: {"enough": enough, "lean": lean})
check(shop.got == [("q4", [f"4-{i}" for i in range(39, 29, -1)]), ("q4", [f"4-{i}" for i in range(9, -1, -1)])], ("the ten cheapest and the ten dearest: the best ones are often at the top of what he wants to pay", shop.got))
shop = Shop({2: 40}); U.offers(shop, "x", lambda enough, lean: {"enough": enough, "lean": lean} if enough < 3 else None); check([len(x[1]) for x in shop.got] == [10, 10] and shop.got[1][1][0] == "2-29", ("by rolls: the best ones", shop.got))
class Dry(Shop):                                                    # the site gets tired half way: what was found before counts
    def search(self, q, league):
        if q["enough"] != 4: raise TR.RateLimited("later")
        return super().search(q, league)
four = lambda enough, lean: {"enough": enough, "lean": lean}
check([len(U.offers(Dry(h), "x", four)["found"]) for h in ({4: 900}, {4: 5})] == [20, 5], "a search too many"); check(["later" in U.offers(Dry(h), "x", four)["cut"] for h in ({4: 900}, {4: 5}, {4: 40})] == [True, True, False], "and it says that there is more")
class Tires(Shop):                                                  # tired at the second ten
    def fetch(self, ids, search):
        if self.got: raise TR.RateLimited("too many requests: try again in 9 minutes")
        return super().fetch(ids, search)
got = U.offers(Tires({4: 40}), "x", four); check(len(got["found"]) == 10 and "9 minutes" in got["cut"] and U.offers(Shop({4: 40}), "x", four)["cut"] == "", got["cut"])
class Picky(Shop):                                                  # or finds the next question too complex, however simple
    def search(self, q, league):
        if q["enough"] != 4: raise TR.TooComplex("Query is too complex.")
        return super().search(q, league)
check(len(U.offers(Picky({4: 900}), "x", lambda enough, lean: {"enough": enough, "lean": lean})["found"]) == 20, "a question too complex after a good one")
try: U.offers(Dry({}), "x", lambda enough, lean: {"enough": enough, "lean": lean}); check(False, "no error")
except TR.RateLimited: check(True, "")
# for a budget plan: every place gets its turn, in so many questions
class Market(Shop):                                                 # have: {place: {so many good stats: so many items}}; "u": the guide's unique
    def search(self, q, league):
        self.asked.append(q)
        have, slot = self.have[q["slot"]], q["slot"]
        ids = [f"{slot}:{n}-{i}" for n in ([0] if q["enough"] == "u" else range(9, q["enough"] - 1, -1)) for i in range(q.get("low", 0), have.get(n, 0))]   # "low": so many are too cheap
        return len(ids), sorted(ids, key=lambda x: int(x.split("-")[1]), reverse=q.get("sort") == {"price": "desc"})[:50], (slot, q["enough"], len(self.asked))
shop_asked = []
def fill(have, asks=18, tired=None, **k):
    shop, told = Market(have), []
    if tired is not None:
        real = shop.fetch
        def fetch(ids, which):
            if len(shop.asked) + len(shop.got) >= tired: raise TR.RateLimited("later")
            return real(ids, which)
        shop.fetch = fetch
    make = lambda slot: lambda enough, lean, low=0: None if low and "low" not in have[slot] else {"slot": slot[0], "enough": enough, "lean": lean, **({"low": have[slot]["low"]} if low else {})}  # "A" and "A2": two places with the same question
    got = U.stock(shop, "x", [(slot, make(slot), {"slot": slot, "enough": "u"} if 0 in h else None) for slot, h in have.items()], asks, tell=lambda *x: told.append(x), **k)
    ids = {slot: [e["id"].split(":")[1] for e in es] for slot, es in got["found"].items()}
    check(all(len(x) == len(set(x)) for x in ids.values()) and all(len(i) <= 10 for _w, i in shop.got), ("each item once, ten in a question", ids))
    shop_asked[:] = shop.asked
    return ids, len(shop.asked) + len(shop.got), got["late"], [(q["slot"], q["enough"], q.get("sort")) for q in shop.asked], told
ids, n, late, asked, told = fill({"A": {4: 14}, "B": {4: 40}}, asks=4)
check(n == 4 and late == [] and len(ids["A"]) == 10 and ids["B"] == ["4-0", "4-1", "4-2", "4-3", "4-4", "4-5", "4-13", "4-22", "4-30", "4-39"] and told == [("A", 1, 2), ("B", 2, 2)], ("one search and ten items: the five cheapest and five from all over the rest", ids, asked))
ids, n, late, asked, told = fill({"A": {4: 14}, "B": {4: 40}}); check(n == 6 and [len(x) for x in ids.values()] == [14, 20], ("questions to spare: ten more of each", ids, n))
ids, n, late, asked, told = fill({"A": {4: 900, 5: 12}, "B": {4: 109}}); check(asked == [("A", 4, None), ("B", 4, None)] and n == 6 and "4-49" in ids["B"] and [len(x) for x in ids.values()] == [20, 20], ("the site shows the 50 cheapest: the dear end isn't worth a question", ids, asked))
ids, n, late, asked, told = fill({"A": {4: 40, "low": 25}, "B": {4: 40, "low": 38}, "C": {4: 3, 3: 40, "low": 2}, "D": {4: 0, 3: 4, 2: 9, "low": 1}}, asks=0)
check([q[0] + str(q[1]) for q in asked] == ["A4", "B4", "B4", "C4", "C4", "C3", "D4", "D4", "D3", "D3", "D2"] and [("low" in q) for q in shop_asked] == [True, True, False, True, False, True, True, False, True, False, False], ("from a lowest price on; few of them: the cheaper ones, too", asked))
check(ids["A"][0] == "4-25" and len(ids["A"]) == 10 and {"4-38", "4-39", "4-0"} < set(ids["B"]) and len(ids["B"]) == 10 and {"4-0", "4-1", "4-2", "3-2"} < set(ids["C"]) and len(ids["C"]) == 10, ids)
ids, n, late, asked, told = fill({"A": {4: 2, 3: 30}, "B": {4: 0, 1: 3}}, asks=4); check([q[:2] for q in asked] == [("A", 4), ("A", 3), ("B", 4), ("B", 3), ("B", 2), ("B", 1)] and {"4-0", "4-1"} < set(ids["A"]) and len(ids["A"]) == 10 and len(ids["B"]) == 3, ("few with four: with three, every place gets its turn", ids, asked))
ids, n, late, asked, told = fill({"A": {4: 20, 0: 300}}, asks=4); check([q[1] for q in asked] == [4, "u"] and [i for i in ids["A"] if i.startswith("0-")] == [f"0-{i}" for i in range(10)] and n == 4, ("the guide's unique: the ten cheapest", ids))
ids, n, late, asked, told = fill({c: {4: 60} for c in "ABCDEFGH"}); check(n == 18 and [len(x) for x in ids.values()] == [20, 20] + 6 * [10], ("eight places: 18 questions, ten more where they can bring the most", n, {c: len(x) for c, x in ids.items()}))
ids, n, late, asked, told = fill({c: {4: 60} for c in "ABCDEFGHI"}, asks=3); check(n == 18 and all(len(x) == 10 for x in ids.values()), ("two questions for every place, also when there is room for less: the client waits then", n))
ids, n, late, asked, told = fill({"A": {4: 20}, "B": {4: 20}, "C": {4: 20}}, tired=3); check(len(ids["A"]) == 10 and late == ["B", "C"] and "B" not in ids, ("the site gets tired: what was found before counts, and it says which places are missing", ids, late))
ids, n, late, asked, told = fill({"A": {4: 40}, "B": {4: 60}, "A2": {}}, asks=5); check(n == 5 and [q[:2] for q in asked] == [("A", 4), ("B", 4)] and ids["A"] == ids["A2"] and len(ids["A"]) == 20 and len(ids["B"]) == 10 and told == [("A", 1, 2), ("B", 2, 2), ("A", 0, 2)], ("two maces: the same question is asked once, for both", ids, asked, told))
ids, n, late, asked, told = fill({"A": {4: 20}, "B": {4: 20}, "B2": {}, "A2": {}}, tired=3); check(ids.keys() == {"A", "A2"} and late == ["B", "B2"], (ids.keys(), late))
stat = lambda *ids, least=4: {"query": {"stats": [{"type": "count", "value": {"min": least}, "filters": [{"id": i, "value": {"min": v}} for i, v in ids]}], "filters": {}}, "sort": {"price": "asc"}}
check(U.question(stat(("a", 5), ("b", 2))) == U.question(stat(("b", 2), ("a", 5))) and len({U.question(q) for q in (stat(("a", 5), ("b", 2)), stat(("a", 5), ("b", 3)), stat(("a", 5)), stat(("a", 5), ("b", 2), least=3))}) == 4, "two maces with the same stats, the second best one of the other place first: the same question")
try: fill({"A": {4: 20}}, tired=0); check(False, "no error")
except TR.RateLimited: check(True, "")
class Picky(Market):                                                # one place's question is too complex however simple it gets
    def search(self, q, league):
        if q["slot"] == "B": raise TR.TooComplex("x")
        return super().search(q, league)
def hard(**have): return U.stock(Picky(have), "x", [(s, lambda enough, lean, low=0, s=s: {"slot": s, "enough": enough, "lean": lean}, None) for s in have], 18)
got = hard(A={4: 20}, B={4: 20}, C={4: 20}); check(got["hard"] == ["B"] and got["late"] == [] and {s: len(x) for s, x in got["found"].items()} == {"A": 20, "C": 20}, ("too complex isn't busy, and the others go on", got["hard"], got["late"]))
try: hard(B={4: 20}); check(False, "no error")
except TR.TooComplex: check(True, "")
ids, n, late, asked, told = fill({"A": {}, "B": {4: 5}}); check(ids == {"A": [], "B": ["4-0", "4-1", "4-2", "4-3", "4-4"]} and late == [], ("nobody sells one", ids))
# what to ask for: every place that can get better, and the guide's unique where that is better than a good rare
place = lambda slot, score, guide=None, **k: dict(row, slot=slot, score=score, guide=guide, same=False, **k); uni = lambda score, r="unique": {"name": "Mageblood", "base": "Utility Belt", "rarity": r, "score": score}
got = U.jobs([place("Belt", .1, uni(.3)), place("Ring 1", .2, uni(.1)), place("Ring 2", None, uni(.1)), place("Amulet", .2, uni(.9, "rare")), place("Boots", .2, uni(None)), dict(place("Gloves", .2, uni(.5)), same=True),
              place("Body Armour", .2, uni(.5), good=[], weights=[]), dict(place("Helmet", .2), weights=[], good=[]), dict(place("Weapon 1", .2, uni(.5)), cls="Something")], index, 90, 1234.5, {"Ring 1": ["15% increased Rarity of Items found"]}, now)
check([(slot, q and q["query"]["name"]) for slot, _m, q in got] == [("Belt", "Mageblood"), ("Ring 1", None), ("Ring 2", "Mageblood"), ("Amulet", None), ("Boots", None), ("Gloves", None), ("Body Armour", "Mageblood"), ("Weapon 1", "Mageblood")], [(slot, bool(q)) for slot, _m, q in got])
check("explicit.rarity" in json.dumps(got[1][1](2, 0)) and "explicit.rarity" not in json.dumps(got[0][1](2, 0)) and got[0][1](2, 0)["query"]["filters"]["trade_filters"]["filters"]["price"] == got[0][2]["query"]["filters"]["trade_filters"]["filters"]["price"] == {"max": 1235} and got[6][1](1, 0) is None and got[7][1](1, 0) is None, "each with the lines he keeps there, for no more than he has")
price = lambda q: q["query"]["filters"]["trade_filters"]["filters"]["price"]
check(got[0][1](2, 0, 1) is None and got[6][1](1, 0, 1) is None, "a lowest price of pennies isn't worth a question")
dear = U.jobs([place("Belt", .1), place("Ring 1", .2), place("Body Armour", .2, uni(.5), good=[], weights=[])], index, 90, 9000, {}, now)
check(price(dear[0][1](2, 0, 1)) == {"min": 300, "max": 9000} and price(dear[0][1](2, 0)) == {"max": 9000} and price(dear[2][2]) == {"max": 9000} and dear[2][1](1, 0, 1) is None, ("with a lot of money: from a tenth of what each place gets when all get the same", price(dear[0][1](2, 0, 1))))
check(all(c in U.CATEGORY for c in P.data if c not in ("Charms", "Jewels", "Life Flasks", "Mana Flasks", "Relics", "Tablet", "Waystones")), "every item type that is worn has its name on the site")
Q = U.unique_search("Mageblood", "Utility Belt", 5.25); check(Q["query"]["name"] == "Mageblood" and Q["query"]["type"] == "Utility Belt" and Q["query"]["filters"]["trade_filters"]["filters"]["price"]["max"] == 5.3 and Q["sort"] == {"price": "asc"}, Q)
check(U.seller_search({"seller": "Me#1", "base": "Topaz Ring"})["query"]["filters"]["trade_filters"]["filters"]["account"] == {"input": "Me#1"}, "one seller's items")

# ---- a listed item: the site's shape since December 2026 (mods with marks) and the older one (only text)
item = {"rarity": "Rare", "name": "Doom Loop", "typeLine": "Topaz Ring", "baseType": "Topaz Ring", "ilvl": 80, "corrupted": True, "properties": [{"name": "Ring", "values": []}, {"name": "[Quality]", "values": [["+12%", 1]]}],
        "requirements": [{"name": "Level", "values": [["60", 0]]}, {"name": "[Dexterity|Dex]", "values": [["64", 0]]}], "sockets": [{"group": 0}, {"group": 1}], "implicitMods": [{"description": "+30% to [Resistances|Lightning Resistance]"}],
        "runeMods": [{"description": "+10 to [Strength|Strength]"}], "enchantMods": ["Allocates X"], "explicitMods": [{"description": "+110 to maximum Life", "flags": {"fractured": True}}, {"description": "Adds 3 to 66 [Lightning|Lightning] damage to [Attack|Attacks]", "mods": []}],
        "fracturedMods": [{"description": "+110 to maximum Life"}], "craftedMods": ["+20% to [Resistances|Fire Resistance]"]}
check(U.listing_text(item).split("\n") == ["Rarity: Rare", "Doom Loop", "Topaz Ring", "Item Level: 80", "Quality: 12", "Sockets: S S", "LevelReq: 60", "Implicits: 3", "{enchant}Allocates X", "{enchant}{rune}+10 to Strength", "+30% to Lightning Resistance",
      "{fractured}+110 to maximum Life", "Adds 3 to 66 Lightning damage to Attacks", "{crafted}+20% to Fire Resistance", "Corrupted"], U.listing_text(item))
magic = {"rarity": "Magic", "name": "", "typeLine": "Stout Plate Belt", "baseType": "Plate Belt", "explicitMods": ["+61 to maximum Life"], "implicitMods": ["+101 to [Armour]"]}
check(U.listing_text(magic) == "Rarity: Magic\nStout Plate Belt\nImplicits: 1\n+101 to Armour\n+61 to maximum Life", U.listing_text(magic))
sale = lambda it, amount=3, cur="divine", who="Me#1": {"item": it, "listing": {"price": {"amount": amount, "currency": cur}, "account": {"name": who}}}
div = lambda p: p["amount"] if p["currency"] == "divine" else None
# the orb he counts his money in: Divine, Chaos or Exalted (the owner, 25 Dec 2026). 68 Chaos and 340 Exalted for a Divine
per = lambda coin: U.per_divine(coin, 68, 5); check((per("Divine"), per("Chaos"), per("Exalted")) == (1, 68, 340), "how many a Divine is worth")
check([U.amount(7, c, per(c)) for c in U.COINS] == ["7.0 div", "476 chaos", "2,380 ex"] and [U.amount(3 / 68, c, per(c)) for c in U.COINS] == ["< 0.1 div", "3 chaos", "15 ex"] and [U.amount(n, "Chaos", 68) for n in (0.0001, 0.01, 0.5, 1.6)] == ["< 0.1 chaos", "0.7 chaos", "34 chaos", "109 chaos"], [U.amount(n, "Chaos", 68) for n in (0.0001, 0.01, 0.5, 1.6)])
for asks, worth, want in (("3 divine", 3, ("3 div", "3 div (≈ 204 chaos)", "3 div (≈ 1,020 ex)")), ("40 chaos", 40 / 68, ("40 chaos (≈ 0.6 div)", "40 chaos", "40 chaos (≈ 200 ex)")),
                          ("100 exalted", 100 / 340, ("100 ex (≈ 0.3 div)", "100 ex (≈ 20 chaos)", "100 ex")), ("2 annulment", .5, ("2 annulment (≈ 0.5 div)", "2 annulment (≈ 34 chaos)", "2 annulment (≈ 170 ex)")),
                          ("1 exalted", 1 / 340, ("1 ex", "1 ex (≈ 0.2 chaos)", "1 ex")), ("2 odd orb", None, ("2 odd orb",) * 3), ("", None, ("no price",) * 3)):
    check(tuple(U.asking(asks, worth, c, per(c)) for c in U.COINS) == want, (asks, [U.asking(asks, worth, c, per(c)) for c in U.COINS]))
got = U.listing(sale(item), div); check((got["name"], got["base"], got["price"], got["asks"], got["seller"], got["corrupted"]) == ("Doom Loop", "Topaz Ring", 3, "3 divine", "Me#1", True), got)
one = U.listing(sale(item, 3), div); check(U.priced(one, lambda p: p["amount"] * 2)["price"] == 6 and one["price"] == 3 and U.priced(U.listing(sale(item, 2, "odd orb"), div), div)["price"] is None, "the same item at another rate")
check([U.listing(sale(item, n, "exalted"), div)["asks"] for n in (1234567, 1500, 0.5, 12.25)] == ["1,234,567 exalted", "1,500 exalted", "0.5 exalted", "12.25 exalted"], "a big number is written out")
check(U.listing(sale(item, 2, "odd orb"), div)["price"] is None and U.listing(sale(item, 2, "odd orb"), div)["asks"] == "2 odd orb" and U.listing({"item": item, "listing": {"account": None}}, div)["price"] is None and U.listing(None, div) is None, "a price we can't read is unknown, never 0")
r_ = lambda score, price, bad=(): {"score": score, "price": price, "bad": list(bad)}
check(U.best_value([r_(.3, 5), r_(.2, 1), r_(.9, None), r_(.9, .1, ["x"]), r_(-.1, .01)])["price"] == 1 and U.best_value([r_(.3, None)]) is None, "the most for its price: only with a price, and nothing that breaks the build")
check(U.has_line(RING, "+90 to maximum Life") and not U.has_line(RING, "+100 to maximum Life") and not U.has_line(RING, "+5 to Strength"), "a line he wants to keep")
socketed = "Rarity: RARE\nX\nTopaz Ring\nItem Level: 80\nImplicits: 2\n{enchant}{rune}+14% to Cold Resistance\n+10% to Cold Resistance\n+16% to Cold Resistance"
check(U.has_line(socketed, "+26% to Cold Resistance") and not U.has_line(socketed, "+30% to Cold Resistance"), "his own runes go on every new item: they don't make up for the line")

# ---- progress
A = {"CombinedDPS": 50, "TotalEHP": 1000}; B = {"CombinedDPS": 200, "TotalEHP": 4000}
check(U.progress(A, B) == [("Damage", 50, 200, 25.0), ("Survivability", 1000, 4000, 25.0)] and U.progress(A, None)[0][3] is None and U.progress({"TotalEHP": 5}, B)[0][3] is None, "no guide or no damage: unknown, never 0%")
log, since = U.remember([], "g", A, 60, 100); check(len(log) == 1 and since == {}, "the first step")
log, since = U.remember(log, "g", A, 60, 200); check(len(log) == 1 and since == {}, "nothing changed: no new step")
log, since = U.remember(log, "g", dict(A, CombinedDPS=60), 61, 300); check(len(log) == 2 and round(since["Damage"]) == 20 and since["Survivability"] == 0, since)
check(U.remember(log, "g", dict(A, CombinedDPS=60), 61, 400)[1] == since, "still the last change after a restart")
check(U.remember(log, "another", B, 61, 500)[1] == {} and U.remember([None, {"k": 1}], "g", A, 1)[1] == {} and len(U.remember([dict(k="x", d=i, s=1) for i in range(300)], "g", A, 1)[0]) == 200, "another guide starts anew, broken entries, not without end")

if EN.missing() == "library":
    print(f"smoke_upgrades: {checks} checks OK (without the engine: no lupa)"); sys.exit(0)

# ---- with the engine: a Ranger with six Dexterity passives who has exactly the Intelligence his Spark needs, 6 of it from his ring
eng, _version = EN.start_engine(); calls = []
def ask(what, q): calls.append(what); return eng(what, q)
own = NEW.replace('nodes="50459"', 'nodes="50459,13828,1140,15507,48401,56651,38143,43746,16460"', 1).replace('dexNodes=""', 'dexNodes="1140,15507,48401,38143,43746,16460"', 1)
it = lambda name, base, *lines, imp=(): f"Rarity: RARE\n{name}\n{base}\nItem Level: 80\nImplicits: {len(imp)}\n" + "\n".join(list(imp) + list(lines))
own = U.wear(own, "Amulet", it("Mind Charm", "Amber Amulet", "+124 to Intelligence", "+115% to Fire Resistance", "+115% to Cold Resistance", "+104% to Lightning Resistance"))
own = U.wear(own, "Ring 1", it("Old Loop", "Sapphire Ring", "+40 to maximum Life", "+6 to Intelligence", "+20% to Fire Resistance", imp=["+25% to Cold Resistance"]))
r = ask("load", {"xml": own}); now = r["now"]
check(now["Int"] == now["ReqInt"] == 137 and now["Dex"] > 40 and all(not now[f"Missing{k}Resist"] for k in U.ELEMENTS), {k: now.get(k) for k in ("Int", "ReqInt", "Dex", "FireResistTotal", "ColdResistTotal", "LightningResistTotal")})
theirs = {"Ring 1": it("Guide Loop", "Ruby Ring", "+100 to maximum Life", "Adds 20 to 40 Lightning damage to Spells"), "Amulet": "Rarity: UNIQUE\nMind Charm\nAmber Amulet\nImplicits: 0\n+1 to Strength", "Belt": "Rarity: UNIQUE\nMageblood\nUtility Belt\nImplicits: 0\n+50 to maximum Life"}
G = {s: {"text": t, "name": t.split("\n")[1], "base": t.split("\n")[2], "rarity": t.split("\n")[0][8:].lower()} for s, t in theirs.items()}
job = {"worn": r["slots"], "guide": G, "level": r["level"], "goals": {}, "weight": "both", "keep": {}, "skip": [], "pool": P.data, "names": X.names, "bases": BASES, "slots": P.slots, "now": now}
seen = []; rows = U.plan(ask, job, lambda kind, d: seen.append(kind)); by = {x["slot"]: x for x in rows}
check(list(by) == ["Boots", "Amulet", "Ring 1", "Belt"] and seen == ["slots"] + ["row"] * 4, (list(by), seen))
R = by["Ring 1"]
check(R["needs"] == {"Int": 6, "Fire": 20 - (round(now["FireResistTotal"]) - 75), "Cold": 25 - (round(now["ColdResistTotal"]) - 75)} and R["base"] == "Ruby Ring", (R["needs"], R["base"]))
check("need 137 Intelligence. You have exactly 137, and 6 of it comes from this item" in R["why"][0][2], R["why"])
check(R["guide"]["bad"] and "6 Intelligence short" in " ".join(R["guide"]["bad"]), ("the guide's own ring would break this build", R["guide"]["bad"]))
check(R["new"] and R["bad"] == [] and EN.verdict(now, R["new"])[0] > 5 and any("ightning" in s.name for s in R["go"]) and "Intelligence" in [s.name for s in R["keep"]], ([s.name for s in R["go"]], [s.name for s in R["keep"]], R["bad"]))
check(by["Belt"]["worn"] is None and by["Belt"]["guide"]["score"] > 0 and by["Belt"]["base"] == "Utility Belt" and by["Belt"]["needs"] == {}, "an empty place, and the guide's unique for it")
check(by["Boots"]["needs"]["Speed"] == 20 and "Movement Speed" in " ".join(s.name for s in by["Boots"]["keep"]), (by["Boots"]["needs"], [s.name for s in by["Boots"]["keep"]]))
other = U.plan(ask, dict(job, now=dict(now, CombinedDPS=now["CombinedDPS"] * 9, TotalDPS=now["TotalDPS"] * 9)))
check([x["score"] for x in other] == [x["score"] for x in rows], ("the numbers of the skill he picked count, not those the build came with", [x["score"] for x in other][:3], [x["score"] for x in rows][:3]))
check(R["at"] == "Ring 1", "its place in the build")
extra = lambda x: [(TR.line_value(l), k.least) for k in x["keep"] for l in x["good"] if U.template(l) in {U.template(y) for y in k.lines.split("\n")}]
check(all(got > least for x in rows for got, least in extra(x)) and any(x["keep"] for x in rows), ("so much of a stat he needs that every item there has it is no extra one", [(x["slot"], extra(x)) for x in rows]))
check(all(not {(s.side, s.fam.family) for s in x["go"]} & {(k.side, k.fam.family) for k in x["keep"]} for x in rows), "never the same mod twice on what to get")
# without a guide: the base that does most for him
alone = {x["slot"]: x for x in U.plan(ask, dict(job, guide={}))}
one = ask("bases", {"slot": "Ring 1", "bases": ["Sapphire Ring", "Iron Ring", "Rawhide Boots", alone["Ring 1"]["base"]]})["each"]
check(one[0] and one[1] and not one[2] and U.valuer(now)(one[3]) >= max(U.valuer(now)(x) for x in one[:2]), ("the best base for this place", alone["Ring 1"]["base"]))
# an attribute this kind of item can't have: from a few passives instead, or it goes to the end of the list
cord = U.wear(own, "Belt", it("Old Cord", "Rawhide Belt", "+6 to Intelligence", "+10 to maximum Life")).replace("+124 to Intelligence", "+118 to Intelligence")
r2 = ask("load", {"xml": cord}); less = {x["slot"]: x for x in U.plan(ask, dict(job, worn=r2["slots"], guide={}, now=r2["now"]))}; B = less["Belt"]
check(r2["now"]["Int"] == 137 and B["needs"] == {"Int": 6} and B["cant"] == {"Int"} and B["left"] == ["6 Intelligence"] and B["bad"] == [] and (B["fix"]["n"], B["fix"]["from"], B["fix"]["to"]) == (2, "Dex", "Int") and B["score"] > 0, (B["needs"], B["cant"], B["bad"], B.get("fix")))
A_ = less["Amulet"]; check(A_["left"] and A_["bad"] and "fix" not in A_ and U.order(list(less.values()))[0][-1]["slot"] != "Belt" and ("Amulet" not in [x["slot"] for x in U.order(list(less.values()))[0][:-1]]), ("too much to come from passives", A_["left"], [x["slot"] for x in U.order(list(less.values()))[0]]))
check(U.order([{"slot": "a", "score": .9, "bad": ["x"], "skip": 0, "same": 0, "guide": None}, {"slot": "b", "score": .1, "bad": [], "skip": 0, "same": 0, "guide": None}])[0][0]["slot"] == "b", "one that costs him something goes last")
ask("load", {"xml": own})
# or craft it: with everything it has to keep, and so many of the stats to go for, whichever they are
C = U.craft_choices(ask, R, now, {}, "both"); check([c["n"] for c in C] == list(range(1, len(R["go"]) + 1)) and len(C) > 2, C)
check(all(c["damage"][0] <= c["damage"][1] and c["survivability"][0] <= c["survivability"][1] and c["score"] <= c["mean"] for c in C) and [c["score"] for c in C] == sorted(c["score"] for c in C), C)
check(abs(C[-1]["score"] - R["score"]) < 1e-9 and C[-1]["damage"][0] == C[-1]["damage"][1] == EN.verdict(now, R["new"])[0], "all of them: the item to go for")
some = lambda *x: [{"n": i, "score": a, "mean": b} for i, (a, b) in enumerate(x, 1)]
check(U.easiest(some((.01, .05), (.1, .13), (.3, .3)))["n"] == 2 and U.easiest(some((-.1, .2), (.05, .25), (.3, .3)))["n"] == 2 and U.easiest(some((-.1, -.05), (-.01, .02)))["n"] == 2 and U.easiest([]) is None,
      "the fewest stats that are always better than his and bring a good part of what all of them would")
todo, fine = U.order(rows); check(todo[0]["slot"] in ("Ring 1", "Belt") and not {x["slot"] for x in todo} & {x["slot"] for x in fine} and len(todo) + len(fine) == 4, [x["slot"] for x in todo])
rows2 = U.plan(ask, dict(job, skip=["Ring 1"], keep={"Boots": ["+60 to maximum Life"]}, weight="survivability", goals={"spare": 60})); by2 = {x["slot"]: x for x in rows2}
life = extra(by2["Boots"]); check(len(life) == 1 and life[0][0] > 60 == life[0][1] and any("maximum Life" in l and w > 0 for l, w in by2["Boots"]["weights"]), ("he keeps 60 life, and more of it still helps: the search and the browser's list know that", life, by2["Boots"]["weights"][:4]))
check(by2["Ring 1"]["new"] is None and by2["Ring 1"] in U.order(rows2)[1] and "Life" in [s.name for s in by2["Boots"]["keep"]], "one he won't replace, a line he keeps")
check(any("Resistance" in s.name for s in by2["Boots"]["go"] + by2["Belt"]["go"]), ("a goal he hasn't reached counts", [s.name for s in by2["Belt"]["go"]]))
stop = []; check(len(U.plan(ask, job, lambda kind, d: stop.append(1) if kind == "row" else None, lambda: len(stop) >= 2)) == 2, "stopped half way")
# the guide's unique that he wears already
same = U.plan(ask, dict(job, worn=dict(r["slots"], Amulet=dict(r["slots"]["Amulet"])), guide={"Amulet": G["Amulet"]})); check(not next(x for x in same if x["slot"] == "Amulet")["same"], "a rare of the same name isn't the unique")

# the budget plan: what to buy with so many Divine Orbs. A made-up engine: damage and survivability multiply, each item has fire resistance (75 needed)
import math, random
check([U.evenly(list(range(50)), n) for n in (5, 1, 0, -2)] + [U.evenly([1, 2], 5), U.evenly([], 5)] == [[0, 12, 24, 36, 49], [0], [], [], [1, 2], []], [U.evenly(list(range(50)), n) for n in (5, 1, 0)])
class World:                                                       # soft: how much missing resistance costs him; off: the damage of what he has in his other hand; "2h": a weapon for both; "?": can't be read
    def __init__(self, fire=80, soft=0.0, off=0.0): self.fire, self.soft, self.off, self.asked, self.old, self.slow = fire, soft, off, [], {}, {}
    def numbers(self, on):
        both = on.get("Weapon 1", "").endswith("2h"); d = 1000.0 * (1 if both or "Weapon 2" in on else 1 + self.off); e = 1000.0; fire = self.fire; speed = 1.2
        for slot, text in on.items():
            if slot == "Weapon 2" and both: raise AssertionError("three hands")
            a, b, c, who = text.split("/"); d *= 1 + float(a); e *= 1 + float(b); fire += float(c) - self.old.get(slot, 0); speed -= self.slow.get(who, 0)
        return {"CombinedDPS": d, "TotalEHP": e * (1 - self.soft * max(0, 75 - fire)), "FireResist": min(75, fire), "MissingFireResist": max(0, 75 - fire), "FireResistTotal": fire, "EffectiveMovementSpeedMod": speed}
    def __call__(self, what, q):
        self.asked.append((what, q["slot"], len(q["items"]))); on = {k: t for k, t in (q.get("worn") or {}).items() if k != q["slot"]}
        def one(t):
            if t[0] == "?" or q["slot"] == "Weapon 2" and on.get("Weapon 1", "").endswith("2h"): return False
            both = q["slot"] == "Weapon 1" and t.endswith("2h")
            return {"new": self.numbers(dict({k: x for k, x in on.items() if not both or k != "Weapon 2"}, **{q["slot"]: t})), "raw": t, "left": [], "lost": [], **({"hand": "Old Orb"} if both and (self.off or "Weapon 2" in on) else {})}
        return {"now": self.numbers(on), "each": [one(t) for t in q["items"]]}
def thing(price, dmg, ehp=0.0, fire=0, who=None): thing.n += 1; return {"name": f"T{thing.n}", "price": price, "seller": who or f"s{thing.n}", "text": f"{dmg}/{ehp}/{fire}/{who or thing.n}", "asks": f"{price} divine"}
thing.n = 0
w = World(); got = U.shopping(w, {"A": [thing(1, .10), thing(5, .12), thing(9, .40)], "B": [thing(2, 0, .2), thing(4, .3)], "C": [thing(None, 9.0), thing(50, 9.0)]}, w.numbers({}), 13)
check([(x["slot"], x["item"]["price"], x["paid"]) for x in got] == [("B", 4, 4), ("A", 9, 13)] and abs(got[0]["damage"] - 30) < 1e-6 and abs(got[1]["damage"] - 82) < 1e-6 and got[1]["bad"] == [], ("the best for the money, in the order to buy it, and what everything up to there brings", [(x["slot"], x["item"]["price"], x["paid"], x["damage"]) for x in got]))
check(U.shopping(w, {"A": [thing(3, .5)], "B": []}, w.numbers({}), 2) == [] and U.shopping(w, {}, w.numbers({}), 5) == [], "nothing for that")
w.old = {"A": 10, "B": 10}; got = U.shopping(w, {"A": [thing(1, .3, 0, 5), thing(3, .28, 0, 12)], "B": [thing(1, .3, 0, 5), thing(3, .28, 0, 12)]}, w.numbers({}), 9)
check(sorted(x["item"]["price"] for x in got) == [1, 3] and all(x["bad"] == [] for x in got) and w.numbers({x["slot"]: x["item"]["text"] for x in got})["FireResist"] == 75, ("each alone keeps the fire resistance, both cheap ones together don't", [(x["slot"], x["item"]["price"]) for x in got]))
w = World(75); w.old = {"A": 10, "B": 0}; got = U.shopping(w, {"A": [thing(1, .5, 0, 0)], "B": [thing(4, .02, 0, 12)]}, w.numbers({}), 9)
check([x["slot"] for x in got] == ["B", "A"] and all(x["bad"] == [] for x in got), ("the one that gives the resistance comes first, although it brings less", [(x["slot"], x["bad"]) for x in got]))
one = thing(2, .4, who="same"); w = World(); got = U.shopping(w, {"Weapon 1": [one, thing(3, .1)], "Weapon 2": [dict(one), thing(3, .2)]}, w.numbers({}), 9)
check(len(got) == 2 and len({(x["item"]["seller"], x["item"]["text"]) for x in got}) == 2 and sorted(x["item"]["price"] for x in got) == [2, 3], ("the same mace isn't bought twice", [x["item"]["text"] for x in got]))
stops = []; got = U.shopping(w, {"A": [thing(1, .1)], "B": [thing(1, .1)]}, w.numbers({}), 9, tick=lambda: stops.append(1)); check(len(got) == 2 and stops, "it can be stopped between two questions")
# exactly his money is enough, however the computer writes 0.1 + 0.2
check([x["paid"] for x in U.shopping(World(), {"A": [thing(10.000000000000002, .4)]}, World().numbers({}), 10)] == [10.000000000000002] and len(U.shopping(World(), {"A": [thing(0.1, .3)], "B": [thing(0.2, .3)]}, World().numbers({}), 0.3)) == 2, "for exactly his money")
# a weapon for both hands: what is in the other one goes, bought or his own
big = lambda price, dmg: (lambda t: dict(t, text=t["text"] + "2h"))(thing(price, dmg, 0, 0, f"b{price}"))
w = World(off=.1); got = U.shopping(w, {"Weapon 1": [big(4, .5)], "Weapon 2": [thing(2, .2)]}, w.numbers({}), 9); check([(x["slot"], round(x["damage"], 6), x["item"]["hand"]) for x in got] == [("Weapon 1", round(100 * (1.5 / 1.1 - 1), 6), "Old Orb")], ("one big mace instead of two things, and the money for the other one stays his", [(x["slot"], x["damage"]) for x in got]))
w = World(); got = U.shopping(w, {"Weapon 1": [thing(1, .1), big(5, .3)], "Weapon 2": [thing(2, .3)]}, w.numbers({}), 9); check(sorted(x["slot"] for x in got) == ["Weapon 1", "Weapon 2"] and abs(got[-1]["damage"] - 43) < 1e-6 and not any(x["item"]["hand"] for x in got), ("two are better than the big one", [(x["slot"], x["damage"]) for x in got]))
random.seed(7)
for _round in range(300):                                          # whatever is for sale: never three hands, never more than his money, and the numbers of what is on the list
    w, money = World(random.choice((60, 70, 80)), random.choice((0, .01)), random.choice((0, .2))), 10 ** random.uniform(-.5, 1.5); price = lambda: round(10 ** random.uniform(-1, 1.5), 2)
    market = {"Weapon 1": [(big(price(), random.uniform(0, .8)) if random.random() < .5 else thing(price(), random.uniform(0, .4))) for _i in range(5)], **{s: [thing(price(), random.uniform(0, .4), random.uniform(0, .3), random.choice((0, 5, 12))) for _i in range(5)] for s in ("Weapon 2", "A", "B")}}
    told = {}; got = U.shopping(w, market, w.numbers({}), money, told=told); last = w.numbers({x["slot"]: x["item"]["text"] for x in got}); slots = {x["slot"] for x in got}
    check(sum(x["item"]["price"] for x in got) <= money + 1e-6 and (not got or abs(got[-1]["damage"] - 100 * (last["CombinedDPS"] / w.numbers({})["CombinedDPS"] - 1)) < 1e-6) and not set(told["rest"]) & slots, (money, [(x["slot"], x["item"]["price"]) for x in got], told))
    for x in got:                                                  # each of them brings something beside all the others, or the build would break without it
        others = {y["slot"]: y["item"]["text"] for y in got if y is not x}; a = w("try", {"slot": x["slot"], "items": [x["item"]["text"]], "worn": others}); value = U.valuer(w.numbers({}))
        check(value(a["each"][0]["new"]) - value(a["now"]) >= U.LEAST or EN.warnings(w.numbers({}), a["now"]), ("an item that brings nothing", x["slot"], [(y["slot"], y["item"]["text"]) for y in got]))
# bought first, and no use any more when a better one came for another place
w = World(65, soft=.01); got = U.shopping(w, {"A": [thing(1, 0, 0, 10)], "B": [thing(3, 0, .1, 10)]}, w.numbers({}), 9); check([x["slot"] for x in got] == ["B"] and got[0]["paid"] == 3, ("the ring for the resistance that the belt brings anyway", [(x["slot"], x["paid"]) for x in got]))
# a body armour makes him 1% slower: boots as fast as his own are still as fast
w = World(); w.slow = {"vest": .01}; got = U.shopping(w, {"Body Armour": [thing(1, .3, 0, 0, "vest")], "Boots": [thing(3, .2)]}, w.numbers({}), 9, speeds={"Boots": 20}); check(len(got) == 2 and not any(x["bad"] for x in got), [(x["slot"], x["bad"]) for x in got])
w = World(); w.slow = {"boot": .05}; got = U.shopping(w, {"Boots": [thing(3, .2, 0, 0, "boot")]}, w.numbers({}), 9, speeds={"Boots": 20}); check(got == [], "slower boots aren't bought")
# why a place isn't on the list, and what couldn't be counted
odd = dict(thing(1, .9), text="?"); told = {}; w = World()
got = U.shopping(w, {"A": [thing(5, .4)], "B": [thing(8, .2), thing(50, .9)], "C": [thing(1, -.1)], "D": [thing(None, .9), odd], "E": [], "F": [thing(90, .9)], "G": [thing(None, .9), thing(2, -.1)]}, w.numbers({}), 9, told=told)
check([x["slot"] for x in got] == ["A"] and told == {"tried": 4, "odd": 3, "rest": {"B": "money", "C": "no", "D": "odd", "E": "none", "F": "none", "G": "no"}}, ("no money left, none better, can't be counted, nobody sells one", told))
# how good is it: against the very best choice of made-up markets like the real one (prices from 0.05 to 60 Divine, the dear ones only somewhat better). Two
# rings, or two weapons of a kind, choose from the same items
def markets(rounds, shared):
    random.seed(5); out = []
    for _round in range(rounds):
        market = {}
        for slot in "ABCDEFGHI":
            top = random.uniform(.05, .45); market[slot] = [thing(round(p, 2), round(top * (1 - math.exp(-(.6 + random.random()) * (p + .3) ** .5)) * random.uniform(.6, 1), 4)) for p in (10 ** random.uniform(-1.3, 1.8) for _i in range(10))]
        for one, two in shared: market[one] = market[two] = market[one] + market[two]
        money = 10 ** random.uniform(0, 2); w = World(); got = U.shopping(w, market, w.numbers({}), money); paid = sum(x["item"]["price"] for x in got)
        check(paid <= money + 1e-9 and (not got or abs(got[-1]["paid"] - paid) < 1e-9) and len({x["item"]["text"] for x in got}) == len(got), (paid, money, [x["item"]["text"] for x in got]))
        steps = 400; best = [0.0] * (steps + 1)                         # the best sum for each amount: every place, one item or none
        worth = lambda *ts: (sum(t["price"] for t in ts), sum(math.log(1 + float(t["text"].split("/")[0])) for t in ts))
        choices = [[worth(t) for t in market[x]] for x in market if not any(x in pair for pair in shared)] + \
            [[worth(t) for t in market[one]] + [worth(t, u) for i, t in enumerate(market[one]) for u in market[one][:i]] for one, _two in shared]
        for items in choices:
            fit = [(math.ceil(p / money * steps), g) for p, g in items if p <= money]
            best = [max([best[m]] + [best[m - c] + g for c, g in fit if c <= m]) for m in range(steps + 1)]
        out.append(worth(*(x["item"] for x in got))[1] / best[-1] if best[-1] else 1.0)
    return min(out), sum(out) / len(out)
for rounds, shared in ((100, ()), (60, (("A", "B"), ("C", "D")))):
    low, mean = markets(rounds, shared); check(low > 0.96 and mean > 0.995, ("against the best possible: worst and average", shared, round(low, 3), round(mean, 4)))
    print("budget plan against the best possible:", shared, round(low, 3), round(mean, 4))
# each plan sees ten of the fifty for sale. The items of the one before stay in the game, so with as much money, or more, the next one is never worse
random.seed(11); worse = 0
for _round in range(60):
    market = {s: [thing(round(10 ** random.uniform(-1.3, 1.3), 2), round(random.uniform(.02, .45), 4), 0, random.choice((0, 0, 8))) for _i in range(50)] for s in "ABCDEF"}
    some = lambda: {s: random.sample(x, 10) for s, x in market.items()}; w, money = World(random.choice((70, 75))), 10 ** random.uniform(.3, 1.3); value = U.valuer(w.numbers({}))
    worth = lambda got: value(got[-1]["item"]["new"]) if got else 0.0
    one = U.shopping(w, some(), w.numbers({}), money); had = {x["slot"]: x["item"] for x in one}; two = some(); more = money * random.uniform(1, 1.3)
    alone = U.shopping(w, two, w.numbers({}), more); worse += worth(alone) < worth(one) - U.LEAST
    both = U.shopping(w, {s: x + [y for at, y in had.items() if at == s] for s, x in two.items()}, w.numbers({}), more, start=had)
    check(worth(both) >= worth(one) - U.LEAST - 1e-9, ("more money, a worse plan", money, more, worth(one), worth(alone), worth(both)))
check(worse > 3, ("without them it often was", worse))

# a listed item as the player reads it, not as a file
text = "Rarity: Rare\nEagle Band\nPrismatic Ring\nItem Level: 81\nQuality: 20\nSockets: S S\nLevelReq: 60\nImplicits: 2\n{enchant}{rune}+12% to Fire Resistance\n+7% to all Elemental Resistances\n{fractured}Adds 18 to 29 Fire damage to Attacks\n{desecrated}+30 to Intelligence\nCorrupted"
check(U.readable(text) == "Eagle Band\nPrismatic Ring\nItem level 81, requires level 60\nQuality +20%, 2 sockets\n\nRune: +12% to Fire Resistance\n+7% to all Elemental Resistances\n\nAdds 18 to 29 Fire damage to Attacks (fractured)\n+30 to Intelligence (desecrated)\nCorrupted", U.readable(text))
check(U.readable("Rarity: Rare\nX\nIron Ring\nItem Level: 5\nImplicits: 0\n+5 to Strength") == "X\nIron Ring\nItem level 5\n\n+5 to Strength" and U.readable("Rarity: Rare\nY\nPlate Belt\nArmour: 150\nCharm Slots: 2\nItem Level: 9\nImplicits: 0") == "Y\nPlate Belt\nArmour 150, Charm Slots 2\nItem level 9", (U.readable("Rarity: Rare\nY\nPlate Belt\nArmour: 150\nCharm Slots: 2\nItem Level: 9\nImplicits: 0"),))

# listed items on the build
mods = lambda *l, **k: dict({"rarity": "Rare", "name": "Doom Loop", "typeLine": "Topaz Ring", "baseType": "Topaz Ring", "ilvl": 80, "explicitMods": [{"description": x} for x in l]}, **k)
good = mods("+60 to maximum Life", "+10 to Intelligence", "+30% to Fire Resistance", "+20% to Cold Resistance", "Adds 5 to 50 Lightning damage to Spells", "40% increased Lightning Damage", name="Good Loop")
dumb = mods("+80 to maximum Life", "+30% to Fire Resistance", "+20% to Cold Resistance", "Adds 5 to 60 Lightning damage to Spells", "50% increased Lightning Damage", name="Dumb Loop")
found = [U.listing(sale(x, n), div) for x, n in ((dumb, 1), (good, 2), (dict(good, name="Boot", typeLine="Rawhide Boots", baseType="Rawhide Boots"), 1), (mods("Nobody knows this", "+20 to Intelligence", "+30% to Fire Resistance", "+20% to Cold Resistance", name="Odd Loop"), 4))]
high = "Rarity: UNIQUE\nBig Loop\nTopaz Ring\nItem Level: 84\nLevelReq: 85\nImplicits: 0\n+99 to maximum Life\n+10 to Intelligence\n+30% to Fire Resistance\n+25% to Cold Resistance"
one = U.rate(ask, "Ring 1", [{"text": high}, {"text": high.replace("85", "80")}], now, {}); check([x["bad"] for x in one] == [[], ["It needs level 85: you are 80."]], ("a unique he can't wear yet", [x["bad"] for x in one]))
his = {x["slot"]: x for x in U.plan(ask, dict(job, guide={"Ring 1": {"text": high, "name": "Big Loop", "base": "Topaz Ring", "rarity": "unique"}}))}["Ring 1"]["guide"]; check(his["bad"][:1] == ["It needs level 85: you are 80."] and "score" not in his, his)
out = U.rate(ask, "Ring 1", found, now, {})
check([x["name"] for x in out] == ["Good Loop", "Odd Loop", "Dumb Loop"] and out[0]["bad"] == [] and out[0]["damage"] > 0 and out[1]["unread"] == ["Nobody knows this"] and "6 Intelligence short" in out[2]["bad"][0], [(x["name"], x["bad"], x["damage"]) for x in out])
check([x["lost"] for x in out] == [[], [], []], [x["lost"] for x in out])
check(out[2]["score"] > out[0]["score"] and "Good Loop" in out[0]["raw"] and U.best_value(out)["name"] == "Good Loop", "the best one breaks something: it goes last")
check(U.rate(ask, "Ring 1", [found[1]], now, {}, locks=["+70 to maximum Life"])[0]["bad"] == ["It doesn't have what you want to keep: +70 to maximum Life."] and U.rate(ask, "Ring 1", [], now, {}) == [], "a line he keeps, and nothing found")
S_ = ask("slots", {}); check(S_["passives"] == {"Str": 0, "Dex": 6, "Int": 0}, S_["passives"])
spare = U.spare_passives(now, S_["slots"]["Ring 1"]["bare"], R["needs"], S_["passives"]); check(spare == {"Int": "Dex"}, spare)
check(U.spare_passives(now, S_["slots"]["Ring 1"]["bare"], R["needs"], S_["passives"], {"Dex": round(now["Dex"])}) == {} and U.spare_passives(now, S_["slots"]["Ring 1"]["bare"], R["needs"], {"Dex": 1}) == {}, "not when he wants that Dexterity, or has too few passives")
was = dict(now, ReqInt=140); f = U.fix(ask, "Ring 1", out[2]["raw"], was, dict(out[2]["new"], ReqInt=140), spare); check(f and f["n"] == 1, ("he was 3 short before: one passive is enough to be no worse off", f and f["n"]))
f = U.fix(ask, "Ring 1", out[2]["raw"], now, out[2]["new"], spare); check(f and (f["n"], f["from"], f["to"]) == (2, "Dex", "Int") and EN.warnings(now, f["new"]) == [] and f["new"]["Dex"] < now["Dex"], f and (f["n"], f["from"], f["to"]))
check(ask("slots", {})["now"] == S_["now"], "the passives are as before afterwards")
F_ = [dict(out[2], fix=f, score=9)]; again = U.fixed_again(F_, now, {}, "damage")
check([round(x["score"], 6) for x in again] == [round(U.valuer(now, {}, "damage")(f["new"]) - U.valuer(now, {}, "damage")(now), 6)] and U.fixed_again(F_, now, {"Dex": round(now["Dex"])}) == [] and U.fixed_again(F_, now, {}, locks=["+99 to Spirit"]) == [], ("still there after another wish, gone when it doesn't fit any more", again))
check(U.fix(ask, "Ring 1", out[0]["raw"], now, out[0]["new"], spare) is None and U.fix(ask, "Ring 1", out[2]["raw"], now, out[2]["new"], {}) is None, "nothing to fix, or no way to")
none = U.rate(ask, "Ring 1", [U.listing(sale(mods("+5 to maximum Life", name="Bad Loop")), div)], now, {})[0]; check(U.fix(ask, "Ring 1", none["raw"], now, none["new"], spare) is None, "resistances are missing, too: passives don't help")
# he got it
mine = U.wear(own, "Ring 1", out[0]["raw"]); again = ask("load", {"xml": mine}); check(again["slots"]["Ring 1"]["name"].startswith("Good Loop") and abs(EN.damage(again["now"]) - EN.damage(out[0]["new"])) < 0.01 * EN.damage(again["now"]), "put on: the numbers it promised")
# the anointed passive goes on a new amulet, what a Vaal Orb put on the old one doesn't, and a listed one's own stays when it has to
charm = "Rarity: RARE\nMind Charm\nAmber Amulet\nItem Level: 80\nImplicits: 3\n{enchant}Allocates Unnatural Resilience\n{enchant}+30 to Strength\n+12 to Strength\n+124 to Intelligence\nCorrupted"
ask("load", {"xml": U.wear(NEW, "Amulet", charm)}); A_ = ask("slots", {})["slots"]["Amulet"]
check(A_["item"]["passive"] == ["Allocates Unnatural Resilience"] and A_["item"]["own"] == ["+12 to Strength"] and A_["bare"]["Str"] == A_["empty"]["Str"] and A_["bare"]["FireResistTotal"] > A_["empty"]["FireResistTotal"], ("the passive, not the Strength", A_["item"], A_["bare"]["Str"], A_["empty"]["Str"]))
listed = lambda *own, end="": "Rarity: RARE\nNew One\nAmber Amulet\nItem Level: 80\nImplicits: %d\n" % len(own) + "".join("{enchant}%s\n" % l for l in own) + "+50 to maximum Life" + end
raws = lambda *t: [[l for l in x["raw"].split("\n") if l.startswith("{enchant}")] for x in ask("try", {"slot": "Amulet", "items": list(t)})["each"]]
check(raws(listed(), listed("Allocates Molten Carapace"), listed("+20 to Dexterity", end="\nCorrupted")) == [["{enchant}Allocates Unnatural Resilience"]] * 2 + [["{enchant}+20 to Dexterity"]], raws(listed(), listed("Allocates Molten Carapace"), listed("+20 to Dexterity", end="\nCorrupted")))
check("+30 to Strength" in ask("gear", {})["slots"]["Amulet"]["raw"], "his own amulet stays as it is")
ask("load", {"xml": U.wear(NEW, "Amulet", charm.replace("{enchant}Allocates Unnatural Resilience\n", "").replace("Implicits: 3", "Implicits: 2"))}); check(raws(listed("Allocates Molten Carapace")) == [["{enchant}Allocates Molten Carapace"]], "his has none: a listed one keeps its own")

# above 75%: a Smith of Kitava, whose fire resistance and its maximum count for cold and lightning, too (tree 1_0: Coal Stoker, Forged in Flame), with a shield that gives 3% of it
SMITH = "Modifiers to Fire Resistance also grant Cold and Lightning Resistance at 50% of their value\nModifiers to Maximum Fire Resistance also grant Maximum Cold and Lightning Resistance"
smith = NEW.replace("</ConfigSet>", f'<CustomModifierBlock title="Smith" enabled="true">{SMITH}</CustomModifierBlock></ConfigSet>', 1)
for place, x in (("Amulet", it("Mind Charm", "Amber Amulet", "+124 to Intelligence", "+80% to Fire Resistance", "+60% to Cold Resistance", "+60% to Lightning Resistance")), ("Ring 1", it("Old Loop", "Sapphire Ring", "+40 to maximum Life", "+40% to Fire Resistance")),
                 ("Weapon 2", it("Old Wall", "Leather Buckler", "+3% to Maximum Fire Resistance", "+20% to Fire Resistance"))): smith = U.wear(smith, place, x)
r = ask("load", {"xml": smith}); hot = r["now"]; check([round(hot[k + "Resist"]) for k in U.ELEMENTS] == [78, 70, 78], [hot[k + "Resist"] for k in U.ELEMENTS])
J = dict(job, worn=r["slots"], guide={}, now=hot); S_ = {x["slot"]: x for x in U.plan(ask, J)}
check(S_["Weapon 2"]["needs"] == {"MaxFire": 3, "Fire": 18} and S_["Ring 1"]["needs"] == {"Fire": 38} and S_["Ring 1"]["along"] and S_["Weapon 2"]["along"], ("one line of fire brings all three", S_["Weapon 2"]["needs"], S_["Ring 1"]["needs"]))
check([(x.name, x.least) for x in S_["Weapon 2"]["keep"]] == [("Maximum Fire Resistance", 3), ("Fire Resistance", 20)] and "40% comes from this item" in S_["Ring 1"]["why"][0][2] and not by["Ring 1"]["along"], ("a little more of it on the new one", [(x.name, x.least) for x in S_["Weapon 2"]["keep"]], S_["Ring 1"]["why"]))
check(len(U.needs(hot, ask("slots", {})["slots"]["Weapon 2"]["bare"])) > 2 and [w[0] for w in S_["Weapon 2"]["why"]] == ["MaxFire", "Fire"] and S_["Weapon 2"]["bad"] == [] and S_["Weapon 2"]["cant"] == set(), S_["Weapon 2"]["why"])
low = {x["slot"]: x for x in U.plan(ask, dict(J, goals={k: 75 for k in U.ELEMENTS}))}; check("MaxFire" not in low["Weapon 2"]["needs"] and low["Weapon 2"]["score"] >= S_["Weapon 2"]["score"], ("75% is enough for him", low["Weapon 2"]["needs"]))
wall = it("New Wall", "Leather Buckler", "+99 to maximum Life", "+25% to Fire Resistance"); lost = U.rate(ask, "Weapon 2", [{"text": wall}], hot, {})[0]
check(lost["bad"][0] == "Your fire resistance falls from 78% to 75%: its maximum gets lower." and U.rate(ask, "Weapon 2", [{"text": wall}], hot, {k: 75 for k in U.ELEMENTS})[0]["bad"] == [], ("a shield without the maximum", lost["bad"]))
check(U.rate(ask, "Weapon 2", [{"text": wall + "\n+3% to Maximum Fire Resistance"}], hot, {})[0]["bad"] == [], "and one with it")
kept = {x["slot"]: x for x in U.plan(ask, dict(J, keep={"Weapon 2": ["+3% to Maximum Fire Resistance"], "Ring 1": ["+40% to Fire Resistance"]}))}
check([(s.name, s.least) for s in kept["Weapon 2"]["keep"]] == [("Maximum Fire Resistance", 3), ("Fire Resistance", 20)] and [(s.name, s.least) for s in kept["Ring 1"]["keep"]] == [("Fire Resistance", 40)] and not kept["Ring 1"]["left"], ("needed, and kept by him as well: once", [(s.name, s.least) for s in kept["Ring 1"]["keep"]]))
# a line can count more than once: Kalandra's Touch copies the other ring, and some have increased Strength
twin = NEW.replace("</ConfigSet>", '<CustomModifierBlock title="Mine" enabled="true">20% increased Strength</CustomModifierBlock></ConfigSet>', 1)
for place, x in (("Amulet", it("Mind Charm", "Amber Amulet", "+124 to Intelligence", "+100% to Fire Resistance", "+80% to Cold Resistance", "+90% to Lightning Resistance")), ("Ring 1", it("Old Loop", "Iron Ring", "+20 to Strength", "+30% to Fire Resistance", "+20% to Cold Resistance")),
                 ("Ring 2", "Rarity: UNIQUE\nKalandra's Touch\nRing\nImplicits: 0\nReflects opposite Ring")): twin = U.wear(twin, place, x)
r = ask("load", {"xml": twin}); two = r["now"]; J2 = dict(job, worn=r["slots"], guide={}, now=two, goals={"Str": round(two["Str"])}); T = {x["slot"]: x for x in U.plan(ask, J2)}; R2 = T["Ring 1"]
raw = U.needs(two, ask("slots", {})["slots"]["Ring 1"]["bare"], J2["goals"])
check(raw["Fire"] == 2 * R2["needs"]["Fire"] or raw["Fire"] == 2 * R2["needs"]["Fire"] - 1, ("half of it on the ring is enough", raw, R2["needs"])); check(raw["Str"] == 48 and R2["needs"]["Str"] == 20, (raw, R2["needs"]))
check(R2["left"] == [] and R2["bad"] == [] and "Each point of it on the item counts 2 times on your build." in " ".join(w[2] for w in R2["why"]) and "counts 2.4 times" in " ".join(w[2] for w in R2["why"]), (R2["needs"], R2["left"], R2["bad"], R2["why"]))
same = U.rate(ask, "Ring 1", [{"text": it("New Loop", "Iron Ring", *[U.NEED_TEXT[k].format(n) for k, n in R2["needs"].items()])}], two, J2["goals"])[0]; check(same["bad"] == [], ("exactly that much is enough", R2["needs"], same["bad"]))
same = U.rate(ask, "Ring 1", [{"text": it("New Loop", "Iron Ring", *[U.NEED_TEXT[k].format(n - 1) for k, n in R2["needs"].items()])}], two, J2["goals"])[0]; check(len(same["bad"]) == len(R2["needs"]), ("and one less isn't", R2["needs"], same["bad"]))
check(all(w[2].count("counts") == 0 or "that count" in w[2] for w in R["why"]) and "times on your build" not in str(by["Boots"]["why"]), "not a word about it when a point is a point")
near = twin.replace("20% increased Strength", "10% increased Strength"); near = U.wear(U.wear(near, "Ring 1", it("Old Loop", "Iron Ring", "+6 to Strength")), "Ring 2", it("Plain Loop", "Iron Ring", "+5 to maximum Life")); r = ask("load", {"xml": near}); n_ = r["now"]
R3 = {x["slot"]: x for x in U.plan(ask, dict(J2, worn=r["slots"], now=n_, goals={"Str": round(n_["Str"])}))}["Ring 1"]; check(R3["needs"]["Str"] in (6, 7) and ("times on your build" in str(R3["why"])) == (U.needs(n_, R3["bare"], {"Str": round(n_["Str"])})["Str"] != R3["needs"]["Str"]), ("only when it changes the amount", R3["needs"], R3["why"]))
# the guide's weapon needs both hands: what is in the other one goes, and the page says so
armed = U.wear(U.wear(own, "Weapon 1", it("Old Stick", "Withered Wand", "60% increased Spell Damage")), "Weapon 2", it("Old Orb", "Twig Focus", "50% increased Spell Damage")); big = "Rarity: UNIQUE\nBig Staff\nAshen Staff\nItem Level: 80\nImplicits: 0\n200% increased Spell Damage"
r = ask("load", {"xml": armed}); H_ = {x["slot"]: x for x in U.plan(ask, dict(job, worn=r["slots"], now=r["now"], guide={"Weapon 1": {"text": big, "name": "Big Staff", "base": "Ashen Staff", "rarity": "unique"}}))}["Weapon 1"]
check(H_["guide"]["hand"] == "Old Orb, Twig Focus" and by["Belt"]["guide"]["hand"] is None and H_["guide"]["text"] == big, H_["guide"])
got = U.rate(ask, "Weapon 1", [{"text": big}, {"text": it("New Stick", "Withered Wand", "90% increased Spell Damage")}], r["now"], {}); check(sorted((x["hand"] or "", "Staff" in x["raw"]) for x in got) == [("", False), ("Old Orb, Twig Focus", True)], [x["hand"] for x in got])
import poe2_why as W
for text, dress, new in ((H_["guide"]["text"], False, H_["guide"]["new"]), (H_["text"], True, H_["new"])):
    one = W.answer(ask, {"slot": "Weapon 1", "text": text, "dress": dress}); check(one["with"] == new, ("the arrow explains the numbers of the list", one["damage"], EN.verdict(r["now"], new)))
ask("load", {"xml": own}); one = [W.answer(ask, {"slot": s, "text": x["text"], "dress": True}) for s, x in by.items() if x["new"]]; check([x["with"] for x in one] == [x["new"] for x in by.values() if x["new"]] and len(one) > 2, "and so in every place")
ask("load", {"xml": own})
r = ask("raise", {"kind": "Fire"}); check(any(x["name"] == "Soul Core of Puhuarte" for x in r["sockets"]) and all(not x["line"].startswith("-") for x in r["sockets"] + r["passives"]) and ask("raise", {"kind": "Chaos"})["sockets"] == [], r)

# ---- the page in the real window, in the Safe edition; then started again with what it saved, in the Full one (Linux with Xvfb, GitHub's Windows machine)
import subprocess, own_screen
screen = own_screen.before("1300x1000"); left = "no screen for it" if screen is None else ""
folder = tempfile.mkdtemp()
for edition, more in (("safe", []), ("full", ["again"])) if not left else ():
    r = subprocess.run(screen + [sys.executable, os.path.join(ROOT, "tests", "window_upgrades.py"), folder] + more, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=400,
                       env=dict(os.environ, POE2ROLLER_EDITION=edition))
    check(r.returncode == 0, ("the window", edition, (r.stdout + r.stderr)[-1500:])); left = left or ("" if "window ok" in r.stdout else r.stdout.strip())
print(f"smoke_upgrades: {checks} checks OK" + (f" (without the window: {left})" if left else ""))
