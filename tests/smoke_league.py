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
LEAGUES, asked = [NOW, HC, "Standard", "Hardcore"], []
WORTH = {NOW: 1.0, HC: 3.0, "Standard": 0.5, "Hardcore": 0.7}
m.AX.fetch_leagues = lambda: list(LEAGUES)
m.DATA_DIR = tempfile.mkdtemp(); m.CONFIG_FILE = os.path.join(m.DATA_DIR, "c.json"); m.ERROR_LOG = os.path.join(m.DATA_DIR, "errors.log")
own_screen.larger_text(m.tk)
def app():
    a = m.App(); a.vars["check_updates"].set(False) if "check_updates" in a.vars else None
    a.book.fetch_prices = lambda lg: asked.append(lg) or {"chaos orb": .05, "divine orb": 1.0, "exalted orb": .005, "mirror of kalandra": 100.0 * WORTH[lg]}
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
check(not own_screen.cut_off(a.mk_league.master.master), own_screen.cut_off(a.mk_league.master.master))
saved = json.load(open(m.CONFIG_FILE, encoding="utf-8")); check((saved["league"], saved["league_manual"]) == (HC, True), "it's remembered")
a._close(); a = app(); page(); check(until(lambda: list(a.mk_league.cget("values")) == LEAGUES) and a.mk_league.get() == HC and a._league_now() == HC, ("started again, with prices from before", a.mk_league.cget("values"), a.mk_league.get()))
# the current one again: a new league is followed by itself
pick(NOW); check(until(lambda: a.book.league == NOW) and not a.vars["league_manual"].get(), (a.book.league, a.vars["league_manual"].get()))
LEAGUES.insert(0, "The Next One"); WORTH["The Next One"] = 2.0; a._mk_refresh(); check(until(lambda: a.book.league == a.mk_league.get() == "The Next One") and a.mk_league.cget("values")[0] == "The Next One", (a.book.league, a.mk_league.get()))
# no list: what he has stays
def down(): raise OSError("no route to host")
m.AX.fetch_leagues = down; pick("Standard"); check(until(lambda: a.book.league == "Standard") and a.vars["league_manual"].get(), (a.book.league, a.vars["league_manual"].get()))
check(not os.path.exists(m.ERROR_LOG), open(m.ERROR_LOG).read()[-1500:] if os.path.exists(m.ERROR_LOG) else "")
print("league ok", flush=True); os._exit(0)
