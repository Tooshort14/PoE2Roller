# "Roll by my own regex": the player's search text is read the way the game's search box reads it (poe2_regex), its
# stats are recognized for the odds, and the three rollers stop on it. Run: python tests/smoke_regex.py
import os, random, re, sys, time
__file__ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "smoke_chaos.py")
exec(open(__file__, encoding="utf-8").read().split("GAME=Game()")[0])
import poe2_affixes as AX, poe2_guide as GD, poe2_pobcraft as PC, poe2_regex as RX, poe2_tools as TL
count = 0


def check(cond, msg):
    global count
    if not cond:
        print("FAIL", msg)
        raise SystemExit(1)
    count += 1


def refused(text):
    """The message for a search that can't be used, or None when it is accepted."""
    try:
        RX.Search(text)
    except RX.SearchError as e:
        return str(e)
    return None


# ---------------------------------------------------------------- reading the search text
def terms(text):
    return [("!" if t.neg else "") + t.text for t in RX.Search(text).terms]


check(terms('"re res" "o sp"') == ["re res", "o sp"], "quoted parts are ANDed")
check(terms("dory locus") == ["dory", "locus"], "a space outside quotes splits too")
check(terms('"rare"|"item level: 8\\d"') == ["rare|item level: 8\\d"], "| between quotes joins them (PoE wiki)")
check(terms('"!refl|curse" !corr !"no regen"') == ["!refl|curse", "!corr", "!no regen"], "! in and before the quotes")
check(terms('" 24"') == ["24"], "the game drops a space at the start of a quoted part (poe2.re #559)")
check(terms("“re res” ”o sp”") == ["re res", "o sp"], "curly quotes from Discord")
check(terms('```\n"re res"\n"o sp"\n```') == ["re res", "o sp"], "a pasted code block over two lines")
check(terms('`"re res"`') == ["re res"], "a pasted `code` line")
check(terms('"" "re res"') == ["re res"], "an empty part is left out")
check([a.text for a in RX.Search('"a(b|c)d|e[|]f|g\\|h"').terms[0].alts] == ["a(b|c)d", "e[|]f", "g\\|h"],
      "either/or splits only at the outer |")

check("Paste" in refused(""), refused(""))
check("Paste" in refused('  ""  '), "nothing but empty quotes")
check('"' in refused('"re res') and "missing" in refused('"re res'), refused('"re res'))
check("(" in refused('"(re|ld res"') and "missing" in refused('"(re|ld res"'), refused('"(re|ld res"'))
check("\\+" in refused('"+40% to fire"'), refused('"+40% to fire"'))
check("!" in refused('"!"'), refused('"!"'))
check("[" in refused('"[a-"'), refused('"[a-"'))
check(refused('"(1[7-9]\\d|\\d{4,})\\(.*life" "!(re|ld) res" "^\\+.*ills$"') is None, "normal ones are fine")
# nothing can stop Python's matcher once it runs, not even the stop key: a regex it could take years on is matched by
# RX._Steady, which can't be slow and finds the same
LONG = ('{ Prefix Modifier "Merciless" (Tier: 1) — Damage, Physical, Attack }', "a" * 60 + "!",
        "Adds 26(20-26) to 39(33-39) Physical Damage to Attacks with this Weapon per 10 Intelligence and Fire Damage per 25")
for slow in ("((a+)+)$", "(\\w|\\w\\w)+zz", "(.|..)+zz", "(a|aa)+$", "(.?){30}.{30}zz", ".*.*.*.*.*.*zz", "(\\w?){40}zz",
             "fire.*.*.*.*.*zz", "fire(\\D{1,3}| \\w+?){3,}zz", ".+.+.+.+.+q"):
    t = time.perf_counter()
    rx = RX.Search(f'"{slow}"').terms[0].rx
    check([bool(rx.search(l)) for l in LONG] == [False] * 3, ("no match", slow))
    check(time.perf_counter() - t < 1, ("quick", slow, time.perf_counter() - t))
check(RX.Search('"(\\d+\\D+){2,}intel"').terms[0].rx.search(LONG[2]), "and a match is a match")
rnd = random.Random(7)
SIGNS = ["\\d", "\\w", ".", "a", "e", "R", "fi", "\\(", "[1-9]", " ", "\\+", "to", "[a-d]", "[^a-e]", "\\D", "[^\\d ]", "\\b", "res"]


def odd(depth=0):
    out = "^" if rnd.random() < 0.1 else ""
    for _ in range(rnd.randint(1, 4)):
        sign, often = rnd.choice(SIGNS), rnd.choice(["", "", "", "*", "+", "?", "{2}", "{1,3}", "*?"])
        out += "(" + "|".join(odd(depth + 1) for _ in range(rnd.randint(1, 3))) + ")" + often if depth < 2 and \
            rnd.random() < 0.3 else sign + ("" if sign == "\\b" else often)
    return out + ("$" if rnd.random() < 0.15 else "")


tried = 0
while tried < 1500:
    body = odd()
    tree = RX._parser.parse(body, re.I)
    if RX._repeats(tree) <= 3:                       # quick for Python's matcher, so the two can be compared
        rx, mine, tried = re.compile(body, re.I), RX._Steady(tree), tried + 1
        for l in ("Fire res", "+175(170-179) to maximum Life", "a1 fire e", "12% Cold Res", "aaab", "to to"):
            check(bool(rx.search(l)) == mine.search(l), ("both matchers agree", body, l))
for fine in ("m rar.*([5-9]\\d|\\d..)%", "(4[7-9]|50)\\(.*o sp", "(\\d){2,3}%", "to.*max.*(life|mana).*",
             "|".join(f"{n}\\(.*life" for n in range(100, 180))):
    check(isinstance(RX.Search(f'"{fine}"').terms[0].rx, re.Pattern), ("a normal one keeps the quick matcher", fine[:40]))

# ---------------------------------------------------------------- the item the way the game's search box sees it
# Real items copied in the game by players, from poe2.re's bug reports #189, #201 and #185 (June 2026).
AMULET = """Item Class: Amulets
Rarity: Rare
Onslaught Gorget
Absent Amulet
--------
Requires: Level 72
--------
Item Level: 79
--------
{ Implicit Modifier }
-1 Prefix Modifier allowed
-1 Suffix Modifier allowed
--------
Grants Skill: Level 17 Cast on Critical
--------
{ Prefix Modifier "Lady's" (Tier: 5) }
+32(30-33) to Spirit
"""
RING = """Item Class: Rings
Rarity: Rare
Corpse Coil
Sapphire Ring
--------
Requires: Level 48
--------
Item Level: 82
--------
{ Implicit Modifier — Elemental, Cold, Resistance }
+21(20-30)% to Cold Resistance
--------
"""
TABLET = """Item Class: Tablet
Rarity: Rare
Legendary Rite
Irradiated Tablet
--------
Item Level: 80
--------
{ Implicit Modifier }
Adds Irradiated to a Map
10 uses remaining
--------
{ Prefix Modifier "Treasurer's" (Tier: 1) }
Map contains 3(2-3) additional Rare Chests
{ Prefix Modifier "Elevated" (Tier: 1) }
14(12-18)% increased Experience gain in Map
{ Suffix Modifier "of the Cartographer" (Tier: 1) }
34(30-40)% increased Quantity of Waystones found in Map
{ Suffix Modifier "of the Devoted" (Tier: 1) }
Map contains an additional Shrine
--------
Can be used in a personal Map Device to add modifiers to a Map.
"""


def hit(text, item):
    return RX.Search(text).matches(item)


