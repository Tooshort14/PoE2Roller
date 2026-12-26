# My shop (Ange listings) with a fake trade site and stubbed tkinter. Run: python tests/smoke_shop.py
import os, json, tempfile, datetime
__file__ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "smoke_chaos.py")
exec(open(__file__).read().split("a=m.App()")[0])
import poe2_shop as SH, poe2_trade as TR
ok = 0
def check(c, msg):
    global ok
    if not c:
        print("FAIL", msg); raise SystemExit(1)
    ok += 1

NOW = datetime.datetime(2026, 12, 18, 12, 0, tzinfo=datetime.timezone.utc)
def iso(hours_ago):
    return (NOW - datetime.timedelta(hours=hours_ago)).strftime("%Y-%m-%dT%H:%M:%SZ")

def listing(lid, acct, amount, cur, item, hours_ago=1, x=0, y=0):
    return {"id": lid, "listing": {"indexed": iso(hours_ago), "stash": {"name": "Shop", "x": x, "y": y},
                                   "price": {"type": "~b/o", "amount": amount, "currency": cur},
                                   "account": {"name": acct}}, "item": item}

# real shapes from the trade site (2026-12-17): explicitMods are dicts with markup and a stat hash
RARE = {"name": "Fate Apparatus", "typeLine": "Lead Trap", "baseType": "Lead Trap", "rarity": "Rare", "frameType": 2,
        "ilvl": 55, "w": 2, "h": 2, "explicitMods": [
            {"description": "22% increased [Physical] Damage", "hash": "stat.explicit.stat_1509134228"},
            {"description": "+16 to [Intelligence|Intelligence]", "hash": "stat.explicit.stat_328541901"},
            {"description": "Adds 1 to 25 [Lightning|Lightning] Damage", "hash": "stat.explicit.stat_3336890334"}]}
UNIQUE = {"name": "The Eternal Spark", "typeLine": "Crystal Focus", "baseType": "Crystal Focus", "rarity": "Unique",
          "frameType": 3, "w": 2, "h": 2, "explicitMods": [
              {"description": "55% increased [EnergyShield|Energy Shield]", "hash": "stat.explicit.stat_4015621042"}]}
ORB = {"typeLine": "Chaos Orb", "baseType": "Chaos Orb", "frameType": 5, "stackSize": 20, "w": 1, "h": 1}

check(SH.clean("+16 to [Intelligence|Intelligence]") == "+16 to Intelligence", "markup alias")
check(SH.clean("22% increased [Physical] Damage") == "22% increased Physical Damage", "markup plain")
r = SH.row_of(listing("a", "Me#1", 3, "divine", RARE, x=4, y=6))
check(r["title"] == "Fate Apparatus, Lead Trap" and r["rarity"] == "Rare" and (r["x"], r["y"], r["w"]) == (4, 6, 2), r)
check(r["mods"][1] == "+16 to Intelligence", r["mods"])
check(SH.row_of(listing("o", "Me#1", 1, "divine", ORB))["title"] == "20x Chaos Orb", "stack title")
check(abs(SH.hours_listed(iso(5), NOW) - 5) < 1e-6 and SH.hours_listed("bad") is None, "hours")
q = SH.compare_queries(r)
f = q[0][1]["query"]
check(f["type"] == "Lead Trap" and f["status"]["option"] == "securable", f)
check(f["stats"][0]["filters"][0] == {"id": "explicit.stat_1509134228", "disabled": False, "value": {"min": 18}},
      f["stats"][0]["filters"][0])
check(f["stats"][0]["filters"][2]["value"]["min"] == 11, "two-number mod uses the average")   # (1+25)/2*0.85
check([lbl for lbl, _ in q] == ["all its stats", "2 of its 3 stats", "1 of its 3 stats"], [l for l, _ in q])
u = SH.compare_queries(SH.row_of(listing("u", "Me#1", 1, "divine", UNIQUE)))
check(u[0][0] == "rolled like yours" and u[1][1]["query"]["name"] == "The Eternal Spark", u)
check(SH.compare_queries(SH.row_of(listing("o", "Me#1", 1, "divine", ORB))) == [], "currency not compared")
MAGIC = dict(RARE, name="", typeLine="Serrated Lead Trap of Mastery", rarity="Magic", frameType=1)
check(SH.compare_queries(SH.row_of(listing("g", "Me#1", 1, "exalted", MAGIC)))[0][1]["query"]["type"] == "Lead Trap",
      "magic compared on its base")

# fake trade site: search returns ids, fetch returns listings
class Fake:
    def __init__(self, pages):
        self.pages, self.calls = pages, []
    def _req(self, url, body=None, max_wait=90):
        self.calls.append((url, body))
        if body is not None:
            self.last = self.pages(body)
            return {"id": "qid", "total": len(self.last), "result": [x["id"] for x in self.last]}
        ids = url.split("/fetch/")[1].split("?")[0].split(",")
        return {"result": [x for x in self.last if x["id"] in ids]}

