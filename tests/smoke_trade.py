# Price check: trade stat matching and the search link (offline: a sample of the trade site's stat list).
# Run: python tests/smoke_trade.py
import itertools, json, os, random, re, sys, tempfile, time, urllib.parse
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import poe2_trade as TR

# Real entries from the live list (2026-12-14): no "+" in texts, and local/global crit share one text.
RAW = {"result": [
    {"id": "explicit", "entries": [
        {"id": "explicit.stat_3299347043", "text": "# to maximum Life", "type": "explicit"},
        {"id": "explicit.stat_1050105434", "text": "# to maximum Mana", "type": "explicit"},
        {"id": "explicit.stat_4015621042", "text": "#% increased Energy Shield", "type": "explicit"},
        {"id": "explicit.stat_4052037485", "text": "# to maximum Energy Shield (Local)", "type": "explicit"},
        {"id": "explicit.stat_1509134228", "text": "#% increased Physical Damage", "type": "explicit"},
        {"id": "explicit.stat_1940865751", "text": "Adds # to # Physical Damage", "type": "explicit"},
        {"id": "explicit.stat_3372524247", "text": "#% to Fire Resistance", "type": "explicit"},
        {"id": "explicit.stat_210067635", "text": "#% increased Attack Speed (Local)", "type": "explicit"},
        {"id": "explicit.stat_681332047", "text": "#% increased Attack Speed", "type": "explicit"},
        {"id": "explicit.stat_803737631", "text": "# to Accuracy Rating", "type": "explicit"},
        {"id": "explicit.stat_691932474", "text": "# to Accuracy Rating (Local)", "type": "explicit"},
        {"id": "explicit.stat_809229260", "text": "# to Armour", "type": "explicit"},
        {"id": "explicit.stat_3484657501", "text": "# to Armour (Local)", "type": "explicit"},
        {"id": "explicit.stat_4147897060", "text": "#% increased Block chance", "type": "explicit"},
        {"id": "explicit.stat_2481353198", "text": "#% increased Block chance (Local)", "type": "explicit"},
        {"id": "explicit.stat_587431675", "text": "#% increased Critical Hit Chance", "type": "explicit"},
        {"id": "explicit.stat_2375316951", "text": "#% increased Critical Hit Chance", "type": "explicit"}]},
    {"id": "fractured", "entries": [
        {"id": "fractured.stat_3299347043", "text": "# to maximum Life", "type": "fractured"}]}]}
ok = []


def check(c, what):
    assert c, what
    ok.append(what)


idx = TR.StatIndex(TR.parse_stats(RAW))
check(idx.find("93(92-100)% increased Energy Shield", local=True) == "explicit.stat_4015621042", "armour ES")
check(idx.find("+40 to maximum Energy Shield", local=True) == "explicit.stat_4052037485", "flat ES (Local)")
check(idx.find("+80 to maximum Life") == "explicit.stat_3299347043", "plus sign ignored")
storm = TR.StatIndex({"entries": [{"id": "explicit.s", "text": "Enemies in your Storms have #% to all Elemental Resistances",
                                   "type": "explicit"}]})        # (a sign further on in the line; the site writes none)
check([storm.find(f"Enemies in your Storms have {n}% to all Elemental Resistances") for n in ("-20", "-20(-25--15)", "(-25--15)")]
      == ["explicit.s"] * 3, "minus sign ignored, on an item and in our own data")
check(idx.find("12% increased Attack Speed", local=True) == "explicit.stat_210067635", "weapon speed is local")
check(idx.find("12% increased Attack Speed") == "explicit.stat_681332047", "glove speed is global")
check(idx.find_all("25% increased Critical Hit Chance") == ["explicit.stat_587431675", "explicit.stat_2375316951"],
      "same text twice: both ids")
check(idx.find("+120(100-129) to maximum Life", "fractured") == "fractured.stat_3299347043", "fractured stat")
# the site's other marks: a few stats are there once more for a jewel, or only for charms or flasks, and one says "(Global)" (from the live list, 25 Dec 2026)
marks = TR.StatIndex({"entries": [{"id": i, "text": t, "type": i.split(".")[0]} for i, t in (("explicit.jewel", "Recover #% of maximum Mana on Kill (Jewel)"), ("explicit.other", "Recover #% of maximum Mana on Kill"),
                      ("desecrated.jewel", "Recover #% of maximum Mana on Kill (Jewel)"), ("explicit.charm", "#% increased Duration (Charm)"), ("explicit.flask", "#% increased Duration (Flask)"), ("explicit.slot", "# Charm Slot (Global)"))]})
of = lambda line, cls, kind="explicit": marks.find_all(line, kind, TR.own_lines(cls))
MANA, LONG = "Recover 2% of maximum Mana on Kill", "25% increased Duration"
check([of(MANA, c) for c in ("Jewels", "Wands", "Rings", "Gloves", None)] == [["explicit.jewel"]] + [["explicit.other"]] * 4 and of(MANA, "Jewels", "desecrated") == of(MANA, "Rings", "desecrated") == ["desecrated.jewel"],
      "a jewel's own; desecrated there is only that one, and a real Topaz Ring has it")
check([of(LONG, c) for c in ("Charms", "Life Flasks", "Mana Flasks")] == [["explicit.charm"], ["explicit.flask"], ["explicit.flask"]], "a charm's and a flask's own")
check(of("+1 Charm Slot", "Belts") == of("+1 Charm Slot", "Body Armours") == ["explicit.slot"], "(Global)")
# which of its lines are the item's own: a weapon's speed and accuracy, armour's defences and block. Speed and accuracy on gloves, helmets and quivers are the
# character's (25 Dec 2026: eight real gloves had their speed as 681332047, none as the local one; asked for as local, the site finds nothing)
SPEED, ACC, ARMOUR, BLOCK = ("explicit.stat_681332047", "explicit.stat_210067635"), ("explicit.stat_803737631", "explicit.stat_691932474"), ("explicit.stat_809229260", "explicit.stat_3484657501"), ("explicit.stat_4147897060", "explicit.stat_2481353198")
lines = ["8% increased Attack Speed", "+100 to Accuracy Rating", "+90 to Armour", "20% increased Block chance"]
def asked(cls, said=False):
    copied = TR.build_query(f"Item Class: {cls}\nRarity: Rare\nDoom Song\nSome Base\n--------\nItem Level: 82\n--------\n" + "\n".join(lines) + "\n", idx, 90, said)[0]
    made = TR.finished_query(cls, "Some Base", 82, [[l] for l in lines], 4, idx, said)[0]
    got = [[f["id"] for f in x["query"]["stats"][0]["filters"]] for x in (copied, made)]; check(got[0] == got[1], (cls, got)); return got[0]
for cls, own in (("Gloves", "0011"), ("Helmets", "0011"), ("Body Armours", "0011"), ("Bucklers", "0011"), ("Quivers", "0000"), ("Rings", "0000"), ("Jewels", "0000"), ("Bows", "1111"), ("Two Hand Maces", "1111"), ("Spears", "1111")):
    check(asked(cls) == asked(cls, cls in TR.LOCAL_CLASSES or own == "1111") == [pair[int(o)] for pair, o in zip((SPEED, ACC, ARMOUR, BLOCK), own)], (cls, asked(cls)))
