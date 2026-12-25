"""The damage and survivability check (poe2_engine.py): the numbers against the ones Path of Building itself saved, items, lines, ranking, the
process. The two builds in tests/builds were made with the official versions 0.26.0 and 0.27.0. Without the library "lupa" only the words and
the code are checked. Usage: python tests/smoke_engine.py"""
import json, os, sys, threading, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.dont_write_bytecode = True
import poe2_engine as EN
import poe2_build as BD
checks = 0
def check(ok, what):
    global checks
    checks += 1
    if not ok:
        print("FAILED:", what); sys.exit(1)
read = lambda n: open(os.path.join(ROOT, "tests", "builds", n), encoding="utf-8").read()
OLD, NEW = read("spark_026.xml"), read("spark_027.xml")
check(BD.Build(OLD).cls == "Ranger", ("no ascendancy yet: the class", BD.Build(OLD).cls))

# ---- words
check(EN.percent(None) == "unknown" and EN.percent(0.01) == "no change" and EN.percent(4.21) == "+4.2%" and EN.percent(-1.06) == "-1.1%" and EN.percent(1234.4) == "+1,234%", "percent")
check(EN.damage({"CombinedDPS": 50, "TotalDPS": 40}) == 50 and EN.damage({"TotalDPS": 40, "AverageDamage": 9}) == 40 and EN.damage({"MinionDPS": 7, "CombinedDPS": 1}) == 7 and EN.damage({}) == 0, "one damage number")
check(EN.verdict({"TotalEHP": 100}, {"TotalEHP": 110}) == (None, EN.change(110, 100)), "a build without damage has none to compare: unknown, never 0")
now = {"Life": 1000, "FireResist": 75, "MissingFireResist": 0, "ColdResist": 80, "MissingColdResist": 0, "Str": 100, "ReqStr": 90, "SpiritUnreserved": 5, "EffectiveMovementSpeedMod": 1.2}
new = dict(now, Life=1050.4, FireResist=61, MissingFireResist=14, ColdResist=79, MissingColdResist=1, Str=80, SpiritUnreserved=-25, EffectiveMovementSpeedMod=1.25)
check(EN.rows(now, new) == [("Life", 1000, 1050, ""), ("Fire resistance", 75, 61, "%"), ("Cold resistance", 80, 79, "%"), ("Strength", 100, 80, ""), ("Movement speed", 20, 25, "%")], EN.rows(now, new))
w = EN.warnings(now, new)
check(len(w) == 4 and "61% (14% under the cap)" in w[0] and "79% (1% under the cap)" in w[1] and "10 Strength short" in w[2] and "25 Spirit short" in w[3], w)
check(EN.warnings(now, now) == [] and EN.warnings(dict(now, FireResist=20), dict(now, FireResist=40)) == [], "nothing lost, or getting better: no warning")
# what the player wants to have at least: a resistance of 82%, some to spare over the cap, chaos resistance, more Strength than his gear needs, free Spirit
hot = {"FireResist": 82, "MissingFireResist": 0, "FireResistTotal": 100, "ChaosResist": 60, "MissingChaosResist": 15, "Str": 210, "ReqStr": 90, "SpiritUnreserved": 40}
less = dict(hot, FireResist=78, MissingFireResist=0, FireResistTotal=95)
check(EN.highest(hot, "Fire") == 82 and EN.highest(hot, "Chaos") == 75, "the build's own maximum")
check(EN.warnings(hot, less) == ["Your fire resistance falls from 82% to 78%: its maximum gets lower."] and EN.warnings(hot, less, {"Fire": 82}) == ["Your fire resistance falls to 78% (4% under your goal)."], (EN.warnings(hot, less), EN.warnings(hot, less, {"Fire": 82})))
check(EN.warnings(hot, less, {"Fire": 75}) == [] and EN.warnings(less, hot) == [] and EN.warnings(dict(hot, FireResist=60, MissingFireResist=22), dict(hot, FireResist=60, MissingFireResist=15)) == [], "75% is enough for him, a higher one, or a maximum he doesn't reach anyway")
check(EN.warnings(hot, dict(hot, FireResistTotal=90), {"spare": 15}) == ["Only 8% spare fire resistance is left, you want 15%."] and EN.warnings(hot, dict(hot, FireResistTotal=98), {"spare": 15}) == []
      and EN.warnings(dict(hot, FireResistTotal=85), dict(hot, FireResistTotal=90), {"spare": 15}) == [], "to spare: only when it gets worse")
check(EN.warnings(hot, dict(hot, ChaosResist=40, MissingChaosResist=35)) == [] and "40% (15% under your goal)" in EN.warnings(hot, dict(hot, ChaosResist=40, MissingChaosResist=35), {"Chaos": 55})[0], "chaos only when he wants it")
check(EN.warnings(hot, dict(hot, Str=190), {"Str": 200}) == ["You'd be 10 Strength under your goal of 200."] and EN.warnings(hot, dict(hot, Str=190)) == [] and "10 Strength short for your gear" in EN.warnings(hot, dict(hot, Str=80), {"Str": 200})[0], "attributes")
check(EN.warnings(hot, dict(hot, SpiritUnreserved=10), {"Spirit": 30}) == ["Only 10 Spirit is left free, you want 30."] and EN.warnings(hot, dict(hot, SpiritUnreserved=10)) == [], "free Spirit")
check(EN.warnings(dict(hot, FireResist=70), dict(hot, FireResist=75), {"Fire": 82}) == [], "still under his goal, but better than before: no warning")
check(EN.middle("+(100-119) to maximum Life") == "+110 to maximum Life" and EN.middle("Adds (1-4) to (60-71) Lightning damage to Attacks") == "Adds 3 to 66 Lightning damage to Attacks"
      and EN.middle("(1.5-2.5)% x / +(3-3) y") == "2% x\n+3 y" and EN.middle("20% increased Movement Speed") == "20% increased Movement Speed", "the middle of a mod's rolls")