# what players saw in the game (the bug reports): the roll range and the mod's header line are searched too
check(hit('"(4[7-9]|[5-9].|\\d..).*o sp"', AMULET), "#189: \\d.. took '32(' from the range, so any Spirit lit up")
check(not hit('"(4[7-9]|50)\\(.*o sp"', AMULET), "poe2.re's fix: the number must end at the range's bracket")
check(hit('"(3[0-9]|4\\d|50)\\(.*o sp"', AMULET), "32 is at least 30")
check(hit('"fi.+res"', RING), "#201: 'Modifier — Elemental, Cold, Resistance' matched fi.+res in the game")
check(not hit('"fir.+res"', RING), "no fire resistance")
check(hit('"(3[5-9]|[4-9].|\\d..).*es f"', TABLET), "#185: 34(30-40)% lit up for 35 and more")
check(not hit('"(3[5-9]|40)\\(.*es f"', TABLET), "and with the bracket it doesn't")
check(hit('"lady"', AMULET), "a mod's name")
# the short form players and older searches use
check(hit('"\\+3\\d to spirit"', AMULET) and hit('"^\\+32 to spirit$"', AMULET), "the number without its range")
check(hit('"\\d% increased q"', TABLET), "34% increased Quantity")
# one line at a time, any capitals
check(not hit('"chests.*experience"', TABLET), "a part never runs over two lines")
check(not hit('"rare\\scorpse"', RING), "not even through \\s")
check(hit('"^MAP CONTAINS"', TABLET) and hit('"shrine$"', TABLET) and not hit('"^shrine"', TABLET), "^ and $ per line")
check(hit('"shrine" "chests"', TABLET) and not hit('"shrine" "breach"', TABLET), "every part must match")
check(hit('"breach|shrine"', TABLET), "either/or")
check(not hit('"shrine" "!chests"', TABLET) and hit('"shrine" "!breach|ritual"', TABLET), "! keeps mods out")
# what poe2.re's Vendor page makes
check(hit('"y: r"', AMULET) and not hit('"y: (m|n)"', AMULET), "rarity")
check(hit('"s: (am|ri)"', AMULET) and hit('"s: (am|ri)"', RING) and not hit('"s: (am|ri)"', TABLET), "item class")
check(hit('"m level: (7[5-9]|8\\d)\\b"', AMULET) and not hit('"m level: 8\\d\\b"', AMULET), "item level")
# the game's two shortcuts, tried in the stash search box (1.0.0c, 22 Dec 2026): a whole part "ilvl: 80" is that very item
# level, and "tier: 2" finds no mods (nor waystones). With anything else in the part it's an ordinary regex on the text
check(hit("ilvl:79", AMULET) and hit('"ilvl: 79"', AMULET) and not hit("ilvl:82", AMULET), "ilvl: and a number")
check(not hit("ilvl:7", AMULET) and not hit('"ilvl:7\\d"', AMULET) and not hit('"ilvl"', AMULET), "only the whole number")
check(hit('"!ilvl:79"', AMULET), "with ! the game takes it as text, which no item has")
for no in ('"lady" "tier: 5"', "tier:5"):           # a run on it would never end: the app says what does work
    check('"tier: 5\\)"' in (refused(no) or "") and '"tier 5"' in refused(no), ("tier: and a number finds no mods", refused(no)))
for ok in ('"tier: 5\\)"', '"ier: 5"', '"tier. 5"', '"tier: \\d"', '"tier"', '"\\(tier: 5"', '"tier: 5|zz"'):
    check(hit(ok, AMULET), ("this one does, as text", ok))
GLOVES = """Item Class: Gloves
Rarity: Rare
Oblivion Fingers
Pauascale Gloves
--------
Quality: +20% (augmented)
Energy Shield: 41 (augmented)
--------
Item Level: 50
--------
+18% to Cold Resistance (rune)
--------
{ Suffix Modifier "of the Narwhal" (Tier: 6) — Elemental, Cold, Resistance }
+18(16-20)% to Cold Resistance
"""
check(not hit('"augmented"', GLOVES) and hit('"y: .20%$"', GLOVES), "the game leaves (augmented) out")
check(hit('"rune"', GLOVES), "but not (rune)")
check(hit('"^.18% to cold"', GLOVES) and hit('"\\)% to cold"', GLOVES), "both forms of a roll are searched")
check(not hit('"36% to cold"', GLOVES), "a rune's stat isn't added to a mod's")
rep = RX.Search('"narwhal" "caster" "tier: 6\\)" "!cold, res"').report(GLOVES)
check([l for _t, _ok, l in rep] == ["+18% to Cold Resistance", None] + ["+18% to Cold Resistance"] * 2,
      ("a match on the mod's name or tags shows its stat, not the game's { } line", rep))
FRAC = """Item Class: Amulets
Rarity: Rare
Doom Medallion
Scarlet Pendant
--------
Item Level: 82
--------
{ Fractured Suffix Modifier "of the Sharpshooter" (Tier: 1) — Gem }
+3 to Level of all Projectile Skills (fractured)
{ Prefix Modifier "Stout" (Tier: 5) — Life }
+75(60-79) to maximum Life
{ Prefix Modifier "Sovereign's" (Tier: 2) — Life }
+60(55-64) to maximum Life
"""
check(hit('"^\\+.*ile skills$"', FRAC), "$ finds the end of the stat, before (fractured)")
check(hit('"\\(fractured\\)$"', FRAC), "and the tag itself")
check(hit('"\\+1[3-9]\\d to maximum life"', FRAC), "two mods with the same stat also count added up (135 Life)")
check(not hit('"\\+1[4-9]\\d to maximum life"', FRAC), "135 is not 140")
rep = RX.Search('"ile skills" "o sp" "!life"').report(FRAC)
check([ok for _t, ok, _l in rep] == [True, False, False], rep)
check(rep[0][2] == "+3 to Level of all Projectile Skills" and "maximum Life" in rep[2][2], ("which line matched", rep))

print(count, "checks OK so far: reading and matching")

# ---------------------------------------------------------------- which stats a search looks for, and their odds
P, NAMES, DATA = AX.ModPool(), AX.ModExtra().names, AX.AffixData()
BOW, AMU = P.data["Bows"]["Fanatic Bow"], P.data["Amulets"]["Scarlet Pendant"]
XTRA, ESSENCES = AX.ModExtra(), GD.load_essences()
KB = RX.Known(BOW, NAMES, own=P.own_lines("Bows", "Fanatic Bow"), others=RX.other_groups("Bows", P.data, XTRA, ESSENCES))
KA = RX.Known(AMU, NAMES)
PHYS = DATA.family("Bows", "Prefix", "LocalPhysicalDamagePercent")
SPEED = DATA.family("Bows", "Suffix", "LocalIncreasedAttackSpeed")


def rec(text, known=KB, cls="Bows", **kw):
    return RX.recognize(RX.Search(text), known, NAMES, cls=cls, **kw)


def near(a, b, tol=1e-9):
    return a is not None and b is not None and abs(a - b) <= tol * max(1, abs(a), abs(b))


r = rec('"1(5[5-9]|[67]\\d)\\(.*ed physical damage$"')
row = r.rows[0]
check(row.kind == "stat" and [(p.text, p.tiers, p.side) for p in row.pieces]
      == [("(155-179)% increased Physical Damage", "T1-T2", "Prefix")], [vars(p) for p in row.pieces])
check(near(r.per_orb(row), AX.odds_per_orb(BOW, PHYS, ("T1", "T2"))), ("same odds as the stats window",
                                                                      r.per_orb(row)))
r = rec('"merciless"')
check(r.rows[0].pieces[0].tiers == "T1" and near(r.per_orb(r.rows[0]), AX.odds_per_orb(BOW, PHYS, ("T1",))),
      "a mod's name is one tier")