# copied without details (Ctrl+C): the mark behind a line says what it is. The base's own line and the runes aren't mods: asked for as such, only 77 of 687 real items found themselves
PLAIN = ("Item Class: Rings\nRarity: Rare\nDoom Loop\nTopaz Ring\n--------\nRequires: Level 60\n--------\nItem Level: 80\n--------\n+45% to Fire Resistance (implicit)\n--------\n+80 to maximum Life (fractured)\n+30 to maximum Mana\n")
BOOTS_ = PLAIN.replace("Rings", "Boots").replace("Topaz Ring", "Rawhide Boots").replace("(implicit)", "(rune)")
for text in (PLAIN, BOOTS_):
    q, used, skipped = TR.build_query(text, idx, 90)
    check([(f["id"], f["value"]["min"]) for f in q["query"]["stats"][0]["filters"]] == [("fractured.stat_3299347043", 72), ("explicit.stat_1050105434", 27)] and used == ["+80 to maximum Life", "+30 to maximum Mana"] and skipped == [], (used, skipped, q["query"]["stats"]))
# ...and a mod without a number: the site's own list tells it from the text under a unique or a hint of the game. It was left out without a word, and the price was for less than he has
CRY = TR.StatIndex({"entries": [{"id": "explicit.cry", "text": "Warcries Empower an additional Attack", "type": "explicit"}, {"id": "fractured.cry", "text": "Warcries Empower an additional Attack", "type": "fractured"},
                                {"id": "explicit.life", "text": "# to maximum Life", "type": "explicit"}]})
for mark_, sid in (("", "explicit.cry"), (" (fractured)", "fractured.cry")):
    q, used, skipped = TR.build_query(PLAIN.replace("+80 to maximum Life (fractured)", f"Warcries Empower an additional Attack{mark_}").replace("+30 to maximum Mana", "+30 to maximum Life") + "--------\nThe loop hums at night\n--------\nCorrupted\n", CRY, 90)
    check([f["id"] for f in q["query"]["stats"][0]["filters"]] == [sid, "explicit.life"] and "value" not in q["query"]["stats"][0]["filters"][0] and used == ["Warcries Empower an additional Attack", "+30 to maximum Life"] and not skipped, (mark_, used, skipped))
# its base: a magic item has it in the middle of its name, a white one with quality behind "Superior", and above the name of an item your character can't use the game puts a sentence. Searched
# without it, a ring was held against every item in the game with these stats (found by the PoE1 scout)
RING_, CANT = "Item Class: Rings\nRarity: %s\n%s%s\n--------\nItem Level: 82\n--------\n+80 to maximum Life\n", "You cannot use this item. Its stats will be ignored\n--------\n"
for rarity, name, base in (("Magic", "Virile Ruby Ring of the Yeti", "Ruby Ring"), ("Magic", "Ruby Ring", "Ruby Ring"), ("Rare", "Doom Loop\nRuby Ring", "Ruby Ring"), ("Rare", "Ruby Ring", "Ruby Ring"), ("Normal", "Superior Ruby Ring", "Ruby Ring"),
                           ("Normal", "Ruby Ring", "Ruby Ring"), ("Unique", "Kalandra's Touch\nRing", "Ring"), ("Magic", "Virile Unheard-of Ring of the Yeti", None), ("Normal", "Unheard-of Ring", "Unheard-of Ring")):
    for said in ("", CANT):
        q = TR.build_query(RING_ % (rarity, said, name), idx, 90)[0]["query"]; check(q.get("type") == base and q.get("name") == (name.split("\n")[0] if rarity == "Unique" else None), (rarity, name, said[:10], q.get("type"), q.get("name")))
MODS_ = '{ Prefix Modifier "Virile" (Tier: 4) — Life }\n+80(70-84) to maximum Life\n{ Suffix Modifier "of the Yeti" (Tier: 2) — Cold }\n+38(36-40)% to Cold Resistance\n'
for name, base in (("Virile Ruby Ring of the Yeti", "Ruby Ring"), ("Virile Unheard-of Ring of the Yeti", "Unheard-of Ring")):    # copied with details: what is left without its mods' names, also a base newer than our data
    q = TR.build_query((RING_ % ("Magic", CANT, name)).replace("+80 to maximum Life\n", MODS_), idx, 90)[0]["query"]; check(q.get("type") == base, (name, q.get("type")))
