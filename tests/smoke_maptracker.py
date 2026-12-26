# The map tracker in the app: the last map is written when the app closes, the clock stops with the game, and "Follow the game's log" switched off
# really stops the reading. Run: python tests/smoke_maptracker.py
import os, sys, tempfile, time
__file__ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "smoke_chaos.py")
exec(open(__file__, encoding="utf-8").read().split("a=m.App()")[0])
import poe2_clientlog as LG
ok = 0
def check(c, msg):
    global ok
    if not c:
        print("FAIL", msg); os._exit(1)
    ok += 1
def until(what, msg, secs=6):
    end = time.time() + secs
    while not what():
        if time.time() > end:
            check(False, msg)
        time.sleep(0.02)
folder = tempfile.mkdtemp(); m.DATA_DIR = folder; m.CONFIG_FILE = os.path.join(folder, "config.json")
LOG = os.path.join(folder, "Client.txt"); open(LOG, "w").close()
def line(text):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write("2026/12/26 10:50:28 1 2caa05ff [DEBUG Client 1] " + text + "\n")
area = lambda code, seed, level=79: f'Generating level {level} area "{code}" with seed {seed}'
a = m.App(); a.destroy = lambda *x: None
if m.IS_WIN and not m.game_windows():                    # for real, where Windows is: a window with the game's name (a real one, not this test's stand-ins)
    import subprocess
    p = subprocess.Popen([sys.executable, "-c", "import tkinter as tk, sys; r = tk.Tk(); r.title('Path of Exile 2'); r.after(60000, r.destroy); r.mainloop()"], stdin=subprocess.DEVNULL)
    until(m.game_windows, "the game's window is seen", 30); check(m.game_open(), "the game is open"); p.kill(); p.wait(); until(lambda: not m.game_open(), "and it's gone", 10)
game = {"open": True}; m.game_open = lambda: game["open"]
a.vars["client_log"].set(LOG); a.vars["log_watch"].set(True)
def read():
    a._poll(); return a.maps
a._log_start(); until(lambda: read() and a.__dict__.get("log_path") == LOG, "the log is found"); reader = a._log_thread; time.sleep(0.3)

# ---------------------------------------------------------------- the game is closed in the middle of a map: the log doesn't say it, its window is gone
line(area("MapWillow", 7)); until(lambda: read().inside, "the map starts"); time.sleep(1.8)
game["open"] = False; until(lambda: not read().inside, "the game is closed: the clock stops"); secs = a.maps.current_secs(); time.sleep(0.3); check(a.maps.current_secs() == secs and 0.7 < secs < 6, secs)
game["open"] = True; line(area("MapWillow", 7)); until(lambda: read().inside, "back in the map"); check(a.maps.cur["entries"] == 2, a.maps.cur)

# ---------------------------------------------------------------- switched off: nothing is read any more, and the clock stops. Until 0.23.0 the page said "Switched off" and the app read on
a.vars["log_watch"].set(False); a._log_start(); check(not a.maps.inside and a.maps.cur, "switched off: the clock stops")
reader.join(4); check(not reader.is_alive() and a._log_thread is None, "the reading ends")
line(area("MapCrypt", 8)); time.sleep(1); check(read().cur["area"] == "MapWillow", "nothing is read while it's off")
a.vars["log_watch"].set(True); a._log_start(); again = a._log_thread; check(again is not None and again is not reader, "on again"); until(lambda: read() and again.is_alive(), "it reads"); time.sleep(0.4)
line(area("MapSump", 9)); until(lambda: read().cur["area"] == "MapSump", "a new map")
a._log_start(); check(a._log_thread is again, "one reader, not two")
other = os.path.join(folder, "Other.txt"); open(other, "w").close(); a.vars["client_log"].set(other); a._log_start(again=True)
until(lambda: read() and a.log_path == other, "another file was chosen"); again.join(4); check(not again.is_alive() and a._log_thread.is_alive(), "the old one isn't read any more")

# the times in the list: 410 seconds are 6:50, not 6:49
a.mp_tree = mock.MagicMock(); real, LG.history = LG.history, lambda *x: [{"area": "MapWillow", "minutes": str(round(s / 60, 2))} for s in range(0, 7300)]; a._mp_fill_history()
got = [c.kwargs["values"][3] for c in a.mp_tree.insert.call_args_list][::-1]; LG.history = real
check(got == [f"{s // 60}:{s % 60:02d}" for s in range(0, 7300)], [(s, g) for s, g in enumerate(got) if g != f"{s // 60}:{s % 60:02d}"][:5])

# ---------------------------------------------------------------- closing the app writes the map you are in
a._close(); got = [(r["area"], r["entries"]) for r in LG.history(folder)]; check(got == [("MapWillow", "2"), ("MapSump", "1")], got)
until(lambda: a._log_thread is None or not a._log_thread.is_alive(), "closing ends the reading")
a._close(); check(len(LG.history(folder)) == 2, "once")
print(f"{ok} checks passed")