# part of a tier: 160-179 is 10 of T2's 15 rolls and all of T1
r = rec('"1[67]\\d\\(.*ed physical damage$"')
tot = sum(m[3] for m in AX.eligible(BOW["prefix"], 82))
w = {m[1]: m[3] for m in BOW["prefix"]}
want = 0.5 * (w["LocalIncreasedPhysicalDamagePercent8"] + w["LocalIncreasedPhysicalDamagePercent7"] * 10 / 15) / tot
check(near(r.per_orb(r.rows[0]), want), ("160+ physical", r.per_orb(r.rows[0]), want))
check(r.rows[0].pieces[0].text == "(160-179)% increased Physical Damage", r.rows[0].pieces[0].text)
# both forms of the text give the same stats
check(near(r.per_orb(r.rows[0]), rec('"1[67]\\d% increased phys"').per_orb(rec('"1[67]\\d% increased phys"').rows[0])),
      "the short form is recognized the same")
# either/or
r = rec('"merciless|of acclaim"')
check(len(r.rows) == 1 and [p.tiers for p in r.rows[0].pieces] == ["T1", "T1"], "either/or is one row")
check(near(r.per_orb(r.rows[0]), AX.odds_per_orb(BOW, PHYS, ("T1",)) + AX.odds_per_orb(BOW, SPEED, ("T1",))),
      "either/or adds up")
r = rec('"\\d physical damage|cold damage|fire damage|attack speed|increased critical hit"')
check(r.rows[0].kind == "stat" and all(p.known for p in r.rows[0].pieces), [vars(p) for p in r.rows[0].pieces])

# the cost of a goal the stats window can also make: the same simulation, so the same orbs
goal = [AX.Target(PHYS, ("T1", "T2")), AX.Target(SPEED, ("T1",))]
old = AX.simulate(BOW, goal, 2, 82, "None", trials=60, max_rolls=30000, seed=5)["rolls"]
r = rec('"1(5[5-9]|[67]\\d)\\(.*ed physical damage$" "1[789]\\(17.*ck sp"')
check(r.status() == "exact", r.status())
check(r.simulate(82, "None", trials=60, max_rolls=30000, seed=5)["rolls"] == old, "same rolls as the stats window")

# what the app doesn't know
r = rec('"merciless" "zzz"')
check(r.status() == "atleast" and r.rows[1].kind == "unknown" and not r.rows[1].pieces[0].known, "at least")
check(rec('"merciless|zzz"').status() == "unknown", "either/or with an unknown side: it could be cheaper")
check(rec('"zzz"').status() == "none", "nothing recognized")
r = rec('"merciless" "ilvl: 82"')
check(r.rows[1].kind == "item" and r.status() == "exact", ("about the item itself", r.rows[1].kind, r.status()))
check(rec('"merciless" "ilvl:8\\d"').rows[1].kind == "unknown", "and this isn't in any item's text")
r = rec('"merciless|to maximum energy shield"')
check(r.status() == "exact" and [p.known for p in r.rows[0].pieces] == [True, True], "ES exists, but a bow can't have it")
check("can't roll" in r.rows[0].pieces[1].note, r.rows[0].pieces[1].note)
r = rec('"merciless" "to maximum energy shield"')
check(r.status() == "never" and r.rows[1].kind == "never", "a stat this base can't have")
# a part to keep out that the app doesn't know can only make it dearer
r = rec('"merciless" "!zzz"')
check(r.status() == "atleast" and r.rows[1].kind == "keep out" and not r.rows[1].pieces[0].known, (r.status(), r.rows[1].kind))
check(rec('"!zzz"').status() == "none", "nothing recognized, so not 'nothing to roll for'")
r = rec('"merciless" "!physical damage: [1-3]\\d\\d"')
check(r.status() == "atleast", ("a total that has to stay away changes with every roll", r.status()))
check(rec('"merciless" "!thorns"').status() == "exact", "a stat of other items can't come here: nothing to add")
# either/or inside ( ): an unknown side counts there too, digits and bits of words aren't questioned
r = rec('"(of acclaim|zzzt)"')
check(r.status() == "unknown" and any("zzzt" in p.text and not p.known for p in r.rows[0].pieces),
      (r.status(), [vars(p) for p in r.rows[0].pieces]))
for fine in ('"(of acclaim|of renown)"', '"(of acclaim|to maximum energy shield)"', '"1(5[5-9]|[67]\\d|99)\\(.*phys"', '"(ck|zz) sp"'):
    check(rec(fine).status() == "exact", (fine, rec(fine).status()))

# the game's line above a mod lists its tags ("Elemental, Cold, Resistance"), and the search finds those too (poe2.re
# issue 201: fi.+res found a cold resistance). The names are the ones on real items: this wand (22 Dec 2026) and copies
# in Exiled Exchange 2's bug reports (#929, #977, #1053). A tag nobody has seen on an item yet stays a doubt.
def tags_of(cls, base, name, line=""):
    k = RX.Known(P.data[cls][base], NAMES)
    return next(m.tags for m in k.mods if m.name == name and line in " / ".join(m.lines))


for want, got in (("Elemental, Fire, Caster, Gem", tags_of("Wands", "Dueling Wand", "Scorching")),
                  ("Elemental, Fire, Ailment", tags_of("Wands", "Dueling Wand", "of Scorching")),
                  ("Attribute", tags_of("Wands", "Dueling Wand", "of the Virtuoso", "Intelligence")),
                  ("", tags_of("Wands", "Dueling Wand", "Conjuror's", "more Spell Damage")),
                  ("Damage, Physical, Attack", tags_of("Bows", "Fanatic Bow", "Merciless")),
                  ("Attack, Speed", tags_of("Bows", "Fanatic Bow", "of Acclaim")),
                  ("Elemental, Cold, Resistance", tags_of("Amulets", "Scarlet Pendant", "of the Penguin")),
                  ("Chaos, Resistance", tags_of("Amulets", "Scarlet Pendant", "of Expulsion"))):
    check(got == want, ("tags like on a real item", want, got))
own_tag = lambda k, word: {m.id for m in k.mods if word in m.tags.split(", ")}
finds = lambda r: {i for i, d in r.dist.items() if any(d.get(b) for b in d if b)}
r = rec('"^\\{.*physical"')
check(finds(r) == own_tag(KB, "Physical") and len(finds(r)) > 20, "a part finds mods by the tags above them")
check(r.status() == "exact" and not r.rows[0].tags, "and the odds count that")
r = rec('"^\\{.*attack"')
check(finds(r) == own_tag(KB, "Attack") and r.rows[0].tags and r.status() == "unknown",
      "nobody knows whether a bow's % elemental damage shows Attack as well: it could come sooner")
r = rec('"merciless" "!attack"')
check(r.status() == "never" and "attack" in r.why_never(), ("the wanted mod has the tag that is kept out", r.status(), r.why_never()))
check(rec('"!attack" "attack speed"').status() == "never", "every attack speed mod has it too")
check(rec('"merciless" "!caster"').status() == "exact", "no bow mod has that tag")
SCEPTRE = RX.Known(P.data["Sceptres"]["Rattling Sceptre"], NAMES)
r = rec('"!^\\{.*aura"', SCEPTRE, "Sceptres", mode="ta")
check(r.rows[0].tags and r.status() in ("atleast", "none"), ("a tag nobody has seen on an item yet", r.rows[0].tags, r.status()))

# "Physical Damage: 45-75", "Critical Hit Chance: 6.50%", "Requires: Level 79, 163 Dex": the item's own lines are searched
# too (tried in the game, 22 Dec 2026: "energy shield: 62" and "!58 int" worked). Mods change their numbers, nothing else
BOW79 = ("Item Class: Bows\nRarity: Rare\nDoom Song\nFanatic Bow\n--------\nPhysical Damage: 45-75\n--------\n"
         "Requires: Level 79, 163 Dex\n--------\nItem Level: 82\n--------\n")
