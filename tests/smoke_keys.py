# The game's own key settings (poe2_keys.py): which of the player's keys the app's copy keys set off. A skill or the dodge on Shift or
# Shift + Control closes the stash when the app holds Shift, one on Ctrl with every copy (tried in the game, 1.0.1, 23 Dec 2026).
# The lines below are the owner's own file, shortened. Run: python tests/smoke_keys.py
import os, re, sys, tempfile, time
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, ROOT)
import poe2_keys as KY
ok = 0
def check(c, msg):
    global ok
    if not c:
        print("FAIL", msg); raise SystemExit(1)
    ok += 1

MINE = """[GENERAL]
language=en
user_input_mode=wasd
last_selected_KBM_input_mode=wasd
[ACTION_KEYS]
use_dodge_roll=32
use_bound_skill4=81
use_bound_skill9=81 2
attack_in_place=16
open_character_panel=67
toggle_skill_bar=17
show_advanced_item_descriptions=18
compare_item_descriptions=16
use_gamepad_bound_skill1=0
pin_popups=18
[WASD_ACTION_KEYS]
move_up=87
use_flask_in_slot1=49
use_temporary_skill1=54
use_dodge_roll=32
use_bound_skill1=1
use_bound_skill4=16
use_bound_skill7=0
use_bound_skill9=81 2
attack_in_place=0
weapon_swap=88
highlight=18
highlight_toggle=90
chat=13
open_character_panel=67
close_panels=32
toggle_skill_bar=17
show_advanced_item_descriptions=18
compare_item_descriptions=16
use_portal_scroll=84
pin_popups=18
"""
def new(**k):
    """The file with other keys in the list for WASD."""
    head, tail = MINE.split("[WASD_ACTION_KEYS]")
    for name, key in k.items():
        tail, n = re.subn(rf"(?m)^{name}=.*$", f"{name}={key}", tail)
        if not n:
            tail += f"{name}={key}\n"
    return head + "[WASD_ACTION_KEYS]" + tail

# ---- Shift is held, then Ctrl+Alt+C
check(KY.in_the_way(True, MINE) == [("Use Bound Skill 4", "Shift")], KY.in_the_way(True, MINE))
free = dict(use_bound_skill4=81)
check(KY.in_the_way(True, new(**free)) == [], "the game's own defaults: nothing on Shift that closes a stash")
check(KY.in_the_way(True, new(**free, attack_in_place=16)) == [], "Attack in Place and the comparison don't")
for keys, want in (
        (dict(use_bound_skill7="17 1"), [("Use Bound Skill 7", "Shift + Control")]),         # tried in the game: the stash closes
        (dict(use_dodge_roll=16), [("Dodge/Sprint", "Shift")]),                               # this one, too
        (dict(use_dodge_roll_no_sprint=16), [("Dodge Only", "Shift")]),
        (dict(use_temporary_skill1="17 1"), [("Use Temp Bound Skill 1", "Shift + Control")]),
        (dict(open_character_panel="17 1"), [("Character Screen", "Shift + Control")]),
        (dict(close_panels="17 1", use_dodge_roll=16), [("Dodge/Sprint", "Shift"), ("Close All User Interface", "Shift + Control")]),
        (dict(use_portal_scroll=16, chat="17 1"), [("Chat", "Shift + Control"), ("Create a Portal", "Shift")]),
        (dict(open_something_new=16), [("open something new", "Shift")]),                     # a later patch
        # none of these happens while Shift is down and the item is copied (the first four were tried)
        (dict(use_bound_skill7="67 1"), []), (dict(use_bound_skill7=67), []), (dict(open_character_panel="67 1"), []),
        (dict(use_dodge_roll="18 1"), []), (dict(use_dodge_roll=18), []), (dict(use_dodge_roll=17), []),
        (dict(use_bound_skill7="16 2"), []), (dict(use_bound_skill7="81 1"), []),
        (dict(weapon_swap="17 1", highlight="18 1", toggle_skill_bar=16, pin_popups=16), []),
        (dict(use_gamepad_bound_skill1=16), [])):
    got = KY.in_the_way(True, new(**{**free, **keys}))
    check(got == want, (keys, got, want))

# ---- a copy without Shift: Ctrl, then Alt, then C
check(KY.in_the_way(False, MINE) == [], "the defaults for Ctrl and Alt are harmless, and a skill on Shift isn't used")
for keys, want in ((dict(use_dodge_roll=17), [("Dodge/Sprint", "Control")]), (dict(use_bound_skill7=17), [("Use Bound Skill 7", "Control")]),
                   (dict(use_dodge_roll=18), []), (dict(use_dodge_roll="17 1"), []), (dict(use_bound_skill7="67 2"), [])):
    check(KY.in_the_way(False, new(**keys)) == want, (keys, KY.in_the_way(False, new(**keys))))

# ---- the list that is in use: WASD or walking with the mouse
mouse = MINE.replace("_mode=wasd", "_mode=mouse")
check(KY.in_the_way(True, mouse) == [], "a key for WASD doesn't count for a player who walks with the mouse")
check(KY.in_the_way(True, mouse.replace("use_dodge_roll=32", "use_dodge_roll=16", 1)) == [("Dodge/Sprint", "Shift")], "his own list does")
pad = MINE.replace("user_input_mode=wasd", "user_input_mode=gamepad")
check(KY.in_the_way(True, pad) == [("Use Bound Skill 4", "Shift")], "a controller is plugged in: the keyboard list used last")
old = re.sub(r"(?m)^.*_mode=wasd\n", "", MINE)
check(KY.in_the_way(True, old) == [("Use Bound Skill 4", "Shift")], "the file doesn't say: both lists")

