# The trade site allows 30 questions in ten minutes, the player's browser included. What it wasn't asked is unknown: not free, not "nobody sells it". The Craft
# planner's base prices, Net worth, pages opened in the browser, and what the app remembers over a restart. Stubbed tkinter, no network: the app's own trade
# client with a made-up site behind it. Run: python tests/smoke_limits.py
import json, os, sys, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
__file__ = os.path.join(ROOT, "tests", "smoke_chaos.py")
exec(open(__file__).read().split("a=m.App()")[0])
import poe2_trade as TR
ok = 0


def check(c, what):
    global ok
    if not c:
        print("FAILED:", what); raise SystemExit(1)
    ok += 1


class Clock:
    def __init__(self): self.t = 1000.0
    def __call__(self): return self.t
    def sleep(self, s): self.t += s


def web(used, answer):
    """The app's own client after `used` questions a moment ago. answer(query) -> [(amount, currency, seller)]"""
    import io
    clock, brake, asked, have = Clock(), TR.Brake(), [], []
    for _i in range(used):
        brake.sent(clock.t)

    class Page(io.BytesIO):
        headers = {}

    def opener(req, timeout=0):
        clock.t += 0.2
        if "/fetch/" in req.full_url:
            ids = req.full_url.split("/fetch/")[1].split("?")[0].split(",")
            return Page(json.dumps({"result": [{"listing": {"price": {"amount": have[int(i)][0], "currency": have[int(i)][1]}, "account": {"name": have[int(i)][2]}}, "item": {}} for i in ids]}).encode())
        body = json.loads(req.data); asked.append(body); have[:] = answer(body["query"])
        return Page(json.dumps({"id": "q", "total": len(have), "result": [str(i) for i in range(len(have))]}).encode())
    c = TR.TradeClient("t", opener=opener, sleep=clock.sleep, clock=clock, brake=brake); c.asked = asked
    return c


class SyncThread:
    def __init__(self, target=None, daemon=None, **k): self.t = target
    def start(self): self.t()


a = m.App(); a.clog.enabled = False; a._nw_chart = lambda: None
a.after = lambda ms, f=None, *x: f(*x) if f and not ms else None
m.threading.Thread = SyncThread
m.AX.fetch_leagues = lambda: []
a.vars["chaos_per_div"].set("20"); a.vars["ex_per_chaos"].set("10"); a.vars["orb_prices"].set(json.dumps({"exalted orb": 0.005, "chaos orb": 0.05}))

# ---- the Craft planner's white bases: 500 ex at the item level that is set (one seller), 2 ex at the level that is enough
a.vars["g_class"].set("Rings"); a.vars["g_base"].set("Sapphire Ring"); a.vars["g_ilvl"].set(82)
cls, base, pool, ilvl = a._g_pool()
low_of = lambda q: q["filters"]["misc_filters"]["filters"]["ilvl"]["min"]
bases = lambda q: [(500, "exalted", "rich")] if low_of(q) >= 82 else [(2, "exalted", f"s{i}") for i in range(10)]
def ask_bases(used, answer=bases, **k):
    a._g_trade = c = web(used, answer); return a._g_trade_bases(cls, base, ilvl, pool, None, need=75, **k), len(c.asked)
(bx, px, note), n = ask_bases(0); check(bx == 2.0 and n == 2 and "Item level 75+ is enough" in note and "seller" not in note, ("both asked", bx, note))
(bx, px, note), n = ask_bases(24); check(bx is None and n == 1 and "busy" in note and "unknown" in note and "500" not in note, ("only the first one answered: 500 ex isn't the price", bx, note))
def broken(q):
    if low_of(q) < 82: raise OSError("no answer")
    return bases(q)
(bx, px, note), n = ask_bases(0, broken); check(bx is None and "unknown" in note, ("the same when the site doesn't answer", bx, note))
(bx, px, note), n = ask_bases(24, lambda q: []); check(bx is None and "busy" not in note and "listed: its price is unknown" in note, ("asked, and nobody sells one", bx, note))
(bx, px, note), n = ask_bases(25, lambda q: []); check(bx is None and "busy" in note and "listed: its price is unknown" not in note, ("not asked isn't nobody", bx, note))
real, m.GD.lowest_ilvl = m.GD.lowest_ilvl, lambda goal, pool: 60                      # a question more, for bases that would do with worse odds
few = lambda q: [(500, "exalted", "rich")] if low_of(q) >= 82 else [(2, "exalted", "s1"), (2, "exalted", "s2")]
(bx, px, note), n = ask_bases(22, few, goal=object()); check(bx == 2.0 and "only 2 sellers" in note and "busy" in note and "price is unknown" not in note, ("the base is priced, only the other way isn't checked", bx, note)); m.GD.lowest_ilvl = real
a._g_trade = c = web(0, bases); a._g_trade_bases(cls, base, ilvl, pool, None, need=75); a._g_trade_bases(cls, base, ilvl, pool, None, need=75); check(len(c.asked) == 2, ("a second click asks nothing again", len(c.asked)))
# ---- Net worth: every unique by name, two questions each. Nobody sells it: unknown, never 0
said = lambda w: " | ".join(str(c[1].get("text")) for c in w.config.call_args_list)
uni = lambda name, base="Utility Belt": {"text": f"Item Class: Belts\nRarity: Unique\n{name}\n{base}\n--------\nItem Level: 80\n--------\n+50 to maximum Life\n"}
sells = lambda q: {"Mageblood": [(2, "divine", f"s{i}") for i in range(6)], "Headhunter": [(5, "divine", "s1"), (5, "divine", "s2")]}.get(q.get("name"), [])
a._league_now = lambda: "Test"; a.book.refresh = lambda *x, **k: None; a._trade_index = TR.StatIndex({"entries": [{"id": "explicit.life", "text": "# to maximum Life", "type": "explicit"}]})
def worth(used, answer=sells, items=("Mageblood", "Lost Belt", "Headhunter")):
    a.nw_items, a.nw_uniques = [uni(x) for x in items], {}; a.trade_client = c = web(used, answer); a.nw_note.config.reset_mock(); a.nw_parts.config.reset_mock(); a._nw_price_uniques(); return c