q = TR.build_query(RING_ % ("Magic", "", "Unheard-of Ring") + "--------\nUnidentified\n", idx, 90)[0]["query"]; check(q.get("type") == "Unheard-of Ring", ("not identified: its name is the base", q.get("type")))
import poe2_affixes as AX, poe2_lang as LN
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from other_language import other
for lang in [x for x in LN.RARITY if x != "English"]:                  # they come in English here, a magic item with its base only (a Thai game writes that one in English)
    words = LN.words(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data"), lang); there = other(RING_ % ("Magic", "", "Virile Ruby Ring of the Yeti"), words, lang)
    q = TR.build_query(words.read(there)[0], idx, 90)[0]["query"]; check(q.get("type") == "Ruby Ring" and ("Ruby Ring" not in there or lang == "ไทย"), (lang, there, q.get("type")))
POOL, TEXT, rnd = AX.ModPool(), AX.ModExtra().names, random.Random(3)
for cls, bases in POOL.data.items():                                   # every kind of item: a prefix and a suffix of its own around any base
    for base in rnd.sample(list(bases), min(len(bases), 12)):
        front, back = ((rnd.choice([n for n in {(TEXT.get(x[1]) or [""])[0] for x in bases[base].get(side, [])} if n] or [""])) for side in ("prefix", "suffix")); name = f"{front} {base} {back}".strip()
        q = TR.build_query(f"Item Class: {cls}\nRarity: Magic\n{name}\n--------\nItem Level: 82\n--------\n+80 to maximum Life\n", idx, 90)[0]["query"]; check(q.get("type") == base, (cls, name, q.get("type"), base))
# one stat on two mods of an item: the site has one line for it, with the sum, and compares that (771 real listings, 25 Dec 2026). Asked for one by one, at least 28 and at least 68, anything
# with 68 was "as good", and the price came out too low. A fractured one is a line of its own there. So copied with or without details it's the same question
shown = lambda q: [(f["id"], (f.get("value") or {}).get("min")) for f in q["query"]["stats"][0]["filters"]]
ROBE = ("Item Class: Body Armours\nRarity: Rare\nDoom Shell\nVile Robe\n--------\nItem Level: 82\n--------\n"
        '{ Prefix Modifier "Monk\'s" (Tier: 2) — Life, Energy Shield }\n33(33-38)% increased Energy Shield\n+40(33-41) to maximum Life\n{ Prefix Modifier "Unassailable" (Tier: 3) — Energy Shield }\n81(80-91)% increased Energy Shield\n'
        '{ Fractured Prefix Modifier "Virile" (Tier: 3) — Life }\n+120(120-134) to maximum Life\n')
q, used, skipped = TR.build_query(ROBE, idx, 85)
check(shown(q) == [("explicit.stat_4015621042", 96), ("explicit.stat_3299347043", 34), ("fractured.stat_3299347043", 102)] and len(used) == 3 and not skipped, ("33% and 81% are 114%", shown(q), used))
plain_ = TR.build_query("Item Class: Body Armours\nRarity: Rare\nDoom Shell\nVile Robe\n--------\nItem Level: 82\n--------\n114% increased Energy Shield\n+40 to maximum Life\n+120 to maximum Life (fractured)\n", idx, 85)[0]
check(shown(plain_) == shown(q), ("copied without details", shown(plain_)))
two_mods = lambda *lines: TR.build_query("Item Class: Two Hand Maces\nRarity: Rare\nDoom Song\nSome Base\n--------\nItem Level: 82\n--------\n" + "".join('{ Prefix Modifier "X" (Tier: 1) — Y }\n%s\n' % l for l in lines), idx, 90)[0]["query"]["stats"]
check(two_mods("Adds 10(8-12) to 20(18-22) Physical Damage", "Adds 3 to 7 Physical Damage")[0]["filters"] == [{"id": "explicit.stat_1940865751", "disabled": False, "value": {"min": 18}}], "two numbers: the site adds up both")
check(two_mods("+40% to Fire Resistance", "-10% to Fire Resistance")[0]["filters"] == [{"id": "explicit.stat_3372524247", "disabled": False, "value": {"min": 27}}], "one of them takes some away")
check(two_mods("-10% to Fire Resistance")[0]["filters"] == [{"id": "explicit.stat_3372524247", "disabled": False}], "less than nothing: no minimum, as before")
twin_ = two_mods("+100 to Accuracy Rating", "20% increased Critical Hit Chance", "30% increased Critical Hit Chance")
check([[(f["id"][-4:], f["value"]["min"]) for f in g["filters"]] for g in twin_] == [[("2474", 90)], [("1675", 45), ("6951", 45)]] and twin_[1]["value"] == {"min": 1}, ("a stat the site has twice with the same words", twin_))
q, used, skipped = TR.finished_query("Bows", "Some Base", 82, [["170% increased Physical Damage"], ["65% increased Physical Damage", "+150 to Accuracy Rating"]], 2, idx, True)
check(shown(q) == [("explicit.stat_1509134228", 235), ("explicit.stat_691932474", 150)] and len(used) == 2 and not skipped, ("a finished item with both", shown(q), used))
# never more than the item has. The game counts some stats per minute and shows them per second, rounded: "0.52" charges are 31 a minute, 0.5167 (its tiers of 0.3-0.35, 0.37-0.42, 0.43-0.48 and 0.5-0.55
# are 18-21, 22-25, 26-29 and 30-33). So a number with decimals can be half of its last digit less than it says, and for whole numbers of such a stat it's the same: "9" can be 8.97. Asked for as shown,
# every other roll of Life Regeneration is a little more than the item has (whether the site compares the shown number or the exact one, nobody knows). And no less than needed: 90% of 1.9 is 1.6, not 1
PER_S = {"explicit.regen": ("%s Life Regeneration per second", 1, range(60, 2100)), "explicit.flask": ("Flasks gain %s charges per Second", 2, range(6, 60))}
RATES = TR.StatIndex({"entries": [{"id": i, "text": t % "#", "type": "explicit"} for i, (t, _d, _r) in PER_S.items()] + [{"id": "explicit.leech", "text": "Leeches #% of Physical Damage as Life", "type": "explicit"}, {"id": "explicit.life", "text": "# to maximum Life", "type": "explicit"}]})
least = lambda line, pct: TR.build_query(f"Item Class: Rings\nRarity: Rare\nDoom Loop\nRuby Ring\n--------\nItem Level: 82\n--------\n{line}\n", RATES, pct)[0]["query"]["stats"][0]["filters"][0]["value"]["min"]
for sid, (text, digits, rolls) in PER_S.items():
    for pct in (100, 95, 90, 50):
        for roll in rolls:
            has, shown = roll / 60, f"{round(roll / 60 + 1e-9, digits):g}"; asks = least(text % shown, pct)
            assert has * pct / 100 - 2 / 10 ** digits < asks <= has, (text % shown, "is", has, "asked for", asks, "at", pct)
check([least("Leeches 8.06% of Physical Damage as Life", x) for x in (100, 90)] == [8.05, 7.24] and [least("+57 to maximum Life", x) for x in (100, 90, 85)] == [57, 51, 48] and least("1.9 Life Regeneration per second", 90) == 1.6, "two decimals, whole numbers as they are, and one")
two_ = lambda *lines: TR.build_query("Item Class: Rings\nRarity: Rare\nDoom Loop\nRuby Ring\n--------\nItem Level: 82\n--------\n" + "".join('{ %s Modifier "X" (Tier: 1) — Y }\n%s\n' % x for x in lines), RATES, 100)[0]["query"]["stats"][0]["filters"]
check(two_(("Prefix", "12.3 Life Regeneration per second"), ("Suffix", "5.3 Life Regeneration per second"))[0]["value"]["min"] == 17.5, "two mods of 12.25 and 5.25 are 17.5 there, not 17.6")
# a crafted mod is a line of its own there, also when the site's list has no crafted version of the stat: never added to the item's other one
check([f["value"]["min"] for f in two_(("Prefix", "+40 to maximum Life"), ("Crafted Suffix", "+30 to maximum Life"))] == [40, 30], two_(("Prefix", "+40 to maximum Life"), ("Crafted Suffix", "+30 to maximum Life")))
# and what a finished item needs: every roll of the wanted tier, the lowest as the item has it, and still none of the tier below (unless its best is the same number: 0.4 metres is in both)
import math
seen_ = set()
for cls, fams in AX.AffixData().classes.items():
    for fam in fams.values():
        for low, below in zip(*[((fam.tiers.get(t) or [{}])[0].get("Mod") or "").split(" / ") for t in ("T1", "T2")]):
            up, down = (re.findall(r"\d+(?:\.\d+)?", x) for x in (low, below))
            if "." not in low + below or not down or (low, below) in seen_: continue
            seen_.add((low, below)); half = .005 if float(up[0]) < 1 else .05; lowest, best = float(up[0]), float(down[-1])
            if "per second" in low.lower(): lowest, best = math.ceil((lowest - half) * 60 - 1e-6) / 60, math.floor((best + half) * 60 - 1e-6) / 60          # what it is in the game
            one = TR.StatIndex({"entries": [{"id": "x", "text": TR._norm(low), "type": "explicit"}]}); asks = TR.finished_query(cls, "Some Base", 82, [TR.tier_line(low)], 1, one, False)[0]["query"]["stats"][0]["filters"][0]["value"]["min"]
            check(asks <= lowest and (best < asks or best == lowest), (cls, low, "above", below, "asks for", asks, "the lowest is", lowest, "the best below", best))
check(len(seen_) > 8, seen_)
import poe2_market as MK
class Market:                                                         # nobody sells one as good: then one stat may be missing, then two
    def __init__(self): self.asked = []
    def prices(self, q, league, n=10): self.asked.append(q["query"]["stats"]); return 0, []
site_ = Market(); est = MK.estimate_rare(ROBE, idx, site_, "x", None)
check(est["of"] == 3 and [g[0].get("value") for g in site_.asked] == [None, {"min": 2}, {"min": 1}] and all(len({f["id"] for f in g[0]["filters"]}) == len(g[0]["filters"]) == 3 for g in site_.asked), ("its three stats, each asked for once", est["of"], site_.asked))
# any two of three, one of them a stat the site has twice with the same words: either of the two will do. A mace's own crit is the second one (every recorded mace has it)
made = TR.finished_query("One Hand Maces", "Some Base", 82, [["30% increased Critical Hit Chance"], ["+100 to Accuracy Rating"], ["+80 to maximum Life"]], 2, idx, True)[0]["query"]["stats"]
check(len(made) == 1 and made[0]["type"] == "count" and made[0]["value"] == {"min": 2} and sorted(f["id"] for f in made[0]["filters"]) == sorted(["explicit.stat_587431675", "explicit.stat_2375316951", "explicit.stat_691932474", "explicit.stat_3299347043"]), made)
# any two of three when two of them share a line, or one has two lines: what the site has is one number for a line, the sum of all mods. An item is as good when its numbers reach what some two
# of the three give together. Until 25 Dec 2026 only the first line of a two-line stat was asked for: one mod counted as two of three, and the finished item looked cheaper than it is
def found(q, item):                                                    # what the site says about an item ({id: number}): every group and every filter by itself, no stat twice in a group
    for g in q["query"]["stats"]: assert len({f["id"] for f in g["filters"]}) == len(g["filters"]), ("twice in one group", g)
    hits = lambda g: sum(f["id"] in item and item[f["id"]] >= f.get("value", {}).get("min", item[f["id"]]) - 1e-9 for f in g["filters"])
    return all(hits(g) >= (g["value"]["min"] if g["type"] == "count" else len(g["filters"])) for g in q["query"]["stats"])
PHYS, LIFE, ES_, FIRE = (f"explicit.stat_{n}" for n in (1509134228, 3299347043, 4015621042, 3372524247))
three = [["155% increased Physical Damage"], ["65% increased Physical Damage", "+150 to Accuracy Rating"], ["+451 to Accuracy Rating"]]
q, used, skip = TR.finished_query("Bows", "Some Base", 82, three, 2, idx, True)
for item, good, what in (({PHYS: 179}, 0, "the first mod alone, however well it rolled"), ({PHYS: 74, ACC[1]: 174}, 0, "the two-line mod alone"), ({PHYS: 179, ACC[1]: 450}, 0, "the first and some accuracy"), ({PHYS: 900}, 0, "a lot of one line"),
                         ({PHYS: 220, ACC[1]: 150}, 1, "the first and the second"), ({PHYS: 219, ACC[1]: 450}, 0, "one short"), ({PHYS: 155, ACC[1]: 451}, 1, "the first and the third"), ({PHYS: 154, ACC[1]: 600}, 0, "one short on both ways"), ({PHYS: 65, ACC[1]: 601}, 1, "the second and the third"), ({}, 0, "nothing")):
    check(found(q, item) == bool(good), (what, item, q["query"]["stats"]))
check(not skip and used == ["155% increased Physical Damage", "+150 to Accuracy Rating"], ("each line the site has, once", used, skip))
two_ = [["33% increased Energy Shield", "+33 to maximum Life"], ["+40% to Fire Resistance"], ["+100 to Accuracy Rating"]]
q, used, skip = TR.finished_query("Gloves", "Some Base", 82, two_, 2, idx, False)
for item, good, what in (({ES_: 90, FIRE: 45}, 0, "energy shield is on most of them without the two-line mod"), ({LIFE: 120, FIRE: 45}, 0, "and life"), ({ES_: 33, LIFE: 33, FIRE: 40}, 1, "both lines and one more"), ({FIRE: 40, ACC[0]: 100}, 1, "the other two"), ({ES_: 50, LIFE: 50}, 0, "one of three")):
    check(found(q, item) == bool(good), (what, item, q["query"]["stats"]))
check(len(used) == 4 and not skip, (used, skip))
# a line the site doesn't have is said. A stat it doesn't have at all never makes the question easier: with fewer than needed there is none, and the price stays unknown. (Asked for all three, it left
# the third one out: "Finished item: 5 Chaos" was the price of one with two of them)
unknown = "Nobody knows 5 of this"
q, used, skip = TR.finished_query("Gloves", "Some Base", 82, [[unknown, "+33 to maximum Life"]] + two_[1:], 2, idx, False); made = q["query"]["stats"]
check(skip == [unknown] and len(made) == 1 and made[0]["value"] == {"min": 2} and [f["id"] for f in made[0]["filters"]] == [FIRE, ACC[0]], ("half of a stat isn't the stat: with the half it knows, anything with some life would count for it", skip, made))
check(TR.finished_query("Gloves", "Some Base", 82, [[unknown, "+33 to maximum Life"]] + two_[1:], 3, idx, False)[0] is None and TR.finished_query("Gloves", "Some Base", 82, [["+33 to maximum Life", unknown]], 1, idx, False)[0] is None, "needed, and only half known: no question, the price stays unknown")
for need in (1, 2):
    q, used, skip = TR.finished_query("Gloves", "Some Base", 82, [[unknown]] + two_[1:], need, idx, False)
    check(skip == [unknown] and found(q, {FIRE: 40, ACC[0]: 100}) and found(q, {FIRE: 400}) == (need == 1), ("the ones it knows, never fewer than needed", need, skip, q["query"]["stats"]))
for need, picked in ((3, [[unknown]] + two_[1:]), (2, [[unknown], ["Nor 6 of that"], two_[1]]), (1, [[unknown]])):
    q, used, skip = TR.finished_query("Gloves", "Some Base", 82, picked, need, idx, False); check(q is None and unknown in skip, ("too few that it knows: no question", need, q, skip))
check(len(TR.finished_query("Gloves", "Some Base", 82, two_, 3, idx, False)[1]) == 4, "all of them: both lines, as before")
# nothing can be crafted on a corrupted item, and it sells for less: neither the white base nor the finished item is one
for q in (TR.base_query("Some Base", 82), TR.finished_query("Gloves", "Some Base", 82, two_, 2, idx, False)[0], TR.finished_query("Gloves", "Some Base", 82, two_, 3, idx, False)[0]):
    check(q["query"]["filters"]["misc_filters"]["filters"]["corrupted"] == {"option": "false"}, q["query"]["filters"])
check(TR.base_query("Some Base", 82)["query"]["filters"]["misc_filters"]["filters"]["ilvl"] == {"min": 82}, "and the item level is still asked for")
# "at least 90% of the item's number": of +3 to skill levels that is 2.7, so 2, which is the tier below and cheaper. Whole numbers under 10 are asked for as they are
lv_ = TR.StatIndex({"entries": [{"id": "explicit.lv", "text": "# to Level of all Spell Skills", "type": "explicit"}, {"id": "explicit.reg", "text": "# Life Regeneration per second", "type": "explicit"}, {"id": "explicit.life", "text": "# to maximum Life", "type": "explicit"}]})
STAFF = "Item Class: Staves\nRarity: Rare\nDoom Branch\nAshen Staff\n--------\nItem Level: 82\n--------\n{}"
least_ = lambda line, pct=90: TR.build_query(STAFF.format(line), lv_, pct)[0]["query"]["stats"][0]["filters"][0]["value"]["min"]
check([least_(f"+{n} to Level of all Spell Skills") for n in (1, 2, 3, 5)] == [1, 2, 3, 5] and least_("+9 to maximum Life") == 9 and least_("+10 to maximum Life") == 9 and least_("+100 to maximum Life") == 90 and least_("+100 to maximum Life", 70) == 70 and least_("5.2 Life Regeneration per second") < 4.8,
      ("small whole numbers", [least_(f"+{n} to Level of all Spell Skills") for n in (1, 2, 3, 5)], least_("+9 to maximum Life"), least_("+10 to maximum Life"), least_("5.2 Life Regeneration per second")))
# two kinds of increased energy shield and two more: any two of them. Those two together were the one way it couldn't ask for, however large the search: every group had all of the other stats or none
pair = [["92% increased Energy Shield"], ["33% increased Energy Shield", "+33 to maximum Life"], ["+40% to Fire Resistance"], ["+100 to Accuracy Rating"]]
q, used, skip = TR.finished_query("Gloves", "Some Base", 82, pair, 2, idx, False)
for item, good, what in (({ES_: 125, LIFE: 33}, 1, "both kinds"), ({ES_: 124, LIFE: 120}, 0, "one short"), ({ES_: 125, LIFE: 32}, 0, "one short on the other line"), ({ES_: 124, FIRE: 40}, 1, "the first and one more"), ({ES_: 91, LIFE: 32, FIRE: 40}, 0, "one of them"),
                         ({ES_: 33, LIFE: 33, ACC[0]: 100}, 1, "the second and one more"), ({FIRE: 45, ACC[0]: 100}, 1, "the other two"), ({FIRE: 45, ES_: 32, LIFE: 200}, 0, "one of the other two")):
    check(found(q, item) == bool(good), (what, item, q["query"]["stats"]))
check(not skip, skip)
# how large it gets. Stats with a line of their own: the one group it always was. Too large for one search: it gives up a way and says so, and still finds nothing that isn't as good
check(TR.any_of([{("a",): 5}, {("b",): 7}, {("c1", "c2"): 9}], 2) == [(2, [(("a",), 5), (("b",), 7), (("c1", "c2"), 9)])] and [(n, len(f)) for n, f in TR.any_of([{(str(i),): i} for i in range(10)], 4)] == [(4, 10)], "plain stats")
check(len(TR.finished_query("Bows", "Some Base", 82, three, 2, idx, True)[0]["query"]["stats"]) == 3, "three stats that share two lines: three groups")
five = three[:2] + [["Adds 21 to 36 Physical Damage"], ["47% increased Critical Hit Chance"], ["14% increased Attack Speed"]]
q, used, skip = TR.finished_query("Bows", "Some Base", 82, five, 2, idx, True); size = lambda q: len(q["query"]["stats"]) + sum(len(g["filters"]) for g in q["query"]["stats"])
check(skip == ["1 of the 10 ways to have 2 of these stats (too much for one search), so there may be a cheaper one"] and size(q) <= TR.MOST, (skip, size(q)))
SPEED_, FLAT = "explicit.stat_210067635", "explicit.stat_1940865751"
check([found(q, x) for x in ({PHYS: 155, FLAT: 28.5}, {PHYS: 65, ACC[1]: 150, SPEED_: 14}, {FLAT: 28.5, "explicit.stat_2375316951": 47}, {PHYS: 179, ACC[1]: 100}, {PHYS: 65, SPEED_: 14})] == [True, True, True, False, False], q["query"]["stats"])
q, used, skip = TR.finished_query("Bows", "Some Base", 82, five, 2, idx, True, 10 ** 6); check(TR.MOST < size(q) < 30 and not skip and found(q, {PHYS: 220, ACC[1]: 150}) and not found(q, {PHYS: 179, ACC[1]: 100}), ("with room for it, all ten ways", size(q), skip))
robe = [["92% increased Energy Shield"], ["33% increased Energy Shield", "+33 to maximum Life"], ["33% increased Energy Shield", "+21 to maximum Energy Shield"], ["+81 to maximum Energy Shield"], ["+200 to maximum Life"]]
q, used, skip = TR.finished_query("Body Armours", "Some Base", 82, robe, 2, idx, True, 40); check(not skip and TR.MOST < size(q) <= 40, ("with more room it needn't give up any", size(q), skip))
many = [{(x,): 10 + i} for i, x in enumerate("abcd")] + [{(x,): 3 + i, (y,): 4 + i} for i, (x, y) in enumerate(("ab", "bc", "cd", "ad", "ac", "bd"))]
g = TR.any_of(many, 5); check(len(g) + sum(len(f) for _n, f in g) <= TR.MOST and any(TR.holds(g, TR._sums(some)) for some in itertools.combinations(many, 5)), ("ten stats that all share lines", g))
half = [["Adds 21 to 36 Physical Damage"], ["+80 to maximum Life"], ["+40% to Fire Resistance"]]             # 28.5 on average, as the site compares it. Asked for as 28, the best roll of the tier below got in
for need in (2, 3):
    q = TR.finished_query("Bows", "Some Base", 82, half, need, idx, True)[0]; check([found(q, {"explicit.stat_1940865751": v, LIFE: 80, FIRE: 30 + 10 * (need == 3)}) for v in (28, 28.5)] == [False, True], (need, q["query"]["stats"]))
check('"min": 80}' in json.dumps(q) and "80.0" not in json.dumps(q), "whole numbers stay whole")
import poe2_affixes as AX
KIND = {cls: next(r["Category"] for f in fams.values() for r in f.tiers.get("T1", [])[:1]) for cls, fams in AX.AffixData().classes.items()}
import poe2_build as BD
b = BD.Build(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "builds", "spark_027.xml"), encoding="utf-8").read()); b.slots = {"Weapon 1": "", "Weapon 2": "", "Ring 1": "", "Boots": ""}
check({c for c in list(KIND) + ["Stackable Currency", "Waystones", None] if b.slots_for(c) == ["Weapon 1"]} == TR.WEAPON_CLASSES and b.slots_for("Rings") == ["Ring 1"] and b.slots_for("Quivers") == ["Weapon 2"] and b.slots_for("Waystones") == [], "a waystone isn't held against his weapon")
check(b.wears("Jewels") and not b.slots_for("Jewels") and b.wears("Rings") and not any(b.wears(c) for c in ("Waystones", "Tablet", "Life Flasks", "Charms", "Stackable Currency", None)), "a jewel's place is in the tree")
check({c: TR.own_lines(c) for c in KIND} == {c: "weapon" if k == "Weapons" else "armour" if k == "Armour" or k == "Off-hand" and c != "Quivers" else {"Jewels": "jewel", "Charms": "charm", "Life Flasks": "flask", "Mana Flasks": "flask"}.get(c, "") for c, k in KIND.items()}, "every kind of item in the game's data")
check(TR.line_value("Adds 10(8-12) to 20(18-22) Physical Damage") == 15, "two-number line uses the average")
check(TR.line_value("+45(41-45)% to Fire Resistance") == 45, "rolled value, not the range")
BOW = ("Item Class: Bows\nRarity: Rare\nDoom Song\nWarmonger Bow\n--------\nItem Level: 82\n--------\n"
       '{ Prefix Modifier "Merciless" (Tier: 1) — Damage }\n175(170-179)% increased Physical Damage\n'
       '{ Prefix Modifier "Glinting" (Tier: 4) — Damage }\nAdds 10(8-12) to 20(18-22) Physical Damage\n'
       '{ Suffix Modifier "of the Kiln" (Tier: 2) — Elemental, Fire, Resistance }\n+45(41-45)% to Fire Resistance\n'
       '{ Suffix Modifier "of Odd" (Tier: 1) — Misc }\nSomething the trade site lacks\n'
       '{ Suffix Modifier "of Unmaking" (Tier: 1) — Critical }\n30(28-32)% increased Critical Hit Chance\n')
