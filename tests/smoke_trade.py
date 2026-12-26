# Price check: trade stat matching and the search link (offline: a sample of the trade site's stat list).
# Run: python tests/smoke_trade.py
import json, os, sys, tempfile, urllib.parse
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
import poe2_market as MK
class Market:                                                         # nobody sells one as good: then one stat may be missing, then two
    def __init__(self): self.asked = []
    def prices(self, q, league, n=10): self.asked.append(q["query"]["stats"]); return 0, []
site_ = Market(); est = MK.estimate_rare(ROBE, idx, site_, "x", None)
check(est["of"] == 3 and [g[0].get("value") for g in site_.asked] == [None, {"min": 2}, {"min": 1}] and all(len({f["id"] for f in g[0]["filters"]}) == len(g[0]["filters"]) == 3 for g in site_.asked), ("its three stats, each asked for once", est["of"], site_.asked))
# any two of three, one of them a stat the site has twice with the same words: either of the two will do. A mace's own crit is the second one (every recorded mace has it)
made = TR.finished_query("One Hand Maces", "Some Base", 82, [["30% increased Critical Hit Chance"], ["+100 to Accuracy Rating"], ["+80 to maximum Life"]], 2, idx, True)[0]["query"]["stats"]
check(len(made) == 1 and made[0]["type"] == "count" and made[0]["value"] == {"min": 2} and sorted(f["id"] for f in made[0]["filters"]) == sorted(["explicit.stat_587431675", "explicit.stat_2375316951", "explicit.stat_691932474", "explicit.stat_3299347043"]), made)
# a mod with two lines is one of the three, not two: that mod alone met "any 2 of 3", and the finished item looked cheaper than it is (found 25 Dec 2026)
two_ = [["33% increased Energy Shield", "+33 to maximum Life"], ["+40% to Fire Resistance"], ["+100 to Accuracy Rating"]]
made, used, skip = TR.finished_query("Gloves", "Some Base", 82, two_, 2, idx, False); made = made["query"]["stats"]
check(len(made) == 1 and made[0]["value"] == {"min": 2} and used == [g[0] for g in two_] and not skip and len(made[0]["filters"]) == len(idx.find_all(two_[0][0], "explicit", "armour")) + 2, (made, used, skip))
made, used, skip = TR.finished_query("Gloves", "Some Base", 82, [["Nobody knows 5 of this", "+33 to maximum Life"]] + two_[1:], 2, idx, False); check(used[0] == "+33 to maximum Life" and not skip and len(made["query"]["stats"][0]["filters"]) == 3, ("the line the site knows", used, skip))
check(len(TR.finished_query("Gloves", "Some Base", 82, two_, 3, idx, False)[1]) == 4, "all of them: both lines, as before")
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
print(f"{len(ok)} checks passed")
