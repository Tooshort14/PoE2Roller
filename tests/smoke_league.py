"""A player on Hardcore or Standard: the league drop-down on the Prices page, in both editions, in a real window. Until 0.23.0 the only one was in a window
of the crafting pages, which the Safe edition doesn't have: its prices were always those of the current league. Skipped where there is no screen."""
import json, os, subprocess, sys, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.dirname(HERE)]; sys.dont_write_bytecode = True
import own_screen
if len(sys.argv) < 2:
    screen = own_screen.before("1920x1080")
    if screen is None:
        print("skipped, no window here"); sys.exit(0)
    for edition in ("safe", "full"):
        r = subprocess.run(screen + [sys.executable, os.path.abspath(__file__), edition], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300, env=dict(os.environ, PYTHONIOENCODING="utf-8", POE2ROLLER_EDITION=edition))
        print(edition, r.stdout.strip()[-1500:], r.stderr.strip()[-1500:])
        if r.returncode: sys.exit(1)
    sys.exit(0)

def check(ok, what):
    if not ok: print("FAIL", what, flush=True); os._exit(1)
import urllib.request
def no_net(*a, **k): raise OSError("no network in the tests")
urllib.request.urlopen = no_net
import poe2_roller as m
NOW, HC = "Conquerors of Wraeclast", "HC Conquerors of Wraeclast"
LEAGUES, asked, slow, silent = [NOW, HC, "Standard", "Hardcore"], [], {}, set()
WORTH = {NOW: 1.0, HC: 3.0, "Standard": 0.5, "Hardcore": 0.7}
m.AX.fetch_leagues = lambda: list(LEAGUES)
m.DATA_DIR = tempfile.mkdtemp(); m.CONFIG_FILE = os.path.join(m.DATA_DIR, "c.json"); m.ERROR_LOG = os.path.join(m.DATA_DIR, "errors.log")
own_screen.larger_text(m.tk)
def app():
    a = m.App(); a.vars["check_updates"].set(False) if "check_updates" in a.vars else None
    def prices(lg):
        asked.append(lg); time.sleep(slow.get(lg, 0))
        if lg in silent: raise OSError("no answer")
        return dict({"chaos orb": .05, "divine orb": 1.0, "exalted orb": .005, "mirror of kalandra": 100.0 * WORTH[lg]}, **{"vaal orb": .04, "omen of whittling": 2.0} if lg == NOW else {})
    a.book.fetch_prices = prices
    a.book.fetch_rates = lambda lg: (20.0 * WORTH[lg], 10.0)
    return a
def until(done, s=20):                                               # the real main loop: a thread hands its answer over with after()
    end = time.time() + s
    while time.time() < end and not done():
        a.after(50, a.quit); a.mainloop()
    return done()
page = lambda: a.tabs.select(next(i for i, p in enumerate(a.tabs._pages) if p["text"] == "Prices"))
def pick(name): a.mk_league.set(name); a.mk_league.event_generate("<<ComboboxSelected>>")