q, used, skipped = TR.build_query(BOW, idx, 90, category_weapon=True)
f = q["query"]["stats"][0]["filters"]
check(q["query"]["type"] == "Warmonger Bow", "rare: search the base type")
check([x["id"] for x in f] == ["explicit.stat_1509134228", "explicit.stat_1940865751", "explicit.stat_3372524247"],
      "weapon uses local stats")
check([x["value"]["min"] for x in f] == [157, 13, 40], "minimums at 90%")
check(skipped == ["Something the trade site lacks"], "unknown line reported, not searched")
g = q["query"]["stats"][1]
check(g["type"] == "count" and g["value"] == {"min": 1} and [x["value"]["min"] for x in g["filters"]] == [27, 27]
      and len(g["filters"]) == 2, "twin crit ids: any one of them (count group)")
url = TR.search_url(q, "Conquerors of Wraeclast")
check(url.startswith("https://www.pathofexile.com/trade2/search/poe2/Conquerors%20of%20Wraeclast?q=")
      and json.loads(urllib.parse.unquote(url.split("?q=", 1)[1])) == q, "search link round-trips")
# cache: a fresh file is used without downloading; a missing one with fetch=False fails cleanly
with tempfile.TemporaryDirectory() as d:
    p = os.path.join(d, "trade_stats.json")
    data = TR.parse_stats(RAW)
    data["fetched"] = 1_000_000
    json.dump(data, open(p, "w"))
    check(len(TR.load_stats(p, now=1_000_100)["entries"]) == 18, "cached list used while fresh")
    try:
        TR.load_stats(os.path.join(d, "none.json"), fetch=False)
        check(False, "no cache, no fetch should fail")
    except ValueError:
        ok.append("no cache and no download fails cleanly")