# ---- the campaign's rewards
Q = EN.quests()
check(len(Q) == 17 and ["questAct 1FreythornKing In The Mists", "+30 to Spirit"] in Q, Q[:3])
moved = EN.carry_over(OLD, Q)
check("+30 to Spirit" in moved and "5% increased maximum Life" in moved and moved.count('title="Campaign"') == 1, "an older code gets them")
off = OLD.replace("<ConfigSet ", '<ConfigSet ', 1)
i = off.index(">", off.index("<ConfigSet ")) + 1
off = off[:i] + '<Input name="questAct 1FreythornKing In The Mists" boolean="false"/><Input name="questAct 4Halls Of The DeadNgamahu\'s Test" string="+5% to Fire Resistance"/>' + off[i:]
moved2 = EN.carry_over(off, Q)
check(moved2.count("+30 to Spirit") == moved.count("+30 to Spirit") - 1 and "+5% to Fire Resistance" in moved2, "a cleared box doesn't count, a picked reward does")

if EN.missing() == "library":
    print(f"smoke_engine: {checks} checks OK (the engine itself not run: no lupa)"); sys.exit(0)

# ---- the engine, in its own process
e = EN.Engine(); box = {}
def ask(f, *a, wait=90):
    ev = threading.Event(); f(*a, lambda r, err: (box.__setitem__("r", (r, err)), ev.set()))
    check(ev.wait(wait), ("no answer", a[:1])); return box["r"]
def loaded(xml, saved=None):
    ev = threading.Event(); e.load(xml, lambda r, err: (box.__setitem__("r", (r, err)), ev.set()), BD.Build(xml).stats if saved is None else saved)
    check(ev.wait(90), "no answer to load"); r, err = box["r"]; check(not err, err); return r
for name, xml in (("0.26", OLD), ("0.27", NEW)):
    r, saved = loaded(xml), BD.Build(xml).stats
    n, apart = EN.check(saved, r["now"])
    check(n >= 7 and apart == [], (name, "the same numbers as Path of Building", n, apart))
    check(abs(EN.damage(r["now"]) - saved["TotalDPS"]) < 0.01 * saved["TotalDPS"], (name, EN.damage(r["now"]), saved["TotalDPS"]))
check("Campaign" not in e.build[1]["xml"], "a code from 0.27 that has no rewards stays without")
check(loaded(OLD)["now"]["Spirit"] == 100 and "Campaign" in e.build[1]["xml"], "an older one gets them")
check(loaded(OLD, {})["now"]["Spirit"] == 100, "a code without numbers, level 80: the campaign is over")
check(loaded(OLD.replace('level="80"', 'level="30"', 1), {})["now"]["Spirit"] == 0, "level 30: it isn't")
r = loaded(OLD)
check(e.version == "0.27.0" and set(r["slots"]) == {"Ring 1", "Boots"} and r["slots"]["Ring 1"]["base"] == "Sapphire Ring" and r["level"] == 80, r)
check(EN.check({"Life": 1000}, {"Life": 1200}) == (1, [("Life", 1000, 1200)]) and EN.check({}, {}) == (0, []), "says when they are apart")
ring = lambda *mods, base="Topaz Ring": ("Item Class: Rings\nRarity: Rare\nDoom Loop\n" + base + "\n--------\nRequires: Level 60\n--------\nItem Level: 80\n--------\n{ Implicit Modifier }\n+30(20-30)% to Lightning Resistance (implicit)\n--------\n"
                                         + "\n".join('{ Prefix Modifier "X" (Tier: 1) — Life }\n' + m for m in mods) + "\n")
