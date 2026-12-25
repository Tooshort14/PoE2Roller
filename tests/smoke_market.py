# Prices and market brain without the network. Run: python tests/smoke_market.py
import os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import poe2_prices as PR, poe2_market as MK, poe2_trade as TR
ok = 0
def check(c, msg):
    global ok
    if not c:
        print("FAIL", msg); sys.exit(1)
    ok += 1

# --- price book ---
tmp = tempfile.mkdtemp()
calls = []
def fp(lg):
    calls.append(lg); return {"chaos orb": 0.04, "exalted orb": 0.0065, "omen of sinistral exaltation": 0.5,
                              "essence of the body": 0.003, "artificer's orb": 0.0077}
book = PR.PriceBook(os.path.join(tmp, "p.json"), fetch_prices=fp, fetch_rates=lambda lg: (25.0, 6.0), clock=lambda: 1000)
check(book.refresh("L") and not book.refresh("L") and calls == ["L"], "refresh once, then cached")
book2 = PR.PriceBook(os.path.join(tmp, "p.json"), fetch_prices=fp, fetch_rates=lambda lg: (25.0, 6.0), clock=lambda: 1100)
check(book2.fresh("L") and book2.lookup("Chaos Orb") == 0.04, "cache file survives a restart")
check(book.lookup("Artificers Orb") == 0.0077, "apostrophes ignored")
CUR = "Item Class: Stackable Currency\r\nRarity: Currency\r\nChaos Orb\r\n--------\r\nStack Size: 1,234/40\r\n--------\r\nRemoves a random modifier"
r = book.price_text(CUR)
check(r and r[0] == "Chaos Orb" and r[2] == 1234 and abs(r[3] - 49.36) < 1e-6, "stack priced")
check(PR.stack_size("x") == 1 and PR.stack_size("Stack Size: 7/10") == 7, "stack size")
check(PR.fmt_div(2.345, 25, 6) == "2.3 Div" and PR.fmt_div(0.04, 25, 6) == "6.0 Ex" and PR.fmt_div(0.5, 25, 6) == "75 Ex", "formats")
check(PR.fmt_div(0.04, 25, None) == "1.0 Chaos" and PR.fmt_div(None) == "?", "format fallbacks")
RARE = "Item Class: Rings\r\nRarity: Rare\r\nDoom Loop\r\nSapphire Ring\r\n--------\r\n+20% to Cold Resistance\r\n"
check(book.price_text(RARE) is None, "rares are not exchange items")
snap = PR.nw_total([{"text": CUR}, {"text": RARE}, {"text": ""}], book)
check(snap["items"] == 2 and snap["priced"] == 1 and abs(snap["divine"] - 49.36) < 1e-3, "net worth sums exchange items")
PR.nw_save(tmp, dict(snap, time="t1", league="L")); PR.nw_save(tmp, dict(snap, time="t2", league="X"))
check([h["time"] for h in PR.nw_history(tmp, "L")] == ["t1"], "history per league")

# --- trade: fake client ---
IDX = TR.StatIndex(TR.parse_stats({"result": [{"id": "explicit", "entries": [
    {"id": "explicit.stat_cold", "text": "+#% to Cold Resistance", "type": "explicit"},
    {"id": "explicit.stat_life", "text": "+# to maximum Life", "type": "explicit"},
    {"id": "explicit.stat_ms", "text": "#% increased Movement Speed", "type": "explicit"},
    {"id": "explicit.stat_as", "text": "#% increased Attack Speed", "type": "explicit"},
    {"id": "explicit.stat_as_own", "text": "#% increased Attack Speed (Local)", "type": "explicit"},
    {"id": "explicit.stat_dex", "text": "+# to Dexterity", "type": "explicit"}]}]}))
class Fake:
    def __init__(self, answers): self.answers, self.queries = list(answers), []
    def prices(self, q, league, n=10):
        self.queries.append(q); a = self.answers.pop(0); return a, [{"amount": x, "currency": "chaos"} for x in range(1, min(a, 10) + 1)]