a = app(); page()
check(until(lambda: a.book.prices and list(a.mk_league.cget("values")) == LEAGUES), ("the leagues are there when the page is open", a.mk_league.cget("values"), a.book.league))
check(until(lambda: a.mk_league.get() == NOW, 3) and asked == [NOW] and not a.vars["league_manual"].get() and str(a.mk_league.cget("state")) == "readonly", (asked, a.mk_league.get()))
own_screen.shot(a, f"league_{sys.argv[1]}")
pick(HC); check(until(lambda: a.book.league == HC and HC in a.mk_age.cget("text")), (asked, a.mk_age.cget("text")))
check(until(lambda: a.vars["prices_league"].get() == HC, 3) and a.vars["league_manual"].get() and a._league_now() == HC and asked[-1] == HC and a._rates() == (60.0, 10.0) and a.vars["prices_league"].get() == HC and not a._price_note(), ("everything goes by it", a._rates(), a.vars["prices_league"].get(), a._price_note()))
check("1 Divine = 60.0 Chaos" in a.mk_rates.cget("text"), a.mk_rates.cget("text"))
check(own_screen.until(a, lambda: not own_screen.cut_off(a.mk_league.master.master), 5), own_screen.cut_off(a.mk_league.master.master))
saved = json.load(open(m.CONFIG_FILE, encoding="utf-8")); check((saved["league"], saved["league_manual"]) == (HC, True), "it's remembered")
a._close(); a = app(); page(); check(until(lambda: list(a.mk_league.cget("values")) == LEAGUES) and a.mk_league.get() == HC and a._league_now() == HC, ("started again, with prices from before", a.mk_league.cget("values"), a.mk_league.get()))
# the current one again: a new league is followed by itself
pick(NOW); check(until(lambda: a.book.league == NOW) and not a.vars["league_manual"].get(), (a.book.league, a.vars["league_manual"].get()))
LEAGUES.insert(0, "The Next One"); WORTH["The Next One"] = 2.0; a._mk_refresh(); check(until(lambda: a.book.league == a.mk_league.get() == "The Next One") and a.mk_league.cget("values")[0] == "The Next One", (a.book.league, a.mk_league.get()))
# one league's prices never stand beside the name of another (the number check of 25 Dec 2026). An orb that isn't traded there is unknown, a rate typed for the league before is gone
LEAGUES.pop(0); a._mk_refresh(); check(until(lambda: a.book.league == NOW and a._g_price("Vaal Orb") == .04), (a.book.league, a._g_price("Vaal Orb")))
a.vars["chaos_per_div"].set("25"); a._rate_typed("chaos_per_div"); a._mk_show({"kind": "exchange", "name": "Omen of Whittling", "each_div": 2.0, "total_div": 2.0, "stack": 1, "league": NOW})
a.vars["pb_prices"].set(json.dumps({"k": {"sig": "s", "craft": 3.0, "buy": 5.0, "sellers": 9, "league": NOW}})); a._pb_key, a._pb_targets, a._pb_sig = lambda it: "k", lambda it: {}, lambda plan: "s"
check((a._pb_price_of(None) or {}).get("buy") == 5.0, "My build: its price in this league"); shown = a.mk_name.cget("text")
if not m.SAFE:
    a.nw_items = [{"text": "Item Class: Stackable Currency\nRarity: Currency\nMirror of Kalandra\n--------\nStack Size: 1/20\n"}]; a._nw_refresh(); check("100" in a.nw_total.cget("text"), a.nw_total.cget("text"))