loaded(OLD)
a, err = ask(e.ask, "item", {"text": ring("+110(100-119) to maximum Life")})
check(not err and [p["slot"] for p in a["places"]] == ["Ring 1", "Ring 2"], (err, a and a["places"]))
one, two = a["places"]
check("Old Loop" in one["old"] and two["old"] == "", "what it replaces, and the free place")
d, s = EN.verdict(a["now"], two["new"])
check(abs(d) < 0.01 and s > 5 and [x for x in EN.rows(a["now"], two["new"]) if x[0] == "Life"][0][2] - round(a["now"]["Life"]) > 100, (d, s))
check(EN.verdict(a["now"], one["new"])[0] < -5, "without the old ring's lightning damage the Spark does less")
check([x for x in EN.rows(a["now"], one["new"]) if x[0] == "Cold resistance"][0][1:3] == (-25, -50), EN.rows(a["now"], one["new"]))
a, err = ask(e.ask, "item", {"text": "Item Class: Boots\nRarity: Rare\nDoom Tread\nRawhide Boots\n--------\nItem Level: 80\n--------\n10% increased Movement Speed\n"})
check([p["slot"] for p in a["places"]] == ["Boots"] and ("Movement speed", 20, 10, "%") in EN.rows(a["now"], a["places"][0]["new"]), a["places"])
a, err = ask(e.ask, "item", {"text": "Item Class: Stackable Currency\nRarity: Currency\nChaos Orb\n--------\nStack Size: 1/20\n"})
check(not err and a["places"] == [] , "not something to wear")
a, err = ask(e.ask, "item", {"text": "hello"}); check(not err and a["places"] == [], "not an item")
# ---- each line of a worn item
a, err = ask(e.ask, "lines", {"slot": "Ring 1"})
got = {l["line"]: EN.verdict(l["new"], a["now"]) for l in a["lines"]}
check(len(got) == 3 and got["30% increased Lightning Damage"][0] > 10 and abs(got["30% increased Lightning Damage"][1]) < 0.01 and got["+40 to maximum Life"][1] > 1 and abs(got["+40 to maximum Life"][0]) < 0.01, got)
check(ask(e.ask, "lines", {"slot": "Belt"})[0]["lines"] == [], "nothing worn there")
# ---- what to look for
import poe2_affixes as AX, poe2_guide as G
P, X = AX.ModPool(), AX.ModExtra()
st = EN.stats_for(G.Pool(P.data["Rings"]["Sapphire Ring"], 82), X.names)
check(len(st) > 20 and len({(x[0], x[1]) for x in st}) == len(st) and any(x[3].startswith("+(120-139) to maximum Life") for x in st), "every stat once, at its best tier")
low = EN.stats_for(G.Pool(P.data["Rings"]["Sapphire Ring"], 20), X.names)
check(not any("(120-139) to maximum Life" in x[3] for x in low), "never a tier the item level can't roll")
for slot in ("Ring 1", "Ring 2"):
    a, err = ask(e.ask, "worth", {"slot": slot, "base": "Rarity: RARE\nNew Item\nSapphire Ring\nItem Level: 82\nImplicits: 0", "lines": [EN.middle(x[3]) for x in st]})
    check(not err and len(a["worth"]) == len(st), err)
    dmg, ehp = (EN.ranking(a["now"], a["worth"], st, k) for k in (0, 1))
    check(dmg == sorted(dmg, key=lambda x: -x[0]) and any("Lightning Damage" in x[4] for x in dmg[:4]) and any("Resistance" in x[4] or "maximum Life" in x[4] for x in ehp[:3]), (slot, dmg[:3], ehp[:3]))
    check(not any("Attacks" in x[4] for x in dmg), "a spell build gets no attack damage")