# what the site says when a search has too many parts, and any other "no"
import io, urllib.error
class Answer(io.BytesIO):
    headers = {}
def site(code, body, seen):
    def opener(req, timeout=0):
        seen.append((req.get_method(), req.full_url, json.loads(req.data) if req.data else None))
        if code != 200: raise urllib.error.HTTPError(req.full_url, code, "no", {}, io.BytesIO(json.dumps(body).encode()))
        return Answer(json.dumps(body[len(seen) - 1]).encode())
    return TR.TradeClient("1", opener=opener, sleep=lambda s: None, clock=iter(range(0, 10**6, 2)).__next__)
def says(code, message):
    try: site(code, {"error": {"code": 2, "message": message}}, []).entries({}, "x"); return None
    except Exception as e: return type(e).__name__
check(says(400, "Query is too complex. Please reduce the amount of filters used. Logging in will increase this limit.") == "TooComplex" and says(400, "Unknown stat provided") == "HTTPError"
      and says(429, "") == "RateLimited", "too complex, another mistake, too many requests")
seen = []; ids = [f"i{n}" for n in range(30)]
got = site(200, [{"id": "Q1", "total": 1234, "result": ids}, {"result": [{"id": x} for x in ids[:10]]}, {"result": [{"id": x} for x in ids[10:15]] + [None]}], seen).entries({"query": 1}, "My League", 15)
check(got == (1234, [{"id": x} for x in ids[:15]]) and [x[1].split("/api/trade2/")[1] for x in seen] == ["search/poe2/My%20League", f"fetch/{','.join(ids[:10])}?query=Q1&realm=poe2", f"fetch/{','.join(ids[10:15])}?query=Q1&realm=poe2"], seen)
# the brake: the site's counters don't show it, but more than 30 requests of any kind in 10 minutes lock the address out for 10 minutes (four times on 25 Dec 2026)
class Clock:
    def __init__(self): self.t, self.slept = 1000.0, []
    def __call__(self): return self.t
    def sleep(self, s): self.slept.append(s); self.t += s