own = P.own_lines("Bows", "Fanatic Bow")
for line in ("Physical Damage: 45-75", "Critical Hit Chance: 6.50%", "Attacks per Second: 1.20", "Requires: Level 79, 163 Dex",
             "Chaos Damage: 28-64 (chaos)"):
    check(line in own, (line, own))
check(P.own_lines("Body Armours", "Vile Robe") == ["Energy Shield: 171", "Requires: Level 65, 121 Int"],
      P.own_lines("Body Armours", "Vile Robe"))
check(P.own_lines("Rings", "Sapphire Ring") == [("", "Requires: Level 1")], "a ring has none: its level comes from its mods")
check({l.split(":")[0] for l in P.own_lines("Bows") if isinstance(l, str)} == {"Critical Hit Chance", "Attacks per Second"},
      ("what all bows have: a Runeforged Crude Bow deals only chaos damage", P.own_lines("Bows")))
check(any(l.startswith("Block chance: ") for l in P.own_lines("Targes", "Crescent Targe")), P.own_lines("Targes", "Crescent Targe"))
for text, line in (('"attack speed" "!phys"', "Physical Damage"), ('"of acclaim" "!crit"', "Critical Hit Chance"),
                   ('"of acclaim" "!per second"', "Attacks per Second"), ('"of acclaim" "!requires"', "Level 79")):
    for mode in ("chaos", "ta"):
        r = rec(text, mode=mode)
        check(r.status() == "never" and r.blocked()[0] == "never" and line in r.blocked()[1], (text, mode, r.status(), r.blocked()))
# "163 Dex" goes with one mod only: the box ends "Requires: Level 79, 122 (augmented) Dex" after the 122. So "!dex" needs it
CHEAP = "reduced attribute requirements"
for text in ("!dex", "!163 dex", "!\\d dex"):
    r, both = rec(f'"of acclaim" "{text}"'), rec(f'"of acclaim" "!dexterity" "{CHEAP}"')
    check(r.status() == "exact" and [x.implied for x in r.rows] == ["", "", "Requires: Level 79, 163 Dex"], (text, r.status()))
    check(r.rows[2].kind == "stat" and "reduced Attribute Requirements" in r.rows[2].pieces[0].text, vars(r.rows[2]))
    got, want = (AX.summarize(x.simulate(82, "None", trials=400, seed=3, max_rolls=60000)) for x in (r, both))
    check(0.8 < got["mean"] / want["mean"] < 1.25, (text, "it costs what both together cost", got["mean"], want["mean"]))
    r, both = rec(f'"of acclaim" "{text}"', mode="ta"), rec(f'"of acclaim" "!dexterity" "{CHEAP}"', mode="ta")
    check(r.transaug(82)["p"] == both.transaug(82)["p"], (text, r.transaug(82), both.transaug(82)))
check(rec('"!dex"', mode="ta").can_finish(BOW79.replace("Rare", "Magic"), "Suffix"), "an Augmentation can bring it")
check(not rec('"!dex"', mode="ta").can_finish(BOW79.replace("Rare", "Magic"), "Prefix"), "but not as a prefix")
check(rec('"!dex"', item=BOW79 + '{ Suffix Modifier "of the Worthy" (Tier: 5) }\n15% reduced Attribute Requirements\n').fits(), "")
r = rec('"merciless" "crit"')
check([x.kind for x in r.rows] == ["stat", "have"] and r.status() == "exact" and "Critical Hit Chance" in r.rows[1].own,
      ("the bow's own line has it already", [x.kind for x in r.rows]))
check(r.simulate(82, "None", trials=60, seed=5)["rolls"] == rec('"merciless"').simulate(82, "None", trials=60, seed=5)["rolls"],
      "so it costs what the other part costs")
check(rec('"crit"').status() == "done", "every bow matches this")
check(rec('"to crit"').status() == "exact", "and this asks for a mod")
check(rec('"!phys.*attack"').status() == "exact", "a mod's tags aren't the item's own line")
r = rec('"merciless" "!chance: [7-9]"')
check(r.status() == "atleast", ("mods change that number: no odds for it", r.status()))
check(rec('"merciless|chance: [7-9]"').status() == "unknown", "it could be cheaper")
check(rec('"merciless" "!level \\d\\d"').status() == "never", "every rare bow requires a level")
check(rec('"merciless" "!level 8[1-9]"').status() == "atleast", "a mod can raise it")
for cls, base, lines in (("Traps", "Conduit Trap", [("Lightning Damage: 5-15 (lightning)", "Elemental Damage: 5-15 (lightning), 2-3 (other)")]),
                         ("Quarterstaves", "Runeforged Crescent Quarterstaff", ["Elemental Damage: 38-80 (cold), 38-80 (lightning)"])):
    got = [l for l in P.own_lines(cls, base) if "(lightning)" in str(l)]
    check(got == lines, (base, got))
# one name, several bases (four are called Runemastered Grasping Mail): only the item says which one it is
def mail(name, *lines):
    return ("Item Class: Body Armours\nRarity: Rare\nDoom Shell\n" + name + "\n--------\n" + "\n".join(lines[:-1]) + "\n--------\n"
            + lines[-1] + "\n--------\nItem Level: 82\n--------\n"
            '{ Prefix Modifier "Stout" (Tier: 5) — Life }\n+75(60-79) to maximum Life\n'
            '{ Suffix Modifier "of the Student" (Tier: 7) — Attribute }\n+10(9-12) to Intelligence\n')


MASTER, FORGED = "Runemastered Grasping Mail", "Runeforged Grasping Mail"
GRASP = {n: RX.Known(P.data["Body Armours"][n], NAMES, own=P.own_lines("Body Armours", n)) for n in (MASTER, FORGED)}
DEXTER = mail(MASTER, "Evasion Rating: 384", "Runic Ward: 150", "Requires: Level 65, 112 Dex")
STRINT = mail(FORGED, "Armour: 232", "Energy Shield: 64", "Runic Ward: 107", "Requires: Level 65, 61 Str, 61 Int")
check("Runic Ward: 150" not in P.own_lines("Body Armours", MASTER) and any(isinstance(l, tuple) and "Requires: Level 65, 112 Dex" in l
      for l in P.own_lines("Body Armours", MASTER)), P.own_lines("Body Armours", MASTER))