# ---- the Upgrades page's questions
loaded(OLD); base = a["now"]
a, err = ask(e.ask, "slots", {"guide": {"Ring 2": ring("+110(100-119) to maximum Life"), "Belt": ring("+5 to Strength")}, "bases": {"Amulet": "Amber Amulet"}})
check(not err and {"Ring 1", "Ring 2", "Boots", "Belt", "Amulet", "Weapon 1"} <= set(a["slots"]) and "Ring 3" not in a["slots"], (err, a and sorted(a["slots"])))
S = a["slots"]
check(S["Ring 1"]["item"]["name"].startswith("Old Loop") and len(S["Ring 1"]["item"]["lines"]) == 3 and S["Ring 1"]["item"]["rarity"] == "RARE" and "item" not in S["Ring 2"], S["Ring 1"].get("item"))
check(S["Ring 1"]["bare"]["Life"] < a["now"]["Life"] and S["Ring 1"]["base"]["ColdResistTotal"] > S["Ring 1"]["bare"]["ColdResistTotal"] == S["Ring 1"]["empty"]["ColdResistTotal"], "without the item, on a bare base, and with the base's own line")
check(S["Ring 2"]["guide"]["Life"] > a["now"]["Life"] and "guide" not in S["Belt"] and S["Amulet"]["base"]["Str"] > S["Amulet"]["bare"]["Str"], "the guide's item in its place, and only where it can be worn")
check(set(a["passives"]) == {"Str", "Dex", "Int"} and a["now"]["FireResist"] + a["now"]["MissingFireResist"] == 75, a["passives"])
a, err = ask(e.ask, "rolls", {"slot": "Ring 1", "base": "Topaz Ring", "with": ["+30 to maximum Life"], "lines": ["+50 to maximum Life", "+20% to Fire Resistance", "nonsense without any meaning"]})
check(not err and a["each"][0]["Life"] > a["now"]["Life"] and a["each"][1]["FireResistTotal"] == a["now"]["FireResistTotal"] + 20 and a["each"][2]["Life"] == a["now"]["Life"], err)
a, err = ask(e.ask, "try", {"slot": "Ring 1", "items": [ring("+110(100-119) to maximum Life"), ring("Something nobody knows about"), "hello", ring("+5 to Strength").replace("Rings", "Boots").replace("Topaz Ring", "Rawhide Boots")]})
check(not err and [bool(x) for x in a["each"]] == [True, True, False, False] and a["each"][1]["left"] == ["Something nobody knows about"] and a["each"][0]["name"].startswith("Doom Loop"), (err, a and a["each"]))
odd, line = "Rarity: RARE\nOdd Loop\nTopaz Ring\nItem Level: 80\nImplicits: 1\nYour Strikes are Holyflame Boosted\n+5 to Strength", ["Your Strikes are Holyflame Boosted"]      # what the base itself does
a2, err = ask(e.ask, "try", {"slot": "Ring 1", "items": [odd]}); check(not err and (a2["each"][0]["left"], a2["each"][0]["lost"]) == (line, []), (err, a2 and a2["each"][0]))
a2, err = ask(e.ask, "item", {"text": odd}); check(not err and a2["left"] == line, (err, a2 and a2["left"]))
import poe2_upgrades as U
# a budget plan asks about a build with several new items on: the same numbers as with them in the file, and afterwards nothing is left of it
plain, err = ask(e.ask, "try", {"slot": "Ring 1", "items": [odd]}); life, more = ring("+110(100-119) to maximum Life"), ring("+50(40-59) to maximum Life", "+20(17-20)% to Fire Resistance")
tried, err = ask(e.ask, "try", {"slot": "Ring 1", "items": [life, odd]}); on, belt = {"Ring 2": tried["each"][0]["raw"]}, "Rarity: RARE\nNew Cord\nPlate Belt\nItem Level: 80\nImplicits: 0\n+80 to maximum Life\n+15% to Cold Resistance"
got, err = ask(e.ask, "try", {"slot": "Ring 1", "items": [more, odd], "worn": dict(on, Belt=belt)}); check(not err and got["now"]["Life"] > plain["now"]["Life"] + 100 and got["each"][0]["new"]["Life"] > got["each"][1]["new"]["Life"], (err, got and got["now"]["Life"], plain["now"]["Life"]))
less, err = ask(e.ask, "try", {"slot": "Ring 1", "items": [more], "worn": on}); check(not err and got["now"]["Life"] > less["now"]["Life"] > plain["now"]["Life"], "one of the two is off again")
back, err = ask(e.ask, "try", {"slot": "Ring 1", "items": [odd]}); g, err = ask(e.ask, "gear", {}); check(back["now"] == plain["now"] and back["each"] == plain["each"] and "New Cord" not in str(g) and "Ring 2" not in g["slots"], ("a question without a plan: the player's own gear", {k: (v, plain["now"].get(k)) for k, v in back["now"].items() if v != plain["now"].get(k)}))
both = loaded(U.wear(U.wear(OLD, "Ring 2", on["Ring 2"]), "Belt", belt))["now"]; loaded(OLD); check({k: v for k, v in both.items() if abs(v - got["now"].get(k, 0)) > 1e-6 * max(1, abs(v))} == {}, ("the same as with both in the file", {k: (v, got["now"].get(k)) for k, v in both.items() if v != got["now"].get(k)}))
loaded(U.wear(OLD, "Ring 1", odd)); a2, err = ask(e.ask, "try", {"slot": "Ring 1", "items": [odd, ring("+5 to Strength")]})
check(not err and [(x["left"], x["lost"]) for x in a2["each"]] == [([], []), ([], line)], ("the same line on both is no difference, and what he'd lose isn't counted either", err, a2 and [(x["left"], x["lost"]) for x in a2["each"]])); loaded(OLD)
# what a new item takes away without a number showing it: charm slots, and the skill that a sceptre gives
cord = lambda n, *l: "\n".join([f"Rarity: RARE\nCord of {n}\nLinen Belt\nItem Level: 80\nImplicits: {1 if n else 0}"] + ([f"Has {n} Charm Slot{'s' if n > 1 else ''}"] if n else []) + ["+50 to maximum Life", *l])
lost = lambda place, worn, *items: (loaded(U.wear(OLD, place, worn)), [x and x["lost"] for x in ask(e.ask, "try", {"slot": place, "items": list(items)})[0]["each"]])[1]
got = lost("Belt", cord(3), cord(1), cord(3), cord(0)); check(got == [["2 of your 3 charm slots"], [], ["all of your 3 charm slots"]], got); got = lost("Belt", cord(1), cord(2), cord(0)); check(got == [[], ["your charm slot"]], got)
rod = lambda base, skill: f"Rarity: RARE\nRod\n{base}\nItem Level: 80\nImplicits: 1\nGrants Skill: Level 15 {skill}\n+50 to maximum Mana"
got = lost("Weapon 1", rod("Rattling Sceptre", "Skeletal Warrior Minion"), rod("Rattling Sceptre", "Skeletal Warrior Minion"), rod("Stoic Sceptre", "Discipline")); check(got[0] == [] and len(got[1]) == 1 and got[1][0].startswith("the skill ") and "Skeletal Warrior" in got[1][0], got); loaded(OLD)
check("Topaz Ring" in a["each"][0]["raw"] and a["each"][0]["raw"].startswith("Rarity: RARE") and a["each"][0]["base"] == "Topaz Ring", "its text for a build")
a, err = ask(e.ask, "raw", {"text": ring("+110(100-119) to maximum Life")}); check(not err and a["name"].startswith("Doom Loop") and a["type"] == "Ring", (err, a))
import poe2_pobcraft as PC
back = PC.PobItem("Ring 1", a["raw"]); check(back.name == "Doom Loop" and back.base == "Topaz Ring" and [t for t, _f in back.mods] == ["+110 to maximum Life"], (back.name, back.base, back.mods))
a, err = ask(e.ask, "raw", {"text": "hello"}); check(not err and not a, "not an item")
a, err = ask(e.ask, "switch", {"slot": "Ring 1", "text": ring("+5 to Strength"), "from": "Dex", "to": "Str", "n": 999}); check(not err and a["few"], "not that many passives")
# a skill that is used with the second weapon set: its weapon is the one that counts, not the first set's (0.22.0 said "no change" for every new weapon)
WAND = "<Item id=\"3\">\nRarity: RARE\nOld Stick\nWithered Wand\nItem Level: 80\nLevelReq: 0\nImplicits: 0\n50% increased Spell Damage\n</Item>\n"
TWO = NEW.replace('set1="true"', 'set1="false"', 1).replace("<Item id=", WAND + "<Item id=", 1).replace('<Slot itemId="0" itemPbURL="" name="Weapon 1 Swap"/>', '<Slot itemId="3" itemPbURL="" name="Weapon 1 Swap"/>')
stick = lambda n: f"Rarity: RARE\nNew Stick\nWithered Wand\nItem Level: 80\nImplicits: 0\n{n}% increased Spell Damage"
r = loaded(TWO, {})
check(r["set"] == 2 and r["slots"]["Weapon 1"]["title"] == "Old Stick", (r["set"], r["slots"]))
a, err = ask(e.ask, "item", {"text": stick(150)}); one = next(x for x in a["places"] if x["slot"] == "Weapon 1")
check("Old Stick" in one["old"] and EN.verdict(a["now"], one["new"])[0] > 10, (one["old"], EN.verdict(a["now"], one["new"])))
a, err = ask(e.ask, "try", {"slot": "Weapon 1", "items": [stick(150), stick(20)]}); check([EN.verdict(a["now"], x["new"])[0] > 0 for x in a["each"]] == [True, False], "better and worse")
a, err = ask(e.ask, "slots", {}); check(a["slots"]["Weapon 1"]["at"] == "Weapon 1 Swap" and a["slots"]["Ring 1"]["at"] == "Ring 1", "where it goes in the build")
a, err = ask(e.pick_skill, 1); check(a["set"] == 2 and a["slots"]["Weapon 1"]["title"] == "Old Stick", a)
r = loaded(NEW); check(r["set"] == 1 and "Weapon 1" not in r["slots"], r["slots"])
i, j = TWO.index("<Skill enabled"), TWO.index("</Skill>") + 8
loaded(TWO[:j] + TWO[i:j].replace('set1="false"', 'set1="true"').replace('level="18"', 'level="3"') + TWO[j:], {})
a, err = ask(e.ask, "skills", {}); b, err2 = ask(e.ask, "skills", {"names": True})
check([(x["index"], x["label"]) for x in a["skills"]] == [(1, "Spark"), (2, "Spark (2)")] == [(x["index"], x["label"]) for x in b["skills"]] and "now" not in b["skills"][0] and a["main"] == b["main"] == 1, (a["skills"], b["skills"]))
check(EN.damage(a["skills"][0]["now"]) > EN.damage(a["skills"][1]["now"]) > 0, "each with its own numbers")
a, err = ask(e.pick_skill, 2); check(a["set"] == 1 and "Weapon 1" not in a["slots"], ("another skill, another weapon set", a["set"]))
# all his skills are on the list, those of the other weapon set, too, however often a build is loaded; and a two-handed weapon there empties the hand of its own set
BOTH = TWO[:j] + TWO[i:j].replace('set1="false"', 'set1="true"').replace('level="18"', 'level="3"') + TWO[j:]
for _again in range(3): loaded(BOTH, {}); b, err2 = ask(e.ask, "skills", {"names": True}); check([(x["index"], x["label"]) for x in b["skills"]] == [(1, "Spark"), (2, "Spark (2)")] and b["main"] == 1, ("loaded again", b["skills"]))
SETS = U.wear(BOTH, "Weapon 2 Swap", "Rarity: RARE\nSecond Orb\nTwig Focus\nItem Level: 80\nImplicits: 0\n+60 to maximum Energy Shield").replace("mainSocketGroup=\"1\"", "mainSocketGroup=\"2\"")
ev = threading.Event(); e.load(SETS, lambda r, err: (box.__setitem__("r", (r, err)), ev.set()), {}, lambda x: U.wear(x, "Weapon 1 Swap", "Rarity: RARE\nNew Staff\nAshen Staff\nItem Level: 80\nImplicits: 0\n120% increased Spell Damage")); check(ev.wait(90), "no answer")
a, err = ask(e.pick_skill, 1); check(a["set"] == 2 and "Weapon 1" in a["slots"] and "Weapon 2" not in a["slots"], ("the other set's hand", a["set"], sorted(a["slots"])))
loaded(BOTH, {}); ask(e.pick_skill, 2)
a, err = ask(e.ask, "item", {"text": stick(150)}); check([x["old"] for x in a["places"] if x["slot"] == "Weapon 1"] == [""], "nothing is worn in that one")
# the skill he picked last comes with the build: what's asked right after the load isn't answered for the build's main skill
def first_(skill):
    ev, got = threading.Event(), []; e.load(BOTH, lambda r, err: got.append((r, err)), {}, skill=skill); e.ask("item", {"text": stick(150)}, lambda r, err: (got.append((r, err)), ev.set())); check(ev.wait(90), "no answer"); check(not got[0][1] and not got[1][1], got); return got[0][0], got[1][0]