conv = lambda p: float(p["amount"])
RARE2 = RARE + "+60 to maximum Life\r\n"
f = Fake([1, 9])
e = MK.estimate_rare(RARE2, IDX, f, "L", conv)
check(e["of"] == 2 and e["need"] == 1 and e["summary"]["n"] == 9 and e["confidence"] == "fair", "relaxes one stat when too few")
check(f.queries[1]["query"]["stats"][0]["type"] == "count" and f.queries[1]["query"]["stats"][0]["value"]["min"] == 1, "count group")
f = Fake([20])
e = MK.estimate_rare(RARE2, IDX, f, "L", conv)
check(e["need"] == 2 and e["confidence"] == "good" and len(f.queries) == 1, "exact match is enough")
check(MK.estimate_rare("Rarity: Rare\r\nX\r\nY\r\n", IDX, Fake([]), "L", conv).get("error"), "no stats -> error")
twin = {"query": {"stats": [{"type": "and", "filters": [{"id": "a"}, {"id": "b"}]}, {"type": "count", "value": {"min": 1}, "filters": [{"id": "crit1"}, {"id": "crit2"}]}]}}
check(MK.relaxed(twin, 2)["query"]["stats"] == [{"type": "count", "value": {"min": 2}, "filters": [{"id": x} for x in ("a", "b", "crit1", "crit2")]}], ("a stat the site has twice: either of the two", MK.relaxed(twin, 2)))
for cls, sid in (("Bows", "explicit.stat_as_own"), ("Gloves", "explicit.stat_as")):                   # a bow's speed is its own, gloves give it to the character
    f = Fake([20]); MK.estimate_rare(f"Item Class: {cls}\r\nRarity: Rare\r\nDoom Song\r\nSome Base\r\n--------\r\nItem Level: 82\r\n--------\r\n10% increased Attack Speed\r\n", IDX, f, "L", conv)
    check([x["id"] for x in f.queries[0]["query"]["stats"][0]["filters"]] == [sid], (cls, f.queries[0]["query"]["stats"]))
UNI = ("Item Class: Boots\r\nRarity: Unique\r\nBushwhack\r\nLizardscale Boots\r\n--------\r\n{ Unique Modifier — Speed }\n"
       "25(15-25)% increased Movement Speed\r\n{ Unique Modifier — Attribute }\n+20(10-20) to Dexterity\r\n")
f = Fake([72, 6])
u = MK.price_any(UNI, IDX, f, "L", conv, book)
check(u["kind"] == "unique" and u["floor_total"] == 72 and u["like_total"] == 6 and u["roll"] == 1.0, "unique floor + like yours")
check(f.queries[0]["query"]["stats"][0]["filters"] == [] and f.queries[0]["query"]["name"] == "Bushwhack", "floor search has no stats")
check(MK.price_any(CUR, IDX, Fake([]), "L", conv, book)["kind"] == "exchange", "currency priced from the book, no trade call")
rows = MK.profit_rows([{"label": "a"}, {"label": "b"}, {"label": "c"}],
                      lambda c: {"cost": 10}, lambda c: 2, lambda c: {"a": 15, "b": 40, "c": None}[c["label"]])
check([r["label"] for r in rows] == ["b", "a"] and rows[0]["profit"] == 28, "profit ranking")

# --- prices come from sellers, not listings (owner 2026-12-21): one listing per seller ---
import json, copy
q0 = TR.base_query("Vile Robe", 1)
q0["query"]["filters"]["trade_filters"] = {"filters": {"price": {"option": "divine"}}}
keep = copy.deepcopy(q0)
q1 = TR.one_per_seller(q0)
tf = q1["query"]["filters"]["trade_filters"]["filters"]
check(tf["collapse"] == {"option": "true"} and tf["price"] == {"option": "divine"} and q0 == keep,
      "the site's one-listing-per-seller switch is added, other trade filters kept, the query isn't changed")
check(TR.one_per_seller({"query": {"type": "X"}})["query"]["filters"]["trade_filters"]["filters"]["collapse"],
      "a query with no filters gets the switch too")