others = [listing(f"o{i}", f"Other#{i}", p, "chaos", RARE) for i, p in enumerate((40, 45, 50, 60))]
mine = listing("m1", "Me#1234", 80, "chaos", RARE)
def pages(body):
    flt = body["query"].get("filters", {}).get("trade_filters", {}).get("filters", {})
    if "account" in flt:
        return [mine]
    return [mine] + others
fk = Fake(pages)
conv = lambda p: TR.to_chaos(p, 20.0, 10.0, {})
total, got = SH.listings(fk, SH.my_query("Me#1234"), "League", n=100)
check(total == 1 and got[0]["id"] == "m1", "my listings")
mk = SH.market(fk, SH.row_of(mine), "League", conv, "me#1234")
check(mk and mk["n"] == 4 and mk["min"] == 40 and mk["label"] == "all its stats", mk)   # own listing left out
st, why, new, cur = SH.suggest(SH.row_of(mine), 80, mk, 2)
check(st == "undercut" and new == 46 and "similar ones from" in why, (st, why, new))     # low=48.75 -> -5% = 46.3
st, why, new, cur = SH.suggest(SH.row_of(mine), 80, None, 30, stale_hours=12, drop_pct=10)
check(st == "slow" and new == 72, (st, new))
st, why, new, cur = SH.suggest(SH.row_of(mine), 80, {"n": 3, "min": 10, "low": 10}, 1)
check(new == 40, "never below half")
st, why, new, cur = SH.suggest(SH.row_of(listing("d", "Me#1", 1, "divine", RARE)), 20, None, 30)
check(st == "slow" and new is None and "can't go lower" in why, "1 divine, no rates")
units = {"chaos": 1.0, "divine": 20.0, "exalted": 0.1}
st, why, new, cur = SH.suggest(SH.row_of(listing("d", "Me#1", 1, "divine", RARE)), 20, None, 30, units=units)
check((new, cur) == (18, "chaos"), (new, cur))
st, why, new, cur = SH.suggest(SH.row_of(listing("c", "Me#1", 2, "chaos", RARE)), 2, None, 30, units=units)
check((new, cur) == (18, "exalted"), (new, cur))
check(SH.suggest(SH.row_of(mine), 80, {"n": 3, "min": 79, "low": 79}, 1)[0] == "ok", "within tolerance")
check(SH.suggest(SH.row_of(mine), 1.0, {"n": 9, "min": 0, "low": 0}, 99)[0] == "ok", "1 chaos not watched")
# one seller listing four cheap copies is one seller: no undercut on that (owner 2026-12-21)
others[:] = [listing(f"o{i}", "Other#2", p, "chaos", RARE) for i, p in enumerate((40, 45, 50, 60))]
mk1 = SH.market(fk, SH.row_of(mine), "League", conv, "me#1234")
check(mk1 and mk1["n"] == 1 and mk1["min"] == 40, mk1)
check(fk.calls[-2][1]["query"]["filters"]["trade_filters"]["filters"]["collapse"] == {"option": "true"},
      "the shop's market search asks for one listing per seller")
st, why, new, cur = SH.suggest(SH.row_of(mine), 80, mk1, 2)
check(st == "ok" and new is None and "only 1 seller" in why, (st, why, new))
st, why, new, cur = SH.suggest(SH.row_of(mine), 80, {"n": 9, "min": 40, "low": 45, "fixed": True}, 2)
check(st == "ok" and new is None and "price-fixed" in why, (st, why, new))
# market numbers saved before 0.17 counted listings, not sellers: they're dropped and fetched again
d0 = tempfile.mkdtemp()
json.dump({"account": "Me#1", "seen": {}, "pinged": {}, "markets": {
    "old": {"ts": 1, "mk": {"label": "x", "total": 10, "min": 40, "low": 45, "n": 10}},
    "new": {"ts": 1, "mk": {"label": "x", "total": 10, "min": 40, "low": 45, "n": 10, "fixed": False}},
    "none": {"ts": 1, "mk": None}}}, open(os.path.join(d0, "shop.json"), "w"))
s0 = SH.ShopState(d0)
check(set(s0.markets) == {"new", "none"}, ("old market numbers are dropped", s0.markets))

