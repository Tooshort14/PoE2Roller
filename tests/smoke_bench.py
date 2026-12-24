# Forgemaster's Bench, the rules: which copied items go in three at a time, what comes out, and why the rest stays
# (poe2_bench.py, no window and no clicks). The item texts are real ones from tests/real_items.txt, a few with another
# name or number in them. Run: python tests/smoke_bench.py
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import poe2_bench as BN
import poe2_regex as RX
count = 0


def check(cond, msg):
    global count
    if not cond:
        print("FAIL", msg)
        raise SystemExit(1)
    count += 1


with open(os.path.join(HERE, "real_items.txt"), encoding="utf-8") as f:
    ITEMS = f.read().strip("\n").split("\n=====\n")
real = lambda *parts: next(t for t in ITEMS if all(p in t for p in parts))
TABLET = real("Challenger's Irradiated Tablet of the Cartographer")
tablet = lambda uses=10, name="Challenger's Irradiated Tablet of the Cartographer", rarity="Magic": TABLET.replace(
    "1 use remaining", f"{uses} use{'' if uses == 1 else 's'} remaining").replace(
    "Challenger's Irradiated Tablet of the Cartographer", name).replace("Rarity: Magic", f"Rarity: {rarity}")
check(tablet(1) == TABLET and "\n7 uses remaining\n" in tablet(7), "a real tablet with 1 use left, as the game writes it")
WHITE = real("Rarity: Normal\nWaystone (Tier 15)")
way = lambda tier, text=WHITE: text.replace("(Tier 15)", f"(Tier {tier})")
MAGIC_WAY = real("Fleeting Waystone (Tier 15)")
RARE_WAY = next(t for t in ITEMS if "Waystone (Tier 15)" in t and "Rarity: Rare" in t).replace("\n--------\nCorrupted", "")
CHARM = real("Examiner's Thawing Charm of the Medic")
JEWEL = real("Rapture Eye\nEmerald")
RING = real("Victory Hold\nTopaz Ring")
AMULET = real("Grim Pendant\nSolar Amulet")
stack = lambda name, n=1, most=10, cls="Stackable Currency": (
    f"Item Class: {cls}\nRarity: Currency\n{name}\n--------\nStack Size: {n}/{most}\n--------\nSome text")