# ---- words for the player
check(KY.words([("Dodge/Sprint", "Shift")]) == "Dodge/Sprint is on Shift", KY.words([("Dodge/Sprint", "Shift")]))
check(KY.words([("Dodge/Sprint", "Shift"), ("Chat", "Shift + Control")]) == "Dodge/Sprint is on Shift and Chat is on Shift + Control", "two")
check(KY.words([("A", "Shift"), ("B", "Shift"), ("C", "Shift")]) == "A is on Shift, B is on Shift and C is on Shift", "three")
check(KY.words([]) == "", "none")

# ---- any file at all: never an error, and nothing is claimed
for junk in ("", "[", "[]", "=", "[WASD_ACTION_KEYS]", "[WASD_ACTION_KEYS]\nuse_dodge_roll", "[WASD_ACTION_KEYS]\nuse_dodge_roll=\n",
             "[WASD_ACTION_KEYS]\nuse_dodge_roll=x y z\nuse_bound_skill1=16x\nuse_bound_skill2=1 6\n", "\x00\xff" * 50, "use_dodge_roll=16"):
    for shift in (True, False):
        check(KY.in_the_way(shift, junk) == [], (junk[:40], shift))

# ---- the file itself: found where the game keeps it, the newest one when there are two, any line ends, and only read
with tempfile.TemporaryDirectory() as d:
    real, KY.folders = KY.folders, lambda: [os.path.join(d, "a"), os.path.join(d, "b"), os.path.join(d, "none")]
    try:
        check(KY.settings_file() == "" and KY.in_the_way(True) == [], "no game on this PC")
        for n, sub in enumerate("ab"):
            os.makedirs(os.path.join(d, sub))
            p = os.path.join(d, sub, KY.FILE)
            open(p, "wb").write(b"\xef\xbb\xbf" + new(**free, **({"use_dodge_roll": 16} if n else {})).replace("\n", "\r\n").encode())
            os.utime(p, (time.time() - 100 * (2 - n),) * 2)
        check(KY.settings_file().endswith(os.path.join("b", KY.FILE)) and KY.in_the_way(True) == [("Dodge/Sprint", "Shift")], "the newest")
        os.utime(os.path.join(d, "a", KY.FILE))
        before = open(KY.settings_file(), "rb").read(), os.path.getmtime(KY.settings_file())
        check(KY.settings_file().endswith(os.path.join("a", KY.FILE)) and KY.in_the_way(True) == [], "now the other one is")
        check(before == (open(KY.settings_file(), "rb").read(), os.path.getmtime(KY.settings_file())), "only read")
        os.remove(os.path.join(d, "a", KY.FILE)); os.makedirs(os.path.join(d, "a", KY.FILE))
        check(KY.in_the_way(True) == [("Dodge/Sprint", "Shift")], "a folder with that name is no settings file")
    finally:
        KY.folders = real
check(all(isinstance(f, str) and "Path of Exile 2" in f for f in KY.folders()) and len(KY.folders()) >= 2, KY.folders())
# ---- a keyboard without Latin letters (Russian, Greek, Hebrew...): Windows finds no key for "c" then, and pyautogui pressed Alt, Ctrl and Shift
# instead of C (a player's report, 24 Dec 2026: "the program just presses Alt"). The key is there all the same, it only prints another letter
for gone in (-1, 0xFFFF):                         # how Windows' "no such key" can come back
    m = {"c": gone, "v": gone, "a": gone, "f": gone, "z": gone, "1": 0x31, "/": gone, "ctrl": 0x11, "enter": 0x0D, "é": gone, "home": None}
    check(KY.fill_keys(m) == ["a", "c", "f", "v", "z"], m)
    check((m["c"], m["v"], m["a"], m["f"], m["z"]) == (0x43, 0x56, 0x41, 0x46, 0x5A), m)
    check((m["1"], m["/"], m["ctrl"], m["enter"], m["é"], m["home"]) == (0x31, gone, 0x11, 0x0D, gone, None), ("the rest stays", m))
m = {"c": 0x43, "i": 0xDE, "a": 0x51}             # a keyboard that has the letter, wherever it is: Windows knows best
check(KY.fill_keys(m) == [] and m == {"c": 0x43, "i": 0xDE, "a": 0x51}, m)
check(KY.fill_keys(None) == [] and KY.fill_keys({}) == [], "no list")

src = open(os.path.join(ROOT, "poe2_keys.py"), encoding="utf-8").read()
check(not re.search(r"\bopen\([^)]*[\"'][wax+]", src) and "write" not in src.split('"""', 2)[2], "nothing in there can change the game's file")
# has another program taken Ctrl+Alt+C for all of Windows? Asked for real where the tests run on Windows (the release build): this test takes it itself
check(KY.copy_taken() in (False, sys.platform.startswith("win")), "nobody can have it elsewhere")
if KY.copy_taken():
    print("(Another program on this PC has Ctrl+Alt+C: that part was left out.)")
elif sys.platform.startswith("win"):
    import ctypes, threading
    for mods in (3, 7):                                                    # with Ctrl and Alt, and with Shift too
        have, let = threading.Event(), threading.Event()
        def other():
            u = ctypes.windll.user32; got.append(u.RegisterHotKey(None, 77, mods, 0x43)); have.set(); let.wait(20); u.UnregisterHotKey(None, 77)
        got = []; t = threading.Thread(target=other); t.start(); have.wait(20)
        check(got[0] and KY.copy_taken() is True and KY.copy_taken() is True, ("another program has it", mods, got))
        let.set(); t.join(20); check(KY.copy_taken() is False, "free again, and the question itself keeps nothing")
print(ok, "checks passed")