pick(HC); check(until(lambda: a.vars["prices_league"].get() == HC), "the other league"); until(lambda: False, .4)
check(a._g_price("Vaal Orb") is None and a._g_price("Omen of Whittling") is None and "vaal orb" not in json.load(open(m.CONFIG_FILE, encoding="utf-8"))["orb_prices"], ("not traded there: unknown", a._g_prices()))
check(a._rates() == (60.0, 10.0) and "60.0 Chaos" in a.mk_rates.cget("text"), ("the rate he typed was for the other league", a._rates(), a.mk_rates.cget("text")))
check("Whittling" in shown and "Whittling" not in a.mk_name.cget("text") + a.mk_price.cget("text"), ("the last price check was in the other league", a.mk_name.cget("text")))
check(a._pb_price_of(None) is None, ("My build: that price isn't this league's", a._pb_price_of(None)))
if not m.SAFE: check("300" in a.nw_total.cget("text"), ("Net worth goes by it at once", a.nw_total.cget("text")))
# poe.ninja doesn't answer: he stays where he was, with its prices, and the page says so
silent.add("Standard"); pick("Standard"); check(until(lambda: "Standard" in a.mk_age.cget("text") and "Fetching" not in a.mk_age.cget("text")), a.mk_age.cget("text"))
check((a.mk_league.get(), a.vars["league"].get(), a.book.league, a.vars["prices_league"].get(), a._league_now()) == (HC,) * 5 and a._rates() == (60.0, 10.0) and HC in a.mk_age.cget("text"), ("still there", a.mk_league.get(), a.vars["league"].get(), a.mk_age.cget("text")))
check(json.load(open(m.CONFIG_FILE, encoding="utf-8"))["league"] == HC, "and in the settings"); silent.clear()
own_screen.shot(a, f"league_down_{sys.argv[1]}"); check(own_screen.until(a, lambda: not own_screen.cut_off(a.mk_league.master.master), 5), own_screen.cut_off(a.mk_league.master.master))
# two clicks, and the answer to the first comes last; an older question for the league he left comes even later
slow.update({"Standard": 1.2, HC: 1.6}); a._mk_refresh(); until(lambda: asked[-1] == HC, 3); pick("Standard"); until(lambda: asked[-1] == "Standard", 3); pick("Hardcore"); check(until(lambda: a.book.league == "Hardcore"), a.book.league)
until(lambda: False, 2.2); check((a.mk_league.get(), a.vars["league"].get(), a.book.league, a.vars["prices_league"].get()) == ("Hardcore",) * 4 and a._rates() == (14.0, 10.0), ("the last click counts", a.vars["league"].get(), a.book.league, a._rates())); slow.clear()
# a search or a plan that was asked for in the league before is dropped when it comes in
a.up_found[("Belt", "rare")] = {"at": HC, "rows": []}; a.up_buy_plan = {"at": HC, "rows": (), "priced": time.time(), "other": ""}; a._up_show_slot = a._up_buy_show = lambda *x: None; a._up_still_true(); check(("Belt", "rare") not in a.up_found and a.up_buy_plan is None, "what was found there")
# the crafting pages' own window has a list, too: the same way there
if not m.SAFE:
    a.set_targets("Bows", [m.AX.Target(a.affixes.family("Bows", "Prefix", "LocalPhysicalDamagePercent"), ("T1",))], "Fanatic Bow"); w = m.StatPicker(a, "chaos"); until(lambda: False, .3); w._fetch_prices(); check(until(lambda: list(w.league_box.cget("values")) == LEAGUES), w.league_box.cget("values"))
    w.league_box.set(HC); w.league_box.event_generate("<<ComboboxSelected>>"); check(until(lambda: a.vars["prices_league"].get() == HC and a.book.league == HC) and a.vars["league"].get() == a.mk_league.get() == HC and a._rates() == (60.0, 10.0), (a.vars["league"].get(), a._rates()))
    silent.add("Standard"); w.league_box.set("Standard"); w.league_box.event_generate("<<ComboboxSelected>>"); check(until(lambda: w.league_box.get() == HC and "Standard" in w.price_note.cget("text")), (w.league_box.get(), w.price_note.cget("text"))); silent.clear(); w.destroy()
# no list: what he has stays, also when he clicks the only entry there is
def down(): raise OSError("no route to host")
page(); pick("Standard"); check(until(lambda: a.book.league == "Standard"), a.book.league); a._close(); m.AX.fetch_leagues = down; a = app(); page(); until(lambda: False, .5)
check(a.mk_league.get() == "Standard" and a.vars["league_manual"].get(), "started without the internet"); pick("Standard"); until(lambda: False, .5); check(a.vars["league_manual"].get() and a._league_now() == "Standard", "clicked the only entry")
m.AX.fetch_leagues = lambda: list(LEAGUES); a._mk_refresh(); until(lambda: list(a.mk_league.cget("values")) == LEAGUES); until(lambda: False, .5); check((a.book.league, a.vars["league"].get()) == ("Standard", "Standard"), ("the internet is back", a.book.league))
wrong_ = [x for x in (open(m.ERROR_LOG, encoding="utf-8").read().split("--- ")[1:] if os.path.exists(m.ERROR_LOG) else []) if "main thread is not in main loop" not in x]          # that one: this test looks at the window only now and then
check(not wrong_, wrong_ and wrong_[-1][-1500:])
print("league ok", flush=True); os._exit(0)
