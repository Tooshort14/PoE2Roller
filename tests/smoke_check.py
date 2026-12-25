# Item check tab. Run: python tests/smoke_check.py
import os
__file__ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "smoke_chaos.py")
exec(open(__file__).read().split("a=m.App()")[0])
a = m.App()
a.clog.enabled = False   # tests never write a craft log
ITEM = """Item Class: Body Armours
Rarity: Rare
Doom Shell
Warlord Cuirass
--------
Armour: 1200
--------
Requires: Level 65, 121 Str
--------
Item Level: 82
--------
{ Fractured Prefix Modifier "Prime" (Tier: 1) — Life }
+(190-199) to maximum Life
{ Suffix Modifier "of the Volcano" (Tier: 3) — Elemental, Fire, Resistance }
+(31-35)% to Fire Resistance
--------
Fractured Item
"""
res = a.check_text(ITEM, popup=False)
print("title:", a.chk_title.config.call_args_list[-1][1]["text"])
print("summary:", a.chk_sum.config.call_args_list[-1][1]["text"])
for line in a.chk_lines: print(" ", line)
bad = a.check_text("hello", popup=False)
print("not an item:", a.chk_title.config.call_args_list[-1][1]["text"])
a.check_text(ITEM.replace(' (Tier: 1)', '').replace(' (Tier: 3)', '').replace('{ Fractured Prefix Modifier "Prime" — Life }\n', '').replace('{ Suffix Modifier "of the Volcano" — Elemental, Fire, Resistance }\n', ''))
print("plain copy:", a.chk_sum.config.call_args_list[-1][1]["text"])
print("hotkey f6:", m.HOTKEYS["check"], "| tab index:", a.check_tab_index)
# a unique, as the game copies it with Advanced Mod Descriptions on (1.0)
UNI = ("Item Class: Boots\r\nRarity: Unique\r\nBushwhack\r\nLizardscale Boots\r\n--------\r\nEvasion Rating: 182 "
       "(augmented)\r\n--------\r\nItem Level: 74\r\n--------\r\n+13% to Chaos Resistance (rune)\r\n--------\r\n"
       "{ Unique Modifier — Speed }\n25(15-25)% increased Movement Speed\r\n{ Unique Modifier — Evasion }\n"
       "54(50-80)% increased Evasion Rating\r\n{ Unique Modifier — Physical }\nPhysical Damage is Pinning — "
       "Unscalable Value\r\n--------\r\nCorrupted\r\n")
a.check_text(UNI, popup=False)
t = a.chk_title.config.call_args_list[-1][1]["text"]
su = a.chk_sum.config.call_args_list[-1][1]["text"]
print("unique:", t, "|", su)
print("  lines:", a.chk_lines)
assert "Bushwhack" in t and "Unique" in t, t
assert "Advanced Mod Descriptions" not in su and "57% on average" in su and "1 of 2 at the top" in su, su
assert a.chk_lines[1:] == ["[100%] Unique: 25(15-25)% increased Movement Speed",
                           "[13%] Unique: 54(50-80)% increased Evasion Rating",
                           "[—] Unique: Physical Damage is Pinning — Unscalable Value"], a.chk_lines
print("unique check OK")

# F6/F7/craft odds copy (2026-12-21, found in the game): pressed with no gap, PoE2 missed the Alt going up and left
# the hovered item's box pinned. Each key goes down, a short hold, then up last-first; always up after an error.
import inspect as _insp
ev = []


class _Rec:
    def keyDown(self, k): ev.append(("down", k))
    def keyUp(self, k): ev.append(("up", k))


_old_pg, _old_sleep, _old_safe = m.pyautogui, m.time.sleep, m.SAFE
m.pyautogui, m.SAFE = _Rec(), False
naps = []
m.time.sleep = lambda s: (naps.append(s), ev.append(("wait", s)))
m.send_copy()
assert [e for e in ev if e[0] != "wait"] == [("down", "ctrl"), ("down", "alt"), ("down", "c"), ("up", "c"),
                                             ("up", "alt"), ("up", "ctrl")], ev