def plan(*texts, keep=None):
    return BN.plan([BN.look(t, (i % 5, i // 5)) for i, t in enumerate(texts)], keep)


# ---------------------------------------------------------------- reading one item
t = BN.look(tablet(7), (2, 3))
check((t.cls, t.base, t.rarity, t.uses, t.ilvl, t.cell) == ("Tablet", "Irradiated Tablet", "Magic", 7, 66, (2, 3)) and not t.why,
      vars(t))
check(BN.look(tablet(1)).uses == 1, "1 use remaining")
check(BN.look(CHARM).base == "Thawing Charm", "the base of a magic item is its name without the two mod names")
check(BN.look(CHARM.replace(" of the Medic\n", "\n").replace('{ Suffix Modifier "of the Medic" (Tier: 3) }\n'
                            "24(21-25)% Chance to gain a charge when you kill an enemy\n", "")).base == "Thawing Charm",
      "with one mod too")
check((BN.look(JEWEL).base, BN.look(RING).base, BN.look(AMULET).base) == ("Emerald", "Topaz Ring", "Solar Amulet"), "rare ones")
check(BN.look(JEWEL.replace("Emerald", "Time-Lost Emerald")).base == "Time-Lost Emerald", "Time-Lost ones are their own base")
check(BN.look(MAGIC_WAY).tier == 15 and BN.look(way(3)).tier == 3, "a waystone's tier")
check(BN.look(way(7, RARE_WAY)).key == BN.look(way(7)).key == BN.look(way(7, MAGIC_WAY)).key, "any rarity goes with any other")
check(BN.look(RING).key != BN.look(RING.replace("Rarity: Rare\nVictory Hold", "Rarity: Unique\nVictory Hold")).key, "not here")

# what never goes in, and why
for text, why in ((real("Overseer Tablet", "Unidentified\n"), "not identified"),
                  (real("Overseer Tablet", "Unidentified (Tier 3)\n"), "not identified"),
                  (next(t for t in ITEMS if "Waystone (Tier 15)" in t and "Corrupted" in t), "corrupted"),
                  (RING + "\n--------\nMirrored", "mirrored"),
                  (RING.replace("Rarity: Rare\nVictory Hold", "Rarity: Normal"), "normal (white)"),
                  (WHITE, "Tier 15 already"), (way(16, RARE_WAY), "Tier 15 already"),
                  (real("Heavy Belt"), "bigger than one cell"), (real("Ultimate Life Flask"), "bigger than one cell"),
                  (real("Amphora Relic"), "bigger than one cell"),
                  (stack("Chaos Orb", 14, 20), "no recipe"), (stack("Greater Iron Rune", 9), "no recipe"),
                  (stack("Perfect Iron Rune", 9), "no recipe"), (stack("Masterwork Rune", 9), "no recipe"),
                  (stack("Greater Rune of Leadership", 9), "no recipe"), (stack("Essence of Insanity", 9), "no recipe"),
                  (stack("Essence of the Sanguar", 9), "no recipe"), (stack("Bloodbound Essence", 9), "no recipe"),
                  (stack("Ancient Liquid Envy", 9), "no recipe"), (stack("Concentrated Liquid Isolation", 9), "no recipe"),
                  (stack("Potent Liquid Contempt", 9), "no recipe"), (stack("Tzamoto's Soul Core of Ferocity", 9), "no recipe"),
                  ("Item Class: Omen\nRarity: Currency\nOmen of Whittling\n--------\nStack Size: 3/10", "no recipe"),
                  ("Item Class: Support Gems\nRarity: Gem\nFist of War\n--------\nx", "no recipe")):
    t = BN.look(text)
    check(why in t.why, (why, t.why, text[:80]))
    swaps, left = plan(text, text, text)
    check(not swaps and len(left) == 3 and all(why in w for _t, w in left), (why, left))
check("one cell" not in BN.look(CHARM).why and not BN.look(CHARM).why, "charms, rings, amulets and jewels take one cell")
sanctified = BN.look(RING + "\n--------\nSanctified")
check(not sanctified.why, "sanctified items work (poe2wiki)")

# ---------------------------------------------------------------- three of the same
swaps, left = plan(tablet(2), tablet(3), tablet(4))
check(len(swaps) == 1 and not left and swaps[0].times == 1 and swaps[0].on, swaps)
check(swaps[0].goes_in == "3 × Irradiated Tablet, magic" and swaps[0].comes_out == "a new one, 9 uses (2 + 3 + 4)",
      (swaps[0].goes_in, swaps[0].comes_out))
check([t.cell for t in swaps[0].things] == [(0, 0), (1, 0), (2, 0)], "the cells they are in")
swaps, left = plan(tablet(10), tablet(10), tablet(10))
check(swaps[0].comes_out == "a new one, 10 of 30 uses", swaps[0].comes_out)
# another type, another rarity or a unique one doesn't go with them
other = tablet(5, "Challenger's Breach Tablet of the Cartographer")
rare = tablet(5, "Legendary Rite\nIrradiated Tablet", "Rare")
swaps, left = plan(tablet(5), tablet(5), other, rare)
check(not swaps and len(left) == 4 and all(w == "no three of them" for _t, w in left), left)
# the ones with the most uses are left over, and the rest is shared out so that few uses are lost
swaps, left = plan(tablet(10), tablet(1), tablet(9), tablet(1), tablet(9), tablet(9), tablet(1))
check(len(swaps) == 2 and [t.uses for t, _w in left] == [10], left)
check(sum(min(10, sum(t.uses for t in s.things)) for s in swaps) == 20, [[t.uses for t in s.things] for s in swaps])

swaps, left = plan(way(12), way(12, MAGIC_WAY), way(12, RARE_WAY), way(11), way(11), way(13))
check(len(swaps) == 1 and swaps[0].goes_in == "3 × Waystone (Tier 12)" and swaps[0].comes_out == "a Tier 13 waystone",
      (swaps[0].goes_in, swaps[0].comes_out))
check(sorted(t.tier for t, _w in left) == [11, 11, 13], left)
swaps, left = plan(way(14), way(14), way(14))
check(swaps[0].comes_out == "a Tier 15 waystone", swaps[0].comes_out)
# with enough of each, three of one rarity go together
swaps, left = plan(way(5), way(5, RARE_WAY), way(5), way(5, RARE_WAY), way(5), way(5, RARE_WAY))
check([len({t.rarity for t in s.things}) for s in swaps] == [1, 1], [[t.rarity for t in s.things] for s in swaps])

# a new ring, amulet, jewel or charm has the lowest item level of the three: like goes with like, the lowest stays
lvl = lambda text, n: "\n".join(f"Item Level: {n}" if l.startswith("Item Level:") else l for l in text.split("\n"))
swaps, left = plan(lvl(JEWEL, 60), lvl(JEWEL, 82), lvl(JEWEL, 55), lvl(JEWEL, 81), lvl(JEWEL, 58), lvl(JEWEL, 79), lvl(JEWEL, 20))
check(sorted(sorted(t.ilvl for t in s.things) for s in swaps) == [[55, 58, 60], [79, 81, 82]] and
      [t.ilvl for t, _w in left] == [20], [[t.ilvl for t in s.things] for s in swaps])
check({(s.goes_in, s.comes_out) for s in swaps} == {("3 × Emerald, rare", "a new one, item level 79"),
                                                    ("3 × Emerald, rare", "a new one, item level 55")}, [vars(s) for s in swaps])
swaps, left = plan(CHARM, CHARM.replace("Examiner's", "Sapper's"), CHARM)
check(len(swaps) == 1 and swaps[0].goes_in == "3 × Thawing Charm, magic", swaps)
# a Wombgift has an item level and doesn't stack: 79 + 80 + 80 made a level 79 one of another type (tried in the game)
gift = lambda name, level, blood, item: f"""Item Class: Wombgifts
Rarity: Currency
{name} Wombgift
--------
Item Level: {level}
Requires {blood} Hiveblood
--------
Can grow into a {item} on the Genesis Tree
--------
Place this item into the {item.lower()} womb on the Genesis Tree. Right click to retrieve from the Genesis Tree."""
BANDED, SIGNET, LOW = gift("Banded", 79, 846, "Belt"), gift("Signet", 80, 1023, "Ring"), gift("Signet", 79, 952, "Ring")
check(BN.look(SIGNET).stack is None and BN.look(SIGNET).ilvl == 80 and not BN.look(SIGNET).why, vars(BN.look(SIGNET)))
swaps, left = plan(LOW, SIGNET, SIGNET, BANDED)
check(len(swaps) == 1 and (swaps[0].goes_in, swaps[0].comes_out, swaps[0].times) == (
      "3 × Signet Wombgift", "a random Wombgift, item level 79", 1), [vars(s) for s in swaps])
check([(t.name, w) for t, w in left] == [("Banded Wombgift", "no three of them")], left)
swaps, left = plan(LOW, SIGNET, SIGNET, SIGNET)
check(swaps[0].comes_out == "a random Wombgift, item level 80" and [t.ilvl for t, _w in left] == [79], "the lowest one stays")
# uniques: three of the same one, and the player ticks them himself
UNI = real("Arakaali's Gift")
swaps, left = plan(UNI, UNI, UNI.replace("Arakaali's Gift", "Beira's Anguish"), UNI)
check(len(swaps) == 1 and not swaps[0].on and swaps[0].goes_in == "3 × Arakaali's Gift, unique" and len(left) == 1, swaps)

# ---------------------------------------------------------------- stacks
for name, n, times, out, rest in (
        ("Lesser Iron Rune", 7, 2, "2 × Iron Rune", 1), ("Iron Rune", 3, 1, "Greater Iron Rune", 0),
        ("Lesser Essence of the Body", 10, 3, "3 × Essence of the Body", 1),
        ("Essence of Haste", 5, 1, "Greater Essence of Haste", 2),
        ("Greater Essence of the Body", 4, 1, "a random Greater Essence", 1),
        ("Perfect Essence of Ice", 3, 1, "a random Perfect Essence", 0),
        ("Diluted Liquid Ire", 3, 1, "Diluted Liquid Guilt", 0), ("Diluted Liquid Greed", 6, 2, "2 × Liquid Paranoia", 0),
        ("Liquid Despair", 3, 1, "Concentrated Liquid Fear", 0),
        ("Concentrated Liquid Suffering", 3, 1, "Concentrated Liquid Isolation", 0),
        ("Soul Core of Tacati", 9, 3, "3 × a random Soul Core", 0),
        ("Flesh Catalyst", 20, 6, "6 × a random catalyst", 2), ("Uul-Netol's Catalyst", 3, 1, "a random catalyst", 0),
        ("Lavish Wombgift", 3, 1, "a random Wombgift", 0)):
    swaps, left = plan(stack(name, n, 20))
    check(len(swaps) == 1 and not left, (name, swaps, left))
    s = swaps[0]
    check((s.times, s.comes_out, s.rest, s.on, len(s.things)) == (times, out, rest, True, 1), (name, vars(s)))
    check(s.goes_in == f"{3 * times} × {name}", s.goes_in)
swaps, left = plan(stack("Lesser Iron Rune", 2))
check(not swaps and left[0][1] == "no three of them", left)
# "Stack Size: 1,234/5,000" is one number
check(BN.look(stack("Flesh Catalyst", "1,234", "5,000")).stack == 1234, "big stacks")
# stacks of the same thing join in the bench's slots (tried in the game): as many go in as three full stacks
swaps, left = plan(stack("Storm Rune", 2), stack("Storm Rune", 1))
check(len(swaps) == 1 and len(swaps[0].things) == 2 and swaps[0].times == 1 and not left, swaps)
swaps, left = plan(stack("Storm Rune", 10), stack("Storm Rune", 5))
check([(s.times, s.rest, len(s.things)) for s in swaps] == [(5, 0, 2)] and not left, [vars(s) for s in swaps])
swaps, left = plan(*[stack("Storm Rune", 1)] * 7)
check([(s.times, s.rest, len(s.things)) for s in swaps] == [(2, 1, 7)] and not left, [vars(s) for s in swaps])
swaps, left = plan(*[stack("Storm Rune", 10)] * 4, stack("Storm Rune", 2))
check([(s.times, s.rest, len(s.things)) for s in swaps] == [(10, 0, 3), (4, 0, 2)] and not left, [vars(s) for s in swaps])

# ---------------------------------------------------------------- the player's own search
keep = RX.Search('"quantity of waystones"').matches
swaps, left = plan(tablet(2), tablet(3), tablet(4), keep=keep)
check(not swaps and [w for _t, w in left] == ["matches your search"] * 3, left)
plain = tablet(4).replace("Quantity of Waystones", "Gold")
swaps, left = plan(plain, tablet(3), plain, plain, keep=keep)
check(len(swaps) == 1 and [t.cell for t, _w in left] == [(1, 0)] and all("Gold" in t.text for t in swaps[0].things), left)
# the search sees the game's own words (another language), not the translated text
t = BN.look(plain, (0, 0), raw=tablet(2))
check(BN.plan([t], keep)[1][0][1] == "matches your search", "raw text")

# ---------------------------------------------------------------- order: a list that reads like the inventory
texts = [stack("Lesser Iron Rune", 3), way(3), way(3), way(3), tablet(), tablet(), tablet()]
swaps, left = plan(*texts)
check([s.things[0].cell for s in swaps] == [(0, 0), (1, 0), (4, 0)], [s.things[0].cell for s in swaps])
check(BN.plan([], None) == ([], []), "nothing read")

# ---- what pays off today (Prices page): three in against the one that comes out, at the exchange's prices
P = {"lesser body rune": .001, "body rune": .01, "greater body rune": .02, "essence of haste": .1, "greater essence of haste": .25, "liquid envy": .1, "liquid disgust": .5,
     "greater essence of the body": .05, "greater essence of flames": .75, "greater essence of ice": .10, "soul core of tacati": 1, "chaos orb": .04, "storm rune": .3, "essence of the abyss": .1}
rows = {r.goes_in: r for r in BN.pays(P)}
r = rows["Lesser Body Rune"]
check(r.comes_out == "Body Rune" and abs(r.cost - .003) < 1e-9 and abs(r.worth - .01) < 1e-9 and abs(r.gain - .007) < 1e-9 and r.loses is None, vars(r))
check(rows["Body Rune"].gain < 0 and rows["Liquid Envy"].comes_out == "Liquid Disgust", "three can be worth more than the one")
check("Storm Rune" not in rows and "Essence of the Abyss" not in rows and "Chaos Orb" not in rows and "Liquid Disgust" not in rows, "no price for the new one, no recipe: unknown, never counted")
g = rows["Greater Essence of the Body"]
check(g.comes_out == "a random Greater Essence" and abs(g.worth - (.25 + .05 + .75 + .10) / 4) < 1e-9 and g.of == 4 and g.loses == 2, vars(g))
check(rows["Greater Essence of Flames"].loses == 4, "dear ones in: every result loses")
check("Soul Core of Tacati" not in rows, "one known price isn't an average")
order = [r.gain for r in BN.pays(P)]; check(order == sorted(order, reverse=True), "best first")
v = {r.goes_in: r.traded for r in BN.pays(P, {"lesser body rune": 40, "body rune": 2})}
check(v["Lesser Body Rune"] == 2 and v["Liquid Envy"] is None, "how much of it is traded: the smaller of both sides, unknown without a number")
check(BN.pays({}) == [], "no prices")
# a dear result that hardly anyone buys: the average only pays off because of it
E = {f"greater essence of {x}": .05 for x in "abcdefghij"}; E["greater essence of gold"] = 20.0
V = {k: 300.0 for k in E}; V["greater essence of gold"] = .1
r = {x.goes_in: x for x in BN.pays(E, V)}["Greater Essence of A"]
check(r.gain > 1.7 and r.thin and r.loses == 10, vars(r))
part = {k: 300.0 for k in E}; del part["greater essence of gold"]
r = {x.goes_in: x for x in BN.pays(E, part)}["Greater Essence of A"]; check(r.thin, "how much of the dear one is sold isn't known, of the others it is: say so")
check(not {x.goes_in: x for x in BN.pays(E, {})}["Greater Essence of A"].thin and not {x.goes_in: x for x in BN.pays(E, {k: 300.0 for k in E})}["Greater Essence of A"].thin, "not said when it isn't known, or sells well")
print(count, "checks passed")