def client(clock, brake, sent, headers=None, code=200, patience=900):
    def opener(req, timeout=0):
        sent.append((clock.t, req.full_url.split("/api/trade2/")[1].split("/")[0])); clock.t += 0.3
        if code != 200: raise urllib.error.HTTPError(req.full_url, code, "no", headers or {}, io.BytesIO(b""))
        r = Answer(b'{"result": [{"item": {}, "listing": {"price": {"amount": 1, "currency": "chaos"}, "account": {"name": "x"}}}]}' if "/fetch/" in req.full_url else b'{"id": "Q", "total": 1, "result": ["a"]}'); r.headers = headers or {}; return r
    return TR.TradeClient("1", opener=opener, sleep=clock.sleep, clock=clock, brake=brake, patience=patience)
c, b, sent = Clock(), TR.Brake(), []
one, two = client(c, b, sent), client(c, b, sent)                     # two pages of the app, each with a client of its own
for i in range(50): (one if i % 3 else two).search({}, "x"); (two if i % 2 else one).fetch(["a"], "Q")
at, W, N = [t for t, _k in sent], TR.WINDOW, TR.AT_MOST
def counted(t, start):                                                # as Cloudflare says it counts: this window, and the one before for the part that is still in reach
    return sum(start <= x <= t for x in at) + sum(start - W <= x < start for x in at) * (1 - (t - start) / W)
worst = max(counted(t, start) for t in at for start in [t - W + 0.01 * W * k for k in range(1, 101)])
check(len(at) == 100 and (W, N, TR.LIMIT) == (600, 26, 30) and worst <= N + 0.3, (len(at), worst)); check(max(sum(t <= x < t + W for x in at) for t in at) == N, "it uses what there is")
check(at[N - 1] - at[0] < 40 and at[N] - at[0] > W - 40 and max(y - x for x, y in zip(at[N:], at[N + 1:])) < 50, ("26 at once, a break, then one after the other", at[N] - at[0]))
n = len(sent); c.t += 2 * W; t = c.t; [one.search({}, "x") for _i in range(N)]; check(c.t - t < 40, "after a longer break 26 at once again")
quick = client(c, b, sent, patience=90); n = len(sent)                # somebody who waits for one price: he's told, nobody waits for minutes
try: quick.search({}, "x"); check(False, "no error")
except TR.RateLimited as e: check(str(e) in ("too many requests: try again in 9 minutes", "too many requests: try again in 10 minutes") and len(sent) == n, str(e))
check(TR.TradeClient("1").brake is TR.TradeClient("2").brake and site(200, [], []).brake is not TR.TradeClient("1").brake and TR.TradeClient("1").patience == 90, "all pages of the app count together")
long = TR.TradeClient("1").patient(); check(long.patience >= 2 * W and long.brake is TR.BRAKE, "for a long list")
n, t = len(sent), c.t; mind = client(c, b, sent).patient(lambda: c.t > t + 7)                                             # the player presses Stop, or wants something else
try: mind.search({}, "x"); check(False, "no error")
except TR.RateLimited: check(len(sent) == n and 6 < c.t - t < 10 and b.pause == 0, ("it stops within a second", c.t - t))
c.t += 2 * W; left = [b.free(c.t)]                                    # a page that has a choice asks for as much as there is room for
for _i in range(10): one.search({}, "x")
left.append(b.free(c.t)); t = c.t; [one.search({}, "x") for _i in range(left[-1])]; check(left == [N, N - 10] and c.t - t < 40 and b.free(c.t) == 0, (left, c.t - t, b.free(c.t)))
t = c.t; one.search({}, "x"); check(c.t - t > 200, "one more and it waits")
seen = []; rows = site(200, [{"id": "Q1", "total": 99, "result": [f"i{n}" for n in range(30)]}, {"result": [{"listing": {"price": {"amount": 1, "currency": "chaos"}, "account": {"name": "x"}}}, None]}], seen).listings({"query": {}}, "x")
check(rows == (99, [({"amount": 1, "currency": "chaos"}, "x"), (None, "?")]) and len(seen) == 2 and seen[1][1].count(",") == 9 and seen[0][2]["query"]["filters"]["trade_filters"]["filters"]["collapse"] == {"option": "true"}, ("a price takes two requests: ten sellers, each once", rows, seen))
check([TR.how_long(x) for x in (3.2, 59.6, 89, 90, 125, 299)] == ["3 s", "60 s", "89 s", "1 min 30 s", "2 min 5 s", "4 min 59 s"], [TR.how_long(x) for x in (3.2, 59.6, 89, 90, 125, 299)])
c, b, sent = Clock(), TR.Brake(), []                                  # searches nearly used up: only the next search waits
near = client(c, b, sent, {"X-Rate-Limit-Policy": "trade-search-request-limit", "X-Rate-Limit-Ip": "5:10:60,15:60:300", "X-Rate-Limit-Ip-State": "4:10:0,4:60:0"})
near.search({}, "x"); near.fetch(["a"], "Q"); t = c.t; near.search({}, "x")
check(sent[1][0] - sent[0][0] < 2 and sent[2][0] - sent[0][0] >= 10, sent)
c, b, sent = Clock(), TR.Brake(), []
def told(cl):
    cl.patience = 90
    try: cl.search({}, "x"); return None
    except TR.RateLimited as e: return str(e)