r = rec('"cold res" "!str"', GRASP[MASTER], "Body Armours", base=MASTER, item=DEXTER)
check(r.status() == "exact" and r.blocked() is None, ("this one has no Str", r.status(), r.why_never()))
check(rec('"cold res" "!dex"', GRASP[MASTER], "Body Armours", base=MASTER, item=DEXTER).rows[-1].implied, "but Dex")
check(rec('"cold res" "!str"', GRASP[MASTER], "Body Armours", base=MASTER).status() in ("atleast", "unknown"), "without the item nobody knows")
r = rec('"m life" "evasion rating"', GRASP[FORGED], "Body Armours", base=FORGED, item=STRINT)
check(r.rows[1].kind != "have", ("this one has armour and energy shield", r.rows[1].kind))
check(rec('"m life" "armour:"', GRASP[FORGED], "Body Armours", base=FORGED, item=STRINT).rows[1].kind == "have", "and says so")
check(rec('"runic ward: "', GRASP[MASTER], "Body Armours", base=MASTER).status() == "done", "all four have a Runic Ward")
got = [l for l in P.own_lines("Crossbows", "Runeforged Sturdy Crossbow") if "Lightning" in str(l)]
check("Lightning Damage: 26-297 (lightning)" in str(got), ("85% of 30-271 is lightning, and 0-67 comes on top", got))
ROBE = RX.Known(P.data["Body Armours"]["Vile Robe"], NAMES, own=P.own_lines("Body Armours", "Vile Robe"))
check(rec('"m life" "energy shield"', ROBE, "Body Armours").rows[1].kind == "have", "every robe matches energy shield")
check(rec('"m life" "to maximum energy shield"', ROBE, "Body Armours").rows[1].kind == "stat", "but not the mod")
check(rec('"energy shield: [2-9]\\d\\d"', ROBE, "Body Armours").status() == "none", "a total: no odds for that")
check(rec('"energy shield: \\d{3}"', ROBE, "Body Armours").status() == "done", "171 and up always has three digits")
# a character too weak for the item: the copy says "121 (unmet) Str". Nobody knows if the box does, so both count
WEAK = "Item Class: Bows\nRarity: Rare\nDoom Song\nFanatic Bow\n--------\nRequires: Level 80, 163 (unmet) Dex\n"
check(hit('"163 dex"', WEAK) and hit('"unmet"', WEAK) and not hit('"!163 dex"', WEAK), "with and without (unmet)")
# a base's implicit is there for good too, header line and all
check(P.implicits("Sapphire Ring") == [(["+(20-30)% to Cold Resistance"], "elemental cold resistance")], P.implicits("Sapphire Ring"))
check(P.implicits("Two-Stone Ring") == [], "three rings have that name, with other implicits")
SAPPHIRE = RX.Known(P.data["Rings"]["Sapphire Ring"], NAMES, implicits=P.implicits("Sapphire Ring"))
for text in ('"m life" "!cold"', '"m life" "!ld res"', '"m life" "!\\d% to cold"', '"m life" "!^\\{.*elemental, cold"'):
    check(rec(text, SAPPHIRE, "Rings").status() == "never", (text, rec(text, SAPPHIRE, "Rings").status()))
check([x.kind for x in rec('"m life" "ld res"', SAPPHIRE, "Rings").rows] == ["stat", "have"], "a Sapphire Ring has cold resistance")
r = rec('"m life" "(3\\d|4\\d)% to cold"', SAPPHIRE, "Rings")
check(r.status() == "unknown" and [p.known for p in r.rows[1].pieces] == [True, False], "30% may be there or not: that ring's own roll")
check([x.kind for x in rec('"m life" "ld res"', SAPPHIRE, "Rings", item=RING).rows] == ["stat", "have"], "the item says it too")
# read from an item: its own lines, not the ones its mods bring
BOWTEXT = ("Item Class: Bows\nRarity: Rare\nDoom Song\nFanatic Bow\n--------\nPhysical Damage: 45-75\n"
           "Elemental Damage: 1-2 (cold), 4-5 (lightning)\nCritical Hit Chance: 6.50%\nAttacks per Second: 1.41 (augmented)\n"
           "--------\nRequires: Level 80, 163 Dex\n--------\nItem Level: 82\n--------\n"
           '{ Prefix Modifier "Heated" (Tier: 10) — Damage, Elemental, Fire, Attack }\nAdds 2(1-2) to 4(3-5) Fire Damage\n'
           '{ Suffix Modifier "of Renown" (Tier: 2) — Attack, Speed }\n16(14-16)% increased Attack Speed\n')
check(rec('"merciless" "!phys"', item=BOWTEXT).blocked()[0] == "never", "never on this bow either")
check(rec('"merciless" "!light"', item=BOWTEXT).status() == "exact", "its lightning damage comes from a mod, so it can go")
strange = BOWTEXT.replace("Fanatic Bow", "Brand New Bow")
unknown_base = RX.Known(BOW, NAMES)
check(rec('"merciless" "!crit"', unknown_base, item=strange).blocked()[0] == "never", "a base the app doesn't know says so itself")
check(rec('"merciless" "!phys"', unknown_base, item=strange).blocked()[0] == "never", "it has physical damage without a mod for it")

# parts about the item itself
r = rec('"y: r" "s: bow" "m level: 8\\d" "merciless"')
check([x.kind for x in r.rows] == ["item", "item", "item", "stat"] and r.status() == "exact", [x.kind for x in r.rows])
check(rec('"y: m" "merciless"').status() == "never", "a rare never becomes magic")
check(rec('"s: (am|ri)" "merciless"').status() == "never", "a bow never becomes a ring")

# two parts that can never be on one item
check(rec('"\\+3 to level of all proj" "\\+3 to level of all spell"', KA, "Amulets").status() == "never",
      "one +skill mod per amulet")
check(rec('"merciless" "of the sharpshooter|adds.*cold" "adds.*fire" "adds.*light" "adds.*phys"').status() == "never",
      "four prefixes")
low = rec('"merciless"', ilvl=75)
check(low.status() == "never" and "item level 75" in low.why_never(), "T1 physical needs item level 82")

# mods kept out make it dearer, and the count is right: a direct check with a separate, simpler simulation
r1, r2 = rec('"of acclaim"'), rec('"of acclaim" "!adds"')
c1 = AX.summarize(r1.simulate(82, "None", trials=1500, seed=3))["mean"]
c2 = AX.summarize(r2.simulate(82, "None", trials=1500, seed=3))["mean"]
check(c2 > c1 * 1.15, ("keeping flat damage out costs more", c1, c2))
r = rec('"!adds"')
check(r.status() == "exact" and r.simulate(82, "None", trials=50, seed=3)["rolls"], "only things to keep out")

# what is on the item for good (fractured, implicit, runes) counts as done
fixed = RX.fixed_lines(FRAC)
check(any("Projectile Skills" in l for l in fixed) and not any("maximum Life" in l for l in fixed), fixed)
r = rec('"\\+3 to level of all proj" "1[2-5]\\d\\(.*m life"', KA, "Amulets", item=FRAC)
check([x.kind for x in r.rows] == ["have", "stat"] and r.status() == "exact", [x.kind for x in r.rows])
check([m[0] for m in r.fracs] == ["suffix"] and not rec('"life"', KA, "Amulets", item=AMULET).fracs, "which side is fractured")
check(rec('"life" "!proj"', KA, "Amulets", item=FRAC).status() == "never", "the fractured mod is one to keep out")

# ---------------------------------------------------------------- Transmute & Augment
for need, text in ((2, '"1(5[5-9]|[67]\\d)\\(.*ed physical damage$" "of acclaim"'),
                   (1, '"1(5[5-9]|[67]\\d)\\(.*ed physical damage$|of acclaim"')):
    old = AX.transaug_odds(BOW, goal, need, 82, 0, 0, True)
    new = rec(text, mode="ta").transaug(82, 0, 0, True)
    check(near(new["p"], old["p"]) and near(new["augs"], old["augs"]), (need, new, old))
check(rec('"merciless" "dictator"', mode="ta").status() == "never", "a magic item has one prefix")
check(rec('"y: m" "merciless"', mode="ta").status() == "exact", "the base turns magic")
MAGIC = """Item Class: Bows
Rarity: Magic
Merciless Fanatic Bow
--------
Item Level: 82
--------
{ Prefix Modifier "Merciless" (Tier: 1) — Damage, Physical, Attack }
175(170-179)% increased Physical Damage
"""
two = rec('"merciless" "of acclaim"', mode="ta")
check(two.can_finish(MAGIC, "Suffix"), "an Augment can still add the attack speed")
check(not rec('"merciless" "adds.*fire"', mode="ta").can_finish(MAGIC, "Suffix"), "but not a second prefix")
check(not rec('"of acclaim" "!merciless"', mode="ta").can_finish(MAGIC, "Suffix"), "and it can't remove one")
check(rec('"merciless" "zzz"', mode="ta").can_finish(MAGIC, "Suffix"), "something unknown might still come")

