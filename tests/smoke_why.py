"""Which stats bring the plus or the minus when an item is swapped (poe2_why): the words, the groups NEW, CHANGED and GONE, and every number against the engine with
items changed by hand. The characters and items are made up. Without the library (lupa) or the engine's file only the words are checked. Run: python tests/smoke_why.py"""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import poe2_engine as EN, poe2_why as W
checks = 0
def check(ok, what):
    global checks
    checks += 1
    if not ok:
        print("FAILED:", what); sys.exit(1)

# ---- one stat in words: the same one twice on an item is one line, two different amounts are "before → after"
check(W.kind("+26% to Cold Resistance") == W.kind("-8% to Cold Resistance") != W.kind("+26% to Fire Resistance"), "the same stat")
check(W.summed(["+12% to Chaos Resistance", "+16% to Chaos Resistance"]) == "+28% to Chaos Resistance", W.summed(["+12% to Chaos Resistance", "+16% to Chaos Resistance"]))
check(W.summed(["Adds 3 to 6 Fire damage to Attacks", "Adds 10 to 12.5 Fire damage to Attacks"]) == "Adds 13 to 18.5 Fire damage to Attacks" and W.summed(["+20% to Cold Resistance", "-30% to Cold Resistance"]) == "-10% to Cold Resistance", "two of a kind")
check(W.summed(["+5 to Strength"]) == "+5 to Strength" and W.summed(["Allocates Sturdy Mind"]) == "Allocates Sturdy Mind", "one stays as it is")
for old, new, said in (("+26% to Cold Resistance", "+40% to Cold Resistance", "+26% → +40% to Cold Resistance"), ("37% increased Fire Damage", "9% increased Fire Damage", "37% → 9% increased Fire Damage"),
                       ("Adds 3 to 6 Fire damage to Attacks", "Adds 10 to 12 Fire damage to Attacks", "Adds 3 to 6 → 10 to 12 Fire damage to Attacks"), ("+1 to Level of all Melee Skills", "+3 to Level of all Melee Skills", "+1 → +3 to Level of all Melee Skills"),
                       ("Gain 5 Life per 3 enemies killed", "Gain 9 Life per 3 enemies killed", "Gain 9 Life per 3 enemies killed (before: Gain 5 Life per 3 enemies killed)")):
    check(W.between(old, new) == said, (old, new, W.between(old, new)))
R = {"new": [["a", 5.0, None], ["b", 0.0, 9.0]], "changed": [["c", -7.0, 0.0, ""]], "gone": [["d", 0.0, -1.0, ""], ["e", -3.0, 0.0, ""], ["f", 0.0, 0.0, ""], ["g", None, None, ""]]}
check(W.biggest(R, 3) == [("b", 9.0, "survivability"), ("c", -7.0, "damage"), ("a", 5.0, "damage")] and W.biggest(dict(R, new=[], changed=[], gone=[]), 3) == [], W.biggest(R, 3))
check(W.biggest(R, 9)[3:] == [("without e", -3.0, "damage"), ("without d", -1.0, "survivability")], ("what goes says so, and nothing without a number", W.biggest(R, 9)))
line = lambda text, kind="explicitModLines", at=1, extra=False: {"kind": kind, "at": at, "line": text, "extra": extra}
def kept(was, now): return [x["keep"] for x in W.plan({"old": {"base": "B", "lines": [line(t) for t in was]}, "new": {"base": "B", "lines": [line(t) for t in now]}})[0] if not x.get("base")]
LIFE = "+40 to maximum Life"
check(kept([LIFE], ["+60 to maximum Life"]) == [""] and kept([LIFE], ["+20 to maximum Life"]) == [LIFE] and kept([LIFE], []) == [LIFE], "only what gets less or goes can be asked for")
check(kept([LIFE, "+10 to maximum Life"], []) == [""] and kept(["Gain 5 Life per 3 enemies killed"], ["Gain 9 Life per 3 enemies killed"]) == ["Gain 5 Life per 3 enemies killed"], "two lines of one stat: which one? Two amounts in it: nobody says it's better")
full, short = {}, {"MissingColdResist": 3.0}
for text, a, b, said in (("+26% → +40% to Cold Resistance", full, full, True), ("+14% to Fire Resistance", full, short, True), ("+26% → +40% to Cold Resistance", full, short, False), ("+12% to Fire and Cold Resistances", short, full, False),
                         ("+12% to all Elemental Resistances", full, full, True), ("+12% to all Elemental Resistances", full, short, False), ("+1% to Maximum Cold Resistance", full, full, False), ("+20 to maximum Life", full, full, False),
                         ("Damage Penetrates 10% Fire Resistance", full, full, False), ("Enemies in your Presence have -25% to Fire Resistance", full, full, False), ("-10% to Chaos Resistance", full, full, True)):
    check(W.enough(text, a, b) == said, ("a resistance that is full anyway", text, a, b))