locked = client(c, b, sent, {"Retry-After": "600"}, 429); other = client(c, b, sent)
first = told(locked); c.t += 100; n = len(sent)
check(first == "too many requests: try again in 10 minutes" and told(other) == "too many requests: try again in 9 minutes" and len(sent) == n, (first, told(other), len(sent), n))
c.t += 430; again = told(other); check(again is None and len(sent) == n + 1 and c.slept[-1] > 60, (again, c.slept))                       # the last bit it waits for by itself
c, b = Clock(), TR.Brake(); seen = []; cl = client(c, b, []); cl.sleep = lambda s: (seen.append(b.pause - c.t), c.sleep(s))
for i in range(28): cl.search({}, "x")
check(500 < max(seen) < 600 and b.pause == 0, ("a page can say how long it waits", max(seen)))
# a long list (Net worth, a whole build) leaves room for checking one price in between, and links opened in the browser count: the site sees the same address
c, b, sent = Clock(), TR.Brake(), []; long, quick = client(c, b, sent).patient(room=6), client(c, b, sent, patience=90)
for _i in range(20): long.search({}, "x")
t = c.t; check(t < 1040, "the first 20 at once"); quick.search({}, "x"); quick.fetch(["a"], "Q"); check(c.t - t < 5 and long.most == 20 and quick.most == N, "a quick check doesn't wait for the long list")
b.opened(c.t); check(len(b.at) == 24 and not b.risky(c.t), "a search page in the browser is two requests"); b.opened(c.t); b.opened(c.t); check(not b.risky(c.t), len(b.at)); b.opened(c.t); check(b.risky(c.t) and len(b.at) == 30, "one more page could lock him out")
c.t += 2 * W; check(not b.risky(c.t), "later there is room again")
# the app was closed and started again: the site still knows
c, b, sent = Clock(), TR.Brake(), []; one = client(c, b, sent); [one.search({}, "x") for _i in range(12)]
kept, c2, b2 = b.times(c.t, 5000.0), Clock(), TR.Brake(); c2.t = 7.0; b2.recall(json.loads(json.dumps(kept)), c2.t, 5060.0); check(len(kept) == 12 and len(b2.at) == 12 and abs((c2.t - b2.at[-1]) - 60 - (c.t - b.at[-1])) < 0.2, (kept, b2.at))
b2 = TR.Brake(); b2.recall(["x", None, 5061.0, 5060 - 3 * W, {}, 5059.0], c2.t, 5060.0); check(len(b2.at) == 1, b2.at); b2.recall("nonsense", c2.t, 5060.0); check(len(b2.at) == 1, "whatever stands in the settings")
# the same question within ten minutes isn't asked again: a white base, a unique's price. A check that needs several answers makes sure first that there is room for all of them
c, b, sent = Clock(), TR.Brake(), []; one, two = client(c, b, sent), client(c, b, sent); q = {"query": {"type": "Iron Ring"}}
first = one.prices(q, "x"); n = len(sent); check(two.prices(json.loads(json.dumps(q)), "x") == first and one.patient().prices(q, "x") == first and len(sent) == n == 2, ("known already", len(sent)))
one.listings(q, "x"); one.items(q, "x"); check(len(sent) == n + 4, "another kind of answer"); one.listings(q, "x"); one.items(q, "x"); check(len(sent) == n + 4, "known, too"); one.prices(q, "y"); one.prices({"query": {"type": "Gold Ring"}}, "x"); check(len(sent) == n + 8, "another league, another thing")
c.t += 601; one.prices(q, "x"); check(len(sent) == n + 10, "after ten minutes it asks again"); one.entries(q, "x"); one.entries(q, "x"); check(len(sent) == n + 14, "a search for something to buy is always asked")
c, b, sent = Clock(), TR.Brake(), []; bad = client(c, b, sent, code=500); n = 0
for _i in range(2):
    try: bad.prices(q, "x"); check(False, "no error")
    except urllib.error.HTTPError: pass
check(len(sent) == 2, "an error isn't an answer")
c, b, sent = Clock(), TR.Brake(), []; one = client(c, b, sent, patience=90); one.book(26); check(not sent, "nothing is asked for that"); [one.search({}, "x") for _i in range(18)]; one.book(8)
try: one.book(9); check(False, "no error")
except TR.RateLimited as e: check("try again in" in str(e) and "minutes" in str(e), str(e))
one.patient().book(9)
# hours of use against a site that counts as it was found out: windows of ten minutes, and of the one before the share that is still in reach
import random
def hours(phase, seed):
    rnd, c, b, sent, hits, locked = random.Random(seed), Clock(), TR.Brake(), [], {}, []
    def site_counts():
        w, over = divmod(c.t + phase, 600); hits[w] = hits.get(w, 0) + 1
        if hits.get(w - 1, 0) * (1 - over / 600) + hits[w] > 30: locked.append(c.t)
    class Seen(list):
        def append(self, x): list.append(self, x); site_counts()
    sent = Seen(); long, quick = client(c, b, sent).patient(room=6), client(c, b, sent, patience=90)
    def check_one():
        try: quick.search({}, "x"); quick.fetch(["a"], "Q")
        except TR.RateLimited: pass
    while c.t < 1000 + 4 * 3600:
        what = rnd.random()
        if what < .3:
            for _i in range(rnd.randint(5, 60)):
                long.search({}, "x")
                if rnd.random() < .1: check_one()
        elif what < .7: check_one()
        elif not b.risky(c.t):
            b.opened(c.t); site_counts(); c.t += 1; site_counts()
        c.t += rnd.choice((1, 5, 20, 60, 300, 700))
    return len(locked), len(sent)
got = [hours(phase, seed) for seed, phase in enumerate(range(0, 600, 50))]; check(all(x[0] == 0 for x in got) and min(x[1] for x in got) > 200, ("never locked out", got))
TR.WINDOW = 300; bad = [hours(phase, seed)[0] for seed, phase in enumerate(range(0, 600, 50))]; TR.WINDOW = 600; check(sum(x > 0 for x in bad) >= 10, ("with the numbers of the first version he would have been", bad))
# "any N of M" by force. The truth comes from trying every way to have N of the stats: an item is as good when its numbers reach what they give together. First made-up stats with small numbers and
# every item there can be: with room for it, it is found if and only if it is as good. In a search of the usual size or a smaller one it can be missed, but only when a way was given up
def together(some): return {l: sum(x.get(l, 0) for x in some) for y in some for l in y}
def as_good(ways, item): return any(all(l in item and (v <= 0 or item[l] >= math.floor(v * 100 + 1e-6) / 100 - 1e-9) for l, v in way.items()) for way in ways)         # (two decimals)
rnd, seen = random.Random(4), dict.fromkeys(("sets", "gave up", "items", "good", "missed"), 0)
for _i in range(300):
    stats = [{l: rnd.randint(1, 2) for l in rnd.sample("abc", rnd.choice((1, 1, 2, 2, 3)))} for _s in range(rnd.randint(1, 4))] + [{x: rnd.randint(1, 3)} for x in "wxyz"[:rnd.choice((0, 1, 2, 3, 4))]]
    if len(stats) < 2: continue
    rnd.shuffle(stats); need = rnd.randint(1, len(stats) - 1); ways = [together(x) for x in itertools.combinations(stats, need)]; most = rnd.choice((TR.MOST, TR.MOST, 14, 6, 1))
    any_size, usual = TR.any_of(stats, need, 10 ** 6), TR.any_of(stats, need, most); kept = sum(TR.holds(usual, way) for way in ways); whole = kept == len(ways); seen["sets"] += 1; seen["gave up"] += not whole
    assert kept and (most < 14 or len(usual) + sum(len(filters) for _least, filters in usual) <= most), ("never no question at all, and never a larger one", stats, need, most, usual)
    assert all(len({l for l, _v in filters}) == len(filters) for g in (any_size, usual) for _least, filters in g), ("a stat twice in one group", stats, need)
    level = {l: [None] + sorted({way[l] - less for way in ways if l in way for less in (0, 1)}) for l in together(stats)}
    all_ = [dict(zip(level, x)) for x in itertools.islice(itertools.product(*level.values()), 40000)]
    for item in rnd.sample(all_, min(len(all_), 250)):
        item = {l: v for l, v in item.items() if v is not None}; good, hit = as_good(ways, item), TR.holds(usual, item); seen["items"] += 1; seen["good"] += good; seen["missed"] += good and not hit
        assert TR.holds(any_size, item) == good, (stats, need, item, "as good, but not found" if good else "found, but not as good", any_size)
        assert good if hit else not (good and whole), (stats, need, most, item, "found, but not as good" if hit else "as good, but not found", usual)