main_, one = first_(""); two_, other = first_("Spark (2)"); three_, odd_ = first_("Nobody has it")
check("picked" not in main_ and "picked" not in three_ and one["now"] == main_["now"] == two_["now"] == three_["now"] == odd_["now"], "the build's own numbers stay those of its main skill: they are compared with its code")
check(two_["picked"]["label"] == "Spark (2)" and two_["picked"]["now"] == other["now"] != one["now"] and "Weapon 1" not in two_["picked"]["slots"], ("asked at once, answered for the picked one", EN.damage(other["now"]), EN.damage(one["now"])))
e.close(); e.t.join(5) if hasattr(e, "t") else None; e = EN.Engine(); two_, other = first_("Spark (2)"); check(two_["picked"]["now"] == other["now"], "also when the engine has just been started")
r = loaded(NEW.replace(' weaponSet="1"', ' useSecondWeaponSet="true"'), {}); check(r["set"] == 2, "an older code says it in other words")
# the guide's numbers, once, for one skill; then the player's own build is there again
loaded(OLD)
a, err = ask(lambda x, then: e.look(x, then, BD.Build(NEW).stats, "Spark"), NEW)
check(not err and a["skills"] == ["Spark"] and a["label"] == "Spark" and a["now"]["Life"] > 0, (err, a and (a["skills"], a["label"])))
check(a["worn"]["Ring 1"]["title"] == "Old Loop" and "+40 to maximum Life" in a["worn"]["Ring 1"]["raw"] and a["worn"]["Boots"]["rarity"] == "RARE", a["worn"])
b, err = ask(e.ask, "slots", {}); check(not err and b["now"] == base, "the own build is back, with the same numbers")
a, err = ask(lambda x, then: e.look(x, then, {}, "Something else"), TWO); check(not err and a["label"] == "Spark" and a["worn"]["Weapon 1"]["title"] == "Old Stick", "without that skill: its main one, and the gear it uses")
b, err = ask(e.ask, "slots", {}); check(not err and b["now"] == base, "the own build is back again")
# the same build in another fight: the numbers as the code has them come along
def other_fight(x): return x.replace("<ConfigSet ", '<ConfigSet ', 1).replace("</ConfigSet>", '<Input name="enemyLevel" number="1"/></ConfigSet>', 1)
ev = threading.Event(); e.load(OLD, lambda r, err: (box.__setitem__("r", (r, err)), ev.set()), BD.Build(OLD).stats, other_fight); check(ev.wait(90), "no answer"); a, err = box["r"]
check(not err and a["own"] == base and a["now"]["TotalEHP"] != base["TotalEHP"] and "enemyLevel" in e.build[1]["xml"], (err, "the change counts"))
def broken(x): raise ValueError("no")
ev = threading.Event(); e.load(OLD, lambda r, err: (box.__setitem__("r", (r, err)), ev.set()), BD.Build(OLD).stats, broken); check(ev.wait(90), "no answer"); a, err = box["r"]
check(not err and a["now"] == a["own"] == base, "a change that doesn't work: the build as it is")
# a weapon for both hands: what is in the other one has to go, and it says so. A wand leaves it where it is
thing = lambda name, kind, *l: "\n".join([f"Rarity: RARE\n{name}\n{kind}\nItem Level: 80\nImplicits: 0", *l])
HANDS = U.wear(U.wear(NEW, "Weapon 1", thing("Old Stick", "Withered Wand", "60% increased Spell Damage")), "Weapon 2", thing("Old Orb", "Twig Focus", "50% increased Spell Damage", "+60 to maximum Energy Shield"))
staff, wand = thing("New Staff", "Ashen Staff", "120% increased Spell Damage"), thing("New Stick", "Withered Wand", "90% increased Spell Damage")
loaded(HANDS); a, err = ask(e.ask, "try", {"slot": "Weapon 1", "items": [staff, wand]}); tried = [x["new"] for x in a["each"]]
r = loaded(U.wear(NEW, "Weapon 1", staff)); check(abs(EN.damage(r["now"]) - EN.damage(tried[0])) < 1e-6, "tried: without the thing in the other hand")
loaded(HANDS); a, err = ask(e.ask, "slots", {"guide": {"Weapon 1": staff}}); check(a["slots"]["Weapon 1"]["guide_hand"].startswith("Old Orb"), a["slots"]["Weapon 1"].get("guide_hand"))
a, err = ask(e.ask, "slots", {"guide": {"Weapon 1": wand}}); check("guide_hand" not in a["slots"]["Weapon 1"], a["slots"]["Weapon 1"].get("guide_hand"))
a, err = ask(e.ask, "item", {"text": staff}); check([x.get("hand", "")[:7] for x in a["places"]] == ["Old Orb"], a["places"]); a, err = ask(e.ask, "item", {"text": wand}); check("hand" not in a["places"][0], a["places"][0])
# the same for a budget plan: the other hand is empty as long as the big one is on, then everything is his own again
loaded(HANDS); q = {"slot": "Ring 1", "items": [ring("+5 to Strength")]}; plain, err = ask(e.ask, "try", q); a, err = ask(e.ask, "try", dict(q, worn={"Weapon 1": staff}))
check(not err and abs(EN.damage(a["now"]) - EN.damage(tried[0])) < 1e-6 and a["now"]["EnergyShield"] < plain["now"]["EnergyShield"], ("the other hand is empty", EN.damage(a["now"]), EN.damage(tried[0]), EN.damage(plain["now"])))
b, err = ask(e.ask, "try", {"slot": "Weapon 2", "items": [thing("New Orb", "Twig Focus", "90% increased Spell Damage")], "worn": {"Weapon 1": staff}}); check(b["each"] == [False], "and nothing fits into it")
b, err = ask(e.ask, "try", dict(q, worn={"Weapon 1": wand})); check(b["now"]["EnergyShield"] == plain["now"]["EnergyShield"], "a wand: the orb is back"); a, err = ask(e.ask, "try", q); check(a["now"] == plain["now"], "his own gear again")
# charms that are switched on: a belt with fewer slots takes some off, the next one brings them back
root = EN.tree(U.wear(NEW, "Belt", cord(3))); 
for i, kind in enumerate(("Fire", "Cold", "Lightning"), 1):
    root = EN.tree(U.wear(EN.ET.tostring(root, encoding="unicode"), f"Charm {i}", f"Rarity: MAGIC\n{dict(Fire='Ruby', Cold='Sapphire', Lightning='Topaz')[kind]} Charm\nItem Level: 80\nImplicits: 0"))
    next(s for s in root.iter("Slot") if s.get("name") == f"Charm {i}").set("active", "true")