class Resp:
    def __init__(self, d): self.d, self.headers = d, {}
    def __enter__(self): return self
    def __exit__(self, *a): return False
    def read(self): return json.dumps(self.d).encode()
sent = []
ROWS = [("A", 1), ("A", 1), ("A", 2), ("B", 3), ("A", 3), ("C", 4), ("D", 5), ("D", 5), ("E", 6), (None, 7)]
def opener(req, timeout=20):
    body = json.loads(req.data) if req.data else None
    sent.append(body)
    if body is not None:
        return Resp({"id": "q", "total": 57, "result": [f"i{k}" for k in range(10)]})
    return Resp({"result": [{"listing": {"price": {"amount": p, "currency": "chaos"},
                                         "account": ({"name": a} if a else {})}} for a, p in ROWS]})
cl = TR.TradeClient("t", opener=opener, sleep=lambda s: None, clock=iter(range(0, 10**6, 2)).__next__)
total, ps = cl.prices(q0, "L")
check(total == 57 and [p["amount"] for p in ps] == [1, 3, 4, 5, 6, 7], ("each seller's cheapest copy only", ps))
check(sent[0]["query"]["filters"]["trade_filters"]["filters"]["collapse"] == {"option": "true"},
      "the search asks the site for one listing per seller")
check(TR.price_summary([float(p["amount"]) for p in ps])["n"] == 6, "n counts sellers")
check(TR.price_summary([1 / 33.4] * 3 + [5 / 33.4])["min"] * 33.4 > 0.99 and abs(TR.price_summary([5 / 33.4] * 5)["low"] * 33.4 - 5) < 0.01, ("a unique for 1 Exalted Orb isn't 0 Chaos", TR.price_summary([1 / 33.4] * 3 + [5 / 33.4])))
# price fixing (Exiled Exchange 2's check): a full page of cheapest listings mostly in odd currencies
odd = [{"amount": 1, "currency": "alch"}] * 8 + [{"amount": 1, "currency": "exalted"}] * 2
check(TR.looks_price_fixed(odd), "mostly odd currencies on a full page: looks price-fixed")
check(not TR.looks_price_fixed([{"amount": 1, "currency": "regal"}] * 10), "a page of 1 Regal junk is normal")
check(not TR.looks_price_fixed(odd[:5]), "a short page isn't judged")
check(not TR.looks_price_fixed([{"amount": 40, "currency": "regal"}] * 3 + [{"amount": 2, "currency": "divine"}] * 7),
      "mostly Divine: fine")
check(TR.looks_price_fixed([{"amount": 50, "currency": "aug"}] * 10), "big piles of cheap orbs count as odd")
# 1-2 sellers: still shown, never trusted
f = Fake([2, 2])
e = MK.estimate_rare(RARE2, IDX, f, "L", conv)
check(e["summary"]["n"] == 2 and e["confidence"] == "few" and e["fixed"] is False, e)
class OddFake(Fake):
    def prices(self, q, league, n=10):
        self.queries.append(q); return self.answers.pop(0), list(odd)
e = MK.estimate_rare(RARE2, IDX, OddFake([40]), "L", conv)
check(e["fixed"] is True and e["confidence"] == "good", e)
u = MK.price_any(UNI, IDX, OddFake([72, 6]), "L", conv, book)
check(u["fixed"] is True, "unique: price-fixed flag")
u = MK.price_any(UNI, IDX, Fake([72, 6]), "L", conv, book)
check(u["fixed"] is False, "unique: normal currencies")

# numbers check 2026-12-21: a unique's headline comes from "rolled like yours": that page is checked for price fixing too
class LikeOddFake(Fake):
    def prices(self, q, league, n=10):
        self.queries.append(q); a = self.answers.pop(0)
        return a, ([{"amount": 50 + k, "currency": "chaos"} for k in range(10)] if len(self.queries) == 1 else list(odd))
u = MK.price_any(UNI, IDX, LikeOddFake([72, 10]), "L", conv, book)
check(u["fixed"] is True and u["like"], ("the headline's page looks price-fixed", u.get("fixed")))
print(f"{ok} checks passed")