# memory: gone = sold, new account starts fresh, one empty answer not trusted
d = tempfile.mkdtemp()
s = SH.ShopState(d)
rows = [SH.row_of(mine), SH.row_of(listing("m2", "Me#1234", 5, "divine", UNIQUE))]
check(s.update(rows, "Me#1234") == [], "first check")
check(s.update(rows[:1], "Me#1234")[0]["id"] == "m2", "gone")
check(s.update([], "Me#1234") == [] and s.seen, "one empty answer ignored")
check(s.update([], "Me#1234")[0]["id"] == "m1", "second empty answer counts")
s.update(rows, "Me#1234"); check(s.update(rows, "Other#9") == [], "new account: nothing gone")
# another league: what is listed in the one before isn't sold (until 0.23.0 every item there was "Sold (or taken down)"). A file from before doesn't know the league
d9 = tempfile.mkdtemp(); s9 = SH.ShopState(d9); s9.update(rows, "Me#1234"); check([g["id"] for g in s9.update(rows[:1], "Me#1234", "Standard")] == ["m2"], "from a file without a league: as before")
check(s9.update([dict(rows[0], id="x1")], "Me#1234", "Hardcore") == [] and list(s9.seen) == ["x1"], ("another league", s9.seen)); s9.save(); s9 = SH.ShopState(d9)
check(s9.league == "Hardcore" and s9.update(rows, "Me#1234", "Standard") == [] and [g["id"] for g in s9.update(rows[:1], "Me#1234", "Standard")] == ["m2"], "after a restart, too")
check(s.ping_once("m1", "undercut") and not s.ping_once("m1", "undercut") and s.ping_once("m1", "slow"), "ping once")
s.markets["m1"] = {"ts": 1000}
due = s.due(rows, 5, 2000, 600)
check([r["id"] for r in due] == ["m2", "m1"], "never-checked first")
check(s.due(rows, 5, 1200, 600)[0]["id"] == "m2" and len(s.due(rows, 5, 1200, 600)) == 1, "recently checked skipped")
s.save(); check(SH.ShopState(d).account == "other#9", "saved")

# the page
a = m.App()
a.clog.enabled = False
names = [a.tabs.tab(i, "text") for i in range(a.tabs.index("end"))]
check("My shop" in names and m.NAV_PAGES["My shop"] == "trade", "page listed")
check(any(x[0] == "reprice" for x in a.HK_ACTIONS), "reprice key")
a.shop_state = SH.ShopState(None)
a.book.cpd, a.book.epc = 20.0, 10.0
a.vars["shop_alert_sold"].set(True); a.vars["shop_alert_under"].set(True); a.vars["shop_alert_slow"].set(True)
sent = []
m.AL.send = lambda *x, **k: sent.append(x)
r1, r2 = SH.row_of(mine), SH.row_of(listing("m2", "Me#1234", 5, "divine", UNIQUE, hours_ago=0.5))
a.shop_state.markets["m1"] = {"ts": 1, "mk": mk}
a._shop_show([r1, r2], [{"id": "z", "title": "Old Ring", "amount": 2, "currency": "divine"}], 2, "League", False)
byid = {r["id"]: r for r in a.shop_rows}
check(byid["m1"]["status"] == "undercut" and byid["m1"]["new"] == 46, byid["m1"])
check(len(sent) == 1 and "Sold" in sent[0][2] and "Undercut" in sent[0][2], sent)
r3 = dict(r2, id="m3", indexed=datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
a._shop_rows_from([r3]); got = a.shop_rows[0]; check(got["status"] == "unknown" and "next checks" in got["reason"], ("not compared yet: the site allows only so many questions, and that isn't OK", got["status"], got["reason"]))
a.shop_state.markets["m3"] = {"ts": 1, "mk": None}; a._shop_rows_from([r3]); got = a.shop_rows[0]
check(got["status"] == "ok" and got["reason"] == "nobody else sells one like it", ("compared, and there is nothing to compare with", got["status"], got["reason"])); a.shop_state.markets["m3"] = {"ts": 1, "mk": None, "odd": 8}; a._shop_rows_from([r3]); got = a.shop_rows[0]
check(got["status"] == "unknown" and got["reason"] == "8 others sell one, but at no price that can be read", ("listed in an orb without a rate isn't nobody", got["status"], got["reason"])); a.shop_state.markets.pop("m3")
check([SH.fmt_c(x) for x in (12.4, 1.25, 0.4, 0.0299, 0.0004)] == ["12c", "1.2c", "0.4c", "0.03c", "0.0004c"], ("1 Exalted Orb isn't 0 Chaos", [SH.fmt_c(x) for x in (12.4, 1.25, 0.4, 0.0299, 0.0004)]))
a._shop_rows_from([dict(r3, amount=1, currency="exalted")]); check(a.shop_rows[0]["status"] == "ok" and "not watched" in a.shop_rows[0]["reason"], a.shop_rows[0]["reason"]); a._shop_rows_from([r1, r2])
a._shop_show([r1, r2], [], 2, "League", False)
check(len(sent) == 1, "same problem doesn't ping twice")
# screen position of the item: middle of its cells in the calibrated stash grid
for k, v in (("stash_x1", 100), ("stash_y1", 200), ("stash_x2", 650), ("stash_y2", 750)):
    a.vars[k].set(v)
a.vars["shop_layout"].set("Normal")
check(a._shop_cell({"x": 0, "y": 0, "w": 2, "h": 2}) == (125, 225), a._shop_cell({"x": 0, "y": 0, "w": 2, "h": 2}))
check(a._shop_cell({"x": None, "y": 0}) is None, "no position")
print(f"{ok} checks passed")