CHARMS = EN.ET.tostring(root, encoding="unicode"); loaded(CHARMS); plain, err = ask(e.ask, "try", q); one, err = ask(e.ask, "try", dict(q, worn={"Belt": cord(1)})); full = lambda n: [round(n[k + "ResistTotal"]) for k in ("Fire", "Cold", "Lightning")]
check(sum(x < y for x, y in zip(full(one["now"]), full(plain["now"]))) == 2, ("two of three charms are off", full(one["now"]), full(plain["now"])))
three, err = ask(e.ask, "try", dict(q, worn={"Belt": cord(3, "+20 to Strength")})); again, err = ask(e.ask, "try", q); check(full(three["now"]) == full(plain["now"]) and again["now"] == plain["now"], ("and on again", full(three["now"]), full(again["now"])))
# a weapon his skill can't use sends it to the other weapon set: afterwards it's back, too
ARROW = NEW.replace("SkillGemSpark", "SkillGemLightningArrow").replace('nameSpec="Spark"', 'nameSpec="Lightning Arrow"').replace('"SparkPlayer"', '"LightningArrowPlayer"').replace('variantId="Spark"', 'variantId="LightningArrow"')
loaded(U.wear(U.wear(ARROW, "Weapon 1", thing("Old Bow", "Crude Bow", "Adds 20 to 40 Lightning Damage")), "Weapon 1 Swap", thing("Second Bow", "Crude Bow", "Adds 1 to 2 Lightning Damage"))); plain, err = ask(e.ask, "try", q); one, err = ask(e.ask, "try", dict(q, worn={"Weapon 1": wand})); again, err = ask(e.ask, "try", q)
check(0 < EN.damage(one["now"]) < EN.damage(plain["now"]) and again["now"] == plain["now"], ("the other set's bow only as long as the wand is on", EN.damage(plain["now"]), EN.damage(one["now"]), EN.damage(again["now"])))
# a sceptre is for one hand: the shield stays, while it's only tried and when it's on. (Path of Building's table of weapons for one hand has no sceptre.)
rod_ = lambda name, n: f"Rarity: RARE\n{name}\nRattling Sceptre\nItem Level: 80\nImplicits: 1\nGrants Skill: Level 18 Skeletal Warrior Minion\n{n}% increased Spell Damage"
WALL = U.wear(U.wear(NEW, "Weapon 1", rod_("Old Rattle", 40)), "Weapon 2", thing("Old Wall", "Vaal Tower Shield", "+60 to maximum Life", "+30% to Fire Resistance", "50% increased Armour"))
def changed(xml, change): ev = threading.Event(); e.load(xml, lambda r, err: (box.__setitem__("r", (r, err)), ev.set()), BD.Build(xml).stats, change); check(ev.wait(90), "no answer"); check(not box["r"][1], box["r"][1]); return box["r"][0]
plain = loaded(WALL)["now"]; a, err = ask(e.ask, "try", {"slot": "Weapon 1", "items": [rod_("New Rattle", 90), rod_("Old Rattle", 40)]}); on_ = loaded(U.wear(WALL, "Weapon 1", rod_("New Rattle", 90)))["now"]
check(a["each"][1]["new"]["TotalEHP"] == plain["TotalEHP"] and a["each"][0]["new"]["TotalEHP"] == on_["TotalEHP"] and EN.damage(a["each"][0]["new"]) == EN.damage(on_) > EN.damage(plain) and "hand" not in a["each"][0], ("tried", [x["new"]["TotalEHP"] for x in a["each"]], plain["TotalEHP"]))
r = changed(WALL, other_fight); check("Weapon 2" in r["slots"], ("in the guide's fight", sorted(r["slots"]))); r = changed(WALL, lambda x: U.wear(x, "Weapon 1", rod_("New Rattle", 90))); check("Weapon 2" in r["slots"] and r["now"]["TotalEHP"] == on_["TotalEHP"], "and when he has it")
# a bow's quiver is no use with anything else
SHOT = U.wear(U.wear(NEW, "Weapon 1", thing("Old Bow", "Crude Bow")), "Weapon 2", thing("Old Quiver", "Broadhead Quiver", "+80 to maximum Life")); loaded(SHOT)
a, err = ask(e.ask, "try", {"slot": "Weapon 1", "items": [wand, thing("New Bow", "Crude Bow", "+20 to Dexterity")]}); alone = loaded(U.wear(NEW, "Weapon 1", wand))["now"]
check([x.get("hand", "")[:10] for x in a["each"]] == ["Old Quiver", ""] and a["each"][0]["new"]["Life"] == alone["Life"] == a["each"][1]["new"]["Life"] - 80, ([x.get("hand") for x in a["each"]], [x["new"]["Life"] for x in a["each"]], alone["Life"])); loaded(SHOT)
b, err = ask(e.ask, "slots", {}); check(b["slots"]["Weapon 2"]["item"]["title"] == "Old Quiver", "the quiver is back")
loaded(HANDS)
for new, both in ((staff, False), (wand, True)):                     # and when he has it now
    ev = threading.Event(); e.load(HANDS, lambda r, err: (box.__setitem__("r", (r, err)), ev.set()), BD.Build(HANDS).stats, lambda x: U.wear(x, "Weapon 1", new)); check(ev.wait(90), "no answer"); a, err = box["r"]
    check(not err and ("Weapon 2" in a["slots"]) == both and abs(EN.damage(a["now"]) - EN.damage(tried[0 if new is staff else 1])) < 1e-6, ("on his character the numbers it was tried with", new[:30], a["slots"], EN.damage(a["now"]), [EN.damage(x) for x in tried]))