# ---------------------------------------------------------------- before a run: can this ever match on this item?
def blocked(text, item, known=KA, cls="Amulets", **kw):
    return rec(text, known, cls, item=item, **kw).blocked()


check(blocked('"1[2-5]\\d\\(.*m life"', FRAC) is None, "fine")
kind, why = blocked('"s: bow" "m life"', FRAC)
check(kind == "never" and "s: bow" in why, why)
kind, why = blocked('"m level: 8[6-9]" "m life"', FRAC)
check(kind == "never" and "item level" in why.lower(), why)
kind, why = blocked('"m life" "!proj"', FRAC)
check(kind == "never" and "Projectile Skills" in why, why)
# by the app's own mod list, which a patch or a rune can make incomplete: a doubt, not a no
kind, why = blocked('"m life" "zzz"', FRAC)
check(kind == "doubt" and "zzz" in why, why)
kind, why = blocked('"increased attack speed"', FRAC)
check(kind == "doubt" and "can't roll" in why, why)
kind, why = blocked('"\\+3 to level of all spell" "m life"', FRAC)
check(kind == "doubt" and "same group" in why, ("the fractured +3 blocks every other +skills mod", why))

# prefix and suffix slots: a Dusk Ring has 4 and 2, a jewel 2 and 2, and an item says so itself
RINGS, JEWELS = P.data["Rings"], P.data["Jewels"]
four = '"maximum life" "maximum mana" "adds.*cold" "adds.*fire"'
check(rec(four, RX.Known(RINGS["Sapphire Ring"], NAMES), "Rings").status() == "never", "4 prefixes on a normal ring")
dusk = rec(four, RX.Known(RINGS["Dusk Ring"], NAMES), "Rings", slots=P.slots("Rings", "Dusk Ring"))
check(dusk.status() == "exact", "4 prefixes on a Dusk Ring")
life = DATA.family("Rings", "Prefix", "IncreasedLife")
one = rec('"^\\+\\d+ to maximum life"', RX.Known(RINGS["Dusk Ring"], NAMES), "Rings", slots=(4, 2))
plain = rec('"^\\+\\d+ to maximum life"', RX.Known(RINGS["Dusk Ring"], NAMES), "Rings")
check(near(one.per_orb(one.rows[0]) / plain.per_orb(plain.rows[0]), (4 / 6) / (3 / 6)), "4 of 6 slots are prefixes")
check(rec('"m life"', KA, "Amulets", item=AMULET).slots == (2, 2), "read from the Absent Amulet itself")

# the odds for an item start from that very item: what it has, its open slots and every fractured mod on it
HEAD = "Item Class: Bows\nRarity: Rare\nDoom Song\nFanatic Bow\n--------\nItem Level: 82\n--------\n"
COLD = '{ %sPrefix Modifier "Frosted" (Tier: 10) — Damage, Elemental, Cold, Attack }\nAdds 2(1-2) to 4(3-4) Cold Damage%s\n'
FIRE = '{ %sPrefix Modifier "Heated" (Tier: 10) — Damage, Elemental, Fire, Attack }\nAdds 2(1-2) to 4(3-5) Fire Damage%s\n'
ACC = '{ %sPrefix Modifier "Precise" (Tier: 9) — Attack }\n+20(11-32) to Accuracy Rating%s\n'
DEX = '{ Suffix Modifier "of the Mongoose" (Tier: 9) — Attribute }\n+7(5-8) to Dexterity\n'
MANA = '{ Suffix Modifier "of Absorption" (Tier: 8) — Mana }\nGain 3(2-3) Mana per enemy killed\n'
LEVEL = '{ Suffix Modifier "of the Worthy" (Tier: 5) }\n15% reduced Attribute Requirements\n'
STRANGE = '{ Fractured Prefix Modifier "Essences" — Quality }\n+20% to Maximum Quality (fractured)\n'
no, frac = ("", ""), ("Fractured ", " (fractured)")
plain = COLD % no + FIRE % no + ACC % no + DEX + MANA + LEVEL
goal = '"merciless" "of acclaim"'
mean = lambda r, **k: AX.summarize(r.simulate(**dict(dict(trials=700, max_rolls=10**7, seed=4), **k)))["mean"]
easy = '"\\d physical damage" "attack speed"'            # any tier: quick to simulate
base_ = mean(rec(easy))
r = rec(easy, item=HEAD + plain)
check([(m[0], m[2]) for m in r.mods] == [("prefix", False)] * 3 + [("suffix", False)] * 3, r.mods)
check(abs(mean(r) / base_ - 1) < 0.12, ("a full rare without anything wanted: as a random one", mean(r), base_))
one, two = (rec(easy, item=HEAD + t) for t in (COLD % frac + FIRE % no + ACC % no + DEX + MANA + LEVEL,
                                                 COLD % frac + FIRE % frac + ACC % no + DEX + MANA + LEVEL))
check(len(two.fracs) == 2 and mean(two) > mean(one) * 1.15 > base_, ("every fractured mod counts", base_, mean(one), mean(two)))
three = rec(easy, item=HEAD + COLD % frac + FIRE % frac + ACC % frac + DEX + MANA + LEVEL)
check(three.status() == "never" and three.blocked()[0] == "doubt" and "prefix" in three.blocked()[1],
      ("three fractured prefixes leave no room for a fourth", three.status(), three.blocked()))
odd = rec(easy + ' "!cold"', item=HEAD + STRANGE + FIRE % no + ACC % no + DEX + MANA + LEVEL)
check(odd.status() == "exact" and mean(odd, max_rolls=20000, trials=100) < 20 * base_, "a fractured essence mod")
few = rec(easy, item=HEAD + COLD % no + FIRE % no + DEX + MANA)
check(mean(few) > mean(r) * 1.4, ("4 mods hold fewer of the wanted ones at a time", mean(few), mean(r)))
# a Chaos Orb swaps one mod for another: an item never gets more mods than it has, whatever room there is
three_parts = '"\\d physical damage" "attack speed" "to dexterity"'
r = rec(three_parts, item=HEAD + COLD % no + MANA)
check(r.status() == "never" and r.blocked()[0] == "doubt" and "2 mods" in r.why_never(), ("2 mods can't become 3", r.status(), r.why_never()))
r = rec(three_parts, item=HEAD + COLD % no + FIRE % no + MANA)
check(r.status() == "exact" and mean(r, trials=60), "3 mods can")
r = rec(three_parts, item=HEAD + COLD % frac + FIRE % frac + DEX + MANA)
check(r.status() == "never" and "2 mods" in r.why_never(), ("4 mods, 2 of them fractured: 2 can change", r.status(), r.why_never()))
check(rec('"\\d physical damage" "attack speed"', item=HEAD + COLD % frac + FIRE % frac + DEX + MANA).status() == "exact", "2 parts fit")
HYBRID = '"\\d.*physical damage" "accuracy"'                 # one mod can have both
check(rec(HYBRID, item=HEAD + COLD % no).status() == "exact", "one mod with both parts is enough")
check(rec(three_parts, item=(HEAD + COLD % no + MANA).replace("Rare", "Magic")).status() == "exact",
      "a magic item isn't what the odds start from")
# an essence or desecrated mod that is fractured keeps out the others of its group, though a Chaos Orb can't add it
others = RX.other_groups("Body Armours", P.data, XTRA, ESSENCES)
plate_base = next(b for b in P.data["Body Armours"] if P.group("Body Armours", b) and any(
    m[0] == "LocalPhysicalDamageReductionRatingPercent" for m in P.data["Body Armours"][b]["prefix"]))