# with goals of his own: only what is over them is enough
tot = lambda total, top=75, **k: {"ColdResist": min(top, total), "MissingColdResist": max(0, top - total), "ColdResistTotal": total, **k}
for goals, a, b, said in (({}, tot(80), tot(76), True), ({"spare": 20}, tot(99), tot(94), False), ({"spare": 20}, tot(99), tot(95), True), ({"Cold": 82}, tot(99), tot(80), False), ({"Cold": 82}, tot(99), tot(82), True), ({"Cold": 60}, tot(80), tot(76), True), ({"Fire": 82}, tot(80), tot(76), True)):
    check(W.enough("+14% to Cold Resistance", a, b, goals=goals) == said, ("his own goals", goals, a, b))
if EN.missing():
    print(f"smoke_why: {checks} checks OK (without the engine: {EN.missing()})"); sys.exit()

# ---- a ring for another one, on a real engine
import poe2_upgrades as U
ask, _version = EN.start_engine()
NEW = open(os.path.join(ROOT, "tests", "builds", "spark_027.xml"), encoding="utf-8").read()
NEW = NEW.replace('nodes="50459"', 'nodes="50459,13828,1140,15507,48401,56651,38143,43746,16460"', 1).replace('dexNodes=""', 'dexNodes="1140,15507,48401,38143,43746,16460"', 1)      # with a few attribute passives
def it(name, base, *lines, imp=(), rarity="RARE", head=""): return f"Rarity: {rarity}\n{name}\n{base}\n{head}Item Level: 80\nImplicits: {len(imp)}\n" + "\n".join(list(imp) + list(lines))
OLD = it("Old Loop", "Sapphire Ring", "+40 to maximum Life", "+6 to Intelligence", "+20% to Fire Resistance", "15% increased Rarity of Items found", imp=["+25% to Cold Resistance"])
own = U.wear(NEW, "Ring 1", OLD); now = ask("load", {"xml": own})["now"]
LINES = ("+90 to maximum Life", "+10 to Intelligence", "+20% to Fire Resistance", "Adds 5 to 60 Lightning damage to Spells", "+9% to Chaos Resistance", "Breaks 249 Armour on Hit")
CAPE = it("New Loop", "Amethyst Ring", *LINES, imp=["+10% to Chaos Resistance"])
r = W.answer(ask, {"slot": "Ring 1", "text": CAPE, "dress": True})
v = lambda text: EN.verdict(now, ask("try", {"slot": "Ring 1", "items": [text]})["each"][0]["new"])
near = lambda a, b: all((x is None) == (y is None) and (x is None or abs(x - y) < 1e-6) for x, y in zip(a, b))
whole = v(CAPE); check(near((r["damage"], r["survivability"]), whole) and r["now"] == now, (r["damage"], r["survivability"], whole))
by = {kind: {x[0]: tuple(x[1:3]) for x in r[kind]} for kind in ("new", "changed", "gone")}
check(set(by["new"]) == {"Adds 5 to 60 Lightning damage to Spells", "+19% to Chaos Resistance", "Breaks 249 Armour on Hit"} and set(by["changed"]) == {"+40 → +90 to maximum Life", "+6 → +10 to Intelligence"}
      and set(by["gone"]) == {"+25% to Cold Resistance", "15% increased Rarity of Items found"}, by)
