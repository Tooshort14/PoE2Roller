"""The Full edition's "Read items" (Forgemaster's Bench) with a real mouse, real keys and the real clipboard, on Windows. The game is a stand-in: a second program
whose window has the game's name and copies the "item" under the mouse. Only where WINDOW_TESTS is set (GitHub's machines, .github/workflows/windows-test.yml):
it takes over the mouse and keyboard."""
import ctypes, json, os, subprocess, sys, tempfile, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tests")); sys.dont_write_bytecode = True
import own_screen
if sys.platform != "win32" or own_screen.before("1300x1000") is None:
    print("only on a Windows machine where nobody sits"); sys.exit(0)
os.environ["POE2ROLLER_EDITION"] = "full"

GAME = r'''
import json, sys, tkinter as tk
import ctypes; ctypes.windll.shcore.SetProcessDpiAwareness(2)
import pyperclip
r = tk.Tk(); r.title("Path of Exile 2"); r.geometry("800x420+20+20"); r.configure(bg="#111")
items, how = {}, {}
def told(line):                                             # one line from the test: what lies in the cells, and how the game behaves
    global items, how
    items, how = json.loads(line)
def key(e):
    if e.keycode != 67 or not e.state & 4: return           # C, with Ctrl
    alt = bool(e.state & 0x20000)
    x, y = r.winfo_pointerxy()
    cell = f"{(y - r.winfo_rooty() - 40) // 50},{(x - r.winfo_rootx() - 40) // 50}"
    print("key", "alt" if alt else "plain", cell, flush=True)
    if cell in items and not (alt and how.get("taken")): r.after(how.get("slow", 0), lambda: pyperclip.copy(items[cell]))
r.bind("<KeyPress>", key)                                    # not bind_all: Tk has one of its own there for everything with Alt
import threading, queue
q = queue.Queue(); threading.Thread(target=lambda: [q.put(l) for l in sys.stdin], daemon=True).start()
def look():
    while not q.empty(): told(q.get())
    r.after(20, look)
look(); r.update()
print(r.winfo_rootx(), r.winfo_rooty(), flush=True)
r.mainloop()
'''
game = subprocess.Popen([sys.executable, "-c", GAME], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, cwd=ROOT)
X, Y = map(int, game.stdout.readline().split())
u = ctypes.windll.user32


def front():
    buf = ctypes.create_unicode_buffer(200); u.GetWindowTextW(u.GetForegroundWindow(), buf, 200); return buf.value


def check(ok, what):
    if not ok:
        print("FAILED:", what, "| in front:", front(), flush=True); game.kill(); print("what the game got:", game.stdout.read()[-1500:], flush=True); os._exit(1)


import poe2_roller as m
check(not m.INPUT_ERROR and not m.SAFE, m.INPUT_ERROR)
m.DATA_DIR = tempfile.mkdtemp(); m.CONFIG_FILE = os.path.join(m.DATA_DIR, "c.json"); m.ERROR_LOG = os.path.join(m.DATA_DIR, "errors.log")
a = m.App(); a._save_config = lambda **k: None
own_screen.size(a, 1240, 940); a.geometry("+500+60"); a.update()       # it covers a part of the game, as on one screen
until = lambda done, s=60: own_screen.until(a, done, s)
every = lambda w: [w] + [x for c in w.winfo_children() for x in every(c)]
a.tabs.select(next(i for i, p in enumerate(a.tabs._pages) if p["text"] == "Forgemaster's Bench")); until(lambda: False, 1)
at = lambda r, c: (X + 40 + 50 * c + 25, Y + 40 + 50 * r + 25)
spots = dict(inventory_x1=at(0, 0)[0], inventory_y1=at(0, 0)[1], inventory_x2=at(4, 11)[0], inventory_y2=at(4, 11)[1], bn_slot1_x=X + 60, bn_slot1_y=Y + 350,
             bn_slot3_x=X + 160, bn_slot3_y=Y + 350, bn_btn_x=X + 110, bn_btn_y=Y + 400, bn_out_x=X + 110, bn_out_y=Y + 320, start_delay=1)
for k, v in spots.items():
    a.vars[k].set(v)