i_up = ev.index(("up", "c"))
keep_ev = list(ev); ev.clear(); m.send_copy(plain=True)
assert [e for e in ev if e[0] != "wait"] == [("down", "ctrl"), ("down", "c"), ("up", "c"), ("up", "ctrl")], ("Ctrl+C: Alt stays out of it", ev)
ev[:] = keep_ev
assert sum(e[1] for e in ev[:i_up] if e[0] == "wait") >= m.COPY_HOLD, ("a hold before the keys go up", ev)
assert any(e[0] == "wait" for e in ev[ev.index(("up", "alt")) - 1:ev.index(("up", "alt"))]), "a gap before Alt goes up"
ev.clear()


class _Boom(_Rec):
    def keyDown(self, k):
        if k == "c":
            raise OSError("no input")
        ev.append(("down", k))


m.pyautogui = _Boom()
try:
    m.send_copy()
except OSError:
    pass
assert [e for e in ev if e[0] == "up"] == [("up", "alt"), ("up", "ctrl")], ("keys go up after an error", ev)


class _Corner(_Rec):
    """The mouse in a screen corner, the emergency stop: pyautogui then raises before anything it does, also before it lets
    go of a key (failSafeCheck in 0.9.54). `at`: the key or click during which the mouse got there."""
    FAILSAFE, at, there = True, "", False

    def _do(self, what, e):
        if self.there and self.FAILSAFE:
            raise OSError("fail-safe")
        if e:
            ev.append(e)
        self.there = self.there or what == self.at

    def keyDown(self, k): self._do(k, ("down", k))
    def keyUp(self, k): self._do("", ("up", k))
    def click(self, button="left"): self._do("click", ("click", button))


for at, press in (("ctrl", m.send_copy), ("alt", m.send_copy), ("c", m.send_copy), ("ctrl", m.ctrl_click), ("click", m.ctrl_click)):
    ev.clear()
    m.pyautogui = _Corner()
    m.pyautogui.at = at
    try:
        press()
    except OSError:
        pass
    down = [k for e, k in ev if e == "down"]
    assert down and sorted(down) == sorted(k for e, k in ev if e == "up"), ("no key stays down in Windows", at, ev)
    assert m.pyautogui.FAILSAFE is True, "and the corner still stops the next thing"
ev.clear()
m.pyautogui = _Corner()
m.ctrl_click()
assert [e for e in ev if e[0] != "wait"] == [("down", "ctrl"), ("click", "left"), ("up", "ctrl")], ev
m.SAFE = True
for press in (m.send_copy, m.ctrl_click):
    try:
        press()
        raise AssertionError("Safe edition pressed keys")
    except RuntimeError:
        pass
m.pyautogui, m.time.sleep, m.SAFE = _old_pg, _old_sleep, _old_safe
src_all = _insp.getsource(m)
assert "pyautogui.hotkey(*COPY_KEYS)" not in src_all and len(__import__("re").findall(r"^\s+send_copy\(", src_all, 8)) == 3, "every copy uses send_copy"
print("copy keys OK")

# errors.log (2026-12-21): a click or a thread that raises is written down, not lost (pythonw has no console)
import tempfile as _tf, threading as _th2
m.ERROR_LOG = os.path.join(_tf.mkdtemp(), "errors.log")
try:
    raise ValueError("test boom")
except ValueError:
    a.report_callback_exception(*sys.exc_info())
t = _th2.Thread(target=lambda: 1 / 0, name="test-thread")
t.start(); t.join()
log = open(m.ERROR_LOG, encoding="utf-8").read()
assert "window" in log and "ValueError: test boom" in log and "thread test-thread" in log and "ZeroDivisionError" in log, log
with open(m.ERROR_LOG, "a", encoding="utf-8") as f:
    f.write("x" * 210_000)
m.log_error("cap", ValueError, ValueError("after cap"), None)
assert os.path.getsize(m.ERROR_LOG) < 120_000 and "after cap" in open(m.ERROR_LOG, encoding="utf-8").read(), "capped"
print("errors.log OK")

# the game has no switch for "Advanced Mod Descriptions" (1.0.1, the owner's options, 24 Dec 2026): a copy with Ctrl+Alt+C has the names, one with Ctrl+C hasn't
import os as _os
_src = open(_os.path.join(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))), "poe2_roller.py"), encoding="utf-8").read()
_said = [l.strip() for l in _src.splitlines() if "Options > UI" in l or "turn on Advanced" in l]
assert not _said, ("nobody is sent to a setting that isn't there", _said)