less = lambda *out, plus=(): it("New Loop", "Amethyst Ring", *[l for l in LINES if l not in out], *plus, imp=[] if "implicit" in out else ["+10% to Chaos Resistance"])
minus = lambda a, b: tuple(x - y for x, y in zip(a, b))
check(near(by["new"]["Adds 5 to 60 Lightning damage to Spells"], minus(whole, v(less("Adds 5 to 60 Lightning damage to Spells")))) and by["new"]["Adds 5 to 60 Lightning damage to Spells"][0] > 1, ("a new stat: the item without it", by["new"]))
check(near(by["new"]["+19% to Chaos Resistance"], minus(whole, v(less("+9% to Chaos Resistance", "implicit")))) and by["new"]["+19% to Chaos Resistance"][1] > 0, ("the base's own line and the mod are one stat", by["new"]))
check(near(by["changed"]["+40 → +90 to maximum Life"], minus(whole, v(less("+90 to maximum Life", plus=["+40 to maximum Life"])))) and by["changed"]["+40 → +90 to maximum Life"][1] > 0, ("a stat both have: the difference", by["changed"]))
check(near(by["gone"]["+25% to Cold Resistance"], v(OLD.replace("Implicits: 1\n+25% to Cold Resistance", "Implicits: 0"))) and by["gone"]["+25% to Cold Resistance"][1] < 0, ("what goes: his own ring without it", by["gone"]))
check("Fire" not in str(by), ("the same on both: not a word", by))
check(by["new"]["Breaks 249 Armour on Hit"] == (None, None) and [x[0] for x in r["new"]][-1] == "Breaks 249 Armour on Hit", ("a line Path of Building can't count isn't 0", r["new"]))
check(by["gone"]["15% increased Rarity of Items found"] == (0.0, 0.0) and [x[0] for x in r["gone"]][-1].endswith("Rarity of Items found"), ("it goes, though it is neither damage nor survivability", r["gone"]))
names = {n: (a, b) for n, a, b, _u in r["numbers"]}; check(names["Cold resistance"][0] > names["Cold resistance"][1] and names["Life"][0] < names["Life"][1], r["numbers"])
check({x[0]: x[3] for x in r["gone"]} == {"+25% to Cold Resistance": "", "15% increased Rarity of Items found": "15% increased Rarity of Items found"} and not any(x[3] for x in r["changed"] + r["new"]), ("a line of his own ring can be kept, the base's own can't", r["gone"], r["changed"]))
check(abs(ask("try", {"slot": "Ring 1", "items": [OLD]})["now"]["TotalEHP"] - now["TotalEHP"]) < 1e-9 and ask("gear", {})["slots"]["Ring 1"]["name"].startswith("Old Loop"), "his own ring is on again")
# attribute passives switched for it: they are a change of their own, and the total is with them
f = ask("switch", {"slot": "Ring 1", "text": CAPE, "from": "Dex", "to": "Int", "n": 1})
w = W.with_passives(r, "1 attribute passive: Dexterity → Intelligence", f["new"]); all_ = EN.verdict(now, f["new"])
check(near((w["damage"], w["survivability"]), all_) and w["with"] == f["new"] and w["numbers"] == EN.rows(now, f["new"]) and len(w["changed"]) == len(r["changed"]) + 1 and len(r["changed"]) == 2, (w["damage"], w["survivability"], all_))
one = next(x for x in w["changed"] if x[0].startswith("1 attribute")); check(near(one[1:3], [x if abs(x) >= 0.05 else 0.0 for x in minus(all_, whole)]) and one[3] == "", (one, minus(all_, whole)))
# the worst first among what goes, the best first among what comes
two = W.answer(ask, {"slot": "Ring 1", "text": it("Bare Loop", "Iron Ring", "+2 to maximum Life"), "dress": True})
check([x[0] for x in two["gone"]][0] in ("+25% to Cold Resistance", "+20% to Fire Resistance") and [abs(x[1] or 0) + abs(x[2] or 0) for x in two["gone"]] == sorted((abs(x[1] or 0) + abs(x[2] or 0) for x in two["gone"]), reverse=True), two["gone"])
check(two["changed"][0][0] == "+40 → +2 to maximum Life" and two["changed"][0][2] < 0 and two["changed"][0][3] == "+40 to maximum Life" and two["new"] == [], ("less of a stat both have", two["changed"], two["new"]))
# the same ring, nothing there before, another kind of base, a unique, an item that can't be read
check(all(not two for two in (W.answer(ask, {"slot": "Ring 1", "text": OLD, "dress": True})[k] for k in ("new", "changed", "gone", "numbers"))), "the same ring changes nothing")
bare = ask("load", {"xml": NEW}); free = next((s for s in ("Ring 1", "Ring 2", "Belt", "Amulet", "Gloves", "Helmet", "Body Armour") if s not in bare["slots"]), None)
if free:
    base = {"Ring 1": "Ruby Ring", "Ring 2": "Ruby Ring", "Belt": "Rawhide Belt", "Amulet": "Amber Amulet", "Gloves": "Stocky Mitts", "Helmet": "Rusted Greathelm", "Body Armour": "Rusted Cuirass"}[free]
    one = W.answer(ask, {"slot": free, "text": it("First One", base, "+50 to maximum Life"), "dress": True}); check(one["gone"] == [] and any("maximum Life" in x[0] for x in one["new"]), (free, one["new"], one["gone"]))