c = worth(0); check(a.nw_uniques == {"Mageblood": 2.0, "Lost Belt": None, "Headhunter": 5.0} and len(c.brake.at) == 5, ("two questions each, one when nobody sells it", a.nw_uniques, len(c.brake.at)))
check(a.nw_snap["divine"] == 7.0 and a.nw_snap["priced"] == 2 and ("Lost Belt", 1, None, "unknown") in a.nw_snap["lines"], a.nw_snap)
check("1 unique nobody sells: its value is unknown" in said(a.nw_parts) and "not priced yet" not in said(a.nw_parts).split(" | ")[-1] and any(x[1]["values"][2] == "unknown" for x in a.nw_tree.insert.call_args_list), said(a.nw_parts))
c = worth(20); check(a.nw_uniques.get("Headhunter") == 5.0 and c.clock.t > 1300 and c.most == TR.AT_MOST, ("a long list leaves room for checking a price in between, and waits", c.clock.t))
c = worth(18); quick = c.clock.t; c2 = web(18, sells); c2.prices({"query": {"name": "Mageblood"}}, "Test"); check(quick > 1300 and c2.clock.t < 1010, "a single price doesn't wait")
def pressed(q): a._nw_price_uniques(); return sells(q)                           # he clicks Stop while the first one is asked
c = worth(0, pressed); check(len(c.asked) == 1 and "Stopped" in said(a.nw_note) and a.nw_running is None, (len(c.asked), said(a.nw_note)))
c = worth(0); n = len(c.asked); a.nw_uniques = {}; a._nw_price_uniques(); check(len(c.asked) == n and a.nw_uniques["Mageblood"] == 2.0, "again within ten minutes: nothing is asked twice")

# ---- a search opened in his browser counts like two of the app's own questions, and when it could lock him out he is asked first
import webbrowser, types
gone, asked, answer = [], [], {"yes": True}; webbrowser.open = gone.append
box = types.ModuleType("tkinter.messagebox"); box.askyesno = lambda title, text, **k: (asked.append(text), answer["yes"])[1]; sys.modules["tkinter.messagebox"] = box; m.tk.messagebox = box
TR.BRAKE.at.clear(); a._open_url("https://www.pathofexile.com/trade2/search/poe2/X?q=1"); a._open_url("https://github.com/x"); check(len(gone) == 2 and len(TR.BRAKE.at) == 2 and not asked, (gone, len(TR.BRAKE.at)))
[TR.BRAKE.sent(time.monotonic()) for _i in range(27)]; a._open_url("https://www.pathofexile.com/trade2/search/poe2/X?q=2"); check(len(asked) == 1 and "ten minutes" in asked[0] and len(gone) == 3 and len(TR.BRAKE.at) == 31, (asked, len(TR.BRAKE.at)))
answer["yes"] = False; a._open_url("https://www.pathofexile.com/trade2/search/poe2/X?q=3"); check(len(gone) == 3 and len(TR.BRAKE.at) == 31, "he'd rather wait")
note = []; a._trade_note = lambda text, color: note.append(text); m.TR.load_stats = lambda path, fetch=True: {"entries": [{"id": "explicit.life", "text": "# to maximum Life", "type": "explicit"}]}
item = "Item Class: Rings\nRarity: Rare\nDoom Loop\nTopaz Ring\n--------\nItem Level: 80\n--------\n+99 to maximum Life\n"; a.vars["price_open_trade"].set(True); a.price_item = lambda *x, **k: None; a.check_text = lambda t: setattr(a, "chk_text", t); a.q.put(("check_price", item)); a._poll()
check(len(asked) == 2 and len(gone) == 3 and "Not opened" in note[-1] and "there is room again" in note[-1], ("by hotkey, in the game: no question that hides behind it, a note", asked, note))
TR.BRAKE.at.clear(); a.q.put(("check_price", item)); a._poll(); check(len(gone) == 4 and "Opened a trade search" in note[-1] and len(TR.BRAKE.at) == 2, note)
import inspect; check(inspect.getsource(m).count("webbrowser.open(") == 4, "every link to the trade site goes that way (the others: releases, the problem report, Craft of Exile)")

# ---- closed and started again within ten minutes: the site hasn't forgotten
TR.BRAKE.at.clear(); [TR.BRAKE.sent(time.monotonic()) for _i in range(7)]; a._save_config(quiet=True); TR.BRAKE.at.clear()
b = m.App(); check(len(TR.BRAKE.at) == 7 and all(0 <= time.monotonic() - t < 60 for t in TR.BRAKE.at), TR.BRAKE.at)
cfg = json.load(open(m.CONFIG_FILE)); cfg["trade_at"] = "rubbish"; json.dump(cfg, open(m.CONFIG_FILE, "w")); TR.BRAKE.at.clear(); b = m.App(); check(TR.BRAKE.at == [], TR.BRAKE.at)
print(f"smoke_limits ok ({ok} checks)")