check(seen["sets"] > 250 and seen["items"] > 30000 and seen["good"] > 5000 and 0 < seen["gave up"] < seen["sets"] * .7 and seen["missed"] < seen["good"] / 2, seen)
# then stats that can be picked together, from the game's own mod pool and for every kind of item; items as the game makes them (so many prefixes and suffixes, one mod of a group, any tier and roll)
# and some on the edge
import poe2_affixes as AX
POOL, DATA, rnd, seen = AX.ModPool(), AX.AffixData(), random.Random(12), dict.fromkeys(("searches", "gave up", "items", "good", "found"), 0)
TEXT = {i: n[1] for src in (POOL.rune_names, AX.ModExtra().names) for i, n in src.items()}
ALL = TR.StatIndex({"entries": [{"id": f"explicit.{i}{twin}", "text": t, "type": "explicit"} for i, t in enumerate(sorted({TR._norm(l) for x in TEXT.values() for l in x.split(" / ")})) for twin in ("", "b")[:1 + ("critical hit chance" in t)]]})
def gives(lines, kind, wanted=False): return {ids: TR._total(same)[0] if wanted else sum(TR.line_value(l) or 0 for l in same) for (ids, _k), same in TR._asked([(l, "explicit") for l in lines], ALL, kind)[0].items()}
def any_roll(line): return re.sub(r"\((-?[\d.]+)-(-?[\d.]+)\)", lambda m: f"{rnd.uniform(*map(float, m.groups())):.2f}" if "." in m.group(0) else str(rnd.randint(*sorted(map(int, m.groups())))), line)
def made_item(rows, families, room):
    room, groups, lines = dict(zip(("prefix", "suffix"), room)), set(), []
    for side, m in [rnd.choice([r for r in rows if r[1][0] == name] or rows) for name in families] + rnd.choices(rows, k=rnd.randint(0, 6)):
        if room[side] and not groups & set(m[4]) and TEXT.get(m[1]):
            room[side] -= 1; groups |= set(m[4]); lines += TEXT[m[1]].split(" / ")
    return [any_roll(l) for l in lines]
for cls in [c for c in KIND if c in POOL.data]:
    kind = TR.own_lines(cls)
    for _i in range(6):
        base = rnd.choice(list(POOL.data[cls])); pool = POOL.with_rune(cls, base, rnd.choice([""] + POOL.runes_for(cls))); rows = [(side, m) for side in ("prefix", "suffix") for m in pool.get(side, [])]
        ids = {m[1] for _side, m in rows}; can = [(f, TR.tier_line((f.tiers.get(rnd.choice(AX.TIERS)) or f.tiers["T1"])[0]["Mod"])) for f in DATA.classes[cls].values() if ids & {r["Mod ID"] for r in f.rows(AX.TIERS)}]
        every = [l for _f, lines in can for l in gives(lines, kind)]; hot = [x for x in can if len(x[1]) > 1 or any(every.count(l) > 1 for l in gives(x[1], kind))]
        picked = rnd.sample(hot, min(len(hot), rnd.choice((1, 2, 3)))); picked += rnd.sample([x for x in can if x not in picked], rnd.choice((1, 2, 2, 3, 5)))
        need = rnd.randint(1, min(len(picked), 5)); q, used, skip = TR.finished_query(cls, base, 82, [lines for _f, lines in picked], need, ALL, kind == "weapon")
        ways = [together(some) for some in itertools.combinations([gives(lines, kind, True) for _f, lines in picked], need)]; size = len(q["query"]["stats"]) + sum(len(g["filters"]) for g in q["query"]["stats"])
        items = [gives(made_item(rows, [f.family for f, _l in rnd.sample(picked, min(len(picked), need + rnd.randint(-1, 1)))], POOL.slots(cls, base)), kind) for _j in range(25)]
        items += [{l: v + rnd.choice((0, 0, 0, -1, -.01, 40)) for l, v in rnd.choice(ways).items() if rnd.random() < .93} for _j in range(20)]
        seen["searches"] += 1; seen["gave up"] += bool(skip); check(need == len(picked) or size <= TR.MOST, (cls, need, len(picked), size))
        for item in items:
            good, hit = as_good(ways, item), found(q, {rnd.choice(l): v for l, v in item.items()}); seen["items"] += 1; seen["good"] += good; seen["found"] += hit
            assert good if hit else skip or not good, (cls, base, need, [lines for _f, lines in picked], item, "found, but not as good" if hit else "as good, but not found", q["query"]["stats"])
check(seen["items"] > 9000 and .9 * seen["good"] < seen["found"] and seen["good"] > 2000 and seen["gave up"] < .25 * seen["searches"], seen)
# and quickly: these took the longest of 13,000 such choices, up to 2 seconds each (now 0.1 where that was measured; a test computer can be a few times slower)
for cls, need, picked in (("Body Armours", 4, "6% increased Evasion Rating / +1 to Spirit; +54 to Spirit; +19 to maximum Life / +19 to maximum Mana; 92% increased Evasion Rating; 39% increased Evasion Rating / +71 to Evasion Rating; 6% increased Evasion Rating / +7 to maximum Mana; "
                           "39% increased Evasion Rating / +42 to maximum Life; +200 to maximum Life; +262 to Evasion Rating; Hits against you have 10% reduced Critical Damage Bonus"),
                          ("Gloves", 6, "Leech 8% of Physical Attack Damage as Life; 92% increased Evasion and Energy Shield; +140 to maximum Life; 39% increased Evasion and Energy Shield / +42 to maximum Life; Leech 8% of Physical Attack Damage as Life / Leech Life 15% faster; "
                           "15% increased Rarity of Items found; 30% reduced Attribute Requirements; Gain 54 Life per enemy killed; +65 to Evasion Rating / +22 to maximum Energy Shield; Leech 8% of Physical Attack Damage as Life / Leech Life 15% slower"),
                          ("Body Armours", 5, "+128 to Armour / +120 to Evasion Rating; 29.1 Life Regeneration per second; +278 to Armour; 20% increased Energy Shield Recharge Rate; 101 to 152 Physical Thorns damage; +142 to Evasion Rating / +43 to maximum Energy Shield; +57 to Spirit; "
                           "+91 to maximum Energy Shield; +128 to Armour / +37 to maximum Energy Shield; +262 to Evasion Rating")):
    picked = [x.split(" / ") for x in picked.split("; ")]; t0 = time.process_time(); q, used, skip = TR.finished_query(cls, "Some Base", 82, picked, need, ALL, False); t0 = time.process_time() - t0
    ways = [together(some) for some in itertools.combinations([gives(lines, "armour", True) for lines in picked], need)]; kept = sum(found(q, {l[0]: v for l, v in way.items()}) for way in ways)
    check(t0 < .9 and kept > 0 and len(skip) == 1 and skip[0].startswith(f"{len(ways) - kept} of the {len(ways)} ways"), (cls, f"{t0:.2f} s", kept, skip))
print(f"{len(ok)} checks passed")