ask("load", {"xml": own})
hat = lambda name, base, *lines: it(name, base, *lines, head="Quality: 20\n")
h1, h2 = hat("Old Hat", "Rusted Greathelm", "+30 to maximum Life"), hat("New Hat", "Soldier Greathelm", "+30 to maximum Life")
ask("load", {"xml": U.wear(own, "Helmet", h1)}); H = W.answer(ask, {"slot": "Helmet", "text": h2, "dress": True})
check([x[0] for x in H["changed"]] == ["Soldier Greathelm instead of Rusted Greathelm"] and H["changed"][0][2] > 0 and H["new"] == H["gone"] == [] and near(H["changed"][0][1:3], (H["damage"], H["survivability"])), ("only the base is another one: it brings all of it", H["changed"], H["survivability"]))
check(W.answer(ask, {"slot": "Ring 1", "text": "Rarity: RARE\nX\nRing From The Next Patch\nImplicits: 0", "dress": True}) is None, "a base it doesn't know")
# boots with movement speed: never "makes no difference"
ask("load", {"xml": U.wear(own, "Boots", it("Old Trail", "Rawhide Boots", "10% increased Movement Speed"))}); B = W.answer(ask, {"slot": "Boots", "text": it("Fast Trail", "Rawhide Boots", "30% increased Movement Speed"), "dress": True})
check(B["changed"] == [["10% → 30% increased Movement Speed", 0.0, 0.0, ""]] and ["Movement speed", 10, 30, "%"] in [list(x) for x in B["numbers"]], (B["changed"], B["numbers"]))
# a resistance he has more than enough of: it says why it does nothing
ask("load", {"xml": U.wear(U.wear(own, "Boots", it("Cold Trail", "Rawhide Boots", "+150% to Cold Resistance")), "Belt", it("Cold Cord", "Linen Belt", "+150% to Cold Resistance"))}); E = W.answer(ask, {"slot": "Ring 1", "text": it("New Loop", "Topaz Ring", "+90 to maximum Life"), "dress": True})
check(["+25% to Cold Resistance (you have enough)", 0.0, 0.0, ""] in E["gone"], (E["gone"], {k: v for k, v in E["now"].items() if "Cold" in k}))
# copied in the game with its ranges: Path of Building keeps the base's own line as a range with a place in it. The page says the amount
GAME = "Item Class: Rings\nRarity: Rare\nGame Loop\nSapphire Ring\n--------\nItem Level: 80\n--------\n{ Implicit Modifier — Elemental, Cold, Resistance }\n+28(20-30)% to Cold Resistance (implicit)\n--------\n{ Suffix Modifier \"of the Bear\" (Tier: 5) — Attribute }\n+23(21-24) to Strength\n"
ask("load", {"xml": own}); G_ = W.answer(ask, {"slot": "Ring 1", "text": GAME, "dress": False}); check([x[0] for x in G_["new"]] == ["+23 to Strength"] and "+25% → +28% to Cold Resistance" in str(G_["changed"]) and "(20-30)" not in str(G_), (G_["new"], G_["changed"], G_["gone"]))
odd = it("Odd Loop", "Sapphire Ring", "{range:0.5}+(40-60) to maximum Life", "2.5% of Damage taken Recouped as Life", imp=["{range:0.6}+(20-30)% to Cold Resistance"]); ask("load", {"xml": U.wear(own, "Ring 1", odd)}); one = ask("slots", {})["slots"]["Ring 1"]["item"]
check((one["own"], one["lines"]) == (["+26% to Cold Resistance"], ["+50 to maximum Life", "2.5% of Damage taken Recouped as Life"]) and [x["line"] for x in ask("lines", {"slot": "Ring 1"})["lines"]] == one["lines"], ("his own item in Path of Building, too", one["own"], one["lines"]))
# lines of runes and soul cores: taken off themselves, they don't come back with the rune's name
core = lambda name, *lines, base="Rawhide Boots", rune="Soul Core of Tacati": it(name, base, *lines, head=f"Sockets: S\nRune: {rune}\n" if rune else "")
ask("load", {"xml": own}); plain = lambda slot, text: next(EN.verdict(r_["now"], p["new"]) for r_ in [ask("item", {"text": text})] for p in r_["places"] if p["slot"] == slot)
S_ = W.answer(ask, {"slot": "Boots", "text": core("Core Trail", "+90 to maximum Life"), "dress": False}); one = {x[0]: x[1:3] for x in S_["new"]}
check(near(one["+13% to Chaos Resistance"], minus(plain("Boots", core("Core Trail", "+90 to maximum Life")), plain("Boots", core("Core Trail", "+90 to maximum Life", rune="")))) and one["+13% to Chaos Resistance"][1] > 0.5, ("what the soul core brings", one))
ask("load", {"xml": U.wear(own, "Boots", core("Core Trail", "+90 to maximum Life"))}); S_ = W.answer(ask, {"slot": "Boots", "text": it("Plain Trail", "Rawhide Boots", "+20 to maximum Life"), "dress": False}); one = {x[0]: x[1:3] for x in S_["gone"]}
check(near(one["+13% to Chaos Resistance"], plain("Boots", core("Core Trail", "+90 to maximum Life", rune=""))) and one["+13% to Chaos Resistance"][1] < -0.5 and S_["changed"][0][0] == "+90 → +20 to maximum Life", ("and what he loses with it", one, S_["changed"]))
vest = lambda name, base, *lines, rune="": it(name, base, *lines, head="Quality: 20\n" + (f"Sockets: S S\nRune: {rune}\nRune: {rune}\n" if rune else ""))
mine = vest("Old Vest", "Warlord Cuirass", "+180 to maximum Life", "40% increased Armour", rune="Iron Rune"); ask("load", {"xml": U.wear(own, "Body Armour", mine)}); new_ = vest("New Vest", "Chieftain Cuirass", "+120 to maximum Life", "90% increased Armour")
now = ask("gear", {}) and ask("try", {"slot": "Ring 1", "items": []})["now"]; v = lambda text: EN.verdict(now, ask("try", {"slot": "Body Armour", "items": [text]})["each"][0]["new"]); S_ = W.answer(ask, {"slot": "Body Armour", "text": new_, "dress": True}); one = {x[0]: x[1:3] for x in S_["changed"]}
check(near(one["Chieftain Cuirass instead of Warlord Cuirass"], minus(v(new_), v(new_.replace("Chieftain", "Warlord")))) and near(one["+180 → +120 to maximum Life"], minus(v(new_), v(new_.replace("+120", "+180")))) and not any("Rune" in x[0] for x in S_["new"] + S_["gone"]),
      ("another base for an armour with runes", one, v(new_), v(new_.replace("Chieftain", "Warlord"))))
