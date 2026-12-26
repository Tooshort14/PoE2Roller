"""Another program can take Ctrl+Alt+C for all of Windows: then the game never gets it, and only Ctrl+C copies an item. The app hears and presses Ctrl+C then, but until
0.23.0 its pages still asked the player for Ctrl+Alt+C. Both editions, in a real window; skipped where there is no screen. Run: python tests/smoke_copykeys.py"""
import os, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.dirname(HERE)]; sys.dont_write_bytecode = True
import own_screen
if len(sys.argv) < 2:
    screen = own_screen.before("1920x1080")
    if screen is None:
        print("skipped, no window here"); sys.exit(0)
    for edition in ("safe", "full"):
        r = subprocess.run(screen + [sys.executable, os.path.abspath(__file__), edition], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300,
                           env=dict(os.environ, PYTHONIOENCODING="utf-8", POE2ROLLER_EDITION=edition))
        print(edition, r.stdout.strip()[-1500:], r.stderr.strip()[-1500:] if r.returncode else "")
        if r.returncode: sys.exit(1)
    sys.exit(0)

def check(ok, what):
    if not ok: print("FAIL", what, flush=True); os._exit(1)
import urllib.request
def no_net(*a, **k): raise OSError("no network in the tests")
urllib.request.urlopen = no_net
import poe2_roller as m
m.AX.fetch_leagues = lambda: []
m.DATA_DIR = tempfile.mkdtemp(); m.CONFIG_FILE = os.path.join(m.DATA_DIR, "c.json"); m.ERROR_LOG = os.path.join(m.DATA_DIR, "errors.log")
taken = [False]; m.KY.copy_taken = lambda: taken[0]
a = m.App(); a._save_config = lambda *x, **k: None
def wait(ms=60): a.after(ms, a.quit); a.mainloop()
def labels(w):
    for c in w.winfo_children():
        if c.winfo_class() in ("Label", "TLabel"): yield c, str(c.cget("text"))
        yield from labels(c)
def pages():
    """{page: its texts that name keys}, each page as it is when the player goes there."""
    out = {}
    for p in a.tabs._pages:
        if not p["hidden"]:
            a.tabs.select(p["widget"]); wait(); out[p["text"]] = [t for _w, t in labels(p["widget"]) if m.COPY_NAME in t or m.PLAIN_NAME in t]
    return out
wait(300); free = pages()
check(sum(m.COPY_NAME in t for ts in free.values() for t in ts) >= (4 if m.SAFE else 1) and not any(m.PLAIN_NAME in t for ts in free.values() for t in ts), free)
taken[0] = True; got = pages()
check(not [t for ts in got.values() for t in ts if m.COPY_NAME in t], ("keys that do nothing on this PC", [(p, t) for p, ts in got.items() for t in ts if m.COPY_NAME in t]))
check({p: [t.replace(m.COPY_NAME, m.PLAIN_NAME) for t in ts] for p, ts in free.items()} == got, "nothing else changed")
def tip(text):
    lb = m.tk.Label(a, text="x"); lb.pack(); wait(); t = m.Tooltip(lb, text); t.show(event=1); wait(); said = [x for w in lb.winfo_children() for _c, x in labels(w)]; t._leave(); lb.destroy(); return " ".join(said)
check(m.PLAIN_NAME in tip(f"Copy an item ({m.COPY_NAME} in the game)") and m.COPY_NAME not in tip(f"Copy an item ({m.COPY_NAME} in the game)"), tip(f"Copy an item ({m.COPY_NAME} in the game)"))
if m.SAFE:
    check(m.PLAIN_NAME in m.GuideHelper.how_to() and m.COPY_NAME not in m.GuideHelper.how_to(), m.GuideHelper.how_to())
    a._sw_toggle(); wait(); check(m.PLAIN_NAME in a.sw_note.cget("text"), a.sw_note.cget("text")); a._sw_toggle()
taken[0] = False; check(pages() == free, "the other program is closed: as before")
check(m.COPY_NAME in tip(f"Copy an item ({m.COPY_NAME} in the game)"), "and the small texts, too")
check(not os.path.exists(m.ERROR_LOG), open(m.ERROR_LOG).read()[-1500:] if os.path.exists(m.ERROR_LOG) else "")
print("copy keys ok,", sum(map(len, free.values())), "texts", flush=True); os._exit(0)