PLATE = RX.Known(P.data["Body Armours"][plate_base], NAMES, own=P.own_lines("Body Armours", plate_base), others=others)
ESS = ("Item Class: Body Armours\nRarity: Rare\nDoom Shell\n" + plate_base + "\n--------\nItem Level: 82\n--------\n"
       '{ Fractured Prefix Modifier "Essences" — Armour, Evasion, Energy Shield }\n'
       "70(68-79)% increased Armour, Evasion and Energy Shield (fractured)\n" + FIRE.replace("Fire Damage", "maximum Mana") % no + DEX + MANA)
goal_ar = '"impenetrable"'                                     # T1 % increased Armour
check(rec(goal_ar, PLATE, "Body Armours").status() == "exact", "it can roll on the base")
r = rec(goal_ar, PLATE, "Body Armours", item=ESS)
check(r.status() == "never" and "fractured mod stays" in r.why_never(), ("the fractured essence mod blocks it", r.status(), r.why_never()))
check(rec('"to maximum life$"', PLATE, "Body Armours", item=ESS).status() == "exact", "and nothing else")
r = rec('"to maximum life$"', PLATE, "Body Armours", item=ESS.replace("increased Armour, Evasion and Energy Shield", "of something new"))
check(r.status() == "atleast" and "something new" in r.lost_mod, ("a fractured mod nobody knows could be in the way", r.status()))
# a hybrid mod has its own group only, not the groups of both its lines (an alloy's "+# to maximum Mana / +1 to Level of all
# Spell Skills" is in IncreasedMana, so +4 spell skills can still roll beside it)
staves = RX.other_groups("Staves", P.data, XTRA, ESSENCES)
STAFF = RX.Known(P.data["Staves"]["Permafrost Staff"], NAMES, own=P.own_lines("Staves", "Permafrost Staff"), others=staves)
ALLOY = ("Item Class: Staves\nRarity: Rare\nDoom Call\nPermafrost Staff\n--------\nItem Level: 82\n--------\n"
         '{ Fractured Prefix Modifier "Celestial" }\n+160(142-188) to maximum Mana\n+1 to Level of all Spell Skills\n'
         '{ Suffix Modifier "of the Student" (Tier: 7) — Attribute }\n+10(9-12) to Intelligence\n--------\nFractured Item\n')
r = rec('"\\+4 to level of all spell"', STAFF, "Staves", item=ALLOY)
check(r.status() == "exact" and mean(r, trials=60), ("+4 spell skills can roll beside it", r.status(), r.why_never()))
check(rec('"\\d to maximum mana$" "!celestial"', STAFF, "Staves", item=ALLOY).status() == "never", "its own group stays blocked")
# a part that is on the item already counts, also when these orbs can't bring it back. That is no price, and a question first
PENDANT = RX.Known(P.data["Amulets"]["Scarlet Pendant"], NAMES, others=RX.other_groups("Amulets", P.data, XTRA, ESSENCES))
NECK = "Item Class: Amulets\nRarity: Rare\nDoom Locket\nScarlet Pendant\n--------\nItem Level: 82\n--------\n"
WISE = '{ Suffix Modifier "of the Enchanter" (Tier: 2) — Caster, Gem }\n+2 to Level of all Spell Skills\n'
DARK = ('{ Desecrated Prefix Modifier "Ulaman\'s" (Tier: 1) — Damage, Attack }\n'
        "20(15-25)% increased Attack Damage while on Low Life\n")
WEAK_ = '{ Suffix Modifier "of the Student" (Tier: 7) — Attribute }\n+10(9-12) to Intelligence\n'
for text, mod_, floor in (('"\\+2 to level of all spell" "m life"', WISE, 50), ('"mage while on low life" "m life"', DARK, 0)):
    r = RX.recognize(RX.Search(text), PENDANT, NAMES, "Amulets", "Scarlet Pendant", item=NECK + mod_ + WEAK_, min_level=floor)
    check(r.status() == "unknown" and r.fits() and r.only_now() and r.rows[0].kind == "stat", (text, r.status(), r.why_never()))
    check(r.blocked()[0] == "doubt" and "has now" in r.blocked()[1], ("the run asks first", r.blocked()))
    full = NECK + mod_ + '{ Prefix Modifier "Athlete\'s" (Tier: 1) — Life }\n+150(140-159) to maximum Life\n'
    check(RX.recognize(RX.Search(text), PENDANT, NAMES, "Amulets", "Scarlet Pendant", item=full).status() == "done", "and can be done")
r = RX.recognize(RX.Search('"\\+2 to level of all spell" "m life"'), PENDANT, NAMES, "Amulets", "Scarlet Pendant", item=NECK + WISE + WEAK_)
check(r.status() == "exact" and not r.only_now(), "a normal Chaos Orb can bring +2 back")
check(rec('"mage while on low life"', PENDANT, "Amulets", base="Scarlet Pendant").status() == "never", "without the item it can't roll")
# the regex and the item level box can disagree
r = rec('"merciless" "ilvl: 75"')
check(r.status() == "never" and "75" in r.why_never() and "82" in r.why_never(), ("the box says 82", r.status(), r.why_never()))
check(rec('"merciless" "m level: 8[2-6]"').status() == "exact" and rec('"of ire" "m level: 8[2-6]"', ilvl=70).status() == "never",
      "a range of levels too")
# no orb changes a corrupted item
r = rec(easy, item=HEAD + plain + "--------\nCorrupted\n")
check(r.status() == "never" and r.blocked()[0] == "never" and "corrupted" in r.blocked()[1].lower(), (r.status(), r.blocked()))
check(rec('"adds.*cold"', item=HEAD + plain + "--------\nCorrupted\n").status() == "done", "it can match as it is")
# the part it has already costs nothing more, and one part missing is never "at least" the price of both
HASTE = '{ Suffix Modifier "of Acclaim" (Tier: 1) — Attack, Speed }\n18(17-19)% increased Attack Speed\n'
r = rec('"of acclaim" "\\d physical damage"', item=HEAD + COLD % no + FIRE % no + ACC % no + HASTE + DEX + MANA)
check(mean(r) < mean(rec('"of acclaim" "\\d physical damage"')) * 0.97, "starts with one of the two")
r = rec('"of acclaim" "zzz"', item=HEAD + COLD % no + FIRE % no + ACC % no + HASTE + DEX + MANA)
check(r.status() == "unknown" and r.has_known(), ("it only lacks what the app doesn't know: no price for that", r.status()))
r = rec('"of acclaim"', item=HEAD + COLD % no + HASTE)
check(r.status() == "done", "this item matches already")
# the chance per orb of one part goes by the item too: with a fractured prefix, suffixes are rolled 3 times in 5
check(near(one.per_orb(one.rows[1]) / rec(easy).per_orb(rec(easy).rows[1]), 0.6 / 0.5), one.per_orb(one.rows[1]))
check(rec('"attack speed"', item=HEAD.replace("Rare", "Magic") + COLD % no).mods == [], "a magic item isn't where the rolling starts")
# nearly every rare has it: that is quick, not impossible
r = rec('"damage|speed|life|mana|level of|dexterity|attribute|accuracy|crit"', RX.Known(BOW, NAMES))
check(r.status() == "exact" and r.simulate(trials=20, seed=1)["easy"], ("any rare matches", r.status()))
# a line with thousands of rolls: every one counts once
KM = RX.Known(P.data["Two Hand Maces"][next(iter(P.data["Two Hand Maces"]))], NAMES)
big = max((l for m in KM.mods for l in m.lines), key=lambda l: len(RX._rolls(l, 10**9)[1]))
top = max(RX._rolls(big, 10**9)[1], key=lambda x: [float(v) for v in x[0]])[0]
r = RX.recognize(RX.Search(f'"to {top[-1]}\\("'), KM, NAMES, cls="Two Hand Maces")
mod_ = next(m for m in KM.mods if big in m.lines)
rolls_ = RX._rolls(big, 10**9)[1]
check(near(sum(p for b, p in r.dist[mod_.id].items() if b), sum(1 for x in rolls_ if x[0][-1] == top[-1]) / len(rolls_)),
      ("the top roll is as rare as it is", len(rolls_)))