loaded(OLD)
# ---- skills, and starting again
a, err = ask(e.ask, "skills", {}); check(not err and a["skills"][0]["label"].startswith("Spark") and a["main"] == 1, a)
a, err = ask(e.pick_skill, 1); check(not err and a["main"] == 1, a)
e.p.kill(); a, err = ask(e.ask, "item", {"text": ring("+110(100-119) to maximum Life")})
check(not err and len(a["places"]) == 2, ("stopped from outside: starts again with the same build", err))
a, err = ask(e.ask, "nonsense", {}); check(a is None and err, "a question it doesn't know: an error, no crash")
a, err = ask(e.load, "<PathOfBuilding2>", ); check(a is None and err, ("a broken build", err))
loaded(OLD); e.IDLE = 0.3; ask(e.ask, "skills", {}); time.sleep(1.2); check(e.p is None, "nobody asks: the memory is free again")
a, err = ask(e.ask, "lines", {"slot": "Ring 1"}); check(not err and len(a["lines"]) == 3, "and it comes back by itself")
e.close(); time.sleep(0.3); check(e.p is None, "closed with the app")
# a packed app unpacks itself into a folder and removes it when it ends by itself: it gets the time for that, and one that hangs is ended
slow = """import sys, time, json, os
print(json.dumps({"id": 0, "version": "t"}), flush=True)
for line in sys.stdin: print(json.dumps({"id": json.loads(line)["id"], "answer": {}}), flush=True)
time.sleep(float(sys.argv[2])); open(sys.argv[1], "w").close()"""
import tempfile
tidy = os.path.join(tempfile.mkdtemp(), "tidy")
s = EN.Engine([sys.executable, "-c", slow, tidy, "0.7"]); a, err = ask(s.ask, "skills", {}); check(not err, err); p = s.p; s.close()
for _ in range(60):
    if s.p is None and p.poll() is not None: break
    time.sleep(0.05)