read = next(w for w in every(a) if w.winfo_class() == "TButton" and str(w.cget("text")) == "Read items")
tablet = lambda n: (f"Item Class: Tablet\nRarity: Magic\nChallenger's Breach Tablet\n--------\nItem Level: {60 + n}\n--------\n{{ Implicit Modifier }}\nAdds Breach to a Map\n{n} uses remaining\n"
                    f"--------\n{{ Prefix Modifier \"Challenger's\" (Tier: 1) }}\n12(10-15)% increased Things\n--------\nCan be used").replace("\n", "\r\n")
ITEMS = {(0, 0): tablet(2), (1, 0): tablet(3), (3, 2): tablet(4), (4, 11): tablet(5)}
said = lambda: (a.views["bn"]["status_lbl"].cget("text"), a.views["bn"]["detail_lbl"].cget("text"))


def click(w):
    """A real click on something of the app, which is on top then, whatever lay over it."""
    a.attributes("-topmost", True); a.update(); a.attributes("-topmost", False); a.update(); time.sleep(0.2)
    m.pyautogui.click(w.winfo_rootx() + w.winfo_width() // 2, w.winfo_rooty() + w.winfo_height() // 2)


def scan(cells, **how):
    """Presses Read items with a real click, then only waits, as the player did."""
    game.stdin.write(json.dumps([{f"{r},{c}": t for (r, c), t in ITEMS.items()}, how]) + "\n"); game.stdin.flush(); time.sleep(0.3)
    a._plain_copy = None; a._told_plain = False
    a.bn_cells["inventory"] = set(cells); a._bn_reset(); a.update()
    click(read); check(until(lambda: a._running(), 15), ("the run starts", said())); began = front(); t = time.time()
    check(until(lambda: not a._running() and said()[0] not in ("READING", "STARTING"), 90), said())
    print(how, "cells", len(cells), "in front:", began, "|", round(time.time() - t, 1), "s |", said(), "| Ctrl+C:", a._plain_copy, flush=True)
    return {t.cell: t.text for t in a.bn_things}


want = {c: t.replace("\r\n", "\n") for c, t in ITEMS.items()}
some, all_ = sorted(ITEMS) + [(2, 5), (4, 4)], [(r, c) for r in range(5) for c in range(12)]
clean = lambda got: {c: t.replace("\r\n", "\n") for c, t in got.items()}
for how in ({}, {"taken": True}, {"slow": 250}, {"slow": 380}):
    got = scan(some, **how)
    check(clean(got) == want, (how, sorted(got), said()))
    check(bool(a._plain_copy) == bool(how.get("taken")), (how, a._plain_copy))
check(clean(scan(all_, taken=True)) == want, "the whole inventory marked")
hwnd = u.FindWindowW(None, "Path of Exile 2")
u.ShowWindow(hwnd, 6); time.sleep(1); check(u.IsIconic(hwnd), "minimised"); check(clean(scan(some)) == want, ("a minimised game comes back", said()))
# a folder with the game's name is open, too: the game is meant
folder = os.path.join(tempfile.mkdtemp(), "Path of Exile 2"); os.makedirs(folder); os.startfile(folder)
kind = lambda h: (lambda b: (u.GetClassNameW(h, b, 64), b.value)[1])(ctypes.create_unicode_buffer(64))
until(lambda: kind(u.GetForegroundWindow()) == "CabinetWClass", 15); print("the folder's window:", front(), kind(u.GetForegroundWindow()), "| the game in front?", m.VO.game_in_front(), flush=True)
check(kind(u.GetForegroundWindow()) != "CabinetWClass" or not m.VO.game_in_front(), "a folder isn't the game"); check(clean(scan(some)) == want, ("with that folder open", said()))
u.ShowWindow(hwnd, 3); time.sleep(1); click(a.views["bn"]["status_lbl"]); until(lambda: False, 0.5); print("before:", front(), flush=True); a._game_first(); time.sleep(0.5)
check(u.IsZoomed(hwnd) and front() == "Path of Exile 2", ("a maximised game stays as large", u.IsZoomed(hwnd), front()))
check(not os.path.exists(m.ERROR_LOG), open(m.ERROR_LOG).read()[-900:] if os.path.exists(m.ERROR_LOG) else "")
print("bench ok", flush=True); game.kill(); os._exit(0)