# a unique with lines of its other versions: only those of the one it is
old_ = "Rarity: UNIQUE\nQuick Trail\nRawhide Boots\nVariant: Pre 0.1.0\nVariant: Current\nSelected Variant: 2\nImplicits: 0\n{variant:1}25% increased Movement Speed\n{variant:2}30% increased Movement Speed\n+50 to maximum Life"
ask("load", {"xml": U.wear(own, "Boots", it("Slow Trail", "Rawhide Boots"))}); V_ = W.answer(ask, {"slot": "Boots", "text": old_, "dress": False}); check("25%" not in str(V_["new"]) and "30% increased Movement Speed" in str(V_["new"]) and "53%" not in str(V_), V_["new"])
# a line that makes others stronger counts for what it does to them. In an item copied with its details Path of Building puts that strength on the other lines while it reads it
copied = ("Item Class: Rings\nRarity: Rare\nGame Loop\nRuby Ring\n--------\nItem Level: 80\n--------\n{ Prefix Modifier \"Sanguine\" (Tier: 6) — Life }\n+62(60-69) to maximum Life\n"
          "{ Suffix Modifier \"of the Drake\" (Tier: 5) — Elemental, Fire, Resistance }\n+24(21-25)% to Fire Resistance\n{ Suffix Modifier \"of the Penguin\" (Tier: 5) — Elemental, Cold, Resistance }\n+24(21-25)% to Cold Resistance\n")