check(rec('"\\d"', RX.Known(JEWELS["Ruby"], NAMES), "Jewels").slots == (2, 2), "jewels")

# "str", "dex", "int": the requirement line has them on every item, until a mod lowers the requirement
OWN = lambda cls, base: RX.Known(P.data[cls][base], NAMES, own=P.own_lines(cls, base), implicits=P.implicits(base))
for cls, base, word, stat in (("Body Armours", "Warlord Cuirass", "str", "fire res"), ("Foci", "Tasalian Focus", "int", "cold res"),
                              ("Bows", "Warmonger Bow", "dex", "attack speed")):
    known = OWN(cls, base)
    r, plain_ = rec(f'"{word}" "{stat}"', known, cls, base=base), rec(f'"{stat}"', known, cls, base=base)
    check(r.status() == "exact" and r.rows[0].kind == "have" and word in r.rows[0].own.lower(), (word, r.status(), vars(r.rows[0])))
    check(near(mean(r), mean(plain_), 0.2), (word, "costs what the other part costs", mean(r), mean(plain_)))
    check(rec(f'"{word}"', known, cls, base=base).status() == "done", (word, "alone: nothing to roll for"))
    check(all(not b & 1 << 2 for b in (r._bits(["{ Prefix Modifier }", "+10 to Strength"]),)) and r.rows[2].term.neg, "the hidden part")
    low = "Item Class: %s\nRarity: Magic\n%s\n--------\nRequires: Level 80, 90 (augmented) %s\n--------\nItem Level: 82\n--------\n" \
          '{ Suffix Modifier "of the Worthy" (Tier: 5) }\n25%% reduced Attribute Requirements\n' % (cls, base, word.title())
    if word != "int":                                               # some prefix names have "int" in them
        check(not rec(f'"{word}"', known, cls, base=base, mode="ta").can_finish(low, "Prefix"), (word, "no orb brings the word back"))
check(rec('"str" "!dex"', OWN("Body Armours", "Warlord Cuirass"), "Body Armours", base="Warlord Cuirass").status() in ("done", "exact"),
      "a Strength base has no Dex to keep out")
# a belt's charm slots are an implicit with a line above it, also before an item is copied
FINE = OWN("Belts", "Fine Belt")
check(rec('"!charm }" "m life"', FINE, "Belts", base="Fine Belt").status() == "never", "every belt has that line")
r = rec('"charm }" "m life"', FINE, "Belts", base="Fine Belt")
check(r.status() == "exact" and near(mean(r), mean(rec('"m life"', FINE, "Belts", base="Fine Belt")), 0.2), ("and it costs nothing", r.status()))
# an item that grants a skill at level 18 never shows level 17
RATTLE = next(x for x in open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "real_items.txt"), encoding="utf-8").read().split("=====") if "Rattling Sceptre" in x).strip()
SCEPTRE = OWN("Sceptres", "Rattling Sceptre")
lvl = int(re.search(r"Grants Skill: Level (\d+)", RATTLE).group(1))
r = rec(f'"level {lvl - 1} skel" "m life"', SCEPTRE, "Sceptres", item=RATTLE, base="Rattling Sceptre")
check(r.status() == "never" and r.blocked() and "this one doesn't" in r.why_never(), (lvl, r.status(), r.why_never()))
r = rec(f'"level {lvl} skel"', SCEPTRE, "Sceptres", item=RATTLE, base="Rattling Sceptre")
check(r.rows[0].kind == "have" and r.status() == "done", (lvl, r.status(), r.rows[0].kind))
check(rec('"level 17 skel"', SCEPTRE, "Sceptres", base="Rattling Sceptre").status() != "never", "without an item it can have any level")
# waystones and tablets: recognized, but nobody knows their roll odds
W = AX.ModExtra().maps["Waystones"]
KW = RX.known_maps(W)
r = RX.recognize(RX.Search('"m rar.*([5-9]\\d|\\d..)%" "!ignited ground|chilled ground|zzz" "er 1[56]\\)"'), KW, NAMES,
                 cls="Waystones", mode="wr")
check([x.kind for x in r.rows] == ["total", "keep out", "item"], [(x.kind, [p.text for p in x.pieces]) for x in r.rows])
check(r.rows[0].pieces[0].text == "Item Rarity 50% or more", r.rows[0].pieces[0].text)
check([p.known for p in r.rows[1].pieces] == [True, True, False], [vars(p) for p in r.rows[1].pieces])
check(r.status() == "noodds", r.status())

check(not set(P.data) - set(RX.ITEM_CLASSES), ("item types missing from RX.ITEM_CLASSES", set(P.data) - set(RX.ITEM_CLASSES)))

# how fast: a long search over the biggest pools, since it runs while the player types
import time
slowest = 0
for cls in P.data:
    base = max(P.data[cls], key=lambda b: sum(len(v) for v in P.data[cls][b].values()))
    t = time.time()
    RX.recognize(RX.Search('"(1[2-9]\\d|[2-9]\\d\\d)\\(.*m life" "(3[6-9]|4\\d)\\(.*(re|ld|ng|os) res" "\\d.*crit|speed$" '
                           '"!thorns|light rad|mana per" "adds.*(cold|fire)|spirit"'),
                 RX.Known(P.data[cls][base], NAMES), NAMES, cls=cls)
    slowest = max(slowest, time.time() - t)
print(f"slowest item type: {slowest:.2f}s")
check(slowest < 4, "recognizing has to keep up with typing")
print(count, "checks OK so far: recognizing, odds and cost")

# ---------------------------------------------------------------- the goal of a run
asked = []


def known_for(cls, base, item=None):
    asked.append((cls, base))
    return RX.Known(P.data[cls][base or "Scarlet Pendant"], NAMES)


g = RX.Goal(RX.Search('"^\\+3 to level of all proj" "maximum life"'), known_for, NAMES, lambda c, t: "Scarlet Pendant")
check([h.describe() for h in g.hits(FRAC)] == ["+3 to Level of all Projectile Skills", "+75 to maximum Life"],
      [h.describe() for h in g.hits(FRAC)])
check(g.hits(AMULET) == [] and g.describe() == "your regex", "no hits unless every part matches")
check([h.describe() for h in RX.Goal(RX.Search('"!fire"'), known_for, NAMES, lambda c, t: "").hits(FRAC)]
      == ["none of the mods you keep out"], "only things to keep out")
TWO = AMULET + '{ Suffix Modifier "of the Virtuoso" (Tier: 1) — Attribute }\n+32(31-33) to Intelligence\n'
check(g.blocked(TWO) is None and g.on(TWO) is g.on(TWO) and len(asked) == 1, "worked out once per base")
check(g.blocked(AMULET)[0] == "doubt" and "1 mod " in g.blocked(AMULET)[1], ("with one mod it can't have both", g.blocked(AMULET)))
check(g.missing(AMULET) == ['"^\\+3 to level of all proj"', '"maximum life"'], g.missing(AMULET))
check(RX.Goal(RX.Search('"!fire" "proj"'), known_for, NAMES, lambda c, t: "").missing(RING.replace("Cold", "Fire"))
      == ["+21% to Fire Resistance (kept out)", '"proj"'], "what is in the way")