time.sleep(0.2); check(os.path.exists(tidy) and p.returncode == 0, ("it may tidy up after itself", p.returncode))
os.remove(tidy); s = EN.Engine([sys.executable, "-c", slow, tidy, "60"]); s.PATIENCE = 0.4; a, err = ask(s.ask, "skills", {}); p = s.p; s.close(); time.sleep(1.5)
check(p.poll() is not None and not os.path.exists(tidy), "one that hangs is ended")
# the app closes while it's still starting, or while it works on an answer: it ends quietly (a packed app shows a window for an error nobody caught)
import subprocess
for when, q in (("starting", b""), ("working", json.dumps({"id": 1, "do": "load", "with": {"xml": OLD}}).encode() + b"\n")):
    r = subprocess.Popen([sys.executable, os.path.join(ROOT, "poe2_engine.py")], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if q: r.stdout.readline(); r.stdin.write(q); r.stdin.flush()
    r.stdout.close(); r.stdin.close(); said = r.stderr.read().decode(); code = r.wait(60)
    check(code == 0 and "Error" not in said, (f"closed while {when}", code, said[-300:]))
bad = EN.Engine([sys.executable, "-c", "import sys; sys.exit(3)"]); a, err = ask(bad.ask, "skills", {}); check(a is None and "stopped" in err, ("an engine that can't start says so", err))

# ---- the real window, on a screen of its own (Linux with Xvfb, GitHub's Windows machine)
import subprocess, own_screen
# the machine that builds the release has a screen of 1024 x 768: too small for these windows, so they stay closed there (the first build of 0.23.0 stopped at it)
was_ = sys.platform, os.environ.get("WINDOW_TESTS"), own_screen.windows_screen; sys.platform = "win32"; os.environ["WINDOW_TESTS"] = "1"; got_ = []
for own_screen.windows_screen in (lambda: (1024, 768), lambda: (1920, 1080), lambda: (1920, 1080)): got_.append(own_screen.before("1300x1700")); os.environ["WINDOW_TESTS"] = "" if len(got_) > 1 else "1"
sys.platform, own_screen.windows_screen = was_[0], was_[2]; os.environ.pop("WINDOW_TESTS"); os.environ.update({"WINDOW_TESTS": was_[1]} if was_[1] is not None else {})
check(got_ == [None, [], None], ("a screen that is large enough, and nobody sits there", got_))
screen = own_screen.before("1300x1700"); left = "no screen for it" if screen is None else ""
if not left:
    r = subprocess.run(screen + [sys.executable, os.path.join(ROOT, "tests", "window_engine.py")], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=240)
    check(r.returncode == 0, ("the window", (r.stdout + r.stderr)[-1500:])); left = "" if "window ok" in r.stdout else r.stdout.strip()
print(f"smoke_engine: {checks} checks OK" + (f" (without the window: {left})" if left else ""))