strong = "{ Corruption Enhancement }\n30(20-30)% increased Explicit Resistance Modifier magnitudes\n"
ask("load", {"xml": NEW}); X_ = W.answer(ask, {"slot": "Ring 2", "text": copied + strong, "dress": False}); one = {x[0]: x[1:3] for x in X_["new"]}; got = one["30% increased Explicit Resistance Modifier magnitudes"]
check(near(got, minus(plain("Ring 2", copied + strong), plain("Ring 2", copied))) and got[1] > 1, ("the strength it gives to the others", one, plain("Ring 2", copied + strong), plain("Ring 2", copied)))
got = one["+31% to Fire Resistance"]; check(near(got, minus(plain("Ring 2", copied + strong), plain("Ring 2", copied.replace("{ Suffix Modifier \"of the Drake\" (Tier: 5) — Elemental, Fire, Resistance }\n+24(21-25)% to Fire Resistance\n", "") + strong))), ("and each of the others with it", one))
# ...also when his own item has it and a rune: the base alone is the base alone; and 20% of it against 30%
helm = lambda name, base, *mods, rune="": f"Rarity: RARE\n{name}\n{base}\nCrafted: true\nItem Level: 80\n" + (f"Sockets: S\nRune: {rune}\n" if rune else "") + "Implicits: 0\n" + "\n".join(mods)
MAGN = "{range:1}(20-30)% increased Explicit Resistance Modifier magnitudes"; FIRE_ = "{tags:elemental,fire,resistance}+24% to Fire Resistance"
new_, his_ = helm("New Hat", "Soldier Greathelm", "+62 to maximum Life"), helm("Old Hat", "Rusted Greathelm", MAGN, FIRE_, "+62 to maximum Life", rune="Greater Storm Rune")
ask("load", {"xml": U.wear(NEW, "Helmet", his_)}); X_ = W.answer(ask, {"slot": "Helmet", "text": new_, "dress": False}); one = {x[0]: x[1:3] for x in X_["changed"]}
check(near(one["Soldier Greathelm instead of Rusted Greathelm"], minus(plain("Helmet", new_), plain("Helmet", new_.replace("Soldier", "Rusted")))), ("the base, without the rune of the old one", one, plain("Helmet", new_), plain("Helmet", new_.replace("Soldier", "Rusted"))))
# ...and with runes on both, as on the Upgrades page (the new one gets his): the runes aren't the base's worth. Only his has the strength, only the new one has it, both have it
for his_mods, new_mods, runes in (((MAGN, FIRE_), (FIRE_,), 1), ((FIRE_,), (MAGN, FIRE_), 1), ((MAGN, FIRE_), (MAGN, FIRE_), 1), ((MAGN, FIRE_), (FIRE_,), 2)):
    his_ = helm("Old Hat", "Rusted Greathelm", *his_mods, "+62 to maximum Life", rune="Greater Storm Rune")
    if runes == 2: his_ = his_.replace("Sockets: S\nRune: Greater Storm Rune", "Sockets: S S\nRune: Greater Storm Rune\nRune: Greater Body Rune")
    ask("load", {"xml": U.wear(NEW, "Helmet", his_)}); new_ = helm("New Hat", "Soldier Greathelm", *new_mods, "+62 to maximum Life"); worn_ = ask("try", {"slot": "Helmet", "items": [new_]})["each"][0]["raw"]
    X_ = W.answer(ask, {"slot": "Helmet", "text": new_, "dress": True}); one = {x[0]: x[1:3] for x in X_["changed"]}
    check(worn_.count("Rune: Greater") == runes and near(one["Soldier Greathelm instead of Rusted Greathelm"], minus(plain("Helmet", worn_), plain("Helmet", worn_.replace("Soldier Greathelm", "Rusted Greathelm")))),
          ("the base alone, with runes on both", his_mods, new_mods, runes, one, minus(plain("Helmet", worn_), plain("Helmet", worn_.replace("Soldier Greathelm", "Rusted Greathelm")))))
ring_ = lambda name, n: f"Rarity: RARE\n{name}\nRuby Ring\nCrafted: true\nItem Level: 80\nImplicits: 0\n{MAGN.replace('{range:1}', '{range:' + n + '}')}\n{FIRE_}\n+62 to maximum Life"
ask("load", {"xml": U.wear(NEW, "Ring 2", ring_("Old Loop", "0"))}); X_ = W.answer(ask, {"slot": "Ring 2", "text": ring_("New Loop", "1"), "dress": False}); one = {x[0]: x[1:3] for x in X_["changed"]}
got = next(v_ for k, v_ in one.items() if "magnitudes" in k); check(near(got, minus(plain("Ring 2", ring_("New Loop", "1")), plain("Ring 2", ring_("New Loop", "0")))) and got[1] > .2, ("20% against 30% of it", one))
# a unique as a list writes it, with its ranges: Path of Building puts its lines in another order when it reads them again
import re, zipfile
rain = "Rarity: Unique\n" + next(t for t in re.findall(r"\[\[\s*(.*?)\]\]", zipfile.ZipFile(EN.FILE).read("Data/Uniques/helmet.lua").decode(), re.S) if t.startswith("The Bringer of Rain\n"))
R_ = W.answer(ask, {"slot": "Helmet", "text": rain, "dress": False}); one = {x[0]: x[1:3] for x in R_["new"]}
for name, line in (("700% increased Armour and Evasion", "(600-800)% increased Armour and Evasion"), ("+250 to Accuracy Rating", "+(200-300) to Accuracy Rating"), ("45 Life Regeneration per second", "(30-60) Life Regeneration per second")):
    less_ = "\n".join(l for l in rain.split("\n") if not l.endswith(line)); check(less_ != rain and near(one[name], minus(plain("Helmet", rain), plain("Helmet", less_))), (name, one, plain("Helmet", rain), plain("Helmet", less_)))
# his own goals: 14% more than the cap isn't enough for somebody who wants 20% to spare
ask("load", {"xml": U.wear(U.wear(own, "Boots", it("Cold Trail", "Rawhide Boots", "+150% to Cold Resistance")), "Belt", it("Cold Cord", "Linen Belt", "+150% to Cold Resistance"))}); q = {"slot": "Ring 1", "text": it("New Loop", "Topaz Ring", "+90 to maximum Life"), "dress": True}
check("you have enough" in str(W.answer(ask, dict(q, goals={}))["gone"]) and "you have enough" not in str(W.answer(ask, dict(q, goals={"spare": 900}))["gone"]), "with goals of his own")
# a weapon for both hands: the line of the base says what else goes
weapon = lambda name, base, *lines: it(name, base, *lines)
ask("load", {"xml": U.wear(U.wear(own, "Weapon 1", weapon("Old Stick", "Withered Wand", "60% increased Spell Damage")), "Weapon 2", weapon("Old Orb", "Twig Focus", "50% increased Spell Damage", "+60 to maximum Energy Shield"))})
T = W.answer(ask, {"slot": "Weapon 1", "text": weapon("New Staff", "Ashen Staff", "120% increased Spell Damage"), "dress": True}); t = next(x for x in T["changed"] if "instead of" in x[0])
check(t[0] == "Ashen Staff instead of Withered Wand and Old Orb, Twig Focus" and t[1] < -5 and t[2] < 0 and T["changed"][0][0] in (t[0], "60% → 120% increased Spell Damage"), (T["changed"], T["damage"]))
# charm slots and granted skills aren't counted by the engine: said, never 0
ask("load", {"xml": U.wear(own, "Belt", it("Three Cord", "Linen Belt", "+5 to maximum Life", imp=["Has 3 Charm Slots"]))}); C = W.answer(ask, {"slot": "Belt", "text": it("One Cord", "Linen Belt", "+5 to maximum Life", imp=["Has 1 Charm Slot"]), "dress": True})
check(["Has 3 → 1 Charm Slot", None, None, ""] in C["changed"] and C["new"] == [], (C["new"], C["changed"], C["gone"]))
# an item's own armour: lines that only count on the item itself
mail = lambda *lines: hat("Hard Hat", "Rusted Greathelm", *lines)
ask("load", {"xml": U.wear(own, "Helmet", h1)}); M = W.answer(ask, {"slot": "Helmet", "text": mail("+30 to maximum Life", "+40 to Armour", "90% increased Armour"), "dress": True})
v = lambda text: EN.verdict(M["now"], ask("try", {"slot": "Helmet", "items": [text]})["each"][0]["new"]); all_ = v(mail("+30 to maximum Life", "+40 to Armour", "90% increased Armour"))
got = {x[0]: x[1:3] for x in M["new"]}; check(set(got) == {"+40 to Armour", "90% increased Armour"} and near(got["90% increased Armour"], minus(all_, v(mail("+30 to maximum Life", "+40 to Armour")))) and got["90% increased Armour"][1] > 0, (got, all_))
print(f"smoke_why: {checks} checks OK")
