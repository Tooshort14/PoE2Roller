"""
Rolls of Exile (formerly PoE2 Roller) - crafting helper for Path of Exile 2.

Tabs: Chaos spam (use Chaos Orbs on one item until it has the T1/T2 stats you picked), Settings.
Look: claude/ui-style.md. Mod data and matching: poe2_affixes.py.
"""
import sys

if "--pob-engine" in sys.argv[1:] and __name__ == "__main__":     # the packed app starts itself once more for the damage check: only the engine, no window
    import poe2_engine
    poe2_engine.serve()
    sys.exit()

import json
import os
import math
import queue
import re
import subprocess
import sys
import tempfile
import threading
import time
import tkinter as tk
from collections import Counter
from tkinter import ttk

import poe2_affixes as AX
import poe2_tools as TL
import poe2_guide as GD
import poe2_update as UP
import poe2_trade as TR
import poe2_alerts as AL
import poe2_craftlog as CL
import poe2_market as MK
import poe2_clientlog as LG
import poe2_calib as CB
import poe2_filter as FL
import poe2_build as BD
import poe2_lang as LN
import poe2_prices as PR
import poe2_shop as SH
import poe2_overlay as OV
import poe2_luck as LK
import poe2_vaal as VA
import poe2_pobcraft as PC
import poe2_appraise as AP
import poe2_regex as RX
import poe2_fast as FM
import poe2_bench as BN
import poe2_voice as VO
import poe2_trust as TU
import poe2_keys as KY
import poe2_desktop as DK
import poe2_ears as EA
import poe2_engine as EN

# Game input. Missing libraries leave the window usable and say what to do.
INPUT_ERROR = None
from poe2_edition import EDITION
SAFE = EDITION == "safe"
# Pages that click or type in the game. The Safe edition builds them (other pages share their settings) but
# never shows them, and every function that sends input refuses to run (see App._no_input).
AUTO_PAGES = ("Chaos spam", "Transmute & Augment", "Waystone roller", "Forgemaster's Bench", "Stash scanner")
# Pages the Safe edition also hides: Net worth only gets items from the Stash scanner, and the Custom route is the
# older second planner (its Run in game card is Full-only anyway). Built, never listed.
SAFE_HIDDEN = tuple(p for p in AUTO_PAGES if p != "Stash scanner") + ("Custom route", "Net worth")      # it has the Stash sweep instead

try:
    if sys.platform == "win32":
        import ctypes
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)   # screen positions in real pixels
        except Exception:
            try:
                ctypes.windll.user32.SetProcessDPIAware()
            except Exception:
                pass
    if SAFE:
        pyautogui = None         # the Safe edition never loads the library that presses keys and clicks
    else:
        import pyautogui
        pyautogui.FAILSAFE = True    # mouse into a screen corner aborts
        pyautogui.PAUSE = 0
        if sys.platform == "win32":
            KY.fill_keys(getattr(getattr(pyautogui, "platformModule", None), "keyboardMapping", None))    # a keyboard without Latin letters
    import pyperclip
    DK.use_clipboard(pyperclip)
    from pynput import keyboard  # only its Listener is used: it hears the player's own key presses
except Exception as _e:          # pragma: no cover - depends on the PC
    INPUT_ERROR = (f"Missing library ({_e}). Start the program with {DK.words()['start']}, which installs "
                   "pyautogui, pyperclip and pynput.")
    pyautogui = pyperclip = keyboard = None

APP_NAME = "Rolls of Exile Safe" if SAFE else "Rolls of Exile"
TAGLINE = "Your crafting buddy for PoE2."
FORMERLY = "Formerly PoE2 Roller"           # shown for a few releases after the rename (2026-12-20)
APP_VERSION = "0.22.0"
IS_MAC = sys.platform == "darwin"
IS_WIN = sys.platform.startswith("win")
COPY_KEYS = ("command", "alt", "c") if IS_MAC else ("ctrl", "alt", "c")   # PoE2's advanced item copy
PLAIN_KEYS = ("command", "c") if IS_MAC else ("ctrl", "c")                # gives the same text (1.0.1): for when another program has the other one
COPY_NAME = "Cmd+Option+C" if IS_MAC else "Ctrl+Alt+C"
# How long the copy keys stay down. Pressed and let go with no gap, PoE2 misses the Alt going up and keeps the
# hovered item's box pinned on screen until Alt is pressed again (seen in the game 2026-12-21; Exiled Exchange 2
# issue #124 found the same and fixed it with a short hold).
COPY_HOLD = 0.05


TAP = 0.1                     # seconds Shift stays down to make the game drop an orb
GONE = ("check the game before going on. If it hangs on your mouse, the game missed a click: try larger waits in Settings. "
        "The last orb isn't counted.")
# The waits a player can set (Settings > Clicking and reading), and the numbers each box takes.
WAITS = {"aim_ms": (10, 1000), "action_ms": (10, 5000), "action_max": (10, 5000), "hold_ms": (10, 1000), "copy_ms": (50, 2000),
         "verify_ms": (300, 5000)}


def release_modifiers():
    """Let go of Ctrl, Alt and Shift before a click on an item. If the game still thinks Alt is down (it missed a
    key going up), a click is an Alt-click: the orb isn't used, and the next click picks the item up (a player's video,
    2026-12-21). Letting go of a key that isn't down does nothing in the game."""
    if SAFE or pyautogui is None:
        raise RuntimeError("The Safe edition never presses keys.")
    for k in (("command",) if IS_MAC else ()) + ("ctrl", "alt", "shift"):
        pyautogui.keyUp(k)


def shift_down(corner=False):
    """corner: also with the mouse in a screen corner (the emergency stop), where pyautogui refuses: see let_go."""
    if SAFE or pyautogui is None:
        raise RuntimeError("The Safe edition never presses keys.")
    old = getattr(pyautogui, "FAILSAFE", True)
    pyautogui.FAILSAFE = old and not corner
    try:
        pyautogui.keyDown("shift")
    finally:
        pyautogui.FAILSAFE = old


def let_go(key):
    """Let go of a key that is down. With the mouse in a screen corner (the emergency stop) pyautogui raises before anything
    it does, also before this, and Ctrl or Alt would stay down in Windows: so the corner doesn't count for this one call."""
    corner, pyautogui.FAILSAFE = getattr(pyautogui, "FAILSAFE", True), False
    try:
        pyautogui.keyUp(key)
    finally:
        pyautogui.FAILSAFE = corner


def game_at(x, y):
    """Is the game's window at this spot of the screen? True when that can't be told (only Windows says it)."""
    if not IS_WIN:
        return True
    try:
        import ctypes
        from ctypes import wintypes as T
        u = ctypes.WinDLL("user32")                   # not ctypes.windll: these types are only for here
        u.WindowFromPoint.argtypes, u.WindowFromPoint.restype = [T.POINT], T.HWND
        u.GetAncestor.argtypes, u.GetAncestor.restype = [T.HWND, T.UINT], T.HWND
        u.GetWindowTextW.argtypes = [T.HWND, T.LPWSTR, ctypes.c_int]
        title = ctypes.create_unicode_buffer(200)
        u.GetWindowTextW(u.GetAncestor(u.WindowFromPoint(T.POINT(int(x), int(y))), 2), title, 200)
        return title.value.strip().lower().startswith("path of exile 2")
    except Exception:
        return True


def game_rect():
    """The inside of the game's window on the screen (left, top, right, bottom), or None."""
    if not IS_WIN:
        return None
    try:
        import ctypes
        from ctypes import wintypes as T
        u = ctypes.WinDLL("user32")
        u.GetForegroundWindow.restype = T.HWND
        u.GetWindowTextW.argtypes, u.GetClientRect.argtypes = [T.HWND, T.LPWSTR, ctypes.c_int], [T.HWND, ctypes.POINTER(T.RECT)]
        u.ClientToScreen.argtypes = [T.HWND, ctypes.POINTER(T.POINT)]
        win, title = u.GetForegroundWindow(), ctypes.create_unicode_buffer(200)
        u.GetWindowTextW(win, title, 200)
        r, p = T.RECT(), T.POINT(0, 0)
        if not title.value.strip().lower().startswith("path of exile 2") or not u.GetClientRect(win, ctypes.byref(r)) \
                or not u.ClientToScreen(win, ctypes.byref(p)) or r.bottom < 400:
            return None
        return p.x, p.y, p.x + r.right, p.y + r.bottom
    except Exception:
        return None


def screen_part(x, y, half):
    """The screen from half a side left of and above a spot to half a side right of and below it: 4 bytes a point (blue, green, red,
    nothing), row by row. None where it can't be read (only Windows does it without more software)."""
    if not IS_WIN:
        return None
    try:
        import ctypes
        import struct
        P, N, U = ctypes.c_void_p, ctypes.c_int, ctypes.c_uint
        u, g, n = ctypes.WinDLL("user32"), ctypes.WinDLL("gdi32"), 2 * half
        for f, res, args in ((u.GetDC, P, [P]), (u.ReleaseDC, N, [P, P]), (g.CreateCompatibleDC, P, [P]),
                             (g.CreateCompatibleBitmap, P, [P, N, N]), (g.SelectObject, P, [P, P]), (g.DeleteObject, N, [P]),
                             (g.DeleteDC, N, [P]), (g.BitBlt, N, [P, N, N, N, N, P, N, N, U]), (g.GetDIBits, N, [P, P, U, U, P, P, U])):
            f.restype, f.argtypes = res, args
        dc = u.GetDC(None)
        mem, bmp = g.CreateCompatibleDC(dc), g.CreateCompatibleBitmap(dc, n, n)
        try:
            old = g.SelectObject(mem, bmp)
            done = g.BitBlt(mem, 0, 0, n, n, dc, int(x) - half, int(y) - half, 0x00CC0020)
            g.SelectObject(mem, old)
            head = ctypes.create_string_buffer(struct.pack("<IiiHHIIiiII", 40, n, -n, 1, 32, 0, 0, 0, 0, 0, 0), 60)
            data = ctypes.create_string_buffer(n * n * 4)
            lines = g.GetDIBits(dc, bmp, 0, n, data, head, 0)
        finally:
            g.DeleteObject(bmp)
            g.DeleteDC(mem)
            u.ReleaseDC(None, dc)
        return data.raw if done and lines == n else None
    except Exception:
        return None


def send_copy(hold=COPY_HOLD, plain=False):
    """Press the game's advanced item copy: each key down, a short hold, then each key up, last first. The keys always
    go up, even after an error. Never in the Safe edition. plain: Ctrl+C, see App._plain."""
    if SAFE or pyautogui is None:
        raise RuntimeError("The Safe edition never presses keys.")
    down = []
    try:
        for k in PLAIN_KEYS if plain else COPY_KEYS:
            pyautogui.keyDown(k)
            down.append(k)
        time.sleep(hold)
    finally:
        for k in reversed(down):
            let_go(k)
            time.sleep(0.01)                  # about 0.08 s in all: a stash scan stays quick


class NotRead(Exception):
    """A run has to stop: it can't tell what is on the item. The text is for the player."""


def went_wrong(e):
    """What ended a run, for its status line."""
    return str(e) if isinstance(e, NotRead) else f"{type(e).__name__}: {e}"


def cant_read(language=""):
    """What to tell the player when his item can't be read: also his own key setting, when it's in the way of copying. language: his game's,
    when an item was copied but the word lists for that language aren't there."""
    if language:
        return (f"Your game's language is {language}, and the app's file with its words is missing ({LN.FILE}): download the app again. In "
                "English it works without: choose it at the top left of the game's login screen. Nothing was used.")
    busy = KY.in_the_way(False)
    return "Could not read the item. Check the Item position and that the game window is in front." + (
        f" In the game, {KY.words(busy)}: the app copies items with Ctrl+Alt+C, and that sets it off and closes your stash. Give it "
        "another key there (Options > Input)." if busy else "")


def ctrl_click(hold=COPY_HOLD):
    """Ctrl + left click where the mouse is."""
    if SAFE or pyautogui is None:
        raise RuntimeError("The Safe edition never presses keys.")
    pyautogui.keyDown("ctrl")
    try:
        time.sleep(hold)
        pyautogui.click(button="left")
        time.sleep(0.03)
    finally:
        let_go("ctrl")


PRICE_FIXED = "⚠ The cheapest listings look price-fixed (odd currencies): check the trade site."
MAX_TARGETS = 10              # stats a player can pick for Chaos spam, Transmute & Augment and the planner


def most_at_once(targets, per_side, modpool):
    """The most of these stats one item can hold at once: at most per_side prefixes and per_side suffixes (1 on a magic
    item; for a rare a pair, ModPool.slots: usually 3 and 3), and never two from one mod group. All five "+3 to Level of
    all ... Skills" share a group, so an amulet holds one of them."""
    items = []
    for t in targets:
        fam = t.family if isinstance(t, AX.Target) else t          # Targets or stat families
        items.append((fam.affix == "Prefix", modpool.family_groups(fam)))

    def best(i, pre, suf, used):
        if i == len(items) or pre + suf == 0:
            return 0
        n = best(i + 1, pre, suf, used)
        is_pre, groups = items[i]
        if (pre if is_pre else suf) and not groups & used:
            n = max(n, 1 + best(i + 1, pre - is_pre, suf - (not is_pre), used | groups))
        return n
    pre, suf = per_side if isinstance(per_side, tuple) else (per_side, per_side)
    return best(0, pre, suf, frozenset())


def max_need(targets, per_side, modpool):
    """The highest "Stop at" for these stats: a run that waits for more of them than one item holds would use orbs
    forever."""
    return max(1, most_at_once(targets, per_side, modpool))


def orb_stack(text):
    """(stack size, name) of a currency's copied text. (0, name) when the text isn't a currency, (0, '') when nothing
    was copied. 'Stack Size: 1,234/5,000' counts 1234; a currency without a readable size line counts 1."""
    lines = [ln.strip() for ln in (text or "").splitlines()]
    rarity = next((i for i, ln in enumerate(lines) if ln.startswith("Rarity:")), None)
    if rarity is None:
        return 0, ""
    name = lines[rarity + 1] if rarity + 1 < len(lines) else ""
    if "Currency" not in lines[rarity] and not any(ln.startswith("Stack Size:") for ln in lines):
        return 0, name
    for ln in lines:
        m = re.match(r"Stack Size:\s*([\d,.\s]+)/", ln)
        if m:
            digits = re.sub(r"\D", "", m.group(1))
            return (int(digits) if digits else 0), name
    return 1, name


# ---- where settings and logs live ----
def _data_dir():
    """Packaged as an .exe the program runs from a temporary folder, so files go in %APPDATA%.
    As a plain script they stay next to the script."""
    if getattr(sys, "frozen", False):
        folder = os.path.join(DK.data_base(), "PoE2Roller")
        try:
            os.makedirs(folder, exist_ok=True)
            return folder
        except Exception:
            return os.path.dirname(DK.own_file())
    return os.path.dirname(os.path.abspath(__file__))


DATA_DIR = _data_dir()
APP_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_FILE = os.path.join(DATA_DIR, "poe2_roller_config.json")
ERROR_LOG = os.path.join(DATA_DIR, "errors.log")       # program errors, so a bug in a click or a thread isn't lost


def log_error(where, exc_type, exc, tb):
    """Add one error with its traceback to errors.log (kept under about 200 KB: the oldest half goes)."""
    import traceback
    try:
        text = "".join(traceback.format_exception(exc_type, exc, tb))
        if os.path.exists(ERROR_LOG) and os.path.getsize(ERROR_LOG) > 200_000:
            with open(ERROR_LOG, encoding="utf-8", errors="replace") as f:
                keep = f.read()[-100_000:]
            with open(ERROR_LOG, "w", encoding="utf-8") as f:
                f.write(keep)
        with open(ERROR_LOG, "a", encoding="utf-8") as f:
            f.write(f"--- {time.strftime('%Y-%m-%d %H:%M:%S')} {APP_VERSION} {where}\n{text}\n")
    except Exception:
        pass


def _thread_error(args):
    log_error(f"thread {getattr(args.thread, 'name', '?')}", args.exc_type, args.exc_value, args.exc_traceback)


threading.excepthook = _thread_error

RATES = ("chaos_per_div", "ex_per_chaos")        # settings
DEFAULTS = {
    "on_top": False,
    # Chaos spam
    "orb_x": 0, "orb_y": 0,          # Chaos Orb stack (stash or inventory)
    "item_x": 0, "item_y": 0,        # the item being crafted
    "max_chaos": 100,                # most Chaos Orbs one run may use
    "stall_limit": 3,                # stop after this many uses in a row change nothing
    "shift_empty": False,            # the player says that his skill slot on Shift is empty: the game's file only tells the key
    "fast": False,                   # Chaos spam: the stash search's light says when an orb hit, see poe2_fast
    "fast_speed": 3,                 # Fast mode: orbs a second at most, 1 to 6; 7 = no limit (poe2_fast.gap)
    "keep_orb": False,               # Chaos spam: one right-click, then hold Shift so that the orb stays on the cursor
    "aim_ms": 30,                    # wait before each click: the mouse has to rest on the orb or item
    "action_ms": 120,                # wait after each click ...
    "action_max": 360,               # ... and the longest it gets when the game misses clicks
    "hold_ms": 50,                   # how long the copy keys stay down
    "copy_ms": 150,                  # wait for the game to copy the item text
    "trade_pct": 90,                 # price check: each stat at least this % of the item's roll
    "verify_ms": 1500,               # after an orb, how long to wait for the item to show the new roll
    "need": 1,                       # stop when this many of the chosen stats are on the item
    "item_class": "",
    "start_delay": 3,                # seconds to click into the game after pressing Start
    "dry_run": False,                # move the mouse but never click
    "check_popup": True,             # Item check: popup near the mouse after F6
    "price_open_trade": False,       # F7: also open the trade site (the price shows at the mouse either way)
    "calib_ui": 100,                 # the game's UI scale in %, for auto-calibration
    "build_skill": "",               # the skill whose damage the Build page compares (its name)
    "build_code": "",                # Path of Building 2 export code (Build page and the planner's My build)
    "pb_stage": "",                  # My build: the stage (PoB item set) last shown
    "pb_extra": "[]",                # My build: stages added from more codes, [{"title", "code"}] (JSON)
    "pb_file": "",                   # My build: the build file (Mobalytics .zip / game .build) it came from
    "pb_done": "[]",                 # My build: items ticked Done (keys), left out of the stage totals
    "pb_floors": "{}",               # My build: {item key: {"side|family": tier floor}} the player chose
    "pb_prices": "{}",               # My build: {item key: craft and buy estimates, with the time they were made}
    "g_box_view": "low",             # Craft planner stats box: low / best / range / build
    "game_lang": "English",          # the game's language, as the last copied item had it
    "lang_learned": "{}",            # item types / bases the user named once (localized -> English, JSON)
    "queue_jobs": "[]",              # Craft queue (removed 2026-12-20): kept so saved settings stay as they are
    "st_from": "stash",              # Stash tools (removed 2026-12-20): kept so saved settings stay as they are
    "st_rar": "Magic,Rare", "st_cls": "", "st_text": "", "st_keepers": False, "st_min_t1": 1,
    "st_junk_min_t1": 1,
    "log_watch": True,               # follow the game's Client.txt (sales, map tracker)
    "client_log": "",                # its path when it isn't found by itself
    "shop_account": "",              # My shop: account name with #number (trade site)
    "shop_watch": False,             # check my listings every shop_every minutes
    "shop_every": 30,
    "shop_stale_h": 12,              # not sold after this many hours -> suggest a lower price
    "shop_drop": 10,                 # % lower for a listing that isn't selling
    "shop_under": 5,                 # % under the cheapest similar listing
    "shop_alert_under": True,
    "shop_alert_slow": True,
    "shop_alert_sold": True,
    "shop_layout": "Auto",           # Ange's tab: Auto / Normal / Quad (for the reprice key)
    "hk_reprice": "Off",
    "hk_odds": "f11",                # Craft odds overlay on the hovered item
    "vaal_targets": "[]",            # wanted Vaal enchantment ids (Vaal page), JSON
    "item_rune": "",                 # socket-bound rune in the planned item (adds its mod pool)
    # Craft planner (step-by-step guide)
    "g_class": "", "g_base": "", "g_rune": "", "g_ilvl": 82,
    "g_targets": "[]",               # [{"affix", "family", "depth", "group"}]
    "g_any_need": 1,                 # how many of the "Any of" stats the item needs
    "g_start": "white",              # white (buy normal bases) or item (the item on the clipboard)
    "g_item_text": "",               # that item's copied text
    "g_part": False,                 # also price a part-done magic base
    "g_base_price": "",              # white base price (Exalted Orbs)
    "g_base_auto": "",               # the price the trade lookup filled in last (looked up again each time)
    "g_part_price": "",              # part-done base price (Exalted Orbs)
    "g_all_omens": False,            # use omens even without a market price
    "g_route": "cheapest",
    "vaal_cls": "Rings", "vaal_base": "", "vaal_unique": "", "vaal_omen": False,
    "sale_alert": True,              # alert (sound / notification / Discord) when someone wants to buy
    "hk_hideout": "", "hk_kingsmarch": "", "hk_exit": "", "hk_invite": "", "hk_trade": "", "hk_thanks": "",
    "hk_search": "", "hk_search_name": "", "hk_custom": "", "hk_custom_text": "", "hk_quicksell": "",
    "check_updates": True,           # ask GitHub for a newer release when the program starts
    # roll cost estimate
    "est_ilvl": 82,
    "est_fractured": "None",         # None, Prefix, Suffix or "Prefix|stat family" (Fractured in the stats window)
    "est_variant": "",
    "est_chaos_tier": "Orb",         # Chaos Orb, Greater (mods level 35+) or Perfect (50+)
    "chaos_per_div": "11.9",         # poe.ninja, Dec 2026; "Get live prices" updates them
    "ex_per_chaos": "33.4",
    "league": "",
    "league_manual": False,          # True once the user picks a league; otherwise follow poe.ninja's current one
    "orb_prices": "{}",              # poe.ninja prices in Divine Orbs, by lowercase currency name (JSON)
    "prices_when": "",               # when these prices were fetched (time.time())
    "price_times": "{}",             # prices with a time of their own (JSON): a rate the player typed in, and orbs that the
                                     # last fetch didn't have
    # Transmute & Augment
    "ta_mode": "inventory",          # single, inventory, stash, quad
    "ta_trans_x": 0, "ta_trans_y": 0,           # stack 1 (the only one for One item and Inventory)
    "ta_aug_x": 0, "ta_aug_y": 0,
    "ta_trans2_x": 0, "ta_trans2_y": 0, "ta_trans3_x": 0, "ta_trans3_y": 0, "ta_trans4_x": 0, "ta_trans4_y": 0,
    "ta_aug2_x": 0, "ta_aug2_y": 0, "ta_aug3_x": 0, "ta_aug3_y": 0, "ta_aug4_x": 0, "ta_aug4_y": 0,
    "ta_item_x": 0, "ta_item_y": 0,  # one item
    "inventory_x1": 0, "inventory_y1": 0, "inventory_x2": 0, "inventory_y2": 0,
    "stash_x1": 0, "stash_y1": 0, "stash_x2": 0, "stash_y2": 0,
    "quad_x1": 0, "quad_y1": 0, "quad_x2": 0, "quad_y2": 0,
    "ta_trans_tier": "Orb",          # Orb, Greater (mods level 44+), Perfect (70+)
    "ta_aug_tier": "Orb",
    "ta_use_aug": True,
    "ta_on_hit": "Stop",             # Stop, or Keep going (mark hits and carry on)
    "ta_max_bases": 60,
    "ta_item_class": "",
    "ta_need": 1,
    "ta_variant": "",
    # Search regex
    "rx_mode": "Waystones",          # Waystones, Tablet, Gear
    "rx_limit": 250,                 # the game's search box limit (older sources say 50)
    "rx_any": "Any",                 # wanted mods: Any or All
    "rx_min_rarity": 0, "rx_min_pack": 0, "rx_min_waystones": 0,
    "rx_show_des": False,
    "rx_gear_class": "",
    "rx_state": "{}",                # chosen mods (JSON)
    "rx_saved": "{}",                # saved searches by name (JSON)
    # Waystone roller
    "wr_table": "Waystones",         # Waystones or Tablet
    "wr_mode": "stash",              # single, inventory, stash, quad
    "wr_item_x": 0, "wr_item_y": 0,
    "wr_use_alch": True, "wr_use_exalt": False,
    "wr_max_chaos": 30, "wr_max_total": 400,
    "wr_on_hit": "Keep going",
    # My regex: a roller's goal is the player's own search text ("regex") instead of the picked stats ("stats")
    "chaos_goal": "stats", "chaos_rx": "", "chaos_rx_cls": "", "chaos_rx_base": "",
    "ta_goal": "stats", "ta_rx": "", "ta_rx_cls": "", "ta_rx_base": "",
    "wr_goal": "stats", "wr_rx": "",
    # Forgemaster's Bench: its left and right slot, the Reforge button, the new item's slot; what never goes in; the switch
    "bn_slot1_x": 0, "bn_slot1_y": 0, "bn_slot3_x": 0, "bn_slot3_y": 0, "bn_btn_x": 0, "bn_btn_y": 0,
    "bn_out_x": 0, "bn_out_y": 0, "bn_scroll_x": 0, "bn_scroll_y": 0,
    "bn_rx": "", "bn_again": False,
    # Craft planner
    "pl_steps": "[]",
    "pl_trials": 3000,
    "pl_base_price": "0",
    "pl_sell_price": "",             # what the finished item sells for (Chaos): profit check
    "pl_frac": False,                # the item has a fractured mod
    "pl_frac_mod": "",               # "prefix|family"
    "pl_frac_tier": "T1",
    "pl_start": "Rare: fractured + 5 random (full)",
    "pl_pos": "{}",                  # Run in game: screen position per currency/omen name, and "Item" (JSON)
    "pl_max_total": 200,             # Run in game: most currency uses in one run
    "pl_where": "single",            # Run in game: single, inventory, stash, quad
    "pl_stop_hit": True,             # Run in game on a grid: stop at the first hit
    # Stash scanner
    "sc_mode": "stash",              # inventory, stash, quad
    "sc_cls": "",                    # only item type to report ("" = every type)
    "sc_min_t1": 1,                  # keeper: at least this many T1 mods
    "sc_craft": SAFE,                # keeper, too: what is worth crafting on
    # Alerts when a run ends
    "alert_when": "Hits only",       # or "Hits and stops"
    "alert_sound": True,
    "alert_toast": True,
    "alert_discord": "",             # Discord webhook URL (never put into problem reports)
    "voice_on": True,                # Safe: the live helper says the result of a copy out loud
    "voice_volume": 80,
    "craft_log": True,               # write every orb used to craft_rolls.csv / craft_runs.csv
}

for _k in ("alch", "chaos", "exalt"):
    for _i in range(1, 5):
        _n = "" if _i == 1 else str(_i)
        DEFAULTS[f"wr_{_k}{_n}_x"] = 0
        DEFAULTS[f"wr_{_k}{_n}_y"] = 0
TA_GRIDS = {"inventory": (12, 5), "stash": (12, 12), "quad": (24, 24)}   # columns, rows
NO_OMEN = "No omen"
NO_RUNE = "No rune"
GUIDE_DEPTHS = {1: "T1 only", 2: "T1 or T2", 3: "T1 to T3", 99: "Any tier"}
GUIDE_DEPTH_OF = {v: k for k, v in GUIDE_DEPTHS.items()}
GUIDE_GROUPS = ("Must have", "Any of")
PB_HELP = ("Takes a Path of Building 2 code or a pobb.in link, nothing else. Where to find one:\n"
           "•  In Path of Building 2: open the build, go to Import/Export Build, click Generate, then Copy, and "
           "click Paste here.\n"
           "•  Mobalytics, Maxroll, poe.ninja and other build sites aren't read directly: open the build there and look "
           "for \"Copy PoB\", \"Export to Path of Building\" or a pobb.in link. If it sends the build into Path of "
           "Building 2, click Generate there and copy that code.\n"
           "•  Mobalytics guides with several stages: use Load build file instead (every stage at once).\n"
           "•  No PoB code in the guide? Copy its stat lines and use Paste item below.")
BUILD_FILE_HELP = ("Mobalytics: open the guide, find Build Planner Export and click Download Build File. It saves a "
                   ".zip with every stage of the guide (one file per variant: Act 1, Early maps, Endgame...). Click "
                   "Load build file and pick that .zip, usually in your Downloads folder.\n\n"
                   "The game's own Build Planner files work too: Documents\\My Games\\Path of Exile 2\\BuildPlanner, "
                   "pick one .build and every file from the same guide loads. Nothing is read from a website.")
RUNE_TIP = ("A socket-bound rune (Runes of Aldur) in one of the item's Augment sockets lets Chaos, Exalted and the "
            "other currencies also roll that rune's modifiers, e.g. Uhtred's Sidereus in boots: Chronomancy "
            "modifiers. How likely they are is hidden in the game files. Thrud's Might on claws, daggers, flails, "
            "axes and swords uses Craft of Exile's estimates; every other rune mod counts as likely as a typical mod "
            "of the item: a rough estimate.")
# PoE2's game files don't hold real roll weights, so every estimate treats every allowed tier as equally likely.
# Top tiers are much rarer in the game, so the real cost is often far higher. Shown wherever odds or costs are.
WEIGHT_WARN_SHORT = "Best case only: real costs are often 10 to 50 times higher. Use Craft of Exile for weighted odds."
COST_ORBS = 3_000_000         # simulated Chaos Orbs behind one cost estimate, over all its tries (about 8 seconds)
TA_TIP = ("Chance per base with one Transmute and, when it can still help, one Augment. Bases don't include the base's own "
          "price. ")
RARE_GOAL = "Fewer than 10 hits in 3 million simulated orbs: too rare for a reliable average."
WEIGHTED_NOTE = ("Odds use Craft of Exile's community estimates of the roll weights (craftofexile.com): much closer "
                 "than counting every tier as equally likely, but still estimates, not GGG's own numbers.")
WEIGHTED_SHORT = "Odds: Craft of Exile's community weight estimates (craftofexile.com)."
WEIGHT_WARN = ("Best case only. PoE2 hides the real roll weights, so every allowed tier counts as equally likely "
               "here, but top tiers are much rarer in the game: real costs are often 10 to 50 times higher. "
               "Craft of Exile has weighted odds.")
TA_STACKS = 4          # orb stacks of each kind for Stash tab and Quad stash tab crafting


def stack_keys(kind, i):
    """Config keys of orb stack i (1-4) of 'trans' or 'aug'."""
    n = "" if i == 1 else str(i)
    return f"ta_{kind}{n}_x", f"ta_{kind}{n}_y"
TA_MODES = (("single", "One item"), ("inventory", "Inventory"), ("stash", "Stash tab"), ("quad", "Quad stash tab"))
HOTKEYS = {"start": "f9", "pause": "f10", "stop": "f8", "check": "f6", "price": "f7"}
STOP_VK = 0x6F + int(HOTKEYS["stop"][1:])                     # Windows' number for that key

# ---- colors (see claude/ui-style.md) ----
BG = "#14161a"
CARD = "#1c1f26"
FIELD = "#252932"
BORDER = "#2e333d"
TEXT = "#e6e8ec"
MUTED = "#8b919d"
ACCENT = "#c8a45c"     # gold
GREEN = "#5fbf7a"
RED = "#e0605e"
BLUE = "#6aa5e8"
PURPLE = "#b48ef0"     # paused
SELECT = "#3d5a80"
ORANGE = "#e8975c"
NAV_BG = "#101216"     # sidebar
NAV_HOVER = "#181b21"
PREFIX_C = "#6aa5e8"   # prefix tags and headers (blue)
SUFFIX_C = "#c792ea"   # suffix tags and headers (purple)


def range_text(mod_text):
    """Just the numbers of a mod: '+(120-149) to maximum Life' -> '120–149',
    'Adds (26-39) to (44-66) Physical Damage' -> '26–39 / 44–66'."""
    import re
    parts = re.findall(r"\(([+-]?\d+(?:\.\d+)?)-([+-]?\d+(?:\.\d+)?)\)", mod_text or "")
    if parts:
        return "  /  ".join(f"{a}–{b}" for a, b in parts)
    nums = re.findall(r"\d+(?:\.\d+)?", mod_text or "")
    return " / ".join(nums) if nums else "yes"


def affix_tag(parent, affix, bg=CARD):
    """A small coloured PREFIX / SUFFIX label."""
    a = affix.lower()
    c = PREFIX_C if a.startswith("pre") else SUFFIX_C if a.startswith("suf") else ACCENT
    return tk.Label(parent, text=affix.upper(), bg=bg, fg=c, font=("Segoe UI Semibold", 8), width=7, anchor="w")

RISK_NOTE = ("Automating the game goes against Grinding Gear Games' rules and can get an account banned. "
             "Use this at your own risk.")
SAFE_NOTE = ("Safe edition: this program never clicks, presses keys or moves your mouse in the game. It only reads "
             "what you copy, the game's log file and the public trade and price sites. That makes it the lowest-risk "
             "way to use it, not a promise: it reads the trade site like every price checker does, and Grinding Gear "
             "Games never confirms that any tool is allowed.")
# Grinding Gear Games asks every public tool to show this, word for word (pathofexile.com/developer/docs).
GGG_NOTICE = "This product isn't affiliated with or endorsed by Grinding Gear Games in any way."


def ui_scale(win):
    """How much larger Windows shows text (Settings > Display > Scale): 1.0 at 100%, 1.5 at 150%. Letters grow by
    themselves; sizes in pixels have to be multiplied by this."""
    try:
        return min(max(float(win.tk.call("tk", "scaling")) / (96 / 72), 1.0), 3.0)
    except Exception:
        return 1.0


_grow = [1.0]                                    # see grow_with


def grow_with(win, width=1300):
    """How much wider the texts on the pages may get: as much as the letters grew, but no more than the window did. On a small screen it
    stays the size it was, and wider texts would push what stands beside them out of sight. width: the window's at 100%."""
    try:
        _grow[0] = max(1.0, min(ui_scale(win), (win.winfo_screenwidth() - 40) / width))
    except Exception:
        _grow[0] = 1.0


def grown(n):
    """A width in pixels at 100%, as wide as it may be now."""
    return round(n * _grow[0])


def fit_window(win, width, height, min_w=720, min_h=520):
    """Size a window to the wanted size (more where Windows shows text larger), but never larger than the screen, and
    centre it."""
    s = ui_scale(win)
    width, height = round(width * s), round(height * s)
    try:
        sw, sh = win.winfo_screenwidth(), win.winfo_screenheight()
    except Exception:
        win.geometry(f"{width}x{height}")
        return
    w = max(min_w if sw >= min_w + 40 else sw - 40, min(width, sw - 40))
    h = max(min_h if sh >= min_h + 100 else sh - 100, min(height, sh - 100))
    x, y = max((sw - w) // 2, 0), max((sh - h) // 3, 0)
    win.geometry(f"{w}x{h}+{x}+{y}")
    win.minsize(min(min_w, w), min(min_h, h))


def one_in(p):
    """The number in "1 in 3,580". Frequent things get a decimal: "1 in 1" would mean every time."""
    return f"{1 / p:,.0f}" if p < 0.2 else f"{1 / p:.1f}".replace(".0", "")


def fit_columns(tv, widths, give, less=(), least=150):
    """Keep the columns of a list inside it. Tk widens a column by itself but never narrows one, so in a small window
    the last columns and the scroll bar were cut off. The column `give` takes the room that is left; below `least` the
    columns in `less` get narrower too."""
    s = ui_scale(tv)
    full = {c: round(w * s) for c, w in widths.items()}

    def fit(room):
        now = dict(full)
        now[give] = room - sum(w for c, w in full.items() if c != give)
        short = round(least * s) - now[give]
        if short > 0 and less:
            cut = min(-(-short // len(less)), round(min(widths[c] for c in less) * s * 0.4))
            for c in less:
                now[c] -= cut
            now[give] += cut * len(less)
        now[give] = max(now[give], 40)
        for c, w in now.items():
            tv.column(c, width=w)

    for c, w in full.items():
        tv.column(c, width=w, stretch=False)
    tv.bind("<Configure>", lambda e: fit(e.width - 4), add="+")


def low_priority_thread():
    """Run the calling thread below normal priority (Windows): a long route search then doesn't slow the PC."""
    try:
        if sys.platform == "win32":
            import ctypes
            k = ctypes.windll.kernel32
            k.SetThreadPriority(k.GetCurrentThread(), -2)     # THREAD_PRIORITY_LOWEST
    except Exception:
        pass


class Tooltip:
    """Small dark popup that appears when the mouse rests on a widget."""

    def __init__(self, widget, text, delay=350):
        self.w, self.text, self.delay = widget, text, delay
        self.tip, self.job = None, None
        widget.bind("<Enter>", self._enter, add="+")
        widget.bind("<Leave>", self._leave, add="+")
        widget.bind("<ButtonPress>", self._leave, add="+")
        widget.bind("<Destroy>", self._leave, add="+")

    def _enter(self, event=None):
        self._cancel()
        try:
            self.job = self.w.after(self.delay, self.show)
        except Exception:
            self.job = None

    def _cancel(self):
        if self.job is not None:
            try:
                self.w.after_cancel(self.job)
            except Exception:
                pass
            self.job = None

    def show(self, event=None):
        self._cancel()
        text = self.text() if callable(self.text) else self.text
        if self.tip is not None or not text:
            return
        try:
            # only while the mouse is really on the widget (a menu or dialog opened over it hides it)
            if event is None and self.w.winfo_containing(*self.w.winfo_pointerxy()) is not self.w:
                return
        except Exception:
            pass
        try:
            tw = tk.Toplevel(self.w)
            tw.wm_overrideredirect(True)
            try:
                tw.attributes("-topmost", True)
            except Exception:
                pass
            outer = tk.Frame(tw, bg=ACCENT)
            outer.pack()
            tk.Label(outer, text=text, justify="left", wraplength=grown(330), bg=FIELD, fg=TEXT,
                     font=("Segoe UI", 9), padx=10, pady=7).pack(padx=1, pady=1)
            tw.update_idletasks()
            w, h = tw.winfo_reqwidth(), tw.winfo_reqheight()
            sw, sh = tw.winfo_screenwidth(), tw.winfo_screenheight()
            x = self.w.winfo_rootx() + 12
            y = self.w.winfo_rooty() + self.w.winfo_height() + 6
            if x + w > sw - 8:
                x = max(8, sw - w - 8)
            if y + h > sh - 8:
                y = max(8, self.w.winfo_rooty() - h - 6)
            tw.wm_geometry(f"+{x}+{y}")
            self.tip = tw
        except Exception:
            self.tip = None

    def _leave(self, event=None):
        self._cancel()
        if self.tip is not None:
            try:
                self.tip.destroy()
            except Exception:
                pass
            self.tip = None


class RowTip(Tooltip):
    """A list in a small window cuts long texts off: resting on such a row shows all of it. first: the column to start at."""

    def __init__(self, tree, first=0):
        super().__init__(tree, self._whole)
        self.row, self.first = "", first
        tree.bind("<Motion>", self._moved, add="+")

    def _moved(self, event):
        row = self.w.identify_row(event.y)
        if row != self.row:
            self.row = row
            self._leave()
            self._enter()

    def _whole(self):
        if not self.row or not self.w.exists(self.row):
            return ""
        texts = [str(x) for x in self.w.item(self.row, "values")]
        cut = any(int(self.w.tk.call("font", "measure", ("Segoe UI", 10), text)) + 8 > self.w.column(c, "width")
                  for c, text in zip(self.w["columns"], texts))
        return "  →  ".join(texts[self.first:]) if cut else ""


class InfoIcon(tk.Canvas):
    """A small round (i) badge. Hover it, or click it, to read what the neighbouring option does."""

    def __init__(self, parent, text, bg=CARD):
        super().__init__(parent, width=17, height=17, bg=bg, highlightthickness=0, cursor="question_arrow")
        self._oval = self.create_oval(1, 1, 15, 15, outline=MUTED, width=1)
        self._txt = self.create_text(8, 8, text="i", fill=MUTED, font=("Segoe UI", 8, "bold"))
        self.tooltip = Tooltip(self, text, delay=150)
        self.bind("<Enter>", lambda e: self._tint(ACCENT), add="+")
        self.bind("<Leave>", lambda e: self._tint(MUTED), add="+")
        self.bind("<Button-1>", lambda e: self.tooltip.show(), add="+")

    def _tint(self, color):
        try:
            self.itemconfigure(self._oval, outline=color)
            self.itemconfigure(self._txt, fill=color)
        except Exception:
            pass


class Slider(tk.Canvas):
    """A slider with a dot for each place, for a tk.IntVar: click, drag, or the arrow keys. The mouse wheel scrolls the page, as over every field."""

    def __init__(self, parent, var, lo, hi, bg=CARD, width=280):
        s = ui_scale(parent)
        super().__init__(parent, width=round(width * s), height=round(24 * s), bg=bg, highlightthickness=1, highlightbackground=bg,
                         highlightcolor=ACCENT, cursor="hand2", takefocus=1)
        self.s, self.var, self.lo, self.hi = s, var, lo, hi
        for ev in ("<Button-1>", "<B1-Motion>"):
            self.bind(ev, lambda e: (self.focus_set(), self.pick(self.at(e.x))))
        for key, step in (("<Left>", -1), ("<Down>", -1), ("<Right>", 1), ("<Up>", 1), ("<Home>", lo - hi), ("<End>", hi - lo)):
            self.bind(key, lambda e, d=step: self.pick(self.value() + d))
        self.bind("<Configure>", lambda e: self.draw())
        var.trace_add("write", lambda *a: self.draw())
        self.draw()

    def value(self):
        try:
            return max(self.lo, min(self.hi, int(self.var.get())))
        except Exception:
            return self.lo

    def pick(self, v):
        v = max(self.lo, min(self.hi, v))
        if v != self.value():
            self.var.set(v)

    def _x(self, v):
        edge, w = 11 * self.s, max(self.winfo_width(), 40)
        return edge + (v - self.lo) * (w - 2 * edge) / (self.hi - self.lo)

    def at(self, x):
        """The place next to this point."""
        return min(range(self.lo, self.hi + 1), key=lambda v: abs(self._x(v) - x))

    def draw(self):
        try:
            now, s = self.value(), self.s
            y = max(self.winfo_height(), 10) / 2
            self.delete("all")
            for end, color in ((self.hi, BORDER), (now, ACCENT)):
                self.create_line(self._x(self.lo), y, self._x(end), y, fill=color, width=round(5 * s), capstyle="round")
            for v in range(self.lo, self.hi + 1):
                self.create_oval(self._x(v) - 2 * s, y - 2 * s, self._x(v) + 2 * s, y + 2 * s, fill=BG if v < now else MUTED, width=0)
            self.create_oval(self._x(now) - 8 * s, y - 8 * s, self._x(now) + 8 * s, y + 8 * s, fill=ACCENT, outline=BG, width=round(2 * s))
        except Exception:                            # the window is closing
            pass


def _bg_of(widget):
    try:
        return widget.cget("bg")
    except Exception:
        pass
    try:
        return ttk.Style().lookup(widget.cget("style") or "TFrame", "background") or CARD
    except Exception:
        return CARD


def tipped(parent, cls, tip, **kw):
    """Make `cls(**kw)` with an info icon beside it. Returns the wrapper frame: pack or grid that.
    The real widget is on `.w`."""
    fr = tk.Frame(parent, bg=_bg_of(parent))
    w = cls(fr, **kw)
    w.pack(side="left", fill="x", expand=True)
    InfoIcon(fr, tip, bg=_bg_of(parent)).pack(side="left", padx=(5, 0))
    Tooltip(w, tip, delay=700)
    fr.w = w
    return fr


# The sidebar: sections in their colour, and which section each page sits in.
NAV_SECTIONS = (("craft", "CRAFT", ACCENT), ("items", "ITEMS", BLUE), ("market", "MARKET", GREEN),
                ("trade", "TRADE & MAPS", SUFFIX_C))
NAV_ICONS = {"Home": "⌂", "Chaos spam": "◈", "Transmute & Augment": "✧", "Waystone roller": "⬢", "Forgemaster's Bench": "⚒",
             "Craft planner": "⎔", "Custom route": "✎", "Item check": "◎", "Appraise": "⚖", "Vaal": "Ψ", "Stash scanner": "▦", "Stash sweep": "▦", "Search regex": DK.sign("⌕"),
             "Build": "⚔", "Prices": "◆", "Net worth": "◔", "Sales": "✉", "My shop": "¤",
             "Map tracker": DK.sign("⌖"), "Hotkeys": "⌨", "Is it safe?": "✓", "Settings": "⚙"}
NAV_PAGES = {"Home": "top", "Chaos spam": "craft", "Transmute & Augment": "craft", "Waystone roller": "craft",
             "Forgemaster's Bench": "craft", "Craft planner": "craft", "Custom route": "craft",
             "Item check": "items", "Appraise": "items", "Vaal": "items", "Stash scanner": "items", "Stash sweep": "items", "Search regex": "items", "Build": "items",
             "Prices": "market", "Net worth": "market",
             "Sales": "trade", "My shop": "trade", "Map tracker": "trade", "Hotkeys": "trade",
             "Is it safe?": "bottom", "Settings": "bottom"}


def round_rect(x1, y1, x2, y2, r):
    """Points of a rounded rectangle (true quarter circles, no smoothing) for canvas polygons."""
    pts = []
    for cx, cy, a0 in ((x2 - r, y1 + r, -90), (x2 - r, y2 - r, 0), (x1 + r, y2 - r, 90), (x1 + r, y1 + r, 180)):
        for k in range(0, 91, 10):
            t = math.radians(a0 + k)
            pts += [cx + r * math.cos(t), cy + r * math.sin(t)]
    return pts


class RoundCard(tk.Canvas):
    """A card with rounded corners: a canvas that draws the rounded panel and holds an inner frame, growing with
    its content. Packs and grids like a frame."""
    R, P = 12, 5          # corner radius, inset of the inner frame (P >= 0.3 R keeps its corners inside)

    def __init__(self, parent, fill=CARD, edge=BORDER, bg=BG, padding=12):
        super().__init__(parent, bg=bg, highlightthickness=0, bd=0, height=40, width=40)
        self.fill, self.edge = fill, edge
        self.inner = ttk.Frame(self, style="Card.TFrame", padding=padding)
        self.win = self.create_window(self.P, self.P, window=self.inner, anchor="nw")
        self.inner.bind("<Configure>", self._fit, add="+")
        self.bind("<Configure>", self._draw, add="+")

    def _fit(self, e=None):
        p = self.P
        self.configure(height=self.inner.winfo_reqheight() + 2 * p, width=self.inner.winfo_reqwidth() + 2 * p)

    def _draw(self, e=None):
        w, h, p, r = self.winfo_width(), self.winfo_height(), self.P, self.R
        if w < 4 or h < 4:
            return
        self.itemconfigure(self.win, width=w - 2 * p)
        self.delete("panel")
        self.create_polygon(round_rect(0, 0, w - 1, h - 1, r), fill=self.fill, outline=self.edge, tags="panel")
        self.tag_lower("panel")


class SideNav(tk.Frame):
    """Left-hand page list grouped in coloured sections. Stands in for ttk.Notebook: the same
    add / select / index / tab / tabs calls and the <<NotebookTabChanged>> event."""
    W = 200

    def __init__(self, parent, sections=NAV_SECTIONS):
        super().__init__(parent, bg=BG)
        self.side = tk.Frame(self, bg=NAV_BG, width=round(self.W * ui_scale(self)))
        self.side.pack(side="left", fill="y")
        self.side.pack_propagate(False)
        tk.Frame(self, bg=BORDER, width=1).pack(side="left", fill="y")
        self.body = tk.Frame(self, bg=BG)
        self.body.pack(side="left", fill="both", expand=True)
        brand = tk.Frame(self.side, bg=NAV_BG)
        brand.pack(fill="x", padx=20, pady=(16, 4))
        tk.Label(brand, text=APP_NAME, bg=NAV_BG, fg=TEXT, font=("Segoe UI Semibold", 14)).pack(anchor="w")
        tk.Label(brand, text=f"v{APP_VERSION}", bg=NAV_BG, fg=MUTED, font=("Segoe UI", 8)).pack(anchor="w")
        self.groups = {}
        top = tk.Frame(self.side, bg=NAV_BG)
        top.pack(fill="x", pady=(6, 0))
        self.groups["top"] = {"frame": top, "color": ACCENT, "n": 0}
        for key, title, color in sections:
            g = tk.Frame(self.side, bg=NAV_BG)
            head = tk.Label(g, text=title, bg=NAV_BG, fg=color, font=("Segoe UI Semibold", 8))
            head.pack(anchor="w", padx=20, pady=(10, 2))
            self.groups[key] = {"frame": g, "color": color, "n": 0, "head": head}
        bottom = tk.Frame(self.side, bg=NAV_BG)
        bottom.pack(side="bottom", fill="x", pady=(0, 14))
        tk.Frame(bottom, bg=BORDER, height=1).pack(fill="x", padx=16, pady=(0, 8))
        self.groups["bottom"] = {"frame": bottom, "color": MUTED, "n": 0}
        self._pages = []
        self._cur = None
        self._tight = None
        self.bind("<Configure>", self._fit_height, add="+")

    def _fit_height(self, e=None):
        """Tighter rows on short windows so every page stays in view."""
        high = self.winfo_height() / ui_scale(self)
        tight = 0 if high >= 900 else 1 if high >= 700 else 2
        if tight == self._tight:
            return
        self._tight = tight
        for p in self._pages:
            p["label"].configure(pady=(4, 2, 0)[tight])
        for g in self.groups.values():
            if "head" in g:
                g["head"].pack_configure(pady=((10, 2), (6, 1), (2, 0))[tight])

    def finish(self):
        """Show the sections that have pages, in their order (call once all pages are added)."""
        for key, _t, _c in NAV_SECTIONS:
            g = self.groups[key]
            if g["n"]:
                g["frame"].pack(fill="x")

    def add(self, child, text="", section=None):
        text = text.strip()
        key = section or NAV_PAGES.get(text, "craft")
        g = self.groups.get(key) or self.groups["craft"]
        row = tk.Frame(g["frame"], bg=NAV_BG, cursor="hand2")
        row.pack(fill="x", padx=10, pady=1)
        bar = tk.Frame(row, bg=NAV_BG, width=3)
        bar.pack(side="left", fill="y")
        icon = tk.Label(row, text=NAV_ICONS.get(text, "•"), bg=NAV_BG, fg=g["color"], font=("Segoe UI Symbol", 10),
                        width=2, padx=6, pady=0)
        icon.pack(side="left")
        lbl = tk.Label(row, text=text, bg=NAV_BG, fg=MUTED, font=("Segoe UI", 10), anchor="w", padx=2, pady=4)
        lbl.pack(side="left", fill="x", expand=True)
        badge = tk.Label(row, text="", bg=NAV_BG, fg=g["color"], font=("Segoe UI", 9), padx=8)
        badge.pack(side="right")
        page = {"widget": child, "text": text, "row": row, "bar": bar, "label": lbl, "badge": badge,
                "color": g["color"], "icon": icon, "hidden": SAFE and text in SAFE_HIDDEN}
        self._pages.append(page)
        if page["hidden"]:              # Safe edition: built for the settings it shares, never shown
            row.pack_forget()
            return child
        g["n"] += 1
        for w in (row, lbl, badge, icon):
            w.bind("<Button-1>", lambda e, c=child: self.select(c))
            w.bind("<Enter>", lambda e, p=page: self._paint(p, hover=True))
            w.bind("<Leave>", lambda e, p=page: self._paint(p))
        if self._cur is None:
            self.select(child)
        return child

    def _paint(self, p, hover=False):
        on = p is self._cur
        bg = CARD if on else (NAV_HOVER if hover else NAV_BG)
        for w in (p["row"], p["label"], p["badge"], p["icon"]):
            w.configure(bg=bg)
        p["bar"].configure(bg=p["color"] if on else bg)
        p["label"].configure(fg=TEXT if on else (TEXT if hover else MUTED),
                             font=("Segoe UI Semibold", 10) if on else ("Segoe UI", 10))

    def _find(self, target):
        if isinstance(target, int):
            return self._pages[target] if 0 <= target < len(self._pages) else None
        for p in self._pages:
            if p["widget"] is target or str(p["widget"]) == str(target):
                return p
        return None

    def select(self, target=None):
        if target is None:
            return str(self._cur["widget"]) if self._cur else ""
        p = self._find(target)
        if p is None or p is self._cur or p.get("hidden"):
            return
        old, self._cur = self._cur, p
        if old is not None:
            old["widget"].pack_forget()
            self._paint(old)
        p["widget"].pack(fill="both", expand=True)
        self._paint(p)
        self.event_generate("<<NotebookTabChanged>>")

    def index(self, target):
        if target == "end":
            return len(self._pages)
        if target == "current":
            target = self._cur["widget"] if self._cur else 0
        if isinstance(target, int):
            return target
        p = self._find(target)
        if p is None:
            raise tk.TclError(f"no page {target}")
        return self._pages.index(p)

    def tab(self, target, option=None):
        p = self._find(target if not isinstance(target, str) or not target.isdigit() else int(target))
        if p is None:
            raise tk.TclError(f"no page {target}")
        return p["text"] if option == "text" else {"text": p["text"]}

    def tabs(self):
        return [str(p["widget"]) for p in self._pages]

    def badge(self, text_name, mark=""):
        """A small mark next to a page name, e.g. a dot while a run is going there."""
        for p in self._pages:
            if p["text"] == text_name:
                p["badge"].configure(text=mark)


class ScrollFrame(tk.Frame):
    """A frame whose content scrolls vertically when the window is too short for it, instead
    of being cut off. Put widgets in .inner."""

    def __init__(self, parent):
        super().__init__(parent, bg=BG)
        self.canvas = tk.Canvas(self, bg=BG, highlightthickness=0, borderwidth=0)
        self.vbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.vbar.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        # The box is as high as the content, and never lower than the window (minsize in _fit). Setting its height on the
        # canvas instead kept it that size when the content grew later: cut off, and no event to notice it by.
        self.box = tk.Frame(self.canvas, bg=BG)
        self.box.columnconfigure(0, weight=1)
        self.inner = tk.Frame(self.box, bg=BG)
        self.inner.grid(row=0, column=0, sticky="nsew")
        self._win = self.canvas.create_window(0, 0, window=self.box, anchor="nw")
        self._bar_on = False
        self.box.bind("<Configure>", self._fit)
        self.box.bind("<Unmap>", self._fit)        # shorter content, scrolled out of view: the page goes back up to it
        self.canvas.bind("<Configure>", self._fit)
        for ev in DK.wheel_events():
            self.bind_all(ev, self._wheel, add="+")

    def _fit(self, event=None):
        w, h = self.canvas.winfo_width(), self.canvas.winfo_height()
        rh = self.inner.winfo_reqheight()
        self.canvas.itemconfigure(self._win, width=w)
        self.box.rowconfigure(0, weight=1, minsize=h)
        self.canvas.configure(scrollregion=(0, 0, w, max(h, rh)))
        need = rh > h + 2
        if need and not self._bar_on:
            self.vbar.pack(side="right", fill="y")
            self._bar_on = True
        elif not need and self._bar_on:
            self.vbar.pack_forget()
            self._bar_on = False
            self.canvas.yview_moveto(0)

    def _wheel(self, event):
        if not self._bar_on:
            return
        try:
            w = self.winfo_containing(event.x_root, event.y_root)
        except Exception:
            return
        # only react when the pointer is over this frame; lists, text boxes and
        # drop-downs keep their own scrolling
        if w is not None and w.winfo_class() in ("Text", "Treeview", "Listbox", "TCombobox", "TSpinbox"):
            return
        node = w
        while node is not None and node is not self:
            node = getattr(node, "master", None)
        if node is self:
            self.canvas.yview_scroll(DK.wheel_steps(event), "units")


def hk_show(name):
    return name.upper()


# ---------------------------------------------------------------------------------------------------------------
# Craft odds overlay: the program's own window over the game
# ---------------------------------------------------------------------------------------------------------------
OV_RARE, OV_MAGIC, OV_FRAC, OV_UNIQUE = "#f0d98a", "#9aa6ff", "#d4b06a", "#d9894a"
OV_FONT = "Segoe UI"
OV_ORB_COLORS = {"Transmutation": ("#dbe8ff", "#6f8fc9"), "Augmentation": ("#d6f0ff", "#4f9fc9"),
                 "Regal": ("#e2ecff", "#4f78c9"), "Exalted": ("#fff6da", "#c9a04a"), "Chaos": ("#ffe1b0", "#d9772a"),
                 "Annulment": ("#ffffff", "#9aa8bb"), "Fracturing": ("#e8fbff", "#5fa7c6"),
                 "Vaal": ("#ffc4b8", "#9e2a2a")}
OV_SHORT = {"Transmutation": "Transmute", "Augmentation": "Augment", "Regal": "Regal", "Exalted": "Exalt",
            "Chaos": "Chaos", "Annulment": "Annul", "Fracturing": "Fracture", "Vaal": "Vaal"}
VAAL_C = "#e0605e"


class CraftOverlay:
    """The craft odds window: the item, the game's currency and omen icons (fetched from the trade site when they
    can be, drawn orbs otherwise), and per prefix/suffix what one use can add or remove, with chances."""
    SLOT = 52
    SHOW = 8                  # rows per side before "+ N more"

    def __init__(self, app, text, res, pool_one, pos=None):
        self.app, self.text, self.res, self.pool_one = app, text, res, pool_one
        self.item = OV.item_from(res, pool_one)
        self.item["corrupted"] = any(l.strip() == "Corrupted" for l in text.splitlines())
        self.ilvl = res.get("ilvl") or 82
        self.photos = {}
        tg, self.need = app.odds_targets(res.get("item_class"))
        self.targets = [AX.target_ids(t) for t in tg]
        self.target_names = [t.family.label() for t in tg]
        self.cls, self.base = res.get("item_class"), res.get("base")
        self.unique = (res.get("rarity") or "").lower() == "unique"
        self.vinfo = app.vaal.read(text, self.cls, self.base)
        self.kind = next((k for k in ("Exalted", "Regal", "Augmentation", "Transmutation", "Chaos", "Vaal")
                          if OV.check(self.item, k)[0]), "Vaal")
        self.tier, self.omen, self.pinned = "Orb", None, True
        self.expanded = set()
        w = self.win = tk.Toplevel(app)
        w.withdraw()
        w.overrideredirect(True)
        w.configure(bg=BORDER)
        try:
            w.attributes("-topmost", True)
        except Exception:
            pass
        w.bind("<Escape>", lambda e: self.close())
        self.body = tk.Frame(w, bg=BG)
        self.body.pack(fill="both", expand=True, padx=1, pady=1)
        self._header()
        tray = RoundCard(self.body, padding=14)
        tray.pack(fill="x", padx=16, pady=(12, 0))
        self.tray = tray.inner
        box = tk.Frame(self.body, bg=BG)
        box.pack(fill="x", padx=16)
        self.scroll = tk.Canvas(box, bg=BG, highlightthickness=0, width=10, height=10)
        self.scroll.pack(side="left", fill="both", expand=True)
        self.sbar = ttk.Scrollbar(box, orient="vertical", command=self.scroll.yview)
        self.scroll.configure(yscrollcommand=self.sbar.set)
        self.sides = tk.Frame(self.scroll, bg=BG)
        self._sides_win = self.scroll.create_window(0, 0, window=self.sides, anchor="nw")
        for ev in DK.wheel_events():
            w.bind(ev, lambda e: self.scroll.yview_scroll(DK.wheel_steps(e), "units"))
        self.result = tk.Frame(self.body, bg=BG)
        self.result.pack(fill="x", padx=16, pady=(12, 14))
        self.redraw()
        self._place(pos)
        names = [OV.currency_name(k, t) for k in OV.CURRENCIES for t in (OV.TIERS if k in OV.HAS_TIERS else ("Orb",))]
        names += [OV.omen_name(o) for k in OV.CURRENCIES for o in OV.omens_for(k)]
        app.icons.ask(names, lambda got: app.q.put(("odds_icons",)))

    def _place(self, pos):
        w = self.win
        w.update_idletasks()
        if pos is None:
            x, y = int(w.winfo_pointerx()) + 28, 40
        else:
            x, y = (int(v) for v in pos)
        sw, sh = int(w.winfo_screenwidth()), int(w.winfo_screenheight())
        x = max(0, min(x, sw - int(w.winfo_reqwidth()) - 8))
        y = max(0, min(y, sh - int(w.winfo_reqheight()) - 40))
        w.geometry(f"+{x}+{y}")
        w.deiconify()
        w.focus_force()

    # --- top
    def _header(self):
        res = self.res
        rar = (res.get("rarity") or "").title()
        h = tk.Frame(self.body, bg=BG)
        h.pack(fill="x", padx=16, pady=(14, 0))
        left = tk.Frame(h, bg=BG)
        left.pack(side="left", fill="x", expand=True)
        brand = tk.Frame(left, bg=BG)
        brand.pack(anchor="w")
        mark = tk.Canvas(brand, width=14, height=14, bg=BG, highlightthickness=0)
        mark.create_polygon(7, 0, 14, 7, 7, 14, 0, 7, fill=ACCENT, outline="")
        mark.create_polygon(7, 4, 10, 7, 7, 10, 4, 7, fill=BG, outline="")
        mark.pack(side="left", padx=(0, 6))
        tk.Label(brand, text="CRAFT ODDS", bg=BG, fg=ACCENT, font=(OV_FONT, 8, "bold")).pack(side="left")
        col = OV_RARE if rar == "Rare" else OV_MAGIC if rar == "Magic" else OV_UNIQUE if rar == "Unique" else TEXT
        title = res.get("name") if (res.get("name") and rar in ("Rare", "Unique")) else (res.get("base") or "")
        tk.Label(left, text=title, bg=BG, fg=col, font=(OV_FONT, 16, "bold")).pack(anchor="w", pady=(4, 0))
        bits = [res.get("base") if title != res.get("base") else "", res.get("item_class") or "", rar,
                f"item level {res.get('ilvl') or '?'}"]
        if self.item.get("corrupted"):
            bits.append("corrupted")
        if res.get("rune"):
            bits.append(f"{res['rune']} ({self.app.pool.runes.get(res['rune'], {}).get('kind', '')} mods)")
        tk.Label(left, text="  ·  ".join(b for b in bits if b), bg=BG, fg=MUTED, font=(OV_FONT, 10),
                 wraplength=grown(560), justify="left").pack(anchor="w")
        tools = tk.Frame(h, bg=BG)
        tools.pack(side="right", anchor="n")
        pin = DK.sign("📌")
        for txt, tip, cmd in (("✕", "Close (Esc)", self.close), (pin, "Keep on top", self.toggle_pin)) + (
                () if SAFE else ((DK.sign("＋"), "Add this step to the Custom route", self.to_planner),)):
            b = tk.Label(tools, text=txt, bg=CARD, fg=MUTED, font=("Segoe UI Symbol", 10), width=3, pady=3,
                         cursor="hand2")
            b.pack(side="right", padx=(6, 0))
            b.bind("<Button-1>", lambda e, c=cmd: c())
            b.bind("<Enter>", lambda e, b=b: b.config(fg=TEXT))
            b.bind("<Leave>", lambda e, b=b: self._pin_look() if b is getattr(self, "pin_btn", None) else b.config(fg=MUTED))
            Tooltip(b, tip)
            if txt == pin:
                self.pin_btn = b
        self._pin_look()
        for wdg in [h, left, brand] + list(left.winfo_children()):
            wdg.bind("<ButtonPress-1>", self._drag_start)
            wdg.bind("<B1-Motion>", self._drag)

    def _pin_look(self):
        if hasattr(self, "pin_btn"):
            self.pin_btn.config(fg=ACCENT if self.pinned else MUTED)

    def toggle_pin(self):
        self.pinned = not self.pinned
        try:
            self.win.attributes("-topmost", self.pinned)
        except Exception:
            pass
        self._pin_look()

    def _drag_start(self, e):
        self._dx, self._dy = e.x_root - self.win.winfo_x(), e.y_root - self.win.winfo_y()

    def _drag(self, e):
        self.win.geometry(f"+{e.x_root - self._dx}+{e.y_root - self._dy}")

    # --- pictures
    def _photo(self, name, size, dim=False):
        key = (name, size, dim)
        if key in self.photos:
            return self.photos[key]
        path = self.app.icons.get(name)
        img = None
        if path:
            try:
                from PIL import Image, ImageTk, ImageEnhance
                im = Image.open(path).convert("RGBA")
                im.thumbnail((size, size), Image.LANCZOS)
                if dim:
                    a = im.getchannel("A")
                    im = ImageEnhance.Color(ImageEnhance.Brightness(im).enhance(0.45)).enhance(0.2)
                    im.putalpha(a.point(lambda v: v * 0.6))
                    self.photos[key + ("faded",)] = True
                img = ImageTk.PhotoImage(im)
            except Exception:
                try:
                    img = tk.PhotoImage(file=path)
                    f = max(1, round(max(img.width(), img.height()) / size))
                    if f > 1:
                        img = img.subsample(f, f)
                except Exception:
                    img = None
        if img is not None:
            self.photos[key] = img
        return img

    def _icon(self, parent, name, n, picked=False, ok=True, why="", draw=None, click=None, bg=CARD):
        """A rounded slot with the game's icon; the picked one gets a gold ring."""
        c = tk.Canvas(parent, width=n, height=n, bg=bg, highlightthickness=0,
                      cursor="hand2" if (ok and click) else "arrow")
        c.create_polygon(round_rect(1, 1, n - 2, n - 2, 10), fill="#2a2618" if picked else FIELD,
                         outline=ACCENT if picked else BORDER, width=2 if picked else 1)
        img = self._photo(name, n - 12, dim=not ok)
        if img is not None:
            c.create_image(n // 2, n // 2, image=img)
        elif draw:
            draw(c, n)
        if not ok and not self.photos.get((name, n - 12, True, "faded")):
            c.create_rectangle(4, 4, n - 5, n - 5, fill="#000000", outline="", stipple="gray50")
        Tooltip(c, name if ok else f"{name}: {why}")
        if ok and click:
            c.bind("<Button-1>", lambda e: click())
        return c

    @staticmethod
    def _orb(kind):
        hi, lo = OV_ORB_COLORS.get(kind, ("#ffffff", "#888888"))

        def draw(c, n):
            r = n / 2 - 11
            c.create_oval(n / 2 - r, n / 2 - r, n / 2 + r, n / 2 + r, fill=lo, outline=hi)
            c.create_oval(n / 2 - r + 4, n / 2 - r + 3, n / 2 - 1, n / 2 - 3, fill=hi, outline="")
        return draw

    @staticmethod
    def _hexa(label):
        col = PREFIX_C if "Sinistral" in label else SUFFIX_C if "Dextral" in label else ACCENT

        def draw(c, n):
            m, e = n / 2, n * 0.22
            c.create_polygon(m, e, n - e, m - e / 1.5, n - e, m + e / 1.5, m, n - e, e, m + e / 1.5, e, m - e / 1.5,
                             fill=BG, outline=col, width=1.5)
        return draw

    def icons_ready(self):
        self.photos.clear()
        self.redraw()

    # --- state
    def pick(self, kind):
        self.kind, self.omen = kind, None
        self.redraw()

    def pick_tier(self, tier):
        if self.kind in OV.HAS_TIERS:
            self.tier = tier
            self.redraw()

    def pick_omen(self, omen):
        self.omen = None if self.omen == omen else omen
        self.redraw()

    def toggle_more(self, side):
        self.expanded ^= {side}
        self.redraw()

    # --- drawing
    def redraw(self):
        for box in (self.tray, self.sides, self.result):
            for wdg in box.winfo_children():
                wdg.destroy()
        r = OV.outcomes(self.item, self.pool_one, self.ilvl, self.kind, self.tier, self.omen, self.app.extra.names,
                        self.targets, self.need, top=None)
        self._tray(r)
        if self.kind == "Vaal":
            self._vaal(r)
        else:
            self._sides(r)
        self._result(r)
        self._fit()

    def _fit(self):
        """The prefix/suffix cards scroll when the whole window wouldn't fit on the screen."""
        try:
            self.win.update_idletasks()
            need_h, need_w = int(self.sides.winfo_reqheight()), int(self.sides.winfo_reqwidth())
            widest = max([int(w.winfo_reqwidth()) for w in self.body.winfo_children() if w is not self.scroll.master]
                         or [0])
            need_w = max(need_w, widest)                      # cards as wide as the tray and the result row
            self.scroll.itemconfigure(self._sides_win, width=need_w)
            others = sum(int(w.winfo_reqheight()) for w in self.body.winfo_children() if w is not self.scroll.master)
            room = max(200, int(self.win.winfo_screenheight()) - 90 - others)
            self.scroll.configure(width=need_w, height=min(need_h, room), scrollregion=(0, 0, need_w, need_h))
            if need_h > room:
                self.sbar.pack(side="right", fill="y", padx=(4, 0))
            else:
                self.sbar.pack_forget()
                self.scroll.yview_moveto(0)
        except (TypeError, ValueError, tk.TclError):
            pass

    def _tray(self, r):
        t = self.tray
        row = tk.Frame(t, bg=CARD)
        row.pack(fill="x")
        for k in OV.CURRENCIES:
            ok, why = OV.check(self.item, k)
            tt = self.tier if k == self.kind else "Orb"
            col = tk.Frame(row, bg=CARD)
            col.pack(side="left", padx=(0, 8))
            self._icon(col, OV.currency_name(k, tt), self.SLOT, k == self.kind, ok, why, self._orb(k),
                       lambda k=k: self.pick(k)).pack()
            tk.Label(col, text=OV_SHORT[k], bg=CARD, fg=ACCENT if k == self.kind else (MUTED if ok else "#555b66"),
                     font=(OV_FONT, 8, "bold" if k == self.kind else "normal")).pack()
        tk.Frame(t, bg=BORDER, height=1).pack(fill="x", pady=(10, 10))
        info = tk.Frame(t, bg=CARD)
        info.pack(fill="x")
        txt = tk.Frame(info, bg=CARD)
        txt.pack(side="left", fill="x", expand=True)
        tk.Label(txt, text=OV.currency_name(self.kind, self.tier), bg=CARD, fg=TEXT, font=(OV_FONT, 12, "bold")
                 ).pack(anchor="w")
        why = "" if r["ok"] else r["why"]
        tk.Label(txt, text=why or (r.get("what") or OV.BLURB.get(self.kind, "")), bg=CARD,
                 fg=ORANGE if why else MUTED, font=(OV_FONT, 10), wraplength=grown(300), justify="left").pack(anchor="w")
        # tier: one segmented switch
        has = self.kind in OV.HAS_TIERS
        seg = tk.Frame(info, bg=BORDER)
        if has:
            seg.pack(side="right", anchor="n", pady=(2, 0))
        for i, tr in enumerate(OV.TIERS if has else ()):
            on = has and tr == self.tier
            cell = tk.Frame(seg, bg="#3a2f1b" if on else FIELD, cursor="hand2" if has else "arrow")
            cell.pack(side="left", padx=(0 if i == 0 else 1, 0), pady=1)
            a = tk.Label(cell, text=OV.TIER_LABEL[tr], bg=cell["bg"], fg=ACCENT if on else (TEXT if has else "#555b66"),
                         font=(OV_FONT, 10, "bold" if on else "normal"), padx=12, pady=2)
            a.pack()
            hint = OV.tier_hint(self.kind, tr) if has else ""
            b = tk.Label(cell, text=f"mod level {hint}" if hint else ("any level" if has else " "), bg=cell["bg"],
                         fg=MUTED, font=(OV_FONT, 7), pady=0)
            b.pack(pady=(0, 3))
            for wdg in (cell, a, b):
                wdg.bind("<Button-1>", lambda e, tr=tr: self.pick_tier(tr))
        # omens: named chips
        omens = OV.omens_for(self.kind)
        orow = tk.Frame(t, bg=CARD)
        orow.pack(fill="x", pady=(12, 0))
        tk.Label(orow, text="OMEN", bg=CARD, fg=MUTED, font=(OV_FONT, 8, "bold")).pack(side="left", padx=(0, 10))
        if not omens:
            tk.Label(orow, text="none work with this currency", bg=CARD, fg="#555b66", font=(OV_FONT, 10)
                     ).pack(side="left")
        for o in omens:
            ok, whyo = True, ""
            if self.kind == "Exalted" and TL.side_of(o):
                side = TL.side_of(o)
                ok = OV.side_room(self.item, side) > 0
                whyo = f"no open {side}"
            on = self.omen == o
            chip = tk.Frame(orow, bg="#3a2f1b" if on else FIELD, highlightthickness=1,
                            highlightbackground=ACCENT if on else BORDER, cursor="hand2" if ok else "arrow")
            chip.pack(side="left", padx=(0, 6))
            ic = self._icon(chip, OV.omen_name(o), 28, False, ok, whyo, self._hexa(o), None, bg=chip["bg"])
            ic.pack(side="left", padx=(2, 0), pady=2)
            short = re.sub(r"\s*\(.*\)$", "", o).replace(" Exaltation", "").replace(" Annulment", "") \
                .replace(" Erasure", "")
            lb = tk.Label(chip, text=short, bg=chip["bg"], fg=ACCENT if on else (TEXT if ok else "#555b66"),
                          font=(OV_FONT, 9), padx=6)
            lb.pack(side="left")
            if ok:
                for wdg in (chip, ic, lb):
                    wdg.bind("<Button-1>", lambda e, o=o: self.pick_omen(o))
            Tooltip(lb, OV.omen_name(o) + ("" if ok else f": {whyo}"))

    def _sides(self, r):
        res = self.res
        rar = "rare" if self.kind == "Regal" else "magic" if self.kind == "Transmutation" else self.item["rarity"]
        remove_p, lock_p = r.get("remove_p", {}), r.get("lock_p", {})
        for kind, color in (("Prefix", PREFIX_C), ("Suffix", SUFFIX_C)):
            k = kind.lower()
            card = RoundCard(self.sides, padding=14)
            card.pack(fill="x", pady=(12, 0))
            sec = card.inner
            mods = [m for m in res.get("mods", []) if m.get("kind") == kind]
            head = tk.Frame(sec, bg=CARD)
            head.pack(fill="x")
            tk.Label(head, text=f"{kind.upper()}ES", bg=CARD, fg=color, font=(OV_FONT, 10, "bold")).pack(side="left")
            free = OV.side_room(self.item, k, rarity=rar)
            tk.Label(head, text=f"{len(mods)} of {OV.side_room(self.item, k, [], rar)}  ·  "
                                + (f"{free} open" if free else "full"), bg=CARD,
                     fg=GREEN if free else MUTED, font=(OV_FONT, 9)).pack(side="left", padx=(10, 0))
            grid = tk.Frame(sec, bg=CARD)
            grid.pack(fill="x", pady=(8, 0))
            grid.columnconfigure(3, weight=1)
            row = 0
            for m in mods:
                mid = self.item["row_ids"].get(res["mods"].index(m))
                t, n = m.get("tier"), m.get("tiers")
                frac = "fractured" in (m.get("flags") or "").lower()
                badge = tk.Label(grid, text=f"T{t}" if t else "T?", bg=ACCENT if t == 1 else FIELD,
                                 fg=BG if t == 1 else TEXT, font=(OV_FONT, 8, "bold"), padx=5)
                badge.grid(row=row, column=0, sticky="w", padx=(0, 8))
                p = remove_p.get(mid) or lock_p.get(mid)
                if p:
                    gone = mid in remove_p
                    tk.Label(grid, text=(f"−{p * 100:.0f}%" if gone else f"locks {p * 100:.0f}%"),
                             bg="#3a1f22" if gone else "#3a2f1b", fg=RED if gone else OV_FRAC,
                             font=(OV_FONT, 8, "bold"), padx=5).grid(row=row, column=1, columnspan=2, sticky="w",
                                                                    padx=(0, 8))
                tk.Label(grid, text="\n".join(m.get("lines") or []) + ("   fractured" if frac else ""), bg=CARD,
                         fg=OV_FRAC if frac else OV_MAGIC, font=(OV_FONT, 11), anchor="w", justify="left",
                         wraplength=grown(440)).grid(row=row, column=3, sticky="w", pady=2)
                row += 1
            adds = [x for x in r["rows"] if x["kind"] == k]
            if r["ok"] and (adds or self.kind not in ("Annulment", "Fracturing")):
                line = tk.Frame(grid, bg=CARD)
                line.grid(row=row, column=0, columnspan=4, sticky="ew", pady=(8, 4))
                tk.Label(line, text=("CAN ROLL" if not remove_p else "THEN CAN ROLL") + f"  {len(adds)}" if adds
                         else "NOTHING CAN ROLL HERE", bg=CARD, fg=GREEN if adds else MUTED,
                         font=(OV_FONT, 8, "bold")).pack(side="left")
                tk.Frame(line, bg=BORDER, height=1).pack(side="left", fill="x", expand=True, padx=(8, 0))
                row += 1
            shown = adds if (k in self.expanded or len(adds) <= self.SHOW) else adds[:self.SHOW]
            top_p = max([x["p"] for x in adds] or [1])
            for x in shown:
                tgt = x["target"]
                tk.Label(grid, text=x["tier"], bg=CARD, fg=MUTED, font=(OV_FONT, 9), anchor="w", width=7
                         ).grid(row=row, column=0, sticky="nw", pady=2)
                bar = tk.Canvas(grid, width=44, height=6, bg=FIELD, highlightthickness=0)
                bar.create_rectangle(0, 0, max(2, int(44 * x["p"] / top_p)), 6, outline="",
                                     fill=ACCENT if tgt else color)
                bar.grid(row=row, column=1, sticky="w", padx=(0, 6), pady=(9, 0))
                pct = x["p"] * 100
                tk.Label(grid, text=f"{pct:.1f}%", bg=CARD, fg=ACCENT if tgt else TEXT, font=(OV_FONT, 9, "bold"),
                         width=6, anchor="e").grid(row=row, column=2, sticky="ne", padx=(0, 10), pady=2)
                tk.Label(grid, text=("★ " if tgt else "") + x.get("range", x["text"]), bg=CARD,
                         fg=ACCENT if tgt else TEXT, font=(OV_FONT, 11, "bold" if tgt else "normal"), anchor="w",
                         justify="left", wraplength=grown(440)).grid(row=row, column=3, sticky="w", pady=2)
                row += 1
            if len(adds) > self.SHOW:
                more = tk.Label(grid, text=(f"+ {len(adds) - self.SHOW} more" if k not in self.expanded else
                                            "show fewer"), bg=CARD, fg=ACCENT, font=(OV_FONT, 9, "bold"),
                                cursor="hand2")
                more.grid(row=row, column=3, sticky="w", pady=(4, 0))
                more.bind("<Button-1>", lambda e, k=k: self.toggle_more(k))
                row += 1
            if not mods and not adds:
                tk.Label(grid, text="empty", bg=CARD, fg=MUTED, font=(OV_FONT, 10)).grid(row=row, column=0,
                                                                                       columnspan=4, sticky="w")

    def _vaal_wanted(self):
        pool = {i for i, _t, _p in self._vaal_rows()}
        return [i for i in getattr(self.app, "vaal_targets", []) if i in pool]

    def _vaal_rows(self):
        return self.app.vaal.enchant_chances(self.cls, self.base, self.unique, self.vinfo.get("sockets"),
                                             bool(self.omen))

    def _vaal(self, r):
        """Vaal Orb: the outcomes, a unique's new value ranges, and every Vaal enchantment with its chance."""
        if self.vinfo.get("corrupted") or self.vinfo.get("enchants"):
            card = RoundCard(self.sides, padding=14)
            card.pack(fill="x", pady=(12, 0))
            tk.Label(card.inner, text="ALREADY ON THE ITEM", bg=CARD, fg=VAAL_C, font=(OV_FONT, 10, "bold")
                     ).pack(anchor="w")
            ens = self.vinfo.get("enchants") or []
            for mid, line in ens:
                tk.Label(card.inner, text=line, bg=CARD, fg=VAAL_C, font=(OV_FONT, 11)).pack(anchor="w", pady=(4, 0))
            if not ens:
                tk.Label(card.inner, text="Corrupted, no Vaal enchantment", bg=CARD, fg=MUTED,
                         font=(OV_FONT, 10)).pack(anchor="w", pady=(4, 0))
        if not r["ok"]:
            return
        outs = self.app.vaal.outcomes(self.cls, self.base, self.unique, self.vinfo.get("sockets"), bool(self.omen))
        card = RoundCard(self.sides, padding=14)
        card.pack(fill="x", pady=(12, 0))
        head = tk.Frame(card.inner, bg=CARD)
        head.pack(fill="x")
        tk.Label(head, text="VAAL OUTCOMES", bg=CARD, fg=VAAL_C, font=(OV_FONT, 10, "bold")).pack(side="left")
        tk.Label(head, text=f"{len(outs)} equally likely" + ("  ·  Omen of Corruption: no 'No change'" if self.omen
                                                              else ""), bg=CARD, fg=MUTED, font=(OV_FONT, 9)
                 ).pack(side="left", padx=(10, 0))
        grid = tk.Frame(card.inner, bg=CARD)
        grid.pack(fill="x", pady=(8, 0))
        grid.columnconfigure(2, weight=1)
        for row, o in enumerate(outs):
            bar = tk.Canvas(grid, width=44, height=6, bg=FIELD, highlightthickness=0)
            bar.create_rectangle(0, 0, max(2, int(44 * o["p"])), 6, outline="",
                                 fill=VAAL_C if o["key"] in ("enchant", "socket", "values") else "#5f6570")
            bar.grid(row=row, column=0, sticky="w", padx=(0, 6), pady=(9, 0))
            tk.Label(grid, text=f"{o['p'] * 100:.0f}%", bg=CARD, fg=TEXT, font=(OV_FONT, 9, "bold"), width=5,
                     anchor="e").grid(row=row, column=1, sticky="ne", padx=(0, 10), pady=2)
            line = tk.Frame(grid, bg=CARD)
            line.grid(row=row, column=2, sticky="w", pady=2)
            tk.Label(line, text=o["name"], bg=CARD, fg=TEXT, font=(OV_FONT, 11)).pack(side="left")
            tk.Label(line, text=o["detail"], bg=CARD, fg=MUTED, font=(OV_FONT, 9)).pack(side="left", padx=(8, 0))
        if self.unique:
            lines = [l for b in self.res.get("other", []) if (b.get("kind") or "").lower() == "unique"
                     for l in b["lines"]]
            if lines:
                card = RoundCard(self.sides, padding=14)
                card.pack(fill="x", pady=(12, 0))
                head = tk.Frame(card.inner, bg=CARD)
                head.pack(fill="x")
                tk.Label(head, text="IF THE VALUES REROLL", bg=CARD, fg=VAAL_C, font=(OV_FONT, 10, "bold")
                         ).pack(side="left")
                tk.Label(head, text="each number ×0.78 to ×1.22", bg=CARD, fg=MUTED, font=(OV_FONT, 9)
                         ).pack(side="left", padx=(10, 0))
                grid = tk.Frame(card.inner, bg=CARD)
                grid.pack(fill="x", pady=(8, 0))
                grid.columnconfigure(0, weight=1)
                for row, l in enumerate(lines):
                    new, up, down = VA.value_ranges(l)
                    tk.Label(grid, text=new, bg=CARD, fg=OV_MAGIC, font=(OV_FONT, 11), anchor="w", justify="left",
                             wraplength=grown(430)).grid(row=row, column=0, sticky="w", pady=2)
                    if up or down:
                        tk.Label(grid, text=f"▲ {up * 100:.0f}%   ▼ {down * 100:.0f}%", bg=CARD, fg=MUTED,
                                 font=(OV_FONT, 9)).grid(row=row, column=1, sticky="e", padx=(10, 0))
        rows = self._vaal_rows()
        want = set(getattr(self.app, "vaal_targets", []))
        rows.sort(key=lambda x: (x[0] not in want, VA.sort_key(x[1])))
        card = RoundCard(self.sides, padding=14)
        card.pack(fill="x", pady=(12, 0))
        head = tk.Frame(card.inner, bg=CARD)
        head.pack(fill="x")
        tk.Label(head, text="VAAL ENCHANTMENTS", bg=CARD, fg=VAAL_C, font=(OV_FONT, 10, "bold")).pack(side="left")
        tk.Label(head, text=f"{len(rows)} possible on this {self.base or self.cls}", bg=CARD, fg=MUTED,
                 font=(OV_FONT, 9)).pack(side="left", padx=(10, 0))
        grid = tk.Frame(card.inner, bg=CARD)
        grid.pack(fill="x", pady=(8, 0))
        grid.columnconfigure(1, weight=1)
        shown = rows if ("vaal" in self.expanded or len(rows) <= self.SHOW + 4) else rows[:self.SHOW + 4]
        for row, (mid, text, p) in enumerate(shown):
            tgt = mid in want
            tk.Label(grid, text=f"{p * 100:.1f}%", bg=CARD, fg=ACCENT if tgt else TEXT, font=(OV_FONT, 9, "bold"),
                     width=6, anchor="e").grid(row=row, column=0, sticky="ne", padx=(0, 10), pady=2)
            tk.Label(grid, text=("★ " if tgt else "") + text, bg=CARD, fg=ACCENT if tgt else TEXT,
                     font=(OV_FONT, 11, "bold" if tgt else "normal"), anchor="w", justify="left",
                     wraplength=grown(440)).grid(row=row, column=1, sticky="w", pady=2)
        if len(shown) < len(rows) or "vaal" in self.expanded:
            more = tk.Label(grid, text=(f"+ {len(rows) - len(shown)} more" if len(shown) < len(rows) else "show fewer"),
                            bg=CARD, fg=ACCENT, font=(OV_FONT, 9, "bold"), cursor="hand2")
            more.grid(row=len(shown), column=1, sticky="w", pady=(4, 0))
            more.bind("<Button-1>", lambda e: self.toggle_more("vaal"))

    def _result(self, r):
        hit = r.get("hit") if r["ok"] and self.kind not in ("Annulment", "Fracturing") else None
        if self.kind == "Vaal":
            want = set(self._vaal_wanted())
            hit = sum(p for i, _t, p in self._vaal_rows() if i in want) if (want and r["ok"]) else None
        price, missing = self.app._pl_price_div({"kind": self.kind, "tier": self.tier, "omen": self.omen or "None"})
        cpd, epc = self.app._rates()
        omen_only = bool(missing) and price > 0 and all(m.startswith("omen: ") for m in missing)
        star = "*" if omen_only else ""           # priced without the omen (poe.ninja has no price for it)
        if omen_only:
            missing = []
        each = PR.fmt_div(price, cpd, epc) + star if price and not missing else "—"
        aimed = bool(self.targets) and r["ok"] and self.kind not in ("Annulment", "Fracturing", "Vaal")
        if self.kind == "Vaal":
            aimed = bool(self._vaal_wanted()) and r["ok"]
        done = (self.kind != "Vaal" and bool(self.targets) and r["ok"]
                and r.get("have", 0) >= self.need)          # the item already has the goal: nothing to roll for
        if done:
            chance, uses, cost = "Done", "0", "—"
        elif hit:
            chance, uses = (f"{hit * 100:.1f}%" if hit < 0.1 else f"{hit * 100:.0f}%"), f"{1 / hit:,.0f}"
            cost = PR.fmt_div(price / hit, cpd, epc) + star if price and not missing else "—"
        else:
            chance, uses, cost = ("0%" if aimed else "—"), "—", "—"
        tiles = tk.Frame(self.result, bg=BG)
        tiles.pack(fill="x")
        for i, (label, value, col) in enumerate((("HIT CHANCE", chance, ACCENT), ("USES TO HIT", uses, TEXT),
                                                 ("COST TO HIT", cost, TEXT), ("EACH USE", each, MUTED))):
            tiles.columnconfigure(i, weight=1, uniform="t")
            c = RoundCard(tiles, padding=10)
            c.grid(row=0, column=i, sticky="ew", padx=(0 if i == 0 else 4, 0 if i == 3 else 4))
            tk.Label(c.inner, text=value, bg=CARD, fg=col, font=(OV_FONT, 15, "bold")).pack(anchor="w")
            tk.Label(c.inner, text=label, bg=CARD, fg=MUTED, font=(OV_FONT, 7, "bold")).pack(anchor="w")
        tgt = ", ".join(self.target_names) if self.target_names else "none yet: pick stats in the Craft planner"
        if done:
            tgt += "  ·  already on the item"
        if self.kind == "Vaal":
            want = self._vaal_wanted()
            tgt = (", ".join(self.app.vaal.text(i) for i in want) if want else
                   "none yet: pick wanted enchantments on the Vaal page")
        tk.Label(self.result, text=f"Targets: {tgt}", bg=BG, fg=MUTED, font=(OV_FONT, 9), wraplength=grown(600),
                 justify="left").pack(anchor="w", pady=(8, 0))
        note = self.app._price_note(*self.app._pl_orbs([{"kind": self.kind, "tier": self.tier, "omen": self.omen}]))
        if note and each != "—":
            tk.Label(self.result, text=f"Costs: {note}", bg=BG, fg=ORANGE, font=(OV_FONT, 9), anchor="w").pack(anchor="w")
        if star:
            tk.Label(self.result, text=f"* without the {OV.omen_name(self.omen)}: poe.ninja has no price for it",
                     bg=BG, fg=MUTED, font=(OV_FONT, 9), wraplength=grown(600), justify="left").pack(anchor="w")
        weighted = self.app.pool.is_weighted(self.res.get("item_class"), self.res.get("base"))
        tk.Label(self.result, text=f"Ranges are the best tier item level {self.ilvl} allows · chances use "
                                   + ("community weight estimates" if weighted else "equal weights (no estimates "
                                                                                    "for this base)"),
                 bg=BG, fg="#5f6570", font=(OV_FONT, 8), wraplength=grown(600), justify="left").pack(anchor="w")

    def to_planner(self):
        self.app.pl_steps.append({"kind": self.kind, "tier": self.tier if self.kind in OV.HAS_TIERS else "Orb",
                                  "omen": self.omen or "None", "repeat": "Once", "max": 1})
        self.app._pl_save()
        self.app._pl_draw()
        self.app._log(f"Custom route: added {OV.currency_name(self.kind, self.tier)}"
                      + (f" with {OV.omen_name(self.omen)}" if self.omen else "") + ".", GREEN)

    def close(self):
        try:
            self.win.destroy()
        finally:
            if self.app.odds_win is self:
                self.app.odds_win = None


class App(tk.Tk):
    def report_callback_exception(self, exc_type, exc, tb):
        """A button, key or timer raised: write it to errors.log (pythonw has nowhere to print) and say so."""
        log_error("window", exc_type, exc, tb)
        try:
            self._log(f"Something went wrong ({exc_type.__name__}: {exc}). It's saved in errors.log in the app's "
                      "data folder: send that file with a bug report.", RED)
        except Exception:
            pass

    def _text_size(self):
        """Linux: larger text, when the player set that for the desktop. (Windows does it by itself.)"""
        dpi = DK.text_dpi() if DK.IS_LINUX else None
        if dpi and 100 <= dpi <= 288:
            self.tk.call("tk", "scaling", dpi / 72)

    @staticmethod
    def _icon_path(name):
        """A picture of the program's icon (data/RollsOfExile*.png), or None when it isn't there (an install the old
        updater updated skips new picture files: the drawn logo is used then)."""
        p = os.path.join(APP_DIR, "data", name)
        return p if os.path.exists(p) else None

    def _set_icon(self):
        """The window and taskbar icon: the gold die with an orb (RollsOfExile.png)."""
        p = self._icon_path("RollsOfExile.png")
        if not p:
            return
        try:
            self._icon_img = tk.PhotoImage(file=p)
            self.iconphoto(True, self._icon_img)
        except Exception:
            pass

    def __init__(self):
        super().__init__()
        self._text_size()
        self.title(f"{APP_NAME} {APP_VERSION}")
        self.configure(bg=BG)
        self._set_icon()
        grow_with(self)
        fit_window(self, 1300, 940, 1240, 800)
        self.vars = {}
        self.log_lines = []
        self.affixes = AX.AffixData()
        self.pool = AX.ModPool()
        self.extra = AX.ModExtra()
        self.affixes.add_des_families(self.extra)
        self.affixes.add_blood_families(self.extra)
        self.affixes.learn(self.pool, self.extra)
        for mid, nm in getattr(self.pool, "rune_names", {}).items():     # rune mods get names like the rest
            self.extra.names.setdefault(mid, nm)
        self.targets = []                 # Chaos spam stats: AX.Target, at most 3
        self.ta_targets = []              # Transmute & Augment stats
        self.views = {}                   # per tab: status, stats, progress, item and log boxes
        self.run_kind = None              # "chaos" or "ta" while a run (or its countdown) is going
        self.work_kind = "chaos"          # the last crafting tab looked at: what F9 starts
        self.q = queue.Queue()
        self.stop_event = threading.Event()
        self.pause_event = threading.Event()
        self.worker = None
        self.run_started = None
        self.used = 0
        self.pl_stats = {"total": 0, "step": 0, "used": {}}     # Craft planner: Run in game
        self._use_ctx = None                                    # (tool, currency) of the orb just used: craft log
        self.sc_stats = {"cells": 0, "items": 0, "keep": 0}     # Stash scanner
        self.sc_rows = []
        self.bn_stats = {"swaps": 0, "used": 0, "new": 0, "kept": 0}        # Forgemaster's Bench
        self.bn_things, self.bn_swaps, self.bn_left = [], [], []            # what was read, and what goes in of it
        self.bn_new = set()                                                 # cells that hold a new item from the bench
        self.bn_stale = False                                               # the search changed while a run worked
        self._countdown_job = None
        self._build_style()
        self._load_config()
        self.clog = CL.CraftLog(DATA_DIR, enabled=bool(self.vars["craft_log"].get()))
        self.book = PR.PriceBook(os.path.join(DATA_DIR, "prices_cache.json"))
        self._game_lang, self._learned = self.vars["game_lang"].get(), self._lang_learned()      # poe2_lang
        self.trade_client, self._trade_index = None, None
        self.shop_state = SH.ShopState(DATA_DIR)
        self.odds_win, self.icons = None, OV.IconCache(DATA_DIR)
        self.vaal = VA.Corruption()
        try:
            self.vaal_targets = [i for i in json.loads(self.vars["vaal_targets"].get() or "[]") if i in self.vaal.mods]
        except (ValueError, TypeError):
            self.vaal_targets = []
        self.shop_rows, self.shop_raw, self._shop_busy, self._shop_next_ts, self._shop_done = [], [], False, 0.0, set()
        self._mk_busy, self._mk_fetching = False, False
        self._log_thread, self._log_stop = None, False
        self.voice = VO.Voice() if SAFE else None
        TU.watch()                                   # before anything asks a website
        self._build_ui()
        self.attributes("-topmost", self.vars["on_top"].get())
        self.protocol("WM_DELETE_WINDOW", self._close)
        self._log(f"{APP_NAME} {APP_VERSION} started.", MUTED, kind="all")
        if self.affixes.error:
            self._log(self.affixes.error, RED, kind="all")
        if self.pool.error:
            self._log(self.pool.error, RED, kind="all")
        if INPUT_ERROR:
            self._log(INPUT_ERROR, RED, kind="all")
            for k in self.views:
                self._set_status("NOT READY", RED, f"Start the program with {DK.words()['start']}.", kind=k)
        else:
            self._stop_kept = False
            self.hotkeys = keyboard.Listener(on_press=self._on_key, win32_event_filter=self._key_filter)
            self.hotkeys.daemon = True
            self.hotkeys.start()
            if SAFE and not IS_WIN:           # there the key listener hears the player's own copy key, too: _key_filter
                self.ears = EA.Ears(lambda: self.__dict__.get("_ears"), pyperclip.paste, lambda t: self.q.put(("copied", self._tr(t))),
                                    lambda e: self.q.put(("log", f"The copied item couldn't be read: {e}", RED)))
                self.ears.start()
        self.after(100, self._poll)
        if self.targets:
            self.after(400, self.update_estimate)
        if self.ta_targets:
            self.after(500, self.ta_update_estimate)

    # ---------- style ----------
    def _build_style(self):
        s = ttk.Style(self)
        s.theme_use("clam")
        # scrolling the page with the wheel must not change numbers or dropdowns under the cursor
        for cls_ in ("TSpinbox", "TCombobox"):
            for ev in DK.wheel_events():
                try:
                    self.unbind_class(cls_, ev)
                except Exception:
                    pass
        s.configure(".", background=BG, foreground=TEXT, fieldbackground=FIELD,
                    bordercolor=BORDER, lightcolor=BORDER, darkcolor=BORDER,
                    font=("Segoe UI", 10))
        s.configure("Card.TFrame", background=CARD)
        s.configure("TFrame", background=BG)
        s.configure("TNotebook", background=BG, borderwidth=0, tabmargins=(12, 8, 0, 0))
        s.configure("TNotebook.Tab", background=CARD, foreground=MUTED, padding=(14, 7),
                    font=("Segoe UI Semibold", 10), borderwidth=0)
        s.map("TNotebook.Tab", background=[("selected", FIELD)], foreground=[("selected", ACCENT)])
        s.configure("TLabel", background=CARD, foreground=TEXT)
        s.configure("Muted.TLabel", background=CARD, foreground=MUTED, font=("Segoe UI", 9))
        s.configure("Title.TLabel", background=CARD, foreground=ACCENT,
                    font=("Segoe UI Semibold", 10))
        for key, _t, color in NAV_SECTIONS + (("bottom", "", ACCENT),):
            s.configure(f"Title.{key}.TLabel", background=CARD, foreground=color, font=("Segoe UI Semibold", 10))
        s.configure("Head.TLabel", background=BG, foreground=TEXT,
                    font=("Segoe UI Semibold", 16))
        s.configure("Sub.TLabel", background=BG, foreground=MUTED)
        s.configure("TEntry", fieldbackground=FIELD, foreground=TEXT, insertcolor=TEXT, padding=6)
        for w in ("TEntry", "TSpinbox", "TCombobox"):
            s.map(w, bordercolor=[("focus", ACCENT)], lightcolor=[("focus", ACCENT)],
                  darkcolor=[("focus", ACCENT)])
        s.configure("Accent.TButton", background="#3a2f1b", foreground=ACCENT, padding=(12, 6),
                    borderwidth=1, bordercolor=ACCENT, focusthickness=0)
        s.map("Accent.TButton", background=[("active", "#4d3d22"), ("disabled", CARD)],
              foreground=[("disabled", MUTED)])
        s.configure("Hero.TButton", background=ACCENT, foreground="#14161a", padding=(18, 9),
                    borderwidth=1, bordercolor="#e6c47a", focusthickness=0, font=("Segoe UI", 10, "bold"))
        s.map("Hero.TButton", background=[("active", "#e0bd78"), ("disabled", CARD)],
              foreground=[("disabled", MUTED)])
        s.configure("Wide.TCombobox", postoffset=(0, 0, 160, 0))
        s.configure("TSpinbox", fieldbackground=FIELD, foreground=TEXT, insertcolor=TEXT,
                    arrowcolor=MUTED, padding=4)
        for w in ("TCheckbutton", "TRadiobutton"):
            s.configure(w, background=CARD, foreground=TEXT, indicatorbackground=FIELD,
                        indicatorforeground=ACCENT, upperbordercolor=BORDER,
                        lowerbordercolor=BORDER, focuscolor=CARD, indicatorsize=17,
                        indicatormargin=(0, 0, 8, 0), padding=(4, 5),
                        font=("Segoe UI", 10))
            s.map(w, background=[("active", CARD)],
                  indicatorcolor=[("selected", ACCENT), ("pressed", BORDER), ("!selected", FIELD)],
                  indicatorbackground=[("selected", ACCENT), ("!selected", FIELD)],
                  foreground=[("disabled", MUTED)])
        s.configure("Bg.TCheckbutton", background=BG, focuscolor=BG)          # on the window itself instead of a card
        s.map("Bg.TCheckbutton", background=[("active", BG)])
        s.configure("TButton", background=FIELD, foreground=TEXT, padding=(10, 6),
                    borderwidth=0, focusthickness=0)
        s.map("TButton", background=[("active", BORDER), ("disabled", CARD)],
              foreground=[("disabled", MUTED)])
        for name, bg, fg, hover in (("Start", GREEN, "#0c1a10", "#78d193"),
                                    ("Stop", RED, "#240a0a", "#ea7977"),
                                    ("Pause", ACCENT, "#221a08", "#dcbc78")):
            s.configure(f"{name}.TButton", background=bg, foreground=fg,
                        font=("Segoe UI Semibold", 10), padding=(8, 9))
            s.map(f"{name}.TButton", background=[("active", hover), ("disabled", BORDER)],
                  foreground=[("disabled", MUTED)])
        s.configure("TCombobox", fieldbackground=FIELD, background=FIELD, foreground=TEXT,
                    arrowcolor=MUTED, bordercolor=BORDER, padding=5)
        s.map("TCombobox", fieldbackground=[("readonly", FIELD)], foreground=[("readonly", TEXT)],
              selectbackground=[("readonly", FIELD)], selectforeground=[("readonly", TEXT)])
        self.option_add("*TCombobox*Listbox.background", FIELD)
        self.option_add("*TCombobox*Listbox.foreground", TEXT)
        self.option_add("*TCombobox*Listbox.selectBackground", ACCENT)
        self.option_add("*TCombobox*Listbox.selectForeground", "#14161a")
        s.configure("Treeview", background=FIELD, fieldbackground=FIELD, foreground=TEXT,
                    bordercolor=BORDER, rowheight=round(24 * ui_scale(self)), borderwidth=0)
        s.map("Treeview", background=[("selected", SELECT)], foreground=[("selected", TEXT)])
        s.configure("Treeview.Heading", background=CARD, foreground=ACCENT, relief="flat",
                    font=("Segoe UI Semibold", 10), padding=(6, 6))
        s.map("Treeview.Heading", background=[("active", BORDER)])
        for bar in ("Vertical.TScrollbar", "Horizontal.TScrollbar"):
            s.configure(bar, background=FIELD, troughcolor=CARD, arrowcolor=MUTED, bordercolor=CARD)
            s.map(bar, background=[("disabled", CARD), ("active", BORDER)], arrowcolor=[("disabled", CARD)])   # or white
        s.configure("Horizontal.TProgressbar", background=ACCENT, troughcolor=FIELD,
                    bordercolor=CARD, lightcolor=ACCENT, darkcolor=ACCENT)

    # ---------- config ----------
    def _load_config(self):
        data = dict(DEFAULTS)
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                saved = json.load(f)
            if isinstance(saved, dict):
                data.update(saved)
                if "action_max" not in saved:              # saved before 0.19: a longer wait of the player's own keeps room to go up
                    data["action_max"] = min(WAITS["action_max"][1], max(DEFAULTS["action_max"], 3 * int(data["action_ms"])))
        except Exception:
            pass
        for k, v in list(data.items()):                    # item types a patch renamed or split (1.0: Shields)
            if (k.endswith("class") or k.endswith("_cls")) and v in AX.CLASS_RENAMES:
                data[k] = AX.CLASS_RENAMES[v][0]
        saved_targets = data.pop("targets", [])
        saved_ta = data.pop("ta_targets", [])
        self.ta_cells, self.wr_cells, self.sc_cells, self.pl_cells, self.st_cells, self.bn_cells = {}, {}, {}, {}, {}, {}
        for prefix, store in (("ta", self.ta_cells), ("wr", self.wr_cells), ("sc", self.sc_cells),
                              ("pl", self.pl_cells), ("st", self.st_cells), ("bn", self.bn_cells)):
            for area in TA_GRIDS:
                raw = data.pop(f"{prefix}_cells_{area}", None)
                try:
                    store[area] = {(int(r), int(c)) for r, c in raw} if raw is not None else None
                except Exception:
                    store[area] = None
        for k, v in data.items():
            if k not in DEFAULTS:
                continue
            dv = DEFAULTS[k]
            if isinstance(dv, bool):
                self.vars[k] = tk.BooleanVar(value=bool(v))
            elif isinstance(dv, int):
                try:
                    v = int(v)
                except Exception:
                    v = dv
                self.vars[k] = tk.IntVar(value=v)
            else:
                self.vars[k] = tk.StringVar(value=str(v))
        self._rates_seen = {k: str(self.vars[k].get()) for k in RATES}      # to notice when the player types another one
        self.targets = []
        for t in saved_targets if isinstance(saved_targets, list) else []:
            try:
                fam = self.affixes.family(t["cls"], t["affix"], t["family"])
                tiers = tuple(x for x in t.get("tiers", ["T1"]) if x in AX.TIERS) or ("T1",)
                if fam:
                    self.targets.append(AX.Target(fam, tiers))
            except Exception:
                pass
        self.targets = self.targets[:MAX_TARGETS]
        self.ta_targets = self._load_targets(saved_ta)

    def need_max(self, kind="chaos"):
        """The highest "Stop at" the chosen stats allow (max_need)."""
        t = self.ta_targets if kind == "ta" else self.targets
        return max_need(t, 1 if kind == "ta" else self.pool.slots(self.vars["item_class"].get(),
                                                                  self.vars["est_variant"].get()), self.pool)

    def _load_targets(self, saved):
        out = []
        for t in saved if isinstance(saved, list) else []:
            try:
                fam = self.affixes.family(t["cls"], t["affix"], t["family"])
                tiers = tuple(x for x in t.get("tiers", ["T1"]) if x in AX.TIERS) or ("T1",)
                if not fam:
                    continue
                twin = self.affixes.family(t["cls"], t["affix"], AX.FAMILY_SPLITS.get(t["family"], "")) if "T2" in tiers else None
                out += [AX.Target(fam, ("T1",)), AX.Target(twin, ("T1",))] if twin else [AX.Target(fam, tiers)]
            except Exception:
                pass
        return out[:MAX_TARGETS]

    def _num(self, key, lo=None, hi=None):
        try:
            v = int(self.vars[key].get())
        except Exception:
            v = DEFAULTS[key]
        if lo is not None:
            v = max(lo, v)
        if hi is not None:
            v = min(hi, v)
        return v

    def _waits(self):
        """The player's waits, for a run or a look at one item."""
        return {k: self._num(k, *span) for k, span in WAITS.items()}

    def _normal_waits(self):
        for k in WAITS:
            self.vars[k].set(DEFAULTS[k])
        self._save_config(quiet=True)

    def _save_config(self, quiet=False):
        try:
            data = {}
            for k, v in self.vars.items():
                try:
                    data[k] = v.get()
                except Exception:
                    data[k] = DEFAULTS.get(k)
            data["targets"] = [t.to_json() for t in self.targets]
            data["ta_targets"] = [t.to_json() for t in self.ta_targets]
            for prefix in ("ta", "wr", "sc", "pl", "st", "bn"):
                for area, cells in getattr(self, f"{prefix}_cells", {}).items():
                    if cells is not None:
                        data[f"{prefix}_cells_{area}"] = sorted([list(x) for x in cells])
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
            if not quiet:
                self._log("Settings saved.", MUTED)
        except Exception as e:
            self._log(f"Could not save settings: {e}", RED)

    # ---------- building blocks ----------
    def _card(self, parent, title):
        try:
            pbg = parent.cget("bg")
        except Exception:
            pbg = BG
        outer = RoundCard(parent, bg=pbg if isinstance(pbg, str) and pbg.startswith("#") else BG)
        inner = outer.inner
        ttk.Label(inner, text=title, style=f"Title.{getattr(self, '_sec', 'craft')}.TLabel").grid(
            row=0, column=0, columnspan=6, sticky="w", pady=(0, 12))
        return outer, inner

    def _head(self, parent, title, sub="", section=""):
        """Page header: the section's name in its colour, the page title, one short line."""
        sec = getattr(self, "_sec", "craft")
        name, color = next(((t, c) for k, t, c in NAV_SECTIONS if k == sec), ("SETTINGS", MUTED))
        tk.Label(parent, text=section or name, bg=BG, fg=color, font=("Segoe UI Semibold", 8)).pack(anchor="w")
        ttk.Label(parent, text=title, style="Head.TLabel").pack(anchor="w")
        if sub:
            ttk.Label(parent, text=sub, style="Sub.TLabel").pack(anchor="w", pady=(2, 0))

    def _tab(self, text):
        """A new scrolling tab. Returns the padded page frame to build on."""
        self._sec = NAV_PAGES.get(text, "craft")
        sf = ScrollFrame(self.tabs.body)
        self.tabs.add(sf, text=text)
        page = tk.Frame(sf.inner, bg=BG)
        page.pack(fill="both", expand=True, padx=24, pady=20)
        return page

    def _textbox(self, parent, row, col):
        box = tk.Text(parent, wrap="word", bg=FIELD, fg=TEXT, relief="flat", padx=8, pady=6,
                      font=("Consolas", 9), state="disabled", highlightthickness=0, height=12)
        box.grid(row=row, column=col, sticky="nsew", padx=(0, 6) if col == 0 else (6, 0))
        return box

    def _stat(self, parent, row, col, label):
        fr = ttk.Frame(parent, style="Card.TFrame")
        fr.grid(row=row, column=col, sticky="w")
        val = tk.Label(fr, text="0", bg=CARD, fg=TEXT, font=("Segoe UI Semibold", 15))
        val.pack(anchor="w")
        ttk.Label(fr, text=label, style="Muted.TLabel").pack(anchor="w")
        return val

    def _pos_row(self, parent, row, label, xk, yk, tip):
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", pady=3)
        InfoIcon(parent, tip).grid(row=row, column=1, padx=(6, 0))
        ttk.Label(parent, text="X", style="Muted.TLabel").grid(row=row, column=2, padx=(10, 2))
        ttk.Entry(parent, textvariable=self.vars[xk], width=6).grid(row=row, column=3)
        ttk.Label(parent, text="Y", style="Muted.TLabel").grid(row=row, column=4, padx=(8, 2))
        ttk.Entry(parent, textvariable=self.vars[yk], width=6).grid(row=row, column=5)
        b = ttk.Button(parent, text="Pick", width=6, command=lambda: self.pick_position(label, xk, yk))
        b.grid(row=row, column=6, padx=(10, 0))
        Tooltip(b, "Click Pick, then hover the target in the game. The position is taken after 3 seconds.")

    def _spin_row(self, parent, row, label, key, lo, hi, step, tip):
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", pady=3)
        InfoIcon(parent, tip).grid(row=row, column=1, padx=(6, 0))
        ttk.Spinbox(parent, textvariable=self.vars[key], from_=lo, to=hi, increment=step,
                    width=8).grid(row=row, column=2, columnspan=5, sticky="e", padx=(20, 0))

    # ---------- UI ----------
    def _build_ui(self):
        self._build_update_bar()
        self.tabs = SideNav(self)
        self.tabs.pack(fill="both", expand=True)
        self.tabs.bind("<<NotebookTabChanged>>", lambda e: self._tab_changed())
        self._build_home_tab()
        self._build_chaos_tab()
        self._build_ta_tab()
        self._build_guide_tab()
        self._build_pl_tab()
        self._build_rx_tab()
        self._build_wr_tab()
        self._build_bn_tab()
        self._build_sc_tab()
        self.check_tab_index = self.tabs.index("end")
        self._build_check_tab()
        self.appraise_tab_index = self.tabs.index("end")
        self._build_appraise_tab()
        self._build_vaal_tab()
        self._build_build_tab()
        self._build_prices_tab()
        self._build_networth_tab()
        self._build_sales_tab()
        self._build_shop_tab()
        self._build_maps_tab()
        self._build_hotkeys_tab()
        self._build_trust_tab()
        self._build_settings()
        self.tabs.finish()

    def _build_chaos_tab(self):
        root = self._tab("Chaos spam")
        root.columnconfigure(0, weight=0)
        root.columnconfigure(1, weight=1)
        root.rowconfigure(1, weight=1)

        head = tk.Frame(root, bg=BG)
        head.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 14))
        self._head(head, "Chaos spam", "Use Chaos Orbs on a rare until it has your stats.")

        # left column
        left = tk.Frame(root, bg=BG)
        left.grid(row=1, column=0, sticky="ns", padx=(0, 14))

        c1, f1 = self._card(left, "SCREEN POSITIONS")
        c1.pack(fill="x", pady=(0, 12))
        self._pos_row(f1, 1, "Chaos Orb", "orb_x", "orb_y",
                      "Where your Chaos Orbs are: the stack in your stash or inventory.")
        self._pos_row(f1, 2, "Item", "item_x", "item_y",
                      "The rare item you are crafting, in your inventory or stash.")
        b = ttk.Button(f1, text="Setup wizard", command=lambda: self.open_wizard("chaos"))
        b.grid(row=3, column=0, columnspan=7, sticky="w", pady=(8, 0))
        Tooltip(b, "Walks you through every position one at a time (Chaos spam, Transmute & Augment or the "
                   "Waystone roller or Forgemaster's Bench). Nothing is clicked.")

        c2, f2 = self._card(left, "ORBS AND LIMITS")
        c2.pack(fill="x", pady=(0, 12))
        self._spin_row(f2, 1, "Max Chaos Orbs", "max_chaos", 1, 100000, 10,
                       "The run stops after using this many Chaos Orbs.")
        self._spin_row(f2, 3, "Stall limit", "stall_limit", 1, 20, 1,
                       "If this many tries in a row change nothing on the item, the run stops. "
                       "It usually means that the game misses the clicks.")
        tipped(f2, ttk.Checkbutton, "Right-clicks the Chaos Orb once, then holds Shift as you would by hand: about a sixth less "
                                    "time per orb, and a missed click can't pick your item up. The item is still read after every "
                                    "orb. With a skill or the dodge on Shift or Shift + Ctrl in the game, that would close your stash: "
                                    "then it right-clicks every orb and tells you which key it is.",
               text="Keep the orb in hand (hold Shift)",
               variable=self.vars["keep_orb"]).grid(row=5, column=0, columnspan=7, sticky="w", pady=(6, 0))
        tipped(f2, ttk.Checkbutton, "The game's own stash search finds the hit. The app types a search for your stats, holds the orb with Shift, "
                                    "and uses orb after orb: up to about 7 a second instead of 1. It reads the item when it lights up, and once "
                                    f"every {FM.EVERY} orbs. The item has to be in your stash: a normal tab, or the big slot in the middle of the "
                                    "Currency tab. In your inventory nothing lights up. When the app can't see the light, the run goes on the "
                                    "normal way and tells you why. Clicking this fast is easier for GGG to notice than the normal way.",
               text="Fast mode (up to 6 times faster)",
               variable=self.vars["fast"]).grid(row=6, column=0, columnspan=7, sticky="w", pady=(6, 0))
        tk.Label(f2, text="Higher ban risk. The item has to be in your stash.", bg=CARD, fg=ACCENT,
                 font=("Segoe UI", 9)).grid(row=7, column=0, columnspan=7, sticky="w", padx=(24, 0))
        self.speed_row = sp = tk.Frame(f2, bg=CARD)
        top = tk.Frame(sp, bg=CARD)
        top.pack(fill="x")
        ttk.Label(top, text="Speed", style="TLabel").pack(side="left")
        InfoIcon(top, "The most Fast mode uses in a second. A slow game or connection makes it slower, never faster. The game can throw you out for "
                      "\"performing too many actions too fast\", and nobody outside GGG knows where that starts: slower is safer. All the way to the right "
                      "there is no limit: the next orb goes as soon as the new roll shows, about 7 a second on the PC where it was measured. A change "
                      "counts from the next start.").pack(side="left", padx=(6, 0))
        self.speed_word = tk.Label(top, text="", bg=CARD, fg=TEXT, font=("Segoe UI Semibold", 10))
        self.speed_word.pack(side="right")
        self.speed_slider = Slider(sp, self.vars["fast_speed"], 1, FM.NO_LIMIT)
        self.speed_slider.pack(fill="x", pady=(2, 0))
        self.speed_note = tk.Label(sp, text="", bg=CARD, fg=MUTED, font=("Segoe UI", 9), anchor="w")
        self.speed_note.pack(fill="x")
        for k in ("fast", "fast_speed", "max_chaos"):
            self.vars[k].trace_add("write", lambda *a: self._speed_show())
        self._speed_show()
        self.shift_row = tipped(f2, ttk.Checkbutton, "In the game, a skill slot is on your Shift key. With a skill in it, holding Shift would use the skill "
                                                     "and close your stash, so the app doesn't hold Shift. The game doesn't tell the app whether the "
                                                     "slot is empty. If it is, tick this.",
                                text="My skill slot on Shift is empty", variable=self.vars["shift_empty"])
        self._shift_slot(KY.in_the_way(True))

        ctl = tk.Frame(left, bg=BG)
        ctl.pack(fill="x")
        self.start_btn = ttk.Button(ctl, text=f"▶ Start ({hk_show(HOTKEYS['start'])})", style="Start.TButton",
                                    command=lambda: self.start(from_hotkey=False))
        self.start_btn.pack(side="left", fill="x", expand=True, padx=(0, 5))
        Tooltip(self.start_btn, f"Starts after a short countdown: click into the game window meanwhile. "
                                f"Or press {hk_show(HOTKEYS['start'])} in the game to start at once.")
        self.pause_btn = ttk.Button(ctl, text=f"Pause ({hk_show(HOTKEYS['pause'])})", style="Pause.TButton",
                                    command=self.toggle_pause, state="disabled")
        self.pause_btn.pack(side="left", fill="x", expand=True, padx=(0, 5))
        self.stop_btn = ttk.Button(ctl, text=f"■ Stop ({hk_show(HOTKEYS['stop'])})", style="Stop.TButton",
                                   command=self.stop, state="disabled")
        self.stop_btn.pack(side="left", fill="x", expand=True)
        Tooltip(self.stop_btn, f"Stops the run. {hk_show(HOTKEYS['stop'])} works from the game too, "
                               "and so does moving the mouse into a screen corner.")
        diag = tk.Frame(left, bg=BG)
        diag.pack(fill="x", pady=(8, 0))
        for i, (text, tip, cmd) in enumerate((
                ("Test positions", "Moves the mouse to the Chaos Orb, then the item. No clicks.", self.test_positions),
                ("Test read", "Copies the item and shows which of your stats it has. Nothing is used.", self.test_read),
                ("Copy log", "Copies the log to your clipboard.", self.copy_log),
                ("Save", "Saves positions, stats and options. Also saved when you close.", self._save_config))):
            b = ttk.Button(diag, text=text, command=cmd)
            b.grid(row=i // 2, column=i % 2, sticky="ew", padx=(0, 6) if i % 2 == 0 else 0, pady=(0, 6))
            Tooltip(b, tip)
        diag.columnconfigure(0, weight=1)
        diag.columnconfigure(1, weight=1)

        # right column
        right = tk.Frame(root, bg=BG)
        right.grid(row=1, column=1, sticky="nsew")
        right.columnconfigure(0, weight=1)
        right.rowconfigure(2, weight=1)

        c3, f3 = self._card(right, "TARGET STATS")
        c3.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        f3.columnconfigure(0, weight=1)
        self.rxg = {"chaos": RegexGoal(self, f3, "chaos")}
        f3 = self.rxg["chaos"].stats
        self.class_lbl = tk.Label(f3, text="", bg=CARD, fg=TEXT, font=("Segoe UI Semibold", 11), anchor="w")
        self.class_lbl.grid(row=1, column=0, columnspan=3, sticky="w")
        self.target_box = tk.Frame(f3, bg=CARD)
        self.target_box.grid(row=2, column=0, columnspan=3, sticky="ew", pady=(6, 4))
        self.est_lbl = tk.Label(f3, text="", bg=CARD, fg=ACCENT, font=("Segoe UI Semibold", 10), anchor="w")
        self.est_lbl.config(justify="left")
        self.est_lbl.grid(row=4, column=0, columnspan=3, sticky="w", pady=(2, 10))
        self._fit_wrap(self.est_lbl)
        self.est_tip = Tooltip(self.est_lbl, "")
        brow = ttk.Frame(f3, style="Card.TFrame")
        brow.grid(row=5, column=0, columnspan=3, sticky="ew")
        b = ttk.Button(brow, text="Choose stats...", style="Accent.TButton", command=self.open_picker)
        b.pack(side="left")
        Tooltip(b, "The T1/T2 list for your item type, with odds and roll cost. Pick 1 to 10 stats.")
        nrow = ttk.Frame(brow, style="Card.TFrame")
        nrow.pack(side="right")
        ttk.Label(nrow, text="Stop at", style="Muted.TLabel").pack(side="left", padx=(0, 6))
        self.need_box = ttk.Combobox(nrow, width=3, state="readonly", textvariable=self.vars["need"])
        self.need_box.pack(side="left")
        self.need_box.bind("<<ComboboxSelected>>", lambda e: (self._refresh_targets(), self.update_estimate(),
                                                                  self._pl_show_target()))
        self.need_lbl = ttk.Label(nrow, text="", style="Muted.TLabel")
        self.need_lbl.pack(side="left", padx=(6, 0))
        Tooltip(self.need_box, "1 = stop when any one of your stats rolls. 2 or 3 = they must all be on the item "
                               "at once.")
        self._refresh_targets()

        self.views["chaos"] = self._status_card(right, 1, ("Chaos used", "Chaos / min", "Elapsed"))
        self.views["chaos"].update(self._log_card(right, 2))
        self.views["chaos"].update(start_btn=self.start_btn, pause_btn=self.pause_btn, stop_btn=self.stop_btn)

    def _status_card(self, parent, row, stat_names):
        c, f = self._card(parent, "LIVE STATUS")
        c.grid(row=row, column=0, sticky="ew", pady=(0, 12))
        for i in range(len(stat_names)):
            f.columnconfigure(i, weight=1)
        v = {}
        v["status_lbl"] = tk.Label(f, text="IDLE", bg=CARD, fg=MUTED, font=("Segoe UI Semibold", 20), anchor="w")
        v["status_lbl"].grid(row=1, column=0, columnspan=len(stat_names), sticky="w")
        v["detail_lbl"] = self._fit_wrap(ttk.Label(f, text="Ready.", style="Muted.TLabel", wraplength=grown(300), justify="left"), 14)
        v["detail_lbl"].grid(row=2, column=0, columnspan=len(stat_names), sticky="w", pady=(0, 8))
        v["stats"] = [self._stat(f, 3, i, n) for i, n in enumerate(stat_names)]
        v["progress"] = ttk.Progressbar(f, mode="determinate", maximum=100)
        v["progress"].grid(row=5, column=0, columnspan=len(stat_names), sticky="ew", pady=(10, 0))
        return v

    def _log_card(self, parent, row, title="LAST ITEM  /  LOG"):
        c, f = self._card(parent, title)
        c.grid(row=row, column=0, sticky="nsew")
        f.columnconfigure(0, weight=1)
        f.columnconfigure(1, weight=1)
        f.rowconfigure(1, weight=1)
        v = {"item_box": self._textbox(f, 1, 0), "log_box": self._textbox(f, 1, 1)}
        for tag, color in (("muted", MUTED), ("green", GREEN), ("red", RED), ("gold", ACCENT), ("blue", BLUE)):
            v["log_box"].tag_config(tag, foreground=color)
        return v

    # which tab's panels messages go to
    def _visible_kind(self):
        try:
            tab = self.tabs.index(self.tabs.select())
        except Exception:
            tab = 0
        try:
            name = self.tabs.tab(tab, "text").strip()
        except Exception:
            name = ""
        return {"Chaos spam": "chaos", "Transmute & Augment": "ta", "Waystone roller": "wr", "Custom route": "pl",
                "Stash scanner": "sc", "Stash sweep": "sc", "Forgemaster's Bench": "bn"}.get(
            name, self.run_kind or self.work_kind)

    def _view(self, kind=None):
        kind = kind or (self.run_kind if self._running() or self._countdown_job else None) or self._visible_kind()
        return self.views.get(kind) or self.views.get("chaos")

    # =====================================================================
    # Stash scanner tab
    # =====================================================================
    SC_MODES = (("inventory", "Inventory"), ("stash", "Stash tab"), ("quad", "Quad stash tab"))
    SC_COLS = (("cell", "Cell", 52), ("cls", "Item type", 110), ("name", "Name", 130), ("base", "Base", 140),
               ("rarity", "Rarity", 60),
               ("ilvl", "iLvl", 44), ("t1", "T1", 36), ("t2", "T2", 36), ("open", "Open", 56), ("top", "Best mods", 420))

    def _build_sc_tab(self):
        if SAFE:
            return self._build_sw_tab()
        root = self._tab("Stash scanner")
        root.columnconfigure(0, weight=0)
        root.columnconfigure(1, weight=1)
        head = tk.Frame(root, bg=BG)
        head.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 14))
        self._head(head, "Stash scanner", "Reads every item in a tab and finds the ones worth keeping. Nothing is clicked.")
        left = tk.Frame(root, bg=BG)
        left.grid(row=1, column=0, sticky="ns", padx=(0, 14))

        c0, f0 = self._card(left, "WHERE")
        c0.pack(fill="x", pady=(0, 12))
        for i, (key, text) in enumerate(self.SC_MODES):
            ttk.Radiobutton(f0, text=text, value=key, variable=self.vars["sc_mode"],
                            command=self._sc_mode_changed).grid(row=1, column=i, sticky="w", padx=(0, 12))
        self.sc_pos_frame = ttk.Frame(f0, style="Card.TFrame")
        self.sc_pos_frame.grid(row=2, column=0, columnspan=3, sticky="ew", pady=(8, 0))

        self._sc_keepers_card(left)
        ctl = tk.Frame(left, bg=BG)
        ctl.pack(fill="x")
        v = {}
        v["start_btn"] = ttk.Button(ctl, text=f"▶ Scan ({hk_show(HOTKEYS['start'])})", style="Start.TButton",
                                    command=lambda: self.start(kind="sc"))
        v["start_btn"].pack(side="left", fill="x", expand=True, padx=(0, 5))
        Tooltip(v["start_btn"], "Starts after the countdown: open the stash tab in the game meanwhile.")
        v["pause_btn"] = ttk.Button(ctl, text=f"Pause ({hk_show(HOTKEYS['pause'])})", style="Pause.TButton",
                                    command=self.toggle_pause, state="disabled")
        v["pause_btn"].pack(side="left", fill="x", expand=True, padx=(0, 5))
        v["stop_btn"] = ttk.Button(ctl, text=f"■ Stop ({hk_show(HOTKEYS['stop'])})", style="Stop.TButton",
                                   command=self.stop, state="disabled")
        v["stop_btn"].pack(side="left", fill="x", expand=True)

        right = tk.Frame(root, bg=BG)
        right.grid(row=1, column=1, sticky="nsew")
        right.columnconfigure(0, weight=1)
        self.sc_grid_card, gf = self._card(right, "CELLS")
        self.sc_grid_card.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        self.sc_grid = CellGrid(self, gf, self.sc_cells, lambda: self.vars["sc_mode"].get(),
                                legend=(("Chosen", "sel"), ("Reading", "work"), ("Keeper", "hit"), ("Item", "miss"),
                                        ("Empty", "skip"), ("Not used", "off")))
        self._sc_results_card(right, 1)
        self._sc_best_card(right, 2)
        v.update(self._status_card(right, 3, ("Cells", "Items", "Keepers", "Elapsed")))
        v.update(self._log_card(right, 4))
        self.views["sc"] = v
        self._sc_mode_changed(first=True)

    def _sc_keepers_card(self, left):
        c1, f1 = self._card(left, "KEEPERS")
        c1.pack(fill="x", pady=(0, 12))
        ttk.Label(f1, text="Item type").grid(row=1, column=0, sticky="w", pady=3)
        classes = ["Any"] + sorted(self.affixes.classes)
        if not self.vars["sc_cls"].get():
            self.vars["sc_cls"].set("Any")
        cb = ttk.Combobox(f1, textvariable=self.vars["sc_cls"], values=classes, state="readonly", width=18)
        cb.grid(row=1, column=2, columnspan=5, sticky="e", padx=(20, 0))
        Tooltip(cb, "Only items of this type can be keepers. Every item is still listed.")
        self._spin_row(f1, 2, "At least T1 mods", "sc_min_t1", 0, 6, 1,
                       "A rare or magic item with this many tier 1 mods (or more) is marked as a keeper.")
        tipped(f1, ttk.Checkbutton, "Also marks items with two or more top-tier stats that players want on that item type, and room to add more "
                                    "(the built-in lists of the Appraise page).", text="And what's worth crafting on",
               variable=self.vars["sc_craft"]).grid(row=3, column=0, columnspan=6, sticky="w", pady=(6, 0))
        for key in ("sc_cls", "sc_min_t1", "sc_craft"):
            self.vars[key].trace_add("write", lambda *a: self._sc_rejudge())

    def _sc_results_card(self, right, row):
        c3, f3 = self._card(right, "RESULTS")
        c3.grid(row=row, column=0, sticky="ew", pady=(0, 12))
        f3.columnconfigure(0, weight=1)
        bar = ttk.Frame(f3, style="Card.TFrame")
        bar.grid(row=1, column=0, sticky="ew", pady=(0, 8))
        self.sc_only_keep = tk.BooleanVar(value=False)
        ttk.Checkbutton(bar, text="Keepers only", variable=self.sc_only_keep,
                        command=self._sc_refill).pack(side="left")
        for text, tip, cmd in (("Search text", "Copies a stash search text that lights up the keepers in the game "
                                "(by item name): paste it into the stash search box. More keepers than fit in one: press again for the "
                                "next text.", self._sc_search_text),
                               ("Price check keepers", "Opens one trade search per keeper, best first (up to 10, "
                                "a couple of seconds apart).", self._sc_price_keepers),
                               ("Copy list", "Copies the list as text (tab-separated: pastes into a spreadsheet).",
                                self._sc_copy)):
            b = ttk.Button(bar, text=text, command=cmd)
            b.pack(side="right", padx=(8, 0))
            Tooltip(b, tip)
        low = ttk.Frame(f3, style="Card.TFrame")
        low.grid(row=4, column=0, columnspan=2, sticky="w", pady=(8, 0))
        ttk.Label(low, text="Chosen item", style="Muted.TLabel").pack(side="left", padx=(0, 10))
        for text, tip, cmd in (("Open in Item check", "Shows the chosen item's mods on the Item check tab.",
                                self._sc_open),
                               ("Price check", "Opens a trade search for the chosen item.", self._sc_price)):
            b = ttk.Button(low, text=text, command=cmd)
            b.pack(side="left", padx=(0, 8))
            Tooltip(b, tip)
        tv = ttk.Treeview(f3, columns=[c[0] for c in self.SC_COLS], show="headings", height=12, selectmode="browse")
        for key, title, width in self.SC_COLS:
            tv.heading(key, text=title, command=lambda k=key: self._sc_sort(k))
            tv.column(key, width=round(width * ui_scale(self)), stretch=key == "top", anchor="w")
        tv.tag_configure("keep", foreground=GREEN)
        tv.grid(row=2, column=0, sticky="ew")
        sb = ttk.Scrollbar(f3, orient="vertical", command=tv.yview)
        sb.grid(row=2, column=1, sticky="ns")
        xb = ttk.Scrollbar(f3, orient="horizontal", command=tv.xview)    # more columns than fit: scroll sideways
        xb.grid(row=3, column=0, sticky="ew")
        tv.configure(yscrollcommand=sb.set, xscrollcommand=xb.set)
        tv.bind("<Double-1>", lambda e: self._sc_open())
        self.sc_tree = tv
        self.sc_sort_key = ("t1", True)

    # ---------- the best to craft on, and what the market says about them ----------
    SC_ASK = 3                                   # how many items one click asks the market about

    def _sc_best_card(self, right, row):
        c, f = self._card(right, "BEST TO CRAFT ON")
        c.grid(row=row, column=0, sticky="ew", pady=(0, 12))
        f.columnconfigure(0, weight=1)
        bar = ttk.Frame(f, style="Card.TFrame")
        bar.grid(row=1, column=0, sticky="ew")
        self.sc_ask_btn = ttk.Button(bar, text=f"Ask the market about the best {self.SC_ASK}", command=self._sc_ask)
        self.sc_ask_btn.pack(side="right", padx=(12, 0))
        Tooltip(self.sc_ask_btn, "Appraises them one after the other: what finishing each one costs and what it sells for. Up to 5 searches on the "
                                 "trade site per item, nothing else.")
        side = tk.Frame(bar, bg=CARD)
        side.pack(side="left", fill="x", expand=True)
        self.sc_best_note = tk.Label(side, text="", bg=CARD, fg=MUTED, font=("Segoe UI", 9), anchor="w", justify="left", wraplength=grown(300))
        self.sc_best_note.pack(fill="x")
        self._fit_wrap(self.sc_best_note)
        self.sc_best_box = tk.Frame(f, bg=CARD)
        self.sc_best_box.grid(row=2, column=0, sticky="ew")
        self.sc_best_box.columnconfigure(0, weight=1)
        self.sc_queue = []
        self._sc_best_fill()

    def _sc_best_fill(self, note=""):
        box = self.__dict__.get("sc_best_box")
        if box is None:
            return
        for w in box.winfo_children():
            w.destroy()
        picks = TL.craft_picks(self.sc_rows)
        self.sc_ask_btn.config(state="normal" if picks and not self.sc_queue and not self.ap_busy else "disabled")
        self.sc_best_note.config(text=note or ("Picked by the built-in lists of what players want, without prices." if picks else
                                               "Items with top-tier stats that players want, and room to add more, show up here."))
        for i, row in enumerate(picks):
            fr = tk.Frame(box, bg=CARD)
            fr.grid(row=i, column=0, sticky="ew", pady=(10, 0))
            fr.columnconfigure(0, weight=1)
            left = tk.Frame(fr, bg=CARD)                      # a frame of its own: the lines wrap at the button beside it
            left.grid(row=0, column=0, sticky="new")
            tk.Label(left, text=", ".join(x for x in dict.fromkeys((row.get("name"), row.get("base"))) if x), bg=CARD, fg=TEXT,
                     font=("Segoe UI Semibold", 10), anchor="w").pack(fill="x")
            for text, color in ((row.get("why", ""), MUTED), self._sc_market(row)):
                if text:
                    lbl = tk.Label(left, text=text, bg=CARD, fg=color, font=("Segoe UI", 9), anchor="w", justify="left", wraplength=grown(300))
                    lbl.pack(fill="x")
                    self._fit_wrap(lbl)
            out = row.get("market")
            ttk.Button(fr, text="Details" if out and out.get("job") else "Appraise", command=lambda r=row: self._sc_details(r)).grid(
                row=0, column=1, sticky="ne", padx=(12, 0))

    def _sc_market(self, row):
        """(one line, its colour): what the market said about a scanned item; ("", MUTED) while it wasn't asked."""
        out = row.get("market")
        if out is None:
            return "", MUTED
        if not out.get("finishes"):
            err = (out.get("error") or "").replace("Unknown: ", "")
            return "Unknown: " + (err[:1].lower() + err[1:] if err else "nothing came back."), MUTED
        fin = min(out["finishes"], key=AP.finish_order)
        key, why = fin["verdict"]
        if key == "unknown" or fin.get("cost") in (None, float("inf")) or fin.get("unknown") or fin.get("sell") is None:
            return f"{AP.VERDICT_TEXT[key]}: {why}.", self.AP_COL[key]
        value = fin.get("value") or 0.0
        text = f"{self._g_money(max(0.0, fin['cost'] - value))} of crafting" + (
            f" (bad luck: {self._g_money(max(0.0, fin['bad'] - value))})" if fin.get("bad") is not None else " (bad luck: very swingy)") + (
            f" on an item worth {self._g_money(value)}" if value else "")
        return (f"{AP.VERDICT_TEXT[key]}: {text}; a finished one sells for {self._g_money(fin['sell'])}, {fin['sellers']} "
                f"seller{'s' if fin['sellers'] != 1 else ''}."), self.AP_COL[key]

    def _sc_details(self, row):
        """The Appraise page for a scanned item: what the market said, or a new question."""
        out = row.get("market")
        if not (out and out.get("job")) or self.ap_busy:
            self._ap_start(row["text"])
            return
        self.tabs.select(self.appraise_tab_index)
        self._ap_draw_item(out["job"]["info"], row["text"])
        self.ap_hint.config(text=row.get("why", ""), fg=self.AP_HINT_COL.get(row.get("level"), MUTED))
        self._ap_show(out)

    def _sc_ask(self):
        """Appraise the best few, one after the other."""
        if self.ap_busy or self.sc_queue:
            return
        if not self._g_prices():
            self._sc_best_fill("Prices aren't loaded yet: click Load prices on the Craft planner first.")
            return
        self.sc_queue = TL.craft_picks(self.sc_rows, self.SC_ASK)
        self._sc_ask_next()

    def _sc_ask_next(self, stop=""):
        if stop:
            self.sc_queue = []
        if not self.sc_queue:
            self._sc_best_fill(stop or "Done. Every number is an estimate.")
            return
        row = self.sc_queue.pop(0)
        job, why = self._ap_plan(AX.analyze_item(row["text"], self.affixes, self.pool, self.extra), row["text"])[1:]
        if job is None:
            row["market"] = {"error": why, "finishes": []}
            return self._sc_ask_next()

        def show(out):
            self.ap_busy = False
            self.ap_btn.state(["!disabled"])
            row["market"] = out
            self._sc_ask_next(out["error"] if "busy" in (out.get("error") or "") else "")

        def say(text):
            self.sc_best_note.config(text=f"{row.get('name') or row.get('base')}: {text[:1].lower() + text[1:]}")
        self.ap_busy = True
        self.ap_btn.state(["disabled"])
        self._sc_best_fill(f"{row.get('name') or row.get('base')}: asking the trade site what sells...")
        self.sc_ask_btn.config(state="disabled")
        threading.Thread(target=self._ap_work, args=(job, dict(self._g_prices()), show, say), daemon=True).start()

    # ---------- Safe: the sweep (the player copies, the app remembers) ----------
    def _build_sw_tab(self):
        self.sw_on = False
        root = self._tab("Stash sweep")
        root.columnconfigure(0, weight=0)
        root.columnconfigure(1, weight=1)
        head = tk.Frame(root, bg=BG)
        head.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 14))
        self._head(head, "Stash sweep", "Copy the items of a tab, one by one. One search then lights up the ones worth keeping.")
        left = tk.Frame(root, bg=BG)
        left.grid(row=1, column=0, sticky="ns", padx=(0, 14))
        c0, f0 = self._card(left, "THE SWEEP")
        c0.pack(fill="x", pady=(0, 12))
        f0.columnconfigure(0, weight=1)
        for i, text in enumerate(("1. Press Start.", f"2. In the game, point at each item and press {COPY_NAME}. The answer shows at your mouse.",
                                  "3. Press Done, and paste the search in the stash search box.")):
            lbl = tk.Label(f0, text=text, bg=CARD, fg=TEXT, font=("Segoe UI", 10), anchor="w", justify="left", wraplength=grown(300))
            lbl.grid(row=1 + i, column=0, columnspan=2, sticky="ew", pady=(0, 6))
            self._fit_wrap(lbl)
        self.sw_btn = ttk.Button(f0, text="▶ Start", style="Start.TButton", command=self._sw_toggle)
        self.sw_btn.grid(row=5, column=0, sticky="ew", pady=(6, 0), padx=(0, 6))
        b = ttk.Button(f0, text="New tab", command=self._sw_clear)
        b.grid(row=5, column=1, sticky="ew", pady=(6, 0))
        Tooltip(b, "Forgets the items it has read, for the next stash tab.")
        self.sw_note = tk.Label(f0, text="", bg=CARD, fg=MUTED, font=("Segoe UI", 9), anchor="w", justify="left", wraplength=grown(300))
        self.sw_note.grid(row=7, column=0, columnspan=2, sticky="ew", pady=(10, 0))
        b = ttk.Button(f0, text="Copy the search", command=self._sc_search_text)
        b.grid(row=6, column=0, columnspan=2, sticky="ew", pady=(6, 0))
        Tooltip(b, "The stash search that lights up the keepers. More of them than fit in one search: press again for the next.")
        self._fit_wrap(self.sw_note)
        self._sc_keepers_card(left)
        right = tk.Frame(root, bg=BG)
        right.grid(row=1, column=1, sticky="nsew")
        right.columnconfigure(0, weight=1)
        self._sc_results_card(right, 0)
        self.sc_tree.heading("cell", text="No.")
        self._sc_best_card(right, 1)
        v = self._status_card(right, 2, ("Items", "Keepers"))
        v.update(self._log_card(right, 3))
        self.views["sc"] = v

    def _sw_toggle(self):
        self.sw_on = not self.sw_on
        self._helper_look()
        self.sw_btn.config(text="■ Done" if self.sw_on else "▶ Start", style="Stop.TButton" if self.sw_on else "Start.TButton")
        if self.sw_on:
            self.sw_note.config(text=f"Listening. Copy the items with {COPY_NAME}.", fg=GREEN)
            self._set_status("LISTENING", GREEN, f"Point at an item in the game and press {COPY_NAME}.", kind="sc")
            return
        if not self.sc_rows:
            self.sw_note.config(text="No items were read.", fg=MUTED)
            self._set_status("IDLE", MUTED, "No items were read.", kind="sc")
            return
        self._sc_search_text()

    def _sw_clear(self):
        self.sw_on = False
        self._helper_look()
        self.sc_rows = []
        self._sc_refill()
        self._sc_best_fill()
        self._sw_count()
        self.sw_btn.config(text="▶ Start", style="Start.TButton")
        self.sw_note.config(text="", fg=MUTED)
        self._set_status("IDLE", MUTED, "Ready.", kind="sc")

    def _sw_count(self):
        for lbl, n in zip(self._view("sc")["stats"], (len(self.sc_rows), sum(1 for r in self.sc_rows if r["keep"]))):
            lbl.config(text=str(n))

    def _sw_read(self, text):
        """An item the player copied while the sweep is on."""
        if "Rarity:" not in (text or ""):
            return
        if any(r["text"] == text for r in self.sc_rows):
            self._tag("Already read", MUTED)
            return
        row = self._sc_judge(AX.analyze_item(text, self.affixes, self.pool, self.extra), text, self._sc_rules())
        row.update(cell=str(len(self.sc_rows) + 1), r=0, c=0)
        self._sc_add_row(row)
        self._sw_count()
        self._sc_best_fill()
        why = f"{row['t1']} T1" if row["t1"] else "worth crafting on"
        if row["level"] == "look" and row["t1"]:
            why += ", worth crafting on"
        n = len(self.sc_rows)
        if row["keep"]:
            self._tag(f"Keeper: {why}  ·  {n} read", GREEN)
            self._say("Keeper.")
        else:
            self._tag(f"No  ·  {n} read", MUTED)

    def _tag(self, text, color):
        """One short line at the mouse, for a moment."""
        old = self.__dict__.get("_tag_win")
        if old is not None:
            try:
                old.destroy()
            except Exception:
                pass
        pop = self._tag_win = tk.Toplevel(self)
        pop.wm_overrideredirect(True)
        try:
            pop.attributes("-topmost", True)
        except Exception:
            pass
        s = ui_scale(self)
        tk.Label(pop, text=text, bg=CARD, fg=color, font=("Segoe UI Semibold", 11), padx=10, pady=5, highlightthickness=1,
                 highlightbackground=color).pack()
        pop.update_idletasks()
        x, y = self.winfo_pointerx() + round(18 * s), self.winfo_pointery() + round(22 * s)
        pop.wm_geometry(f"+{x}+{y}")
        pop.after(1400, pop.destroy)

    # ---------- keepers ----------
    def _sc_judge(self, res, text, rule):
        """A result row for an analysed item: keeper or not (rule: _sc_rules), and what the built-in lists say about crafting on it."""
        try:
            hint = self._ap_hint(res, text) or {}
        except Exception as e:                       # a mod the lists can't read is no reason to lose the item
            log_error("scan", type(e), e, e.__traceback__)
            hint = {}
        row = TL.scan_row(res, rule["min_t1"], rule["cls"])
        raw = self._raw(text)
        if raw is not text:                          # the stash search in the game needs the name it has there
            row["name"] = next((ln.strip() for ln in raw.splitlines()[2:] if ln.strip()), row["name"])
        row.update(text=text, res=res, level=hint.get("level", ""), why=hint.get("text", ""), wants=[t for _l, _x, t in hint.get("wanted", ())],
                   room=sum(AP.rare_room(res).values()))
        row["keep"] = row["keep"] or bool(rule.get("craft") and row["level"] == "look" and rule["cls"] in ("", row["cls"]))
        return row

    def _sc_rules(self):
        """The KEEPERS card, read on the main thread."""
        cls = self.vars["sc_cls"].get()
        return {"min_t1": self._num("sc_min_t1", 0, 6), "cls": "" if cls == "Any" else cls, "craft": bool(self.vars["sc_craft"].get())}

    def _sc_rejudge(self):
        """The rules changed: the items that were read already get a new verdict, nothing has to be read again."""
        try:
            rule = self._sc_rules()
        except (ValueError, tk.TclError):            # a number that is being typed
            return
        if self._running() or not self.__dict__.get("sc_tree"):
            return
        for r in self.sc_rows:
            if r.get("res"):
                r["keep"] = self._sc_judge(r["res"], r["text"], rule)["keep"]
        self._sc_refill()
        if SAFE:
            self._sw_count()

    def _sc_mode_changed(self, first=False):
        mode = self.vars["sc_mode"].get()
        if mode not in TA_GRIDS:
            mode = "stash"
            self.vars["sc_mode"].set(mode)
        f = self.sc_pos_frame
        for w in f.winfo_children():
            w.destroy()
        name = dict(TA_MODES)[mode].lower()
        self._pos_row(f, 0, "Top-left cell", f"{mode}_x1", f"{mode}_y1",
                      f"The centre of the top-left cell of your {name} (shared with the other tabs).")
        self._pos_row(f, 1, "Bottom-right", f"{mode}_x2", f"{mode}_y2",
                      f"The centre of the bottom-right cell of your {name}.")
        self.sc_grid.draw()
        if not first:
            self._save_config(quiet=True)

    def _sc_cells_xy(self):
        mode = self.vars["sc_mode"].get()
        cols, rows = TA_GRIDS[mode]
        x1, y1, x2, y2 = (self._num(f"{mode}_{k}") for k in ("x1", "y1", "x2", "y2"))
        px = (x2 - x1) / (cols - 1) if cols > 1 else 0
        py = (y2 - y1) / (rows - 1) if rows > 1 else 0
        return [(r, c, int(round(x1 + c * px)), int(round(y1 + r * py)))
                for r in range(rows) for c in range(cols) if (r, c) in self.sc_grid.selected(mode)]

    def _sc_ready_check(self):
        if INPUT_ERROR:
            self._log(INPUT_ERROR, RED, kind="sc")
            return False
        mode = self.vars["sc_mode"].get()
        if any(self._num(f"{mode}_{k}") <= 0 for k in ("x1", "y1", "x2", "y2")):
            self._set_status("NO POSITIONS", RED, "Pick the top-left and bottom-right cells first.", kind="sc")
            return False
        if not self.sc_grid.selected(mode):
            self._set_status("NO CELLS", RED, "Choose the cells to scan on the grid.", kind="sc")
            return False
        return True

    def _sc_launch(self):
        cfg = self._waits()
        cfg["dry_run"] = False
        cfg.update(self._sc_rules())
        cells = self._sc_cells_xy()
        self.stop_event.clear()
        self.pause_event.clear()
        self.sc_stats = {"cells": 0, "items": 0, "keep": 0, "total": len(cells)}
        self.sc_rows = []
        self.sc_tree.delete(*self.sc_tree.get_children())
        self.sc_grid.state = {}
        self.sc_grid.draw()
        self.run_started = time.time()
        self._view("sc")["progress"].config(value=0)
        self._run_buttons(True)
        self._log(f"Scan started: {len(cells)} cell(s).", ACCENT, kind="sc")
        self.worker = threading.Thread(target=self._sc_run, args=(cfg, cells), daemon=True)
        self.worker.start()

    def _sc_run(self, cfg, cells):
        """Hover each cell and copy (no clicks). An item bigger than one cell is read once."""
        q = self.q
        seen, kept = {}, {}                  # cell -> text; text -> keeper?
        n = items = keep = 0
        result = ("STOPPED", ACCENT, "Stopped.")
        try:
            for r, c, x, y in cells:
                self._wait_if_paused()
                q.put(("wcell_sc", r, c, "work"))
                text = self._copy_at(x, y, cfg, quick=True)
                n += 1
                if not text:
                    q.put(("wcell_sc", r, c, "skip"))
                elif TL.same_item((r, c), text, seen):
                    seen[(r, c)] = text
                    q.put(("wcell_sc", r, c, "hit" if kept.get(text) else "miss"))
                else:
                    seen[(r, c)] = text
                    res = AX.analyze_item(text, self.affixes, self.pool, self.extra)
                    row = self._sc_judge(res, text, cfg)
                    row.update(cell=f"{c + 1},{r + 1}", r=r, c=c)
                    items += 1
                    keep += row["keep"]
                    kept[text] = row["keep"]
                    q.put(("sc_row", row))
                    q.put(("wcell_sc", r, c, "hit" if row["keep"] else "miss"))
                q.put(("sc_stats", {"cells": n, "items": items, "keep": keep}))
            result = ("SCAN DONE", ACCENT, f"{items} item(s) in {n} cell(s), {keep} keeper(s).")
        except _Stopped:
            result = ("STOPPED", ACCENT, f"Stopped by you after {n} cell(s).")
        except Exception as e:
            if pyautogui and isinstance(e, pyautogui.FailSafeException):
                result = ("ABORTED", RED, "Mouse moved into a screen corner: scan aborted.")
            else:
                result = ("ERROR", RED, went_wrong(e))
        finally:
            q.put(("sc_done",) + result)

    def _sc_update_stats(self):
        v = self._view("sc")
        st = self.sc_stats
        cells, items, keep, tm = v["stats"]
        cells.config(text=str(st.get("cells", 0)))
        items.config(text=str(st.get("items", 0)))
        keep.config(text=str(st.get("keep", 0)))
        if self.run_started:
            secs = max(1, int(time.time() - self.run_started))
            tm.config(text=f"{secs // 60}:{secs % 60:02d}")
        v["progress"].config(value=min(100, st.get("cells", 0) * 100 / max(1, st.get("total", 1))))

    def _sc_add_row(self, row):
        self.sc_rows.append(row)
        if self.sc_only_keep.get() and not row["keep"]:
            return
        self._sc_insert(row)

    def _sc_insert(self, row):
        vals = [row.get(k) if row.get(k) is not None else "" for k, _t, _w in self.SC_COLS]
        self.sc_tree.insert("", "end", iid=str(id(row)), values=vals, tags=("keep",) if row["keep"] else ())

    def _sc_refill(self):
        self.sc_tree.delete(*self.sc_tree.get_children())
        key, rev = self.sc_sort_key

        def k(r):
            v = r.get(key)
            return (0, v, "") if isinstance(v, (int, float)) and not isinstance(v, bool) else (1, 0, str(v or ""))
        for row in sorted(self.sc_rows, key=k, reverse=rev):
            if self.sc_only_keep.get() and not row["keep"]:
                continue
            self._sc_insert(row)

    def _sc_sort(self, key):
        k, rev = self.sc_sort_key
        self.sc_sort_key = (key, not rev if k == key else key in ("t1", "t2", "ilvl"))
        self._sc_refill()

    def _sc_selected(self):
        sel = self.sc_tree.selection()
        if not sel:
            self._set_status("CHOOSE AN ITEM", ACCENT, "Click an item in the list first.", kind="sc")
            return None
        return next((r for r in self.sc_rows if str(id(r)) == sel[0]), None)

    def _sc_open(self):
        row = self._sc_selected()
        if row:
            self.tabs.select(self.check_tab_index)
            self.check_text(row["text"])

    def _sc_price(self):
        row = self._sc_selected()
        if row:
            self.tabs.select(self.check_tab_index)
            self.check_text(row["text"])
            self.price_check()

    SC_PRICE_MAX = 10

    def _sc_search_text(self):
        parts = TL.keeper_searches(self.sc_rows, self._num("rx_limit", 20, 1000))
        note = self.sw_note.config if SAFE else lambda **k: None
        if not parts:
            text = f"No keepers in {len(self.sc_rows)} item(s)." if self.sc_rows else "No keepers to search for yet: " + (
                "copy some items first." if SAFE else "scan first.")
            self._set_status("NO KEEPERS", ACCENT, text, kind="sc")
            note(text=text, fg=ACCENT)
            return
        texts, last = [t for t, _n in parts], self.__dict__.get("_sc_part")
        i = (last[1] + 1) % len(texts) if last and last[0] == texts else 0        # pressed again: the next part
        self._sc_part = (texts, i)
        text, covered = parts[i]
        self._clip_put(text)
        said = (f"{covered} keeper{'s' if covered != 1 else ''}: the search is copied. Paste it into the stash search box." if len(parts) == 1 else
                f"Search {i + 1} of {len(parts)} is copied, for {covered} of {sum(n for _t, n in parts)} keepers. Paste it into the stash search box. "
f"{'Copy the search' if SAFE else 'Search text'} gives you the next one.")
        self._set_status("COPIED", GREEN, said, kind="sc")
        note(text=said, fg=GREEN)
        self._log(f"Search text ({len(text)} characters): {text}", BLUE, kind="sc")

    def _sc_price_keepers(self):
        keep = sorted((r for r in self.sc_rows if r["keep"]), key=lambda r: (-r["t1"], -r["t2"]))
        if not keep:
            self._set_status("NO KEEPERS", ACCENT, "No keepers to price yet: scan first.", kind="sc")
            return
        keep = keep[:self.SC_PRICE_MAX]
        self._set_status("PRICE CHECK", BLUE, f"Opening {len(keep)} trade search(es), {self.PRICE_GAP_S:.0f} s "
                                              "apart...", kind="sc")
        self.price_check([r["text"] for r in keep])

    def _sc_copy(self):
        lines = ["\t".join(t for _k, t, _w in self.SC_COLS) + "\tKeeper"]
        for r in self.sc_rows:
            if self.sc_only_keep.get() and not r["keep"]:
                continue
            lines.append("\t".join(str(r.get(k) if r.get(k) is not None else "") for k, _t, _w in self.SC_COLS)
                         + ("\tyes" if r["keep"] else "\t"))
        self._clip_put("\n".join(lines))
        self._set_status("COPIED", GREEN, f"{len(lines) - 1} item(s) copied.", kind="sc")

    # =====================================================================
    # Item check tab
    # =====================================================================
    def _build_check_tab(self):
        root = self._tab("Item check")
        root.columnconfigure(0, weight=1)
        head = tk.Frame(root, bg=BG)
        head.grid(row=0, column=0, sticky="ew", pady=(0, 14))
        self._head(head, "Item check", (f"Copy an item in the game with {COPY_NAME}: {hk_show(HOTKEYS['check'])} "
                                        f"shows its tiers, {hk_show(HOTKEYS['price'])} also prices it.") if SAFE else
                   (f"Hover an item in the game: {hk_show(HOTKEYS['check'])} shows its tiers, "
                    f"{hk_show(HOTKEYS['price'])} also prices it."))

        bar = tk.Frame(root, bg=BG)
        bar.grid(row=1, column=0, sticky="ew", pady=(0, 12))
        ttk.Button(bar, text="Read clipboard", style="Accent.TButton", command=self.check_clipboard).pack(side="left")
        tipped(bar, ttk.Button, "Opens the craft odds window for the item shown here: pick a currency and an omen "
                                "and see everything it can roll. In game: " + (f"copy an item with {COPY_NAME}, then press "
                                "the Craft odds key (F11, Hotkeys page)." if SAFE else "hover an item and press the "
                                "Craft odds key (F11, Hotkeys page)."), text="Craft odds",
               command=lambda: self.open_odds(getattr(self, "chk_text", "") or "")).pack(side="left", padx=(8, 0))
        tipped(bar, ttk.Button, "Is it worth crafting on? Checks the built-in stat lists, then the trade site (3-4 "
                                "searches) and the Craft planner, and says Worth crafting, A gamble, Not worth it or "
                                "Unknown.", text="Appraise",
               command=lambda: self._ap_start(getattr(self, "chk_text", "") or "")).pack(side="left", padx=(8, 0))
        ck = ttk.Checkbutton(bar, text="Show a popup at the mouse", variable=self.vars["check_popup"])
        ck.pack(side="left", padx=(14, 0))
        Tooltip(ck, f"When you press {hk_show(HOTKEYS['check'])} in the game, a small window with the tiers appears "
                    "next to the mouse for a few seconds.")
        ttk.Button(bar, text="Copy summary", command=self.copy_check).pack(side="right")
        pb = ttk.Button(bar, text="Price check", command=self.price_check)
        pb.pack(side="right", padx=(0, 8))
        Tooltip(pb, "Opens a search for items like this one on the official trade site in your browser: same base, "
                    "each stat at least the % below of this item's roll, cheapest first. Nothing is bought or "
                    "listed. Uses the league from the Craft planner prices (poe.ninja's current league).")
        sp = ttk.Spinbox(bar, textvariable=self.vars["trade_pct"], from_=50, to=100, increment=5, width=4)
        sp.pack(side="right", padx=(0, 4))
        ttk.Label(bar, text="Stats at least %", style="Muted.TLabel").pack(side="right", padx=(14, 6))
        self.chk_trade_note = tk.Label(head, text="", bg=BG, fg=MUTED, font=("Segoe UI", 9), anchor="w",
                                       justify="left", wraplength=grown(780))
        self.chk_trade_note.pack(anchor="w", pady=(4, 0))

        c1, f1 = self._card(root, "ITEM")
        c1.grid(row=2, column=0, sticky="ew", pady=(0, 12))
        f1.columnconfigure(0, weight=1)
        self.chk_title = tk.Label(f1, text="Nothing checked yet", bg=CARD, fg=TEXT, font=("Segoe UI Semibold", 13),
                                  anchor="w")
        self.chk_title.grid(row=1, column=0, sticky="w")
        self.chk_sub = tk.Label(f1, text="", bg=CARD, fg=MUTED, font=("Segoe UI", 9), anchor="w")
        self.chk_sub.grid(row=2, column=0, sticky="w")
        self.chk_sum = tk.Label(f1, text="", bg=CARD, fg=ACCENT, font=("Segoe UI Semibold", 10), anchor="w",
                                justify="left", wraplength=grown(760))
        self.chk_sum.grid(row=3, column=0, sticky="w", pady=(8, 0))
        self.chk_teach = tk.Frame(f1, bg=CARD)
        self.chk_teach.grid(row=4, column=0, sticky="w", pady=(8, 0))

        c2, f2 = self._card(root, "MODS")
        c2.grid(row=3, column=0, sticky="ew", pady=(0, 12))
        f2.columnconfigure(0, weight=1)
        self.chk_box = tk.Frame(f2, bg=CARD)
        self.chk_box.grid(row=1, column=0, sticky="ew")
        tk.Label(self.chk_box, text="Tiers show here: T1 is the best tier a mod can have on this base.", bg=CARD,
                 fg=MUTED, font=("Segoe UI", 10)).pack(anchor="w")
        self.wc_card, wcf = self._card(root, "WAYSTONE CHECK")
        wcf.columnconfigure(0, weight=1)
        self.wc_box = tk.Frame(wcf, bg=CARD)
        self.wc_box.grid(row=1, column=0, sticky="ew")
        self.wc_card.grid(row=6, column=0, sticky="ew", pady=(0, 12))
        self.wc_card.grid_remove()
        self.wc_last = None
        self.cr_card, crf = self._card(root, "WHAT CAN STILL ROLL")
        crf.columnconfigure(0, weight=1)
        self.cr_box = tk.Frame(crf, bg=CARD)
        self.cr_box.grid(row=1, column=0, sticky="ew")
        self.cr_card.grid(row=5, column=0, sticky="ew", pady=(0, 12))
        self.cr_card.grid_remove()
        self.cr_last = None
        self.vs_card, vf = self._card(root, "VS YOUR BUILD")
        vf.columnconfigure(0, weight=1)
        self.vs_calc = tk.Frame(vf, bg=CARD)
        self.vs_calc.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        self.vs_title = tk.Label(vf, text="", bg=CARD, fg=TEXT, font=("Segoe UI Semibold", 10), anchor="w")
        self.vs_title.grid(row=2, column=0, sticky="w")
        self.vs_box = tk.Frame(vf, bg=CARD)
        self.vs_box.grid(row=3, column=0, sticky="ew", pady=(6, 0))
        self.chk_last = None
        self.chk_lines = []

    WC_VERDICT = {"run": ("Run it", GREEN), "reroll": ("Reroll it", ORANGE), "skip": ("Don't run it", RED),
                  "as_is": ("Run it as it is", ACCENT)}

    def _wc_show(self, text, res):
        """Item check's WAYSTONE CHECK card: a waystone or tablet against your Search regex choices."""
        box, card = self.wc_box, self.wc_card
        for w in box.winfo_children():
            w.destroy()
        table = {"Waystones": "Waystones", "Tablet": "Tablet", "Tablets": "Tablet"}.get(res.get("item_class") or "")
        if not table or not getattr(self, "mapmods", None):
            self.wc_last = None
            card.grid_remove()
            return
        want, avoid, want_all, mins = self.rx_goal(table)
        r = TL.waystone_check(self.mapmods[table], text, want, avoid, want_all, mins)
        self.wc_last = r
        card.grid()
        label, col = self.WC_VERDICT.get(r["verdict"], ("No choices yet", MUTED))
        why = []
        if r["nogo"]:
            why.append(f"{len(r['nogo'])} no-go mod" + ("s" if len(r["nogo"]) > 1 else ""))
        if r["missing_want"]:
            why.append("no wanted mod" if not want_all else "a wanted mod is missing")
        names = {"rarity": "Item Rarity", "pack": "Pack Size", "waystones": "Waystone Drop Chance"}
        for k, v in r["short"].items():
            why.append(f"{names.get(k, k)} {v}% short")
        if r["corrupted"]:
            why.append("corrupted: it can't be changed")
        if r["verdict"] is None:
            why = [f"Mark your no-go and wanted mods on the Search regex page ({table}) and set minimums there."]
        head = tk.Frame(box, bg=CARD)
        head.pack(anchor="w", fill="x")
        tk.Label(head, text=label, bg=CARD, fg=col, font=("Segoe UI Semibold", 15)).pack(side="left")
        tk.Label(head, text="   " + "  ·  ".join(why), bg=CARD, fg=MUTED, font=("Segoe UI", 9)).pack(side="left")
        tot = r["totals"]
        tk.Label(box, text="  ·  ".join(f"{lbl} +{tot.get(k, 0)}%" for k, lbl in (
            ("rarity", "Item Rarity"), ("pack", "Pack Size"), ("waystones", "Waystone Drop Chance"),
            ("magic_rare", "Monster Rarity")) if k in tot) or "No reward totals on this item.",
                 bg=CARD, fg=TEXT, font=("Segoe UI", 10)).pack(anchor="w", pady=(6, 6))
        for x in r["lines"]:
            row = tk.Frame(box, bg=CARD)
            row.pack(fill="x", pady=1)
            mark, fg = {"nogo": ("✗ no-go", RED), "want": ("✓ wanted", GREEN)}.get(x["status"], ("", MUTED))
            tk.Label(row, text=mark, bg=CARD, fg=fg, font=("Segoe UI Semibold", 9), width=9, anchor="w").pack(side="left")
            tk.Label(row, text=x["text"][:90], bg=CARD, fg=RED if x["status"] == "nogo" else TEXT,
                     font=("Segoe UI", 9), anchor="w").pack(side="left")
        tk.Label(box, text="Your choices live on the Search regex page: click a mod once to want it, twice for no-go.",
                 bg=CARD, fg="#5f6570", font=("Segoe UI", 8), anchor="w").pack(anchor="w", pady=(8, 0))

    CR_SHOW = 8                # mods listed per open side before "+ N more"
    CR_OPTIONS = 8             # orbs / omens / essences listed before "+ N more"

    def _cr_show(self, text, res):
        """Item check's WHAT CAN STILL ROLL card: open slots, each orb that fits with its chance to finish the Craft
        planner's stats and cost per hit (estimates), the best next orb, and what can land in each side."""
        box, card = self.cr_box, self.cr_card
        for w in box.winfo_children():
            w.destroy()
        cls, base = res.get("item_class"), res.get("base")
        rarity = (res.get("rarity") or "").lower()
        pool_one = self.pool.with_rune(cls, base, res.get("rune", "")) if cls in self.pool.data else None
        if rarity not in ("normal", "magic", "rare") or not pool_one or cls in ("Waystones", "Tablets"):
            self.cr_last = None
            card.grid_remove()
            return
        if not res.get("advanced", True) and rarity != "normal":    # plain Ctrl+C: prefix or suffix is unknown
            self.cr_last = None
            card.grid()
            tk.Label(box, text=f"Copy the item with {COPY_NAME} (the advanced copy) to see what can still roll: "
                               "a plain copy doesn't say which mods are prefixes.", bg=CARD, fg=MUTED,
                     font=("Segoe UI", 9), anchor="w").pack(anchor="w")
            return
        item = OV.item_from(res, pool_one)
        item["corrupted"] = any(l.strip() == "Corrupted" for l in (text or "").splitlines())
        tg, need = self.odds_targets(cls)
        ids = [AX.target_ids(t) for t in tg]

        def price_of(o):
            if o["essence"]:
                p = self._g_price(o["essence"])
                if p is None:
                    return None
                if o["omen"]:
                    q = self._g_price(TL.OMEN_PRICE_NAME.get(o["omen"], ""))
                    return None if q is None else p + q
                return p
            price, missing = self._pl_price_div({"kind": o["kind"], "tier": o["tier"], "omen": o["omen"] or "None"})
            return price if price and not missing else None

        sr = OV.still_roll(item, pool_one, res.get("ilvl") or 82, self.extra.names, ids, need, price_of,
                           self._g_essences(), cls)
        self.cr_last = sr
        card.grid()
        cpd, epc = self._rates()
        op = sr["open"]
        tk.Label(box, text=f"Open: {op['prefix']} prefix  ·  {op['suffix']} suffix", bg=CARD, fg=TEXT,
                 font=("Segoe UI Semibold", 10), anchor="w").pack(anchor="w")
        if not sr["options"]:
            tk.Label(box, text=sr["why"], bg=CARD, fg=MUTED, font=("Segoe UI", 9), anchor="w").pack(anchor="w")
            return
        b = sr["best"]
        if not tg:
            line, col = "Pick stats for this item type in the Craft planner to see which orb is best.", MUTED
        elif b:
            note = self._price_note(b["name"])
            line = (f"Best next orb: {b['name']}  ·  {b['hit'] * 100:.1f}% to finish your stats  ·  about "
                    f"{PR.fmt_div(b['cost_per_hit'], cpd, epc)} per hit (estimate{', ' + note if note else ''})")
            col = GREEN
        elif any(o["hit"] for o in sr["options"]):
            line, col = "No prices yet for these orbs: press Load prices in the Craft planner.", ORANGE
        else:
            line, col = "One orb can't finish your stats from here: see the Craft planner for a route.", ORANGE
        tk.Label(box, text=line, bg=CARD, fg=col, font=("Segoe UI", 10), anchor="w", justify="left",
                 wraplength=grown(820)).pack(anchor="w", pady=(4, 8))
        if tg:
            tbl = tk.Frame(box, bg=CARD)
            tbl.pack(anchor="w", pady=(0, 10))
            for c, (h, w) in enumerate((("Orb, omen or essence (best first)", 52), ("Chance", 10),
                                        ("Cost per hit (est.)", 18))):
                tk.Label(tbl, text=h, bg=CARD, fg=MUTED, font=("Segoe UI", 8), width=w, anchor="w").grid(
                    row=0, column=c, sticky="w")
            shown = sr["options"][:self.CR_OPTIONS]
            for r, o in enumerate(shown, start=1):
                is_best = b is not None and o is b
                fg = GREEN if is_best else TEXT
                chance = "—" if not o["hit"] else f"{o['hit'] * 100:.1f}%"
                cost = "unknown" if o["cost_per_hit"] is None else PR.fmt_div(o["cost_per_hit"], cpd, epc)
                if not o["hit"]:
                    cost = "can't finish"
                for c, (v, w) in enumerate(((("★ " if is_best else "   ") + o["name"], 52), (chance, 10),
                                            (cost, 18))):
                    tk.Label(tbl, text=v, bg=CARD, fg=fg if c == 0 else (fg if o["hit"] else MUTED),
                             font=("Segoe UI", 9), width=w, anchor="w").grid(row=r, column=c, sticky="w")
            if len(sr["options"]) > len(shown):
                tk.Label(tbl, text=f"+ {len(sr['options']) - len(shown)} more (cheaper ones are listed first)",
                         bg=CARD, fg=MUTED, font=("Segoe UI", 8), anchor="w").grid(row=len(shown) + 1, column=0,
                                                                                    columnspan=3, sticky="w")
        kind, tier = sr["adds_with"] or ("", "")
        if kind:
            tk.Label(box, text=f"What one {OV.currency_name(kind, tier)} can put on (chance per use):", bg=CARD,
                     fg=MUTED, font=("Segoe UI", 9), anchor="w").pack(anchor="w")
            cols = tk.Frame(box, bg=CARD)
            cols.pack(fill="x", pady=(4, 0))
            for i, side in enumerate(("prefix", "suffix")):
                cols.columnconfigure(i, weight=1, uniform="cr")
                col_f = tk.Frame(cols, bg=CARD)
                col_f.grid(row=0, column=i, sticky="new", padx=(0, 16))
                rows = sr["adds"][side]
                affix_tag(col_f, side.title()).pack(anchor="w")
                if not rows:
                    tk.Label(col_f, text="no open slot" if not op[side] else "nothing can land",
                             bg=CARD, fg=MUTED, font=("Segoe UI", 9)).pack(anchor="w")
                for row in rows[:self.CR_SHOW]:
                    line = tk.Frame(col_f, bg=CARD)
                    line.pack(fill="x")
                    tk.Label(line, text=("★ " if row["target"] else "") + row["text"][:52], bg=CARD,
                             fg=ACCENT if row["target"] else TEXT, font=("Segoe UI", 9), anchor="w").pack(side="left")
                    tk.Label(line, text=f"{row['tier']}  {row['p'] * 100:.1f}%", bg=CARD, fg=MUTED,
                             font=("Segoe UI", 9)).pack(side="right")
                if len(rows) > self.CR_SHOW:
                    rest = rows[self.CR_SHOW:]
                    tk.Label(col_f, text=f"+ {len(rest)} more ({sum(r['p'] for r in rest) * 100:.0f}%)", bg=CARD,
                             fg=MUTED, font=("Segoe UI", 9)).pack(anchor="w")
        weighted = self.pool.is_weighted(cls, base)
        tk.Label(box, text="★ = one of your Craft planner stats. Omens and essences are listed when poe.ninja has a "
                 "price for them. Chances use " + ("community weight estimates"
                 if weighted else "equal weights (no estimates for this base)") + "; costs use poe.ninja prices.",
                 bg=CARD, fg="#5f6570", font=("Segoe UI", 8), anchor="w", wraplength=grown(820), justify="left").pack(
            anchor="w", pady=(8, 0))

    @staticmethod
    def tier_colors(tier):
        if tier == 1:
            return ACCENT, "#14161a"
        if tier == 2:
            return GREEN, "#0c1a10"
        if tier and tier <= 4:
            return BORDER, TEXT
        return "#24272e", MUTED

    PRICE_GAP_S = 2.0          # seconds between trade searches opened in one go (the site limits requests)

    def price_check(self, texts=None):
        """Search the trade site for the last checked item (or the clipboard). texts: several items (the stash
        scanner's keepers), one search each, opened PRICE_GAP_S apart."""
        if texts is None:
            text = getattr(self, "chk_text", "") or self._clip_get()
            if "Rarity:" not in text:
                self._trade_note("Check an item first (F6 in the game, or Read clipboard).", RED)
                return
            texts = [text]
        texts = [t for t in texts if "Rarity:" in (t or "")]
        if not texts:
            return
        league = (self.vars["league"].get() or "").strip()
        pct = self._num("trade_pct", 50, 100)
        cache = os.path.join(DATA_DIR, "trade_stats.json")
        self._trade_note("Preparing the trade search...", MUTED)

        def work():
            try:
                index = TR.StatIndex(TR.load_stats(cache))
                lg = league
                if not self.vars["league_manual"].get():
                    try:
                        lg = AX.pick_league(league, AX.fetch_leagues())
                    except Exception:
                        pass
                for i, text in enumerate(texts):
                    if i:
                        time.sleep(self.PRICE_GAP_S)
                    q, used, skipped = TR.build_query(text, index, pct, self._is_weapon(AX.parse_item(text)))
                    url = TR.search_url(q, lg or "Standard")

                    def done(url=url, used=used, skipped=skipped, i=i):
                        import webbrowser
                        webbrowser.open(url)
                        if len(texts) > 1:
                            msg = f"Opened trade search {i + 1} of {len(texts)} ({lg or 'Standard'})."
                        else:
                            msg = f"Opened a trade search ({lg or 'Standard'}) with {len(used)} stat(s) at {pct}%+."
                        if skipped:
                            msg += " Not searchable: " + "; ".join(skipped[:4]) + ("..." if len(skipped) > 4 else "")
                        self._trade_note(msg, GREEN if used else "#e0a050")
                    self.after(0, done)
            except Exception as e:
                self.after(0, lambda e=e: self._trade_note(f"Price check failed: {e}. The trade site's stat list "
                                                       "couldn't be loaded (internet?).", RED))
        threading.Thread(target=work, daemon=True).start()

    # ---------- Home ----------
    HOME_TILES = (("Craft planner", "Pick your stats, get the craft step by step"),
                  ("Item check", "Tiers, what can still roll and the best next orb"),
                  ("Chaos spam", "Roll a rare with Chaos Orbs until it hits your stats"),
                  ("Vaal", "What a Vaal Orb can do to an item"),
                  ("Search regex", "Stash search text and your waystone no-go list"),
                  ("Waystone roller", "Roll waystones until they fit"),
                  ("Prices", "What anything is worth"),
                  ("Map tracker", "Map times, deaths, maps per hour"))

    SAFE_TILES = (("Craft planner", "Pick your stats, get the craft step by step"),
                  ("Item check", "Tiers, what can still roll and the best next orb"),
                  ("Stash sweep", "One search lights up what's worth keeping"),
                  ("Search regex", "Stash search text and your waystone no-go list"),
                  ("Prices", "What anything is worth"),
                  ("Build", "Compare items with your Path of Building gear"),
                  ("Sales", "Buyers and their whispers"),
                  ("Map tracker", "Map times, deaths, maps per hour"))

    def _build_home_tab(self):
        self._sec = "top"
        root = self._tab("Home")
        root.columnconfigure(0, weight=1)
        hero = tk.Canvas(root, height=round(168 * ui_scale(self)), bg=BG, highlightthickness=0)
        hero.grid(row=0, column=0, sticky="ew", pady=(0, 18))
        hero.bind("<Configure>", lambda e: self._home_hero())
        self.home_hero = hero
        tiles = tk.Frame(root, bg=BG)
        tiles.grid(row=1, column=0, sticky="ew")
        for i in range(4):
            tiles.columnconfigure(i, weight=1, uniform="tile")
        for i, (name, desc) in enumerate(self.SAFE_TILES if SAFE else self.HOME_TILES):
            self._home_tile(tiles, i // 4, i % 4, name, desc)
        strip = tk.Frame(root, bg=BG)
        strip.grid(row=2, column=0, sticky="ew", pady=(18, 0))
        for i in range(4):
            strip.columnconfigure(i, weight=1, uniform="stat")
        self.home_stats = {}
        for i, (key, label, color) in enumerate((("orb", "Best next orb (last item)", ACCENT),
                                                 ("waystone", "Last waystone", ACCENT),
                                                 ("maps", "Maps this session", SUFFIX_C),
                                                 ("last", "Last price check", GREEN))):
            card = RoundCard(strip, padding=14)
            card.grid(row=0, column=i, sticky="ew", padx=(0 if i == 0 else 7, 0 if i == 3 else 7))
            v = tk.Label(card.inner, text="—", bg=CARD, fg=TEXT, font=("Segoe UI Semibold", 18), anchor="w")
            v.pack(anchor="w")
            tk.Label(card.inner, text=label, bg=CARD, fg=color, font=("Segoe UI", 9), anchor="w").pack(anchor="w")
            self.home_stats[key] = v
        tk.Label(root, text=GGG_NOTICE, bg=BG, fg=MUTED, font=("Segoe UI", 8), anchor="w").grid(
            row=3, column=0, sticky="w", pady=(14, 0))
        self.after(1500, self._home_tick)

    def _home_hero(self):
        c = self.home_hero
        c.delete("all")
        w, h = max(c.winfo_width(), 400), int(c.cget("height"))
        s = ui_scale(self)           # the letters grow with Windows' text size, so the places have to as well
        # warm gold glow fading into the background, rounded like the cards
        top, bot = (58, 44, 20), (20, 22, 26)
        for x in range(0, w, 4):
            t = min(1.0, x / (w * 0.85))
            col = "#%02x%02x%02x" % tuple(int(a + (b - a) * t) for a, b in zip(top, bot))
            c.create_rectangle(x, 0, x + 4, h, fill=col, outline=col)
        r = 16 * s                       # rounded corners: paint the page colour outside the curve
        for x0, y0, sx, sy in ((0, 0, 1, 1), (w, 0, -1, 1), (0, h, 1, -1), (w, h, -1, -1)):
            pts = [x0, y0]
            for k in range(180, 271, 10):
                t = math.radians(k)
                pts += [x0 + sx * (r + r * math.cos(t)), y0 + sy * (r + r * math.sin(t))]
            c.create_polygon(pts, fill=BG, outline=BG)
        # logo: the icon (a gold die with an orb); a drawn gold diamond if the picture isn't there
        cx, cy = 70 * s, h // 2
        img = None
        p = self._icon_path("RollsOfExile_64.png")
        if p:
            try:
                if getattr(self, "_hero_img", None) is None:
                    self._hero_img = tk.PhotoImage(file=p)
                img = self._hero_img
            except Exception:
                img = None
        if img is not None:
            c.create_image(cx, cy, image=img)
        else:
            c.create_polygon(cx, cy - 34, cx + 30, cy, cx, cy + 34, cx - 30, cy, fill=ACCENT, outline="")
            c.create_polygon(cx, cy - 20, cx + 17, cy, cx, cy + 20, cx - 17, cy, fill="#7a5f2c", outline="")
            c.create_polygon(cx, cy - 34, cx + 30, cy, cx, cy, fill="#e2c27c", outline="")
        c.create_text(124 * s, cy - 22 * s, text=APP_NAME, anchor="w", fill=TEXT, font=("Segoe UI Semibold", 26))
        c.create_text(126 * s, cy + 16 * s, text=TAGLINE, anchor="w", fill="#d9c9a3", font=("Segoe UI", 12))
        c.create_text(126 * s, cy + 40 * s, text=f"v{APP_VERSION}  ·  {FORMERLY}", anchor="w", fill=MUTED,
                      font=("Segoe UI", 9))
        # right: price chips
        cpd, epc = self._rates()
        chips = []
        if cpd:
            chips.append(("1 Divine", f"{cpd * epc:,.0f} Ex" if epc else f"{cpd:,.0f} Chaos"))
        if self.book.league:
            chips.append(("League", self.book.league))
        x = w - 24 * s
        for title, val in reversed(chips):
            tw = (max(len(val), len(title)) * 8 + 34) * s
            c.create_rectangle(x - tw, cy - 30 * s, x, cy + 30 * s, fill="#1d1b17", outline="#4a3d22")
            c.create_text(x - tw + 16 * s, cy - 10 * s, text=title, anchor="w", fill=MUTED, font=("Segoe UI", 9))
            c.create_text(x - tw + 16 * s, cy + 10 * s, text=val, anchor="w", fill=ACCENT, font=("Segoe UI Semibold", 13))
            x -= tw + 12 * s

    def _home_tile(self, parent, r, col, name, desc):
        sec = NAV_PAGES.get(name, "craft")
        color = next((c for k, _t, c in NAV_SECTIONS if k == sec), ACCENT)
        card = RoundCard(parent, padding=16)
        card.grid(row=r, column=col, sticky="nsew", padx=(0 if col == 0 else 7, 0 if col == 3 else 7),
                  pady=(0, 14))
        inner = card.inner
        top = tk.Frame(inner, bg=CARD)
        top.pack(fill="x")
        ic = tk.Label(top, text=NAV_ICONS.get(name, "•"), bg=CARD, fg=color, font=("Segoe UI Symbol", 20))
        ic.pack(side="left")
        arrow = tk.Label(top, text="→", bg=CARD, fg=BORDER, font=("Segoe UI", 13))
        arrow.pack(side="right")
        t = tk.Label(inner, text=name, bg=CARD, fg=TEXT, font=("Segoe UI Semibold", 12), anchor="w")
        t.pack(anchor="w", pady=(10, 2))
        d = tk.Label(inner, text=desc, bg=CARD, fg=MUTED, font=("Segoe UI", 9), anchor="w", justify="left",
                     wraplength=grown(220))
        card.bind("<Configure>", lambda e: d.config(wraplength=max(140, e.width - 2 * card.P - 40)), add="+")
        d.pack(anchor="w")

        def go(e=None):
            for i in range(self.tabs.index("end")):
                if self.tabs.tab(i, "text") == name:
                    self.tabs.select(i)

        def hover(on):
            card.edge = color if on else BORDER
            card._draw()
            arrow.config(fg=color if on else BORDER)
        for w in (card, inner, top, ic, arrow, t, d):
            w.bind("<Button-1>", go)
            w.bind("<Enter>", lambda e: hover(True))
            w.bind("<Leave>", lambda e: hover(False))
            try:
                w.configure(cursor="hand2")
            except Exception:
                pass

    def _home_tick(self):
        try:
            cr, wc = getattr(self, "cr_last", None), getattr(self, "wc_last", None)
            best = cr.get("best") if isinstance(cr, dict) else None
            self.home_stats["orb"].config(text=best["name"] if best else "—")
            self.home_stats["waystone"].config(text=self.WC_VERDICT[wc["verdict"]][0] if isinstance(wc, dict)
                                               and wc.get("verdict") else "—")
            st = self.maps.stats() if hasattr(self, "maps") else {"maps": 0}
            self.home_stats["maps"].config(text=str(st["maps"]))
            last = getattr(self, "mk_last", None)
            self.home_stats["last"].config(text=self._mk_lines(last)[1] if last else "—")
        except Exception:
            pass
        self.after(5000, self._home_tick)

    # ---------- Items: build ----------
    def _build_build_tab(self):
        root = self._tab("Build")
        root.columnconfigure(0, weight=1)
        head = tk.Frame(root, bg=BG)
        head.grid(row=0, column=0, sticky="ew", pady=(0, 14))
        self._head(head, "Build", "Paste your Path of Building 2 code: see what an item, or each line on your gear, does to your damage and survivability.")
        c1, f1 = self._card(root, "PATH OF BUILDING CODE")
        c1.grid(row=1, column=0, sticky="ew", pady=(0, 12))
        f1.columnconfigure(0, weight=1)
        self.bd_text = tk.Text(f1, height=4, wrap="char", bg=FIELD, fg=TEXT, relief="flat", insertbackground=TEXT,
                               font=("Consolas", 9), padx=8, pady=6, highlightthickness=0)
        self.bd_text.grid(row=1, column=0, sticky="ew")
        self.bd_text.insert("1.0", self.vars["build_code"].get())
        bt = ttk.Frame(f1, style="Card.TFrame")
        bt.grid(row=2, column=0, sticky="w", pady=(10, 0))
        tipped(bt, ttk.Button, "In Path of Building 2: Import/Export Build > Generate, Copy; then paste here.",
               text="Paste & load", style="Accent.TButton", command=self._bd_paste).pack(side="left")
        tipped(bt, ttk.Button, "Forgets the build.", text="Clear", command=self._bd_clear).pack(side="left",
                                                                                               padx=(8, 0))
        self.bd_note = ttk.Label(bt, text="", style="Muted.TLabel")
        self.bd_note.pack(side="left", padx=(12, 0))
        c2, f2 = self._card(root, "CHARACTER")
        c2.grid(row=2, column=0, sticky="ew", pady=(0, 12))
        self.bd_char = tk.Label(f2, text="No build loaded", bg=CARD, fg=TEXT, font=("Segoe UI Semibold", 15), anchor="w")
        self.bd_char.grid(row=1, column=0, columnspan=6, sticky="w", pady=(0, 10))
        self.bd_tiles = {}
        for i, (key, label) in enumerate((("Life", "Life"), ("EnergyShield", "Energy shield"), ("Spirit", "Spirit"),
                                          ("FireResist", "Fire res"), ("ColdResist", "Cold res"),
                                          ("LightningResist", "Lightning res"), ("ChaosResist", "Chaos res"))):
            self.bd_tiles[key] = self._stat(f2, 2 + i // 4, i % 4, label)
            self.bd_tiles[key].config(text="—")
            f2.columnconfigure(i % 4, weight=1)
        self._en_ui(root)
        c3, f3 = self._card(root, "EQUIPPED")
        c3.grid(row=5, column=0, sticky="ew")
        f3.columnconfigure(1, weight=1)
        self.bd_gear = f3
        self.build = None
        if self.vars["build_code"].get():
            self.after(300, lambda: self._bd_load(self.vars["build_code"].get(), quiet=True))

    def _bd_paste(self):
        code = (self.bd_text.get("1.0", "end") or "").strip() or self._clip_get().strip()
        self._bd_load(code)

    def _bd_load(self, code, quiet=False):
        try:
            b = BD.Build(code)
        except Exception as e:
            if not quiet:
                self.bd_note.config(text=f"That isn't a Path of Building code ({type(e).__name__}).", foreground=RED)
            return
        self.build = b
        self.vars["build_code"].set(code)
        self.bd_text.delete("1.0", "end")
        self.bd_text.insert("1.0", code)
        self._save_config(quiet=True)
        self.bd_note.config(text=f"Loaded: {len(b.slots)} equipped item(s).", foreground=GREEN)
        self.bd_char.config(text=f"{b.cls or 'Character'}  ·  level {b.level}")
        if self.en_note.winfo_viewable():               # the page is open: start now, otherwise when it's needed
            self._en_need()
        for k, lbl in self.bd_tiles.items():
            v = b.stats.get(k)
            lbl.config(text=f"{v:,.0f}" + ("%" if "Resist" in k else "") if v is not None else "—")
        for w in self.bd_gear.winfo_children():
            if int(w.grid_info().get("row", 0) or 0) >= 1:
                w.destroy()
        for i, slot in enumerate(sorted(b.slots)):
            ttk.Label(self.bd_gear, text=slot, style="Muted.TLabel").grid(row=i + 1, column=0, sticky="w", pady=2)
            ttk.Label(self.bd_gear, text=b.item_name(slot)).grid(row=i + 1, column=1, sticky="w", padx=(16, 0))
        if getattr(self, "pb_box", None) is not None and getattr(self, "_pb_code", None) != code:
            self._pb_load(code, quiet=True)            # the planner's My build shows the same build

    def _bd_clear(self):
        if getattr(self, "pb", None) is not None:      # the planner's My build forgets it too
            self.pb, self.pb_sel, self._pb_code = None, None, None
            self.pb_head.config(text="")
            self._pb_show()
        self.build = None
        self.vars["build_code"].set("")
        self.bd_text.delete("1.0", "end")
        self.bd_char.config(text="No build loaded")
        self._en_reset()
        self.bd_note.config(text="", foreground=MUTED)
        self._save_config(quiet=True)

    def _vs_show(self, text, res):
        card = getattr(self, "vs_card", None)
        b = getattr(self, "build", None)
        if card is None:
            return
        slots = b.slots_for(res.get("item_class")) if (b and "Rarity:" in (text or "")) else []
        if not slots:
            card.grid_remove()
            return
        card.grid(row=4, column=0, sticky="ew", pady=(0, 12))
        for w in self.vs_box.winfo_children():
            w.destroy()
        if not self._en_compare(text, self.vs_calc):
            for w in self.vs_calc.winfo_children():
                w.destroy()
        info = AX.parse_item(text)
        new = [l for bl in info.get("blocks", []) + info.get("other", []) for l in bl["lines"]] or TR._mod_lines(info)
        slot = slots[0]
        rows = BD.compare(new, BD.mod_lines(b.slots[slot]))
        better = sum(1 for r in rows if r[3] > 0)
        worse = sum(1 for r in rows if r[3] < 0)
        self.vs_title.config(text=f"Against your {slot}: {b.item_name(slot)}   ·   {better} better, {worse} worse",
                             fg=GREEN if better > worse else (RED if worse > better else TEXT))
        for i, (k, nv, ov, d) in enumerate(rows[:14]):
            col = GREEN if d > 0 else RED if d < 0 else MUTED
            sign = "+" if d > 0 else ""
            tk.Label(self.vs_box, text=f"{sign}{d:g}" if d else "=", bg=CARD, fg=col, width=7, anchor="e",
                     font=("Segoe UI Semibold", 10)).grid(row=i, column=0, sticky="e", padx=(0, 10))
            tk.Label(self.vs_box, text=k.replace("#", "X"), bg=CARD, fg=TEXT, font=("Segoe UI", 10),
                     anchor="w").grid(row=i, column=1, sticky="w")
            tk.Label(self.vs_box, text=f"{nv if nv is not None else 0:g} vs {ov if ov is not None else 0:g}", bg=CARD,
                     fg=MUTED, font=("Segoe UI", 9), anchor="w").grid(row=i, column=2, sticky="w", padx=(12, 0))

    # ---------- Build: what an item does to the build (poe2_engine) ----------
    EN_TIP = ("Calculated by Path of Building's own engine, on this PC: nothing is sent anywhere. Damage is the skill you pick on the Build page, with the settings "
              "of your code (enemy, charges, flasks). Survivability is Path of Building's effective hit pool: how much damage it takes to kill you, from all "
              "kinds together. All of it is an estimate.")

    def _en_ui(self, root):
        """The Build page's two cards that need the engine."""
        c, f = self._card(root, "WHAT A NEW ITEM DOES TO YOUR BUILD")
        c.grid(row=3, column=0, sticky="ew", pady=(0, 12))
        f.columnconfigure(0, weight=1)
        bar = ttk.Frame(f, style="Card.TFrame")
        bar.grid(row=1, column=0, sticky="w")
        ttk.Label(bar, text="Main skill").pack(side="left")
        self.en_skill = ttk.Combobox(bar, state="disabled", width=34)
        self.en_skill.pack(side="left", padx=(10, 0))
        self.en_skill.bind("<<ComboboxSelected>>", lambda e: self._en_pick_skill())
        self.en_go = ttk.Button(bar, text="Compare my copied item", style="Accent.TButton", state="disabled", command=self._en_clip)
        self.en_go.pack(side="left", padx=(14, 0))
        Tooltip(self.en_go, f"Copy an item in the game or on the trade site ({COPY_NAME}), then click here. Item check and its {HOTKEYS['check'].upper()} key show the same.")
        InfoIcon(bar, self.EN_TIP).pack(side="left", padx=(10, 0))
        self.en_note = tk.Label(f, text="Load a build above first.", bg=CARD, fg=MUTED, font=("Segoe UI", 9), justify="left", anchor="w", wraplength=grown(700))
        self.en_note.grid(row=2, column=0, sticky="ew", pady=(10, 0))
        self._fit_wrap(self.en_note)
        self.en_get = ttk.Button(f, text="Get the missing file (about 7 MB)", command=self._en_fetch)
        self.en_box = tk.Frame(f, bg=CARD)
        self.en_box.grid(row=4, column=0, sticky="ew")
        c2, g = self._card(root, "YOUR GEAR, LINE BY LINE")
        c2.grid(row=4, column=0, sticky="ew", pady=(0, 12))
        g.columnconfigure(0, weight=1, uniform="en")
        g.columnconfigure(1, weight=1, uniform="en")
        bar = ttk.Frame(g, style="Card.TFrame")
        bar.grid(row=1, column=0, columnspan=2, sticky="w")
        ttk.Label(bar, text="Item").pack(side="left")
        self.en_slot = ttk.Combobox(bar, state="disabled", width=52)
        self.en_slot.pack(side="left", padx=(10, 0))
        self.en_slot.bind("<<ComboboxSelected>>", lambda e: self._en_slot_show())
        self.en_plan = ttk.Button(bar, text="Plan this craft", state="disabled", command=self._en_plan_slot)
        self.en_plan.pack(side="left", padx=(14, 0))
        Tooltip(self.en_plan, "Opens the Craft planner with this item's base and stats, from the same build.")
        self.en_lines, self.en_look = (tk.Frame(g, bg=CARD) for _ in range(2))
        self.en_lines.grid(row=2, column=0, sticky="new", pady=(12, 0), padx=(0, 24))
        self.en_look.grid(row=2, column=1, sticky="new", pady=(12, 0))
        self.en, self.en_ready, self.en_slots, self.en_skills, self.en_unit = None, "", {}, [], ""
        c.bind("<Map>", lambda e: self._en_need(), add="+")          # only when the page is looked at: the engine takes 400 MB

    def _en_reset(self):
        """No build: nothing to compare."""
        self.en_ready, self.en_slots, self.en_skills, self.en_text = "", {}, [], ""
        for box in (self.en_box, self.en_lines, self.en_look):
            for w in box.winfo_children():
                w.destroy()
        for w in (self.en_skill, self.en_slot):
            w.set("")
            w.config(state="disabled", values=())
        for w in (self.en_go, self.en_plan):
            w.config(state="disabled")
        self.en_note.config(text="Load a build above first.", fg=MUTED)

    def _en_ask(self, method, *args, then):
        """Ask the engine; then(answer, error) runs in the window's own loop. An answer that belongs to an earlier build is dropped."""
        code = self.vars["build_code"].get()
        method(*args, lambda r, err: self.q.put(("engine", lambda: then(r, err) if code == self.vars["build_code"].get() else None)))

    def _en_need(self):
        """Start the engine with the loaded build, once. True when a build is there and the engine can be asked (questions wait in line)."""
        b, code = getattr(self, "build", None), self.vars["build_code"].get()
        if b is None or not code or not hasattr(self, "en_note"):
            return False
        lack = EN.missing()
        if lack:
            self.en_note.config(fg=ORANGE, text="The damage check needs one more library (lupa). Close the app and start it with " + DK.words()["start"] + ": it gets it by itself."
                                if lack == "library" else "The damage check's file isn't here yet: an older updater left it out.")
            if lack == "file":
                self.en_get.grid(row=3, column=0, sticky="w", pady=(10, 0))
            return False
        if self.en_ready == code:
            return True
        self.en_ready = code
        if self.en is None:
            self.en = EN.Engine()
        self.en_note.config(text="Starting Path of Building's engine: a few seconds...", fg=MUTED)
        for w in self.en_box.winfo_children():
            w.destroy()
        done = lambda r, err: self.q.put(("engine", lambda: self._en_loaded(r, err) if code == self.vars["build_code"].get() else None))
        self.en.load(BD.decode(code), done, b.stats)
        self._en_ask(self.en.ask, "skills", {}, then=self._en_got_skills)
        return True

    def _en_loaded(self, r, err):
        if err:
            self.en_note.config(text=f"Path of Building's engine can't read this build: {err[:200]}", fg=RED)
            return
        n, apart = EN.check(self.build.stats, r["now"])
        names = {k: name.lower() for k, name, _u in EN.ROWS} | {"TotalEHP": "survivability", "Spirit": "Spirit"}
        match = ("" if not n else " It gives the same numbers as your code." if not apart else
                 " It counts a little differently from the version that made your code: " + ", ".join(
                     f"{names[k]} {b:,.0f} instead of {a:,.0f}" for k, a, b in apart[:3]) + ". Comparisons are still like with like.")
        self.en_note.config(text=f"Path of Building {self.en.version} is ready.{match}", fg=MUTED)
        self.en_unit = " a hit" if r["average"] else ""
        self.en_go.config(state="normal")
        self.en_slots = r["slots"]
        self.en_slot.config(state="readonly" if r["slots"] else "disabled", values=[f"{s}: {i['name']}" for s, i in sorted(r["slots"].items())])
        if r["slots"]:
            self.en_slot.current(0)
            self._en_slot_show()

    @staticmethod
    def _en_short(n):
        return f"{n:,.0f}" if n < 10_000 else f"{n / 1000:,.0f}k" if n < 1_000_000 else f"{n / 1_000_000:,.1f}M"

    def _en_got_skills(self, r, err):
        if err:
            return
        self.en_skills = [s for s in r["skills"] if EN.damage(s["now"]) > 0 or s["index"] == r["main"]]
        self.en_skill.config(state="readonly", values=[f"{s['label']}   ·   {self._en_short(EN.damage(s['now']))}{' a hit' if s['average'] else ' a second'}" for s in self.en_skills])
        want = self.vars["build_skill"].get()
        i = next((i for i, s in enumerate(self.en_skills) if s["label"] == want), None)
        if i is not None and self.en_skills[i]["index"] != r["main"]:
            self.en_skill.current(i)
            self._en_pick_skill()
        elif self.en_skills:
            self.en_skill.current(next((i for i, s in enumerate(self.en_skills) if s["index"] == r["main"]), 0))

    def _en_pick_skill(self):
        i = self.en_skill.current()
        if not 0 <= i < len(self.en_skills):
            return
        s = self.en_skills[i]
        self.vars["build_skill"].set(s["label"])
        self._save_config(quiet=True)
        self.en_unit = " a hit" if s["average"] else ""
        self._en_ask(self.en.pick_skill, s["index"], then=lambda r, err: None)
        self._en_slot_show()
        if self.__dict__.get("en_text"):
            self._en_compare(self.en_text, self.en_box)

    def _en_clip(self):
        text = self._tr(self._clip_get())
        if "Rarity:" not in text:
            for w in self.en_box.winfo_children():
                w.destroy()
            self._en_line(self.en_box, f"That isn't an item. Copy one in the game first ({COPY_NAME}).", ORANGE)
            return
        self.en_text = text
        self._en_compare(text, self.en_box)

    def _en_line(self, box, text, col=MUTED, size=9, pad=(10, 0)):
        lb = tk.Label(box, text=text, bg=CARD, fg=col, font=("Segoe UI", size), justify="left", anchor="w", wraplength=grown(700))
        lb.pack(fill="x", pady=pad)
        self._fit_wrap(lb)
        return lb

    def _en_compare(self, text, box, small=False, then=None):
        """What the item does in each place it fits, shown in box. small: one line for each place (the popup)."""
        if not self._en_need():
            return False
        for w in box.winfo_children():
            w.destroy()
        wait = self._en_line(box, "Calculating for your build...", pad=(4 if small else 10, 0))

        def show(r, err):
            if not box.winfo_exists():
                return
            for w in box.winfo_children():
                w.destroy()
            if err or not r["places"]:
                if not small:
                    self._en_line(box, f"Couldn't calculate it: {err[:200]}" if err else "Your build can't wear this item.", ORANGE if err else MUTED)
            else:
                self._en_result(box, r, small)
            if then:
                then()
        self._en_ask(self.en.ask, "item", {"text": text}, then=show)
        return bool(wait)

    @staticmethod
    def _en_color(p):
        return MUTED if p is None or abs(p) < 0.05 else GREEN if p > 0 else RED

    def _en_result(self, box, r, small=False):
        def good(p):
            d, s = EN.verdict(r["now"], p["new"])
            return -((d or 0) + (s or 0))
        for p in sorted(r["places"], key=good)[:2 if small else 4]:
            d, s = EN.verdict(r["now"], p["new"])
            head = tk.Frame(box, bg=CARD)
            head.pack(fill="x", pady=(4 if small else 12, 0))
            if small:
                tk.Label(head, text=f"{p['slot']}:", bg=CARD, fg=MUTED, font=("Segoe UI", 9)).pack(side="left")
            else:
                tk.Label(head, text=p["slot"], bg=CARD, fg=TEXT, font=("Segoe UI Semibold", 11)).pack(side="left")
                tk.Label(head, text=f"instead of {p['old']}" if p["old"] else "nothing there yet", bg=CARD, fg=MUTED, font=("Segoe UI", 9)).pack(side="left", padx=(8, 0))
                head = tk.Frame(box, bg=CARD)
                head.pack(fill="x", pady=(2, 0))
            for name, v in (("Damage" + self.en_unit, d), ("Survivability", s)):
                f = ("Segoe UI Semibold", 9 if small else 13)
                tk.Label(head, text=name, bg=CARD, fg=MUTED, font=("Segoe UI", 9 if small else 10)).pack(side="left", padx=(8 if small else 0, 6))
                tk.Label(head, text=EN.percent(v), bg=CARD, fg=self._en_color(v), font=f).pack(side="left", padx=(0, 0 if small else 24))
            if small:
                bad = EN.warnings(r["now"], p["new"])
                if bad:
                    tk.Label(box, text="⚠ " + bad[0], bg=CARD, fg=ORANGE, font=("Segoe UI", 9), wraplength=grown(330), justify="left").pack(anchor="w")
                continue
            ch = EN.rows(r["now"], p["new"])
            if ch:
                self._en_line(box, "   ·   ".join(f"{n} {a:,}{u} → {b:,}{u}" for n, a, b, u in ch), TEXT, pad=(2, 0))
            for w in EN.warnings(r["now"], p["new"]):
                self._en_line(box, "⚠ " + w, ORANGE, pad=(2, 0))
        if r["left"] and not small:
            self._en_line(box, "Path of Building doesn't count: " + "; ".join(r["left"]) + ".", pad=(8, 0))

    def _en_slot_now(self):
        i = self.en_slot.current()
        return sorted(self.en_slots)[i] if 0 <= i < len(self.en_slots) else None

    def _en_slot_show(self):
        slot = self._en_slot_now()
        for box in (self.en_lines, self.en_look):
            for w in box.winfo_children():
                w.destroy()
        if not slot or self.en is None:
            return
        it = self.en_slots[slot]
        self.en_plan.config(state="normal" if it["rarity"] == "RARE" and self._en_pb_index(slot) is not None else "disabled")
        same = lambda f: lambda r, err: f(r, err) if self._en_slot_now() == slot else None
        self._en_line(self.en_lines, "Calculating...", pad=(0, 0))
        self._en_ask(self.en.ask, "lines", {"slot": slot}, then=same(self._en_show_lines))
        base = it["base"]
        cls = next((c for c, bases in self.pool.data.items() if base in bases), None)
        if cls is None:                                # a base only a unique has
            return
        stats = EN.stats_for(GD.Pool(self.pool.data[cls][base], 82), self.extra.names)
        self._en_ask(self.en.ask, "worth", {"slot": slot, "base": f"Rarity: RARE\nNew Item\n{base}\nItem Level: 82\nImplicits: 0", "lines": [EN.middle(s[3]) for s in stats]},
                     then=same(lambda r, err: self._en_show_look(r, err, stats, base)))

    def _en_table(self, box, title, tip, head, rows):
        """rows: [(text, colour, [(text, colour)])]"""
        box.columnconfigure(0, weight=1)
        t = tk.Frame(box, bg=CARD)
        t.grid(row=0, column=0, sticky="w")
        tk.Label(t, text=title, bg=CARD, fg=TEXT, font=("Segoe UI Semibold", 10)).pack(side="left")
        InfoIcon(t, tip).pack(side="left", padx=(8, 0))
        for j, h in enumerate(head):
            tk.Label(box, text=h, bg=CARD, fg=MUTED, font=("Segoe UI", 8)).grid(row=0, column=j + 1, sticky="e", padx=(14, 0))
        for i, (text, col, cells) in enumerate(rows, 1):
            lb = tk.Label(box, text=text, bg=CARD, fg=col, font=("Segoe UI", 9), justify="left", anchor="w", wraplength=grown(305))
            lb.grid(row=i, column=0, sticky="ew", pady=(4, 0))
            for j, (v, c) in enumerate(cells):
                tk.Label(box, text=v, bg=CARD, fg=c, font=("Segoe UI Semibold", 9)).grid(row=i, column=j + 1, sticky="ne", padx=(14, 0), pady=(4, 0))

    def _en_show_lines(self, r, err):
        for w in self.en_lines.winfo_children():
            w.destroy()
        if err or not r["lines"]:
            self._en_line(self.en_lines, f"Couldn't calculate it: {err[:160]}" if err else "No lines on it to compare.", pad=(0, 0))
            return
        rows = []
        for l in r["lines"]:
            d, s = EN.verdict(l["new"], r["now"])
            rows.append((" ".join(l["line"].split()), MUTED if l["extra"] else TEXT, [(EN.percent(v), self._en_color(v)) for v in (d, s)], -(abs(d or 0) + abs(s or 0))))
        self._en_table(self.en_lines, "What each line gives you", "Your item as it is, against the same item without that one line. The lines at the bottom do the least for this build: "
                       "those are the ones to replace. Grey lines aren't counted by Path of Building.", ("Damage", "Survival"), [x[:3] for x in sorted(rows, key=lambda x: x[3])])

    def _en_show_look(self, r, err, stats, base):
        if err or not r["worth"]:
            return
        rows = []
        for which, name in ((0, "DAMAGE"), (1, "SURVIVAL")):
            top = EN.ranking(r["now"], r["worth"], stats, which)[:5]
            rows += [(name, ACCENT, [])] + ([(t.replace(" / ", "  /  "), PREFIX_C if side == "prefix" else SUFFIX_C, [(EN.percent(p), GREEN)]) for p, side, _f, _m, t in top]
                                            or [("Nothing on this base helps here.", MUTED, [])])
        self._en_table(self.en_look, f"What to look for on a new {base}", "Every stat this base can roll at item level 82, each one alone at the middle of its best tier, on this item without "
                       "its own lines. Blue: prefixes, purple: suffixes, up to three of each. Together they add up a little differently.", ("",), rows)

    def _en_pb_index(self, slot):
        """The planner's own number of the item in this slot (My build), or None."""
        items = self.pb.stage(self.vars["pb_stage"].get()).items if getattr(self, "pb", None) else []
        return next((i for i, it in enumerate(items) if it.slot == slot), None)

    def _en_plan_slot(self):
        i = self._en_pb_index(self._en_slot_now())
        if i is not None:
            self._pb_pick(i)
            self.tabs.select(next(k for k, p in enumerate(self.tabs._pages) if p["text"] == "Craft planner"))

    def _en_fetch(self):
        """The script version only: an updater from before 0.21 leaves files like the engine's out. The same version's zip, once more."""
        self.en_get.config(state="disabled")
        self.en_note.config(text="Getting it from GitHub...", fg=MUTED)

        def work():
            err = ""
            try:
                info = UP.fetch_latest_release(edition=EDITION)
                if not info or not info["zip_url"] or UP.parse_version(info["version"]) != UP.parse_version(APP_VERSION):
                    raise RuntimeError("update the app first, then try again")
                tmp = os.path.join(tempfile.mkdtemp(), "release.zip")
                UP.download(info["zip_url"], tmp, info["zip_sha"])
                UP.apply_zip(tmp, APP_DIR, APP_VERSION)
                os.remove(tmp)
            except Exception as e:
                err = str(e)[:160]

            def after():
                self.en_get.config(state="normal")
                if err or EN.missing():
                    self.en_note.config(text=f"Couldn't get it: {err or 'the file is still missing'}.", fg=RED)
                else:
                    self.en_get.grid_remove()
                    self._en_need()
            self.q.put(("engine", after))
        threading.Thread(target=work, daemon=True).start()

    # ---------- Market: prices ----------
    def _market(self):
        """Shared by every market feature: one trade client (so the site's rate limits are shared) and the
        trade site's stat list."""
        if getattr(self, "trade_client", None) is None:
            self.trade_client = TR.TradeClient(APP_VERSION)
        if getattr(self, "_trade_index", None) is None:
            self._trade_index = TR.StatIndex(TR.load_stats(os.path.join(DATA_DIR, "trade_stats.json")))
        return self._trade_index, self.trade_client

    def _league_now(self):
        league = (self.vars["league"].get() or "").strip()
        if not self.vars["league_manual"].get():
            try:
                league = AX.pick_league(league, AX.fetch_leagues())
            except Exception:
                pass
        return league or "Standard"

    def _rates(self):
        """(Chaos per Divine, Exalted per Chaos): the saved ones, which are never older than the price book's
        (_sync_prices)."""
        def num(k):
            try:
                return AX.number(self.vars[k].get()) or None
            except Exception:
                return None
        return (num("chaos_per_div") or self.book.cpd), (num("ex_per_chaos") or self.book.epc)

    def _prices_when(self):
        try:
            return float(self.vars["prices_when"].get() or 0)
        except (TypeError, ValueError):
            return 0.0

    def _price_times(self):
        """{price: when} of the prices that are not from the last fetch: rates typed in, and orbs it didn't have."""
        try:
            return {str(k): float(v) for k, v in json.loads(self.vars["price_times"].get() or "{}").items()}
        except Exception:
            return {}

    def _price_note(self, *orbs):
        """What to say beside a cost about the age of its prices, the oldest one counts: nothing within a day. orbs: the
        names of the orbs in it (both rates are in every cost)."""
        own, fetched = self._price_times(), self._prices_when()
        when = min(own.get(k.lower(), fetched) for orb in RATES + orbs for k in orb.split(" + "))
        if when <= 0:
            return "old prices"
        days = int((time.time() - when) // 86400)
        return f"prices {days} day{'s' if days != 1 else ''} old" if days > 0 else ""

    def _old_prices(self, orbs=()):
        """The same for the pages with a Load prices button, as a sentence after their result."""
        note = self._price_note(*orbs)
        return f"  The costs use {note}: press Load prices for today's." if note else ""

    def _prices_in(self, league, prices, cpd=None, epc=None):
        """Fresh poe.ninja prices (in Divine Orbs) the player asked for: every cost goes by them from here on, also instead of
        a rate he typed. cpd, epc: Chaos per Divine and Exalted per Chaos, when they are worked out already."""
        cpd = cpd or prices["divine orb"] / prices["chaos orb"]
        epc = epc or prices["chaos orb"] / prices["exalted orb"]
        for k, v in (("league", league), ("chaos_per_div", f"{cpd:.2f}"), ("ex_per_chaos", f"{epc:.2f}"),
                     ("orb_prices", json.dumps(prices)), ("prices_when", str(time.time())), ("price_times", "{}")):
            self.vars[k].set(v)
        self._rates_seen = {k: str(self.vars[k].get()) for k in RATES}
        self._save_config(quiet=True)
        self.refresh_cost()

    def _sync_prices(self):
        """The Prices page and price checks fetch into the price book. When that is newer than the prices the costs use,
        they use it too. A rate the player typed in stays, and an orb the book doesn't have keeps its price and its age."""
        book, when = self.book, self._prices_when()
        if not (book.cpd and book.epc and book.prices and book.when > when):
            return
        try:
            orbs = dict(json.loads(self.vars["orb_prices"].get() or "{}"))
        except Exception:
            orbs = {}
        mine = orbs or any(str(self.vars[k].get()) != DEFAULTS[k] for k in RATES)
        if when <= 0 and mine and time.time() - book.when > 86400:
            return                                       # saved by an older version, without a time: they may be the newer ones
        league = (self.vars["league"].get() or "").strip()
        if self.vars["league_manual"].get() and book.league != league:
            return
        own = self._price_times()
        own.update({k: own.get(k, when) for k in orbs if k not in book.prices})
        own = {k: t for k, t in own.items() if k not in book.prices}
        fresh = {"chaos_per_div": f"{book.cpd:.2f}", "ex_per_chaos": f"{book.epc:.2f}", "orb_prices":
                 json.dumps({**orbs, **book.prices}), "prices_when": str(book.when), "price_times": json.dumps(own),
                 "league": book.league or league}
        for k, v in fresh.items():
            if k not in own:
                self.vars[k].set(v)
        self._rates_seen = {k: str(self.vars[k].get()) for k in RATES}
        self.refresh_cost()

    def _rate_typed(self, key):
        """The player typed in a rate: it is as new as that, and no price check changes it until he asks for live prices.
        Emptied, it takes the live one again."""
        seen = self.__dict__.setdefault("_rates_seen", {})
        text = str(self.vars[key].get())
        if seen.get(key) == text:
            return                                                    # Tab, an arrow...
        seen[key], own = text, self._price_times()
        own.pop(key, None)
        try:
            if AX.number(text) > 0:
                own[key] = time.time()
        except ValueError:
            pass
        self.vars["price_times"].set(json.dumps(own))

    def _conv(self):
        cpd, epc = self._rates()
        try:
            orbs = dict(json.loads(self.vars["orb_prices"].get() or "{}"))
        except Exception:
            orbs = {}
        for k, v in (self.book.prices or {}).items():
            orbs.setdefault(k, v)
        return lambda p: TR.to_chaos(p, cpd, epc, orbs)

    def _fmt_chaos(self, chaos):
        cpd, epc = self._rates()
        return PR.fmt_div(PR.chaos_to_div(chaos, cpd), cpd, epc) if chaos is not None else "?"

    def price_item(self, text, popup=False):
        """Price the copied item in the background: exchange items from poe.ninja, uniques and rares from the
        trade site. The answer shows on the Prices page and, with popup, at the mouse."""
        if "Rarity:" not in (text or ""):
            return
        if getattr(self, "_mk_busy", False):
            return
        self._mk_busy = True
        self.mk_text = text
        info = AX.parse_item(text)
        self._mk_show({"kind": "busy", "name": info.get("name") or "", "base": PR._base_line(text)}, popup)

        def work():
            try:
                lg = self._league_now()
                try:
                    self.book.refresh(lg)
                except Exception:
                    pass
                index, client = self._market()
                res = MK.price_any(text, index, client, lg, self._conv(), self.book)
                res["league"] = lg
            except TR.RateLimited as e:
                res = {"kind": "error", "error": f"The trade site asks to slow down: {e}."}
            except Exception as e:
                res = {"kind": "error", "error": f"{type(e).__name__}: {e}"}
            res.setdefault("name", info.get("name") or "")
            res["base"] = PR._base_line(text)
            self.q.put(("price_result", res, popup))
        threading.Thread(target=work, daemon=True).start()

    @staticmethod
    def _sellers(n):
        return f"{n} seller{'' if n == 1 else 's'}"

    def _mk_lines(self, res):
        """(title, headline, colour, detail lines) for a price result."""
        k = res.get("kind")
        title = res.get("name") or res.get("base") or "Item"
        fc = self._fmt_chaos
        if k == "busy":
            return title, "Pricing...", MUTED, []
        if k == "error":
            return title, "No price", RED, [res.get("error", "")]
        if k == "exchange":
            cpd, epc = self._rates()
            f = lambda d: PR.fmt_div(d, cpd, epc)
            lines = [f"{f(res['each_div'])} each (poe.ninja)"]
            if res["stack"] > 1:
                return title, f(res["total_div"]), GREEN, [f"Stack of {res['stack']:,}"] + lines
            return title, f(res["each_div"]), GREEN, lines
        if k == "unique":
            fl, lk = res.get("floor"), res.get("like")
            main = lk or fl
            if not main:
                return title, "Not listed", "#e0a050", ["Nobody is selling one right now."]
            lines = []
            if fl:
                lines.append(f"Any copy: from {fc(fl['min'])}  ({self._sellers(fl['n'])}, {res['floor_total']} listed)")
            few = main["n"] < TR.MIN_SELLERS
            if few:
                lines.append(f"Only {self._sellers(main['n'])}: not a market price yet")
            if res.get("fixed"):
                lines.append(PRICE_FIXED)
            if lk:
                lines.append(f"Rolled like yours: {fc(lk['low'])}  ({self._sellers(lk['n'])}, {res['like_total']} listed)")
            elif res.get("used"):
                lines.append("None listed with rolls as good as yours.")
            if res.get("roll") is not None:
                lines.append(f"Your rolls: {round(100 * res['roll'])}% of their ranges")
            return title, f"≈ {fc(main['low'])}", ORANGE if few else GREEN, lines
        if k == "rare":
            if res.get("error"):
                return title, "No estimate", "#e0a050", [res["error"]]
            sm = res.get("summary")
            if not sm:
                if res.get("total"):              # listed, but in currencies with no price here
                    return title, "No estimate", "#e0a050", [
                        f"{res['total']} listed with {res['need']} of its {res['of']} stats, but in currencies without a "
                        "price here."] + ([PRICE_FIXED] if res.get("fixed") else [])
                return title, "No similar items listed", "#e0a050", [
                    f"Searched with {res['need']} of its {res['of']} stats."]
            stats = f"{res['need']} of its {res['of']} stats"
            if res["confidence"] == "few" or sm["n"] < TR.MIN_SELLERS:      # one seller isn't a market price
                lines = [f"Only {self._sellers(sm['n'])} with {stats}: not a market price yet",
                         f"Cheapest {fc(sm['min'])}  ·  {res['total']} listed in all"]
                return title, f"≈ {fc(sm['low'])}", ORANGE, lines + ([PRICE_FIXED] if res.get("fixed") else [])
            conf = {"good": (GREEN, "close matches"), "fair": (ACCENT, "one stat may differ"),
                    "rough": (ORANGE, "rough: several stats differ")}[res["confidence"]]
            if res["confidence"] == "rough" and res["of"] - res["need"] <= 1:
                conf = (ORANGE, "rough: few sellers")          # rough because of the seller count, not the stats
            head = fc(sm["low"]) if abs(sm["median"] - sm["low"]) < 0.05 * max(sm["low"], 1) else \
                f"{fc(sm['low'])} – {fc(sm['median'])}"
            return title, head, conf[0], [
                f"From {self._sellers(sm['n'])} with {stats} ({conf[1]})",
                f"Cheapest {fc(sm['min'])}  ·  {res['total']} listed in all"] + ([PRICE_FIXED] if res.get("fixed") else [])
        return title, "No market price", MUTED, ["Only currency, uniques, rares and magic items are priced."]

    def _mk_show(self, res, popup=False):
        if res.get("kind") != "busy":
            self._mk_busy = False
            self.mk_last = res
        title, head, color, lines = self._mk_lines(res)
        if hasattr(self, "mk_name"):
            self.mk_name.config(text=title)
            self.mk_price.config(text=head, fg=color)
            self.mk_detail.config(text="\n".join(lines))
            self._mk_bars(res.get("values") or [])
            if res.get("kind") not in ("busy", "error"):
                self._log(f"Price: {title}: {head}", MUTED)
        if popup:
            self._price_popup(title, head, color, lines)

    def _mk_bars(self, values):
        c = getattr(self, "mk_bars", None)
        if c is None:
            return
        c.delete("all")
        vals = [v for v in values if v is not None][:10]
        if not vals:
            return
        w, h = int(c.cget("width")), int(c.cget("height"))
        cap = max(vals[min(len(vals) - 1, len(vals) // 2)] * 3, vals[0] * 1.5, 0.01)
        bw = min(30, (w - 8) / len(vals) - 6)
        for i, v in enumerate(vals):
            bh = max(3, (h - 18) * min(v, cap) / cap)
            x = 4 + i * (bw + 6)
            c.create_rectangle(x, h - 14 - bh, x + bw, h - 14, fill=GREEN if i < 5 else BORDER, width=0)
        c.create_text(4, h - 2, anchor="sw", text="cheapest sellers, left to right", fill=MUTED,
                      font=("Segoe UI", 8))

    def _price_popup(self, title, head, color, lines):
        old = getattr(self, "mk_pop", None)
        if old is not None:
            try:
                old.destroy()
            except Exception:
                pass
        try:
            x, y = (pyautogui.position() if pyautogui else (self.winfo_pointerx(), self.winfo_pointery()))
        except Exception:
            x, y = 200, 200
        pop = tk.Toplevel(self)
        pop.wm_overrideredirect(True)
        try:
            pop.attributes("-topmost", True)
        except Exception:
            pass
        outer = tk.Frame(pop, bg=GREEN if color == GREEN else BORDER)
        outer.pack()
        inner = tk.Frame(outer, bg=CARD, padx=12, pady=9)
        inner.pack(padx=1, pady=1)
        tk.Label(inner, text=title, bg=CARD, fg=MUTED, font=("Segoe UI", 9)).pack(anchor="w")
        tk.Label(inner, text=head, bg=CARD, fg=color, font=("Segoe UI Semibold", 16)).pack(anchor="w")
        for l in lines[:4]:
            tk.Label(inner, text=l, bg=CARD, fg=ORANGE if l.startswith("⚠") else TEXT,
                     font=("Segoe UI", 9)).pack(anchor="w")
        pop.update_idletasks()
        sw = pop.winfo_screenwidth()
        px = int(x) + 24 if int(x) + 24 + pop.winfo_reqwidth() < sw else int(x) - 24 - pop.winfo_reqwidth()
        pop.geometry(f"+{px}+{int(y) + 16}")
        for w in (pop, outer, inner) + tuple(inner.winfo_children()):
            w.bind("<Button-1>", lambda e: pop.destroy())
        self.mk_pop = pop
        if head != "Pricing...":
            pop.after(9000, lambda: pop.winfo_exists() and pop.destroy())

    def _build_prices_tab(self):
        root = self._tab("Prices")
        root.columnconfigure(1, weight=1)
        head = tk.Frame(root, bg=BG)
        head.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 14))
        self._head(head, "Prices", (f"Copy an item in the game with {COPY_NAME}, then press "
                                    f"{hk_show(HOTKEYS['price'])}: its price shows at the mouse.") if SAFE else
                   (f"Hover an item in the game and press {hk_show(HOTKEYS['price'])}: "
                    "its price shows at the mouse."))
        left = tk.Frame(root, bg=BG, width=430)
        left.grid(row=1, column=0, sticky="nw", padx=(0, 14))
        c1, f1 = self._card(left, "LAST PRICE CHECK")
        c1.pack(fill="x", pady=(0, 12))
        self.mk_name = tk.Label(f1, text="Nothing priced yet", bg=CARD, fg=TEXT, font=("Segoe UI Semibold", 11),
                                anchor="w", justify="left", wraplength=grown(380))
        self.mk_name.grid(row=1, column=0, columnspan=2, sticky="w")
        self.mk_price = tk.Label(f1, text="—", bg=CARD, fg=MUTED, font=("Segoe UI Semibold", 22), anchor="w")
        self.mk_price.grid(row=2, column=0, columnspan=2, sticky="w", pady=(2, 2))
        self.mk_detail = tk.Label(f1, text="Uniques and rares are priced from the trade site, everything sold "
                                           "on the Currency Exchange from poe.ninja.", bg=CARD, fg=MUTED,
                                  font=("Segoe UI", 9), anchor="w", justify="left", wraplength=grown(380))
        self.mk_detail.grid(row=3, column=0, columnspan=2, sticky="w")
        self.mk_bars = tk.Canvas(f1, width=380, height=74, bg=CARD, highlightthickness=0)
        self.mk_bars.grid(row=4, column=0, columnspan=2, sticky="w", pady=(10, 4))
        bt = ttk.Frame(f1, style="Card.TFrame")
        bt.grid(row=5, column=0, columnspan=2, sticky="w", pady=(4, 0))
        tipped(bt, ttk.Button, f"Prices an item you copied with {COPY_NAME}.", text="Price clipboard",
               style="Accent.TButton", command=lambda: self.price_item(self._clip_get())).pack(side="left")
        tipped(bt, ttk.Button, "Opens the trade site with the same search.", text="Open on trade site",
               command=lambda: self.price_check([getattr(self, "mk_text", "")] if getattr(self, "mk_text", "")
                                                else None)).pack(side="left", padx=(8, 0))

        c2, f2 = self._card(left, "RATES")
        c2.pack(fill="x", pady=(0, 12))
        self.mk_rates = ttk.Label(f2, text="", style="TLabel")
        self.mk_rates.grid(row=1, column=0, sticky="w")
        self.mk_age = ttk.Label(f2, text="", style="Muted.TLabel")
        self.mk_age.grid(row=2, column=0, sticky="w", pady=(2, 0))
        tipped(f2, ttk.Button, "Fetches fresh prices from poe.ninja (they also refresh by themselves every "
                               "30 minutes when you price something).", text="Refresh prices",
               command=self._mk_refresh).grid(row=3, column=0, sticky="w", pady=(10, 0))
        tipped(f2, ttk.Checkbutton, f"{hk_show(HOTKEYS['price'])} also opens the trade site in your browser.",
               text=f"{hk_show(HOTKEYS['price'])} also opens the trade site", variable=self.vars["price_open_trade"],
               command=lambda: self._save_config(quiet=True)).grid(row=4, column=0, sticky="w", pady=(8, 0))

        right = tk.Frame(root, bg=BG)
        right.grid(row=1, column=1, sticky="nsew")
        right.columnconfigure(0, weight=1)
        c3, f3 = self._card(right, "EXCHANGE PRICES")
        c3.grid(row=0, column=0, sticky="nsew")
        f3.columnconfigure(0, weight=1)
        sr = ttk.Frame(f3, style="Card.TFrame")
        sr.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        ttk.Label(sr, text="Find", style="Muted.TLabel").pack(side="left", padx=(0, 8))
        self.mk_find = tk.StringVar()
        ttk.Entry(sr, textvariable=self.mk_find, width=28).pack(side="left")
        self.mk_find.trace_add("write", lambda *a: self._mk_fill())
        cols = (("name", "Item", 240), ("div", "Divine", 80), ("ex", "Exalted", 80))
        tv = ttk.Treeview(f3, columns=[c[0] for c in cols], show="headings", height=13, selectmode="browse")
        for key, title, width in cols:
            tv.heading(key, text=title)
            tv.column(key, width=round(width * ui_scale(self)), stretch=key == "name", anchor="w" if key == "name" else "e")
        tv.grid(row=2, column=0, sticky="nsew")
        sb = ttk.Scrollbar(f3, orient="vertical", command=tv.yview)
        sb.grid(row=2, column=1, sticky="ns")
        tv.configure(yscrollcommand=sb.set)
        self.mk_tree = tv
        c4, f4 = self._card(root, "3-TO-1 THAT PAYS TODAY")
        c4.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(12, 0))
        f4.columnconfigure(0, weight=1)
        self.mk_pay_note = tk.Label(f4, text="", bg=CARD, fg=MUTED, font=("Segoe UI", 9), anchor="w", justify="left", wraplength=grown(560))
        self.mk_pay_note.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        self._fit_wrap(self.mk_pay_note)
        cols = (("in", "Put in three", 230), ("out", "You get one", 230), ("cost", "They cost", 90), ("worth", "It's worth", 90), ("gain", "Gain", 90), ("note", "Careful", 220))
        tv = ttk.Treeview(f4, columns=[c[0] for c in cols], show="headings", height=8, selectmode="none")
        for key, title, _w in cols:
            tv.heading(key, text=title)
            tv.column(key, anchor="e" if key in ("cost", "worth", "gain") else "w")
        fit_columns(tv, {k: w for k, _t, w in cols}, "in", less=("out", "note"))
        tv.grid(row=2, column=0, sticky="ew")
        sb = ttk.Scrollbar(f4, orient="vertical", command=tv.yview)
        sb.grid(row=2, column=1, sticky="ns")
        tv.configure(yscrollcommand=sb.set)
        self.mk_pay = tv
        self._mk_fill()

    def _mk_fill(self):
        tv = getattr(self, "mk_tree", None)
        if tv is None:
            return
        cpd, epc = self._rates()
        self.mk_rates.config(text=(f"1 Divine = {cpd:,.1f} Chaos  ·  1 Chaos = {epc:,.1f} Exalted"
                                   if cpd and epc else "No rates yet"))
        self.mk_age.config(text=f"poe.ninja, {self.book.league or 'no league'}, updated {self.book.age_text()}")
        if not self.__dict__.get("mk_pay_when") == (self.book.when, len(self.book.prices or {})):
            self.mk_pay_when = (self.book.when, len(self.book.prices or {}))
            self._mk_pays()
        tv.delete(*tv.get_children())
        find = (self.mk_find.get() or "").strip().lower()
        for name, div in sorted((self.book.prices or {}).items(), key=lambda kv: -float(kv[1] or 0)):
            if find and find not in name:
                continue
            ex = div * cpd * epc if (cpd and epc) else None
            nice = " ".join(w[:1].upper() + w[1:] if w not in ("of", "the") else w for w in name.split())
            tv.insert("", "end", values=(nice, f"{div:,.3f}" if div < 1 else f"{div:,.2f}",
                                         f"{ex:,.1f}" if ex is not None else ""))

    def _mk_pays(self):
        """Forgemaster's Bench: which three are worth less than the one they make, at the exchange's prices."""
        tv = getattr(self, "mk_pay", None)
        if tv is None:
            return
        tv.delete(*tv.get_children())
        known = BN.pays(self.book.prices or {}, self.book.volumes)
        good = [r for r in known if r.gain > 0]
        if not known:
            self.mk_pay_note.config(text="Refresh the prices to see it. It compares what goes into the Forgemaster's Bench with what comes out.")
            return
        self.mk_pay_note.config(text=f"{len(good)} of the {len(known)} known recipes with a price pay off. Estimates from exchange prices: they move, selling many pushes them "
                                     "down, and the gold isn't counted. A random result counts as the average of those with a price, as if each were equally likely."
                                     + ("" if self.book.volumes else " How much of it is traded isn't known."))
        cpd, epc = self._rates()
        for r in good[:40]:
            note = []
            if r.loses:
                note.append(f"{r.loses} of {r.of} lose")
            if r.thin:
                note.append("best one hardly sells")
            elif r.traded is not None and r.traded < BN.LITTLE:
                note.append("little traded")
            elif r.traded is None and self.book.volumes:
                note.append("sales unknown")
            tv.insert("", "end", values=(r.goes_in, r.comes_out[:1].upper() + r.comes_out[1:], PR.fmt_div(r.cost, cpd, epc), PR.fmt_div(r.worth, cpd, epc),
                                         "+" + PR.fmt_div(r.gain, cpd, epc), ", ".join(note)))

    def _mk_refresh(self):
        self.mk_age.config(text="Fetching from poe.ninja...")

        def work():
            try:
                lg = self._league_now()
                self.book.refresh(lg, force=True)
                self.after(0, self._mk_fill)
            except Exception as e:
                self.after(0, lambda e=e: self.mk_age.config(text=f"Couldn't reach poe.ninja: {e}"))
        threading.Thread(target=work, daemon=True).start()

    # ---------- Market: profit finder ----------
    # ---------- Market: net worth ----------
    def _build_networth_tab(self):
        root = self._tab("Net worth")
        root.columnconfigure(1, weight=1)
        head = tk.Frame(root, bg=BG)
        head.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 14))
        self._head(head, "Net worth", "Scan your tabs with the Stash scanner, add them here, and track your wealth.")
        self.nw_items, self.nw_uniques, self.nw_snap = [], {}, None
        left = tk.Frame(root, bg=BG)
        left.grid(row=1, column=0, sticky="nw", padx=(0, 14))
        c1, f1 = self._card(left, "TOTAL")
        c1.pack(fill="x", pady=(0, 12))
        self.nw_total = tk.Label(f1, text="—", bg=CARD, fg=GREEN, font=("Segoe UI Semibold", 24), anchor="w")
        self.nw_total.grid(row=1, column=0, columnspan=2, sticky="w")
        self.nw_parts = tk.Label(f1, text="No items added yet.", bg=CARD, fg=MUTED, font=("Segoe UI", 9),
                                 anchor="w", justify="left")
        self.nw_parts.grid(row=2, column=0, columnspan=2, sticky="w", pady=(2, 10))
        for i, (text, tip, cmd, style) in enumerate((
                ("Add last scan", "Adds the items of the Stash scanner's last scan (scan another tab and add "
                 "it too).", self._nw_add_scan, "Accent.TButton"),
                ("Price uniques", "Looks up each unique on the trade site (a couple of seconds each).",
                 self._nw_price_uniques, "TButton"),
                ("Save snapshot", "Adds today's total to the chart.", self._nw_save, "TButton"),
                ("Start over", "Forgets the added items (saved snapshots stay).", self._nw_clear, "TButton"))):
            b = ttk.Button(f1, text=text, command=cmd, style=style)
            b.grid(row=3 + i // 2, column=i % 2, sticky="ew", padx=(0, 6) if i % 2 == 0 else 0, pady=(0, 6))
            Tooltip(b, tip)
        f1.columnconfigure(0, weight=1)
        f1.columnconfigure(1, weight=1)
        self.nw_note = ttk.Label(f1, text="", style="Muted.TLabel", wraplength=grown(330), justify="left")
        self.nw_note.grid(row=5, column=0, columnspan=2, sticky="w")

        c2, f2 = self._card(left, "MOST VALUABLE")
        c2.pack(fill="x")
        cols = (("item", "Item", 190), ("n", "Qty", 50), ("value", "Value", 90))
        tv = ttk.Treeview(f2, columns=[c[0] for c in cols], show="headings", height=10, selectmode="browse")
        for key, title, width in cols:
            tv.heading(key, text=title)
            tv.column(key, width=round(width * ui_scale(self)), stretch=key == "item", anchor="w" if key == "item" else "e")
        tv.grid(row=1, column=0, sticky="ew")
        self.nw_tree = tv

        right = tk.Frame(root, bg=BG)
        right.grid(row=1, column=1, sticky="nsew")
        right.columnconfigure(0, weight=1)
        c3, f3 = self._card(right, "OVER THE LEAGUE")
        c3.grid(row=0, column=0, sticky="ew")
        f3.columnconfigure(0, weight=1)
        self.nw_chart = tk.Canvas(f3, height=300, bg=CARD, highlightthickness=0)
        self.nw_chart.grid(row=1, column=0, sticky="ew")
        self.nw_chart.bind("<Configure>", lambda e: self._nw_chart())
        self.nw_hist_lbl = ttk.Label(f3, text="", style="Muted.TLabel")
        self.nw_hist_lbl.grid(row=2, column=0, sticky="w", pady=(6, 0))

    def _nw_add_scan(self):
        rows = [r for r in getattr(self, "sc_rows", []) if r.get("text")]
        if not rows:
            self.nw_note.config(text="Scan a tab on the Stash scanner first.", foreground="#e0a050")
            return
        known = {id(x) for x in self.nw_items}
        new = [r for r in rows if id(r) not in known]
        self.nw_items.extend(new)
        self.nw_note.config(text=f"Added {len(new)} item(s).", foreground=GREEN)
        self._nw_refresh()

    def _nw_clear(self):
        self.nw_items, self.nw_uniques = [], {}
        self.nw_note.config(text="", foreground=MUTED)
        self._nw_refresh()

    def _nw_refresh(self):
        snap = PR.nw_total(self.nw_items, self.book, self.nw_uniques)
        self.nw_snap = snap
        cpd, epc = self._rates()
        f = lambda d: PR.fmt_div(d, cpd, epc)
        self.nw_total.config(text=f(snap["divine"]) if snap["items"] else "—")
        if snap["items"]:
            uniq = sum(1 for it in self.nw_items if "Rarity: Unique" in (it.get("text") or ""))
            self.nw_parts.config(text=f"Exchange items {f(snap['currency_div'])}  ·  uniques "
                                      f"{f(snap['unique_div'])}\n{snap['items']} items, {snap['priced']} priced"
                                      + (f"  ·  {uniq - len(self.nw_uniques)} uniques not priced yet"
                                         if uniq > len(self.nw_uniques) else ""))
        else:
            self.nw_parts.config(text="No items added yet.")
        self.nw_tree.delete(*self.nw_tree.get_children())
        for nm, n, tot, kind in snap["lines"][:60]:
            self.nw_tree.insert("", "end", values=(nm, f"{n:,}", f(tot)))
        self._nw_chart()

    def _nw_price_uniques(self):
        names = {}
        for it in self.nw_items:
            info = AX.parse_item(it.get("text") or "")
            if (info.get("rarity") or "").lower() == "unique" and info.get("name") not in self.nw_uniques:
                names.setdefault(info.get("name"), it["text"])
        if not names:
            self.nw_note.config(text="No unpriced uniques.", foreground=MUTED)
            return
        self.nw_note.config(text=f"Pricing {len(names)} unique(s)...", foreground=MUTED)

        def work():
            done = 0
            try:
                lg = self._league_now()
                try:
                    self.book.refresh(lg)
                except Exception:
                    pass
                index, client = self._market()
                conv, cpd = self._conv(), self._rates()[0]
                for nm, text in names.items():
                    u = MK.unique_value(text, index, client, lg, conv)
                    fl = u.get("floor")
                    self.nw_uniques[nm] = PR.chaos_to_div(fl["low"], cpd) if (fl and cpd) else 0.0
                    done += 1
                    self.after(0, lambda d=done: self.nw_note.config(text=f"Priced {d} of {len(names)}..."))
                msg, col = f"Priced {done} unique(s) (average of the 5 cheapest copies).", GREEN
            except TR.RateLimited as e:
                msg, col = f"Trade site busy after {done}: {e}. Press again later.", "#e0a050"
            except Exception as e:
                msg, col = f"Stopped after {done}: {e}", RED
            self.after(0, lambda: (self.nw_note.config(text=msg, foreground=col), self._nw_refresh()))
        threading.Thread(target=work, daemon=True).start()

    def _nw_save(self):
        if not self.nw_snap or not self.nw_snap["items"]:
            self.nw_note.config(text="Add a scan first.", foreground="#e0a050")
            return
        snap = dict(self.nw_snap, time=time.strftime("%Y-%m-%d %H:%M"), league=self.book.league or self._league_now())
        PR.nw_save(DATA_DIR, snap)
        self.nw_note.config(text="Snapshot saved.", foreground=GREEN)
        self._nw_chart()

    def _nw_chart(self):
        c = getattr(self, "nw_chart", None)
        if c is None:
            return
        c.delete("all")
        hist = PR.nw_history(DATA_DIR, self.book.league or None)
        w, h = max(c.winfo_width(), 300), int(c.cget("height"))
        if len(hist) < 2:
            c.create_text(w // 2, h // 2, text="Save a snapshot now and then: your wealth shows here as a line.",
                          fill=MUTED, font=("Segoe UI", 10))
            self.nw_hist_lbl.config(text=f"{len(hist)} snapshot(s)")
            return
        vals = [r["divine"] for r in hist]
        lo, hi = min(vals), max(vals)
        span = (hi - lo) or max(hi, 1)
        L, R, T, B = 56, 16, 14, 30
        pts = [(L + (w - L - R) * i / (len(vals) - 1), T + (h - T - B) * (1 - (v - lo) / span)) for i, v in
               enumerate(vals)]
        for frac in (0, 0.5, 1):
            y = T + (h - T - B) * frac
            c.create_line(L, y, w - R, y, fill=BORDER)
            c.create_text(L - 8, y, anchor="e", fill=MUTED, font=("Segoe UI", 8),
                          text=f"{hi - span * frac:,.1f}")
        c.create_line(*[x for p in pts for x in p], fill=GREEN, width=2, smooth=True)
        for x, y in pts:
            c.create_oval(x - 3, y - 3, x + 3, y + 3, fill=GREEN, outline="")
        c.create_text(L, h - 8, anchor="w", fill=MUTED, font=("Segoe UI", 8), text=hist[0].get("time", ""))
        c.create_text(w - R, h - 8, anchor="e", fill=MUTED, font=("Segoe UI", 8), text=hist[-1].get("time", ""))
        ch = vals[-1] - vals[0]
        self.nw_hist_lbl.config(text=f"{len(hist)} snapshots in Divine Orbs  ·  "
                                     f"{'+' if ch >= 0 else ''}{ch:,.1f} Div since the first")

    # ---------- auto-calibration ----------
    def _cal_args(self):
        sw, sh = getattr(self, "cal_screen", (self.winfo_screenwidth(), self.winfo_screenheight()))
        return sw, sh, self._num("calib_ui", 50, 150) / 100

    def calibrate_all(self):
        """Fill every grid corner and orb position from the screen size (see poe2_calib)."""
        sw, sh, ui = self._cal_args()
        done, unknown = [], []
        for area in ("inventory", "stash", "quad"):
            (x1, y1), (x2, y2) = CB.grid(area, sw, sh, ui)
            for k, v in (("x1", x1), ("y1", y1), ("x2", x2), ("y2", y2)):
                self.vars[f"{area}_{k}"].set(v)
        done.append("grids")
        for key, (x, y) in CB.bench(sw, sh, ui).items():
            self.vars[f"bn_{key}_x"].set(x)
            self.vars[f"bn_{key}_y"].set(y)
        done.append("Forgemaster's Bench")

        def put(xk, yk, name):
            p = CB.currency_slot(name, sw, sh, ui)
            if p:
                self.vars[xk].set(p[0])
                self.vars[yk].set(p[1])
                return True
            unknown.append(name)
            return False
        if put("orb_x", "orb_y", CB.orb_name("Chaos", self.vars["est_chaos_tier"].get())):
            done.append("Chaos spam orb")
        put("ta_trans_x", "ta_trans_y", CB.orb_name("Transmutation", self.vars["ta_trans_tier"].get()))
        put("ta_aug_x", "ta_aug_y", CB.orb_name("Augmentation", self.vars["ta_aug_tier"].get()))
        done.append("Transmute & Augment orbs")
        put("wr_chaos_x", "wr_chaos_y", "chaos orb")
        put("wr_exalt_x", "wr_exalt_y", "exalted orb")
        pos = self._pl_positions()
        n = 0
        for name, what in TL.run_slots(getattr(self, "pl_steps", [])):
            p = CB.currency_slot(name, sw, sh, ui)
            if p:
                pos[name] = p
                n += 1
        self.vars["pl_pos"].set(json.dumps({k: list(v) for k, v in pos.items()}))
        if n:
            done.append(f"{n} route stack(s)")
        self._pl_draw_pos()
        for g in ("ta_grid", "wr_grid", "sc_grid", "pl_grid"):
            try:
                getattr(self, g).redraw()
            except Exception:
                pass
        self._save_config(quiet=True)
        unknown = sorted(set(unknown))
        inferred = [n for n in unknown if n in CB.INFERRED]
        msg = "Filled: " + ", ".join(done) + "."
        if unknown:
            msg += " Not known yet (Pick these): " + ", ".join(u.title() for u in unknown) + "."
        used_inferred = [n for n in (CB.orb_name("Chaos", self.vars["est_chaos_tier"].get()),
                                     CB.orb_name("Transmutation", self.vars["ta_trans_tier"].get()),
                                     CB.orb_name("Augmentation", self.vars["ta_aug_tier"].get())) if n in CB.INFERRED]
        if used_inferred:
            msg += " Check with Show positions: the Perfect orb column is worked out, not measured."
        self.cal_note.config(text=msg, foreground=GREEN if not unknown else "#e0a050")
        self._log("Positions filled from the screen size.", MUTED)

    def show_positions(self):
        """Dots over the screen where the positions are, for 5 seconds."""
        pts = []
        for area in ("inventory", "stash"):
            x1, y1, x2, y2 = (self._num(f"{area}_{k}") for k in ("x1", "y1", "x2", "y2"))
            if x1 or x2:
                cols, rows = TA_GRIDS[area]
                for r in range(rows):
                    for c in range(cols):
                        pts.append((x1 + (x2 - x1) * c / (cols - 1), y1 + (y2 - y1) * r / (rows - 1), "", BLUE))
        for xk, yk, label in (("orb_x", "orb_y", "Chaos"), ("ta_trans_x", "ta_trans_y", "Transmute"),
                              ("ta_aug_x", "ta_aug_y", "Augment"), ("wr_exalt_x", "wr_exalt_y", "Exalt"),
                              *((f"bn_{key}_x", f"bn_{key}_y", f"Bench: {label.lower()}") for key, label, _t in self.BN_SPOTS)):
            x, y = self._num(xk), self._num(yk)
            if x or y:
                pts.append((x, y, label, ACCENT))
        for name, (x, y) in self._pl_positions().items():
            pts.append((x, y, name.replace("Orb of ", "").replace(" Orb", ""), GREEN))
        if not pts:
            self.cal_note.config(text="No positions yet: Fill all positions first.", foreground="#e0a050")
            return
        top = tk.Toplevel(self)
        top.overrideredirect(True)
        key = "#010203"
        try:
            top.attributes("-topmost", True)
            top.attributes("-transparentcolor", key)
        except Exception:
            top.attributes("-alpha", 0.6)
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        top.geometry(f"{sw}x{sh}+0+0")
        cv = tk.Canvas(top, bg=key, highlightthickness=0, width=sw, height=sh)
        cv.pack(fill="both", expand=True)
        for x, y, label, col in pts:
            r = 5 if not label else 8
            cv.create_oval(x - r, y - r, x + r, y + r, outline=col, width=2)
            if label:
                cv.create_text(x + 12, y, text=label, fill=col, anchor="w", font=("Segoe UI Semibold", 10))
        top.after(5000, top.destroy)

    # ---------- Automation: shared runner ----------
    def _auto_cfg(self):
        cfg = self._waits()
        cfg["dry_run"] = bool(self.vars["dry_run"].get())
        return cfg

    def _grid_xy(self, area, cells=None):
        cols, rows = TA_GRIDS[area]
        x1, y1, x2, y2 = (self._num(f"{area}_{k}") for k in ("x1", "y1", "x2", "y2"))
        if x1 <= 0 or x2 <= 0:
            return []
        px, py = (x2 - x1) / (cols - 1), (y2 - y1) / (rows - 1)
        pick = cells if cells is not None else {(r, c) for r in range(rows) for c in range(cols)}
        return [(r, c, int(round(x1 + c * px)), int(round(y1 + r * py))) for r in range(rows) for c in range(cols)
                if (r, c) in pick]

    # ---------- Loot filter: highlight the bases you craft on ----------
    def _fl_write(self):
        """The Craft planner's base and the Custom route's base, at the lower of their item levels."""
        bases, levels = set(), []
        g_base = (self.vars["g_base"].get() or "").strip()
        if g_base:
            bases.add(g_base)
            levels.append(self._num("g_ilvl", 1, 100))
        _cls, base, _p = self._pl_base_pool()
        if base and not SAFE:                  # the Custom route is hidden in the Safe edition
            bases.add(base)
            levels.append(self._num("est_ilvl", 1, 100))
        if not bases:
            self.fl_note.config(text="No base yet: choose one in the Craft planner.", foreground=RED)
            return
        ilvl = min(levels)
        try:
            path = FL.write(self.fl_var.get(), bases, ilvl)
        except Exception as e:
            self.fl_note.config(text=f"Couldn't write the filter: {e}", foreground=RED)
            return
        msg = (f"Wrote {os.path.basename(path)} ({len(bases)} base(s), item level {ilvl}+). In the "
               "game: Options > Game > Item Filter, pick it (or reload it).")
        old = os.path.join(os.path.dirname(path), self.fl_var.get() + FL.OLD_SUFFIX + ".filter")
        if self.fl_var.get() and os.path.exists(old):      # made before the rename; left alone, it no longer changes
            msg += f" The old '{os.path.basename(old)}' copy isn't updated any more: you can delete it."
        self.fl_note.config(text=msg, foreground=GREEN)

    # ---------- Trade & maps: the game's log ----------
    def _log_start(self):
        """Follow Client.txt in the background; events go to the queue."""
        if getattr(self, "_log_thread", None) or not self.vars["log_watch"].get():
            return
        path = LG.find_log((self.vars["client_log"].get() or "").strip())
        self.log_path = path
        self._log_status()
        if not path:
            return
        self._log_stop = False

        def work():
            tail = LG.LogTail(path)
            while not getattr(self, "_log_stop", False):
                for line in tail.poll():
                    ev = LG.parse_line(line)
                    if ev:
                        self.q.put(("log_event", ev))
                time.sleep(0.8)
        self._log_thread = threading.Thread(target=work, daemon=True)
        self._log_thread.start()

    def _log_status(self):
        lbl = getattr(self, "sl_path", None)
        if lbl is None:
            return
        p = getattr(self, "log_path", "")
        if not self.vars["log_watch"].get():
            lbl.config(text="Off (Settings below).", foreground=MUTED)
        elif p:
            lbl.config(text=p, foreground=GREEN)
        else:
            lbl.config(text="Client.txt not found: choose it with Browse.", foreground="#e0a050")

    def _log_browse(self):
        from tkinter import filedialog
        p = filedialog.askopenfilename(title="Path of Exile 2 Client.txt (in the game's logs folder)",
                                       filetypes=(("Client.txt", "Client.txt"), ("Text", "*.txt")))
        if p:
            self.vars["client_log"].set(p)
            self._save_config(quiet=True)
            self._log_stop = True
            self._log_thread = None
            self.after(1200, self._log_start)

    def _log_event(self, ev):
        t = ev["type"]
        res = self.maps.feed(ev) if hasattr(self, "maps") else None
        if res:
            self._mp_refresh()
        if t == "level":
            self.my_char = ev["who"]
        if t == "whisper_in" and ev.get("buy"):
            self._sale_add(ev)
        elif t == "trade_accepted" and getattr(self, "sales", None):
            self.sl_note.config(text="Trade accepted.", foreground=GREEN)

    # ---------- Sales ----------
    def _build_sales_tab(self):
        root = self._tab("Sales")
        root.columnconfigure(0, weight=1)
        head = tk.Frame(root, bg=BG)
        head.grid(row=0, column=0, sticky="ew", pady=(0, 14))
        self._head(head, "Sales", "Everyone who whispers to buy from you. Copy a reply and paste it in chat." if SAFE
                   else "Everyone who whispers to buy from you, with one-click replies.")
        self.sales = []
        c1, f1 = self._card(root, "BUYERS")
        c1.grid(row=1, column=0, sticky="ew", pady=(0, 12))
        f1.columnconfigure(0, weight=1)
        cols = (("time", "Time", 70), ("who", "Buyer", 150), ("item", "Item", 300), ("price", "Price", 110),
                ("where", "Tab · position", 170))
        tv = ttk.Treeview(f1, columns=[c[0] for c in cols], show="headings", height=9, selectmode="browse")
        for key, title, width in cols:
            tv.heading(key, text=title)
            tv.column(key, width=round(width * ui_scale(self)), stretch=key == "item", anchor="w")
        tv.grid(row=1, column=0, sticky="ew")
        sb = ttk.Scrollbar(f1, orient="vertical", command=tv.yview)
        sb.grid(row=1, column=1, sticky="ns")
        tv.configure(yscrollcommand=sb.set)
        self.sl_tree = tv
        acts = ttk.Frame(f1, style="Card.TFrame")
        acts.grid(row=2, column=0, columnspan=2, sticky="w", pady=(10, 0))
        ttk.Label(acts, text="Chosen buyer", style="Muted.TLabel").pack(side="left", padx=(0, 10))
        for text, action, tip in (("Invite", "invite", "/invite <buyer> in the game chat."),
                                  ("Trade", "trade", "/tradewith <buyer>."),
                                  ("Thanks", "thanks", "Whispers 'Thanks!' to them."),
                                  ("Kick", "kick", "/kick <buyer>.")):
            if SAFE:                    # nothing is typed for you: the command goes on the clipboard
                text = {"thanks": "Copy thanks"}.get(action, f"Copy /{'tradewith' if action == 'trade' else action}")
                tip = {"thanks": "Copies the whisper @<buyer> Thanks!"}.get(
                    action, "Copies " + tip.split(" in the game")[0].rstrip(".") + ".")
            b = ttk.Button(acts, text=text, command=lambda a=action: self._chat_action(a))
            b.pack(side="left", padx=(0, 8))
            Tooltip(b, tip + (" Paste it in the game chat yourself." if SAFE else
                              " One chat command per click; the game window comes to the front."))
        self.sl_note = ttk.Label(f1, text="Waiting for whispers...", style="Muted.TLabel")
        self.sl_note.grid(row=3, column=0, columnspan=2, sticky="w", pady=(8, 0))

        c2, f2 = self._card(root, "SETTINGS")
        c2.grid(row=2, column=0, sticky="ew")
        f2.columnconfigure(1, weight=1)
        tipped(f2, ttk.Checkbutton, "Uses the alert options in Settings (sound, notification, Discord), so "
                                    "a buyer can reach you on your phone.", text="Alert me when someone wants to buy",
               variable=self.vars["sale_alert"], command=lambda: self._save_config(quiet=True)
               ).grid(row=1, column=0, columnspan=3, sticky="w")
        tipped(f2, ttk.Checkbutton, "Reads the game's log file (logs/Client.txt) for whispers and areas. Only "
                                    "reads; nothing is sent anywhere.", text="Follow the game's log",
               variable=self.vars["log_watch"],
               command=lambda: (self._save_config(quiet=True), self._log_start(), self._log_status())
               ).grid(row=2, column=0, columnspan=3, sticky="w", pady=(4, 0))
        ttk.Label(f2, text="Log file", style="TLabel").grid(row=3, column=0, sticky="w", pady=(8, 0))
        self.sl_path = ttk.Label(f2, text="", style="Muted.TLabel")
        self.sl_path.grid(row=3, column=1, sticky="w", padx=(12, 0), pady=(8, 0))
        ttk.Button(f2, text="Browse...", command=self._log_browse).grid(row=3, column=2, sticky="e", pady=(8, 0))
        self.after(1500, self._log_start)

    def _sale_add(self, ev):
        b = ev["buy"]
        price = f"{b['amount']} {b['currency']}".strip() or "?"
        where = (f"{b['tab']} · {b['left']}, {b['top']}" if b.get("left") is not None else b.get("tab") or "")
        row = {"who": ev["who"], "item": b["item"], "price": price, "where": where, "time": ev["time"][-8:-3]}
        self.sales.insert(0, row)
        self.sl_tree.insert("", 0, iid=str(id(row)), values=(row["time"], row["who"], row["item"], price, where))
        kids = self.sl_tree.get_children()
        self.sl_tree.selection_set(kids[0])
        self.sl_note.config(text=f"{ev['who']} wants {b['item']} for {price}.", foreground=GREEN)
        self.tabs.badge("Sales", "●")
        if self.vars["sale_alert"].get():
            try:
                hook = (self.vars["alert_discord"].get() or "").strip()
                AL.send("hit", f"Buyer: {b['item']}", f"{ev['who']} offers {price}" + (f" ({where})" if where else ""),
                        sound=bool(self.vars["alert_sound"].get()), toast=bool(self.vars["alert_toast"].get()),
                        webhook=hook if AL.valid_webhook(hook) else "")
            except Exception as e:
                self._log(f"Sale alert failed: {e}", RED)

    def _sale_pick(self):
        sel = self.sl_tree.selection() if hasattr(self, "sl_tree") else ()
        for r in getattr(self, "sales", []):
            if sel and str(id(r)) == sel[0]:
                return r
        return self.sales[0] if getattr(self, "sales", None) else None

    # ---------- chat commands ----------
    CHAT = {"hideout": "/hideout", "kingsmarch": "/kingsmarch", "exit": "/exit", "invite": "/invite {who}",
            "trade": "/tradewith {who}", "kick": "/kick {who}", "thanks": "@{who} Thanks!"}

    def _chat_lines(self, action):
        """The chat line(s) an action sends, or [] when it needs a buyer and there is none."""
        if action == "custom":
            t = (self.vars["hk_custom_text"].get() or "").strip()
            return [t] if t else []
        if action == "search":
            return []
        cmd = self.CHAT.get(action)
        if not cmd:
            return []
        if "{who}" in cmd:
            r = self._sale_pick()
            if not r:
                return []
            return [cmd.format(who=r["who"])]     # one chat line per key press (GGG's macro rule)
        return [cmd]

    def _game_focus(self):
        """Bring the game window to the front (Windows). True if it is (or seems to be) in front."""
        if not IS_WIN:
            return True
        try:
            import ctypes
            user32 = ctypes.windll.user32
            found = []

            @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
            def cb(hwnd, _):
                n = user32.GetWindowTextLengthW(hwnd)
                if n and user32.IsWindowVisible(hwnd):
                    buf = ctypes.create_unicode_buffer(n + 1)
                    user32.GetWindowTextW(hwnd, buf, n + 1)
                    if buf.value.strip() == "Path of Exile 2":
                        found.append(hwnd)
                return True
            user32.EnumWindows(cb, 0)
            if not found:
                return False
            user32.ShowWindow(found[0], 9)
            user32.SetForegroundWindow(found[0])
            time.sleep(0.25)
            return True
        except Exception:
            return False

    def _send_chat(self, lines):
        """Type chat lines into the game (worker thread; the game must be in front)."""
        if SAFE:
            raise RuntimeError("The Safe edition never clicks or presses keys.")
        try:
            old = pyperclip.paste()
        except Exception:
            old = None
        for line in lines:
            pyperclip.copy(line)
            pyautogui.press("enter")
            time.sleep(0.06)
            pyautogui.hotkey("ctrl", "a")
            pyautogui.hotkey("ctrl", "v")
            pyautogui.press("enter")
            time.sleep(0.12)
        time.sleep(0.15)
        if old is not None:
            try:
                pyperclip.copy(old)
            except Exception:
                pass

    def _chat_copy(self, action):
        """Safe edition: put the chat command on the clipboard for the player to paste. Nothing is typed."""
        if action not in ("invite", "trade", "kick", "thanks"):
            return self._no_input()
        lines = self._chat_lines(action)
        if not lines:
            self.sl_note.config(text="No buyer yet.", foreground="#e0a050")
            return
        line = lines[0]
        try:
            pyperclip.copy(line)
        except Exception as e:
            self.sl_note.config(text=f"Couldn't copy: {e}", foreground=RED)
            return
        self.sl_note.config(text=f"Copied {line}  ·  paste it in the game chat (Enter, Ctrl+V, Enter).",
                            foreground=GREEN)

    def _chat_action(self, action, from_game=False):
        """Send one chat command (or paste a stash search) to the game. One key or click = one command."""
        if INPUT_ERROR or self._running():
            return
        if action == "reprice":
            return self._shop_reprice(from_game)
        if action == "odds":
            return self.odds_hovered()
        if SAFE:
            return self._chat_copy(action)
        if action == "search":
            text = self.rx_saved_text(self.vars["hk_search_name"].get())
            if not text:
                self._log("Stash search key: choose a saved search on the Hotkeys page.", "#e0a050")
                return
            lines = None
        else:
            lines = self._chat_lines(action)
            if not lines:
                msg = "No buyer yet." if action in ("invite", "trade", "kick", "thanks") else "Nothing to send."
                if hasattr(self, "sl_note"):
                    self.sl_note.config(text=msg, foreground="#e0a050")
                return

        def work():
            try:
                if not from_game and not self._game_focus():
                    self.q.put(("log", "Couldn't find the game window to send the chat command.", RED))
                    return
                try:
                    old = pyperclip.paste()
                except Exception:
                    old = None
                if lines is None:                      # stash search: Ctrl+F, replace, paste
                    pyperclip.copy(text)
                    pyautogui.hotkey("ctrl", "f")
                    time.sleep(0.08)
                    pyautogui.hotkey("ctrl", "a")
                    pyautogui.hotkey("ctrl", "v")
                    pyautogui.press("enter")
                else:
                    for line in lines:
                        pyperclip.copy(line)
                        pyautogui.press("enter")
                        time.sleep(0.06)
                        pyautogui.hotkey("ctrl", "a")
                        pyautogui.hotkey("ctrl", "v")
                        pyautogui.press("enter")
                        time.sleep(0.12)
                time.sleep(0.2)
                if old is not None:
                    try:
                        pyperclip.copy(old)
                    except Exception:
                        pass
            except Exception as e:
                self.q.put(("log", f"Chat command failed: {e}", RED))
        threading.Thread(target=work, daemon=True).start()

    # ---------- Map tracker ----------
    # ---------- My shop (Ange) ----------
    SHOP_COLORS = {"undercut": "#e0a050", "slow": BLUE, "ok": GREEN, "unknown": MUTED, "done": MUTED}
    SHOP_WORDS = {"undercut": "Undercut", "slow": "Not selling", "ok": "OK", "unknown": "Not compared"}

    def _build_shop_tab(self):
        root = self._tab("My shop")
        root.columnconfigure(0, weight=1)
        root.columnconfigure(1, weight=1)
        head = tk.Frame(root, bg=BG)
        head.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 14))
        self._head(head, "My shop", "Watches what you sell with Ange: undercut, not selling, sold. Only reads the "
                                    "trade site.")
        c1, f1 = self._card(root, "YOUR SHOP")
        c1.grid(row=1, column=0, sticky="nsew", padx=(0, 6), pady=(0, 12))
        ttk.Label(f1, text="Account name").grid(row=1, column=0, sticky="w")
        en = ttk.Entry(f1, textvariable=self.vars["shop_account"], width=24)
        en.grid(row=1, column=1, sticky="w", padx=(12, 6))
        en.bind("<FocusOut>", lambda e: self._save_config(quiet=True))
        InfoIcon(f1, "Your account name with its #number, e.g. Name#1234 (pathofexile.com > My Account). The "
                     "trade site lists your shop under it.").grid(row=1, column=2, sticky="w")
        row = ttk.Frame(f1, style="Card.TFrame")
        row.grid(row=2, column=0, columnspan=3, sticky="w", pady=(12, 0))
        tipped(row, ttk.Checkbutton, "Checks your listings in the background. The game doesn't need to be open; "
                                     "this program does.", text="Check my shop every",
               variable=self.vars["shop_watch"], command=self._shop_toggle).pack(side="left")
        ttk.Spinbox(row, from_=10, to=240, increment=5, width=5, textvariable=self.vars["shop_every"],
                    command=lambda: self._save_config(quiet=True)).pack(side="left", padx=(8, 4))
        ttk.Label(row, text="min", style="Muted.TLabel").pack(side="left")
        ttk.Button(f1, text="Check now", style="Accent.TButton", command=lambda: self._shop_check(manual=True)
                   ).grid(row=3, column=0, sticky="w", pady=(12, 0))
        self.sh_note = ttk.Label(f1, text="", style="Muted.TLabel", wraplength=grown(380), justify="left")
        self.sh_note.grid(row=4, column=0, columnspan=3, sticky="w", pady=(10, 0))

        c2, f2 = self._card(root, "ALERTS")
        c2.grid(row=1, column=1, sticky="nsew", padx=(6, 0), pady=(0, 12))
        tipped(f2, ttk.Checkbutton, "When the cheapest similar listing from someone else is below your price.",
               text="Someone undercuts me", variable=self.vars["shop_alert_under"],
               command=lambda: self._save_config(quiet=True)).grid(row=1, column=0, columnspan=3, sticky="w")
        slow = ttk.Frame(f2, style="Card.TFrame")
        slow.grid(row=2, column=0, columnspan=3, sticky="w", pady=(4, 0))
        tipped(slow, ttk.Checkbutton, "When a listing is still there after this many hours.", text="Not sold after",
               variable=self.vars["shop_alert_slow"], command=lambda: self._save_config(quiet=True)).pack(side="left")
        ttk.Spinbox(slow, from_=1, to=168, width=5, textvariable=self.vars["shop_stale_h"],
                    command=lambda: self._save_config(quiet=True)).pack(side="left", padx=(8, 4))
        ttk.Label(slow, text="hours", style="Muted.TLabel").pack(side="left")
        tipped(f2, ttk.Checkbutton, "When a listing is gone since the last check: sold, or you took it down.",
               text="Something sold", variable=self.vars["shop_alert_sold"],
               command=lambda: self._save_config(quiet=True)).grid(row=3, column=0, columnspan=3, sticky="w",
                                                                   pady=(4, 0))
        ttk.Label(f2, text="Sent the way Settings > Alerts says (sound, notification, Discord). With a "
                           "Discord webhook they reach your phone. Your PC and this program must stay on.",
                  style="Muted.TLabel", wraplength=grown(380), justify="left").grid(row=4, column=0, columnspan=3,
                                                                             sticky="w", pady=(10, 0))

        c3, f3 = self._card(root, "LISTINGS")
        c3.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(0, 12))
        f3.columnconfigure(0, weight=1)
        cols = (("item", "Item", 230), ("price", "Your price", 90), ("similar", "Similar for", 130),
                ("age", "Listed", 70), ("status", "Status", 200), ("new", "Suggested", 90))
        tv = ttk.Treeview(f3, columns=[c[0] for c in cols], show="headings", height=9, selectmode="browse")
        for key, title, width in cols:
            tv.heading(key, text=title)
            tv.column(key, width=round(width * ui_scale(self)), stretch=key in ("item", "status"), anchor="w")
        for st, col in self.SHOP_COLORS.items():
            tv.tag_configure(st, foreground=col)
        tv.grid(row=1, column=0, sticky="ew")
        sb = ttk.Scrollbar(f3, orient="vertical", command=tv.yview)
        sb.grid(row=1, column=1, sticky="ns")
        tv.configure(yscrollcommand=sb.set)
        self.sh_tree = tv
        rules = ttk.Frame(f3, style="Card.TFrame")
        rules.grid(row=2, column=0, columnspan=2, sticky="w", pady=(10, 0))
        ttk.Label(rules, text="Suggest", style="Muted.TLabel").pack(side="left")
        ttk.Spinbox(rules, from_=1, to=50, width=4, textvariable=self.vars["shop_under"],
                    command=self._shop_rules).pack(side="left", padx=(6, 4))
        ttk.Label(rules, text="% under the cheapest similar one, or", style="Muted.TLabel").pack(side="left")
        ttk.Spinbox(rules, from_=1, to=50, width=4, textvariable=self.vars["shop_drop"],
                    command=self._shop_rules).pack(side="left", padx=(6, 4))
        ttk.Label(rules, text="% lower when it isn't selling. Never below half.", style="Muted.TLabel"
                  ).pack(side="left")

        if SAFE:
            c4, f4 = self._card(root, "NEW PRICE")
            c4.grid(row=3, column=0, columnspan=2, sticky="ew")
            f4.columnconfigure(0, weight=1)
            ttk.Label(f4, text="Copies the suggested price of the chosen listing (or the next one). Paste it into "
                               "Ange's price box yourself.", style="Muted.TLabel", wraplength=grown(640), justify="left"
                      ).grid(row=1, column=0, sticky="w")
            ttk.Button(f4, text="Copy suggested price", command=self._shop_copy_price).grid(row=1, column=1,
                                                                                         sticky="e", padx=(12, 0))
            self.after(5000, self._shop_tick)
            return
        c4, f4 = self._card(root, "REPRICE IN GAME")
        c4.grid(row=3, column=0, columnspan=2, sticky="ew")
        f4.columnconfigure(5, weight=1)
        ttk.Label(f4, text="Open Ange's shop on the tab with the item. The key Ctrl+clicks the next item with a "
                           "suggested price and types that price in. You check it and confirm. One key = one item.",
                  style="Muted.TLabel", wraplength=grown(760), justify="left").grid(row=1, column=0, columnspan=6,
                                                                             sticky="w")
        ttk.Label(f4, text="Key").grid(row=2, column=0, sticky="w", pady=(12, 0))
        cb = ttk.Combobox(f4, textvariable=self.vars["hk_reprice"], values=self.HK_KEYS, state="readonly", width=10)
        cb.grid(row=2, column=1, sticky="w", padx=(12, 16), pady=(12, 0))
        cb.bind("<<ComboboxSelected>>", lambda e: self._hk_apply())
        ttk.Label(f4, text="Tab").grid(row=2, column=2, sticky="w", pady=(12, 0))
        lay = ttk.Combobox(f4, textvariable=self.vars["shop_layout"], values=("Auto", "Normal", "Quad"),
                           state="readonly", width=8)
        lay.grid(row=2, column=3, sticky="w", padx=(12, 6), pady=(12, 0))
        lay.bind("<<ComboboxSelected>>", lambda e: self._save_config(quiet=True))
        InfoIcon(f4, "Where the item sits on screen comes from Settings > Screen calibration (the stash grid). "
                     "Auto: a quad tab when the item is beyond the 12th row or column.").grid(
            row=2, column=4, sticky="w", pady=(12, 0))
        ttk.Button(f4, text="Reprice selected", command=self._shop_reprice).grid(row=2, column=5, sticky="e",
                                                                                 pady=(12, 0))
        self.after(5000, self._shop_tick)

    def _shop_toggle(self):
        self._save_config(quiet=True)
        if self.vars["shop_watch"].get():
            self._shop_next_ts = 0.0

    def _shop_rules(self):
        self._save_config(quiet=True)
        if self.shop_rows:
            self._shop_rows_from(self.shop_raw)

    def _shop_tick(self):
        try:
            if self.vars["shop_watch"].get() and not self._shop_busy and time.time() >= self._shop_next_ts:
                self._shop_check()
        finally:
            self.after(30000, self._shop_tick)

    def _shop_check(self, manual=False):
        acct = (self.vars["shop_account"].get() or "").strip()
        if not re.match(r"^.+#\d{3,5}$", acct):
            self.sh_note.config(text="Type your account name with its #number first (e.g. Name#1234).",
                                foreground="#e0a050")
            return
        if self._shop_busy:
            return
        self._save_config(quiet=True)
        self._shop_busy = True
        every = max(10, int(self._num("shop_every") or 30)) * 60
        self._shop_next_ts = time.time() + every
        conv, league0, state = self._conv(), self.book.league, self.shop_state
        self.sh_note.config(text="Checking your shop...", foreground=MUTED)

        def work():
            try:
                index, client = self._market()
                league = league0 or self._league_now()
                total, raw = SH.listings(client, SH.my_query(acct), league, n=100)
                rows = [SH.row_of(r) for r in raw]
                gone = state.update(rows, acct)
                limited = False
                for r in state.due(rows, 8 if manual else 5, time.time(), every * 0.9):
                    try:
                        state.markets[r["id"]] = {"ts": time.time(), "mk": SH.market(client, r, league, conv, acct)}
                    except TR.RateLimited:
                        limited = True
                        break
                state.save()
                self.q.put(("shop_result", rows, gone, total, league, limited))
            except Exception as e:
                self.q.put(("shop_error", str(e)[:150]))
        threading.Thread(target=work, daemon=True).start()

    def _shop_rows_from(self, rows):
        """Status and suggestion for each listing (main thread: reads the rule settings)."""
        conv = self._conv()
        stale, drop, under = self._num("shop_stale_h") or 12, self._num("shop_drop") or 10, self._num("shop_under") or 5
        cpd, epc = self._rates()
        units = {"chaos": 1.0}
        if cpd:
            units["divine"] = float(cpd)
        if epc:
            units["exalted"] = 1.0 / float(epc)
        out = []
        for r in rows:
            mk = (self.shop_state.markets.get(r["id"]) or {}).get("mk")
            my = conv({"amount": r["amount"], "currency": r["currency"]})
            hours = SH.hours_listed(r["indexed"])
            status, reason, new, new_cur = SH.suggest(r, my, mk, hours, stale, drop, under, units=units)
            if not mk and status == "ok" and not reason:
                status = "unknown" if not SH.compare_queries(r) else "ok"
            out.append(dict(r, my=my, mk=mk, hours=hours, status=status, reason=reason, new=new, new_cur=new_cur))
        self.shop_raw, self.shop_rows = rows, out
        self._shop_fill()

    def _shop_fill(self):
        tv = self.sh_tree
        keep = tv.selection()
        tv.delete(*tv.get_children())
        order = {"undercut": 0, "slow": 1, "ok": 2, "unknown": 3}
        for r in sorted(self.shop_rows, key=lambda r: (order.get(r["status"], 9), -(r["my"] or 0))):
            done = r["id"] in self._shop_done
            price = f"{SH.nice_amount(r['amount'])} {r['currency']}" if r["amount"] is not None else "?"
            sim = (f"{self._fmt_chaos(r['mk']['min'])} · {self._sellers(r['mk'].get('n', 0))}" if r.get("mk")
                   else "—")
            age = f"{int(r['hours'])} h" if r["hours"] is not None else "?"
            word = self.SHOP_WORDS.get(r["status"], r["status"])
            status = f"{word}: {r['reason']}" if r["reason"] else word
            new = f"{r['new']} {r['new_cur']}" if r["new"] else ""
            if done:
                status, new = ("Price copied (next check confirms)" if SAFE else
                               "Repriced in game (next check confirms)"), ""
            tv.insert("", "end", iid=r["id"], values=(r["title"], price, sim, age, status, new),
                      tags=("done" if done else r["status"],))
        for i in keep:
            if tv.exists(i):
                tv.selection_set(i)

    def _shop_show(self, rows, gone, total, league, limited):
        self._shop_busy = False
        self._shop_done = {i for i in self._shop_done if any(r["id"] == i for r in rows)}
        self._shop_rows_from(rows)
        n_bad = sum(1 for r in self.shop_rows if r["status"] in ("undercut", "slow"))
        when = time.strftime("%H:%M")
        nxt = time.strftime("%H:%M", time.localtime(self._shop_next_ts)) if self.vars["shop_watch"].get() else ""
        self.sh_note.config(text=f"{len(rows)} listed in {league} · checked {when}" + (f" · next {nxt}" if nxt else "")
                            + (" · the trade site asked to slow down: more next time" if limited else ""),
                            foreground="#e0a050" if n_bad else GREEN)
        self.tabs.badge("My shop", "●" if n_bad else "")
        # alerts: each problem once, sold right away
        lines = []
        for g in gone:
            if self.vars["shop_alert_sold"].get():
                lines.append(f"Sold (or taken down): {g['title']} for {SH.nice_amount(g['amount'])} {g['currency']}")
        for r in self.shop_rows:
            if r["status"] == "undercut" and self.vars["shop_alert_under"].get() and \
                    self.shop_state.ping_once(r["id"], "undercut"):
                lines.append(f"Undercut: {r['title']}: {r['reason']}" + (f", try {r['new']} {r['new_cur']}"
                                                                         if r["new"] else ""))
            elif r["status"] == "slow" and self.vars["shop_alert_slow"].get() and \
                    self.shop_state.ping_once(r["id"], "slow"):
                lines.append(f"Not selling: {r['title']} ({r['reason']})" + (f", try {r['new']} {r['new_cur']}"
                                                                             if r["new"] else ""))
        self.shop_state.save()
        if lines:
            try:
                hook = (self.vars["alert_discord"].get() or "").strip()
                more = f"\n...and {len(lines) - 6} more" if len(lines) > 6 else ""
                AL.send("hit", "My shop", "\n".join(lines[:6]) + more, sound=bool(self.vars["alert_sound"].get()),
                        toast=bool(self.vars["alert_toast"].get()), webhook=hook if AL.valid_webhook(hook) else "")
            except Exception as e:
                self._log(f"Shop alert failed: {e}", RED)

    def _shop_cell(self, r):
        """Screen point of a listed item in Ange's tab (middle of the item), or None."""
        if r.get("x") is None or r.get("y") is None:
            return None
        x, y, w, h = int(r["x"]), int(r["y"]), int(r.get("w") or 1), int(r.get("h") or 1)
        lay = self.vars["shop_layout"].get()
        area = "quad" if lay == "Quad" or (lay == "Auto" and (x + w > 12 or y + h > 12)) else "stash"
        pts = {(rr, cc): (px, py) for rr, cc, px, py in self._grid_xy(area, {(y, x), (y + h - 1, x + w - 1)})}
        a, b = pts.get((y, x)), pts.get((y + h - 1, x + w - 1))
        if not a or not b:
            return None
        return (a[0] + b[0]) // 2, (a[1] + b[1]) // 2

    def _shop_copy_price(self):
        """Safe edition: the suggested price on the clipboard. Nothing in the game is touched."""
        sel = self.sh_tree.selection() if hasattr(self, "sh_tree") else ()
        todo = [r for r in self.shop_rows if r["new"] and r["id"] not in self._shop_done]
        r = next((x for x in self.shop_rows if sel and x["id"] == sel[0] and x["new"]), None) or \
            (todo[0] if todo else None)
        if not r:
            self.sh_note.config(text="No listing has a suggested price.", foreground="#e0a050")
            return
        try:
            pyperclip.copy(str(r["new"]))
        except Exception as e:
            self.sh_note.config(text=f"Couldn't copy: {e}", foreground=RED)
            return
        self._shop_done.add(r["id"])
        self.sh_note.config(text=f"Copied {r['new']} for {r['title']}. Paste it into Ange's price box.",
                            foreground=GREEN)

    def _shop_reprice(self, from_game=False):
        if self._no_input():
            return
        if INPUT_ERROR or self._running():
            return
        sel = self.sh_tree.selection() if hasattr(self, "sh_tree") else ()
        todo = [r for r in self.shop_rows if r["new"] and r["id"] not in self._shop_done]
        r = next((x for x in self.shop_rows if sel and x["id"] == sel[0] and x["new"]), None) or \
            (todo[0] if todo else None)
        if not r:
            self.sh_note.config(text="Nothing to reprice: no listing has a suggested price.", foreground="#e0a050")
            return
        cell = self._shop_cell(r)
        if not cell:
            self.sh_note.config(text="No screen position: Settings > Screen calibration > Fill all positions.",
                                foreground="#e0a050")
            return
        cfg, price = self._auto_cfg(), str(r["new"])

        def work():
            try:
                if not from_game and not self._game_focus():
                    self.q.put(("log", "Couldn't find the game window.", RED))
                    return
                pyautogui.moveTo(*cell)
                if cfg["dry_run"]:
                    self.q.put(("log", f"Dry run: the mouse is on {r['title']}. Nothing was clicked.", BLUE))
                    return
                time.sleep(0.08)
                ctrl_click(cfg["hold_ms"] / 1000)
                time.sleep(0.4)
                pyperclip.copy(price)
                pyautogui.hotkey("ctrl", "a")
                pyautogui.hotkey("ctrl", "v")
                self.q.put(("shop_done", r["id"]))
                switch = r["new_cur"] != r["currency"]
                self.q.put(("log", f"Reprice: {r['title']}: typed {price}. " + (
                    f"Switch the currency from {r['currency']} to {r['new_cur']}, then confirm." if switch else
                    f"Check it ({r['currency']}) and confirm."), "#e0a050" if switch else GREEN))
            except Exception as e:
                self.q.put(("log", f"Reprice failed: {e}", RED))
        threading.Thread(target=work, daemon=True).start()

    # ---------- Items: Vaal ----------
    def _build_vaal_tab(self):
        root = self._tab("Vaal")
        root.columnconfigure(0, weight=1)
        root.columnconfigure(1, weight=1)
        head = tk.Frame(root, bg=BG)
        head.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 14))
        self._head(head, "Vaal", "What a Vaal Orb can do to an item, and every corruption enchantment it can add.")
        c1, f1 = self._card(root, "ITEM")
        c1.grid(row=1, column=0, sticky="nsew", padx=(0, 6), pady=(0, 12))
        f1.columnconfigure(1, weight=1)
        types = self.vaal.item_types()
        if self.vars["vaal_cls"].get() not in types and types:
            self.vars["vaal_cls"].set(types[0])
        rows = (("Item type", "vaal_cls", types), ("Base", "vaal_base", []), ("Unique", "vaal_unique", []))
        self.vl_boxes = {}
        for r, (label, key, vals) in enumerate(rows, start=1):
            ttk.Label(f1, text=label).grid(row=r, column=0, sticky="w", pady=(0 if r == 1 else 8, 0))
            cb = ttk.Combobox(f1, textvariable=self.vars[key], values=vals, state="readonly", width=30)
            cb.grid(row=r, column=1, sticky="w", padx=(12, 0), pady=(0 if r == 1 else 8, 0))
            cb.bind("<<ComboboxSelected>>", lambda e, k=key: self._vaal_pick(k))
            self.vl_boxes[key] = cb
        bar = ttk.Frame(f1, style="Card.TFrame")
        bar.grid(row=5, column=0, columnspan=2, sticky="w", pady=(14, 0))
        tipped(bar, ttk.Button, "Copy an item in game (Ctrl+Alt+C) and press this: its type, base and any Vaal "
                                "enchantment it already has fill in here.", text="Use copied item",
               style="Accent.TButton", command=self._vaal_from_clipboard).pack(side="left")
        tipped(bar, ttk.Button, "Opens the craft odds window for the copied item with the Vaal Orb picked.",
               text="Craft odds", command=self._vaal_odds).pack(side="left", padx=(8, 0))
        self.vl_note = ttk.Label(f1, text="", style="Muted.TLabel", wraplength=grown(380), justify="left")
        self.vl_note.grid(row=6, column=0, columnspan=2, sticky="w", pady=(10, 0))

        c2, f2 = self._card(root, "OUTCOMES")
        c2.grid(row=1, column=1, sticky="nsew", padx=(6, 0), pady=(0, 12))
        f2.columnconfigure(0, weight=1)
        self.vl_out = tk.Frame(f2, bg=CARD)
        self.vl_out.grid(row=1, column=0, sticky="ew")

        c3, f3 = self._card(root, "VAAL ENCHANTMENTS")
        c3.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(0, 12))
        f3.columnconfigure(0, weight=1)
        self.vl_count = ttk.Label(f3, text="", style="Muted.TLabel")
        self.vl_count.grid(row=0, column=0, sticky="e")
        cols = (("want", "Want", 60), ("chance", "Chance", 80), ("text", "Enchantment", 520))
        tv = ttk.Treeview(f3, columns=[c[0] for c in cols], show="headings", height=10, selectmode="none")
        for key, title, width in cols:
            tv.heading(key, text=title, anchor="center" if key == "want" else "w")
            tv.column(key, width=round(width * ui_scale(self)), stretch=key == "text", anchor="center" if key == "want" else "w")
        tv.tag_configure("want", foreground=ACCENT)
        tv.grid(row=1, column=0, sticky="ew")
        sb = ttk.Scrollbar(f3, orient="vertical", command=tv.yview)
        sb.grid(row=1, column=1, sticky="ns")
        tv.configure(yscrollcommand=sb.set)
        tv.bind("<Button-1>", self._vaal_click)
        self.vl_tree = tv
        ttk.Label(f3, text="Click a row to want it. Wanted enchantments are starred in the craft odds window" +
                           ("." if SAFE else " and count for a Vaal step in the Custom route."), style="Muted.TLabel",
                  wraplength=grown(760),
                  justify="left").grid(row=2, column=0, columnspan=2, sticky="w", pady=(8, 0))
        self.vl_sum = tk.Label(f3, text="", bg=CARD, fg=TEXT, font=("Segoe UI Semibold", 12), anchor="w",
                               justify="left")
        self.vl_sum.grid(row=3, column=0, columnspan=2, sticky="w", pady=(10, 0))

        c4, f4 = self._card(root, "STASH SEARCH")
        c4.grid(row=3, column=0, columnspan=2, sticky="ew")
        f4.columnconfigure(0, weight=1)
        self.vl_rx = ttk.Entry(f4)
        self.vl_rx.grid(row=1, column=0, sticky="ew")
        ttk.Button(f4, text="Copy", command=self._vaal_copy_rx).grid(row=1, column=1, padx=(8, 0))
        self.vl_rx_note = ttk.Label(f4, text="", style="Muted.TLabel", wraplength=grown(760), justify="left")
        self.vl_rx_note.grid(row=2, column=0, columnspan=2, sticky="w", pady=(8, 0))
        self._vaal_pick("vaal_cls", keep=True)

    def _vaal_uniques(self, cls):
        return sorted(u for t in self.vaal.unique_types() if cls in self.vaal.classes_of_unique_type(t)
                      for u in self.vaal.uniques.get(t, []))

    def _vaal_pick(self, key, keep=False):
        cls = self.vars["vaal_cls"].get()
        if key == "vaal_cls":
            bases = self.vaal.bases(cls)
            self.vl_boxes["vaal_base"].config(values=["Any base"] + bases)
            if not keep or self.vars["vaal_base"].get() not in bases:
                self.vars["vaal_base"].set("Any base")
            uniq = self._vaal_uniques(cls)
            self.vl_boxes["vaal_unique"].config(values=["Not a unique"] + uniq)
            if not keep or self.vars["vaal_unique"].get() not in uniq:
                self.vars["vaal_unique"].set("Not a unique")
        self._vaal_refresh()

    def _vaal_now(self):
        cls = self.vars["vaal_cls"].get()
        base = self.vars["vaal_base"].get()
        base = None if base in ("", "Any base") else base
        uniq = self.vars["vaal_unique"].get()
        uniq = None if uniq in ("", "Not a unique") else uniq
        return cls, base, uniq, False      # the Omen of Corruption can't be obtained since 0.5.0

    def _vaal_refresh(self):
        if not hasattr(self, "vl_tree"):
            return
        self._save_config(quiet=True)
        cls, base, uniq, omen = self._vaal_now()
        for w in self.vl_out.winfo_children():
            w.destroy()
        outs = self.vaal.outcomes(cls, base, bool(uniq), None, omen)
        for r, o in enumerate(outs):
            tk.Label(self.vl_out, text=f"{o['p'] * 100:.0f}%", bg=CARD, fg=VAAL_C if o["key"] in
                     ("enchant", "socket", "values") else TEXT, font=("Segoe UI Semibold", 13), width=5,
                     anchor="w").grid(row=r, column=0, sticky="nw", pady=3)
            tk.Label(self.vl_out, text=o["name"], bg=CARD, fg=TEXT, font=("Segoe UI", 11), anchor="w"
                     ).grid(row=r, column=1, sticky="w")
            tk.Label(self.vl_out, text=o["detail"], bg=CARD, fg=MUTED, font=("Segoe UI", 9), anchor="w",
                     wraplength=grown(260), justify="left").grid(row=r, column=2, sticky="w", padx=(10, 0))
        rows = self.vaal.enchant_chances(cls, base, bool(uniq), None, omen)
        pool, varies = self.vaal.pool(cls, base)
        want = set(self.vaal_targets)
        tv = self.vl_tree
        tv.delete(*tv.get_children())
        rows.sort(key=lambda x: (x[0] not in want, VA.sort_key(x[1])))
        for mid, text, p in rows:
            tv.insert("", "end", iid=mid, values=("★" if mid in want else "", f"{p * 100:.1f}%", text),
                      tags=("want",) if mid in want else ())
        self.vl_count.config(text=f"{len(rows)} possible" + ("  ·  bases differ: pick one for exact chances"
                                                              if varies else ""))
        got = [r for r in rows if r[0] in want]
        if got:
            p = sum(r[2] for r in got)
            price, missing = self._pl_price_div({"kind": "Vaal", "tier": "Orb", "omen": "None"})
            cpd, epc = self._rates()
            note = self._price_note("Vaal Orb")
            cost = f"  ·  about {PR.fmt_div(price / p, cpd, epc)}" + (f" ({note})" if note else "") \
                if price and not missing and p else ""
            self.vl_sum.config(text=f"{p * 100:.1f}% per Vaal Orb to get a wanted enchantment  ·  about "
                                    f"{1 / p:,.0f} items{cost}", fg=ACCENT)
        else:
            self.vl_sum.config(text="Want an enchantment to see your chance per Vaal Orb.", fg=MUTED)
        note = []
        if uniq:
            note.append(f"{uniq}: a unique, so the values outcome multiplies every number by 0.78 to 1.22.")
        if base is None and cls in VA.WEAPONS | VA.ARMOUR:
            note.append("Pick a base to see how many sockets still fit.")
        if not self.vl_note.cget("text").startswith("From the copied item"):
            self.vl_note.config(text="  ".join(note))
        self._vaal_regex(got, rows)
        ov = getattr(self, "odds_win", None)
        if ov is not None and ov.kind == "Vaal":
            try:
                ov.redraw()
            except Exception:
                pass

    def _vaal_click(self, e):
        mid = self.vl_tree.identify_row(e.y)
        if not mid:
            return
        if mid in self.vaal_targets:
            self.vaal_targets.remove(mid)
        else:
            self.vaal_targets.append(mid)
        self.vars["vaal_targets"].set(json.dumps(self.vaal_targets))
        self._vaal_refresh()

    def _vaal_regex(self, got, rows):
        """Stash search text for the wanted enchantments: the shortest piece of each that no other enchantment of
        this item type has."""
        if not got:
            self.vl_rx.delete(0, "end")
            self.vl_rx_note.config(text="Want an enchantment to get search text for it.")
            return
        def norm(t):
            return re.sub(r"\s+", " ", re.sub(r"[^a-z ]+", " ", (t or "").lower())).strip()
        cls = self.vars["vaal_cls"].get()
        others_all = {norm(t) for _i, t, _p in rows}
        others_all |= {norm(f.label()) for f in self.affixes.classes.get(cls, {}).values()}   # normal mods too
        others_all |= {"item level", "requires level", "quality", "sockets", "corrupted", "rarity"}
        parts = []
        for mid, text, _p in got:
            mine = norm(text)
            others = [o for o in others_all if o and o != mine]
            snip = self._word_snippet(mine, others) or mine
            parts.append(snip.strip())
        rx = '"' + "|".join(parts) + '"'
        self.vl_rx.delete(0, "end")
        self.vl_rx.insert(0, rx)
        self.vl_rx_note.config(text=f"{len(rx)} characters. Paste it in the stash search. It also finds the same "
                                    "stat when it isn't an enchantment, so check the red line.")

    @staticmethod
    def _word_snippet(text, others, minlen=5):
        """Shortest piece of `text` that starts at a word and is in none of `others` ('chaos r', not 'to ch')."""
        starts = [0] + [i + 1 for i, ch in enumerate(text) if ch == " "]
        for L in range(minlen, len(text) + 1):
            for i in starts:
                piece = text[i:i + L]
                if len(piece) < L or piece.endswith(" "):
                    continue
                if not any(piece in o for o in others):
                    return piece
        return None

    def _vaal_copy_rx(self):
        try:
            pyperclip.copy(self.vl_rx.get())
            self.vl_rx_note.config(text="Copied.")
        except Exception as e:
            self.vl_rx_note.config(text=f"Couldn't copy: {e}")

    def _vaal_from_clipboard(self):
        try:
            text = pyperclip.paste() or ""
        except Exception:
            text = ""
        if "Rarity:" not in text:
            self.vl_note.config(text="No item in the clipboard. Copy one in game with Ctrl+Alt+C first.")
            return
        res = AX.analyze_item(self._tr(text), self.affixes, self.pool, self.extra)
        cls, base = res.get("item_class"), res.get("base")
        if cls not in self.vaal.classes:
            self.vl_note.config(text=f"{cls or 'This item'} has no Vaal enchantments in the game data.")
            return
        self.vars["vaal_cls"].set(cls)
        self._vaal_pick("vaal_cls")
        if base in self.vaal.bases(cls):
            self.vars["vaal_base"].set(base)
        if (res.get("rarity") or "").lower() == "unique" and res.get("name") in self._vaal_uniques(cls):
            self.vars["vaal_unique"].set(res["name"])
        info = self.vaal.read(text, cls, base)
        bits = [f"From the copied item: {res.get('name') or base}."]
        if info["corrupted"]:
            bits.append("It is already corrupted" + (": " + "; ".join(l for _m, l in info["enchants"])
                                                    if info["enchants"] else ".") )
        if info["sockets"] is not None and self.vaal.size(cls, base):
            w, h = self.vaal.size(cls, base)
            bits.append(f"{info['sockets']} socket(s), room for {max(0, w * h - info['sockets'])} more.")
        self.vl_note.config(text="  ".join(bits))
        self._vaal_refresh()

    def _vaal_odds(self):
        try:
            text = pyperclip.paste() or ""
        except Exception:
            text = ""
        self.open_odds(self._tr(text))
        if self.odds_win is not None:
            self.odds_win.pick("Vaal")

    def _build_maps_tab(self):
        root = self._tab("Map tracker")
        root.columnconfigure(0, weight=1)
        head = tk.Frame(root, bg=BG)
        head.grid(row=0, column=0, sticky="ew", pady=(0, 14))
        self._head(head, "Map tracker", "Times every map from the game's log: how long, how many deaths, maps per hour.")
        self.maps = LG.MapTracker(DATA_DIR)
        c1, f1 = self._card(root, "NOW")
        c1.grid(row=1, column=0, sticky="ew", pady=(0, 12))
        self.mp_now = tk.Label(f1, text="Not in a map", bg=CARD, fg=TEXT, font=("Segoe UI Semibold", 15), anchor="w")
        self.mp_now.grid(row=1, column=0, columnspan=4, sticky="w")
        self.mp_now_sub = tk.Label(f1, text="Open a map and it starts by itself.", bg=CARD, fg=MUTED,
                                   font=("Segoe UI", 9), anchor="w")
        self.mp_now_sub.grid(row=2, column=0, columnspan=4, sticky="w", pady=(0, 12))
        self.mp_tiles = {}
        for i, (key, label) in enumerate((("maps", "Maps this session"), ("avg", "Average time"),
                                          ("per_hour", "Maps per hour"), ("deaths", "Deaths"))):
            self.mp_tiles[key] = self._stat(f1, 3, i, label)
            f1.columnconfigure(i, weight=1)
        c2, f2 = self._card(root, "HISTORY")
        c2.grid(row=2, column=0, sticky="ew")
        f2.columnconfigure(0, weight=1)
        cols = (("start", "Started", 150), ("name", "Map", 220), ("level", "Level", 60), ("minutes", "Time", 80),
                ("deaths", "Deaths", 70), ("entries", "Portals", 70))
        tv = ttk.Treeview(f2, columns=[c[0] for c in cols], show="headings", height=12, selectmode="browse")
        for key, title, width in cols:
            tv.heading(key, text=title)
            tv.column(key, width=round(width * ui_scale(self)), stretch=key == "name", anchor="w")
        tv.grid(row=1, column=0, sticky="ew")
        sb = ttk.Scrollbar(f2, orient="vertical", command=tv.yview)
        sb.grid(row=1, column=1, sticky="ns")
        tv.configure(yscrollcommand=sb.set)
        self.mp_tree = tv
        self._mp_fill_history()
        self.after(1000, self._mp_tick)

    def _mp_fill_history(self):
        self.mp_tree.delete(*self.mp_tree.get_children())
        for r in reversed(LG.history(DATA_DIR, 200)):
            try:
                mins = float(r.get("minutes") or 0)
            except ValueError:
                mins = 0
            self.mp_tree.insert("", "end", values=(r.get("start", ""), LG.nice_area(r.get("area", "")),
                                                   r.get("level", ""), f"{int(mins)}:{int(mins % 1 * 60):02d}",
                                                   r.get("deaths", ""), r.get("entries", "")))

    def _mp_refresh(self):
        self._mp_fill_history()
        self._mp_tick(once=True)

    def _mp_tick(self, once=False):
        try:
            m = self.maps
            cur = m.cur
            if cur:
                secs = int(m.current_secs())
                self.mp_now.config(text=f"{cur['name']}  ·  level {cur['level']}", fg=TEXT)
                self.mp_now_sub.config(text=f"{secs // 60}:{secs % 60:02d} inside  ·  {cur['deaths']} death(s)  ·  "
                                            + ("in the map" if m.inside else "out of the map (portal back in to continue)"))
            st = m.stats()
            self.mp_tiles["maps"].config(text=str(st["maps"]))
            self.mp_tiles["avg"].config(text=f"{int(st['avg_min'])}:{int(st['avg_min'] % 1 * 60):02d}")
            self.mp_tiles["per_hour"].config(text=f"{st['per_hour']:.1f}")
            self.mp_tiles["deaths"].config(text=str(st["deaths"]))
        except Exception:
            pass
        if not once:
            self.after(1000, self._mp_tick)

    # ---------- Hotkeys ----------
    HK_ACTIONS = (("hideout", "Go to your hideout", "/hideout"), ("kingsmarch", "Go to Kingsmarch", "/kingsmarch"),
                  ("exit", "Exit to character select", "/exit"), ("invite", "Invite the last buyer", "/invite"),
                  ("trade", "Trade with the last buyer", "/tradewith"), ("thanks", "Thank the last buyer", "@buyer Thanks!"),
                  ("search", "Paste a saved stash search", "Ctrl+F + paste"),
                  ("reprice", "Reprice the next shop item", "see My shop"),
                  ("odds", "Craft odds on the copied item" if SAFE else "Craft odds on the hovered item", "overlay"), ("custom", "Your own chat line", ""))
    HK_KEYS = ("Off", "f1", "f2", "f3", "f4", "f5", "f11", "f12", "home", "end", "insert", "page_up", "page_down")

    def _hk_actions(self):
        """Safe edition: only the craft odds key, which reads the item the player copied."""
        return tuple(a for a in self.HK_ACTIONS if a[0] == "odds") if SAFE else self.HK_ACTIONS

    def _build_hotkeys_tab(self):
        root = self._tab("Hotkeys")
        root.columnconfigure(0, weight=1)
        head = tk.Frame(root, bg=BG)
        head.grid(row=0, column=0, sticky="ew", pady=(0, 14))
        self._head(head, "Hotkeys", f"Copy an item in the game with {COPY_NAME}, then press a key to read it. "
                                    "The program never presses a key for you." if SAFE else
                   "One key in the game = one chat command. Pick a key for what you use.")
        c1, f1 = self._card(root, "CRAFT ODDS KEY" if SAFE else "CHAT KEYS")
        c1.grid(row=1, column=0, sticky="ew", pady=(0, 12))
        f1.columnconfigure(2, weight=1)
        for r, (act, label, what) in enumerate(self._hk_actions(), start=1):
            ttk.Label(f1, text=label).grid(row=r, column=0, sticky="w", pady=4)
            var = self.vars[f"hk_{act}"]
            if not var.get():
                var.set("Off")
            cb = ttk.Combobox(f1, textvariable=var, values=self.HK_KEYS, state="readonly", width=10)
            cb.grid(row=r, column=1, sticky="w", padx=(16, 16))
            cb.bind("<<ComboboxSelected>>", lambda e: self._hk_apply())
            if act == "search":
                saved = []
                try:
                    saved = sorted(json.loads(self.vars["rx_saved"].get() or "{}"))
                except Exception:
                    pass
                sb = ttk.Combobox(f1, textvariable=self.vars["hk_search_name"], values=saved, state="readonly",
                                  width=22)
                sb.grid(row=r, column=2, sticky="w")
                sb.bind("<<ComboboxSelected>>", lambda e: self._save_config(quiet=True))
                sb.bind("<Button-1>", lambda e, sb=sb: sb.config(values=sorted(
                    json.loads(self.vars["rx_saved"].get() or "{}"))))
                Tooltip(sb, "Which of the Search regex tab's saved searches the key pastes.")
            elif act == "custom":
                en = ttk.Entry(f1, textvariable=self.vars["hk_custom_text"], width=30)
                en.grid(row=r, column=2, sticky="w")
                Tooltip(en, "Any chat line, e.g. /itemfilter or a message to your guild.")
            else:
                ttk.Label(f1, text=what, style="Muted.TLabel").grid(row=r, column=2, sticky="w")
        self.hk_note = ttk.Label(f1, text="", style="Muted.TLabel")
        self.hk_note.grid(row=len(self._hk_actions()) + 1, column=0, columnspan=3, sticky="w", pady=(10, 0))
        c2, f2 = self._card(root, "PROGRAM KEYS")
        c2.grid(row=2, column=0, sticky="ew")
        keys = (("Item check", "check"), ("Price check", "price"))
        if not SAFE:
            keys = (("Start", "start"), ("Pause / resume", "pause"), ("Stop", "stop")) + keys
        for r, (label, key) in enumerate(keys, start=1):
            ttk.Label(f2, text=label).grid(row=r, column=0, sticky="w", pady=2)
            ttk.Label(f2, text=hk_show(HOTKEYS[key]), style="Muted.TLabel").grid(row=r, column=1, sticky="w",
                                                                                  padx=(16, 0))
        self._hk_apply()

    def _hk_apply(self):
        keys, clash = {}, []
        for act, label, _w in self._hk_actions():
            k = (self.vars[f"hk_{act}"].get() or "Off").lower()
            if k in ("off", ""):
                continue
            if k in keys.values() or k in HOTKEYS.values():
                clash.append(label)
                continue
            keys[act] = k
        self.chat_keys = {k: a for a, k in keys.items()}
        if hasattr(self, "hk_note"):
            self.hk_note.config(text=("Same key twice: " + ", ".join(clash)) if clash else
                                (f"{len(keys)} key(s) on." if keys else "No keys on."),
                                foreground="#e0a050" if clash else MUTED)
        self._save_config(quiet=True)

    def _is_weapon(self, info):
        cls = info.get("item_class")
        return any(r["Category"] == "Weapons" for f in self.affixes.classes.get(cls, {}).values()
                   for r in f.tiers.get("T1", [])[:1])

    def _trade_note(self, text, color):
        if hasattr(self, "chk_trade_note"):
            self.chk_trade_note.config(text=text, fg=color)

    def check_text(self, text, popup=False):
        res = AX.analyze_item(text, self.affixes, self.pool, self.extra)
        self.chk_last = res
        self.chk_text = text
        self._lang_ask(text, res)
        if not res["item_class"]:
            self.chk_title.config(text="That isn't item text")
            self.chk_sub.config(text=f"Hover an item in the game and press {COPY_NAME} first.")
            self.chk_sum.config(text="")
            return res
        title = res["base"] or res["item_class"]
        if (res["rarity"] or "").lower() == "unique" and res.get("name") and res["name"] != title:
            title = f"{res['name']}   ·   {title}"
        self.chk_title.config(text=f"{title}   ·   {res['rarity'] or '?'}")
        sub = [res["item_class"]]
        if res["ilvl"]:
            sub.append(f"item level {res['ilvl']}")
        if res["base"]:
            g = self.pool.group(res["item_class"], res["base"])
            if g and g != "Standard":
                sub.append(g)
        self.chk_sub.config(text="   ·   ".join(sub))
        mods = res["mods"]
        good = [m for m in mods if m["tier"] in (1, 2)]
        lines = []
        if mods:
            lines.append(f"{len(good)} of {len(mods)} mods are T1 or T2.")
        op = res.get("open", {})
        if op.get("cap") and res["advanced"]:
            lines.append(f"Open: {op['prefix']} prefix, {op['suffix']} suffix.")
        if res.get("rune"):
            kind = self.pool.runes.get(res["rune"], {}).get("kind", "")
            lines.append(f"{res['rune']} is in it: {kind} modifiers can roll too.")
        other = res.get("other", [])
        rolls = [o["roll"] for o in other if o["roll"] is not None]
        if rolls:
            top = sum(1 for r in rolls if r >= 0.999)
            lines.append(f"Rolls (where each number sits in its range): {round(100 * sum(rolls) / len(rolls))}% "
                         "on average"
                         + (f", {top} of {len(rolls)} at the top." if top else "."))
        waystone = res["item_class"] in ("Waystones", "Tablet", "Tablets")   # checked below, no tiers needed
        if not res.get("described", res["advanced"]) and not waystone:
            lines.append(f"No tier names in the text: copy the item with {COPY_NAME} for tiers.")
        if not res["known_class"] and not other and not waystone:
            lines.append(f"No tier data for {res['item_class']}.")
        self.chk_sum.config(text="   ".join(lines))
        for w in self.chk_box.winfo_children():
            w.destroy()
        self.chk_lines = [f"{title} ({res['rarity']}) " + " ".join(lines)]
        for m in mods:
            row = tk.Frame(self.chk_box, bg=CARD)
            row.pack(fill="x", pady=3)
            bg, fg = self.tier_colors(m["tier"])
            chip = f"T{m['tier']}" if m["tier"] else "?"
            tk.Label(row, text=chip, bg=bg, fg=fg, font=("Segoe UI Semibold", 10), width=4).pack(side="left",
                                                                                                padx=(0, 8))
            tk.Label(row, text=f"of {m['tiers']}" if m["tiers"] else "", bg=CARD, fg=MUTED, font=("Segoe UI", 8),
                     width=5, anchor="w").pack(side="left")
            affix_tag(row, m["kind"]).pack(side="left")
            body = tk.Frame(row, bg=CARD)
            body.pack(side="left", fill="x", expand=True)
            text_line = "  /  ".join(m["lines"]) or "(no text)"
            tk.Label(body, text=text_line, bg=CARD, fg=TEXT, font=("Segoe UI", 10), anchor="w", justify="left",
                     wraplength=grown(620)).pack(anchor="w")
            extra = [f'"{m["name"]}"'] if m["name"] else []
            if m["flags"]:
                extra.append(m["flags"].upper())
            if m.get("roll") is not None:
                extra.append(f"roll {round(100 * m['roll'])}%")
            tk.Label(body, text="   ".join(extra), bg=CARD, fg=MUTED, font=("Segoe UI", 8), anchor="w").pack(anchor="w")
            self.chk_lines.append(f"[{chip}{'/' + str(m['tiers']) if m['tiers'] else ''}] {m['kind']}: {text_line}"
                                  + (f" ({m['flags']})" if m["flags"] else ""))
        for o in other:
            row = tk.Frame(self.chk_box, bg=CARD)
            row.pack(fill="x", pady=3)
            chip = f"{round(100 * o['roll'])}%" if o["roll"] is not None else "—"
            bg, fg = self.roll_colors(o["roll"])
            tk.Label(row, text=chip, bg=bg, fg=fg, font=("Segoe UI Semibold", 10), width=5).pack(side="left",
                                                                                               padx=(0, 8))
            affix_tag(row, o["kind"]).pack(side="left", padx=(28, 0))
            body = tk.Frame(row, bg=CARD)
            body.pack(side="left", fill="x", expand=True)
            text_line = "  /  ".join(o["lines"])
            tk.Label(body, text=text_line, bg=CARD, fg=TEXT, font=("Segoe UI", 10), anchor="w", justify="left",
                     wraplength=grown(620)).pack(anchor="w")
            tk.Label(body, text=o["label"], bg=CARD, fg=MUTED, font=("Segoe UI", 8), anchor="w").pack(anchor="w")
            self.chk_lines.append(f"[{chip}] {o['kind']}: {text_line}")
        vaal = self.vaal.read(text, res["item_class"], res["base"] or None)
        npool = len(self.vaal.pool(res["item_class"], res["base"] or None)[0])
        for mid, line in vaal["enchants"]:
            row = tk.Frame(self.chk_box, bg=CARD)
            row.pack(fill="x", pady=3)
            tk.Label(row, text="VAAL", bg="#3a1f22", fg=VAAL_C, font=("Segoe UI Semibold", 9), width=5
                     ).pack(side="left", padx=(0, 8))
            body = tk.Frame(row, bg=CARD)
            body.pack(side="left", fill="x", expand=True, padx=(28, 0))
            tk.Label(body, text=line, bg=CARD, fg=VAAL_C, font=("Segoe UI", 10), anchor="w", justify="left",
                     wraplength=grown(620)).pack(anchor="w")
            info = ["Vaal enchantment"]
            m = self.vaal.mods.get(mid) if mid else None
            if m:
                info.append(f"range {m['text']}")
                v = TR.line_value(line)
                if v is not None and len(m["stats"]) == 1:
                    lo, hi = sorted((abs(m["stats"][0][1]), abs(m["stats"][0][2])))
                    if hi > lo:
                        info.append(f"roll {round(100 * max(0, min(1, (abs(v) - lo) / (hi - lo))))}%")
                if npool:
                    info.append(f"1 of {npool} for this item type")
            tk.Label(body, text="   ·   ".join(info), bg=CARD, fg=MUTED, font=("Segoe UI", 8), anchor="w"
                     ).pack(anchor="w")
            self.chk_lines.append(f"[VAAL] {line}")
        if res["item_class"] in self.vaal.classes and not vaal["corrupted"] and npool:
            pe = next((o["p"] for o in self.vaal.outcomes(res["item_class"], res["base"] or None,
                                                          (res["rarity"] or "").lower() == "unique", vaal["sockets"])
                       if o["key"] == "enchant"), 0)
            self.chk_sum.config(text=self.chk_sum.cget("text") + f"   Vaal Orb: {pe * 100:.0f}% to add one of {npool} "
                                                                  "enchantments (Vaal page).")
        if not mods and not other and not vaal["enchants"]:
            tk.Label(self.chk_box, text="Its mods are in the Waystone check below." if waystone else "No mods to show.",
                     bg=CARD, fg=MUTED, font=("Segoe UI", 10)).pack(anchor="w")
        self._vs_show(text, res)
        try:
            self._cr_show(text, res)
        except Exception as e:                  # never let this card break Item check
            self.cr_last = None
            self._log(f"What can still roll: {e}", MUTED)
        try:
            self._wc_show(text, res)
        except Exception as e:
            self.wc_last = None
            self._log(f"Waystone check: {e}", MUTED)
        if popup and self.vars["check_popup"].get():
            self._check_popup(res)
        return res

    @staticmethod
    def roll_colors(roll):
        """Chip colours for a roll (0..1): the top of the range gold, high green, the rest grey."""
        if roll is None:
            return "#24272e", MUTED
        if roll >= 0.999:
            return ACCENT, "#14161a"
        if roll >= 0.8:
            return GREEN, "#0c1a10"
        if roll >= 0.5:
            return BORDER, TEXT
        return "#24272e", MUTED

    def check_clipboard(self):
        try:
            text = self.clipboard_get()
        except Exception:
            text = ""
        self.tabs.select(self.check_tab_index)
        self.check_text(text)

    def copy_check(self):
        if self.chk_lines:
            self.clipboard_clear()
            self.clipboard_append("\n".join(self.chk_lines))

    def check_hovered(self, price=False):
        """F6: copy the item under the mouse (no click) and show its tiers. F7 (price=True): the same, then open
        its trade search."""
        if INPUT_ERROR or self._running():
            return
        if SAFE:                        # the player copied the item themselves: read what they copied
            self.q.put(("check_price" if price else "check", self._tr(self._clipboard_item())))
            return
        hold = self._waits()["hold_ms"] / 1000

        def work():
            try:
                try:
                    pyperclip.copy("")
                except Exception:
                    pass
                send_copy(hold, self._plain())
                text = ""
                for _ in range(30):
                    time.sleep(0.03)
                    text = pyperclip.paste() or ""
                    if "Rarity:" in text:
                        break
                self.q.put(("check_price" if price else "check", self._tr(text)))
            except Exception as e:
                self.q.put(("log", f"Item check failed: {e}", RED))
        threading.Thread(target=work, daemon=True).start()

    def _clipboard_item(self):
        """Safe edition: the item text the player copied with Ctrl+Alt+C, or '' (nothing is pressed for them)."""
        try:
            text = pyperclip.paste() or ""
        except Exception:
            text = ""
        if "Rarity:" not in text:
            self._log(f"Nothing copied: hover the item in the game and press {COPY_NAME} first, then this key.",
                      "#e0a050")
        return text

    # ---------- is it safe? ----------
    def _build_trust_tab(self):
        root = self._tab("Is it safe?")
        root.columnconfigure(0, weight=1)
        head = tk.Frame(root, bg=BG)
        head.grid(row=0, column=0, sticky="ew", pady=(0, 14))
        self._head(head, "Is it safe?", "What this app does, what it never does, and how to check that yourself.", section="ABOUT THIS APP")
        c1, f1 = self._card(root, "WHAT IT DOES AND DOESN'T DO")
        c1.grid(row=1, column=0, sticky="ew", pady=(0, 12))
        f1.columnconfigure(1, weight=1)
        for r, (good, text) in enumerate(TU.facts(SAFE), start=1):
            ttk.Label(f1, text="✓" if good else "!", foreground=GREEN if good else ORANGE, font=("Segoe UI Semibold", 11),
                      width=2).grid(row=r, column=0, sticky="nw", pady=3)
            lb = ttk.Label(f1, text=text, justify="left", wraplength=grown(700))
            lb.grid(row=r, column=1, sticky="w", pady=3)
            self._fit_wrap(lb, pad=48)
        c2, f2 = self._card(root, "IS YOUR DOWNLOAD THE REAL ONE?")
        c2.grid(row=2, column=0, sticky="ew", pady=(0, 12))
        f2.columnconfigure(0, weight=1)
        bar = ttk.Frame(f2, style="Card.TFrame")
        bar.grid(row=1, column=0, sticky="w")
        self.tu_btn = tipped(bar, ttk.Button, "Asks GitHub for this version and compares it with the copy you are running.",
                             text="Check my copy", style="Accent.TButton", command=self._tu_check)
        self.tu_btn.pack(side="left")
        ttk.Button(bar, text="Open the download page", command=lambda: self._open_url(UP.RELEASES_PAGE)).pack(side="left", padx=(8, 0))
        self.tu_note = tk.Label(f2, text="", bg=CARD, fg=MUTED, font=("Segoe UI", 10), justify="left", anchor="w", wraplength=grown(700))
        self.tu_note.grid(row=2, column=0, sticky="ew", pady=(8, 0))
        self._fit_wrap(self.tu_note)
        lb = ttk.Label(f2, text=TU.doubt(),
                       style="Muted.TLabel", justify="left", wraplength=grown(700))
        lb.grid(row=3, column=0, sticky="w", pady=(6, 0))
        self._fit_wrap(lb)
        c3, f3 = self._card(root, "WEBSITES IT CONTACTS")
        c3.grid(row=3, column=0, sticky="ew", pady=(0, 12))
        f3.columnconfigure(2, weight=1)
        self.tu_sites = f3
        self._tu_sites()
        foot = tk.Frame(root, bg=BG)
        foot.grid(row=4, column=0, sticky="ew")
        self.tu_copy = tipped(foot, ttk.Button, "Copies this page as text, to show a friend.", text="Copy this page", command=self._tu_copy)
        self.tu_copy.pack(side="left")
        tk.Label(foot, text=GGG_NOTICE, bg=BG, fg=MUTED, font=("Segoe UI", 8)).pack(side="left", padx=(14, 0))

    def _tu_sites(self):
        """The websites, and how often each was asked since the app started. Filled again when the page is opened."""
        for w in list(self.__dict__.get("_tu_rows", [])):
            w.destroy()
        self._tu_rows, f = [], self.tu_sites
        r = 1
        for row in TU.site_rows():
            col = RED if row["unknown"] else TEXT
            a_ = ttk.Label(f, text=row["name"], foreground=col, font=("Segoe UI Semibold", 10))
            a_.grid(row=r, column=0, sticky="nw", pady=(6, 0))
            n = row["asked"]
            b_ = ttk.Label(f, text=f"asked {n}x" if n else "not asked", foreground=col if n else MUTED, font=("Segoe UI", 9))
            b_.grid(row=r, column=1, sticky="nw", padx=(16, 16), pady=(7, 0))
            c_ = ttk.Label(f, text=row["why"], foreground=col, justify="left", wraplength=grown(520))
            c_.grid(row=r, column=2, sticky="w", pady=(6, 0))
            d_ = ttk.Label(f, text="It's told: " + row["sent"], style="Muted.TLabel", justify="left", wraplength=grown(520))
            d_.grid(row=r + 1, column=2, sticky="w")
            self._tu_rows += [a_, b_, c_, d_]
            r += 2
        e_ = ttk.Label(f, text="Counted since you started the app. Like any website you visit, each one sees your internet address.",
                       style="Muted.TLabel", justify="left", wraplength=grown(700))
        e_.grid(row=r, column=0, columnspan=3, sticky="w", pady=(10, 0))
        self._tu_rows.append(e_)

    def _tu_check(self):
        if self.__dict__.get("_tu_busy"):
            return
        self._tu_busy = True
        self.tu_note.config(text="Asking GitHub...", fg=MUTED)

        def work():
            try:
                if getattr(sys, "frozen", False):
                    out = TU.check_exe(DK.own_file(), APP_VERSION, EDITION)
                else:
                    out = TU.check_folder(os.path.dirname(os.path.abspath(__file__)), APP_VERSION, EDITION)
            except Exception as e:
                out = ("unknown", f"Couldn't check it: {e}")
            self.q.put(("trust",) + tuple(out))
        threading.Thread(target=work, daemon=True).start()

    def _tu_copy(self):
        lines = [f"{APP_NAME} {APP_VERSION}: is it safe?", ""]
        lines += [("+ " if good else "! ") + text for good, text in TU.facts(SAFE)] + ["", "Websites it contacts:"]
        lines += [f"- {r['name']}: {r['why']} It's told: {r['sent']}" for r in TU.site_rows()]
        self._clip_put("\n".join(lines + ["", UP.RELEASES_PAGE, GGG_NOTICE]))
        self.tu_copy.w.config(text="Copied")
        self.after(1500, lambda: self.tu_copy.w.config(text="Copy this page"))

    # ---------- craft odds overlay ----------
    def odds_hovered(self):
        """Craft odds key: copy the hovered item (no click) and open the overlay for it."""
        if INPUT_ERROR or self._running():
            return
        if SAFE:
            self.q.put(("odds", self._tr(self._clipboard_item())))
            return
        hold = self._waits()["hold_ms"] / 1000

        def work():
            try:
                try:
                    pyperclip.copy("")
                except Exception:
                    pass
                send_copy(hold, self._plain())
                text = ""
                for _ in range(30):
                    time.sleep(0.03)
                    text = pyperclip.paste() or ""
                    if "Rarity:" in text:
                        break
                self.q.put(("odds", self._tr(text)))
            except Exception as e:
                self.q.put(("log", f"Craft odds: couldn't read the item ({e})", RED))
        threading.Thread(target=work, daemon=True).start()

    def open_odds(self, text):
        if "Rarity:" not in (text or ""):
            self._log((f"Craft odds: no item. Copy an item in game with {COPY_NAME}, then press the Craft odds key."
                       if SAFE else "Craft odds: no item. Hover an item in game and press the Craft odds key, or use "
                       "Item check first."), "#e0a050")
            return
        res = AX.analyze_item(text, self.affixes, self.pool, self.extra)
        cls, base = res.get("item_class"), res.get("base")
        pool_one = self.pool.with_rune(cls, base, res.get("rune", "")) if cls else None
        if not pool_one and cls in self.pool.data:
            pool_one = next(iter(self.pool.data[cls].values()))
        if not pool_one:
            self._log(f"Craft odds: no mod data for {cls or 'this item'}.", "#e0a050")
            return
        old = self.odds_win
        pos = None
        if old is not None:
            try:
                pos = (old.win.winfo_x(), old.win.winfo_y())
                old.win.destroy()
            except Exception:
                pass
        self.odds_win = CraftOverlay(self, text, res, pool_one, pos)

    def _check_popup(self, res):
        old = getattr(self, "chk_pop", None)
        if old is not None:
            try:
                old.destroy()
            except Exception:
                pass
        try:
            x, y = (pyautogui.position() if pyautogui else (self.winfo_pointerx(), self.winfo_pointery()))
        except Exception:
            x, y = 200, 200
        pop = tk.Toplevel(self)
        pop.wm_overrideredirect(True)
        try:
            pop.attributes("-topmost", True)
        except Exception:
            pass
        outer = tk.Frame(pop, bg=ACCENT)
        outer.pack()
        inner = tk.Frame(outer, bg=CARD, padx=10, pady=8)
        inner.pack(padx=1, pady=1)
        head = res["base"] or res["item_class"]
        if (res["rarity"] or "").lower() == "unique" and res.get("name"):
            head = f"{res['name']}  ·  {head}"
        tk.Label(inner, text=head, bg=CARD, fg=TEXT, font=("Segoe UI Semibold", 10)).pack(anchor="w")
        for m in res["mods"]:
            row = tk.Frame(inner, bg=CARD)
            row.pack(anchor="w", pady=1)
            bg, fg = self.tier_colors(m["tier"])
            tk.Label(row, text=f"T{m['tier']}" if m["tier"] else "?", bg=bg, fg=fg, font=("Segoe UI Semibold", 9),
                     width=4).pack(side="left", padx=(0, 6))
            tk.Label(row, text=(m["lines"][0] if m["lines"] else m["name"])[:60], bg=CARD,
                     fg=PREFIX_C if m["kind"] == "Prefix" else SUFFIX_C, font=("Segoe UI", 9)).pack(side="left")
        for o in res.get("other", []):
            row = tk.Frame(inner, bg=CARD)
            row.pack(anchor="w", pady=1)
            bg, fg = self.roll_colors(o["roll"])
            tk.Label(row, text=f"{round(100 * o['roll'])}%" if o["roll"] is not None else "—", bg=bg, fg=fg,
                     font=("Segoe UI Semibold", 9), width=5).pack(side="left", padx=(0, 6))
            tk.Label(row, text=AX.plain_line(o["lines"][0])[:60], bg=CARD, fg=TEXT,
                     font=("Segoe UI", 9)).pack(side="left")
        op = res.get("open", {})
        if op.get("cap") and res["advanced"]:
            tk.Label(inner, text=f"Open: {op['prefix']} prefix, {op['suffix']} suffix", bg=CARD, fg=MUTED,
                     font=("Segoe UI", 8)).pack(anchor="w", pady=(4, 0))
        wc = getattr(self, "wc_last", None)
        if isinstance(wc, dict) and wc.get("verdict"):
            label, col = self.WC_VERDICT[wc["verdict"]]
            tk.Label(inner, text=label + (f"  ·  {len(wc['nogo'])} no-go" if wc["nogo"] else ""), bg=CARD, fg=col,
                     font=("Segoe UI Semibold", 11)).pack(anchor="w", pady=(4, 0))
            for bad in wc["nogo"][:3]:          # (not x: x and y hold the popup's position)
                tk.Label(inner, text="✗ " + bad["text"][:60], bg=CARD, fg=RED, font=("Segoe UI", 9)).pack(anchor="w")
        b = getattr(self, "build", None)
        if b is not None and b.slots_for(res.get("item_class")):
            fr = tk.Frame(inner, bg=CARD)
            fr.pack(anchor="w", pady=(6, 0))
            self._en_compare(getattr(self, "chk_text", "") or "", fr, small=True)
        try:
            hint = self._ap_hint(res, getattr(self, "chk_text", "") or "")
        except Exception:
            hint = None
        if hint and hint["text"]:
            tk.Label(inner, text=hint["text"], bg=CARD, fg=self.AP_HINT_COL.get(hint["level"], MUTED),
                     font=("Segoe UI", 9), wraplength=grown(330), justify="left").pack(anchor="w", pady=(6, 0))
        if hint and hint["level"] in ("look", "maybe", "full", ""):
            ab = tk.Label(inner, text=("Price it (checks the trade site)  ▸" if hint["level"] == "full" else
                                       "Appraise (checks the trade site)  ▸"), bg="#3a2f1b", fg=ACCENT,
                          font=("Segoe UI", 9), padx=8, pady=3, cursor="hand2")
            ab.pack(anchor="w", pady=(6, 0))
            ab.bind("<Button-1>", lambda e: (pop.destroy(), self._ap_start(getattr(self, "chk_text", "") or ""),
                                             "break")[2])
        pop.update_idletasks()
        pop.geometry(f"+{int(x) + 24}+{int(y) + 16}")
        pop.bind("<Button-1>", lambda e: pop.destroy())
        self.chk_pop = pop
        self.after(9000, lambda: pop.winfo_exists() and pop.destroy())

    # =====================================================================
    # Appraise: is an item worth crafting on? (poe2_appraise)
    # =====================================================================
    AP_HINT_COL = {"look": GREEN, "maybe": ACCENT, "full": ACCENT, "no": MUTED, "": MUTED}
    AP_COL = {"worth": GREEN, "gamble": ORANGE, "no": RED, "unknown": MUTED}

    def _build_appraise_tab(self):
        self.ap_busy, self.ap_last = False, None
        root = self._tab("Appraise")
        root.columnconfigure(0, weight=1)
        head = tk.Frame(root, bg=BG)
        head.grid(row=0, column=0, sticky="ew", pady=(0, 14))
        self._head(head, "Appraise", "Is this item worth crafting on? Copy it in the game " +
                   (f"({COPY_NAME}) and click below, or press {hk_show(HOTKEYS['check'])} and click Appraise in the "
                    "popup. Every number is an estimate."))
        bar = tk.Frame(root, bg=BG)
        bar.grid(row=1, column=0, sticky="ew", pady=(0, 12))
        self.ap_btn = ttk.Button(bar, text="Appraise the copied item", style="Accent.TButton",
                                 command=lambda: self._ap_start(self._clip_get()))
        self.ap_btn.pack(side="left")
        InfoIcon(bar, "1. The built-in lists say at once if the item has top-tier stats players want (no prices).\n"
                      "2. The trade site: the dearest rares of the same base with your stats, and which other stats "
                      "most of them have. That picks what to add.\n"
                      "3. The Craft planner works out what finishing it from your item costs (average and unlucky), "
                      "and the trade site what a finished one sells for, with the number of sellers.\n"
                      "Worth crafting = a finished one sells for more than your item is worth now plus even an unlucky craft (9 in 10 cost "
                      "less). A gamble = more than your item plus an average craft only. Too few sellers = Unknown.\n"
                      f"3 to 5 searches on the trade site per click, nothing else. Stat lists: {AP.WANTED_REV}, "
                      "updated each league.").pack(side="left", padx=(6, 0))
        self.ap_status = tk.Label(bar, text="", bg=BG, fg=MUTED, font=("Segoe UI", 9), anchor="w", justify="left",
                                  wraplength=grown(760))
        self.ap_status.pack(side="left", padx=(14, 0))
        c1, f1 = self._card(root, "THE ITEM")
        c1.grid(row=2, column=0, sticky="ew", pady=(0, 12))
        f1.columnconfigure(1, weight=1)
        self.ap_item = tk.Frame(f1, bg=self.BOX_BG, highlightthickness=1, highlightbackground=self.BOX_EDGE)
        self.ap_item.grid(row=1, column=0, sticky="nw", padx=(0, 22))
        right = tk.Frame(f1, bg=CARD)
        right.grid(row=1, column=1, sticky="nsew")
        self.ap_hint = tk.Label(right, text="Copy an item and click Appraise.", bg=CARD, fg=MUTED,
                                font=("Segoe UI", 10), anchor="w", justify="left", wraplength=grown(640))
        self.ap_hint.pack(fill="x")
        self.ap_extras = tk.Frame(right, bg=CARD)
        self.ap_extras.pack(fill="x", pady=(10, 0))
        self.ap_verdict = tk.Frame(root, bg=BG)
        self.ap_verdict.grid(row=3, column=0, sticky="ew")
        self.ap_verdict.columnconfigure(0, weight=1)
        self._ap_draw_item(None, None)

    def _ap_hint(self, info, text=""):
        """The built-in lists' instant line for an analysed item, or None for item types the planner doesn't know."""
        cls, base = info.get("item_class"), info.get("base")
        if cls not in self.pool.data:
            return None
        lines = [l.strip().lower() for l in (text or "").splitlines()]
        info = dict(info, corrupted=any(l in ("corrupted", "twice corrupted") for l in lines),
                    unidentified="unidentified" in lines)
        one = self.pool.data[cls].get(base) or next(iter(self.pool.data[cls].values()))
        fams = PC.families(one, self.extra.names)

        def side_of(label):
            f = next((f for f in fams if AP.wanted_label(cls, self.extra.names[f.tiers[0][0]][1]) == label), None)
            return f.side if f else None
        return AP.hint(info, side_of)

    def _ap_draw_item(self, info, text):
        box = self.ap_item
        for w in box.winfo_children():
            w.destroy()
        bg = self.BOX_BG
        inner = tk.Frame(box, bg=bg, padx=12, pady=10)
        inner.pack()
        tk.Frame(inner, bg=bg, width=self.BOX_W - 26, height=0).pack()
        if not info:
            tk.Label(inner, text="No item yet.", bg=bg, fg=MUTED, font=("Segoe UI", 9)).pack(pady=20)
            return
        rar = (info.get("rarity") or "").lower()
        col = {"magic": "#8888ff", "rare": "#e9d58a", "unique": "#d4884a"}.get(rar, "#c8c8c8")
        if info.get("name") and info.get("name") != info.get("base"):
            tk.Label(inner, text=info["name"], bg=bg, fg=col, font=("Segoe UI Semibold", 10),
                     wraplength=self.BOX_W - 30).pack()
        tk.Label(inner, text=info.get("base") or "", bg=bg, fg=col, font=("Segoe UI Semibold", 10)).pack()
        tk.Frame(inner, bg="#3a3226", height=1).pack(fill="x", pady=5)
        tk.Label(inner, text=f"{(info.get('rarity') or '').capitalize()}  ·  Item Level: {info.get('ilvl') or '?'}",
                 bg=bg, fg="#7f7f7f", font=("Segoe UI", 9)).pack()
        tk.Frame(inner, bg="#3a3226", height=1).pack(fill="x", pady=5)
        for mm in info.get("mods", []):
            row = tk.Frame(inner, bg=bg)
            row.pack(fill="x")
            line = AX.plain_line((mm.get("lines") or [mm.get("name") or ""])[0])
            tk.Label(row, text=line, bg=bg, fg="#8888ff", font=("Segoe UI", 9), wraplength=self.BOX_W - 80,
                     justify="left").pack(side="left")
            if mm.get("tier"):
                tbg, tfg = self.tier_colors(mm["tier"])
                tk.Label(row, text=f"T{mm['tier']}", bg=tbg, fg=tfg, font=("Segoe UI Semibold", 8),
                         width=3).pack(side="right")
        op = info.get("open") or {}
        if rar == "rare" and op.get("cap"):
            room = f"Open: {op['prefix']} prefix, {op['suffix']} suffix"
        elif rar in ("normal", "magic"):                     # a Regal Orb makes it a rare
            r = AP.rare_room(info)
            room = "Room as a rare: " + ", ".join(f"{r[k]} {k}{'es' if r[k] != 1 else ''}" for k in ("prefix", "suffix"))
        else:
            room = ""
        if room:
            tk.Label(inner, text=room, bg=bg, fg="#7f7f7f", font=("Segoe UI", 8)).pack(pady=(6, 0))

    def _ap_start(self, text):
        """Appraise an item (copied text): the instant hint now, then the market and the planner in the background."""
        self.tabs.select(self.appraise_tab_index)
        if self.ap_busy:
            self.ap_status.config(text="Still appraising the last item...", fg=MUTED)
            return
        info = AX.analyze_item(text, self.affixes, self.pool, self.extra) if (text or "").strip() else None
        if not info or not info.get("item_class"):
            self.ap_status.config(text=f"No item on the clipboard: copy one in the game ({COPY_NAME}), then click "
                                       "again.", fg=RED)
            return
        self._ap_draw_item(info, text)
        for w in list(self.ap_extras.winfo_children()) + list(self.ap_verdict.winfo_children()):
            w.destroy()
        hint, job, why = self._ap_plan(info, text)
        if hint is None:
            self.ap_hint.config(text=why, fg=MUTED)
            return
        self.ap_hint.config(text=hint["text"], fg=self.AP_HINT_COL.get(hint["level"], MUTED))
        if job is None:
            self.ap_status.config(text=why, fg=MUTED)
            return
        prices = dict(self._g_prices())
        if not prices:
            self.ap_status.config(text="Prices aren't loaded yet: click Load prices on the Craft planner first.",
                                  fg=RED)
            return
        self.ap_busy = True
        self.ap_btn.state(["disabled"])
        self.ap_status.config(text="Asking the trade site what sells...", fg=MUTED)
        threading.Thread(target=self._ap_work, args=(job, prices), daemon=True).start()

    def _ap_plan(self, info, text):
        """(the instant hint or None, what the background work needs or None, why there is nothing to ask the market)."""
        cls, rar = info["item_class"], (info.get("rarity") or "").lower()
        hint = self._ap_hint(info, text)
        if hint is None or info.get("base") not in self.pool.data.get(cls, {}):
            return None, None, f"{cls or 'This item type'} can't be appraised yet (the planner doesn't know it)."
        if rar not in ("normal", "magic", "rare") or (hint["level"] == "no" and not hint["wanted"]):
            return hint, None, "Nothing to build on, so the trade site wasn't asked."
        job = self._ap_job(info, text)
        return hint, job, "" if job else "None of its stats is on the list for this item type, so there's nothing to build on."

    def _ap_job(self, info, text):
        """What the background work needs, read on the main thread. None when the item has no stat from the list."""
        cls, base = info["item_class"], info["base"]
        ilvl = int(info.get("ilvl") or 82)
        one = self.pool.data[cls][base]
        fams = PC.families(one, self.extra.names)
        by = {(f.side, f.family): f for f in fams}
        keep = []
        for mm in info.get("mods", []):
            f = by.get(((mm.get("kind") or "").lower(), mm.get("family")))
            if f is None or not mm.get("tier"):
                continue
            label = AP.wanted_label(cls, " / ".join(mm.get("lines") or []))
            if label and mm["tier"] <= AP.TOP:
                keep.append((f, int(mm["tier"])))
        if not keep:
            return None
        room = AP.rare_room(info)
        pool = GD.Pool(one, ilvl, self.extra.desecrated_pool(cls, base), self.extra.names,
                       self.extra.blood_pool(cls, base), info.get("slots") or self.pool.slots(cls, base))
        local = cls in TR.LOCAL_CLASSES or any(r["Category"] == "Weapons" for f in self.affixes.classes.get(cls, {})
                                               .values() for r in f.tiers.get("T1", [])[:1])

        def cpd_epc():
            try:
                return (AX.number(self.vars["chaos_per_div"].get()),
                        AX.number(self.vars["ex_per_chaos"].get()))
            except Exception:
                return 0.0, 0.0
        cpd, epc = cpd_epc()
        fam_of = {}
        for f in fams:
            if (f.side, f.family) not in fam_of:
                try:
                    fam_of[(f.side, f.family)] = self.affixes.family(cls, f.side.capitalize(), f.family, essence=True)
                except Exception:
                    pass
        keep = [(f, t) for f, t in keep if fam_of.get((f.side, f.family)) is not None]   # the planner knows them
        if not keep:
            return None
        return {"info": info, "text": text, "cls": cls, "base": base, "ilvl": ilvl, "fams": fams, "keep": keep,
                "room": room, "pool": pool, "local": local, "cpd": cpd, "epc": epc, "fam_of": fam_of,
                "rarity": (info.get("rarity") or "").lower(), "start": GD.item_from_analysis(info, pool),
                "ess": self.__dict__.get("_g_ess") or self._g_essences(),
                "league": (self.vars["league"].get() or "").strip(), "manual": bool(self.vars["league_manual"].get()),
                "all_omens": bool(self.vars["g_all_omens"].get())}

    def _ap_query(self, job, lines, rarity=None, sort="asc"):
        """A trade query for the job's base with these stat lines (each its lowest accepted roll)."""
        index = job["index"]
        q, _used, skipped = TR.finished_query(job["cls"], job["base"], job["ilvl"], [[l] for l in lines], len(lines),
                                              index, job["local"])
        if rarity:
            q["query"]["filters"]["type_filters"]["filters"]["rarity"] = {"option": rarity}
        q["sort"] = {"price": sort}
        return q, skipped

    def _ap_work(self, job, prices, show=None, tell=None):
        """show(out), tell(text): where the result and the progress go (the Appraise page)."""
        post = lambda fn: self.after(0, fn)
        tell = tell or (lambda t: self.ap_status.config(text=t, fg=MUTED))
        say = lambda t: post(lambda: tell(t))
        cpd, epc = job["cpd"], job["epc"]
        names = self.extra.names
        omen = sorted(v for k, v in prices.items() if k.startswith("omen"))
        med_omen = omen[len(omen) // 2] if omen else None

        def price(nm):
            v = self._g_price(nm, prices)
            return med_omen if v is None and job["all_omens"] and nm.startswith("Omen") else v

        def to_div(p):
            c = TR.to_chaos(p, cpd, epc, prices) if p else None
            return c / cpd if c is not None and cpd else None
        out = {"job": job, "error": "", "counts": [], "n": 0, "as_is": None, "finishes": []}
        try:
            low_priority_thread()
            client = self.__dict__.get("_g_trade") or TR.TradeClient(APP_VERSION)
            self._g_trade = client
            lg = job["league"]
            if not job["manual"]:
                try:
                    lg = AX.pick_league(lg, AX.fetch_leagues())
                except Exception:
                    pass
            lg = lg or "Standard"
            out["league"] = lg
            job["index"] = TR.StatIndex(TR.load_stats(os.path.join(DATA_DIR, "trade_stats.json")))
            keep_lines = [PC.tier_lines(f, t, job["ilvl"], names, "low")[0] for f, t in job["keep"]]
            if sum(job["room"].values()) <= 0:   # no open slot: nothing to add, only a price as it is
                q2, _sk = self._ap_query(job, keep_lines, rarity=job["rarity"] if job["rarity"] in ("magic", "rare")
                                         else None)
                _t2, rows2 = client.listings(q2, lg)
                out["as_is"] = TR.seller_summary([(to_div(p), who) for p, who in rows2])
                out["as_is_url"] = TR.search_url(q2, lg)
                raise LookupError("no open slot, so there's nothing to add. Crafting could only swap a stat, which "
                                  "Appraise doesn't plan")
            # 1. what the dearest rares with these stats also have
            q, skipped = self._ap_query(job, keep_lines, rarity="rare", sort="desc")
            if skipped:
                raise ValueError("the trade site can't search for " + skipped[0])
            _tot, rows = client.items(q, lg, 20)
            rows = [r for r in rows if r[0]]
            out["n"] = len(rows)
            keep_set = {(f.side, f.family) for f, _t in job["keep"]}
            out["counts"] = AP.extra_counts([r[2] for r in rows], job["fams"], job["cls"], keep_set, names)
            # 2. what it sells for as it is
            say("Pricing it as it is...")
            q2, _sk = self._ap_query(job, keep_lines, rarity=job["rarity"] if job["rarity"] in ("magic", "rare")
                                     else None)
            _t2, rows2 = client.listings(q2, lg)
            s2 = TR.seller_summary([(to_div(p), who) for p, who in rows2])
            out["as_is"] = s2
            out["as_is_url"] = TR.search_url(q2, lg)
            value = s2["low"] if s2 and s2["sellers"] >= AP.MIN_SELLERS else None
            if out["n"] < AP.MIN_LISTINGS:
                raise LookupError(f"only {out['n']} rares like this are listed: too few to learn what sells")
            groups = set().union(*(f.groups for f, _t in job["keep"]))
            targets = AP.finishes(out["counts"], out["n"], job["room"], groups)
            if not targets:
                raise LookupError("the dearest listings share no extra stat from the list that still fits")
            for i, add in enumerate(targets):
                lines = keep_lines + [PC.tier_lines(f, 2, job["ilvl"], names, "low")[0] for f in add]
                say(f"Finish {i + 1} of {len(targets)}: checking what it sells for...")
                q3, sk3 = self._ap_query(job, lines, rarity="rare")
                fin = {"add": add, "lines": lines, "sell": None, "sellers": 0, "url": ""}
                if not sk3:
                    _t3, rows3 = client.listings(q3, lg)
                    s3 = TR.seller_summary([(to_div(p), who) for p, who in rows3])
                    fin["url"] = TR.search_url(q3, lg)
                    if s3:
                        fin["sell"], fin["sellers"] = s3["low"], s3["sellers"]
                say(f"Finish {i + 1} of {len(targets)}: working out the craft (this can take a minute)...")
                chosen = []
                for f, t in job["keep"]:
                    chosen.append((job["fam_of"][(f.side, f.family)], max(1, f.depth_at(t, job["ilvl"])), "Must have"))
                for f in add:
                    fam = job["fam_of"].get((f.side, f.family))
                    if fam is not None:
                        chosen.append((fam, max(1, f.depth_at(2, job["ilvl"])), "Must have"))
                goal = self._g_goal_from(job["pool"], chosen, 10)
                unknown = []
                if value is not None:            # a dead end means buying another item like yours
                    R = GD.best_routes(goal, job["pool"], job["cls"], price=price, base_price=value, essences=job["ess"],
                                       start=job["start"], start_repeat=True, allowed=lambda nm: price(nm) is not None)
                else:                            # items like yours can't be priced: their value stays unknown
                    R = GD.best_routes(goal, job["pool"], job["cls"], price=price, base_price=0.0, essences=job["ess"],
                                       start=job["start"], allowed=lambda nm: price(nm) is not None)
                    unknown.append("your item")
                r = R.get("cheapest")
                if r is not None:
                    bad = r.pct_cost(0.9)
                    fin.update(cost=r.mean_cost(), bad=bad if bad != float("inf") else None, p=r.p,
                               uses=GD.shopping_list(r))
                    unknown += sorted(x for x in r.cost_unknown if x != GD.BASE)
                else:
                    fin.update(cost=None, bad=None, p=0.0, uses=[])
                fin["unknown"] = unknown
                fin["value"] = value                     # part of cost and bad: instead of crafting you could sell it
                fin["verdict"] = AP.verdict(fin["cost"], fin["bad"], fin["sell"], fin["sellers"], unknown, own=value is not None)
                out["finishes"].append(fin)
        except TR.RateLimited as e:
            out["error"] = f"The trade site is busy ({e})."
        except LookupError as e:
            out["error"] = f"Unknown: {e}."
        except Exception as e:
            out["error"] = f"Appraise failed ({type(e).__name__}: {e})."
        out["finishes"].sort(key=AP.finish_order)
        post(lambda: (show or self._ap_show)(out))

    def _ap_show(self, out):
        self.ap_busy = False
        self.ap_btn.state(["!disabled"])
        self.ap_last = out
        for w in list(self.ap_extras.winfo_children()) + list(self.ap_verdict.winfo_children()):
            w.destroy()
        job = out["job"]
        if out["counts"]:
            tk.Label(self.ap_extras, text="WHAT IT CAN BECOME", bg=CARD, fg=ACCENT,
                     font=("Segoe UI Semibold", 9)).pack(anchor="w")
            tk.Label(self.ap_extras, text=f"The {out['n']} dearest {job['base']} rares with your stats on the trade "
                                          f"site. Most also had:", bg=CARD, fg=MUTED, font=("Segoe UI", 9)).pack(
                anchor="w", pady=(2, 4))
            for f, n in out["counts"][:5]:
                row = tk.Frame(self.ap_extras, bg=CARD)
                row.pack(fill="x")
                affix_tag(row, f.side).pack(side="left")
                tk.Label(row, text=AP.plain(self.extra.names[f.tiers[0][0]][1]), bg=CARD, fg=TEXT,
                         font=("Segoe UI", 9)).pack(side="left", padx=(4, 10))
                tk.Label(row, text=f"{n} of {out['n']}", bg=CARD, fg=MUTED, font=("Segoe UI", 9)).pack(side="right")
        s2 = out.get("as_is")
        as_is = (f"{self._g_money(s2['low'])} · {s2['sellers']} seller{'s' if s2['sellers'] != 1 else ''}"
                 + ("" if s2["sellers"] >= AP.MIN_SELLERS else " (too few for a market price)")) if s2 else \
            "unknown (nobody sells one like it)"
        box = self.ap_verdict
        if out["error"] and not out["finishes"]:
            card = tk.Frame(box, bg=CARD, highlightthickness=1, highlightbackground=BORDER, padx=16, pady=12)
            card.grid(row=0, column=0, sticky="ew")
            full = sum(job["room"].values()) <= 0
            tk.Label(card, text="Use it or sell it as it is" if full else "Unknown", bg=CARD,
                     fg=ACCENT if full else MUTED, font=("Segoe UI Semibold", 16)).pack(anchor="w")
            err = out["error"].replace("Unknown: ", "")
            tk.Label(card, text=err[:1].upper() + err[1:], bg=CARD, fg=MUTED,
                     font=("Segoe UI", 9), wraplength=grown(900), justify="left").pack(anchor="w", pady=(2, 6))
            if out.get("as_is") is not None or out.get("league"):
                tk.Label(card, text=f"Sell it as it is: {as_is}", bg=CARD, fg=TEXT, font=("Segoe UI", 9)).pack(
                    anchor="w")
            self.ap_status.config(text="Done. Every number is an estimate.", fg=MUTED)
            return
        best = out["finishes"][0]
        key, why = best["verdict"]
        col = self.AP_COL[key]
        card = tk.Frame(box, bg=CARD, highlightthickness=1, highlightbackground=col if key != "unknown" else BORDER,
                        padx=16, pady=12)
        card.grid(row=0, column=0, sticky="ew")
        top = tk.Frame(card, bg=CARD)
        top.pack(fill="x")
        tk.Label(top, text=AP.VERDICT_TEXT[key], bg=CARD, fg=col, font=("Segoe UI Semibold", 18)).pack(side="left")
        tk.Label(top, text="  " + why, bg=CARD, fg=MUTED, font=("Segoe UI", 9)).pack(side="left", pady=(6, 0))
        add = ", ".join(AP.plain(self.extra.names[f.tiers[0][0]][1]) for f in best["add"])
        tk.Label(card, text=f"Finish: keep your stats and add {add} (T2 or better).", bg=CARD, fg=TEXT,
                 font=("Segoe UI", 9), anchor="w").pack(fill="x", pady=(6, 4))
        grid = tk.Frame(card, bg=CARD)
        grid.pack(fill="x")
        cost, value = best.get("cost"), best.get("value") or 0.0
        sure = cost is not None and cost != float("inf")
        cost_t = ("unknown" if not sure else
                  self._g_money(max(0.0, cost - value)) + (f" + {', '.join(best['unknown'])} (no price)" if best["unknown"] else "")
                  + (f"  ·  bad run {self._g_money(max(0.0, best['bad'] - value))} (9 in 10 cost less)" if best.get("bad") is not None
                     else "  ·  bad run: very swingy"))
        if best["unknown"] == ["your item"] and best.get("p"):
            cost_t += f"  ·  {best['p'] * 100:.0f}% chance per try from your item"
        sell_t = (f"{self._g_money(best['sell'])}  ·  average of the cheapest sellers, {best['sellers']} seller"
                  f"{'s' if best['sellers'] != 1 else ''}" if best["sell"] is not None else "unknown (nobody sells one)")
        both = [("Your item and the crafting", self._g_money(cost))] if value and sure else []
        for j, (a_, b_) in enumerate([("Your item as it is", as_is), ("Crafting on top of it", cost_t)] + both +
                                     [("What a finished one sells for", sell_t)]):
            tk.Label(grid, text=a_, bg=CARD, fg=MUTED, font=("Segoe UI", 9)).grid(row=j, column=0, sticky="w",
                                                                                  pady=1)
            tk.Label(grid, text=b_, bg=CARD, fg=TEXT, font=("Segoe UI", 9), wraplength=grown(700), justify="left").grid(
                row=j, column=1, sticky="w", padx=(16, 0), pady=1)
        bf = tk.Frame(card, bg=CARD)
        bf.pack(anchor="w", pady=(10, 0))
        ttk.Button(bf, text="Open in Craft planner (the steps)", style="Hero.TButton",
                   command=lambda: self._ap_to_planner(out, 0)).pack(side="left")
        if best.get("url"):
            ttk.Button(bf, text="Open the trade search", command=lambda u=best["url"]: self._open_url(u)).pack(
                side="left", padx=(8, 0))
        if len(out["finishes"]) > 1:
            oc = tk.Frame(box, bg=CARD, highlightthickness=1, highlightbackground=BORDER, padx=16, pady=10)
            oc.grid(row=1, column=0, sticky="ew", pady=(10, 0))
            tk.Label(oc, text="OTHER FINISH IT TRIED", bg=CARD, fg=ACCENT, font=("Segoe UI Semibold", 9)).pack(
                anchor="w")
            for i, fin in enumerate(out["finishes"][1:], start=1):
                k2, w2 = fin["verdict"]
                row = tk.Frame(oc, bg=CARD)
                row.pack(fill="x", pady=(4, 0))
                add2 = ", ".join(AP.plain(self.extra.names[f.tiers[0][0]][1]) for f in fin["add"])
                tk.Label(row, text=f"+ {add2}: ", bg=CARD, fg=TEXT, font=("Segoe UI", 9)).pack(side="left")
                tk.Label(row, text=AP.VERDICT_TEXT[k2], bg=CARD, fg=self.AP_COL[k2],
                         font=("Segoe UI Semibold", 9)).pack(side="left")
                nums = []
                if fin.get("cost") not in (None, float("inf")):
                    nums.append(f"{self._g_money(max(0.0, fin['cost'] - (fin.get('value') or 0.0)))} of crafting")
                if fin.get("sell") is not None:
                    nums.append(f"sells {self._g_money(fin['sell'])} ({fin['sellers']} sellers)")
                tk.Label(row, text=f"  ·  {w2}" + (f"  ({', '.join(nums)})" if nums else ""), bg=CARD, fg=MUTED,
                         font=("Segoe UI", 9)).pack(side="left")
                ttk.Button(row, text="Open in Craft planner", command=lambda n=i: self._ap_to_planner(out, n)).pack(
                    side="right")
        used = {x[0] for f in out["finishes"] for x in f.get("uses") or ()}
        old = self._old_prices(tuple(used)).replace("press Load prices", "press Load prices on the Craft planner")
        self.ap_status.config(text="Done. Every number is an estimate: costs from the Craft planner, prices from the "
                                   "trade site's cheapest sellers." + old, fg=ORANGE if old else MUTED)

    def _ap_to_planner(self, out, n):
        """Load finish n into the Craft planner, starting from the appraised item, and show it."""
        job, fin = out["job"], out["finishes"][n]
        rows = [{"affix": f.side.capitalize(), "family": f.family, "floor": t, "group": "Must have",
                 "depth": max(1, f.depth_at(t, job["ilvl"]))} for f, t in job["keep"]]
        rows += [{"affix": f.side.capitalize(), "family": f.family, "floor": 2, "group": "Must have",
                  "depth": max(1, f.depth_at(2, job["ilvl"]))} for f in fin["add"]]
        self.vars["g_class"].set(job["cls"])
        self.vars["g_base"].set(job["base"])
        self.vars["g_ilvl"].set(job["ilvl"])
        self.vars["g_rune"].set("")
        self.vars["g_targets"].set(json.dumps(rows))
        self.vars["g_item_text"].set(job["text"])
        self.vars["g_start"].set("item")
        self._save_config(quiet=True)
        self.pb_sel = None
        for i in range(self.tabs.index("end")):
            if self.tabs.tab(i, "text").strip() == "Craft planner":
                self.tabs.select(i)
                break
        self._g_changed()
        self.g_status.config(text="Loaded from Appraise: your item, its stats and the finish. Click Find routes for "
                                  "the steps.", fg=GREEN)

    # =====================================================================
    # Search regex tab
    # =====================================================================
    RX_MODES = (("Waystones", "Waystones"), ("Tablet", "Tablets"), ("Gear", "Gear stats"))

    def _rx_load_state(self):
        try:
            raw = json.loads(self.vars["rx_state"].get() or "{}")
        except Exception:
            raw = {}
        self.rx_sel = {k: dict(raw.get("maps", {}).get(k, {})) for k in ("Waystones", "Tablet")}
        self.rx_gear = {c: dict(v) for c, v in raw.get("gear", {}).items()}

    def _rx_save_state(self):
        self.vars["rx_state"].set(json.dumps({"maps": self.rx_sel, "gear": self.rx_gear}))

    def _build_rx_tab(self):
        self.mapmods = {k: TL.MapMods(self.extra.maps.get(k, [])) for k in ("Waystones", "Tablet")}
        self._rx_load_state()
        root = self._tab("Search regex")
        root.columnconfigure(0, weight=1)
        root.columnconfigure(1, weight=0)
        root.rowconfigure(2, weight=1)
        head = tk.Frame(root, bg=BG)
        head.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 12))
        self._head(head, "Search regex", "Click mods to want or avoid them, then paste the text into the game's search.")

        bar = tk.Frame(root, bg=BG)
        bar.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        ttk.Label(bar, text="Search for").pack(side="left", padx=(0, 10))
        for key, text in self.RX_MODES:
            ttk.Radiobutton(bar, text=text, value=key, variable=self.vars["rx_mode"],
                            command=self._rx_mode_changed).pack(side="left", padx=(0, 12))
        lim = ttk.Spinbox(bar, textvariable=self.vars["rx_limit"], from_=20, to=500, increment=10, width=6,
                          command=self._rx_update)
        lim.pack(side="right")
        ttk.Label(bar, text="Character limit", style="Muted.TLabel").pack(side="right", padx=(0, 8))
        Tooltip(lim, "The game's search box only takes so many characters (250 now; it was 50 before). "
                     "Lower this if the game cuts your search off.")

        c1, f1 = self._card(root, "MODS")
        c1.grid(row=2, column=0, sticky="nsew", padx=(0, 12))
        f1.columnconfigure(0, weight=1)
        f1.rowconfigure(2, weight=1)
        flt = ttk.Frame(f1, style="Card.TFrame")
        flt.grid(row=1, column=0, sticky="ew", pady=(0, 8))
        ttk.Label(flt, text="Find", style="Muted.TLabel").pack(side="left", padx=(0, 6))
        self.rx_q = tk.StringVar(value="")
        e = ttk.Entry(flt, textvariable=self.rx_q, width=26)
        e.pack(side="left")
        self.rx_q.trace_add("write", lambda *a: self._rx_fill())
        self.rx_des_ck = ttk.Checkbutton(flt, text="Show desecrated (Abyss) mods", variable=self.vars["rx_show_des"],
                                         command=self._rx_fill)
        self.rx_tab_var = tk.StringVar(value="All tablets")
        self.rx_tab_box = ttk.Combobox(flt, textvariable=self.rx_tab_var, state="readonly", width=18,
                                       values=["All tablets"] + self.pool.variants("Tablet"))
        self.rx_tab_box.bind("<<ComboboxSelected>>", lambda e: self._rx_fill())
        Tooltip(self.rx_tab_box, "Show only the mods that can roll on one kind of tablet.")
        self.rx_class_lbl = ttk.Label(flt, text="Item type", style="Muted.TLabel")
        self.rx_class_box = ttk.Combobox(flt, textvariable=self.vars["rx_gear_class"], state="readonly", width=24,
                                         values=self.gear_types())
        self.rx_class_box.bind("<<ComboboxSelected>>", lambda e: (self._rx_fill(), self._rx_update()))
        self.rx_hint = ttk.Label(f1, text="", style="Muted.TLabel")
        self.rx_hint.grid(row=3, column=0, sticky="w", pady=(6, 0))
        self.rx_hint.configure(wraplength=grown(560))
        outer = tk.Frame(f1, bg=FIELD)
        outer.grid(row=2, column=0, sticky="nsew")
        outer.columnconfigure(0, weight=1)
        outer.rowconfigure(0, weight=1)
        ttk.Style(self).configure("Rx.Treeview", rowheight=round(26 * ui_scale(self)))
        self.rx_tree = ttk.Treeview(outer, show="headings", selectmode="none", style="Rx.Treeview", height=18)
        self.rx_tree.grid(row=0, column=0, sticky="nsew")
        sb = ttk.Scrollbar(outer, orient="vertical", command=self.rx_tree.yview)
        sb.grid(row=0, column=1, sticky="ns")
        self.rx_tree.configure(yscrollcommand=sb.set)
        self.rx_tree.tag_configure("want", foreground=GREEN)
        self.rx_tree.tag_configure("avoid", foreground=RED)
        self.rx_tree.tag_configure("Prefix", foreground=PREFIX_C)
        self.rx_tree.tag_configure("Suffix", foreground=SUFFIX_C)
        self.rx_tree.tag_configure("des", foreground=PURPLE)
        self.rx_tree.tag_configure("hdr_Prefix", background=CARD, foreground=PREFIX_C, font=("Segoe UI Semibold", 9))
        self.rx_tree.tag_configure("hdr_Suffix", background=CARD, foreground=SUFFIX_C, font=("Segoe UI Semibold", 9))
        self.rx_tree.tag_configure("hdr_des", background=CARD, foreground=PURPLE, font=("Segoe UI Semibold", 9))
        self.rx_tree.bind("<ButtonRelease-1>", self._rx_click)
        self.rx_tree.bind("<Motion>", self._rx_hover)
        self.rx_tree.bind("<Leave>", lambda e: self._rx_hover(None))
        self.rx_sort = None

        right = tk.Frame(root, bg=BG, width=330)
        right.grid(row=2, column=1, sticky="nsew")
        c2, f2 = self._card(right, "WHAT TO MATCH")
        c2.pack(fill="x", pady=(0, 12))
        ttk.Label(f2, text="Wanted mods").grid(row=1, column=0, sticky="w")
        for i, (v, t) in enumerate((("Any", "any of them"), ("All", "all of them"))):
            ttk.Radiobutton(f2, text=t, value=v, variable=self.vars["rx_any"], command=self._rx_update).grid(
                row=2, column=i, sticky="w", padx=(0, 10))
        self.rx_min_frame = ttk.Frame(f2, style="Card.TFrame")
        self.rx_min_frame.grid(row=3, column=0, columnspan=3, sticky="ew", pady=(10, 0))
        ttk.Label(self.rx_min_frame, text="At least (0 = any)", style="Muted.TLabel").grid(row=0, column=0,
                                                                                          columnspan=2, sticky="w")
        for r, (key, label) in enumerate((("rx_min_rarity", "Item Rarity %"), ("rx_min_pack", "Pack Size %"),
                                          ("rx_min_waystones", "Waystone Drop Chance %"))):
            ttk.Label(self.rx_min_frame, text=label).grid(row=1 + r, column=0, sticky="w", pady=2)
            sp = ttk.Spinbox(self.rx_min_frame, textvariable=self.vars[key], from_=0, to=999, increment=5, width=6,
                             command=self._rx_update)
            sp.grid(row=1 + r, column=1, sticky="e", padx=(12, 0))
            sp.bind("<KeyRelease>", lambda e: self._rx_update())
        Tooltip(self.rx_min_frame, "Matches the totals at the top of the waystone, like \"Item Rarity: +45%\".")
        b = ttk.Button(f2, text="Clear choices", command=self._rx_clear)
        b.grid(row=4, column=0, columnspan=2, sticky="w", pady=(12, 0))

        c3, f3 = self._card(right, "SEARCH TEXT")
        c3.pack(fill="x")
        f3.columnconfigure(0, weight=1)
        self.rx_out = tk.Text(f3, wrap="char", bg=FIELD, fg=ACCENT, relief="flat", padx=8, pady=6, height=7,
                              width=36, font=("Consolas", 10), highlightthickness=0)
        self.rx_out.grid(row=1, column=0, columnspan=2, sticky="ew")
        self.rx_count = tk.Label(f3, text="", bg=CARD, fg=MUTED, font=("Segoe UI", 9), anchor="w")
        self.rx_count.grid(row=2, column=0, sticky="w", pady=(6, 0))
        ttk.Button(f3, text="Copy", style="Accent.TButton", command=self._rx_copy).grid(row=2, column=1, sticky="e",
                                                                                        pady=(6, 0))
        self.rx_note = tk.Label(f3, text="", bg=CARD, fg=MUTED, font=("Segoe UI", 8), anchor="w", justify="left",
                                wraplength=grown(300))
        self.rx_note.grid(row=3, column=0, columnspan=2, sticky="w", pady=(6, 0))

        c4, f4 = self._card(right, "SAVED SEARCHES")
        c4.pack(fill="x", pady=(12, 0))
        f4.columnconfigure(0, weight=1)
        self.rx_save_name = tk.StringVar(value="")
        en = ttk.Entry(f4, textvariable=self.rx_save_name, width=24)
        en.grid(row=1, column=0, sticky="ew")
        en.bind("<Return>", lambda e: self._rx_save())
        Tooltip(en, "A name for this search, like \"Rarity juice\" or \"No reflect\".")
        ttk.Button(f4, text="Save", style="Accent.TButton", command=self._rx_save).grid(row=1, column=1, padx=(8, 0))
        self.rx_saved_var = tk.StringVar(value="")
        self.rx_saved_box = ttk.Combobox(f4, textvariable=self.rx_saved_var, state="readonly", width=24)
        self.rx_saved_box.grid(row=2, column=0, sticky="ew", pady=(8, 0))
        self.rx_saved_box.bind("<<ComboboxSelected>>", lambda e: self._rx_load_saved())
        Tooltip(self.rx_saved_box, "Pick a saved search to load its choices back.")
        ttk.Button(f4, text="Delete", command=self._rx_delete_saved).grid(row=2, column=1, padx=(8, 0), pady=(8, 0))
        share = ttk.Frame(f4, style="Card.TFrame")
        share.grid(row=3, column=0, columnspan=2, sticky="w", pady=(8, 0))
        b = ttk.Button(share, text="Copy share code", command=self._rx_copy_code)
        b.pack(side="left")
        Tooltip(b, "Copies this search as one line of text to paste on Discord, Reddit or anywhere.")
        b = ttk.Button(share, text="Paste code", command=self._rx_paste_code)
        b.pack(side="left", padx=(8, 0))
        Tooltip(b, "Loads a search from a share code you copied.")
        self.rx_saved_note = tk.Label(f4, text="", bg=CARD, fg=MUTED, font=("Segoe UI", 8), anchor="w",
                                      justify="left", wraplength=grown(300))
        self.rx_saved_note.grid(row=4, column=0, columnspan=2, sticky="w", pady=(6, 0))
        self._rx_saved_refresh()
        if self.vars["rx_gear_class"].get() not in self.gear_types():
            self.vars["rx_gear_class"].set("Body Armours" if "Body Armours" in self.affixes.classes else
                                           (self.gear_types() or [""])[0])
        self._rx_mode_changed(first=True)

    def _rx_map_mode(self):
        m = self.vars["rx_mode"].get()
        return m if m in ("Waystones", "Tablet") else None

    def _rx_mode_changed(self, first=False):
        m = self._rx_map_mode()
        for w in (self.rx_des_ck, self.rx_tab_box, self.rx_class_lbl, self.rx_class_box):
            w.pack_forget()
        if m == "Tablet":
            self.rx_tab_box.pack(side="left", padx=(14, 0))
        if m:
            self.rx_des_ck.pack(side="left", padx=(14, 0))
            if m == "Waystones":
                cols = (("pick", "", 24), ("mod", "Mod", 300), ("waystones", "Drops", 56), ("rarity", "Rarity", 58),
                        ("pack", "Pack", 48), ("magic_rare", "Magic", 56), ("effectiveness", "Effect", 56))
            else:                        # tablet mods carry no waystone bonuses
                cols = (("pick", "", 28), ("mod", "Mod", 520))
            (self.rx_min_frame.grid() if m == "Waystones" else self.rx_min_frame.grid_remove())
        else:
            self.rx_class_lbl.pack(side="left", padx=(14, 6))
            self.rx_class_box.pack(side="left")
            cols = (("pick", "", 66), ("mod", "Stat", 300), ("t2", "T2", 118), ("t1", "T1", 118))
            self.rx_min_frame.grid_remove()
        self.rx_tree.configure(columns=[c[0] for c in cols])
        for key, title, width in cols:
            self.rx_tree.heading(key, text=title, command=lambda k=key: self._rx_sort_by(k))
            self.rx_tree.column(key, width=round(width * ui_scale(self)), minwidth=24, stretch=(key == "mod"),
                                anchor="w" if key == "mod" else "center")
        self.rx_sort = None
        self._rx_fill()
        self._rx_update()
        if not first:
            self._save_config(quiet=True)

    def _rx_sort_by(self, col):
        if col in ("waystones", "rarity", "pack", "magic_rare", "effectiveness"):
            self.rx_sort = None if self.rx_sort == col else col
            self._rx_fill()

    def _rx_section(self, iid, title, n, tag, ncols):
        """A heading row (not clickable) above a group of mods."""
        self.rx_tree.insert("", "end", iid=iid, values=["", f"{title}   ·   {n}"] + [""] * (ncols - 2), tags=(tag,))

    def _rx_fill(self):
        tree = self.rx_tree
        tree.delete(*tree.get_children())
        q = self.rx_q.get().strip().lower()
        m = self._rx_map_mode()
        ncols = len(tree["columns"])
        if m:
            sel = self.rx_sel[m]
            fams = [f for f in self.mapmods[m].fams if (self.vars["rx_show_des"].get() or not f["desecrated"])
                    and (not q or q in f["text"].lower() or q in (f["name"] or "").lower())]
            tab = self.rx_tab_var.get()
            if m == "Tablet" and tab in self.pool.variants("Tablet"):
                pool = self.pool.data["Tablet"][tab]
                ids = {x[1] for k in ("prefix", "suffix") for x in pool.get(k, [])}
                ids |= {x[1] for k in ("prefix", "suffix") for x in self.extra.desecrated_pool("Tablet", tab).get(k, [])}
                fams = [f for f in fams if any(t["id"] in ids for t in f["tiers"])]
            if self.rx_sort:
                fams.sort(key=lambda f: -f["bonus"].get(self.rx_sort, 0))
            groups = (("PREFIXES", "prefix", False, "hdr_Prefix"), ("SUFFIXES", "suffix", False, "hdr_Suffix"),
                      ("DESECRATED PREFIXES (Abyss)", "prefix", True, "hdr_des"),
                      ("DESECRATED SUFFIXES (Abyss)", "suffix", True, "hdr_des"))
            for title, kind, des, htag in groups:
                part = [f for f in fams if f["kind"] == kind and bool(f["desecrated"]) == des]
                if not part:
                    continue
                self._rx_section(f"__{kind}{'_d' if des else ''}", title, len(part), htag, ncols)
                for f in part:
                    st = sel.get(f["key"], "")
                    pick = "✓" if st == "want" else "✗" if st == "avoid" else ""
                    tags = (st,) if st else ("des",) if des else (kind.capitalize(),)
                    vals = [pick, "   " + f["text"]]
                    if m == "Waystones":
                        vals += [f"{f['bonus'][k]}%" if f["bonus"].get(k) else "" for k, _ in TL.BONUS_KEYS]
                    tree.insert("", "end", iid=f["key"], values=vals, tags=tags)
            if not fams:
                tree.insert("", "end", iid="__none", values=["", "No mod matches that search."] + [""] * (ncols - 2))
            self.rx_hint.config(text=self.RX_HINTS[m])
        else:
            cls = self.vars["rx_gear_class"].get()
            sel = self.rx_gear.get(cls, {})
            fams = [f for f in self.affixes.families(cls) if not q or q in f.label().lower()]
            for title, affix in (("PREFIXES", "Prefix"), ("SUFFIXES", "Suffix")):
                part = [f for f in fams if f.affix == affix]
                if not part:
                    continue
                self._rx_section(f"__{affix}", title, len(part), f"hdr_{affix}", ncols)
                for f in part:
                    key = f"{f.affix}|{f.family}"
                    st = sel.get(key, "")
                    short = lambda t: range_text(t).replace("  /  ", ", ") if t else ""
                    rune = f"  ·  {self.pool.runes.get(f.rune, {}).get('kind', '')} rune" if f.rune else ""
                    tree.insert("", "end", iid=key, values=(st, "   " + f.label() + rune, short(f.text("T2")),
                                                             short(f.text("T1"))),
                                tags=("want",) if st else (f.affix,))
            if not fams:
                tree.insert("", "end", iid="__none", values=["", "No stat matches that search."] + [""] * (ncols - 2))
            self.rx_hint.config(text=self.RX_HINTS[None])

    RX_HINTS = {"Waystones": "Click a mod: want → avoid → off.  Click a bonus heading to sort.  Hover for details.",
                "Tablet": "Click a mod: want → avoid → off.  Hover for the search text.",
                None: "Click a stat: T1 or T2 → T1 only → off.  Hover for details."}

    def _rx_hover(self, e):
        iid = self.rx_tree.identify_row(e.y) if e is not None else ""
        if iid == getattr(self, "_rx_hover_iid", None):
            return
        self._rx_hover_iid = iid
        m = self._rx_map_mode()
        if not iid or iid.startswith("__"):
            self.rx_hint.config(text=self.RX_HINTS[m])
            return
        if m:
            f = self.mapmods[m].by_key.get(iid)
            if f:
                bon = ", ".join(f"{lbl} {f['bonus'][k]}%" for k, lbl in TL.BONUS_KEYS if f["bonus"].get(k))
                self.rx_hint.config(text=f"{f['text']}   ·   {bon}   ·   searched as \"{self.mapmods[m].snippet(iid)}\"")
        else:
            cls = self.vars["rx_gear_class"].get()
            f = self.affixes.family(cls, *iid.split("|", 1))
            if f:
                self.rx_hint.config(text=f"{f.label()}   ·   T1 {range_text(f.text('T1'))}"
                                         + (f",  T2 {range_text(f.text('T2'))}" if f.text("T2") else ""))

    def _rx_click(self, e):
        if self.rx_tree.identify_region(e.x, e.y) != "cell":
            return
        iid = self.rx_tree.identify_row(e.y)
        if not iid or iid.startswith("__"):
            return
        m = self._rx_map_mode()
        if m:
            sel = self.rx_sel[m]
            nxt = {"": "want", "want": "avoid", "avoid": ""}[sel.get(iid, "")]
            if nxt:
                sel[iid] = nxt
            else:
                sel.pop(iid, None)
        else:
            cls = self.vars["rx_gear_class"].get()
            sel = self.rx_gear.setdefault(cls, {})
            nxt = {"": "T1 or T2", "T1 or T2": "T1 only", "T1 only": ""}[sel.get(iid, "")]
            if nxt:
                sel[iid] = nxt
            else:
                sel.pop(iid, None)
        y = self.rx_tree.yview()[0]
        self._rx_fill()
        self.rx_tree.yview_moveto(y)
        self._rx_save_state()
        self._rx_update()
        if hasattr(self, "wr_goal_lbl"):
            self._wr_show_goal()

    def _rx_clear(self):
        m = self._rx_map_mode()
        if m:
            self.rx_sel[m] = {}
        else:
            self.rx_gear[self.vars["rx_gear_class"].get()] = {}
        for k in ("rx_min_rarity", "rx_min_pack", "rx_min_waystones"):
            self.vars[k].set(0)
        self._rx_save_state()
        self._rx_fill()
        self._rx_update()
        if hasattr(self, "wr_goal_lbl"):
            self._wr_show_goal()

    def rx_minimums(self):
        return {"rarity": self._num("rx_min_rarity", 0), "pack": self._num("rx_min_pack", 0),
                "waystones": self._num("rx_min_waystones", 0)}

    def rx_goal(self, table):
        sel = self.rx_sel.get(table, {})
        want = [k for k, v in sel.items() if v == "want" and k in self.mapmods[table].by_key]
        avoid = [k for k, v in sel.items() if v == "avoid" and k in self.mapmods[table].by_key]
        return want, avoid, self.vars["rx_any"].get() == "All", self.rx_minimums()

    def rx_text(self):
        m = self._rx_map_mode()
        if m:
            e = {"mode": m, "sel": self.rx_sel[m], "mins": self.rx_minimums()}
        else:
            cls = self.vars["rx_gear_class"].get()
            e = {"mode": "Gear", "cls": cls, "sel": self.rx_gear.get(cls, {})}
        return self._rx_entry_text(dict(e, any=self.vars["rx_any"].get()))

    def gear_types(self):
        """The item types of the gear search: waystones and tablets have a list of their own."""
        return [c for c in self.affixes.class_names() if c not in ("Waystones", "Tablet")]

    def _rx_entry_text(self, e):
        """(search text, notes) for the choices of a saved search or of the page."""
        m, notes, sel, want_all = e.get("mode"), [], e.get("sel") or {}, e.get("any") == "All"
        if m in ("Waystones", "Tablet"):
            keys = self.mapmods[m].by_key
            want = [k for k, v in sel.items() if v == "want" and k in keys]
            avoid = [k for k, v in sel.items() if v == "avoid" and k in keys]
            mins = (e.get("mins") or {}) if m == "Waystones" else {}
            text = self.mapmods[m].regex(want, avoid, want_all, mins)
            if mins and any(mins.values()):
                notes.append("Totals need Ctrl+Alt+C-style header lines like \"Item Rarity: +45%\".")
        else:
            cls = e.get("cls", "")
            fams = self.affixes.families(cls)
            groups, hybrid, skipped, also, close = [], False, [], {}, {}
            for key, tier in sel.items():
                affix, family = key.split("|", 1)
                f = self.affixes.family(cls, affix, family)
                if not f:
                    continue
                want = ("T1",) if tier == "T1 only" else ("T1", "T2")
                rx = TL.stat_regex(f, want, fams)
                if rx:
                    groups.append(rx)
                    hybrid = hybrid or " / " in f.text("T1")
                    also.update((o.label(), 1) for o in TL.also_finds(rx, f, fams) if f"{o.affix}|{o.family}" not in sel)
                    top = {r["Mod ID"] for r in f.rows(want)}
                    low = [self.extra.names.get(i, ("", ""))[1] for i in self.pool.tiers_of(f) if i not in top]
                    if any(TL.finds(rx, x) for x in low):         # their best rolls are as high as a wanted tier's lowest
                        # relics come in sizes with tiers of their own, so there "T3" would mean nothing
                        close.setdefault("lower tiers" if cls == "Relics" else f"T{len(want) + 1}", []).append(f.label())
                else:
                    skipped.append(f.label())
            if want_all:
                text = TL.join_groups(groups)
            else:
                text = TL.join_groups(["|".join(groups)]) if groups else ""
            if also:
                more = f" and {len(also) - 2} more" if len(also) > 2 else ""
                notes.append("Also finds " + ", ".join(list(also)[:2]) + more + ": the words are too alike.")
            for tier, labels in close.items():
                notes.append((f"High {tier} rolls" if tier.startswith("T") else f"High rolls of {tier}")
                             + " are found too: " + ", ".join(labels) + ".")
            if hybrid and not also:
                notes.append("Two-line stats are found by one line, so the plain stat can light up too.")
            if skipped:
                notes.append("No number to search for: " + ", ".join(skipped))
        return text, notes

    def _rx_update(self):
        if not hasattr(self, "rx_out"):
            return
        text, notes = self.rx_text()
        self._rx_show_text(text)
        self.rx_note.config(text="  ".join(notes))
        self.rx_own = ""                          # the ticked mods show again, not a player's own regex

    def _rx_show_text(self, text):
        self.rx_out.delete("1.0", "end")
        self.rx_out.insert("1.0", text)
        lim = self._num("rx_limit", 20, 1000)
        n = len(text)
        self.rx_count.config(text=f"{n} / {lim} characters" + ("   too long: drop a mod or two" if n > lim else ""),
                             fg=RED if n > lim else GREEN if n else MUTED)

    # ---------- saved searches ----------
    def _rx_saved_all(self):
        try:
            d = json.loads(self.vars["rx_saved"].get() or "{}")
            return d if isinstance(d, dict) else {}
        except Exception:
            return {}

    MODE_NAMES = {"Waystones": "Waystones", "Tablet": "Tablets", "Gear": "Gear", "Own": "own regex"}

    def rx_saved_text(self, name):
        """The search text of a saved search. Made again from its choices: text saved before 2026-12-22 never matched an
        "Adds # to #" stat (poe2_tools.stat_regex). An own regex is kept as it is."""
        e = self._rx_saved_all().get(name) or {}
        if e.get("mode") == "Own" or not e.get("sel") and not any((e.get("mins") or {}).values()):
            return e.get("text", "")
        try:
            return self._rx_entry_text(e)[0] or e.get("text", "")
        except Exception:
            return e.get("text", "")

    def _rx_store(self, saved, select=None):
        """Writes the saved searches and shows them on the Search regex page."""
        self.vars["rx_saved"].set(json.dumps(saved))
        self._save_config(quiet=True)
        self._rx_saved_refresh(select=select)

    def _rx_saved_label(self, name, entry):
        what = self.MODE_NAMES.get(entry.get("mode"), "?")
        if entry.get("mode") == "Gear":
            what += f", {entry.get('cls', '')}"
        return f"{name}   ({what})"

    def _rx_saved_refresh(self, select=None):
        saved = self._rx_saved_all()
        labels = [self._rx_saved_label(n, e) for n, e in sorted(saved.items(), key=lambda x: x[0].lower())]
        self.rx_saved_box.config(values=labels)
        self.rx_saved_labels = dict(zip(labels, sorted(saved, key=str.lower)))
        if select is not None:
            self.rx_saved_var.set(next((l for l, n in self.rx_saved_labels.items() if n == select), ""))
        self.rx_saved_note.config(text=f"{len(saved)} saved" if saved else "Nothing saved yet.")

    def _rx_save(self):
        name = self.rx_save_name.get().strip()
        if not name:
            self.rx_saved_note.config(text="Type a name first.", fg=RED)
            return
        own = self.__dict__.get("rx_own")         # an own regex is on show: that one is saved
        entry = {"mode": "Own", "text": own} if own else self._rx_entry()
        if not own and not entry["sel"] and not any((entry.get("mins") or {}).values()):
            self.rx_saved_note.config(text="Choose some mods first.", fg=RED)
            return
        saved = self._rx_saved_all()
        existed = name in saved
        saved[name] = entry
        self._rx_store(saved, select=name)
        self.rx_saved_note.config(text=("Updated" if existed else "Saved") + f" \"{name}\".", fg=GREEN)

    def _rx_entry(self):
        """The current search as a saved-search entry."""
        m = self.vars["rx_mode"].get()
        text, _notes = self.rx_text()
        entry = {"mode": m, "text": text, "any": self.vars["rx_any"].get()}
        if m in ("Waystones", "Tablet"):
            entry["sel"] = dict(self.rx_sel[m])
            entry["mins"] = self.rx_minimums()
        else:
            cls = self.vars["rx_gear_class"].get()
            entry["cls"] = cls
            entry["sel"] = dict(self.rx_gear.get(cls, {}))
        return entry

    def _rx_copy_code(self):
        own = self.__dict__.get("rx_own")
        if own:
            self._clip_put(own)
            self.rx_saved_note.config(text="Your regex is copied as it is: others can paste it in the game's search"
                                      + ("." if SAFE else " or under My regex."), fg=GREEN)
            return
        e = self._rx_entry()
        if not e["sel"] and not any((e.get("mins") or {}).values()):
            self.rx_saved_note.config(text="Choose some mods first.", fg=RED)
            return
        e.pop("text", None)
        e["name"] = self.rx_save_name.get().strip()
        self._clip_put(TL.make_code("search", e))
        self.rx_saved_note.config(text="Share code copied: paste it anywhere. Others use Paste code.", fg=GREEN)

    def _rx_paste_code(self):
        try:
            kind, e = TL.read_code(self._clip_get())
            if kind != "search":
                raise ValueError("That's a route code, not a search." + ("" if SAFE else
                                 " Paste it on the Custom route page."))
            if e.get("mode") not in ("Waystones", "Tablet", "Gear"):
                raise ValueError("The code has no search in it.")
            if e.get("mode") == "Gear" and e.get("cls") not in self.affixes.classes:
                e["cls"] = AX.CLASS_RENAMES.get(e.get("cls"), (None,))[0] or self.vars["rx_gear_class"].get()
        except ValueError as err:
            self.rx_saved_note.config(text=str(err), fg=RED)
            return
        self._rx_apply_entry(e, e.get("name") or "")
        self.rx_saved_note.config(text="Search loaded from the code" + (f" (\"{e['name']}\")" if e.get("name") else "")
                                  + ". Save it to keep it.", fg=GREEN)

    def _rx_load_saved(self):
        name = self.rx_saved_labels.get(self.rx_saved_var.get())
        e = self._rx_saved_all().get(name)
        if not e:
            return
        if e.get("mode") == "Own":                # the player's own text: nothing to tick in the list
            self.rx_own = e.get("text", "")
            self.rx_save_name.set(name)
            self._rx_show_text(self.rx_own)
            self.rx_note.config(text="")
            self.rx_saved_note.config(text=f"\"{name}\" is your own regex, shown under SEARCH TEXT."
                                      + ("" if SAFE else " The rollers can use it too: My regex."), fg=GREEN)
            return
        self._rx_apply_entry(e, name)
        self.rx_saved_note.config(text=f"Loaded \"{name}\".", fg=GREEN)

    def _rx_apply_entry(self, e, name):
        m = e.get("mode", "Waystones")
        self.vars["rx_mode"].set(m)
        self.vars["rx_any"].set(e.get("any", "Any"))
        if m in ("Waystones", "Tablet"):
            self.rx_sel[m] = {k: v for k, v in (e.get("sel") or {}).items() if k in self.mapmods[m].by_key}
            mins = e.get("mins") or {}
            self.vars["rx_min_rarity"].set(int(mins.get("rarity", 0) or 0))
            self.vars["rx_min_pack"].set(int(mins.get("pack", 0) or 0))
            self.vars["rx_min_waystones"].set(int(mins.get("waystones", 0) or 0))
        else:
            cls = e.get("cls") or self.vars["rx_gear_class"].get()
            self.vars["rx_gear_class"].set(cls)
            self.rx_gear[cls] = dict(e.get("sel") or {})
        self.rx_save_name.set(name)
        self._rx_save_state()
        self._rx_mode_changed()
        if hasattr(self, "wr_goal_lbl"):
            self._wr_show_goal()

    def _rx_delete_saved(self):
        name = self.rx_saved_labels.get(self.rx_saved_var.get())
        saved = self._rx_saved_all()
        if name not in saved:
            self.rx_saved_note.config(text="Pick a saved search to delete.", fg=MUTED)
            return
        del saved[name]
        self.vars["rx_saved"].set(json.dumps(saved))
        self._save_config(quiet=True)
        self.rx_saved_var.set("")
        self._rx_saved_refresh()
        self.rx_saved_note.config(text=f"Deleted \"{name}\".", fg=MUTED)

    def _rx_copy(self):
        text = self.rx_out.get("1.0", "end").strip()
        if text:
            self.clipboard_clear()
            self.clipboard_append(text)
            self.rx_count.config(text=self.rx_count.cget("text").split("   ")[0] + "   copied")

    # =====================================================================
    # Waystone roller tab
    # =====================================================================
    WR_ORBS = (("alch", "Alchemy"), ("chaos", "Chaos"), ("exalt", "Exalted"))

    def _build_wr_tab(self):
        root = self._tab("Waystone roller")
        root.columnconfigure(0, weight=0)
        root.columnconfigure(1, weight=1)
        root.rowconfigure(1, weight=1)
        head = tk.Frame(root, bg=BG)
        head.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 14))
        self._head(head, "Waystone roller", "Roll waystones or tablets until they have the mods you want.")
        left = tk.Frame(root, bg=BG)
        left.grid(row=1, column=0, sticky="ns", padx=(0, 14))

        c0, f0 = self._card(left, "WHAT AND WHERE")
        c0.pack(fill="x", pady=(0, 12))
        for i, (v, t) in enumerate((("Waystones", "Waystones"), ("Tablet", "Tablets"))):
            ttk.Radiobutton(f0, text=t, value=v, variable=self.vars["wr_table"],
                            command=self._wr_show_goal).grid(row=1, column=i, sticky="w", padx=(0, 14))
        for i, (key, text) in enumerate(TA_MODES):
            ttk.Radiobutton(f0, text=text, value=key, variable=self.vars["wr_mode"],
                            command=self._wr_mode_changed).grid(row=2 + i // 2, column=i % 2, sticky="w",
                                                                padx=(0, 14), pady=(6 if i < 2 else 0, 0))

        c1, self.wr_pos_frame = self._card(left, "SCREEN POSITIONS")
        c1.pack(fill="x", pady=(0, 12))

        c2, f2 = self._card(left, "ORBS AND LIMITS")
        c2.pack(fill="x", pady=(0, 12))
        ck = ttk.Checkbutton(f2, text="Alchemy normal ones first", variable=self.vars["wr_use_alch"],
                             command=self._wr_mode_changed)
        ck.grid(row=1, column=0, columnspan=7, sticky="w")
        Tooltip(ck, "Makes a normal (white) waystone rare before rolling. Without it, normal ones are skipped.")
        ck = ttk.Checkbutton(f2, text="Exalt to fill open slots", variable=self.vars["wr_use_exalt"],
                             command=self._wr_mode_changed)
        ck.grid(row=2, column=0, columnspan=7, sticky="w")
        Tooltip(ck, "Before each Chaos Orb, adds mods with Exalted Orbs while a waystone has fewer than 6 or a tablet "
                    "fewer than 4.")
        self._spin_row(f2, 3, "Chaos per item", "wr_max_chaos", 1, 500, 5,
                       "Gives up on a waystone after this many Chaos Orbs and moves on.")
        self._spin_row(f2, 4, "Chaos in total", "wr_max_total", 1, 5000, 10, "The run stops after this many.")
        ttk.Label(f2, text="When one is done").grid(row=5, column=0, sticky="w", pady=3)
        cb = ttk.Combobox(f2, textvariable=self.vars["wr_on_hit"], values=["Keep going", "Stop"], state="readonly",
                          width=11)
        cb.grid(row=5, column=2, columnspan=5, sticky="e", padx=(20, 0))

        ctl = tk.Frame(left, bg=BG)
        ctl.pack(fill="x")
        v = {}
        v["start_btn"] = ttk.Button(ctl, text=f"▶ Start ({hk_show(HOTKEYS['start'])})", style="Start.TButton",
                                    command=lambda: self.start(kind="wr"))
        v["start_btn"].pack(side="left", fill="x", expand=True, padx=(0, 5))
        v["pause_btn"] = ttk.Button(ctl, text=f"Pause ({hk_show(HOTKEYS['pause'])})", style="Pause.TButton",
                                    command=self.toggle_pause, state="disabled")
        v["pause_btn"].pack(side="left", fill="x", expand=True, padx=(0, 5))
        v["stop_btn"] = ttk.Button(ctl, text=f"■ Stop ({hk_show(HOTKEYS['stop'])})", style="Stop.TButton",
                                   command=self.stop, state="disabled")
        v["stop_btn"].pack(side="left", fill="x", expand=True)
        diag = tk.Frame(left, bg=BG)
        diag.pack(fill="x", pady=(8, 0))
        for i, (text, tip, cmd) in enumerate((
                ("Test positions", "Moves the mouse over the orbs and the first and last cell. No clicks.",
                 self.wr_test_positions),
                ("Test read", "Copies the first chosen item and shows which of your mods it has.", self.wr_test_read),
                ("Copy log", "Copies the log to your clipboard.", self.copy_log),
                ("Save", "Saves positions and options. Also saved when you close.", self._save_config))):
            b = ttk.Button(diag, text=text, command=cmd)
            b.grid(row=i // 2, column=i % 2, sticky="ew", padx=(0, 6) if i % 2 == 0 else 0, pady=(0, 6))
            Tooltip(b, tip)
        diag.columnconfigure(0, weight=1)
        diag.columnconfigure(1, weight=1)

        right = tk.Frame(root, bg=BG)
        right.grid(row=1, column=1, sticky="nsew")
        right.columnconfigure(0, weight=1)
        right.rowconfigure(3, weight=1)
        c4, f4 = self._card(right, "GOAL")
        c4.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        f4.columnconfigure(0, weight=1)
        self.rxg["wr"] = RegexGoal(self, f4, "wr")
        f4 = self.rxg["wr"].stats
        self.wr_goal_lbl = tk.Label(f4, text="", bg=CARD, fg=TEXT, font=("Segoe UI", 10), anchor="w", justify="left",
                                    wraplength=grown(640))
        self.wr_goal_lbl.grid(row=1, column=0, sticky="w")
        b = ttk.Button(f4, text="Choose mods...", style="Accent.TButton", command=self._wr_edit_goal)
        b.grid(row=1, column=1, sticky="ne", padx=(12, 0))
        c4.bind("<Configure>", lambda e: self.wr_goal_lbl.config(
            wraplength=max(200, e.width - 2 * c4.P - 32 - b.winfo_reqwidth() - 16)), add="+")
        Tooltip(b, "Opens the Search regex tab: the mods you want and avoid there are the goal here too.")

        self.wr_grid_card, gf = self._card(right, "ITEMS")
        self.wr_grid_card.grid(row=1, column=0, sticky="ew", pady=(0, 12))
        self.wr_grid = CellGrid(self, gf, self.wr_cells, lambda: self.vars["wr_mode"].get())

        v.update(self._status_card(right, 2, ("Items", "Done", "Chaos", "Alchemy")))
        v.update(self._log_card(right, 3))
        self.views["wr"] = v
        self.wr_stats = {"items": 0, "good": 0, "had": 0, "chaos": 0, "alch": 0, "exalt": 0}
        self._wr_mode_changed(first=True)
        self._wr_show_goal()

    def _wr_edit_goal(self):
        self.vars["rx_mode"].set(self.vars["wr_table"].get())
        self._rx_mode_changed()
        for i in range(self.tabs.index("end")):
            if self.tabs.tab(i, "text").strip() == "Search regex":
                self.tabs.select(i)

    def _wr_show_goal(self):
        table = self.vars["wr_table"].get()
        want, avoid, want_all, mins = self.rx_goal(table)
        W = self.mapmods[table]
        lines = []
        if want:
            lines.append(("All of: " if want_all and len(want) > 1 else "Any of: ")
                         + ";  ".join(W.by_key[k]["text"] for k in want))
        if avoid:
            lines.append("None of: " + ";  ".join(W.by_key[k]["text"] for k in avoid))
        if table == "Waystones":
            m = [f"{TL.HEADER_LABELS[k]} {v}%+" for k, v in mins.items() if v]
            if m:
                lines.append("At least: " + ",  ".join(m))
        if not lines:
            lines = ["No mods chosen yet: click \"Choose mods...\" and pick mods to want or avoid."]
        self.wr_goal_lbl.config(text="\n".join(lines))
        if "wr" in self.__dict__.get("rxg", {}):
            self.rxg["wr"].refresh()                      # waystones or tablets: the list goes by the other table

    def _wr_keys(self, kind, i):
        n = "" if i == 1 else str(i)
        return f"wr_{kind}{n}_x", f"wr_{kind}{n}_y"

    def _wr_used_orbs(self):
        out = ["chaos"]
        if self.vars["wr_use_alch"].get():
            out.insert(0, "alch")
        if self.vars["wr_use_exalt"].get():
            out.append("exalt")
        return out

    def _wr_mode_changed(self, first=False):
        mode = self.vars["wr_mode"].get()
        f = self.wr_pos_frame
        for w in f.grid_slaves():
            if int(w.grid_info().get("row", 0)) > 0:
                w.destroy()
        stacks = TA_STACKS if mode in ("stash", "quad") else 1
        names = dict(self.WR_ORBS)
        row = 1
        for kind in self._wr_used_orbs():
            for i in range(1, stacks + 1):
                xk, yk = self._wr_keys(kind, i)
                label = f"{names[kind]}" if stacks == 1 else f"{names[kind]} {i}"
                self._pos_row(f, row, label, xk, yk, f"Your {names[kind]} Orbs" + (
                    "" if stacks == 1 else f", stack {i} (in your inventory). Unused stacks: leave at 0, 0."))
                row += 1
        if mode == "single":
            self._pos_row(f, row, "Item", "wr_item_x", "wr_item_y", "The waystone or tablet you are rolling.")
            self.wr_grid_card.grid_remove()
        else:
            name = dict(TA_MODES)[mode].lower()
            self._pos_row(f, row, "Top-left cell", f"{mode}_x1", f"{mode}_y1",
                          f"The centre of the top-left cell of your {name} (shared with Transmute & Augment).")
            self._pos_row(f, row + 1, "Bottom-right", f"{mode}_x2", f"{mode}_y2",
                          f"The centre of the bottom-right cell of your {name}.")
            self.wr_grid_card.grid()
            self.wr_grid.draw()
        if not first:
            self._save_config(quiet=True)

    def _wr_stacks(self, kind):
        n = TA_STACKS if self.vars["wr_mode"].get() in ("stash", "quad") else 1
        out = []
        for i in range(1, n + 1):
            xk, yk = self._wr_keys(kind, i)
            x, y = self._num(xk), self._num(yk)
            if x > 0 and y > 0:
                out.append((x, y))
        return out

    def _wr_cells_xy(self):
        mode = self.vars["wr_mode"].get()
        if mode == "single":
            return [(0, 0, self._num("wr_item_x"), self._num("wr_item_y"))]
        cols, rows = TA_GRIDS[mode]
        x1, y1, x2, y2 = (self._num(f"{mode}_{k}") for k in ("x1", "y1", "x2", "y2"))
        px = (x2 - x1) / (cols - 1) if cols > 1 else 0
        py = (y2 - y1) / (rows - 1) if rows > 1 else 0
        return [(r, c, int(round(x1 + c * px)), int(round(y1 + r * py)))
                for r in range(rows) for c in range(cols) if (r, c) in self.wr_grid.selected(mode)]

    def _wr_ready_check(self):
        if INPUT_ERROR:
            self._log(INPUT_ERROR, RED, kind="wr")
            return False
        want, avoid, _a, mins = self.rx_goal(self.vars["wr_table"].get())
        if self.rxg["wr"].on():
            if not self._rx_ready("wr"):
                return False
        elif not want and not avoid and not any(mins.values()):
            self._set_status("NO GOAL", RED, "Choose mods to want or avoid first: \"Choose mods...\".", kind="wr")
            return False
        mode = self.vars["wr_mode"].get()
        keys = ["wr_item_x", "wr_item_y"] if mode == "single" else [f"{mode}_{k}" for k in ("x1", "y1", "x2", "y2")]
        if any(not self._wr_stacks(k) for k in self._wr_used_orbs()) or any(self._num(k) <= 0 for k in keys):
            self._set_status("NO POSITIONS", RED, "Set the orb and item positions with Pick first.", kind="wr")
            return False
        if mode != "single" and not self.wr_grid.selected(mode):
            self._set_status("NO CELLS", RED, "Choose the cells that hold items on the grid.", kind="wr")
            return False
        return True

    def _wr_launch(self):
        table = self.vars["wr_table"].get()
        want, avoid, want_all, mins = self.rx_goal(table)
        cfg = dict(self._waits(), **{k: self._num(k) for k in ("wr_max_chaos", "wr_max_total")})
        cfg.update(mode=self.vars["wr_mode"].get(), cells=self._wr_cells_xy(), table=table,
                   stacks={k: self._wr_stacks(k) for k in self._wr_used_orbs()},
                   use_alch=bool(self.vars["wr_use_alch"].get()), use_exalt=bool(self.vars["wr_use_exalt"].get()),
                   stop_on_hit=self.vars["wr_on_hit"].get() == "Stop", dry_run=bool(self.vars["dry_run"].get()),
                   goal=self.rxg["wr"].goal() or (want, avoid, want_all, mins if table == "Waystones" else {}))
        self.stop_event.clear()
        self.pause_event.clear()
        self.wr_stats = {"items": 0, "good": 0, "had": 0, "chaos": 0, "alch": 0, "exalt": 0}
        self.run_started = time.time()
        self.wr_grid.clear_states()
        self._view("wr")["progress"].config(value=0)
        self._run_buttons(True)
        self._log(f"Run started: {dict(TA_MODES)[cfg['mode']]}, {len(cfg['cells'])} cell(s), up to "
                  f"{cfg['wr_max_chaos']} Chaos per item and {cfg['wr_max_total']} in total."
                  + ("  DRY RUN: no clicks." if cfg["dry_run"] else ""), ACCENT, kind="wr")
        if not cfg["dry_run"]:
            self.clog.enabled = bool(self.vars["craft_log"].get())
            self.clog.start_run("Waystone roller", cfg.get("table", ""), "", "", "", "")
        self.worker = threading.Thread(target=self._wr_run, args=(cfg,), daemon=True)
        self.worker.start()

    def _wr_update_stats(self):
        v = self._view("wr")
        st = self.wr_stats
        for lbl, key in zip(v["stats"], ("items", "good", "chaos", "alch")):
            lbl.config(text=str(st[key]))
        mx = max(1, self._num("wr_max_total", 1))
        v["progress"].config(value=min(100, st["chaos"] * 100 / mx))
        if self.run_kind == "wr" and self._running() and not self.pause_event.is_set() and not self.stop_event.is_set():
            v["status_lbl"].config(text="ROLLING", fg=GREEN)
            v["detail_lbl"].config(text=f"Item {st['items']}, {st['chaos']} of up to {mx} Chaos Orbs.")

    def _wr_run(self, cfg):
        q = self.q
        self._orb_left = {}
        st = {"items": 0, "good": 0, "had": 0, "chaos": 0, "alch": 0, "exalt": 0}      # had: good before the first orb
        result = ("IDLE", MUTED, "Stopped.")
        W = self.mapmods[cfg["table"]]
        rx = cfg["goal"] if isinstance(cfg["goal"], RX.Goal) else None
        want, avoid, want_all, mins = ((), (), False, {}) if rx else cfg["goal"]
        good = lambda text, rd: bool(rx.hits(self._raw(text))) if rx else self._known(text) or W.good(rd, want, avoid, want_all, mins)
        single, looked = cfg["mode"] == "single", False
        cls_word = "waystone" if cfg["table"] == "Waystones" else "tablet"
        full = sum(AX.mod_slots(cfg["table"]))             # 6 mods on a waystone, 4 on a tablet
        stacks = cfg["stacks"]
        idx = {k: 0 for k in stacks}
        names = dict(self.WR_ORBS)
        warned = set()
        limit_items = 3 if cfg["dry_run"] else 10 ** 6
        took = True                                       # the last orb was used, not missed by the game

        def read(x, y, quick=False, before=None):
            nonlocal took
            if before is None:
                text = self._copy_at(x, y, cfg, quick)
            else:
                text, took = self._read_result(x, y, before, cfg)
            if not text:
                return "", None, None
            info = AX.parse_item(text)
            rd = W.read(text)
            q.put(("item", text, [], info))
            return text, info, rd

        def use(kind, x, y, before):
            """As in _ta_run: a missed click is tried again, _Stuck after 3. None when every stack is used up."""
            tries = 0
            while idx[kind] < len(stacks[kind]):
                ox, oy = stacks[kind][idx[kind]]
                self._use_ctx = ("Waystone roller", names[kind])
                try:
                    self._apply_orb(ox, oy, x, y, cfg)
                except _NoOrb:
                    self._use_ctx = None
                    idx[kind] += 1                    # empty stack, found before any click: try the next one
                    if idx[kind] < len(stacks[kind]):
                        q.put(("log", f"{names[kind]} stack {idx[kind]} is empty, using stack {idx[kind] + 1}.",
                               ACCENT))
                    continue
                text, info, rd = read(x, y, before=before)
                if not text:
                    raise _Gone()
                if cfg["dry_run"] or took:
                    return text, info, rd
                tries += 1
                if tries == 3:
                    raise _Stuck(f"{names[kind]}: the {cls_word} did not change 3 times in a row. The game missed the clicks (try "
                                 "larger waits in Settings), or " + (
                        "it is full: a rare tablet holds 2, 3 or 4 mods, depending on your Atlas passives."
                        if kind == "exalt" and cls_word == "tablet" else "this orb can't be used on it."))
                self._slower(cfg)
            return None

        def push():
            q.put(("wr_stats", dict(st)))

        def nmods(info, rd):
            return len(info["blocks"]) if info and info.get("advanced") else rd["mods"]

        def refused_for(info, rd):
            """Why no orb can be used on this item, or None."""
            if cls_word not in (info["item_class"] or "").lower():
                return f"{info['item_class'] or 'that item'} is not a {cls_word}"
            if rd["corrupted"]:
                return "corrupted"
            if rd["rarity"] == "magic":
                return "magic (Chaos needs a rare one; Regal it first)"
            if rd["rarity"] == "normal" and not cfg["use_alch"]:
                return "normal (turn on \"Alchemy normal ones first\")"
            return None

        try:
            for r, c, x, y in cfg["cells"]:
                if st["items"] >= limit_items or st["chaos"] >= cfg["wr_max_total"]:
                    break
                self._wait_if_paused()
                if not single:
                    q.put(("wcell", r, c, "work"))
                text, info, rd = read(x, y, quick=not single)
                if not text:
                    q.put(("wcell", r, c, "empty"))
                    if single:
                        result = ("ERROR", RED, self._cant_read() if self._item_lang else "No item under the Item position.")
                        return
                    continue
                why = refused_for(info, rd)
                if why:
                    q.put(("wcell", r, c, "skip"))
                    if why not in warned:
                        warned.add(why)
                        q.put(("log", f"Skipping: {why}.", MUTED))
                    if single:
                        result = ("SKIPPED", RED, f"The item is {why}.")
                        return
                    continue
                if rx and not looked and not good(text, rd):        # can this ever match? asked once, before any orb
                    looked = True
                    q.put(("rx_item", "wr", text))
                    refused = self._rx_refused(rx, text)
                    if refused:
                        q.put(("wcell", r, c, "skip"))
                        result = refused
                        return
                st["items"] += 1
                spent = st["chaos"] + st["alch"] + st["exalt"]
                where = "the item" if single else f"row {r + 1}, column {c + 1}"
                if rd["rarity"] == "normal":
                    got = use("alch", x, y, text)
                    if got is None:
                        result = ("STOPPED", ACCENT, "Out of Orbs of Alchemy. Check the Alchemy position(s).")
                        return
                    st["alch"] += not cfg["dry_run"]
                    text, info, rd = got
                ok = False
                here = 0
                exalts = 0
                while True:
                    if self._wait_if_paused():        # something may have been done by hand: look again before the next orb
                        text, info, rd = read(x, y)
                        if not text:
                            raise _Gone()
                        why = refused_for(info, rd) or (rd["rarity"] != "rare" and not cfg["dry_run"] and "it isn't rare any more")
                        if why:
                            result = ("SKIPPED", RED, f"The item changed while the run was paused: {why}. Nothing more was used.")
                            return
                    if good(text, rd):
                        ok = True
                        break
                    if cfg["use_exalt"] and exalts < full and nmods(info, rd) < full:
                        got = use("exalt", x, y, text)
                        if got is None:
                            result = ("STOPPED", ACCENT, "Out of Exalted Orbs. Check the Exalted Orb position(s).")
                            return
                        st["exalt"] += not cfg["dry_run"]
                        exalts += 1
                        text, info, rd = got
                        push()
                        continue
                    if here >= cfg["wr_max_chaos"] or st["chaos"] >= cfg["wr_max_total"]:
                        break
                    got = use("chaos", x, y, text)
                    if got is None:
                        result = ("STOPPED", ACCENT, "Out of Chaos Orbs. Check the Chaos position(s).")
                        return
                    st["chaos"] += not cfg["dry_run"]
                    here += 1
                    exalts = 0
                    text, info, rd = got
                    push()
                    if cfg["dry_run"] and here >= 2:
                        break
                if ok:
                    st["good"] += 1
                    st["had"] += st["chaos"] + st["alch"] + st["exalt"] == spent
                    q.put(("log", f"DONE at {where} after {here} Chaos.", GREEN))
                elif not cfg["dry_run"]:
                    q.put(("log", f"Gave up on {where} after {here} Chaos.", MUTED))
                if not single:
                    q.put(("wcell", r, c, "hit" if ok else "miss"))
                push()
                if ok and (cfg["stop_on_hit"] or single):
                    result = ("DONE", ACCENT, f"{where.capitalize()} has your mods after {here} Chaos.")
                    return
                if single and not cfg["dry_run"]:
                    result = ("GAVE UP", ACCENT, f"No match after {here} Chaos Orbs.")
                    return
            if cfg["dry_run"]:
                result = ("DRY RUN DONE", ACCENT, "Positions and reading work. Nothing was clicked.")
            else:
                result = ("DONE", ACCENT, f"{st['good']} of {st['items']} item(s) have your mods "
                                          f"({st['chaos']} Chaos used).")
        except _Stopped:
            result = ("STOPPED", ACCENT, f"Stopped by you after {st['items']} item(s).")
        except _Stuck as e:
            cfg["clicks"] = {}                        # maybe not missed clicks at all: no advice on the waits
            result = ("STOPPED", ACCENT, str(e))
        except _Gone:
            result = ("ERROR", RED, "The item is gone from its cell: " + GONE)
        except Exception as e:
            if pyautogui and isinstance(e, pyautogui.FailSafeException):
                result = ("ABORTED", RED, "Mouse moved into a screen corner: run aborted.")
            else:
                result = ("ERROR", RED, went_wrong(e))
        finally:
            result = self._hand_free(result)
            self._waits_note(cfg)
            q.put(("wr_stats", dict(st)))
            q.put(("wr_done",) + result)

    def wr_test_positions(self):
        if self._no_input():
            return
        if INPUT_ERROR or self._running() or self._countdown_job:
            return
        names = dict(self.WR_ORBS)
        spots = [(f"{names[k]} stack {i + 1}", x, y) for k in self._wr_used_orbs()
                 for i, (x, y) in enumerate(self._wr_stacks(k))]
        cells = self._wr_cells_xy()
        if self._not_picked(self._corners(cells, "wr"), "wr"):
            return
        if cells:
            spots.append(("first item", cells[0][2], cells[0][3]))
            if len(cells) > 1:
                spots.append(("last item", cells[-1][2], cells[-1][3]))

        def go():
            def work():
                try:
                    for lbl, x, y in spots:
                        self.q.put(("log", f"Mouse on {lbl} ({x}, {y})", BLUE))
                        pyautogui.moveTo(x, y, duration=0.25)
                        time.sleep(1.0)
                    self.q.put(("status", "IDLE", MUTED, "Positions shown. Nothing was clicked."))
                except Exception as e:
                    self.q.put(("status", "ERROR", RED, str(e)))
            threading.Thread(target=work, daemon=True).start()
        self.run_kind = None
        self._countdown(self._num("start_delay", 0, 10), go, "Showing positions in {}... (no clicks)")

    def wr_test_read(self):
        if self._no_input():
            return
        if INPUT_ERROR or self._running() or self._countdown_job:
            return
        cells = self._wr_cells_xy()
        if not cells or self._not_picked(self._corners(cells, "wr"), "wr"):
            return
        x, y = cells[0][2], cells[0][3]
        cfg = self._waits()
        table = self.vars["wr_table"].get()
        W = self.mapmods[table]
        want, avoid, want_all, mins = self.rx_goal(table)
        goal = self.rxg["wr"].goal()

        def go():
            def work():
                self.stop_event.clear()
                try:
                    text = self._copy_at(x, y, cfg)
                    if not text:
                        self.q.put(("status", "ERROR", RED, "Could not read an item there. Check the positions."))
                        return
                    if goal:
                        self._rx_tested(goal, text)
                        return
                    rd = W.read(text)
                    self.q.put(("item", text, [], AX.parse_item(text)))
                    tot = ", ".join(f"{TL.HEADER_LABELS[k]} {v}%" for k, v in rd["totals"].items())
                    good = W.good(rd, want, avoid, want_all, mins)
                    self.q.put(("status", "IDLE", MUTED, f"{rd['rarity'] or '?'}, {len(rd['have'])} known mod(s)"
                                + (f"; {tot}" if tot else "") + ("; matches your goal" if good else "")))
                except Exception as e:
                    self.q.put(("status", "ERROR", RED, str(e)))
            threading.Thread(target=work, daemon=True).start()
        self._countdown(self._num("start_delay", 0, 10), go, "Reading the first item in {}... (nothing is used)")

    # =====================================================================
    # Forgemaster's Bench tab (3-to-1; what goes in and what comes out: poe2_bench)
    # =====================================================================
    BN_SPOTS = (("slot1", "Left slot", "The centre of the bench's left slot."),
                ("slot3", "Right slot", "The centre of the bench's right slot. The middle one is halfway between them."),
                ("btn", "Reforge button", "The bench's Reforge button."),
                ("out", "New item", "The slot above the three, where the new item comes out."))
    BN_COLS = (("on", "Use", 62), ("goes", "Goes in", 236), ("out", "Comes out", 270))
    BN_STATES = {"work": "now", "done": "done", "skip": "changed", "refused": "refused", "stopped": "stopped"}

    def _build_bn_tab(self):
        root = self._tab("Forgemaster's Bench")
        root.columnconfigure(0, weight=0)
        root.columnconfigure(1, weight=1)
        head = tk.Frame(root, bg=BG)
        head.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 14))
        self._head(head, "Forgemaster's Bench", "Puts three of the same in the bench and takes the new one out, for as long "
                                                "as there are three.")
        left = tk.Frame(root, bg=BG)
        left.grid(row=1, column=0, sticky="ns", padx=(0, 14))

        c1, f1 = self._card(left, "SCREEN POSITIONS")
        c1.pack(fill="x", pady=(0, 12))
        for i, (key, label, tip) in enumerate(self.BN_SPOTS):
            self._pos_row(f1, 1 + i, label, f"bn_{key}_x", f"bn_{key}_y", tip + " Open the bench in the game first.")
        self._pos_row(f1, 5, "Top-left cell", "inventory_x1", "inventory_y1",
                      "The centre of the top-left cell of your inventory (shared with the other pages).")
        self._pos_row(f1, 6, "Bottom-right", "inventory_x2", "inventory_y2",
                      "The centre of the bottom-right cell of your inventory.")
        self.bn_scroll_row = ttk.Frame(f1, style="Card.TFrame")
        self._pos_row(f1, 7, "Scroll of Wisdom", "bn_scroll_x", "bn_scroll_y",
                      "A stack of Scrolls of Wisdom in your inventory. Only for \"Use new items again\".")
        self.bn_scroll_row = [w for w in f1.grid_slaves(row=7)]
        b = ttk.Button(f1, text="Fill from screen size", command=self._bn_fill_positions)
        b.grid(row=8, column=0, columnspan=7, sticky="w", pady=(8, 0))
        Tooltip(b, "Works out all of these from your screen size (not the scrolls). Check them with Test positions, and Pick "
                   "the ones that are off.")

        c4, kf = self._card(left, "KEEP")
        c4.pack(fill="x", pady=(0, 12))
        kf.columnconfigure(0, weight=1)
        lbl = tk.Label(kf, text="An item that matches this search never goes in. It works like the game's own search box.",
                       bg=CARD, fg=MUTED, font=("Segoe UI", 9), anchor="w", justify="left")
        lbl.grid(row=1, column=0, sticky="ew", pady=(0, 8))
        self._fit_wrap(lbl)
        box = ttk.Frame(kf, style="Card.TFrame")
        box.grid(row=2, column=0, sticky="ew")
        box.columnconfigure(0, weight=1)
        self.bn_keep = KeepSearch(self, box)

        c2, f2 = self._card(left, "NEW ITEMS")
        c2.pack(fill="x", pady=(0, 12))
        ck = ttk.Checkbutton(f2, text="Use new items again", variable=self.vars["bn_again"], command=self._bn_again_changed)
        ck.grid(row=1, column=0, sticky="w")
        lbl = tk.Label(f2, text="Identifies each new item with a Scroll of Wisdom, keeps what matches your search, and puts "
                                "the rest back in until no three are left. Off: new items stay in your inventory.",
                       bg=CARD, fg=MUTED, font=("Segoe UI", 9), anchor="w", justify="left", wraplength=grown(300))
        lbl.grid(row=2, column=0, sticky="ew", pady=(4, 0))
        self._fit_wrap(lbl)

        ctl = tk.Frame(left, bg=BG)
        ctl.pack(fill="x")
        v = {}
        v["start_btn"] = ttk.Button(ctl, text=f"▶ Start ({hk_show(HOTKEYS['start'])})", style="Start.TButton",
                                    command=lambda: self.start(kind="bn"))
        v["start_btn"].pack(side="left", fill="x", expand=True, padx=(0, 5))
        Tooltip(v["start_btn"], "Works off the list. Without a list it reads your items first and waits for the next Start.")
        v["pause_btn"] = ttk.Button(ctl, text=f"Pause ({hk_show(HOTKEYS['pause'])})", style="Pause.TButton",
                                    command=self.toggle_pause, state="disabled")
        v["pause_btn"].pack(side="left", fill="x", expand=True, padx=(0, 5))
        Tooltip(v["pause_btn"], "Finishes the three it's working on, then waits.")
        v["stop_btn"] = ttk.Button(ctl, text=f"■ Stop ({hk_show(HOTKEYS['stop'])})", style="Stop.TButton",
                                   command=self.stop, state="disabled")
        v["stop_btn"].pack(side="left", fill="x", expand=True)
        diag = tk.Frame(left, bg=BG)
        diag.pack(fill="x", pady=(8, 0))
        for i, (text, tip, cmd) in enumerate((
                ("Test positions", "Moves the mouse over the slots, the button and the first and last cell. No clicks.",
                 self.bn_test_positions),
                ("Copy log", "Copies the log to your clipboard.", self.copy_log),
                ("Save", "Saves positions and options. Also saved when you close.", self._save_config))):
            b = ttk.Button(diag, text=text, command=cmd)
            b.grid(row=0, column=i, sticky="ew", padx=(0, 6) if i < 2 else 0)
            Tooltip(b, tip)
            diag.columnconfigure(i, weight=1)

        right = tk.Frame(root, bg=BG)
        right.grid(row=1, column=1, sticky="nsew")
        right.columnconfigure(0, weight=1)
        c3, gf = self._card(right, "YOUR ITEMS")
        c3.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        if self.bn_cells.get("inventory") is None:
            self.bn_cells["inventory"] = set()              # the player marks what may go in: nothing by default
        self.bn_grid = CellGrid(self, gf, self.bn_cells, lambda: "inventory",
                                legend=(("Marked", "sel"), ("Goes in", "work"), ("Stays", "skip"), ("New", "hit"),
                                        ("Not marked", "off")))
        b = ttk.Button(gf, text="Read items", style="Accent.TButton", command=self.bn_read)
        b.grid(row=5, column=0, columnspan=2, sticky="w", pady=(8, 0))
        Tooltip(b, "Hovers every marked cell and copies the item in it. Nothing is clicked.")
        b = ttk.Button(gf, text="What pays off today?", command=lambda: self.tabs.select(next(i for i, p in enumerate(self.tabs._pages) if p["text"] == "Prices")))
        b.grid(row=5, column=1, sticky="e", pady=(8, 0))
        Tooltip(b, "The Prices page compares each recipe's three with the one that comes out, at today's prices.")

        c5, lf = self._card(right, "THE THREES")
        c5.grid(row=1, column=0, sticky="ew", pady=(0, 12))
        lf.columnconfigure(0, weight=1)
        tv = ttk.Treeview(lf, columns=[c[0] for c in self.BN_COLS], show="headings", height=7, selectmode="none")
        for key, title, _w in self.BN_COLS:
            tv.heading(key, text=title, anchor="center" if key == "on" else "w")
            tv.column(key, anchor="center" if key == "on" else "w")
        fit_columns(tv, {key: w for key, _t, w in self.BN_COLS}, "out", ("goes",), 215)
        self.bn_tip = RowTip(tv, first=1)
        for tag, color in (("off", MUTED), ("work", ACCENT), ("done", GREEN), ("skip", ORANGE), ("refused", ORANGE),
                           ("stopped", ORANGE)):
            tv.tag_configure(tag, foreground=color)
        tv.grid(row=1, column=0, sticky="ew")
        sb = ttk.Scrollbar(lf, orient="vertical", command=tv.yview)
        sb.grid(row=1, column=1, sticky="ns")
        tv.configure(yscrollcommand=sb.set)
        tv.bind("<Button-1>", self._bn_click)
        self.bn_tree, self.bn_rows = tv, {}
        self.bn_left_lbl = tk.Label(lf, text="", bg=CARD, fg=MUTED, font=("Segoe UI", 9), anchor="w", justify="left")
        self.bn_left_lbl.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(8, 0))
        self._fit_wrap(self.bn_left_lbl)

        v.update(self._status_card(right, 2, ("Swaps", "Items used", "New items", "Kept")))
        v.update(self._log_card(right, 3, "LAST NEW ITEM  /  LOG"))
        self.views["bn"] = v
        self.bn_grid.draw()
        self._bn_again_changed(first=True)
        self._bn_fill()

    def _bn_again_changed(self, first=False):
        for w in self.bn_scroll_row:
            (w.grid if self.vars["bn_again"].get() else w.grid_remove)()
        if not first:
            self._save_config(quiet=True)

    def _bn_fill_positions(self):
        """The bench's and the inventory's positions from the screen size (poe2_calib)."""
        sw, sh, ui = self._cal_args()
        for key, (x, y) in CB.bench(sw, sh, ui).items():
            self.vars[f"bn_{key}_x"].set(x)
            self.vars[f"bn_{key}_y"].set(y)
        for n, (x, y) in enumerate(CB.grid("inventory", sw, sh, ui), 1):
            self.vars[f"inventory_x{n}"].set(x)
            self.vars[f"inventory_y{n}"].set(y)
        self._save_config(quiet=True)
        self._set_status("IDLE", MUTED, f"Filled in for a {sw} × {sh} screen. Open the bench in the game and check them with "
                                        "Test positions.", kind="bn")

    # ---------- the list ----------
    def _bn_replan(self):
        """The list again from what was read: after reading, and when the search changes."""
        search = self.bn_keep.search() if self.bn_keep.text() else None
        self.bn_swaps, self.bn_left = BN.plan(self.bn_things, search.matches if search else None)
        self._bn_fill()

    def _bn_reset(self):
        self.bn_things = []
        self.bn_new.clear()
        self._bn_replan()

    def _bn_todo(self):
        """The ticked rows that Start still has to do."""
        return [s for s in self.bn_swaps if s.on and not s.state]

    def _bn_fill(self):
        self.bn_tree.delete(*self.bn_tree.get_children())
        self.bn_rows = {}
        for s in self.bn_swaps:
            self._bn_row(s)
        self._bn_say_left()
        self._bn_paint()

    def _bn_say_left(self):
        why = [f"{n} × {w}".replace(" ", "\u00a0") for w, n in Counter(w for _t, w in self.bn_left).most_common()]
        self.bn_left_lbl.config(text="Left alone:  " + "\u00a0\u00a0·  ".join(why) if why else         # breaks between reasons
                                "" if self.bn_swaps else "Mark your items above and press Read items: the threes show up here.")

    def _bn_paint(self):
        """The colours of the marked cells: what goes in, what stays, and what's new."""
        self.bn_grid.state = {t.cell: "skip" for t, _w in self.bn_left}
        self.bn_grid.state.update({t.cell: "empty" if s.state == "done" else "work" if s.on and not s.state else "skip"
                                   for s in self.bn_swaps for t in s.things})
        self.bn_grid.state.update(dict.fromkeys(self.bn_new, "hit"))
        self.bn_grid.draw()

    def _bn_values(self, s):
        rest = f" ({s.rest} left)" if s.rest else ""
        return self.BN_STATES.get(s.state, "✓" if s.on else ""), s.goes_in, s.comes_out + rest

    def _bn_row(self, s):
        """Shows a row of the list, or shows it again."""
        tags = (s.state or ("" if s.on else "off"),)
        iid = next((i for i, x in self.bn_rows.items() if x is s), None)
        if iid is None:
            self.bn_rows[self.bn_tree.insert("", "end", values=self._bn_values(s), tags=tags)] = s
        else:
            self.bn_tree.item(iid, values=self._bn_values(s), tags=tags)

    def _bn_set(self, s, on):
        """Ticks a row or takes the tick off."""
        s.on = on
        self._bn_row(s)
        self._bn_paint()

    def _bn_click(self, e):
        s = self.bn_rows.get(self.bn_tree.identify_row(e.y))
        if s and not s.state and not self._running():
            self._bn_set(s, not s.on)

    def _bn_mark(self, s, state):
        """A run got to this row. Its items may be gone or somewhere else now, so a new list never counts them again."""
        s.state = state
        self.bn_things = [t for t in self.bn_things if t not in s.things]
        if state == "work":
            self.bn_new -= {t.cell for t in s.things}
        self._bn_row(s)
        try:
            self.bn_tree.see(next(i for i, x in self.bn_rows.items() if x is s))
        except Exception:
            pass
        self._bn_paint()

    def _bn_add_rows(self, swaps):
        """Another round: threes that the new items made, with what had no third before."""
        used = {t.cell for s in swaps for t in s.things}
        self.bn_left = [(t, why) for t, why in self.bn_left if t.cell not in used]
        self.bn_swaps += swaps
        for s in swaps:
            self._bn_row(s)
        self._bn_say_left()

    # ---------- reading ----------
    def _bn_cfg(self):
        spot = lambda k: (self._num(f"bn_{k}_x"), self._num(f"bn_{k}_y"))
        x1, y1, x2, y2 = (self._num(f"inventory_{k}") for k in ("x1", "y1", "x2", "y2"))
        cols, rows = TA_GRIDS["inventory"]
        left, right = spot("slot1"), spot("slot3")
        search = self.bn_keep.search() if self.bn_keep.text() else None
        cfg = self._waits()
        cfg.update(dry_run=bool(self.vars["dry_run"].get()), again=bool(self.vars["bn_again"].get()),
                   spare=[t for t, why in self.bn_left if why == BN.NO_THIRD],
                   slots=[left, ((left[0] + right[0]) // 2, (left[1] + right[1]) // 2), right], btn=spot("btn"),
                   out=spot("out"), scroll=spot("scroll"), keep=search.matches if search else None,
                   marked=sorted(self.bn_grid.selected("inventory"), key=lambda rc: (rc[1], rc[0])),
                   cells={(r, c): (round(x1 + (x2 - x1) * c / (cols - 1)), round(y1 + (y2 - y1) * r / (rows - 1)))
                          for r in range(rows) for c in range(cols)})
        return cfg

    def _bn_ready_check(self):
        if INPUT_ERROR:
            self._log(INPUT_ERROR, RED, kind="bn")
            return False
        if self.bn_keep.text() and self.bn_keep.search() is None:
            self._set_status("BROKEN SEARCH", RED, f"Your KEEP search can't be used: {self.bn_keep.error}", kind="bn")
            return False
        spots = [(label, f"bn_{key}_x", f"bn_{key}_y") for key, label, _t in self.BN_SPOTS]
        spots += [("Top-left cell", "inventory_x1", "inventory_y1"), ("Bottom-right", "inventory_x2", "inventory_y2")]
        missing = [label for label, xk, yk in spots if self._num(xk) <= 0 or self._num(yk) <= 0]
        if missing:
            self._set_status("NO POSITIONS", RED, f"Not set yet: {', '.join(missing)}. Press Fill from screen size, or Pick them.",
                             kind="bn")
            return False
        if self.vars["bn_again"].get() and (self._num("bn_scroll_x") <= 0 or self._num("bn_scroll_y") <= 0):
            self._set_status("NO POSITIONS", RED, "Pick where your Scrolls of Wisdom are, or switch \"Use new items again\" off.",
                             kind="bn")
            return False
        if not self.bn_grid.selected("inventory"):
            self._set_status("NO CELLS", RED, "Mark the cells that hold your items: drag over them on the grid.", kind="bn")
            return False
        return True

    def bn_read(self):
        """The Read items button: a new list."""
        if self._no_input() or self._running() or self._countdown_job:
            return
        self._bn_reset()
        self.start(kind="bn")

    def _bn_launch(self):
        cfg, todo = self._bn_cfg(), self._bn_todo()
        self.stop_event.clear()
        self.pause_event.clear()
        self.bn_stats = {"swaps": 0, "used": 0, "new": 0, "kept": 0, "total": sum(s.times for s in todo), "read": 0,
                         "cells": 0 if todo else len(cfg["marked"])}
        self.run_started = time.time()
        self._view("bn")["progress"].config(value=0)
        self._run_buttons(True)
        if todo:
            self._log(f"Run started: {self.bn_stats['total']} swap(s) from your list."
                      + ("  DRY RUN: no clicks." if cfg["dry_run"] else ""), ACCENT, kind="bn")
        else:
            self._bn_reset()
            self.bn_grid.clear_states()
            self._log(f"Reading {len(cfg['marked'])} cell(s). Nothing is clicked.", ACCENT, kind="bn")
        self.worker = threading.Thread(target=self._bn_run if todo else self._bn_read_run,
                                       args=(cfg, todo) if todo else (cfg,), daemon=True)
        self.worker.start()

    def _bn_read_run(self, cfg):
        """Hovers every marked cell and copies what's in it (no clicks)."""
        q, things, result = self.q, [], None
        try:
            for n, cell in enumerate(cfg["marked"], 1):
                self._wait_if_paused()
                q.put(("wcell_bn",) + cell + ("work",))
                text = self._copy_at(*cfg["cells"][cell], cfg, quick=True)
                if text:
                    things.append(BN.look(text, cell, self._raw(text)))
                q.put(("wcell_bn",) + cell + ("sel" if text else "empty",))
                q.put(("bn_stats", {"read": n}))
            q.put(("bn_list", things))
        except _Stopped:
            result = ("STOPPED", ACCENT, "Stopped by you. Nothing was clicked.")
        except Exception as e:
            result = self._run_error(e)
        finally:
            if result:
                q.put(("bn_done",) + result)

    def _bn_show(self, things):
        """The marked cells were read: the list, and what the player does next."""
        self.bn_things = things
        self._bn_replan()
        n, key = len(self.bn_swaps), hk_show(HOTKEYS["start"])
        if not things:
            result = ("NO ITEMS", RED, "The marked cells look empty. Is your inventory open? Check the cells with Test positions.")
        elif not n:
            result = ("NO THREES", ACCENT, "Nothing here comes in three. The line under the list says why.")
        else:
            again = "" if not self.vars["bn_again"].get() or self.bn_keep.text() else \
                " There's no KEEP search, so every new item goes back in."
            result = ("LIST READY", GREEN, f"{n} three{'s' * (n != 1)} found. Click a row to leave it out, then press Start "
                                           f"({key}).{again}")
        hidden = sum(why == "not identified" for _t, why in self.bn_left)
        if hidden:
            result = result[:2] + (result[2] + f" {hidden} {'isn' if hidden == 1 else 'aren'}'t identified yet: Doryani does that "
                                   "for free.",)
        self._bn_finished(*result, alert=False)

    def _bn_finished(self, label, color, detail, alert=True):
        if self.bn_stale:
            self.bn_stale = False
            self._bn_replan()
        self._bn_update_stats()
        self._set_status(label, color, detail, kind="bn")
        self._log(f"{label}: {detail}", GREEN if self.bn_stats["new"] else color, kind="bn")
        if alert:
            self._alert("Forgemaster's Bench", label, detail, self.bn_stats["kept"])
        self._run_finished()

    def _bn_update_stats(self):
        v, st = self._view("bn"), self.bn_stats
        for lbl, key in zip(v["stats"], ("swaps", "used", "new", "kept")):
            lbl.config(text=str(st[key]))
        done, total = (st.get("read", 0), st["cells"]) if st.get("cells") else (st["swaps"], st.get("total", 0))
        v["progress"].config(value=min(100, done * 100 / max(1, total)))
        if self.run_kind == "bn" and self._running() and not self.pause_event.is_set() and not self.stop_event.is_set():
            v["status_lbl"].config(text="READING" if st.get("cells") else "WORKING", fg=GREEN)
            v["detail_lbl"].config(text=f"Cell {done} of {total}." if st.get("cells") else f"{done} of {total} swaps done.")

    # ---------- the run ----------
    def _ctrl_click(self, x, y, cfg):
        """Ctrl+click moves an item from the inventory into the bench, and out of it again."""
        if SAFE:
            raise RuntimeError("The Safe edition never clicks or presses keys.")
        pyautogui.moveTo(x, y)
        self._sleep(max(40, cfg.get("aim_ms", 30)))
        if not cfg["dry_run"]:
            release_modifiers()
            ctrl_click(cfg.get("hold_ms", 50) / 1000)

    def _run_error(self, e):
        """(label, color, detail) for an exception that ended a run."""
        if pyautogui and isinstance(e, pyautogui.FailSafeException):
            return "ABORTED", RED, "Mouse moved into a screen corner: run aborted."
        return "ERROR", RED, went_wrong(e)

    def _bn_run(self, cfg, swaps):
        """Works off the ticked rows (poe2_bench.Run decides, _BenchHands clicks)."""
        q, colors = self.q, {"good": GREEN, "warn": ORANGE, "row": BLUE}
        names = {"row": "bn_row", "more": "bn_more", "stats": "bn_stats"}

        def tell(kind, *what):
            if kind == "log":
                q.put(("log", what[0], colors.get(what[1], TEXT)))
            elif kind == "cell":
                q.put(("wcell_bn",) + what[0] + (what[1],))
            elif kind == "item":
                q.put(("item", what[0], [], AX.parse_item(what[0])))
            else:
                q.put((names[kind],) + what)
        self._orb_left = {}
        run = BN.Run(_BenchHands(self, cfg), cfg, cfg["cells"], self.bn_things, tell, cfg["keep"], cfg["again"], cfg["spare"])
        result = ("STOPPED", ACCENT, "Stopped by you.")
        try:
            label, detail = (run.rehearse if cfg["dry_run"] else run.work)(swaps)
            result = (label, GREEN if label == "DONE" else ACCENT, detail)
        except BN.Stop as e:
            result = (e.args[0], RED, e.args[1])
        except _Stopped:
            if run.inside:
                result = result[:2] + ("Stopped by you. Something is still in the bench: take it out by hand.",)
        except Exception as e:
            result = self._run_error(e)
        finally:
            result = self._hand_free(result)
            q.put(("bn_stats", dict(run.stats)))
            q.put(("bn_done",) + result)

    def bn_test_positions(self):
        if self._no_input():
            return
        if INPUT_ERROR or self._running() or self._countdown_job:
            return
        cfg = self._bn_cfg()
        spots = list(zip(("left slot", "middle slot", "right slot"), cfg["slots"])) + [
            ("Reforge button", cfg["btn"]), ("new item", cfg["out"]), ("top-left cell", cfg["cells"][(0, 0)]),
            ("bottom-right cell", cfg["cells"][(4, 11)])]
        if self.vars["bn_again"].get():
            spots.append(("Scrolls of Wisdom", cfg["scroll"]))
        missing = [name for name, (x, y) in spots if x <= 0 or y <= 0]
        if missing:
            self._set_status("NO POSITIONS", RED, f"Not set yet: {', '.join(missing)}. Press Fill from screen size, or Pick them.",
                             kind="bn")
            return

        def go():
            def work():
                try:
                    for name, (x, y) in spots:
                        self.q.put(("log", f"Mouse on {name} ({x}, {y})", BLUE))
                        pyautogui.moveTo(x, y, duration=0.25)
                        time.sleep(1.0)
                    self.q.put(("status", "IDLE", MUTED, "Positions shown. Nothing was clicked."))
                except Exception as e:
                    self.q.put(("status", "ERROR", RED, str(e)))
            threading.Thread(target=work, daemon=True).start()
        self.run_kind = None
        self._countdown(self._num("start_delay", 0, 10), go, "Showing positions in {}... (no clicks)")

    # =====================================================================
    # Craft planner tab
    # =====================================================================
    PL_PRESETS = {
        "Transmute, Augment, Regal, Exalt to 6 mods": [
            {"kind": "Transmutation"}, {"kind": "Augmentation"}, {"kind": "Regal"},
            {"kind": "Exalted", "repeat": "Until done", "max": 3}],
        "...then Chaos until done (up to 50)": [
            {"kind": "Transmutation"}, {"kind": "Augmentation"}, {"kind": "Regal"},
            {"kind": "Exalted", "repeat": "Until done", "max": 3}, {"kind": "Chaos", "repeat": "Until done", "max": 50}],
        "Essence for stat 1, then Exalt": [
            {"kind": "Transmutation"}, {"kind": "Essence", "tier": "Magic → rare", "essence": 0},
            {"kind": "Exalted", "repeat": "Until done", "max": 4}],
        "Rare, Perfect Essence swap": [
            {"kind": "Transmutation"}, {"kind": "Augmentation"}, {"kind": "Regal"},
            {"kind": "Exalted", "repeat": "Until done", "max": 3},
            {"kind": "Essence", "tier": "Perfect (on a rare)", "essence": 0}],
        "Fill with Exalts, finish with Desecrate": [
            {"kind": "Transmutation"}, {"kind": "Augmentation"}, {"kind": "Regal"},
            {"kind": "Exalted", "repeat": "Until done", "max": 2}, {"kind": "Desecrate"}],
        "Greater orbs for a high-tier start": [
            {"kind": "Transmutation", "tier": "Greater"}, {"kind": "Augmentation", "tier": "Greater"},
            {"kind": "Regal", "tier": "Greater"}, {"kind": "Exalted", "tier": "Greater", "repeat": "Until done",
                                                    "max": 3}],
        "Chaos spam a rare (up to 100)": [
            {"kind": "Transmutation"}, {"kind": "Augmentation"}, {"kind": "Regal"},
            {"kind": "Exalted", "repeat": "Until done", "max": 3}, {"kind": "Chaos", "repeat": "Until done",
                                                                     "max": 100}],
        "League: fill, then Perfect Reforge the rest": [
            {"kind": "Transmutation"}, {"kind": "Augmentation"}, {"kind": "Regal"},
            {"kind": "Exalted", "repeat": "Until done", "max": 3}, {"kind": "Reforge", "tier": "Perfect"}],
        "League: Essence, fill, Greater Reforge": [
            {"kind": "Transmutation"}, {"kind": "Essence", "tier": "Magic → rare", "essence": 0},
            {"kind": "Exalted", "repeat": "Until done", "max": 4}, {"kind": "Reforge", "tier": "Greater"}],
        "Fill, Fracture, then Chaos the rest": [
            {"kind": "Transmutation"}, {"kind": "Augmentation"}, {"kind": "Regal"},
            {"kind": "Exalted", "repeat": "Until done", "max": 3}, {"kind": "Fracturing"},
            {"kind": "Chaos", "repeat": "Until done", "max": 30}],
        "League: get a T2, Upgrading Forgemark to T1": [
            {"kind": "Transmutation"}, {"kind": "Augmentation"}, {"kind": "Regal"},
            {"kind": "Exalted", "repeat": "Until done", "max": 3}, {"kind": "Upgrade (Forgemark)"}],
    }

    # =====================================================================
    # Craft planner: tell it what you want, it writes the craft step by step (poe2_guide)
    # =====================================================================
    def odds_targets(self, cls):
        """The stats the craft odds window aims at for an item type, and how many are needed: the Chaos spam /
        Custom route stats when they're for this item type (Full edition), else the Craft planner's stats."""
        if not SAFE and self.vars["item_class"].get() == cls and getattr(self, "targets", None):
            tg = list(self.targets)
            return tg, self._num("need", 1, max(1, len(tg)))
        if self.vars["g_class"].get() != cls:
            return [], 1
        tg, must, anys = [], 0, 0
        for fam, depth, group in self.guide_chosen():
            names = fam.tier_names()
            tg.append(AX.Target(fam, tuple(names[:depth] if depth > 0 else names)))
            if group == "Must have":
                must += 1
            else:
                anys += 1
        need = must + (min(anys, self._num("g_any_need", 1, 10)) if anys else 0)
        return tg, max(1, need)

    def guide_chosen(self):
        """[(family, depth, group)] from the saved Craft planner stats."""
        try:
            rows = json.loads(self.vars["g_targets"].get() or "[]")
        except Exception:
            rows = []
        cls = self.vars["g_class"].get()
        out = []
        for r in rows:
            try:
                fam = self.affixes.family(cls, r["affix"], r["family"], essence=True)
            except Exception:
                fam = None
            if fam is not None:
                depth = int(r.get("depth", 2))
                if r.get("floor"):
                    depth = self._g_floor_depth(cls, r["affix"], r["family"], int(r["floor"]), depth)
                out.append((fam, depth, r.get("group", "Must have")))
        return out

    def _g_floor_depth(self, cls, affix, family, floor, fallback):
        """The planner's depth (best tiers this item level can roll) for 'T<floor> or better'."""
        f = self._g_fam(cls, self.vars["g_base"].get(), affix, family)
        return max(1, f.depth_at(floor, self._num("g_ilvl", 1, 100))) if f else fallback

    def _g_fam(self, cls, base, affix, family):
        """The stat's tiers on this base (poe2_pobcraft.Fam, best first), or None. Cached per base."""
        cache = self.__dict__.setdefault("_g_fam_cache", {})
        if (cls, base) not in cache:
            one = self.pool.data.get(cls, {}).get(base)
            cache[(cls, base)] = {(f.side, f.family): f for f in PC.families(one, self.extra.names)} if one else {}
        return cache[(cls, base)].get(((affix or "").lower(), family))

    def _g_rows(self):
        try:
            return json.loads(self.vars["g_targets"].get() or "[]")
        except Exception:
            return []

    def _g_row_floor(self, r):
        """A planner stat's tier floor (1 = best): its saved floor, else the tier its depth reaches at this item
        level; None for stats without tiers on this base (essence-only, Well of Souls, Bloodmarks)."""
        f = self._g_fam(self.vars["g_class"].get(), self.vars["g_base"].get(), r.get("affix"), r.get("family"))
        if f is None:
            return None
        if r.get("floor"):
            return max(1, min(int(r["floor"]), len(f.tiers)))
        depth = int(r.get("depth", 2))
        ilvl = self._num("g_ilvl", 1, 100)
        allowed = [i + 1 for i, (_m, lvl, w, _p) in enumerate(f.tiers) if lvl <= ilvl and w > 0]
        if not allowed:
            return len(f.tiers)
        return len(f.tiers) if depth >= 99 else allowed[min(depth, len(allowed)) - 1]

    def _g_floor_options(self, cls, base, affix, family):
        """[(floor, label)] for a stat's drop-down: T1 only, T2 or better ... Any tier, each with its lowest roll.
        A floor, never a ceiling: a better tier always counts as a hit."""
        f = self._g_fam(cls, base, affix, family)
        if f is None:
            return []
        out = []
        for i, (_m, lvl, _w, parts) in enumerate(f.tiers):
            lo = parts[0][1] if parts else 0
            roll = f"{lo:g}+" if lo else ""
            k = i + 1
            if k == len(f.tiers):
                label = "Any tier" + (f"  ({roll})" if roll else "")
            else:
                label = ("T1 only" if k == 1 else f"T{k} or better") + (f"  ({roll})" if roll else "")
            out.append((k, label))
        return out

    def _g_auto_ilvl(self):
        """(item level, stat that needs it): the lowest item level that rolls every floor, never below the base."""
        cls, base = self.vars["g_class"].get(), self.vars["g_base"].get()
        best, why = max(1, self.pool.level(cls, base) or 1), None
        for r in self._g_rows():
            k = self._g_row_floor(r)
            f = self._g_fam(cls, base, r.get("affix"), r.get("family"))
            if k and f and f.level(k) > best:
                best, why = f.level(k), r
        return best, why

    def _g_set_floor(self, index, floor):
        """The player picked 'T<floor> or better' for planner stat `index`: save it, re-pick the item level (the
        lowest that rolls every floor), clear the old routes, remember it for the build item shown."""
        rows = self._g_rows()
        if not 0 <= index < len(rows):
            return
        rows[index]["floor"] = int(floor)
        self.vars["g_targets"].set(json.dumps(rows))
        item = self._pb_current_item()
        if item is not None:                             # first: the build item's own level goes by its saved floors
            fl = self._pb_floors_all()
            fl[self._pb_key(item)] = {f"{(r.get('affix') or '').lower()}|{r['family']}": int(r["floor"])
                                      for r in rows if r.get("floor")}
            self.vars["pb_floors"].set(json.dumps(fl))
        lvl, why = self._g_auto_ilvl()
        later = ""
        if item is not None and self._pb_later(item) is not None:            # a later stage crafts on it: it needs that level, too
            plan = self._pb_targets(item)
            if plan and plan["ilvl"] > lvl:
                lvl, why, later = plan["ilvl"], None, plan["later"]
        self.vars["g_ilvl"].set(lvl)
        for r in rows:                                   # keep the saved depths in step for older code paths
            k = self._g_row_floor(r)
            f = self._g_fam(self.vars["g_class"].get(), self.vars["g_base"].get(), r.get("affix"), r.get("family"))
            if k and f:
                r["depth"] = max(1, f.depth_at(k, lvl))
        self.vars["g_targets"].set(json.dumps(rows))
        self._save_config(quiet=True)
        self.g_routes = None
        fam = self._g_fam(self.vars["g_class"].get(), self.vars["g_base"].get(), why.get("affix"),
                          why.get("family")) if why else None
        need = (PC.tier_lines(fam, self._g_row_floor(why) or 1, lvl, self.extra.names, "low") or [""])[0] if fam \
            else ""
        self.g_status.config(text=f"Item level {lvl}: " + (
            f"the {later} can be crafted on it." if later else
            f"the lowest that rolls every tier you picked ({need or self._g_fam_label(why)} needs it)." if fam else
            f"the lowest {self.vars['g_base'].get()} drops at.") + " You can still change it. Then Find routes.",
            fg=MUTED)
        self._g_show_goal()
        self._g_show_routes()

    def _g_fam_label(self, r):
        try:
            return self.affixes.family(self.vars["g_class"].get(), r["affix"], r["family"], essence=True).label()
        except Exception:
            return r.get("family", "a stat")

    # ---- My build: which build item is in the planner, and what the player chose for it
    def _pb_current_item(self):
        """The build item now in the Craft planner, or None (none picked, or the planner was changed to another
        base since)."""
        if not getattr(self, "pb", None) or getattr(self, "pb_sel", None) is None:
            return None
        items = self.pb.stage(self.vars["pb_stage"].get()).items
        if not 0 <= self.pb_sel < len(items):
            return None
        item = items[self.pb_sel]
        return item if item.base == self.vars["g_base"].get() else None

    def _pb_planned(self):
        """(build item, its plan) when the planner holds exactly that item's stats at its item level, else None: other stats on the same base, a pasted
        share code or another item level are something else, and their price isn't the build item's."""
        item = self._pb_current_item()
        plan = self._pb_targets(item) if item is not None else None
        same = lambda rows: sorted((r["affix"].lower(), r["family"], int(r.get("floor") or 0), 0 if r.get("floor") else int(r.get("depth") or 0),
                                    r.get("group") or "") for r in rows)
        try:
            return (item, plan) if plan and same(plan["targets"]) == same(self._g_rows()) and int(self.vars["g_ilvl"].get()) == plan["ilvl"] else None
        except (KeyError, TypeError, ValueError):
            return None

    def _pb_key(self, item):
        """A build item's key for saved floors, prices and Done ticks: stage | slot | name | base."""
        stage = next((st.title for st in (self.pb.stages if getattr(self, "pb", None) else [])
                      if any(it is item for it in st.items)), self.vars["pb_stage"].get())
        return f"{stage}|{item.slot}|{item.name}|{item.base}"

    def _pb_json(self, key, empty):
        try:
            v = json.loads(self.vars[key].get() or "")
            return v if isinstance(v, type(empty)) else empty
        except Exception:
            return empty

    def _pb_floors_all(self):
        return self._pb_json("pb_floors", {})

    def _pb_targets(self, item, least=None):
        """What the planner would plan for a build item, without changing the planner: {cls, base, rune, ilvl, why,
        targets (g_targets rows), matches}. The player's saved floors win over the build's tiers. None when the
        item has no stat the planner knows. least: an item level it has at least; left out, the highest that any later stage needs that
        crafts on this very item (made at a lower level, it could never become the later one)."""
        cls, ms, left, rune, ess = self._pb_info(item)
        if item.rarity == "unique" or not cls or not ms:
            return None
        rows = []
        for mt in ms:
            fam = self.affixes.family(cls, mt.side.capitalize(), mt.family, essence=True)
            if fam is not None:
                rows.append((fam, mt))
        if not rows:
            return None
        saved = self._pb_floors_all().get(self._pb_key(item), {})
        floors = {(mt.side, mt.family): saved[f"{mt.side}|{mt.family}"] for _f, mt in rows
                  if f"{mt.side}|{mt.family}" in saved}
        lvl, why = PC.auto_ilvl(ms, floors, self.pool.level(cls, item.base))
        later = ""
        if least is None:
            least, nxt = 0, self._pb_later(item)
            while nxt is not None:
                plan = self._pb_targets(nxt[1], least=0)
                if plan and plan["ilvl"] > max(least, lvl):
                    least, later = plan["ilvl"], f"{nxt[1].label.lower()} of {nxt[0]}"
                nxt = self._pb_later(nxt[1])
        lvl = max(lvl, least)
        targets = []
        for f, mt in rows[:10]:
            fl = floors.get((mt.side, mt.family), mt.tier)
            targets.append({"affix": f.affix, "family": f.family, "floor": fl, "group": "Must have",
                            "depth": max(1, mt.fam.depth_at(fl, lvl))})
        for fam, _text in ess:                       # the essence's own stat: what that essence gives
            if len(targets) < 10 and not any(t["family"] == fam.family and t["affix"] == fam.affix for t in targets):
                targets.append({"affix": fam.affix, "family": fam.family, "group": "Must have",
                                "depth": len(fam.tier_names())})
        return {"cls": cls, "base": item.base, "rune": rune, "ilvl": lvl, "why": why, "later": later, "targets": targets,
                "matches": ms, "left": left}

    def _pb_warnings(self, item):
        """Warnings for a build item (corrupted implicit, rolls above the best tier, stats no rare can hold) and the
        note when a later stage wants the same item."""
        cls, ms, left, _rune, _ess = self._pb_info(item)
        if item.rarity != "rare" or not cls:
            return []
        if "base_stats" not in self.__dict__:
            self.base_stats = PC.load_base_stats()
        imp = (self.base_stats.get(item.base) or {}).get("imp", [])
        out = PC.warnings(item, ms, left, PC.corrupted_implicit(item, imp), self.pool.slots(cls, item.base))
        stage = next((st.title for st in self.pb.stages if any(it is item for it in st.items)), "") if self.pb else ""
        note = PC.later_stage_note(self.pb, stage, item) if stage else ""
        later = self._pb_later(item)
        if later is not None:
            title, other = later
            mine = self._pb_targets(item)                    # its item level is the one every later stage needs
            if mine and self._pb_targets(other):
                note = (f"{title} wants the same base and stats: make it on item level {mine['ilvl']} or higher and keep it, one craft covers both."
                        if note else f"Make it on item level {mine['ilvl']} or higher and keep it: the {other.label.lower()} of {title} can be "
                                     "crafted on it.")
        return out + ([note] if note else [])

    # ---- upgrade paths: an earlier stage's item that a later stage can craft on
    def _pb_upgrades(self):
        """{id(item): (earlier stage, its item)} of the loaded build (PC.upgrade_map)."""
        if not self.pb:
            return {}
        if "up" not in self._pb_cache:
            def wants(item):
                cls, ms, _left, _rune, _ess = self._pb_info(item)
                return {(mt.side, mt.family) for mt in ms} if cls else set()
            self._pb_cache["up"] = PC.upgrade_map([(st.title, st.items) for st in self.pb.stages], wants)
        return self._pb_cache["up"]

    def _pb_later(self, item):
        """(stage, item) that this one can be crafted into later, or None."""
        ups = self._pb_upgrades()
        return next(((st.title, it) for st in (self.pb.stages if self.pb else []) for it in st.items
                     if id(it) in ups and ups[id(it)][1] is item), None)

    def _pb_start(self, item, pool):
        """An earlier build item as it is when it's ready, 240 of them: each stat at the lowest tier that was good enough for it, and from no
        unwanted mods to every other slot full of them (a craft can end with any number). None when one of its stats isn't in this pool."""
        plan = self._pb_targets(item)
        out = dict(GD.new_item(), rarity="rare")
        for t in plan["targets"]:
            side = t["affix"].lower()
            f = self._g_fam(plan["cls"], plan["base"], side, t["family"])
            mid = f.tiers[min(max(1, t.get("floor") or 1), len(f.tiers)) - 1][0] if f is not None else None
            if mid in pool.by_id:
                mod = tuple(pool.by_id[mid][1]) + (side,)
            else:
                des = [x for x in pool.des.get(side, []) if x[0] == t["family"]]
                if des:                                  # only the Well of Souls gives it
                    mod = tuple(min(des, key=lambda x: x[2])) + (side,)
                    out["desmods"].add(mod[1])
                elif f is None:                          # an essence's own stat
                    mod = (t["family"], "essence:" + t["family"], 0, 0, (), side)
                    out["crafted"].add(mod[1])
                else:
                    return None
            out["mods"].append(mod)
        return GD.as_made(out, pool, 240)

    def _pb_worth(self, item):
        """What another one of a build item costs, in Divine Orbs, or None when that isn't known: crafted, bought, or the item before it and the
        work on that (which can be nothing: the item itself still isn't free)."""
        p = self._pb_price_of(item)
        ways = ([p["craft"]] if PC.craft_known(p) else []) + ([p["buy"]] if PC.buy_known(p) else [])
        if PC.upgrade_known(p):
            before = self._pb_worth(self._pb_upgrades()[id(item)][1])
            if before is not None:
                ways.append(before + p["up"]["cost"])
        return min(ways, default=None)

    # ---- craft or buy: one planner estimate and one trade search per build item, only on the player's click
    def _pb_job(self, item):
        """Everything one item's pricing needs, read on the main thread (the work runs in the background)."""
        job = self._pb_goal(self._pb_targets(item))
        if job is None:
            return None
        job.update(key=self._pb_key(item), label=f"{item.label}: {item.name}")
        stage, early = self._pb_upgrades().get(id(item), ("", None))
        mine = self._pb_targets(early) if early is not None else None
        if mine is not None:
            up = self._pb_goal(self._pb_targets(item, least=mine["ilvl"]))
            start = self._pb_start(early, up["pool"]) if up else None
            if start is not None:
                job["up"] = {"stage": stage, "name": early.name or early.label, "sig": self._pb_sig(mine), "ilvl": up["ilvl"],
                             "pool": up["pool"], "goal": up["goal"], "start": start,
                             "met": all(up["goal"].met(x["mods"]) for x in start),
                             "worth": self._pb_worth(early)}
        return job

    def _pb_goal(self, plan):
        """A plan (_pb_targets) as the planner's pool and goal, and the lines a trade search needs."""
        if plan is None:
            return None
        cls, base, ilvl, rune = plan["cls"], plan["base"], plan["ilvl"], plan["rune"]
        if cls not in self.pool.data or base not in self.pool.data[cls]:
            return None
        one = self.pool.with_rune(cls, base, rune) if rune else self.pool.data[cls][base]
        pool = GD.Pool(one, ilvl, self.extra.desecrated_pool(cls, base), self.extra.names,
                       self.extra.blood_pool(cls, base), self.pool.slots(cls, base))
        chosen, lines = [], []
        for t in plan["targets"]:
            try:
                fam = self.affixes.family(cls, t["affix"], t["family"], essence=True)
            except Exception:
                fam = None
            if fam is None:
                continue
            chosen.append((fam, int(t.get("depth", 2)), t.get("group", "Must have")))
            f = self._g_fam(cls, base, t["affix"], t["family"])
            if f is not None and not (fam.essence or fam.desecrated or fam.bloodforged):
                lines.append(PC.tier_lines(f, t.get("floor") or len(f.tiers), ilvl, self.extra.names, "low"))
            else:
                names = [n for n in fam.tier_names() if fam.text(n)]
                if names:
                    d = max(1, min(int(t.get("depth", len(names))), len(names)))
                    lines.append(TR.tier_line(fam.text(names[d - 1])))
        if not chosen:
            return None
        local = cls in TR.LOCAL_CLASSES or any(r["Category"] == "Weapons" for f in self.affixes.classes.get(cls, {})
                                               .values() for r in f.tiers.get("T1", [])[:1])
        return {"cls": cls, "base": base,
                "ilvl": ilvl, "pool": pool, "goal": self._g_goal_from(pool, chosen, 10), "lines": lines,
                "local": local, "sig": self._pb_sig(plan)}

    @staticmethod
    def _pb_sig(plan):
        """What a price was worked out for: the base, item level and floors. A price for other floors is stale."""
        return json.dumps([PC.COUNTING, plan["base"], plan["ilvl"], sorted((t["affix"], t["family"], t.get("floor") or 0,
                                                               t.get("depth") or 0) for t in plan["targets"])])

    def _pb_price_of(self, item):
        """The saved craft and buy estimates for a build item, or None (never priced, or priced for other floors)."""
        p = self._pb_json("pb_prices", {}).get(self._pb_key(item))
        plan = self._pb_targets(item)
        if not p or plan is None or p.get("sig") != self._pb_sig(plan):
            return None
        if p.get("up"):                                  # worked out for that earlier item, at its floors
            early = self._pb_upgrades().get(id(item), ("", None))[1]
            mine = self._pb_targets(early) if early is not None else None
            if mine is None or self._pb_sig(mine) != p["up"].get("sig"):
                p = {k: v for k, v in p.items() if k != "up"}
        return p

    def _pb_done_keys(self):
        return set(self._pb_json("pb_done", []))

    def _pb_toggle_done(self, item):
        done = self._pb_done_keys()
        done ^= {self._pb_key(item)}
        self.vars["pb_done"].set(json.dumps(sorted(done)))
        self._save_config(quiet=True)
        self._pb_show()

    def _pb_price_stage(self, only=None):
        """Price every rare of the shown stage that isn't ticked Done (or just `only`): a craft estimate from the
        planner and one trade search at the chosen floors, one item at a time, in the background."""
        if not self.pb or self._pb_pricing:
            return
        prices = dict(self._g_prices())
        if not prices:
            self.pb_price_lbl.config(text="Prices aren't loaded yet: click Load prices at the top first.", fg=RED)
            return
        st = self.pb.stage(self.vars["pb_stage"].get())
        done = self._pb_done_keys()
        items = [only] if only is not None else [it for it in st.items if self._pb_key(it) not in done]
        jobs = [j for j in (self._pb_job(it) for it in items if it.rarity == "rare") if j]
        if not jobs:
            self.pb_price_lbl.config(text="Nothing here to price: no rare the planner knows (uniques are bought).",
                                     fg=ORANGE)
            return

        def num(k):
            try:
                return AX.number(self.vars[k].get())
            except Exception:
                return 0.0
        cpd, epc = num("chaos_per_div"), num("ex_per_chaos")
        all_omens = bool(self.vars["g_all_omens"].get())
        omen = sorted(v for k, v in prices.items() if k.startswith("omen"))
        med_omen = omen[len(omen) // 2] if omen else None

        def price(name):
            v = self._g_price(name, prices)
            return med_omen if v is None and all_omens and name.startswith("Omen") else v

        ess = self.__dict__.get("_g_ess") or self._g_essences()
        league = (self.vars["league"].get() or "").strip()
        manual = bool(self.vars["league_manual"].get())
        cache = os.path.join(DATA_DIR, "trade_stats.json")
        self._pb_pricing, self._pb_stop, self._pb_used = True, False, set()
        self.pb_price_btn.state(["disabled"])
        self.pb_stop_btn.pack(side="left", padx=(6, 0))
        post = lambda fn: self.after(0, fn)

        def to_div(p):
            c = TR.to_chaos(p, cpd, epc, prices) if p else None
            return c / cpd if c is not None and cpd else None

        def work():
            low_priority_thread()          # the route search uses a whole CPU core: the game goes first
            client = self.__dict__.get("_g_trade") or TR.TradeClient(APP_VERSION)
            self._g_trade = client
            lg = league
            if not manual:
                try:
                    lg = AX.pick_league(league, AX.fetch_leagues())
                except Exception:
                    pass
            lg = lg or "Standard"
            try:
                index = TR.StatIndex(TR.load_stats(cache))
            except Exception:
                index = None
            busy = ""
            for n, job in enumerate(jobs):
                if self._pb_stop:
                    break
                head = f"Pricing {n + 1} of {len(jobs)}, {job['label']}: "
                post(lambda h=head: self.pb_price_lbl.config(text=h + "checking the trade site...", fg=MUTED))
                res = {"t": int(time.time()), "sig": job["sig"], "craft": None, "bad": None, "unknown": [],
                       "uses": {}, "buy": None, "sellers": 0, "listed": None, "why_buy": "", "why_craft": "",
                       "url": "", "league": lg}
                base_div = None
                if busy:
                    res["why_buy"] = busy
                else:
                    try:
                        _t, rows = client.listings(TR.base_query(job["base"], job["ilvl"]), lg)
                        sb = TR.seller_summary([(to_div(p), who) for p, who in rows])
                        base_div = sb["low"] if sb else None
                        if index is None:
                            res["why_buy"] = "the trade site's stat list couldn't be loaded"
                        else:
                            q, _used, skipped = TR.finished_query(job["cls"], job["base"], job["ilvl"], job["lines"],
                                                                  len(job["lines"]), index, job["local"])
                            if skipped:
                                res["why_buy"] = "can't search for " + skipped[0]
                            else:
                                total, rows = client.listings(q, lg)
                                sm = TR.seller_summary([(to_div(p), who) for p, who in rows])
                                res["listed"] = total
                                res["url"] = TR.search_url(q, lg)
                                if sm:
                                    res["buy"], res["sellers"] = sm["low"], sm["sellers"]
                                else:
                                    res["why_buy"] = "nobody sells it" if not total else "no prices we can read"
                    except TR.RateLimited as e:
                        busy = res["why_buy"] = f"trade site busy ({e})"
                    except Exception as e:
                        res["why_buy"] = f"trade site error ({type(e).__name__})"
                if base_div is None:
                    res["unknown"].append(f"white {job['base']}")
                if self._pb_stop:
                    break
                post(lambda h=head: self.pb_price_lbl.config(
                    text=h + "finding a craft route (this can take a minute)...", fg=MUTED))
                try:
                    R = GD.best_routes(job["goal"], job["pool"], job["cls"], price=price, base_price=base_div or 0.0,
                                       essences=ess, allowed=lambda nm: price(nm) is not None)
                    r = R.get("cheapest")
                    if r is not None:
                        res["craft"] = r.mean_cost()
                        bad = r.pct_cost(0.9)
                        res["bad"] = bad if bad != float("inf") else None
                        res["unknown"] += sorted(x for x in r.cost_unknown if x != GD.BASE)
                        res["uses"] = {(f"{job['base']} (white)" if nm == GD.BASE else nm): r.per_item(nm)
                                       for nm in r.uses if r.uses[nm]}
                    else:
                        res["why_craft"] = "no route found at these tiers"
                except Exception as e:
                    res["why_craft"] = f"the planner failed ({type(e).__name__})"
                up = job.get("up")
                if up and not self._pb_stop:
                    post(lambda h=head, s=up["stage"]: self.pb_price_lbl.config(
                        text=h + f"what crafting on the one from {s} costs...", fg=MUTED))
                    try:
                        R = {} if up["met"] else GD.best_routes(
                            up["goal"], up["pool"], job["cls"], price=price, base_price=up["worth"] or 0.0, essences=ess, start=up["start"],
                            start_repeat=True, allowed=lambda nm: price(nm) is not None)
                        cost = {"cost": 0.0, "bad": 0.0, "unknown": [], "uses": {}, "again": 0} if up["met"] else \
                            PC.upgrade_cost(R.get("cheapest"), up["worth"], up["name"], GD.BASE)
                        res["up"] = dict(cost,
                                         **{k: up[k] for k in ("stage", "name", "sig", "ilvl")})
                    except Exception as e:
                        log_error("upgrade path", type(e), e, e.__traceback__)
                post(lambda k=job["key"], r_=res: self._pb_store_price(k, r_))
            post(self._pb_price_done)
        threading.Thread(target=work, daemon=True).start()

    def _pb_store_price(self, key, res):
        allp = self._pb_json("pb_prices", {})
        allp[key] = res
        self.__dict__.setdefault("_pb_used", set()).update(res.get("uses") or ())     # whose prices the costs use
        self.vars["pb_prices"].set(json.dumps(allp))
        self._save_config(quiet=True)
        self._pb_show()
        if self.g_routes and self._pb_current_item() is not None:
            self._g_show_routes()

    def _pb_price_done(self):
        stopped = self._pb_stop
        self._pb_pricing = False
        self.pb_price_btn.state(["!disabled"])
        self.pb_stop_btn.pack_forget()
        old = self._old_prices(tuple(self.__dict__.get("_pb_used") or ()))
        self.pb_price_lbl.config(text=("Stopped. " if stopped else "Done. ") + "Every price is an estimate: crafting "
                                      "costs come from the planner, buying from the trade site's cheapest sellers." + old,
                                 fg=ORANGE if old else MUTED)
        self._pb_show()

    def _pb_price_stop(self):
        self._pb_stop = True
        self.pb_price_lbl.config(text="Stopping after this item...", fg=MUTED)

    def _pb_store_planner(self, R):
        """Find routes ran for a build item: its best route becomes the item's craft estimate. Not when it began with the player's own item:
        that isn't what making one costs."""
        if R.get("own"):
            return
        item = self._pb_current_item()
        plan = self._pb_targets(item) if item is not None else None
        if plan is None or not R.get("cheapest") or R.get("plan", self._pb_sig(plan)) != self._pb_sig(plan):
            return
        r = R[self._g_best_key(R)]
        allp = self._pb_json("pb_prices", {})
        key = self._pb_key(item)
        old = allp.get(key) if (allp.get(key) or {}).get("sig") == self._pb_sig(plan) else None
        res = dict(old or {"buy": None, "sellers": 0, "listed": None, "why_buy": "", "url": ""})
        bad = r.pct_cost(0.9)
        unknown = sorted(x for x in r.cost_unknown if x != GD.BASE)
        if R.get("base_unknown"):
            unknown.append(f"white {plan['base']}")
        res.update({"t": int(time.time()), "sig": self._pb_sig(plan), "craft": r.mean_cost(),
                    "bad": bad if bad != float("inf") else None, "unknown": unknown, "why_craft": "",
                    "uses": {(f"{plan['base']} (white)" if nm == GD.BASE else nm): r.per_item(nm)
                             for nm in r.uses if r.uses[nm]}})
        allp[key] = res
        self.vars["pb_prices"].set(json.dumps(allp))
        self._save_config(quiet=True)
        self._pb_show()

    def guide_set(self, cls, rows, base, rune, need):
        self.vars["g_class"].set(cls)
        self.vars["g_base"].set(base or "")
        self.vars["g_rune"].set(rune or "")
        self.vars["g_targets"].set(json.dumps([{"affix": f.affix, "family": f.family, "depth": d, "group": g}
                                               for f, d, g in rows]))
        self.vars["g_any_need"].set(max(1, int(need or 1)))
        self._save_config(quiet=True)
        self.g_routes = None
        self._g_show_goal()
        self._g_show_routes()

    def _g_pool(self):
        """(item type, base, Pool for the guide engine, item level) or (cls, base, None, ilvl)."""
        cls, base = self.vars["g_class"].get(), self.vars["g_base"].get()
        ilvl = self._num("g_ilvl", 1, 100)
        if cls not in self.pool.data:
            return cls, base, None, ilvl
        if base not in self.pool.data[cls]:
            base = self.pool.best_variant(cls, [], "") or next(iter(self.pool.data[cls]))
        rune = self.vars["g_rune"].get()
        one = self.pool.with_rune(cls, base, rune) if rune else self.pool.data[cls][base]
        return cls, base, GD.Pool(one, ilvl, self.extra.desecrated_pool(cls, base), self.extra.names,
                                  self.extra.blood_pool(cls, base), self.pool.slots(cls, base)), ilvl

    def _g_goal(self, pool):
        return self._g_goal_from(pool, self.guide_chosen(), self._num("g_any_need", 1, 10))

    @staticmethod
    def _g_goal_from(pool, chosen, need):
        """GD.Goal for [(family, depth, group)]: every Must have, and `need` of the Any of."""
        must, anyof = [], []
        for fam, depth, group in chosen:
            if fam.desecrated:
                w = GD.make_des_want(pool, fam.affix.lower(), fam.family, fam.label())
            elif fam.bloodforged:
                w = GD.make_blood_want(pool, fam.family, fam.label())
            elif fam.essence:
                w = GD.make_essence_want([fam.tiers[t][0] for t in fam.tier_names() if fam.tiers.get(t)],
                                         fam.affix.lower(), fam.family, depth, fam.label(), fam.groups)
            else:
                w = GD.make_want(pool, fam.affix.lower(), fam.family, depth, fam.label())
            if w is None:
                continue
            (anyof if group == "Any of" else must).append(w)
        groups = []
        if must:
            groups.append((len(must), must))
        if anyof:
            groups.append((min(len(anyof), need), anyof))
        return GD.Goal(groups)

    def _g_prices(self):
        try:
            return json.loads(self.vars["orb_prices"].get() or "{}")
        except Exception:
            return {}

    def _g_price(self, name, prices=None):
        """One use of a currency in Divine Orbs, or None. prices: a copy of the saved prices (for threads)."""
        prices = self._g_prices() if prices is None else prices
        n = name.lower()
        for k in (n, n.replace("'", "").replace(" ", "-"), n.replace("'", "")):
            if k in prices:
                return prices[k]
        if n == "divine orb":
            return 1.0
        return None

    def _g_ex_to_div(self, ex):
        try:
            cpd = AX.number(self.vars["chaos_per_div"].get())
            epc = AX.number(self.vars["ex_per_chaos"].get())
            return ex / (cpd * epc) if cpd and epc else 0.0
        except Exception:
            return 0.0

    def _g_money(self, div):
        if div is None or div == float("inf"):
            return "?"
        try:
            cpd = AX.number(self.vars["chaos_per_div"].get())
            epc = AX.number(self.vars["ex_per_chaos"].get())
        except Exception:
            cpd = epc = 0
        if div >= 1 or not (cpd and epc):
            return f"≈ {div:,.1f} div" if div < 100 else f"≈ {div:,.0f} div"
        return f"≈ {div * cpd * epc:,.0f} ex"

    def _build_guide_tab(self):
        self.g_routes = None
        self.g_helper = None
        root = self._tab("Craft planner")
        root.columnconfigure(0, weight=1)
        head = tk.Frame(root, bg=BG)
        head.grid(row=0, column=0, sticky="ew", pady=(0, 14))
        head.columnconfigure(0, weight=1)
        hl = tk.Frame(head, bg=BG)
        hl.grid(row=0, column=0, sticky="w")
        self._head(hl, "Craft planner", "Tell it what you want. It builds the craft, step by step.")
        hb = tk.Frame(head, bg=BG)
        hb.grid(row=0, column=1, sticky="se")
        ttk.Button(hb, text="Paste share code", command=self._g_paste_code).pack(side="left", padx=(0, 6))
        ttk.Button(hb, text="Copy share code", command=self._g_copy_code).pack(side="left", padx=(0, 6))
        ttk.Button(hb, text="Load prices", command=self._g_load_prices).pack(side="left")

        self._build_pb_card(root, 1)
        c1, f1 = self._card(root, "THE ITEM AND THE STATS YOU WANT")
        c1.grid(row=2, column=0, sticky="ew", pady=(0, 12))
        f1.columnconfigure(1, weight=1)
        # the game-style hover box: empty until an item type is picked, then it fills in as stats are chosen.
        # It sits above the item settings so the stats list keeps its width on a 1300 px window.
        boxw = tk.Frame(f1, bg=CARD)
        boxw.grid(row=1, column=0, sticky="nw", padx=(0, 26), pady=(0, 14))
        self.g_box_tabs = tk.Frame(boxw, bg=CARD)
        self.g_box_tabs.pack(fill="x", pady=(0, 6))
        self.g_box = tk.Frame(boxw, bg=self.BOX_BG, highlightthickness=1, highlightbackground=self.BOX_EDGE,
                              width=self.BOX_W, height=120)
        self.g_box.pack(anchor="w")
        self.g_box_note = tk.Label(boxw, text="", bg=CARD, fg=MUTED, font=("Segoe UI", 8), justify="left",
                                   anchor="w", wraplength=self.BOX_W)
        self.g_box_note.pack(fill="x", pady=(4, 0))
        left = ttk.Frame(f1, style="Card.TFrame")
        left.grid(row=2, column=0, sticky="nw", padx=(0, 26))
        self.g_item_lbl = tk.Label(left, text="", bg=CARD, fg=TEXT, font=("Segoe UI Semibold", 11), anchor="w",
                                   justify="left")
        self.g_item_lbl.grid(row=0, column=0, columnspan=3, sticky="w")
        self.g_item_sub = tk.Label(left, text="", bg=CARD, fg=MUTED, font=("Segoe UI", 9), anchor="w", justify="left")
        self.g_item_sub.grid(row=1, column=0, columnspan=3, sticky="w", pady=(0, 10))
        ttk.Label(left, text="Item level").grid(row=2, column=0, sticky="w", pady=3)
        sp = ttk.Spinbox(left, textvariable=self.vars["g_ilvl"], from_=1, to=100, increment=1, width=6,
                         command=self._g_changed)
        sp.grid(row=2, column=1, sticky="w", padx=(10, 0))
        sp.bind("<FocusOut>", lambda e: self._g_changed())
        ttk.Label(left, text="Start from", style="Muted.TLabel").grid(row=3, column=0, columnspan=3, sticky="w",
                                                                    pady=(12, 4))
        ttk.Radiobutton(left, text="White bases I buy", variable=self.vars["g_start"], value="white",
                        command=self._g_changed).grid(row=4, column=0, columnspan=3, sticky="w")
        rf = ttk.Frame(left, style="Card.TFrame")
        rf.grid(row=5, column=0, columnspan=3, sticky="w", pady=(4, 0))
        ttk.Radiobutton(rf, text="My item", variable=self.vars["g_start"], value="item",
                        command=self._g_changed).pack(side="left")
        ttk.Button(rf, text="Read it from the clipboard", command=self._g_read_item).pack(side="left", padx=(8, 0))
        self.g_start_lbl = tk.Label(left, text="", bg=CARD, fg=MUTED, font=("Segoe UI", 9), anchor="w",
                                    justify="left", wraplength=grown(280))
        self.g_start_lbl.grid(row=6, column=0, columnspan=3, sticky="w", pady=(2, 0))
        ttk.Label(left, text="White base price").grid(row=7, column=0, sticky="w", pady=(10, 3))
        bp = tipped(left, ttk.Entry, "What one white base costs you, in Exalted Orbs. Blank = 0 (you found it).",
                    textvariable=self.vars["g_base_price"], width=8)
        bp.grid(row=7, column=1, sticky="w", padx=(10, 0), pady=(10, 3))
        pc = ttk.Frame(left, style="Card.TFrame")
        pc.grid(row=8, column=0, columnspan=3, sticky="w", pady=(4, 0))
        ttk.Checkbutton(pc, text="Also price a part-done magic base at", variable=self.vars["g_part"]).pack(side="left")
        ttk.Entry(pc, textvariable=self.vars["g_part_price"], width=6).pack(side="left", padx=(6, 4))
        tk.Label(pc, text="ex", bg=CARD, fg=MUTED, font=("Segoe UI", 9)).pack(side="left")
        InfoIcon(pc, "A magic base that already has the hardest must-have stat (bought on the trade site). The "
                     "planner adds a fourth route that starts from it, so you can compare.").pack(side="left",
                                                                                              padx=(6, 0))
        ttk.Checkbutton(left, text="Use omens even without a market price", variable=self.vars["g_all_omens"]).grid(
            row=9, column=0, columnspan=3, sticky="w", pady=(6, 0))

        right = ttk.Frame(f1, style="Card.TFrame")
        right.grid(row=1, column=1, rowspan=2, sticky="new")
        right.columnconfigure(0, weight=1)
        rt = ttk.Frame(right, style="Card.TFrame")
        rt.grid(row=0, column=0, sticky="ew")
        rt.columnconfigure(0, weight=1)
        ttk.Label(rt, text="STATS YOU WANT", style="Muted.TLabel").grid(row=0, column=0, sticky="w")
        pi = ttk.Button(rt, text="Paste item", command=self._g_paste_item)
        pi.grid(row=0, column=1, sticky="e", padx=(0, 6))
        Tooltip(pi, "Copy an item (Ctrl+Alt+C in the game, or an item someone posted) and click this: its item "
                    "type, base, item level and stats become the goal, so the planner shows how to craft one like "
                    "it. Stat lines alone work too, for the item type you have chosen.")
        ttk.Button(rt, text="Choose stats...", style="Accent.TButton",
                   command=lambda: self.open_picker("guide")).grid(row=0, column=2, sticky="e")
        self.g_goal_box = ttk.Frame(right, style="Card.TFrame")
        self.g_goal_box.grid(row=1, column=0, sticky="ew", pady=(8, 0))
        self.g_goal_box.columnconfigure(1, weight=1)

        go = ttk.Frame(f1, style="Card.TFrame")
        go.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(16, 0))      # under the box and the settings
        go.columnconfigure(1, weight=1)
        self.g_find_btn = ttk.Button(go, text="Find routes", style="Hero.TButton", command=self._g_find)
        self.g_find_btn.grid(row=0, column=0, sticky="w")
        self.g_status = tk.Label(go, text="", bg=CARD, fg=MUTED, font=("Segoe UI", 9), anchor="w", justify="left",
                                 wraplength=grown(700))
        self.g_status.grid(row=0, column=1, sticky="w", padx=(14, 0))

        rh = tk.Frame(root, bg=BG)
        rh.grid(row=3, column=0, sticky="ew", pady=(4, 6))
        tk.Label(rh, text="ROUTES", bg=BG, fg=ACCENT, font=("Segoe UI Semibold", 9)).pack(side="left")
        tk.Label(rh, text="   Costs come from poe.ninja prices. Odds come from the app's mod weights (estimates).",
                 bg=BG, fg=MUTED, font=("Segoe UI", 9)).pack(side="left")
        self.g_cards = tk.Frame(root, bg=BG)
        self.g_cards.grid(row=4, column=0, sticky="ew")
        for i in range(4):
            self.g_cards.columnconfigure(i, weight=1, uniform="gcard")
        self.g_steps = tk.Frame(root, bg=BG)
        self.g_steps.grid(row=5, column=0, sticky="ew", pady=(14, 0))
        self.g_steps.columnconfigure(0, weight=1)
        # loot filter: the base you're crafting on stands out on the ground (moved here from the Craft queue)
        c3, f3 = self._card(root, "LOOT FILTER")
        c3.grid(row=6, column=0, sticky="ew", pady=(14, 0))
        f3.columnconfigure(0, weight=1)
        ttk.Label(f3, text="Makes a copy of your loot filter that shows the base you're crafting on in big text with a "
                           "gold border, a sound and a minimap star.",
                  style="Muted.TLabel", wraplength=grown(720), justify="left").grid(row=1, column=0, columnspan=2, sticky="w")
        fr = ttk.Frame(f3, style="Card.TFrame")
        fr.grid(row=2, column=0, sticky="w", pady=(10, 0))
        ttk.Label(fr, text="Your filter", style="Muted.TLabel").pack(side="left", padx=(0, 8))
        self.fl_var = tk.StringVar(value="")
        self.fl_box = ttk.Combobox(fr, textvariable=self.fl_var, values=FL.list_filters(), state="readonly", width=30)
        self.fl_box.pack(side="left")
        self.fl_box.bind("<Button-1>", lambda e: self.fl_box.config(values=FL.list_filters()))
        Tooltip(self.fl_box, f"Filters in {FL.filter_folder()}. Yours is never changed: the copy is "
                             "'<name> + RollsOfExile'. Pick it in the game: Options > Game > Item Filter.")
        tipped(fr, ttk.Button, "Writes the copy now (again after you change the base).", text="Write filter",
               style="Accent.TButton", command=self._fl_write).pack(side="left", padx=(10, 0))
        self.fl_note = ttk.Label(f3, text="", style="Muted.TLabel", wraplength=grown(720), justify="left")
        self.fl_note.grid(row=3, column=0, sticky="w", pady=(8, 0))
        self._g_show_goal()
        self._g_show_routes()
        self.after(350, self._pb_restore)

    # ---------- Craft planner: My build (Path of Building 2 stages and items) ----------
    PB_RARITY = {"rare": "#e9d58a", "unique": "#d4884a", "relic": "#82ad6a", "magic": "#8888ff"}
    PB_TILE = "#191c22"
    PB_TILE_SEL = "#1f1d19"

    def _build_pb_card(self, root, row):
        self.BOX_W = grown(App.BOX_W)                                  # the item box grows with the text in it
        self.pb, self.pb_sel, self.pb_tiles, self._pb_cache = None, None, [], {}
        self._pb_pricing = self._pb_stop = False
        c, f = self._card(root, "MY BUILD")
        c.grid(row=row, column=0, sticky="ew", pady=(0, 12))
        f.columnconfigure(0, weight=1)
        hb = ttk.Frame(f, style="Card.TFrame")
        hb.grid(row=0, column=1, sticky="e")
        tipped(hb, ttk.Button, "In Path of Building 2: Import/Export Build > Generate, then Copy. Or copy a pobb.in "
                               "link. Then click this: the build's items show here, one tab per item set.\n\n" + PB_HELP,
               text="Paste PoB code or pobb.in link", command=self._pb_paste).pack(side="left")
        tipped(hb, ttk.Button, "A guide site that exports one stage at a time (Mobalytics: each variant or "
                               "equipment stage): paste the next stage's code or pobb.in link and name it. It "
                               "becomes another tab of this build.",
               text="Add as another stage", command=self._pb_add).pack(side="left", padx=(6, 0))
        ttk.Button(hb, text="Load build file", command=self._pb_load_file).pack(side="left", padx=(6, 0))
        InfoIcon(hb, BUILD_FILE_HELP).pack(side="left", padx=(4, 0))
        ttk.Button(hb, text="Forget build", command=self._pb_forget).pack(side="left", padx=(6, 0))
        self.pb_head = tk.Label(f, text="", bg=CARD, fg=TEXT, font=("Segoe UI Semibold", 12), anchor="w")
        self.pb_head.grid(row=1, column=0, columnspan=2, sticky="w", pady=(4, 0))
        self.pb_note = tk.Label(f, text=PB_HELP, bg=CARD, fg=MUTED, font=("Segoe UI", 9), anchor="w", justify="left",
                                wraplength=grown(760))
        self.pb_note.grid(row=2, column=0, columnspan=2, sticky="w")
        self.pb_pending = None
        self.pb_name = tk.StringVar(value="")
        self.pb_name_row = ttk.Frame(f, style="Card.TFrame")         # shown while a pasted stage waits for a name
        ttk.Label(self.pb_name_row, text="Name this stage").pack(side="left")
        ttk.Entry(self.pb_name_row, textvariable=self.pb_name, width=28).pack(side="left", padx=(10, 0))
        ttk.Button(self.pb_name_row, text="Add stage", style="Accent.TButton",
                   command=self._pb_add_confirm).pack(side="left", padx=(8, 0))
        ttk.Button(self.pb_name_row, text="Cancel", command=self._pb_add_cancel).pack(side="left", padx=(6, 0))
        self.pb_tabs = tk.Frame(f, bg=CARD)
        self.pb_tabs.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(10, 0))
        self.pb_tabs_row = tk.Frame(f, bg=CARD)
        self.pb_tabs_row.grid(row=5, column=0, columnspan=2, sticky="w")
        self.pb_remove_btn = ttk.Button(self.pb_tabs_row, text="Remove this stage", command=self._pb_remove_stage)
        self.pb_box = tk.Frame(f, bg=CARD)
        self.pb_box.grid(row=4, column=0, columnspan=2, sticky="ew", pady=(10, 0))
        for i in range(4):
            self.pb_box.columnconfigure(i, weight=1, uniform="pbt")
        # save up: what the shown stage costs (cheapest mix of crafting and buying) and what to collect
        self.pb_save = tk.Frame(f, bg=FIELD, highlightthickness=1, highlightbackground=BORDER, padx=14, pady=10)
        self.pb_save.grid(row=7, column=0, columnspan=2, sticky="ew", pady=(8, 0))
        self.pb_save.columnconfigure(0, weight=1)
        sh = tk.Frame(self.pb_save, bg=FIELD)
        sh.grid(row=0, column=0, sticky="ew")
        self.pb_save_title = tk.Label(sh, text="SAVE UP FOR THIS STAGE", bg=FIELD, fg=ACCENT,
                                      font=("Segoe UI Semibold", 10))
        self.pb_save_title.pack(side="left")
        tk.Label(sh, text="  estimates", bg=FIELD, fg=MUTED, font=("Segoe UI", 9)).pack(side="left")
        self.pb_stop_btn = ttk.Button(sh, text="Stop", command=self._pb_price_stop)
        pf = tipped(sh, ttk.Button, "For every rare here that isn't ticked Done: a craft estimate from the planner "
                                    "(about a minute each) and one search on the trade site for the same base with "
                                    "every stat at your floors. It only reads the trade site, one search at a time.",
                    text="Price this stage", style="Accent.TButton", command=self._pb_price_stage)
        pf.pack(side="right")
        self.pb_price_btn = pf.w
        self.pb_stop_btn.pack(side="right", padx=(0, 6))
        self.pb_stop_btn.pack_forget()
        self.pb_price_lbl = tk.Label(self.pb_save, text="", bg=FIELD, fg=MUTED, font=("Segoe UI", 9), anchor="w",
                                     justify="left", wraplength=grown(760))
        self.pb_price_lbl.grid(row=1, column=0, sticky="w", pady=(2, 0))
        self.pb_save_body = tk.Frame(self.pb_save, bg=FIELD)
        self.pb_save_body.grid(row=2, column=0, sticky="ew", pady=(6, 0))
        self.pb_save.grid_remove()

    def _pb_thread(self, fn):
        threading.Thread(target=fn, daemon=True).start()

    def _pb_paste(self):
        def load(code):
            if not self._pb_load(code, quiet=True):
                self.pb_note.config(text="That isn't a Path of Building code. " + PB_HELP, fg=RED)
        self._pb_read_clip(load)

    def _pb_extra(self):
        try:
            return [e for e in json.loads(self.vars["pb_extra"].get() or "[]") if e.get("code")]
        except Exception:
            return []

    def _pb_load(self, code, quiet=False, keep_extra=False):
        if not keep_extra:
            self.vars["pb_extra"].set("[]")
            self.vars["pb_file"].set("")
        try:
            b = PC.PobBuild(code)
        except Exception as e:
            if not quiet:
                self.pb_note.config(text=f"That isn't a Path of Building code ({type(e).__name__}).", fg=RED)
            return False
        if not b.stages:
            if not quiet:
                self.pb_note.config(text="That build has no items.", fg=RED)
            return False
        self._pb_from = {}                               # stage title -> index in pb_extra (added stages)
        for j, e in enumerate(self._pb_extra()):         # stages added from more codes
            try:
                for t in b.add(PC.PobBuild(e["code"]), e.get("title", "")):
                    self._pb_from[t] = j
            except Exception:
                pass
        self.pb, self.pb_sel, self._pb_cache, self._pb_code = b, None, {}, code
        if self.vars["build_code"].get() != code:
            self.vars["build_code"].set(code)
            if getattr(self, "bd_text", None) is not None:          # the Build page shows the same build
                self._bd_load(code, quiet=True)
        if self.vars["pb_stage"].get() not in [s.title for s in b.stages]:
            self.vars["pb_stage"].set(b.stages[b.active].title)
        self._save_config(quiet=True)
        n = sum(len(s.items) for s in b.stages)
        self.pb_head.config(text=f"{b.cls or 'Character'}  ·  level {b.level}")
        self.pb_note.config(text=f"{len(b.stages)} stage{'s' if len(b.stages) != 1 else ''}, {n} items. Click an "
                                 "item to plan a craft like it.", fg=MUTED)
        self._pb_show()
        return True

    def _pb_restore(self):
        if self.pb is not None:
            return
        path = self.vars["pb_file"].get()
        if path:
            self._pb_load_path(path, quiet=True, keep_extra=True)
            return
        code = self.vars["build_code"].get()
        if code:
            self._pb_load(code, quiet=True, keep_extra=True)

    def _pb_ask_file(self):
        from tkinter import filedialog
        start = os.path.join(os.path.expanduser("~"), "Downloads")
        return filedialog.askopenfilename(
            parent=self, title="Pick a build file (Mobalytics .zip or the game's .build)",
            initialdir=start if os.path.isdir(start) else os.path.expanduser("~"),
            filetypes=[("Build files", "*.zip *.build"), ("All files", "*.*")])

    def _pb_load_file(self):
        """Load build file: Mobalytics' Download Build File (.zip) or a .build from the game's Build Planner."""
        path = self._pb_ask_file()
        if path:
            self._pb_load_path(path)

    def _pb_load_path(self, path, quiet=False, keep_extra=False):
        try:
            b = PC.load_build_file(path)
        except Exception as e:
            if not quiet:
                self.pb_note.config(text=f"Couldn't read {os.path.basename(path)} ({type(e).__name__}). Pick the .zip "
                                         "from Mobalytics' Download Build File, or a .build file.", fg=RED)
            return False
        if not b.stages:
            if not quiet:
                self.pb_note.config(text="That build file has no gear in it.", fg=RED)
            return False
        if not keep_extra:
            self.vars["pb_extra"].set("[]")
        self._pb_from = {}
        for j, e in enumerate(self._pb_extra()):
            try:
                for t in b.add(PC.PobBuild(e["code"]), e.get("title", "")):
                    self._pb_from[t] = j
            except Exception:
                pass
        self.pb, self.pb_sel, self._pb_cache, self._pb_code = b, None, {}, None
        self.vars["pb_file"].set(path)
        if self.vars["pb_stage"].get() not in [s.title for s in b.stages]:
            self.vars["pb_stage"].set(b.stages[0].title)
        self._save_config(quiet=True)
        n = sum(len(s.items) for s in b.stages)
        self.pb_head.config(text=b.cls)
        self.pb_note.config(text=f"From {os.path.basename(path)}: {len(b.stages)} stage{'s' if len(b.stages) != 1 else ''}"
                                 f", {n} items. Click an item to plan a craft like it.", fg=MUTED)
        self._pb_show()
        return True

    def _pb_reload(self):
        """Load the build again from where it came from (its file or its code), keeping the added stages."""
        if self.vars["pb_file"].get():
            self._pb_load_path(self.vars["pb_file"].get(), quiet=True, keep_extra=True)
        elif self._pb_code:
            self._pb_load(self._pb_code, quiet=True, keep_extra=True)

    def _pb_read_clip(self, then):
        """The clipboard's PoB code (a pobb.in link is read first, in the background), handed to then(code)."""
        text = (self._clip_get() or "").strip()
        if not text:
            self.pb_note.config(text="The clipboard is empty: copy the build's code or pobb.in link first.", fg=RED)
            return
        url, why = PC.build_link(text)
        if why:
            self.pb_note.config(text=why, fg=RED)
            return
        if not url:
            then(text)
            return
        self.pb_note.config(text="Reading the build from pobb.in...", fg=MUTED)

        def work():
            try:
                code = PC.fetch_code(url, APP_VERSION)
                self.after(0, lambda: then(code))
            except Exception as e:
                msg = f"Couldn't read that link ({type(e).__name__}). Paste the build's code instead."
                self.after(0, lambda: self.pb_note.config(text=msg, fg=RED))
        self._pb_thread(work)

    def _pb_add(self):
        """Another stage from another code: read it, then ask its name (the row under the buttons)."""
        if not self.pb:
            self._pb_paste()
            return
        self._pb_read_clip(self._pb_add_code)

    def _pb_add_code(self, code):
        try:
            other = PC.PobBuild(code)
        except Exception:
            other = None
        if not other or not other.stages:
            self.pb_note.config(text="That isn't a Path of Building code with items. " + PB_HELP, fg=RED)
            return
        used = {s.title for s in self.pb.stages}
        own = other.stages[0].title if len(other.stages) == 1 else ""
        if own and own != "Default" and own not in used:
            suggest = own
        elif other.level and f"Level {other.level}" not in used:
            suggest = f"Level {other.level}"
        else:
            suggest = f"Stage {len(self.pb.stages) + 1}"
        self.pb_pending = code
        self.pb_name.set(suggest)
        self.pb_name_row.grid(row=6, column=0, columnspan=2, sticky="w", pady=(10, 0))
        self.pb_note.config(text=f"Read: {other.cls or 'a build'}, level {other.level}, {len(other.stages)} "
                                 f"stage{'s' if len(other.stages) != 1 else ''}. Name it, then Add stage.", fg=MUTED)

    def _pb_add_confirm(self):
        code, self.pb_pending = self.pb_pending, None
        self.pb_name_row.grid_remove()
        if not code or not self.pb:
            return
        title = (self.pb_name.get() or "").strip()
        added = self.pb.add(PC.PobBuild(code), title)
        extra = self._pb_extra()
        extra.append({"title": title, "code": code})
        self.vars["pb_extra"].set(json.dumps(extra))
        self._pb_from = dict(getattr(self, "_pb_from", {}), **{t: len(extra) - 1 for t in added})
        if added:
            self.vars["pb_stage"].set(added[0])
        self.pb_sel, self._pb_cache = None, {}
        self._save_config(quiet=True)
        self.pb_note.config(text=f"Added {', '.join(added)}.", fg=GREEN)
        self._pb_show()

    def _pb_add_cancel(self):
        self.pb_pending = None
        self.pb_name_row.grid_remove()
        self.pb_note.config(text="", fg=MUTED)

    def _pb_added_titles(self):
        """{stage title: index in pb_extra} for the stages added from more codes."""
        return getattr(self, "_pb_from", {}) if self.pb else {}

    def _pb_remove_stage(self):
        """Remove an added stage (with the other stages that came from the same code)."""
        j = self._pb_added_titles().get(self.vars["pb_stage"].get())
        if j is None:
            self.pb_note.config(text="Only stages you added can be removed: the build's own come with its code.",
                                fg=ORANGE)
            return
        extra = self._pb_extra()
        del extra[j]
        self.vars["pb_extra"].set(json.dumps(extra))
        self.vars["pb_stage"].set("")
        self._pb_reload()
        self.pb_note.config(text="Stage removed.", fg=MUTED)

    def _pb_forget(self):
        self.pb, self.pb_sel, self._pb_cache, self._pb_code = None, None, {}, None
        self.vars["build_code"].set("")
        self.vars["pb_extra"].set("[]")
        self.vars["pb_file"].set("")
        self.vars["pb_stage"].set("")
        if getattr(self, "bd_text", None) is not None:
            self._bd_clear()
        self._save_config(quiet=True)
        self.pb_head.config(text="")
        self.pb_note.config(text="Build forgotten.", fg=MUTED)
        self._pb_show()

    def _pb_stage(self, title):
        self.vars["pb_stage"].set(title)
        self.pb_sel = None
        self._save_config(quiet=True)
        self._pb_show()

    def _pb_info(self, item):
        """(item class, matches, leftover lines) of a build item; cached. A socketed rune that adds mods to the
        base's pool ("Can roll Marksman modifiers") counts; essence lines (PoB marks them crafted) become the
        essence's stat."""
        key = id(item)
        if key not in self._pb_cache:
            cls = next((c for c, bases in self.pool.data.items() if item.base in bases), None)
            if cls is None and item.rarity in ("magic", "normal"):     # "Exceptional Ornate Plate", "Seething ..."
                hits = [(len(n), c, n) for c, bases in self.pool.data.items() for n in bases if n in item.base]
                if hits:
                    _n, cls, item.base = max(hits)
            ms, left, rune, ess = [], [], "", []
            if cls and item.rarity in ("rare", "magic"):
                slots = self.pool.slots(cls, item.base) if item.rarity == "rare" else (1, 1)
                rune = next((r for r in item.runes if r in self.pool.rune_pools.get(cls, {})), "")
                one = self.pool.with_rune(cls, item.base, rune) if rune else self.pool.data[cls][item.base]
                ms, left = PC.match_item(item, one, self.extra.names, self.extra.desecrated_pool(cls, item.base),
                                           slots)
                flags = dict(item.mods)
                for text in list(left):
                    if "crafted" not in flags.get(text, ()):
                        continue
                    fam = next((f for f in self.affixes.families_from_text(cls, text, essence=True) if f.essence),
                               None)
                    if fam is not None:
                        ess.append((fam, text))
                        left.remove(text)
            self._pb_cache[key] = (cls, ms, left, rune, ess)
        return self._pb_cache[key]

    def _pb_show(self):
        for w in list(self.pb_tabs.winfo_children()) + list(self.pb_box.winfo_children()):
            w.destroy()
        self.pb_tiles = []
        if not self.pb:
            self.pb_save.grid_remove()
            return
        cur = self.pb.stage(self.vars["pb_stage"].get())
        for s in self.pb.stages:
            on = s is cur
            t = tk.Label(self.pb_tabs, text=f"{s.title}  {len(s.items)}", bg=FIELD if on else CARD,
                         fg=ACCENT if on else MUTED, font=("Segoe UI Semibold" if on else "Segoe UI", 10),
                         padx=14, pady=5, cursor="hand2", highlightthickness=1, highlightbackground=BORDER)
            t.pack(side="left", padx=(0, 4))
            t.bind("<Button-1>", lambda e, title=s.title: self._pb_stage(title))
        for i, item in enumerate(cur.items):
            self.pb_tiles.append(self._pb_tile(i, item))
        self._pb_show_saveup(cur)
        if cur.title in self._pb_added_titles():
            self.pb_remove_btn.pack(side="left", pady=(2, 0))
        else:
            self.pb_remove_btn.pack_forget()

    def _pb_tile(self, i, item):
        cls, ms, left, rune, ess = self._pb_info(item)
        sel = i == self.pb_sel
        bg = self.PB_TILE_SEL if sel else self.PB_TILE
        t = tk.Frame(self.pb_box, bg=bg, highlightthickness=1, highlightbackground=ACCENT if sel else BORDER,
                     padx=11, pady=9, cursor="hand2")
        t.grid(row=i // 4, column=i % 4, sticky="nsew", padx=(0 if i % 4 == 0 else 5, 0), pady=(0, 8))
        top = tk.Frame(t, bg=bg)
        top.pack(fill="x")
        slot = item.label + (" · unique" if item.rarity == "unique" else "")
        tk.Label(top, text=slot.upper(), bg=bg, fg=MUTED, font=("Segoe UI", 8)).pack(side="left")
        if sel:
            tk.Label(top, text="● Planning below", bg=bg, fg=ACCENT, font=("Segoe UI", 8)).pack(side="right")
        tk.Label(t, text=item.name, bg=bg, fg=self.PB_RARITY.get(item.rarity, TEXT), font=("Segoe UI Semibold", 11),
                 anchor="w").pack(fill="x", pady=(2, 0))
        if item.rarity == "unique":
            sub, note, col = item.base, "Unique: bought, not crafted.", MUTED
        elif not cls:
            sub, note, col = item.base, "This item type can't be planned yet.", MUTED
        elif not ms:
            sub, note, col = item.base, "No stats the planner knows.", MUTED
        else:
            lvl, _why = PC.auto_ilvl(ms, {}, self.pool.level(cls, item.base))
            sub = f"{item.base}  ·  ilvl {lvl}"
            npre = sum(1 for m in ms if m.side == "prefix")
            n, nsuf = len(ms) + len(ess), len(ms) - npre
            sides = [f"{npre} prefix{'es' if npre != 1 else ''}" if npre else "",
                     f"{nsuf} suffix{'es' if nsuf != 1 else ''}" if nsuf else "", f"{len(ess)} essence" if ess else ""]
            note = f"{n} stat{'s' if n != 1 else ''}  ·  " + ", ".join(x for x in sides if x)
            if left:
                note += f"  ·  {len(left)} line{'s' if len(left) != 1 else ''} not plannable"
            col = MUTED
        tk.Label(t, text=sub, bg=bg, fg=MUTED, font=("Segoe UI", 9), anchor="w").pack(fill="x")
        if getattr(item, "levels", None):                  # from a build file: when the guide has you wear it
            tk.Label(t, text=f"Worn from character level {item.levels[0]}", bg=bg, fg=MUTED, font=("Segoe UI", 9),
                     anchor="w").pack(fill="x")
        tk.Label(t, text=note, bg=bg, fg=col, font=("Segoe UI", 9), anchor="w", justify="left",
                 wraplength=grown(220)).pack(fill="x", pady=(8, 0))
        done = self._pb_key(item) in self._pb_done_keys()
        if item.rarity == "rare" and cls and ms:
            if done:
                tk.Label(t, text="Done: left out of the stage total.", bg=bg, fg=GREEN, font=("Segoe UI", 9),
                         anchor="w").pack(fill="x", pady=(6, 0))
            else:
                for text_, fg_ in self._pb_price_lines(item):
                    tk.Label(t, text=text_, bg=bg, fg=fg_, font=("Segoe UI", 9), anchor="w", justify="left",
                             wraplength=grown(220)).pack(fill="x", pady=(6, 0) if text_ else 0)
            warn = self._pb_warnings(item)
            if warn:
                wl = tk.Label(t, text=f"⚠ {len(warn)} note{'s' if len(warn) != 1 else ''} (hover)", bg=bg, fg=ORANGE,
                              font=("Segoe UI", 9), anchor="w")
                wl.pack(fill="x", pady=(4, 0))
                Tooltip(wl, "\n\n".join(warn))
        for w in [t, top] + list(t.winfo_children()) + list(top.winfo_children()):
            w.bind("<Button-1>", lambda e, n=i: self._pb_pick(n))
        if item.rarity == "rare" and cls and ms:
            dl = tk.Label(top, text=("☑ Done" if done else "☐ Done"), bg=bg, fg=GREEN if done else MUTED,
                          font=("Segoe UI", 8), cursor="hand2")
            dl.pack(side="right", padx=(0, 8))
            dl.bind("<Button-1>", lambda e, it=item: (self._pb_toggle_done(it), "break")[1])
            Tooltip(dl, "Tick it when you have this item: it's left out of the stage's save-up total.")
        return t

    def _pb_price_lines(self, item):
        """[(text, colour)] for a tile: craft and buy estimates and which is cheaper, or 'not priced yet'."""
        p = self._pb_price_of(item)
        if not p:
            return [("Craft or buy: not priced yet.", MUTED)]
        out = []
        if PC.craft_known(p):
            bad = f" · bad run {self._g_money(p['bad'])}" if p.get("bad") is not None else " · bad run: very swingy"
            out.append((f"Craft {self._g_money(p['craft'])}{bad}", TEXT))
        elif p.get("craft") is not None:
            out.append((f"Craft {self._g_money(p['craft'])} + unknown ({', '.join(p['unknown'][:2])} has no price)",
                        ORANGE))
        else:
            out.append((f"Craft: unknown ({p.get('why_craft') or 'not worked out'})", ORANGE))
        if PC.buy_known(p):
            out.append((f"Buy {self._g_money(p['buy'])} · {p['sellers']} sellers", TEXT))
        elif p.get("buy") is not None:
            out.append((f"Buy: unknown, only {p['sellers']} seller{'s' if p['sellers'] != 1 else ''} "
                        f"({self._g_money(p['buy'])} isn't a market price)", ORANGE))
        else:
            out.append((f"Buy: unknown ({p.get('why_buy') or 'not checked'})", ORANGE))
        up = p.get("up")
        if up and up.get("cost") is not None:
            if PC.upgrade_known(p) and not up["cost"] and not up["uses"]:
                out.append((f"The one from {up['stage']} has it all: keep it", TEXT))
            elif PC.upgrade_known(p):
                bad = f" · bad run {self._g_money(up['bad'])}" if up.get("bad") is not None else " · bad run: very swingy"
                out.append((f"Upgrade the one from {up['stage']}: {self._g_money(up['cost'])} more{bad}. It has to be item level "
                            f"{up['ilvl']}+", TEXT))
            else:
                why = f"price {up['stage']} first, then this again" if any(x.startswith("another ") for x in up["unknown"]) else \
                    ", ".join(up["unknown"][:2]) + " has no price"
                out.append((f"Upgrade the one from {up['stage']}: unknown ({why})", ORANGE))
        how, _c = PC.item_choice(p)
        if how == "upgrade":
            out.append(("Cheapest: upgrade" if up["cost"] or up["uses"] else "Cheapest: keep it", GREEN))
        elif how and PC.buy_known(p) and p.get("craft") is not None:
            out.append(("Cheaper to buy" if how == "buy" else "Cheaper to craft", GREEN))
        elif how and PC.upgrade_known(p):
            out.append(("Cheapest: start over" if how == "craft" else "Cheaper to buy", GREEN))
        return out

    def _pb_money2(self, div):
        """'≈ 12.4 div (≈ 4,100 ex)': a total in Divine and Exalted Orbs at today's rate."""
        try:
            cpd = AX.number(self.vars["chaos_per_div"].get())
            epc = AX.number(self.vars["ex_per_chaos"].get())
        except Exception:
            cpd = epc = 0
        if div < 1 and cpd and epc:
            return f"≈ {div * cpd * epc:,.0f} ex"
        d = f"≈ {div:,.1f} div" if div < 100 else f"≈ {div:,.0f} div"
        return d + (f" (≈ {div * cpd * epc:,.0f} ex)" if cpd and epc else "")

    def _pb_saveup_data(self, stage=None):
        st = stage or self.pb.stage(self.vars["pb_stage"].get())
        done = self._pb_done_keys()
        rows = []
        for it in st.items:
            if it.rarity != "rare" or self._pb_targets(it) is None:
                continue
            rows.append((it.label + (f" ({it.name})" if it.name else ""), self._pb_price_of(it),
                         self._pb_key(it) in done))
        return PC.save_up(rows), rows

    @staticmethod
    def _pb_alone(rows):
        """The save-up total for a player who starts at this stage and has nothing to craft on."""
        return PC.save_up([(label, {k: v for k, v in (p or {}).items() if k != "up"} or None, d) for label, p, d in rows])

    def _pb_show_saveup(self, st):
        for w in self.pb_save_body.winfo_children():
            w.destroy()
        t, rows = self._pb_saveup_data(st)
        if not rows:
            self.pb_save.grid_remove()
            return
        self.pb_save.grid()
        self.pb_save_title.config(text=f"SAVE UP FOR {st.title.upper()}")
        body, r = self.pb_save_body, 0
        body.columnconfigure(1, weight=1)

        def row(label, text, fg=TEXT):
            nonlocal r
            tk.Label(body, text=label, bg=FIELD, fg=MUTED, font=("Segoe UI", 9), anchor="nw").grid(
                row=r, column=0, sticky="nw", padx=(0, 14), pady=1)
            tk.Label(body, text=text, bg=FIELD, fg=fg, font=("Segoe UI", 9), anchor="w", justify="left",
                     wraplength=grown(640)).grid(row=r, column=1, sticky="w", pady=1)
            r += 1
        priced = [x for x in rows if x[1] and not x[2]]
        if not priced:
            row("Total", "unknown: click Price this stage. Nothing is counted as free.", MUTED)
        else:
            unk = len(t["unknown"])
            row("Cheapest mix", self._pb_money2(t["mix"]) + (f" + {unk} item{'s' if unk != 1 else ''} unknown"
                                                             if unk else ""), ACCENT)
            if t["swingy"]:
                row("Bad run", "very swingy: " + ", ".join(t["swingy"]) + " can't be bounded (some runs cost far "
                                                                          "more than the average)", ORANGE)
            else:
                row("Bad run", self._pb_money2(t["mix_bad"]) + "  (if every craft goes badly: each one alone costs "
                                                              "less 9 times in 10)")
            ca, cu = t["craft_all"]
            ba, bu = t["buy_all"]
            row("Craft all", self._pb_money2(ca) + (f" + {len(cu)} unknown" if cu else ""))
            row("Buy all", self._pb_money2(ba) + (f" + {len(bu)} unknown" if bu else ""))
            cur = sorted(t["currencies"].items(), key=lambda x: -x[1])
            parts = [f"≈ {c:,.0f} {n}" if c >= 10 else f"≈ {c:,.1f} {n}" for n, c in cur[:6]]
            if len(cur) > 6:
                parts.append(f"and {len(cur) - 6} more kinds")
            if t["upgrades"]:
                row("Upgrades", ", ".join(f"{label} from {stage}" for label, stage in t["upgrades"]) + ": only the extra work is counted, from an "
                                "item with some unwanted mods on it. The item itself is in that stage's total.")
                alone = self._pb_alone(rows)
                unk = len(alone["unknown"])
                row("Starting here", self._pb_money2(alone["mix"]) + (f" + {unk} item{'s' if unk != 1 else ''} unknown" if unk else "") +
                    ", without the items of the earlier stages.")
            if t["buy_in_mix"]:
                parts.append(f"{self._pb_money2(t['buy_in_mix'])} for the items cheaper to buy")
            row("Collect", " · ".join(parts) if parts else "nothing to craft")
        if t["unknown"]:
            why = []
            for label, p, d in rows:
                if label in t["unknown"]:
                    why.append(f"{label}: " + ("not priced yet" if not p else
                                               "too few sellers and no craft price" if p.get("buy") is not None
                                               else "no price either way"))
            row("Unknown", "; ".join(why) + ". Not counted, and never counted as free.", ORANGE)
        if t["done"]:
            row("Done", ", ".join(t["done"]) + ": left out.", GREEN)

    def _pb_pick(self, i):
        """Fill the planner with build item i of the shown stage: its base, its stats (each at least as good as
        the build's, the tier floor), and the lowest item level that can roll them all."""
        if not self.pb:
            return
        items = self.pb.stage(self.vars["pb_stage"].get()).items
        if not 0 <= i < len(items):
            return
        item = items[i]
        cls, ms, left, rune, ess = self._pb_info(item)
        if item.rarity == "unique" or not cls or not ms:
            why = ("a unique: it's bought, not crafted" if item.rarity == "unique" else
                   "an item type the planner doesn't know" if not cls else "no stats the planner knows")
            self.pb_note.config(text=f"{item.name} is {why}.", fg=ORANGE)
            return
        plan = self._pb_targets(item)
        if plan is None:
            self.pb_note.config(text=f"{item.name}: no stats the planner knows.", fg=ORANGE)
            return
        lvl, why, targets = plan["ilvl"], plan["why"], plan["targets"]
        self.vars["g_ilvl"].set(lvl)
        self.vars["g_class"].set(cls)
        self.vars["g_base"].set(item.base)
        self.vars["g_rune"].set(rune)
        self.vars["g_targets"].set(json.dumps(targets))
        self.vars["g_any_need"].set(1)
        self._save_config(quiet=True)
        self.g_routes = None
        self.pb_sel = i
        self._g_show_goal()
        self._g_show_routes()
        self._pb_show()
        msg = (f"Loaded {item.name} ({self.vars['pb_stage'].get()}): {len(targets)} stats, each at least as good as "
               f"the build's. Item level {lvl}" + (f": the {plan['later']} can be crafted on it." if plan["later"] else f": {why.lines[0] if why.lines else why.family} needs it." if why
                                                     else f": the lowest {item.base} drops at."))
        if left:
            msg += f" Not planned: {', '.join(left[:3])}{'...' if len(left) > 3 else ''}."
        up = self._pb_upgrades().get(id(item))
        if up:
            msg += (f" You can craft on the one from {up[0]} instead of starting over: copy it in the game and choose \"My item\" under "
                    "Start from.")
        warn = self._pb_warnings(item)
        if warn:
            msg += " " + " ".join(warn)
        self.g_status.config(text=msg + " Then Find routes.", fg=ORANGE if warn else GREEN)

    def _g_changed(self):
        self.g_routes = None
        self._g_show_goal()
        self._g_show_routes()

    def _g_show_goal(self):
        if not hasattr(self, "g_goal_box"):
            return
        for w in self.g_goal_box.winfo_children():
            w.destroy()
        cls, base, pool, ilvl = self._g_pool()
        grp = self.pool.group(cls, base) if pool else ""
        self.g_item_lbl.config(text=f"{cls or 'No item type yet'}" + (f"  ·  {base}" if base else ""))
        rune = self.vars["g_rune"].get()
        self.g_item_sub.config(text=(f"{grp}  ·  " if grp and grp != "Standard" else "") +
                               (f"{rune} in it  ·  " if rune else "") + f"item level {ilvl}+")
        chosen = self.guide_chosen()
        self._g_show_box()
        if not chosen:
            tk.Label(self.g_goal_box, text="No stats yet: click \"Choose stats...\" and pick up to 10.\n"
                                           "Must have = every one of them. Any of = the item needs some of them.",
                     bg=CARD, fg=MUTED, font=("Segoe UI", 9), justify="left").grid(row=0, column=0, columnspan=3,
                                                                                 sticky="w")
            return
        r = 0
        raw = self._g_rows()
        need = self._num("g_any_need", 1, 10)
        for gname in GUIDE_GROUPS:
            rows = [(f, d) for f, d, g in chosen if g == gname]
            if not rows:
                continue
            title = "MUST HAVE" if gname == "Must have" else f"ANY {min(need, len(rows))} OF THESE"
            tk.Label(self.g_goal_box, text=title, bg=CARD, fg=MUTED, font=("Segoe UI Semibold", 8)).grid(
                row=r, column=0, columnspan=3, sticky="w", pady=(6 if r else 0, 2))
            r += 1
            for fam, depth in rows:
                affix_tag(self.g_goal_box, fam.affix).grid(row=r, column=0, sticky="w")
                tk.Label(self.g_goal_box, text=fam.label(), bg=CARD, fg=TEXT, font=("Segoe UI", 9), anchor="w").grid(
                    row=r, column=1, sticky="w", padx=(4, 10))
                tag = ("Well of Souls" if fam.desecrated else "Bloodmark" if fam.bloodforged else "Essence"
                       if fam.essence and len(fam.tier_names()) == 1 else GUIDE_DEPTHS.get(depth, "T1 or T2"))
                idx = next((i for i, x in enumerate(raw) if x.get("family") == fam.family and
                            (x.get("affix") or "").lower() == fam.affix.lower()), None)
                opts = ([] if tag in ("Well of Souls", "Essence", "Bloodmark") or idx is None else
                        self._g_floor_options(cls, base, fam.affix, fam.family))
                if opts:
                    # "T# or better": a floor only, each with that tier's lowest roll; picking one re-picks the
                    # item level and clears the routes
                    k = self._g_row_floor(raw[idx]) or len(opts)
                    var = tk.StringVar(value=opts[min(k, len(opts)) - 1][1])
                    cb = ttk.Combobox(self.g_goal_box, textvariable=var, values=[o[1] for o in opts],
                                      state="readonly", width=max(len(o[1]) for o in opts))
                    cb.grid(row=r, column=2, sticky="e", pady=1)
                    cb.bind("<<ComboboxSelected>>", lambda _e, i=idx, v=var, o=opts:
                            self._g_set_floor(i, next(f for f, lb in o if lb == v.get())))
                    Tooltip(cb, "The worst tier you'd accept. Better tiers always count. The number is that "
                                "tier's lowest roll (an estimate from the game's data).")
                else:
                    tk.Label(self.g_goal_box, text=tag, bg=FIELD,
                             fg=BLUE if tag in ("Well of Souls", "Essence", "Bloodmark") else TEXT,
                             font=("Segoe UI", 9), padx=8, pady=1).grid(row=r, column=2, sticky="e", pady=1)
                r += 1

    # ---- the stats box: the game's hover box for the planned item
    BOX_BG, BOX_EDGE, BOX_W = "#0b0b0d", "#5a4a2e", 300
    BOX_COL = {"mod": "#8888ff", "implicit": "#8888ff", "essence": "#5ec8ff", "rune": "#5ec8ff",
               "enchant": "#b4b4ff", "fractured": "#a29162", "desecrated": "#b89ee0", "bloodmark": "#d0605e",
               "corrupted": "#d20000"}
    BOX_TAG = {"essence": "ESSENCE", "rune": "RUNE", "fractured": "FRACTURED", "desecrated": "DESECRATED",
               "bloodmark": "BLOODMARK"}

    def _g_box_data(self):
        """poe2_pobcraft.stats_box for the planner's item, or None before an item type and base are picked."""
        cls, base = self.vars["g_class"].get(), self.vars["g_base"].get()
        if not cls or not base:
            return None
        if "base_stats" not in self.__dict__:
            self.base_stats = PC.load_base_stats()
        item = self._pb_current_item()
        view = self.vars["g_box_view"].get()
        if view not in PC.VIEWS or (view == "build" and item is None):
            view = "low"
        ilvl = self._num("g_ilvl", 1, 100)
        rows = []
        for r in self._g_rows():
            try:
                fam = self.affixes.family(cls, r["affix"], r["family"], essence=True)
            except Exception:
                fam = None
            if fam is None:
                continue
            special = fam.essence or fam.desecrated or fam.bloodforged
            f = None if special else self._g_fam(cls, base, r.get("affix"), r.get("family"))
            if f is not None:
                rows.append(("tier", f, self._g_row_floor(r) or len(f.tiers)))
                continue
            names = [t for t in fam.tier_names() if fam.text(t)]
            if not names:
                continue
            d = max(1, min(int(r.get("depth", len(names)) or 1), len(names)))
            kind = "essence" if fam.essence else "desecrated" if fam.desecrated else "bloodmark"
            rows.append(("text", fam.text(names[d - 1]), kind, fam.text(names[0])))
        title = item.name if item is not None else "Your rare"
        return PC.stats_box(base, cls, self.base_stats, rows, ilvl, view, self.extra.names, item=item,
                            title=title)

    def _g_box_view(self, view):
        self.vars["g_box_view"].set(view)
        self._save_config(quiet=True)
        self._g_show_box()

    def _g_show_box(self):
        if not hasattr(self, "g_box"):
            return
        for w in list(self.g_box.winfo_children()) + list(self.g_box_tabs.winfo_children()):
            w.destroy()
        data = self._g_box_data()
        bg = self.BOX_BG
        if not data:
            self.g_box.config(height=120)
            self.g_box.pack_propagate(False)
            tk.Label(self.g_box, text="Pick an item type and stats:\nthe item fills in here.", bg=bg, fg=MUTED,
                     font=("Segoe UI", 9), justify="center").place(relx=0.5, rely=0.5, anchor="center")
            self.g_box_note.config(text="")
            return
        self.g_box.pack_propagate(True)
        views = [v for v in PC.VIEWS if v != "build" or self._pb_current_item() is not None]
        for v in views:
            on = v == data["view"]
            t = tk.Label(self.g_box_tabs, text=PC.VIEW_LABEL[v], bg=FIELD if on else CARD,
                         fg=ACCENT if on else MUTED, font=("Segoe UI Semibold" if on else "Segoe UI", 8),
                         padx=6, pady=2, cursor="hand2", highlightthickness=1, highlightbackground=BORDER)
            t.pack(side="left", padx=(0, 3))
            t.bind("<Button-1>", lambda e, v=v: self._g_box_view(v))
        inner = tk.Frame(self.g_box, bg=bg, padx=12, pady=10, width=self.BOX_W)
        inner.pack(fill="both")
        gold, wrap = "#e9d58a", self.BOX_W - 30
        tk.Frame(inner, bg=bg, width=self.BOX_W - 26, height=0).pack()      # keeps the box one width

        def line(text, fg="#c8c8c8", font=("Segoe UI", 9), tag=None, center=True):
            row = tk.Frame(inner, bg=bg)
            row.pack(fill="x")
            lb = tk.Label(row, text=text, bg=bg, fg=fg, font=font, wraplength=wrap - (70 if tag else 0),
                          justify="center" if center and not tag else "left")
            lb.pack(side="top" if center and not tag else "left", anchor="center" if center and not tag else "w")
            if tag:
                tk.Label(row, text=tag, bg=bg, fg=fg, font=("Segoe UI Semibold", 7)).pack(side="right")

        def sep():
            tk.Frame(inner, bg="#3a3226", height=1).pack(fill="x", pady=5)

        line(data["title"], gold, ("Segoe UI Semibold", 11))
        line(data["base"], gold, ("Segoe UI Semibold", 10))
        sep()
        line(self.BOX_CLASS.get(data["cls"], data["cls"].rstrip("s")), "#7f7f7f")
        for label, value, changed in data["props"]:
            row = tk.Frame(inner, bg=bg)
            row.pack()
            tk.Label(row, text=f"{label}: ", bg=bg, fg="#7f7f7f", font=("Segoe UI", 9)).pack(side="left")
            tk.Label(row, text=value, bg=bg, fg="#8888ff" if changed else "#e6e6e6",
                     font=("Segoe UI", 9)).pack(side="left")
        sep()
        if data["req"]:
            line(data["req"], "#7f7f7f")
        line(f"Item Level: {data['ilvl']}", "#7f7f7f")
        if data["implicits"]:
            sep()
            for text, kind in data["implicits"]:
                line(text, self.BOX_COL.get(kind, "#8888ff"))
        if data["mods"]:
            sep()
            for text, kind in data["mods"]:
                line(text, self.BOX_COL.get(kind, "#8888ff"), tag=self.BOX_TAG.get(kind))
        elif data["view"] != "build":
            sep()
            line("No stats chosen yet.", MUTED)
        notes = []
        if data["view"] == "range":
            notes.append("Ranges: your worst accepted tier's lowest roll to the best roll this item level allows.")
        elif data["view"] == "low":
            notes.append("Lowest rolls: what you get at worst with the tiers you picked.")
        elif data["view"] == "best":
            notes.append("Best rolls: the top roll this item level allows.")
        else:
            notes.append("The build's item as the guide shows it.")
        if data["quality_note"]:
            notes.append(data["quality_note"])
        elif data["view"] != "build":
            notes.append("Every number here is an estimate from the game's data.")
        self.g_box_note.config(text=" ".join(notes))

    BOX_CLASS = {"Body Armours": "Body Armour", "Gloves": "Gloves", "Boots": "Boots", "Foci": "Focus",
                 "Staves": "Staff", "Quivers": "Quiver", "Crossbows": "Crossbow", "Warstaves": "Quarterstaff",
                 "Quarterstaves": "Quarterstaff"}

    def _g_paste_item(self):
        """An item (or stat lines) from the clipboard becomes the goal."""
        text = self._clip_get()
        if not text.strip():
            self.g_status.config(text="The clipboard is empty: copy an item or stat lines first.", fg=RED)
            return
        info = AX.analyze_item(text, self.affixes, self.pool, self.extra) if "Item Class:" in text else None
        cls = (info or {}).get("item_class") or self.vars["g_class"].get()
        if cls not in self.pool.data or cls not in self.affixes.classes:
            self.g_status.config(text="Copy a whole item (Ctrl+Alt+C), or choose an item type first and then paste "
                                      "its stat lines.", fg=RED)
            return
        rows, skipped, seen = [], 0, set()
        if info and info.get("mods"):
            for r in info["mods"]:
                kind = r.get("kind")
                fam = None
                if kind in ("Prefix", "Suffix") and r.get("family") and "desecrated" not in (r.get("flags") or "").lower():
                    try:
                        fam = self.affixes.family(cls, kind, r["family"], essence=True)
                    except Exception:
                        fam = None
                if fam is None and kind in ("Prefix", "Suffix") and "desecrated" not in (r.get("flags") or "").lower():
                    # the affix name wasn't known (an item from someone's post, another patch...): match its text
                    alts = [f for f in self.affixes.families_from_text(cls, "\n".join(r.get("lines") or []),
                                                                        essence=True) if f.affix == kind]
                    fam = alts[0] if alts else None
                    if fam is not None and not r.get("tier"):
                        gt = r.get("game_tier")
                        try:
                            r = dict(r, tier=int(gt)) if gt else r
                        except (TypeError, ValueError):
                            pass
                if fam is None:
                    skipped += 1
                    continue
                if (fam.affix, fam.family) in seen:
                    continue
                seen.add((fam.affix, fam.family))
                t = r.get("tier") or 99
                rows.append((fam, t if t <= 3 else 99, "Must have"))
        else:
            for fam in self.affixes.families_from_text(cls, text, essence=True):
                if (fam.affix, fam.family) not in seen:
                    seen.add((fam.affix, fam.family))
                    rows.append((fam, 2, "Must have"))
        if not rows:
            self.g_status.config(text=f"No {cls} stats found in what you copied.", fg=RED)
            return
        rows = rows[:10]
        base = (info or {}).get("base") or ""
        if base not in self.pool.data.get(cls, {}):
            base = self.vars["g_base"].get() if self.vars["g_class"].get() == cls else ""
        if base not in self.pool.data.get(cls, {}):
            base = self.pool.best_variant(cls, [AX.Target(f, ("T1", "T2")) for f, _d, _g in rows]) or ""
        if info and info.get("ilvl"):
            self.vars["g_ilvl"].set(int(info["ilvl"]))
        rune = (info or {}).get("rune") or (self.vars["g_rune"].get() if self.vars["g_class"].get() == cls else "")
        self.guide_set(cls, rows, base, rune, 1)
        name = (info or {}).get("name") or (info or {}).get("base") or "the clipboard"
        msg = (f"Loaded {len(rows)} stat{'s' if len(rows) != 1 else ''} from {name}: each at least as good as on "
               f"that item. Change Must have / Any of with Choose stats..., then Find routes.")
        if skipped:
            msg += f" {skipped} mod{'s' if skipped != 1 else ''} left out (desecrated or unknown)."
        self.g_status.config(text=msg, fg=GREEN)

    def _g_read_item(self):
        text = self._clip_get()
        info = AX.analyze_item(text, self.affixes, self.pool, self.extra) if text else None
        if not info or not info.get("item_class"):
            self.g_start_lbl.config(text="No item on the clipboard. Copy it in the game (Ctrl+Alt+C), then "
                                         "click again.", fg=RED)
            return
        self.vars["g_item_text"].set(text)
        self.vars["g_start"].set("item")
        if info["item_class"] != self.vars["g_class"].get():
            self.g_start_lbl.config(text=f"That's {info['item_class']}: choose stats for that item type.", fg=ORANGE)
        else:
            n = len(info.get("mods", []))
            self.g_start_lbl.config(text=f"{info.get('name') or info.get('base')}: {info.get('rarity')}, "
                                         f"{n} mod{'s' if n != 1 else ''}.", fg=GREEN)
        self._save_config(quiet=True)
        self._g_changed()

    def _g_start_item(self, pool):
        text = self.vars["g_item_text"].get()
        info = AX.analyze_item(text, self.affixes, self.pool, self.extra) if text else None
        if not info or info.get("item_class") != self.vars["g_class"].get():
            return None
        return GD.item_from_analysis(info, pool)

    def _g_load_prices(self):
        self.g_status.config(text="Fetching prices from poe.ninja...", fg=MUTED)
        league = (self.vars["league"].get() or "").strip()

        def work():
            try:
                leagues = AX.fetch_leagues()
                lg = AX.pick_league(league, leagues, self.vars["league_manual"].get())
                prices = AX.fetch_prices(lg)
                c, d, e = prices.get("chaos orb"), prices.get("divine orb"), prices.get("exalted orb")
                if not (c and d and e):
                    raise ValueError("Chaos, Divine or Exalted price missing.")

                def done():
                    self._prices_in(lg, prices)
                    self.g_status.config(text=f"Prices from poe.ninja ({lg}), {time.strftime('%H:%M')}.", fg=GREEN)
                self.after(0, done)
            except Exception as err:
                self.after(0, lambda err=err: self.g_status.config(text=f"Couldn't reach poe.ninja: {err}", fg=RED))
        threading.Thread(target=work, daemon=True).start()

    def _g_find(self):
        cls, base, pool, ilvl = self._g_pool()
        if not pool:
            self.g_status.config(text="Choose an item type and stats first.", fg=RED)
            return
        goal = self._g_goal(pool)
        if not goal.wants:
            self.g_status.config(text="Choose the stats you want first.", fg=RED)
            return
        own = self._g_start_item(pool) if self.vars["g_start"].get() == "item" else None
        slots = (own or {}).get("slots") or pool.slots    # your own jewel can hold one more (Potent Liquid Contempt)
        for side, cap in slots.items():
            n_must = sum(1 for nd, ws in goal.groups if nd == len(ws) for w in ws if w.side == side)
            n = goal.need_count([], side)                 # with "Any of" stats that don't all fit on the other side
            if n > cap:
                self.g_status.config(text=(f"More than {cap} must-have {side}es" if n_must > cap else
                                           f"Your stats need {n} {side}es") + f": a rare {base} holds {cap}.", fg=RED)
                return
        total, room = sum(nd for nd, _ws in goal.groups), sum(slots.values())
        if total > room:
            self.g_status.config(text=f"Your stats need {total} mods: a rare {base} holds {room}.", fg=RED)
            return
        why = GD.essence_only_problem(goal, pool, cls, self._g_essences())
        if why:
            self.g_status.config(text=why, fg=RED)
            return
        pr_ = self._g_prices()
        if pr_ and not any(k in pr_ for k in ("sovereign iron", "eternal gold", "undying hide")) and \
                not getattr(self, "_g_price_refresh", False):
            self._g_price_refresh = True          # prices saved before the Forgemarks list was fetched: refresh once
            pr_ = {}
        if not pr_:
            self.g_status.config(text="Loading prices first...", fg=MUTED)
            self._g_load_prices()
            self.after(4000, self._g_find_retry)
            return
        start = None
        if self.vars["g_start"].get() == "item":
            start = self._g_start_item(pool)
            if start is None:
                self.g_status.config(text="Read your item from the clipboard first (it has to be the same item "
                                          "type as your stats).", fg=RED)
                return
        all_omens = bool(self.vars["g_all_omens"].get())
        omen_prices = [p for k, p in self._g_prices().items() if k.startswith("omen")]
        med_omen = sorted(omen_prices)[len(omen_prices) // 2] if omen_prices else None

        def price(name):
            p = self._g_price(name)
            if p is None and all_omens and name.startswith("Omen"):
                return med_omen
            return p

        def allowed(name):
            return price(name) is not None

        try:
            bpx = AX.number(self.vars["g_base_price"].get() or 0)
        except Exception:
            bpx = 0.0
        # a price the trade lookup filled in (not one you typed) is looked up again: prices move, and the base or
        # item level may have changed
        try:
            auto = float(self.vars["g_base_auto"].get() or -1)
        except ValueError:
            auto = -1.0
        if bpx > 0 and bpx == auto:
            bpx = 0.0
        look_base = bpx <= 0 and start is None
        base_div = self._g_ex_to_div(bpx)
        hard0 = GD.Policy(goal, pool, {"rtier": "Perfect"}, None, cls).hard
        look_part = start is None and not self.vars["g_part"].get() and hard0 is not None
        part = None
        if start is None and self.vars["g_part"].get():
            try:
                ppx = AX.number(self.vars["g_part_price"].get() or 0)
            except Exception:
                ppx = 0.0
            hard = GD.Policy(goal, pool, {"rtier": "Perfect"}, None, cls).hard
            if hard and ppx > 0:
                ids = [i for i in hard.ids if i in pool.by_id]
                m = pool.by_id.get(sorted(ids, key=lambda i: -pool.by_id[i][1][2])[0]) if ids else None
                if m:
                    part = ({"rarity": "magic", "mods": [tuple(m[1]) + (m[0],)], "locked": set(),
                             "corrupted": False}, self._g_ex_to_div(ppx), hard.label)
        ess = getattr(self, "_g_ess", None)
        if ess is None:
            ess = self._g_essences()
        planned = self._pb_planned()
        plan_sig, later = (self._pb_sig(planned[1]), planned[1]["later"]) if planned else (None, "")
        self.g_find_btn.state(["disabled"])
        self.g_status.config(text="Working out routes...", fg=MUTED)
        self._g_seq = getattr(self, "_g_seq", 0) + 1
        seq = self._g_seq

        def prog(i, n):
            self.after(0, lambda: seq == self._g_seq and self.g_status.config(
                text=f"Trying routes... {int(100 * i / max(1, n))}%", fg=MUTED))

        def work():
            nonlocal base_div, part
            low_priority_thread()     # the search uses a whole CPU core: let the game and the PC go first
            notes, base_unknown = [], False
            if look_base or look_part:
                self.after(0, lambda: seq == self._g_seq and self.g_status.config(
                    text="Checking base prices on the trade site...", fg=MUTED))
                # a base below the level that the later item needs could never become it: then only this level counts
                bx, px, note = self._g_trade_bases(cls, base, ilvl, pool, hard0 if look_part else None,
                                                   want_base=look_base, need=None if later else GD.needed_ilvl(goal, pool),
                                                   goal=None if later else goal)
                if later:
                    notes.append(f"Item level {ilvl} or higher: the {later} is crafted on it.")
                if note:
                    notes.append(note)
                base_unknown = look_base and bx is None
                if look_base and bx is not None:
                    base_div = self._g_ex_to_div(bx)
                    self.after(0, lambda: (self.vars["g_base_price"].set(f"{round(bx, 1):g}"),
                                           self.vars["g_base_auto"].set(f"{round(bx, 1):g}")))
                if px is not None and hard0 is not None:
                    ids = [i for i in hard0.ids if i in pool.by_id]
                    m = pool.by_id.get(sorted(ids, key=lambda i: -pool.by_id[i][1][2])[0]) if ids else None
                    if m:
                        part = ({"rarity": "magic", "mods": [tuple(m[1]) + (m[0],)], "locked": set(),
                                 "corrupted": False, "desmods": set()}, self._g_ex_to_div(px), hard0.label)
            try:
                R = GD.best_routes(goal, pool, cls, price=price, base_price=base_div, essences=ess, start=start,
                                   allowed=allowed, progress=prog)
                self.after(0, lambda: seq == self._g_seq and self.g_status.config(
                    text="Trying essence plans...", fg=MUTED))
                # an essence plan far dearer than the best route is never shown: stop trying it early
                cap = 12 * R["cheapest"].mean_cost() if R.get("cheapest") else None
                R["essence"] = GD.essence_routes(goal, pool, cls, price=price, base_price=base_div, essences=ess,
                                                 allowed=allowed, start=start, budget=cap,
                                                 tiers_from=[r.policy.o for r in (R.get("all") or [])[:4]])
                if part:
                    self.after(0, lambda: seq == self._g_seq and self.g_status.config(
                        text="Trying a part-done magic base...", fg=MUTED))
                    # the best routes again, from a magic base that already has the hardest stat (not a new search)
                    R["part"] = GD.recheck(R, goal, pool, cls, price=price, base_price=part[1], essences=ess,
                                           start=part[0], start_repeat=True, allowed=allowed)
                    R["part_label"] = part[2]
                alt = getattr(self, "_g_alt_base", None) if look_base else None
                if alt:
                    self.after(0, lambda: seq == self._g_seq and self.g_status.config(
                        text=f"Trying item level {alt[0]} bases...", fg=MUTED))
                    pool_lo = GD.Pool({k: list(pool.base[k]) for k in ("prefix", "suffix")}, alt[0],
                                      {k: list(pool.des[k]) for k in ("prefix", "suffix")}, pool.texts,
                                      slots=tuple(pool.slots.values()))
                    lo = GD.recheck(R, goal, pool_lo, cls, price=price, base_price=self._g_ex_to_div(alt[1]),
                                    essences=ess, allowed=allowed)
                    if lo:
                        R["lowil"], R["lowil_info"] = lo, alt
                R["goal"], R["pool"], R["cls"], R["base"], R["ilvl"], R["own"], R["plan"] = goal, pool, cls, base, ilvl, start is not None, plan_sig
                R["notes"], R["base_unknown"] = notes, base_unknown
                self.after(0, lambda: self._g_found(seq, R))
            except Exception as e:
                self.after(0, lambda e=e: self._g_failed(seq, e))
        threading.Thread(target=work, daemon=True).start()

    def _g_trade_bases(self, cls, base, ilvl, pool, hard, want_base=True, need=None, goal=None):
        """Live trade prices in Exalted Orbs: (white base, magic base that already has `hard`, note). Reads the
        trade site only (nothing is clicked). A part that fails stays None and the note says why.
        need: a lower item level that still rolls every accepted tier; its bases are checked too and the cheaper
        price wins (high item level whites can cost a hundred times more)."""
        def num(k):
            try:
                return AX.number(self.vars[k].get())
            except Exception:
                return 0.0
        cpd, epc = num("chaos_per_div"), num("ex_per_chaos")
        orb_prices = self._g_prices()
        league = (self.vars["league"].get() or "").strip() or "Standard"
        to_ex = lambda ps: [c * epc for c in (TR.to_chaos(p, cpd, epc, orb_prices) for p in ps) if c is not None]
        bx = px = None
        note = ""
        self._g_alt_base = None       # (item level, white price ex, [(stat, x rarer)]): cheaper lower-level bases
        if not epc:                    # without the rate every price would come out as 0 ex: free. Unknown instead.
            return None, None, "No Exalted per Chaos rate yet (Load prices): base prices are unknown."
        try:
            client = getattr(self, "_g_trade", None) or TR.TradeClient(APP_VERSION)
            self._g_trade = client
            low = need if need and need < ilvl else None
            if want_base:
                _n, ps = client.prices(TR.base_query(base, ilvl), league)
                s_ = TR.price_summary(to_ex(ps))
                bx = s_["low"] if s_ else None
                few = s_["n"] if s_ and s_["n"] < TR.MIN_SELLERS else None
                if low:
                    _n, ps = client.prices(TR.base_query(base, low), league)
                    s2 = TR.price_summary(to_ex(ps))
                    if s2 and (bx is None or s2["low"] < bx):
                        note = (f"Item level {low}+ is enough for these stats: white {base} there cost "
                                f"{s2['low']:.1f} ex" + (f" (item level {ilvl}+: {bx:.1f} ex)." if bx is not None
                                                          else f" (none listed at item level {ilvl}+)."))
                        bx = s2["low"]
                        few = s2["n"] if s2["n"] < TR.MIN_SELLERS else None
                if bx is None:
                    note = f"No white {base} (item level {low or ilvl}+) listed: its price is unknown."
                elif few:
                    note = (note + " " if note else "") + (f"White {base}: only {self._sellers(few)}, so its "
                                                            "price is rough (not a market price yet).")
                # lower still: every stat keeps a tier, but the top tiers can't roll (the odds change)
                lo2 = GD.lowest_ilvl(goal, pool) if goal is not None else None
                if bx is not None and lo2 and lo2 < (low or ilvl):
                    _n, ps = client.prices(TR.base_query(base, lo2), league)
                    s3 = TR.price_summary(to_ex(ps))
                    if s3 and s3["n"] >= TR.MIN_SELLERS and s3["low"] < bx / 2:
                        hit = GD.ilvl_odds(goal, pool, lo2)
                        if hit and all(r != float("inf") for _lb, r in hit):
                            self._g_alt_base = (lo2, s3["low"], hit)
            if hard is not None:
                ids = [i for i in hard.ids if i in pool.by_id]
                mid = sorted(ids, key=lambda i: pool.by_id[i][1][2])[0] if ids else None
                text = (self.extra.names.get(mid) or ["", ""])[1] if mid else ""
                if text:
                    local = cls in TR.LOCAL_CLASSES or any(
                        r["Category"] == "Weapons" for f in self.affixes.classes.get(cls, {}).values()
                        for r in f.tiers.get("T1", [])[:1])
                    index = TR.StatIndex(TR.load_stats(os.path.join(DATA_DIR, "trade_stats.json")))
                    q, used, _sk = TR.finished_query(cls, base, ilvl, [TR.tier_line(text)], 1, index, local)
                    if used:
                        q["query"]["filters"]["type_filters"]["filters"]["rarity"] = {"option": "magic"}
                        # the rest of the stats still need the item level for their tiers
                        q["query"]["filters"]["misc_filters"] = {"filters": {"ilvl": {"min": low or ilvl}}}
                        _n, ps = client.prices(q, league)
                        s_ = TR.price_summary(to_ex(ps))
                        if s_:
                            px = s_["low"]
                            if s_["n"] < TR.MIN_SELLERS:
                                note = (note + " " if note else "") + (
                                    f"Magic {base} with {'; '.join(TR.tier_line(text))}: only "
                                    f"{self._sellers(s_['n'])}, so its "
                                    "price is rough (not a market price yet).")
        except TR.RateLimited as e:
            note = f"Trade site busy ({e}): base prices not checked."
        except Exception as e:
            note = f"Couldn't check base prices on the trade site ({type(e).__name__}: {str(e)[:60]})."
        return bx, px, note

    def _g_essences(self):
        """The essence data (read once)."""
        if getattr(self, "_g_ess", None) is None:
            self._g_ess = GD.load_essences(os.path.join(os.path.dirname(self.pool.path), GD.ESSENCE_FILE))
        return self._g_ess

    def _g_find_retry(self):
        if self._g_prices():
            self._g_find()
        else:
            self.g_status.config(text="No prices yet: click Load prices, then Find routes.", fg=ORANGE)

    def _g_failed(self, seq, e):
        if seq != getattr(self, "_g_seq", 0):
            return
        self.g_find_btn.state(["!disabled"])
        self.g_status.config(text=f"Couldn't work out routes: {e}", fg=RED)

    def _g_cost(self, res, cost=None):
        """A route's cost for its card. When something in it has no price the rest is the least it takes, never the whole
        cost: "At least 12.4 div". cost: another figure of the same route (a bad run)."""
        R = self.g_routes or {}
        text = self._g_money(res.mean_cost() if cost is None else cost)
        bought = any(R.get(k) is res for k in ("part", "lowil"))              # these start from a base with a price
        if res.cost_unknown - {GD.BASE} or R.get("base_unknown") and not bought:
            return "At least " + text.replace("≈ ", "", 1)
        return text

    def _g_unpriced_essence(self, R):
        """(stat, its essences) for a wanted stat that only essences give when none of them has a price, else None."""
        if R.get("goal") is None:
            return None
        for w in GD.essence_only(R["goal"], R["pool"]):
            names = [n for some in GD.essence_sources(R["goal"], R["pool"], R["cls"], self._g_essences(), w) for n in some]
            if names and all(self._g_price(n) is None for n in names):
                return w, names[:3]
        return None

    def _g_found(self, seq, R):
        if seq != getattr(self, "_g_seq", 0):
            return
        self.g_find_btn.state(["!disabled"])
        self.g_routes = R
        try:
            self._pb_store_planner(R)
        except Exception:
            pass                                   # the build tile's estimate is extra: never block the routes
        if not R.get("cheapest"):
            hard = R.get("hard") or []
            costless = self._g_unpriced_essence(R)
            if costless:
                w, names = costless
                tip = (f"No route: {w.label} only comes from {' or '.join(names)}, and that has no price yet, so the cost "
                       f"can't be worked out. Press Load prices again later.")
            elif hard:
                w, p = hard[0]
                tip = (f"No route finished: {w.label} at "
                       f"{'T1 only' if len(w.ids) == 1 else 'T1 to T' + str(len(w.ids))} is too rare "
                       f"({GD.one_in(p)} per Perfect Exalted Orb). Set it to 'T1 to T3' or 'Any tier', or pick "
                       f"fewer stats, and try again.")
            else:
                tip = ("No route found: these stats may not fit together on one item (two of them share a mod "
                       "group, or more stats than slots). Try fewer stats.")
            self.g_status.config(text=tip, fg=ORANGE)
        else:
            unk, used = set(), set()
            for k in ("cheapest", "safest", "simplest", "part", "lowil"):
                if R.get(k):
                    unk |= R[k].cost_unknown
                    used |= R[k].kinds()
            unk.discard(GD.BASE)
            msg = "Done. Pick a route to see its steps."
            pr, ch = R.get("part"), R.get("cheapest")
            if pr and ch:
                buy, roll = pr.mean_cost(), ch.mean_cost()
                msg += (f"  Buying a magic base with {R.get('part_label', 'the hardest stat')} and crafting from it: "
                        f"{self._g_cost(pr)}; rolling it yourself: {self._g_cost(ch)}. "
                        + ("Buying is cheaper (route D)." if buy < roll else "Which is cheaper depends on the missing price."
                           if self._g_cost(ch).startswith("At least") else "Rolling it yourself is cheaper."))
            lo = R.get("lowil")
            if lo and ch:
                lv, lpx, hit = R["lowil_info"]
                worse = ", ".join(f"{lb} {r:.1f}x rarer" for lb, r in hit)
                msg += (f"  Item level {lv}+ bases ({lpx:.1f} ex each; {worse} there): {self._g_money(lo.mean_cost())}"
                        f" vs {self._g_money(ch.mean_cost())} at item level {R['ilvl']}+. "
                        + ("Lower item level is cheaper (route L)." if lo.mean_cost() < ch.mean_cost()
                           else "The higher item level is still cheaper."))
            for n in R.get("notes") or []:
                msg += "  " + n
            if ch and R.get("goal") is not None:
                tip = GD.loosen_tip(R["goal"], R["pool"], ch.mean_cost())
                if tip:
                    msg += "  " + tip
            if unk:
                msg += "  No price for: " + ", ".join(sorted(unk)) + "."
            if unk or R.get("base_unknown"):
                msg += "  A cost with something in it that has no price is the least it takes."
            old = self._old_prices(used)
            self.g_status.config(text=msg + old, fg=ORANGE if unk or old or R.get("base_unknown") else GREEN)
            # a new search shows the cheapest route first
            self.vars["g_route"].set(self._g_best_key(R))
        self._g_show_routes()

    @staticmethod
    def _g_best_key(R):
        """The cheapest route that makes exactly the item you asked for (the essence card may accept a lower
        tier, so it isn't counted)."""
        keys = [k for k in ("cheapest", "part", "lowil") if R.get(k)]
        return min(keys, key=lambda k: R[k].mean_cost()) if keys else "cheapest"

    def _g_show_routes(self):
        if not hasattr(self, "g_cards"):
            return
        for w in self.g_cards.winfo_children():
            w.destroy()
        for w in self.g_steps.winfo_children():
            w.destroy()
        R = self.g_routes
        if not R or not R.get("cheapest"):
            tk.Label(self.g_cards, text="Choose stats, then Find routes. The three best ways to craft it show "
                                        "here.", bg=BG, fg=MUTED, font=("Segoe UI", 9)).grid(row=0, column=0,
                                                                                           columnspan=4, sticky="w")
            self.after(50, lambda: self._refit_page(self.g_cards))
            return
        same = R.get("same", {})
        best = self._g_best_key(R)
        a_title = ("A · Cheapest" if best == "cheapest" else "A · Cheapest from white bases") + \
            (" and safest" if same.get("safest") else "") + \
            (" and simplest" if same.get("simplest") and R["simplest"] is R["cheapest"] else "")
        cards = [("cheapest", a_title)]
        if not same.get("safest"):
            cards.append(("safest", "B · Safest" + (" and simplest" if same.get("simplest") and
                                                      R["simplest"] is R["safest"] else "")))
        if not same.get("simplest"):
            cards.append(("simplest", "C · Simplest"))
        if R.get("part"):
            cards.append(("part", "D · Part-done base" + (" · cheapest" if best == "part" else "")))
        if R.get("lowil"):
            cards.append(("lowil", f"L · Item level {R['lowil_info'][0]}+ bases" +
                          (" · cheapest" if best == "lowil" else "")))
        if R.get("essence"):
            cards.append(("essence", "E · With an essence"))
        picked = self.vars["g_route"].get()
        if picked not in [k for k, _t in cards]:
            picked = "cheapest"
            self.vars["g_route"].set(picked)
        buy_item = self._pb_current_item()
        buy_card = buy_item is not None and len(cards) < 5      # with 5+ routes it's a strip below, so titles fit
        ncol = max(3, len(cards) + (1 if buy_card else 0))
        for i in range(6):
            self.g_cards.columnconfigure(i, weight=1 if i < ncol else 0, uniform="gcard" if i < ncol else "")
        for i, (key, title) in enumerate(cards):
            res = R["essence"][0]["res"] if key == "essence" else R.get(key)
            if not res:
                continue
            on = key == picked
            card = tk.Frame(self.g_cards, bg=CARD, highlightthickness=2 if on else 1,
                            highlightbackground=ACCENT if on else BORDER, highlightcolor=ACCENT if on else BORDER)
            card.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 6, 0))
            inner = tk.Frame(card, bg=CARD, padx=14, pady=12)
            inner.pack(fill="both", expand=True)
            top = tk.Frame(inner, bg=CARD)
            top.pack(fill="x")
            if on:
                tk.Label(top, text="picked", bg=CARD, fg=ACCENT, font=("Segoe UI", 9)).pack(side="right", anchor="n")
            tl = tk.Label(top, text=title, bg=CARD, fg=TEXT, font=("Segoe UI Semibold", 11), justify="left",
                          anchor="w")
            tl.pack(side="left", fill="x", expand=True)
            self._fit_wrap(tl, pad=60 if on else 4)
            cost = tk.Label(inner, text=self._g_cost(res), bg=CARD, fg=ACCENT if on else TEXT, justify="left", anchor="w",
                            font=("Segoe UI Semibold", 18))
            cost.pack(fill="x", pady=(4, 6))
            self._fit_wrap(cost)
            grid = tk.Frame(inner, bg=CARD)
            grid.pack(fill="x")
            n_steps = len([s for s in res.steps if res.steps[s][0]]) + 2
            bases = res.per_item(GD.BASE)
            p90 = res.pct_cost()
            compact = ncol >= 5          # five cards side by side: short labels so the numbers fit
            facts = [("Bad run" if compact else "Bad run (9 in 10 cost less)",
                      self._g_cost(res, p90) if p90 != float("inf") else ("swingy" if compact else "very swingy")),
                     ("Bases" if compact else "Bases per finished item",
                      f"≈ {bases:,.1f}" if bases < 10 else f"≈ {bases:,.0f}"),
                     ("Steps", str(n_steps)), ("Currencies" if compact else "Kinds of currency", str(len(res.kinds())))]
            if key == "part":
                facts[1] = ("Part-done bases" if not compact else "Bases", f"≈ {bases:,.1f}")
            for j, (a_, b_) in enumerate(facts):
                tk.Label(grid, text=a_, bg=CARD, fg=MUTED, font=("Segoe UI", 9)).grid(row=j, column=0, sticky="w")
                tk.Label(grid, text=b_, bg=CARD, fg=TEXT, font=("Segoe UI", 9)).grid(row=j, column=1, sticky="e",
                                                                                     padx=(8, 0))
            grid.columnconfigure(1, weight=1)
            summ = GD.summary(res)
            if key == "part":
                summ = f"Start from a magic base with {R.get('part_label', 'the hardest stat')}. " + summ
            if key == "lowil":
                lv, lpx, hit = R["lowil_info"]
                summ = (f"Cheaper item level {lv}+ white bases; their top tiers can't roll, so "
                        + ", ".join(f"{lb} is {r:.1f}x rarer" for lb, r in hit) + ". " + summ)
            if key == "essence":
                summ = R["essence"][0]["note"] + " " + summ
                others = [f"{e['name']} {self._g_cost(e['res']).replace('At', 'at')}" for e in R["essence"][1:4]]
                if others:
                    summ += "\nOther essences: " + ", ".join(others) + "."
            lbl = tk.Label(inner, text=summ, bg=CARD, fg=MUTED, font=("Segoe UI", 9), justify="left", anchor="w",
                           wraplength=grown(220))
            lbl.pack(fill="x", pady=(8, 8))
            self._fit_wrap(lbl)
            ttk.Button(inner, text="Showing steps" if on else "Show steps",
                       style="Hero.TButton" if on else "TButton",
                       command=lambda k=key: (self.vars["g_route"].set(k), self._g_show_routes())).pack(fill="x")
        if buy_item is not None:
            self._g_buy_card(buy_item, len(cards), strip=not buy_card)
        self._g_show_steps(self._g_picked() or R["cheapest"])

    @staticmethod
    def _open_url(url):
        import webbrowser
        webbrowser.open(url)

    def _g_buy_info(self, item):
        """(big number, [(fact, value)], summary, cheaper than crafting?) for the Buy it instead card."""
        p = self._pb_price_of(item)
        R = self.g_routes or {}
        best = R.get(self._g_best_key(R)) if R.get("cheapest") else None
        craft = best.mean_cost() if best is not None else None
        if not p or (p.get("buy") is None and not p.get("why_buy")):
            return ("not checked", [], "One search on the trade site for this base with every stat at your floors. "
                                       "It only reads the site.", False)
        known = PC.buy_known(p)
        big = self._g_money(p["buy"]) if known else "unknown"
        facts = [("Sellers", str(p.get("sellers", 0))), ("Listed", str(p.get("listed") if p.get("listed")
                                                                          is not None else "?"))]
        try:
            facts.append(("Checked", time.strftime("%d %b %H:%M", time.localtime(int(p.get("t", 0))))))
        except Exception:
            pass
        if known:
            summ = (f"The average of the {min(5, p['sellers'])} cheapest sellers (one price each) for a "
                    f"{item.base} with every stat at your floors. Prices move: check before you buy.")
        elif p.get("buy") is not None:
            summ = (f"Only {p['sellers']} seller{'s' if p['sellers'] != 1 else ''} at {self._g_money(p['buy'])}: "
                    f"one seller isn't a market price, so it's unknown.")
        else:
            summ = f"Unknown: {p.get('why_buy') or 'not checked'}."
        return big, facts, summ, bool(known and craft is not None and p["buy"] < craft)

    def _g_buy_card(self, item, col, strip=False):
        big, facts, summ, cheaper = self._g_buy_info(item)
        card = tk.Frame(self.g_cards, bg=CARD, highlightthickness=1, highlightbackground=GREEN if cheaper else BORDER)
        p = self._pb_price_of(item) or {}
        if strip:
            card.grid(row=1, column=0, columnspan=6, sticky="ew", pady=(8, 0))
            inner = tk.Frame(card, bg=CARD, padx=14, pady=10)
            inner.pack(fill="x")
            inner.columnconfigure(2, weight=1)
            tk.Label(inner, text="Buy it instead" + (" · cheaper" if cheaper else ""), bg=CARD,
                     fg=GREEN if cheaper else TEXT, font=("Segoe UI Semibold", 11)).grid(row=0, column=0, sticky="w")
            tk.Label(inner, text=big, bg=CARD, fg=TEXT if big != "unknown" else ORANGE,
                     font=("Segoe UI Semibold", 14)).grid(row=0, column=1, sticky="w", padx=(14, 14))
            facts_t = "  ·  ".join(f"{a_} {b_}" for a_, b_ in facts)
            tk.Label(inner, text=summ + (f"  ({facts_t})" if facts_t else ""), bg=CARD, fg=MUTED,
                     font=("Segoe UI", 9), justify="left", anchor="w", wraplength=grown(470)).grid(row=0, column=2,
                                                                                             sticky="w")
            bf = tk.Frame(inner, bg=CARD)
            bf.grid(row=0, column=3, sticky="e", padx=(10, 0))
            if p.get("url"):
                ttk.Button(bf, text="Open the trade search", command=lambda u=p["url"]: self._open_url(u)).pack(
                    side="left")
            ttk.Button(bf, text="Check the trade site" if not p else "Check again",
                       command=lambda it=item: self._pb_price_stage(only=it)).pack(side="left", padx=(6, 0))
            return
        card.grid(row=0, column=col, sticky="nsew", padx=(6, 0))
        inner = tk.Frame(card, bg=CARD, padx=14, pady=12)
        inner.pack(fill="both", expand=True)
        tl = tk.Label(inner, text="Buy it instead" + (" · cheaper" if cheaper else ""), bg=CARD,
                      fg=GREEN if cheaper else TEXT, font=("Segoe UI Semibold", 11), anchor="w", justify="left")
        tl.pack(fill="x")
        tk.Label(inner, text=big, bg=CARD, fg=TEXT if big != "unknown" else ORANGE,
                 font=("Segoe UI Semibold", 18)).pack(anchor="w", pady=(4, 6))
        grid = tk.Frame(inner, bg=CARD)
        grid.pack(fill="x")
        for j, (a_, b_) in enumerate(facts):
            tk.Label(grid, text=a_, bg=CARD, fg=MUTED, font=("Segoe UI", 9)).grid(row=j, column=0, sticky="w")
            tk.Label(grid, text=b_, bg=CARD, fg=TEXT, font=("Segoe UI", 9)).grid(row=j, column=1, sticky="e",
                                                                                 padx=(8, 0))
        grid.columnconfigure(1, weight=1)
        lbl = tk.Label(inner, text=summ, bg=CARD, fg=MUTED, font=("Segoe UI", 9), justify="left", anchor="w",
                       wraplength=grown(220))
        lbl.pack(fill="x", pady=(8, 8))
        self._fit_wrap(lbl)
        if p.get("url"):
            ttk.Button(inner, text="Open the trade search", command=lambda u=p["url"]: self._open_url(u)).pack(
                fill="x")
        ttk.Button(inner, text="Check the trade site" if not p else "Check again",
                   command=lambda it=item: self._pb_price_stage(only=it)).pack(fill="x", pady=(4, 0))

    def _g_show_steps(self, res):
        R = self.g_routes
        box = self.g_steps
        box.columnconfigure(0, weight=1)
        self._g_part_view = res is R.get("part")
        steps = GD.guide(res, R["base"], R["ilvl"], start_label=R.get("part_label") if self._g_part_view else None)
        self.g_steps_list = steps
        left = tk.Frame(box, bg=BG)
        left.grid(row=0, column=0, sticky="new")
        left.columnconfigure(0, weight=1)
        hd = tk.Frame(left, bg=BG)
        hd.grid(row=0, column=0, sticky="ew", pady=(0, 6))
        tk.Label(hd, text="STEPS", bg=BG, fg=ACCENT, font=("Segoe UI Semibold", 9)).pack(side="left")
        ttk.Button(hd, text="Start live helper", style="Accent.TButton", command=self._g_helper).pack(side="right")
        colors = {"keep": GREEN, "miss": ORANGE, "note": MUTED, "option": BLUE, "how": TEXT}
        for i, st in enumerate(steps):
            fix = st["title"].startswith("After a miss")
            card = tk.Frame(left, bg=CARD, highlightthickness=1, highlightbackground=BORDER)
            card.grid(row=i + 1, column=0, sticky="ew", pady=3)
            card.columnconfigure(1, weight=1)
            num_bg = GREEN if st["id"] == "done" else FIELD
            tk.Label(card, text=str(st["n"]), bg=num_bg, fg=("#14161a" if st["id"] == "done" else
                                                               ORANGE if fix else ACCENT),
                     font=("Segoe UI Semibold", 10), width=3, pady=2).grid(row=0, column=0, rowspan=2, sticky="n",
                                                                          padx=(10, 10), pady=10)
            head = tk.Frame(card, bg=CARD)
            head.grid(row=0, column=1, sticky="ew", pady=(10, 2))
            t = tk.Label(head, text=st["title"], bg=CARD, fg=TEXT, font=("Segoe UI Semibold", 10), anchor="w",
                         justify="left", wraplength=grown(520))
            t.pack(anchor="w", fill="x")
            self._fit_wrap(t)
            lines = tk.Frame(card, bg=CARD)
            lines.grid(row=1, column=1, sticky="ew", pady=(0, 10))
            for kind, text in st["lines"]:
                ll = tk.Label(lines, text=text.strip(), bg=CARD, fg=colors.get(kind, MUTED), font=("Segoe UI", 9),
                              anchor="w", justify="left", wraplength=grown(520))
                ll.pack(anchor="w", fill="x", padx=(14 if text.startswith("   ") else 0, 0))
                self._fit_wrap(ll, pad=18 if text.startswith("   ") else 4)
            uses = [(n, v) for n, v in st["uses"].items() if v >= 0.05]
            ut = "\n".join(f"≈ {v:,.1f} {self._g_short(n)}" if v < 10 else f"≈ {v:,.0f} {self._g_short(n)}"
                           for n, v in uses)
            if uses:
                cost = sum((self._g_price(n) or 0) * v for n, v in uses if n != GD.BASE)
                if any(n == GD.BASE for n, _v in uses):
                    try:
                        bpx = AX.number(self.vars["g_base_price"].get() or 0)
                    except Exception:
                        bpx = 0.0
                    cost += self._g_ex_to_div(bpx) * dict(uses).get(GD.BASE, 0)
                if cost:
                    ut += f"\n{self._g_money(cost)}"
            tk.Label(card, text=ut, bg=CARD, fg=MUTED, font=("Segoe UI", 8), justify="right", anchor="ne").grid(
                row=0, column=2, rowspan=2, sticky="ne", padx=(8, 12), pady=10)
        # shopping list
        aside = tk.Frame(box, bg=BG)
        aside.grid(row=0, column=1, sticky="nw", padx=(14, 0))
        c, f = self._card(aside, "SHOPPING LIST")
        c.pack(fill="x")
        rows = [(n, v) for n, v in GD.shopping_list(res) if v >= 0.05]
        for j, (n, v) in enumerate(rows):
            col = SUFFIX_C if "Dextral" in n else PREFIX_C if "Sinistral" in n else TEXT
            tk.Label(f, text=self._g_short(n, long=True), bg=CARD, fg=col, font=("Segoe UI", 9), anchor="w").grid(
                row=j + 1, column=0, sticky="w")
            tk.Label(f, text=f"{v:,.1f}" if v < 10 else f"{v:,.0f}", bg=CARD, fg=TEXT, font=("Segoe UI", 9)).grid(
                row=j + 1, column=1, sticky="e", padx=(12, 0))
        n = len(rows) + 1
        tk.Frame(f, bg=BORDER, height=1).grid(row=n, column=0, columnspan=2, sticky="ew", pady=8)
        tk.Label(f, text="Average total", bg=CARD, fg=TEXT, font=("Segoe UI Semibold", 9)).grid(row=n + 1, column=0,
                                                                                            sticky="w")
        tk.Label(f, text=self._g_cost(res), bg=CARD, fg=ACCENT, font=("Segoe UI Semibold", 9)).grid(
            row=n + 1, column=1, sticky="e")
        p90 = res.pct_cost()
        tk.Label(f, text=(f"For a bad run (9 in 10 cost less) bring {self._g_cost(res, p90).replace('At', 'at')}."
                          if p90 != float("inf") else
                          "Very swingy: some tries take hundreds of bases. Bring spare currency."), bg=CARD,
                 fg=MUTED, font=("Segoe UI", 8), wraplength=grown(230), justify="left").grid(
            row=n + 2, column=0, columnspan=2, sticky="w", pady=(4, 0))
        c2, f2 = self._card(aside, "LIVE HELPER")
        c2.pack(fill="x", pady=(12, 0))
        tk.Label(f2, text="Press Ctrl+Alt+C on your item in the game. The helper shows the step you're on and what "
                          "to use next.", bg=CARD, fg=TEXT, font=("Segoe UI", 9), wraplength=grown(230),
                 justify="left").grid(row=1, column=0, sticky="w")
        tk.Label(f2, text="It only reads the clipboard: nothing is clicked.", bg=CARD, fg=MUTED,
                 font=("Segoe UI", 8), wraplength=grown(230), justify="left").grid(row=2, column=0, sticky="w", pady=(4, 8))
        ttk.Button(f2, text="Start live helper", style="Accent.TButton", command=self._g_helper).grid(
            row=3, column=0, sticky="w")
        self.after(50, lambda: self._refit_page(box))

    def _refit_page(self, widget):
        """Content added after a page was built doesn't resize its scroll area by itself: refit it."""
        w = widget
        for _ in range(40):
            if w is None or isinstance(w, ScrollFrame):
                break
            w = getattr(w, "master", None)
        if isinstance(w, ScrollFrame):
            try:
                w.update_idletasks()
                w._fit()
            except Exception:
                pass

    def _g_short(self, name, long=False):
        if name == GD.BASE:
            if getattr(self, "_g_part_view", False):
                return "part-done bases" if not long else "Part-done magic base"
            return "white bases" if not long else "White base"
        return name

    def _g_picked(self):
        R = self.g_routes
        if not R:
            return None
        if self.vars["g_route"].get() == "essence" and R.get("essence"):
            return R["essence"][0]["res"]
        return R.get(self.vars["g_route"].get()) or R.get("cheapest")

    def _luck_show(self, c):
        try:
            LuckCard(self, c)
        except Exception as e:
            self._log(f"Luck card: {e}", MUTED)

    def _luck_goal(self):
        """What the cost on the Chaos spam page is for."""
        return dict({k: str(self.vars[k].get()) for k in ("need", "est_variant", "item_class", "est_ilvl", "est_fractured",
                                                             "est_chaos_tier")},
                    stats=[t.describe() for t in self.targets])

    def _luck_after_chaos(self, used, label):
        """Chaos spam hit: the luck card, from the run's orbs and the tries behind the cost on the page. A My regex run's
        cost starts from that very item; the one for picked stats from any rare, so it says nothing about an item that
        already had some of them."""
        rx, now = self.__dict__.get("_run_rx"), self._luck_goal()
        goal = self.__dict__.get("_run_goal") or now
        same = all(goal[k] == v for k, v in now.items())                     # else the player picked other stats during the run
        res = rx.get("res") if rx else self.__dict__.get("_est_res") if same else goal["res"]
        if label != "MATCH FOUND" or self.vars["dry_run"].get() or not used:
            return
        had = 0 if rx else self.__dict__.get("_run_had", 0)
        mean = res["mean"] if res else None
        title = "  ·  ".join(x for x in ((rx["base"], rx["cls"]) if rx else
                                         (goal["est_variant"], goal["item_class"])) if x)
        sub = f"Average: {AX.about(mean, res['hits']):,} Chaos Orbs (estimate)" if mean else ""
        if had and mean:
            sub += f" from scratch. This item had {had} of your stats already."
        self._luck_show(LK.card(title, f"Hit in {used} Chaos Orb{'s' if used != 1 else ''}", sub,
                                None if had else LK.run_share(res, used)))

    def _helper_open(self):
        h = getattr(self, "g_helper", None)
        try:
            return bool(h is not None and h.winfo_exists())
        except Exception:
            return False

    def _g_helper(self):
        res = self._g_picked()
        if not res:
            return
        if self.g_helper and self.g_helper.winfo_exists():
            self.g_helper.set_route(res)
            self.g_helper.lift()
            return
        self.g_helper = GuideHelper(self, res)

    def _g_copy_code(self):
        rows = json.loads(self.vars["g_targets"].get() or "[]")
        if not rows:
            self.g_status.config(text="Choose stats first.", fg=RED)
            return
        payload = {"cls": self.vars["g_class"].get(), "base": self.vars["g_base"].get(),
                   "rune": self.vars["g_rune"].get(), "ilvl": self._num("g_ilvl", 1, 100),
                   "need": self._num("g_any_need", 1, 10), "targets": rows}
        code = TL.make_code("guide", payload)
        self._clip_put(code)
        self.g_status.config(text="Share code copied: paste it on Discord or Reddit.", fg=GREEN)

    def _g_paste_code(self):
        try:
            kind, payload = TL.read_code(self._clip_get())
        except Exception:
            kind, payload = None, None
        if kind != "guide" or not isinstance(payload, dict):
            self.g_status.config(text="No Craft planner share code on the clipboard.", fg=RED)
            return
        self.vars["g_class"].set(payload.get("cls", ""))
        self.vars["g_base"].set(payload.get("base", ""))
        self.vars["g_rune"].set(payload.get("rune", ""))
        try:
            self.vars["g_ilvl"].set(int(payload.get("ilvl", 82)))
            self.vars["g_any_need"].set(int(payload.get("need", 1)))
        except Exception:
            pass
        self.vars["g_targets"].set(json.dumps(payload.get("targets", [])))
        self._save_config(quiet=True)
        self._g_changed()
        self.g_status.config(text="Share code loaded. Click Find routes.", fg=GREEN)

    def _build_pl_tab(self):
        try:
            self.pl_steps = [s for s in json.loads(self.vars["pl_steps"].get() or "[]") if s.get("kind") in TL.STEP_KINDS]
            for st in self.pl_steps:
                if st.get("kind") == "Essence":
                    st["tier"] = "Perfect (on a rare)" if str(st.get("tier", "")).startswith("Perfect") else "Magic → rare"
        except Exception:
            self.pl_steps = []
        if not self.pl_steps:
            self.pl_steps = [dict(s) for s in self.PL_PRESETS["Transmute, Augment, Regal, Exalt to 6 mods"]]
        root = self._tab("Custom route")
        root.columnconfigure(0, weight=1)
        head = tk.Frame(root, bg=BG)
        head.grid(row=0, column=0, sticky="ew", pady=(0, 14))
        self._head(head, "Custom route", "Build your own route of orbs, essences and omens and see its odds and "
                                         "cost. The Craft planner builds one for you.")

        c1, f1 = self._card(root, "ITEM AND STATS")
        c1.grid(row=1, column=0, sticky="ew", pady=(0, 12))
        f1.columnconfigure(0, weight=1)
        self.pl_target_lbl = tk.Label(f1, text="", bg=CARD, fg=TEXT, font=("Segoe UI", 10), anchor="w", justify="left",
                                      wraplength=grown(760))
        self.pl_target_lbl.grid(row=1, column=0, sticky="w")
        b = ttk.Button(f1, text="Choose stats...", style="Accent.TButton", command=lambda: self.open_picker("chaos"))
        b.grid(row=1, column=1, sticky="ne", padx=(12, 0))
        Tooltip(b, "The same stats, base and item level as the Chaos spam tab.")
        fr = ttk.Frame(f1, style="Card.TFrame")
        fr.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(10, 0))
        ck = ttk.Checkbutton(fr, text="Item is fractured", variable=self.vars["pl_frac"], command=self._pl_frac_changed)
        ck.pack(side="left")
        Tooltip(ck, "A fractured mod can't be removed by Chaos, Annulment or essences, and blocks its mod group. "
                    "If it is one of your stats, that stat is already done.")
        self.pl_frac_box = ttk.Combobox(fr, state="readonly", width=60)
        self.pl_frac_box.pack(side="left", padx=(12, 0))
        self.pl_frac_box.bind("<<ComboboxSelected>>", lambda e: self._pl_frac_pick())
        self.pl_frac_tier_box = ttk.Combobox(fr, textvariable=self.vars["pl_frac_tier"], state="readonly", width=5)
        self.pl_frac_tier_box.pack(side="left", padx=(8, 0))
        self.pl_frac_tier_box.bind("<<ComboboxSelected>>", lambda e: self._save_config(quiet=True))
        Tooltip(self.pl_frac_tier_box, "The fractured mod's tier (T1 = the best this item level allows).")
        self.pl_start_box = ttk.Combobox(fr, textvariable=self.vars["pl_start"], state="readonly", width=30,
                                         values=list(self.PL_STARTS))
        self.pl_start_box.pack(side="left", padx=(8, 0))
        self.pl_start_box.bind("<<ComboboxSelected>>", lambda e: self._save_config(quiet=True))
        Tooltip(self.pl_start_box, "What the item looks like before step 1. Steps that can't be used on it "
                                   "(like Transmutation on a rare) are skipped.")
        self.pl_rune_row = ttk.Frame(f1, style="Card.TFrame")
        self.pl_rune_row.grid(row=3, column=0, columnspan=2, sticky="w", pady=(10, 0))
        ttk.Label(self.pl_rune_row, text="Rune in the item").pack(side="left")
        self.pl_rune_box = ttk.Combobox(self.pl_rune_row, state="readonly", width=34)
        self.pl_rune_box.pack(side="left", padx=(12, 0))
        self.pl_rune_box.bind("<<ComboboxSelected>>", lambda e: self._pl_rune_pick())
        InfoIcon(self.pl_rune_row, RUNE_TIP).pack(side="left", padx=(8, 0))

        c2, f2 = self._card(root, "ROUTE")
        c2.grid(row=2, column=0, sticky="ew", pady=(0, 12))
        f2.columnconfigure(0, weight=1)
        top = ttk.Frame(f2, style="Card.TFrame")
        top.grid(row=1, column=0, sticky="ew", pady=(0, 8))
        ttk.Label(top, text="Start from", style="Muted.TLabel").pack(side="left", padx=(0, 6))
        self.pl_preset = tk.StringVar(value="")
        cb = ttk.Combobox(top, textvariable=self.pl_preset, values=list(self.PL_PRESETS), state="readonly", width=40)
        cb.pack(side="left")
        cb.bind("<<ComboboxSelected>>", lambda e: self._pl_use_preset())
        ttk.Button(top, text="+ Add step", command=self._pl_add).pack(side="right")
        b = ttk.Button(top, text="Paste code", command=self._pl_paste_code)
        b.pack(side="right", padx=(0, 8))
        Tooltip(b, "Loads a route someone shared: their stats, base, item level and steps.")
        b = ttk.Button(top, text="Copy share code", command=self._pl_copy_code)
        b.pack(side="right", padx=(0, 8))
        Tooltip(b, "Copies this route (stats, base, item level, fractured start and steps) as one line of text.")
        self.pl_box = ttk.Frame(f2, style="Card.TFrame")
        self.pl_box.grid(row=3, column=0, sticky="ew")

        c3, f3 = self._card(root, "RESULT")
        c3.grid(row=3, column=0, sticky="ew", pady=(0, 12))
        f3.columnconfigure(0, weight=1)
        bar = ttk.Frame(f3, style="Card.TFrame")
        bar.grid(row=1, column=0, sticky="ew")
        ttk.Button(bar, text="Simulate", style="Accent.TButton", command=self.pl_simulate).pack(side="left")
        ttk.Label(bar, text="Tries", style="Muted.TLabel").pack(side="left", padx=(14, 6))
        ttk.Spinbox(bar, textvariable=self.vars["pl_trials"], from_=500, to=50000, increment=500, width=7).pack(
            side="left")
        ttk.Label(bar, text="Base price (Chaos)", style="Muted.TLabel").pack(side="left", padx=(14, 6))
        ttk.Entry(bar, textvariable=self.vars["pl_base_price"], width=7).pack(side="left")
        ttk.Label(bar, text="Sells for (Chaos)", style="Muted.TLabel").pack(side="left", padx=(14, 6))
        se = ttk.Entry(bar, textvariable=self.vars["pl_sell_price"], width=8)
        se.pack(side="left")
        Tooltip(se, "What the finished item sells for. The result then says whether crafting it pays, compared "
                    "with the average cost of one finished item (bases and materials of the failed tries included).")
        ttk.Button(bar, text="Get live prices", command=self._pl_fetch_prices).pack(side="right")
        mb = ttk.Button(bar, text="Check market", command=self._pl_market)
        mb.pack(side="right", padx=(0, 8))
        Tooltip(mb, "Asks the trade site what the plain base and the finished item (your stats at the lowest tier "
                    "you accept) cost now, fills in Base price and Sells for (average of the 5 cheapest), and "
                    "simulates again. Two searches, spaced out to respect the site's limits.")
        self.pl_market_lbl = tk.Label(f3, text="", bg=CARD, fg=MUTED, font=("Segoe UI", 9), anchor="w",
                                      justify="left", wraplength=grown(780))
        self.pl_market_lbl.grid(row=5, column=0, sticky="w", pady=(6, 0))
        self.pl_sum = tk.Label(f3, text="Press Simulate.", bg=CARD, fg=ACCENT, font=("Segoe UI Semibold", 11),
                               anchor="w", justify="left", wraplength=grown(780))
        self.pl_sum.grid(row=2, column=0, sticky="w", pady=(10, 6))
        self.pl_res = ttk.Frame(f3, style="Card.TFrame")
        self.pl_res.grid(row=3, column=0, sticky="ew")
        self.pl_note = tk.Label(f3, text="Odds use Craft of Exile's weight estimates where they exist; elsewhere "
                                         "every tier counts as equally likely (a best case).",
                                bg=CARD, fg=MUTED, font=("Segoe UI", 8), anchor="w", justify="left", wraplength=grown(780))
        self.pl_note.grid(row=4, column=0, sticky="w", pady=(8, 0))

        c4, f4 = self._card(root, "RUN IN GAME")
        c4.grid(row=5, column=0, sticky="ew", pady=(0, 12))
        f4.columnconfigure(0, weight=1)
        rl = ttk.Frame(f4, style="Card.TFrame")
        rl.grid(row=1, column=0, columnspan=2, sticky="w")
        ttk.Label(rl, text="Clicks through the route until your goal is on the item.", style="Muted.TLabel"
                  ).pack(side="left")
        InfoIcon(rl, "Each step runs only when it fits the item (a Transmutation only on a normal item, an Exalted "
                     "only with a free slot...). Desecrate and Forgemark steps pause the run so you can do them by "
                     "hand; press Resume when done. Omens must be in your inventory.").pack(side="left", padx=(6, 0))
        wh = ttk.Frame(f4, style="Card.TFrame")
        wh.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(10, 0))
        ttk.Label(wh, text="Item", style="Muted.TLabel").pack(side="left", padx=(0, 10))
        for key, text in (("single", "One item"),) + TA_MODES[1:]:
            ttk.Radiobutton(wh, text=text, value=key, variable=self.vars["pl_where"],
                            command=self._pl_where_changed).pack(side="left", padx=(0, 12))
        b = ttk.Checkbutton(wh, text="Stop at the first hit", variable=self.vars["pl_stop_hit"])
        b.pack(side="right")
        Tooltip(b, "Inventory and stash tabs: stop at the first finished item, or go on through every chosen cell "
                   "(hits turn green).")
        self.pl_pos_box = ttk.Frame(f4, style="Card.TFrame")
        self.pl_pos_box.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(10, 6))
        self.pl_grid_box = ttk.Frame(f4, style="Card.TFrame")
        self.pl_grid_box.grid(row=4, column=0, columnspan=2, sticky="ew")
        self.pl_corner_box = ttk.Frame(self.pl_grid_box, style="Card.TFrame")
        self.pl_corner_box.grid(row=0, column=0, sticky="nw", padx=(0, 16))
        gbox = ttk.Frame(self.pl_grid_box, style="Card.TFrame")
        gbox.grid(row=0, column=1, sticky="nw")
        self.pl_grid = CellGrid(self, gbox, self.pl_cells, lambda: self.vars["pl_where"].get())
        opt = ttk.Frame(f4, style="Card.TFrame")
        opt.grid(row=5, column=0, columnspan=2, sticky="ew", pady=(8, 8))
        ttk.Label(opt, text="Most uses in one run", style="Muted.TLabel").pack(side="left", padx=(0, 6))
        sp = ttk.Spinbox(opt, textvariable=self.vars["pl_max_total"], from_=1, to=5000, increment=10, width=7)
        sp.pack(side="left")
        Tooltip(sp, "The run stops after this many orbs and essences in total. Omens aren't counted.")
        b = ttk.Button(opt, text="Test positions", command=self.pl_test_positions)
        b.pack(side="right")
        Tooltip(b, "Moves the mouse over every position of this route. No clicks.")
        ctl = tk.Frame(f4, bg=CARD)
        ctl.grid(row=6, column=0, columnspan=2, sticky="ew")
        v = {}
        v["start_btn"] = ttk.Button(ctl, text=f"▶ Run route ({hk_show(HOTKEYS['start'])})", style="Start.TButton",
                                    command=lambda: self.start(from_hotkey=False, kind="pl"))
        v["start_btn"].pack(side="left", fill="x", expand=True, padx=(0, 5))
        Tooltip(v["start_btn"], "Starts after the countdown: click into the game window meanwhile. "
                                "Turn on Dry run in Settings first to watch it without any clicks.")
        v["pause_btn"] = ttk.Button(ctl, text=f"Pause ({hk_show(HOTKEYS['pause'])})", style="Pause.TButton",
                                    command=self.toggle_pause, state="disabled")
        v["pause_btn"].pack(side="left", fill="x", expand=True, padx=(0, 5))
        v["stop_btn"] = ttk.Button(ctl, text=f"■ Stop ({hk_show(HOTKEYS['stop'])})", style="Stop.TButton",
                                   command=self.stop, state="disabled")
        v["stop_btn"].pack(side="left", fill="x", expand=True)
        Tooltip(v["stop_btn"], f"Stops the run. {hk_show(HOTKEYS['stop'])} works from the game too, "
                               "and so does moving the mouse into a screen corner.")
        st = tk.Frame(root, bg=BG)
        st.grid(row=6, column=0, sticky="ew")
        st.columnconfigure(0, weight=1)
        v.update(self._status_card(st, 0, ("Uses", "Step", "Elapsed")))
        v.update(self._log_card(st, 1))
        self.views["pl"] = v
        if SAFE:                        # the planner only simulates: no run card, run status or run log
            c4.grid_remove()
            st.grid_remove()
        self._build_pl_best(root)
        self._pl_where_changed(first=True)
        self._pl_draw()
        self._pl_show_target()
        self._pl_frac_refresh()

    PL_STARTS = {"Magic: only the fractured mod": ("magic", 0),
                 "Rare: fractured + 3 random": ("rare", 3),
                 "Rare: fractured + 5 random (full)": ("rare", 5)}

    # ---------- socket-bound runes (extra mod pools) ----------
    def _rune_label(self, rune):
        kind = self.pool.runes.get(rune, {}).get("kind", "")
        return f"{rune}  ·  {kind}" if kind else rune

    def _rune_from_label(self, label):
        name = (label or "").split("  ·  ")[0].strip()
        return name if name in self.pool.runes else ""

    def _rune(self, cls):
        """The planned item's socket-bound rune, if it fits this item type ('' otherwise)."""
        r = self.vars["item_rune"].get() or ""
        return r if r in self.pool.runes_for(cls) else ""

    def _pl_base_pool(self):
        cls = self.vars["item_class"].get()
        rune = self._rune(cls)
        base = self.vars["est_variant"].get()
        if base not in self.pool.variants(cls):
            base = self.pool.best_variant(cls, self.targets, rune) if self.targets else ""
        return cls, base, self.pool.with_rune(cls, base, rune)

    def _pl_frac_options(self):
        """{label: (kind, family, tier count)} of the mods that can roll on the base at this item level."""
        cls, base, pool = self._pl_base_pool()
        out = {}
        if not pool:
            return out
        ilvl = self._num("est_ilvl", 1, 100)
        for kind in ("prefix", "suffix"):
            fams = {}
            for fam, mid, lvl, w, g in pool.get(kind, []):
                if lvl <= ilvl and w > 0:
                    fams.setdefault(fam, []).append((lvl, mid))
            rows = []
            for fam, lst in fams.items():
                mid = max(lst)[1]
                text = (self.extra.names.get(mid) or ["", fam])[1] or fam
                rows.append((AX._RANGE_RE.sub("#", text), fam, len(lst)))
            for text, fam, n in sorted(rows, key=lambda r: r[0].lower()):
                out[f"{kind.upper()}  ·  {text}"] = (kind, fam, n)
        return out

    def _pl_frac_changed(self):
        on = bool(self.vars["pl_frac"].get())
        for w in (self.pl_frac_box, self.pl_frac_tier_box, self.pl_start_box):
            w.config(state="readonly" if on else "disabled")
        self._save_config(quiet=True)

    def _pl_frac_refresh(self):
        if not hasattr(self, "pl_frac_box"):
            return
        self.pl_frac_opts = self._pl_frac_options()
        labels = list(self.pl_frac_opts)
        self.pl_frac_box.config(values=labels)
        cur = self.vars["pl_frac_mod"].get()
        lbl = next((l for l, v in self.pl_frac_opts.items() if f"{v[0]}|{v[1]}" == cur), "")
        self.pl_frac_box.set(lbl or "Choose the fractured mod")
        self._pl_frac_tiers()
        self._pl_frac_changed()

    def _pl_frac_tiers(self):
        v = self.pl_frac_opts.get(self.pl_frac_box.get())
        n = v[2] if v else 1
        self.pl_frac_tier_box.config(values=[f"T{i}" for i in range(1, n + 1)])
        try:
            t = int(str(self.vars["pl_frac_tier"].get()).lstrip("T"))
        except Exception:
            t = 1
        self.vars["pl_frac_tier"].set(f"T{min(max(1, t), n)}")

    def _pl_frac_pick(self):
        v = self.pl_frac_opts.get(self.pl_frac_box.get())
        if v:
            self.vars["pl_frac_mod"].set(f"{v[0]}|{v[1]}")
        self._pl_frac_tiers()
        self._save_config(quiet=True)

    def _pl_start(self):
        """The planner's start for Planner.run, or None for a normal base."""
        if not self.vars["pl_frac"].get():
            return None
        v = self.pl_frac_opts.get(self.pl_frac_box.get()) if hasattr(self, "pl_frac_opts") else None
        if not v:
            return None
        try:
            tier = int(str(self.vars["pl_frac_tier"].get()).lstrip("T"))
        except Exception:
            tier = 1
        rarity, extra = self.PL_STARTS.get(self.vars["pl_start"].get(), ("rare", 5))
        return {"frac": (v[0], v[1], tier), "rarity": rarity, "extra": extra}

    def _pl_show_target(self):
        if not hasattr(self, "pl_target_lbl"):
            return
        cls = self.vars["item_class"].get()
        self._pl_rune_refresh()
        if not self.targets:
            self.pl_target_lbl.config(text="No stats chosen yet: click \"Choose stats...\".")
            return
        need = self._num("need", 1, self.need_max())
        lines = [f"{self._class_base_text(cls, self.vars['est_variant'].get())}   ·   item level "
                 f"{self._num('est_ilvl', 1, 100)}   ·   goal: {need} of {len(self.targets)} stat(s)"]
        lines += [f"  {i + 1}.  {t.describe()}" for i, t in enumerate(self.targets)]
        self.pl_target_lbl.config(text="\n".join(lines))
        self._pl_draw()
        self._pl_frac_refresh()

    def _pl_rune_refresh(self):
        """The rune choice: only the runes this item type takes (hidden when none do)."""
        if not hasattr(self, "pl_rune_box"):
            return
        cls = self.vars["item_class"].get()
        runes = self.pool.runes_for(cls)
        self.pl_rune_box.config(values=[NO_RUNE] + [self._rune_label(r) for r in runes])
        r = self._rune(cls)
        self.pl_rune_box.set(self._rune_label(r) if r else NO_RUNE)
        (self.pl_rune_row.grid() if runes else self.pl_rune_row.grid_remove())

    def _pl_rune_pick(self):
        cls = self.vars["item_class"].get()
        rune = self._rune_from_label(self.pl_rune_box.get())
        self.vars["item_rune"].set(rune if rune in self.pool.runes_for(cls) else "")
        pool = self._pl_base_pool()[2] or {}
        ids = {m[1] for k in ("prefix", "suffix") for m in pool.get(k, [])}
        keep = [t for t in self.targets if AX.target_ids(t) & ids]    # rune stats go when the rune goes
        if len(keep) != len(self.targets):
            self.set_targets(cls, keep, self.vars["est_variant"].get())
        self._save_config(quiet=True)
        self._pl_show_target()

    def _pl_save(self):
        self.vars["pl_steps"].set(json.dumps(self.pl_steps))

    def _pl_use_preset(self):
        steps = self.PL_PRESETS.get(self.pl_preset.get())
        if steps:
            self.pl_steps = [dict(s) for s in steps]
            self._pl_save()
            self._pl_draw()

    def _pl_add(self):
        self.pl_steps.append({"kind": "Chaos", "tier": "Orb", "omen": "None", "repeat": "Once", "max": 1})
        self._pl_save()
        self._pl_draw()

    def _pl_move(self, i, d):
        j = i + d
        if 0 <= j < len(self.pl_steps):
            self.pl_steps[i], self.pl_steps[j] = self.pl_steps[j], self.pl_steps[i]
            self._pl_save()
            self._pl_draw()

    def _pl_del(self, i):
        del self.pl_steps[i]
        self._pl_save()
        self._pl_draw()

    def _pl_set(self, i, key, val):
        st = self.pl_steps[i]
        if key == "omen" and val == NO_OMEN:
            val = "None"
        st[key] = val
        if key == "kind":
            st["tier"] = TL.STEP_TIERS[val][0]
            st["omen"] = "None"
            self._pl_save()
            self._pl_draw()
            return
        self._pl_save()
        if key in ("tier", "omen"):
            self._pl_draw_pos()

    def _pl_positions(self):
        try:
            d = json.loads(self.vars["pl_pos"].get() or "{}")
            return {k: (int(v[0]), int(v[1])) for k, v in d.items()} if isinstance(d, dict) else {}
        except Exception:
            return {}

    def _pl_draw_pos(self):
        if not hasattr(self, "pl_pos_box"):
            return
        for w in self.pl_pos_box.winfo_children():
            w.destroy()
        pos = self._pl_positions()
        slots = self._pl_slots()
        hand = sorted({st.get("kind") for st in self.pl_steps if st.get("kind") in TL.RUN_BY_HAND})
        for r, (name, what) in enumerate(slots):
            x, y = pos.get(name, (0, 0))
            ttk.Label(self.pl_pos_box, text=name, width=34).grid(row=r, column=0, sticky="w", pady=2)
            ttk.Label(self.pl_pos_box, text=what, style="Muted.TLabel", width=26).grid(row=r, column=1, sticky="w")
            tk.Label(self.pl_pos_box, text=f"{x}, {y}" if x > 0 else "not set", bg=CARD,
                     fg=TEXT if x > 0 else RED, font=("Segoe UI", 9), width=12, anchor="w").grid(row=r, column=2,
                                                                                               sticky="w")
            b = ttk.Button(self.pl_pos_box, text="Pick", width=6, command=lambda n=name: self._pl_pick(n))
            b.grid(row=r, column=3, padx=(8, 0))
            Tooltip(b, "Click Pick, then hover it in the game. The position is taken after 3 seconds.")
        if hand:
            ttk.Label(self.pl_pos_box, text="By hand (the run pauses): " + ", ".join(hand), style="Muted.TLabel"
                      ).grid(row=len(slots), column=0, columnspan=4, sticky="w", pady=(4, 0))

    def _pl_where_changed(self, first=False):
        where = self.vars["pl_where"].get()
        if where not in ("single",) + tuple(TA_GRIDS):
            where = "single"
            self.vars["pl_where"].set(where)
        for w in self.pl_corner_box.winfo_children():
            w.destroy()
        if where == "single":
            self.pl_grid_box.grid_remove()
        else:
            self.pl_grid_box.grid()
            name = dict(TA_MODES)[where].lower()
            self._pos_row(self.pl_corner_box, 0, "Top-left cell", f"{where}_x1", f"{where}_y1",
                          f"The centre of the top-left cell of your {name} (shared with the other tabs).")
            self._pos_row(self.pl_corner_box, 1, "Bottom-right", f"{where}_x2", f"{where}_y2",
                          f"The centre of the bottom-right cell of your {name}.")
            ttk.Label(self.pl_corner_box, text="Choose the cells with your bases on the grid. Keep the orbs and "
                                               "omens outside the chosen cells.", style="Muted.TLabel",
                      wraplength=grown(230), justify="left").grid(row=2, column=0, columnspan=7, sticky="w", pady=(8, 0))
            self.pl_grid.draw()
        self._pl_draw_pos()
        if not first:
            self._save_config(quiet=True)

    def _pl_slots(self):
        """The positions this route needs here: no single Item position when it runs on a grid."""
        slots = TL.run_slots(self.pl_steps)
        return slots if self.vars["pl_where"].get() == "single" else [x for x in slots if x[0] != "Item"]

    def _pl_cells_xy(self):
        where = self.vars["pl_where"].get()
        cols, rows = TA_GRIDS[where]
        x1, y1, x2, y2 = (self._num(f"{where}_{k}") for k in ("x1", "y1", "x2", "y2"))
        px = (x2 - x1) / (cols - 1) if cols > 1 else 0
        py = (y2 - y1) / (rows - 1) if rows > 1 else 0
        return [(r, c, int(round(x1 + c * px)), int(round(y1 + r * py)))
                for r in range(rows) for c in range(cols) if (r, c) in self.pl_grid.selected(where)]

    def _pl_pick(self, name):
        if INPUT_ERROR:
            self._log(INPUT_ERROR, RED, kind="pl")
            return
        if self._running() or self._countdown_job:
            return

        def grab():
            x, y = pyautogui.position()
            pos = self._pl_positions()
            pos[name] = (int(x), int(y))
            self.vars["pl_pos"].set(json.dumps({k: list(v) for k, v in pos.items()}))
            self._set_status("IDLE", MUTED, f"{name} position set to {x}, {y}.", kind="pl")
            self._save_config(quiet=True)
            self._pl_draw_pos()
        self.run_kind = "pl"
        self._countdown(3, lambda: (grab(), setattr(self, "run_kind", None)),
                        f"Hover the {name} in the game. Taking the position in {{}}...")

    def _pl_draw(self):
        if not hasattr(self, "pl_box"):
            return
        self._pl_draw_pos()
        for w in self.pl_box.winfo_children():
            w.destroy()
        tnames = [f"{i + 1}: {t.family.label()[:28]}" for i, t in enumerate(self.targets)] or ["(no stats)"]
        for c, t in enumerate(("#", "Step", "Tier", "Omen", "Repeat", "Max", "Essence stat / price")):
            ttk.Label(self.pl_box, text=t, style="Muted.TLabel").grid(row=0, column=c, sticky="w", padx=(0, 6))
        for i, st in enumerate(self.pl_steps):
            k = st.get("kind", "Chaos")
            r = i + 1
            ttk.Label(self.pl_box, text=str(i + 1), width=3).grid(row=r, column=0, sticky="w", padx=(0, 6), pady=2)
            for col, key, values, width in ((1, "kind", TL.STEP_KINDS, 13),     # fits 1240 px wide windows
                                            (2, "tier", TL.STEP_TIERS[k], 17),
                                            (3, "omen", tuple(NO_OMEN if o == "None" else o      # same words everywhere
                                                              for o in TL.STEP_OMENS.get(k, (NO_OMEN,))), 20),
                                            (4, "repeat", TL.REPEATS, 16)):
                cur = st.get(key)
                if key == "omen" and cur == "None":
                    cur = NO_OMEN
                var = tk.StringVar(value=cur if cur in values else values[0])
                st[key] = "None" if var.get() == NO_OMEN else var.get()
                cb = ttk.Combobox(self.pl_box, textvariable=var, values=list(values), state="readonly", width=width,
                                  style="Wide.TCombobox")
                cb.grid(row=r, column=col, sticky="w", padx=(0, 6), pady=2)
                if key == "omen":
                    Tooltip(cb, lambda var=var: var.get())
                cb.bind("<<ComboboxSelected>>", lambda e, i=i, key=key, var=var: self._pl_set(i, key, var.get()))
                if len(values) == 1:
                    cb.config(state="disabled")
            mv = tk.StringVar(value=str(st.get("max", 1)))
            en = ttk.Entry(self.pl_box, textvariable=mv, width=5)
            en.grid(row=r, column=5, sticky="w", padx=(0, 6))
            mv.trace_add("write", lambda *a, i=i, mv=mv: self._pl_set(i, "max", mv.get()))
            Tooltip(en, "For Repeat: the most uses of this step. 'Until a stat lands' stops when a new stat of yours "
                        "appears, 'Until done' when your goal is met.")
            extra = ttk.Frame(self.pl_box, style="Card.TFrame")
            extra.grid(row=r, column=6, sticky="w", padx=(0, 6))
            if k in TL.TYPED_PRICE_STEPS:
                if k == "Essence":
                    ev = tk.StringVar(value=tnames[min(int(st.get("essence", 0) or 0), len(tnames) - 1)])
                    cb = ttk.Combobox(extra, textvariable=ev, values=tnames, state="readonly", width=12,
                                      style="Wide.TCombobox")
                    cb.pack(side="left")
                    cb.bind("<<ComboboxSelected>>",
                            lambda e, i=i, ev=ev: self._pl_set(i, "essence", tnames.index(ev.get())))
                    Tooltip(cb, "The stat the essence adds for sure (its best tier on this base).")
                pv = tk.StringVar(value=str(st.get("price", "")))
                pe = ttk.Entry(extra, textvariable=pv, width=6)
                pe.pack(side="left", padx=(6, 0))
                pv.trace_add("write", lambda *a, i=i, pv=pv: self._pl_set(i, "price", pv.get()))
                Tooltip(pe, f"Price of one {self._pl_material(k, st.get('tier'))} in Chaos Orbs."
                        + (" Reforge uses one per marked mod (every mod that isn't one of your stats)."
                           if k == "Reforge" else ""))
            btns = ttk.Frame(self.pl_box, style="Card.TFrame")
            btns.grid(row=r, column=7, sticky="e")
            for t, cmd in (("↑", lambda i=i: self._pl_move(i, -1)), ("↓", lambda i=i: self._pl_move(i, 1)),
                           ("✕", lambda i=i: self._pl_del(i))):
                ttk.Button(btns, text=t, width=3, command=cmd).pack(side="left", padx=(0, 3))

    def _clip_put(self, text):
        self.clipboard_clear()
        self.clipboard_append(text)

    def _clip_get(self):
        try:
            return self._tr(self.clipboard_get())
        except Exception:
            return ""

    def _tr(self, text):
        """Copied item text as the app reads it: in English (whatever the game's language is, see poe2_lang), and without the
        sentence above the name of an item your character can't use. Any thread."""
        text = AX.plain_copy(text)
        lang = LN.item_language(text)
        if lang and lang != self.__dict__.get("_game_lang"):
            self._game_lang = lang
            self.q.put(("language", lang))
        if lang in ("", "English"):
            return text
        try:
            words = LN.words(os.path.join(APP_DIR, "data"), lang, self.__dict__.setdefault("_learned", {}))
            if words is None:
                return text
            english, missed = words.read(text)
            english, strange = AX.english_names(english, self.pool, self.extra)
        except Exception as e:
            log_error("language", type(e), e, e.__traceback__)
            return text
        if len(self.__dict__.setdefault("_raws", {})) > 60:
            self._raws, self._missed = {}, {}
        self._raws[english] = text                         # My regex and the stash search go by the game's own words
        self.__dict__.setdefault("_missed", {})[english] = missed + strange
        return english

    def _known(self, text):
        """A run for picked stats: is every mod on the item one the app can read? In English always. In another language a line that isn't in
        the word lists could be the very stat: the run stops there, and doesn't roll over it."""
        missed = self.__dict__.get("_missed", {}).get(text)
        if missed:
            raise NotRead(f"Your game is in {self._game_lang}, and the app doesn't know this line: \"{missed[0][:90]}\". It could be what you "
                          "are rolling for, so it stopped. My regex works in every language, or choose English on the game's login screen.")

    def _pl_copy_code(self):
        if not self.pl_steps:
            self.pl_note.config(text="Add some steps first.", fg=RED)
            return
        payload = {"cls": self.vars["item_class"].get(), "targets": [t.to_json() for t in self.targets],
                   "need": self._num("need", 1, 6), "base": self.vars["est_variant"].get(),
                   "ilvl": self._num("est_ilvl", 1, 100), "steps": [dict(s) for s in self.pl_steps]}
        if self.vars["pl_frac"].get():
            payload["frac"] = {k: self.vars[k].get() for k in ("pl_frac_mod", "pl_frac_tier", "pl_start")}
        if self._rune(payload["cls"]):
            payload["rune"] = self._rune(payload["cls"])
        for st in payload["steps"]:
            st.pop("price", None)                     # prices are the reader's own
        self._clip_put(TL.make_code("plan", payload))
        self.pl_note.config(text="Share code copied: paste it anywhere. Others use Paste code.", fg=GREEN)

    def _pl_paste_code(self):
        try:
            kind, pl = TL.read_code(self._clip_get())
            if kind != "plan":
                raise ValueError("That's a search code: paste it on the Search regex tab.")
            steps = [s for s in pl.get("steps", []) if isinstance(s, dict) and s.get("kind") in TL.STEP_KINDS]
            if not steps:
                raise ValueError("The code has no steps this version knows.")
        except ValueError as err:
            self.pl_note.config(text=str(err), fg=RED)
            return
        targets = self._load_targets(pl.get("targets", []))
        cls = targets[0].family.cls if targets else pl.get("cls", "")
        rune = pl.get("rune") if pl.get("rune") in self.pool.runes_for(cls) else ""
        if rune or any(t.family.rune for t in targets):      # the rune comes with the plan (or its stats need it)
            self.vars["item_rune"].set(rune or next(t.family.rune for t in targets if t.family.rune))
        if targets:
            self.set_targets(cls, targets, variant=pl.get("base"))
        try:
            self.vars["need"].set(max(1, min(int(pl.get("need", 1)), self.need_max())))
            self.vars["est_ilvl"].set(int(pl.get("ilvl", 82)))
        except Exception:
            pass
        fr = pl.get("frac")
        self.vars["pl_frac"].set(bool(fr))
        if fr:
            for k in ("pl_frac_mod", "pl_frac_tier", "pl_start"):
                if fr.get(k):
                    self.vars[k].set(fr[k])
        self.pl_steps = steps
        self._pl_frac_changed() if hasattr(self, "pl_frac_box") else None
        self._pl_draw()
        self._save_config(quiet=True)
        lost = len(pl.get("targets", [])) - len(targets)
        self.pl_note.config(text=f"Route loaded ({len(steps)} steps)."
                            + (f" {lost} stat(s) in the code don't exist in this game version." if lost else "")
                            + " Type your own prices, then Simulate.", fg=GREEN if not lost else "#e0a050")

    def _pl_material(self, k, tier):
        """Name of what a typed-price step uses, for the current item type."""
        if k == "Essence":
            return "essence"
        if k == "Desecrate":
            return "bone"
        cls = self.vars["item_class"].get()
        cat = next((r["Category"] for f in self.affixes.classes.get(cls, {}).values() for r in f.tiers.get("T1", [])),
                   "")
        # quivers count as weapons, belts and other off-hands (shields, foci) as armour
        cat = ("Weapons" if cls == "Quivers" else "Armour" if cls == "Belts" or cat in ("Off-hand", "Armour")
               else "Jewellery" if cls in ("Amulets", "Rings") else cat)
        mats = TL.FORGE_MATERIALS.get(cat)
        if not mats:
            return "Forgemark material"
        i = 3 if k.startswith("Upgrade") else {"Forgemark": 0, "Greater": 1, "Perfect": 2}.get(tier, 0)
        return mats[i] or mats[0]

    @staticmethod
    def _pl_orbs(steps):
        """The names under which the prices of these steps are saved."""
        return [n for st in steps for n in (TL.orb_price_name(st.get("kind"), st.get("tier", "Orb")),
                                            TL.OMEN_PRICE_NAME.get(st.get("omen") or "None")) if n]

    def _pl_price_div(self, st):
        """Price of one use of a step in Divine Orbs (orb + omen), and what is missing."""
        try:
            prices = json.loads(self.vars["orb_prices"].get() or "{}")
        except Exception:
            prices = {}
        cpd = self._rates()[0] or 0.0
        k, tier = st.get("kind"), st.get("tier", "Orb")
        missing = []
        total = 0.0
        if k in TL.TYPED_PRICE_STEPS:
            what = self._pl_material(k, tier)
            try:
                total += AX.number(st["price"]) / cpd
            except Exception:                                    # nothing typed, not a number, or no rate to go by
                missing.append(what)
        else:
            name = TL.orb_price_name(k, tier)
            p = prices.get(name)
            if p is None and k == "Chaos" and tier == "Orb" and cpd:
                p = 1 / cpd
            if p is None:
                missing.append(name)
            else:
                total += p
        omen = st.get("omen") or "None"
        if omen != "None":
            p = prices.get(TL.OMEN_PRICE_NAME.get(omen, ""))
            if p is None:
                missing.append(TL.OMEN_PRICE_NAME.get(omen, omen).replace("omen of ", "omen: "))
            else:
                total += p
        return total, missing

    def pl_simulate(self):
        if not self.targets:
            self.pl_sum.config(text="Choose stats first.", fg=RED)
            return
        cls, base, pool = self._pl_base_pool()
        if not pool:
            self.pl_sum.config(text=f"No mod data for {cls}.", fg=RED)
            return
        steps = [dict(s) for s in self.pl_steps]
        targets = list(self.targets)
        need = self._num("need", 1, len(targets))
        ilvl = self._num("est_ilvl", 1, 100)
        trials = self._num("pl_trials", 200, 50000)
        des = self.extra.desecrated_pool(cls, base)
        self._pl_weighted = self.pool.is_weighted(cls, base)
        start = self._pl_start()
        if self.vars["pl_frac"].get() and not start:
            self.pl_sum.config(text="Choose the fractured mod, or untick \"Item is fractured\".", fg=RED)
            return
        vaal, slots = self._pl_vaal(steps, cls, base), self.pool.slots(cls, base)
        self.pl_sum.config(text="Simulating...", fg=MUTED)
        self._pl_seq = getattr(self, "_pl_seq", 0) + 1
        seq = self._pl_seq

        def work():
            try:
                res = TL.Planner(pool, targets, need, ilvl, des, vaal=vaal, slots=slots).run(steps, trials, start=start)
                self.after(0, lambda: self._pl_show(seq, steps, res))
            except Exception as e:
                self.after(0, lambda e=e: self.pl_sum.config(text=f"Simulation failed: {e}", fg=RED))
        threading.Thread(target=work, daemon=True).start()

    def _pl_show(self, seq, steps, res):
        if seq != getattr(self, "_pl_seq", 0):
            return
        # expected uses per finished item, for the craft log's real-vs-estimate comparison
        self._pl_last_mean = round(sum(res["uses"]) / res["p"], 1) if res.get("p") else ""
        for w in self.pl_res.winfo_children():
            w.destroy()
        cpd = self._rates()[0] or 0.0
        heads = ("#", "Step", "Uses per try", "Goal reached by here", "Cost per try")
        for c, h in enumerate(heads):
            ttk.Label(self.pl_res, text=h, style="Muted.TLabel").grid(row=0, column=c, sticky="w", padx=(0, 18))
        per_try = 0.0
        missing = set()
        for i, (st, uses, reach) in enumerate(zip(steps, res["uses"], res["hits_after"])):
            price, miss = self._pl_price_div(st)
            missing |= set(miss)
            cost = uses * price
            per_try += cost
            least = "at least " if miss else ""
            name = st["kind"] + ("" if st.get("tier") in (None, "Orb") else f" ({st['tier'].split(' (')[0]})")
            if st.get("omen") not in (None, "None"):
                name += " + " + st["omen"].split(" (")[0]
            vals = (str(i + 1), name, f"{uses:,.2f}", f"{reach * 100:.1f}%",
                    f"{least}{cost:,.3f} Div" if price else "?")
            for c, v in enumerate(vals):
                tk.Label(self.pl_res, text=v, bg=CARD, fg=GREEN if (c == 3 and reach >= 0.5) else TEXT,
                         font=("Segoe UI", 10), anchor="w").grid(row=i + 1, column=c, sticky="w", padx=(0, 18))
        base_c = str(self.vars["pl_base_price"].get() or "").strip()
        try:
            per_try += AX.number(base_c or 0) / cpd
        except Exception:                                            # not a number, or no rate to go by
            if base_c not in ("", "0"):
                missing.add("the base")
        p = res["p"]
        if p <= 0:
            self.pl_sum.config(text=f"0 of {res['trials']:,} tries reached your goal: this route can't do it "
                                    "(check the steps, the base and the item level).", fg=RED)
        else:
            parts = [("" if getattr(self, "_pl_weighted", False) else "Best case: ")
                     + f"{p * 100:.2f}% of tries end with your stats (about 1 in {1 / p:,.0f})."]
            if per_try:
                ch = lambda v: f"{v:,.1f}" if v < 10 else f"{v:,.0f}"
                about = "at least" if missing else "≈"                 # what has no price is never free
                parts.append(f"Cost per try {about} {per_try:,.3f} Divine ({ch(per_try * cpd)} Chaos).  "
                             f"For one finished item {about} {per_try / p:,.2f} Divine ({ch(per_try * cpd / p)} Chaos).")
                try:
                    sell = AX.number(self.vars["pl_sell_price"].get() or 0)
                except Exception:
                    sell = 0.0
                if sell and cpd and missing and sell > per_try * cpd / p:
                    parts.append(f"Sells for {ch(sell)} Chaos. Can't tell whether it's worth it: a price is missing (below).")
                elif sell and cpd:
                    profit = sell - per_try * cpd / p
                    parts.append(("Worth it: " if profit > 0 else "Not worth it: ")
                                 + f"sells for {ch(sell)} Chaos, so {about.replace('≈', 'about')} {ch(abs(profit))} Chaos "
                                 + ("profit" if profit > 0 else "loss") + " per finished item on average"
                                 + (" (buying one may be cheaper)." if profit <= 0 else "."))
            self.pl_sum.config(text="\n".join(parts), fg=ACCENT)
        note = WEIGHTED_NOTE if getattr(self, "_pl_weighted", False) else "⚠ " + WEIGHT_WARN
        if missing:
            note += "  No price for: " + ", ".join(sorted(missing)) + " (Get live prices, or type a price)."
        note += self._old_prices(self._pl_orbs(steps)).replace("press Load prices", "press Get live prices")
        self.pl_note.config(text=note, fg=MUTED if getattr(self, "_pl_weighted", False) else "#e0a050")

    # ---------- best route ----------
    def _build_pl_best(self, root):
        c, f = self._card(root, "BEST ROUTE")
        c.grid(row=4, column=0, sticky="ew", pady=(0, 12))
        f.columnconfigure(0, weight=1)
        top = ttk.Frame(f, style="Card.TFrame")
        top.grid(row=1, column=0, columnspan=2, sticky="ew")
        ttk.Label(top, text="Tries every preset with normal, Greater and Perfect orbs and ranks them by cost "
                            "per finished item.", style="Muted.TLabel").pack(side="left")
        tipped(top, ttk.Button, "Uses your stats, base, item level and the prices above (Get live prices first). "
                                "Takes a few seconds.", text="Find the best route", style="Accent.TButton",
               command=self._pl_best).pack(side="right")
        cols = (("route", "Route", 380), ("chance", "Chance per try", 110), ("finished", "Per finished item", 140),
                ("missing", "Prices missing", 160))
        tv = ttk.Treeview(f, columns=[c_[0] for c_ in cols], show="headings", height=6, selectmode="browse")
        for key, title, width in cols:
            tv.heading(key, text=title)
            tv.column(key, width=round(width * ui_scale(self)), stretch=key == "route", anchor="w")
        tv.grid(row=2, column=0, sticky="ew", pady=(10, 0))
        sb = ttk.Scrollbar(f, orient="vertical", command=tv.yview)
        sb.grid(row=2, column=1, sticky="ns", pady=(10, 0))
        tv.configure(yscrollcommand=sb.set)
        tv.bind("<Double-1>", lambda e: self._pl_best_use())
        self.pl_best_tree, self.pl_best_rows = tv, {}
        low = ttk.Frame(f, style="Card.TFrame")
        low.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(8, 0))
        tipped(low, ttk.Button, "Puts the chosen route into ROUTE above (double-click a row does the same).",
               text="Use this route", command=self._pl_best_use).pack(side="left")
        self.pl_best_lbl = ttk.Label(low, text="", style="Muted.TLabel")
        self.pl_best_lbl.pack(side="left", padx=(12, 0))

    def _pl_vaal(self, steps, cls=None, base=None):
        """What a Vaal step in the route needs: this base's Vaal enchantments and the wanted ones (Vaal page)."""
        if not any(st.get("kind") == "Vaal" for st in steps):
            return None
        cls = cls or self.vars["item_class"].get()
        base = base or self.vars["est_variant"].get()
        if base not in self.vaal.bases(cls):
            base = None
        pool, _ = self.vaal.pool(cls, base)
        return {"pool": pool, "targets": [i for i in self.vaal_targets if i in pool],
                "socket": cls in VA.WEAPONS or cls in VA.ARMOUR}

    def _pl_eval(self, pool, targets, need, ilvl, des, steps, trials=1500, start=None, base_div=None, slots=(3, 3)):
        """Simulate a route: {"p", "try_div", "finished_div", "missing"} (costs in Divine Orbs, base included)."""
        res = TL.Planner(pool, targets, need, ilvl, des, vaal=self._pl_vaal(steps), slots=slots).run(steps, trials,
                                                                                                    start=start)
        per_try, missing = 0.0, set()
        for st, uses in zip(steps, res["uses"]):
            price, miss = self._pl_price_div(st)
            missing |= set(miss)
            per_try += uses * price
        if base_div is not None:
            per_try += base_div
        else:
            try:
                cpd = AX.number(self.vars["chaos_per_div"].get())
                per_try += AX.number(self.vars["pl_base_price"].get() or 0) / cpd if cpd else 0.0
            except Exception:
                pass
        p = res["p"]
        return {"p": p, "try_div": per_try, "finished_div": per_try / p if p else None, "missing": missing}

    def _pl_best(self):
        if not self.targets:
            self.pl_best_lbl.config(text="Choose your stats first.", foreground=RED)
            return
        cls, base, pool = self._pl_base_pool()
        if not pool:
            self.pl_best_lbl.config(text="Choose a base first.", foreground=RED)
            return
        targets, need = list(self.targets), self._num("need", 1, self.need_max())
        ilvl, des, start = self._num("est_ilvl", 1, 100), self.extra.desecrated_pool(cls, base), self._pl_start()
        variants, slots = TL.route_variants(self.PL_PRESETS), self.pool.slots(cls, base)
        self.pl_best_lbl.config(text=f"Simulating {len(variants)} routes...", foreground=MUTED)

        def work():
            rows = []
            for i, (label, steps) in enumerate(variants):
                try:
                    r = self._pl_eval(pool, targets, need, ilvl, des, steps, 1200, start, slots=slots)
                except Exception:
                    continue
                rows.append((label, steps, r))
                if i % 4 == 3:
                    self.after(0, lambda i=i: self.pl_best_lbl.config(text=f"Simulated {i + 1} of {len(variants)}..."))
            self.after(0, lambda: self._pl_best_show(rows))
        threading.Thread(target=work, daemon=True).start()

    def _pl_best_show(self, rows):
        tv = self.pl_best_tree
        tv.delete(*tv.get_children())
        self.pl_best_rows = {}
        # a route with a missing price costs more than the number says, so it comes after the ones that are complete
        key = lambda r: (r[2]["finished_div"] is None, bool(r[2]["missing"]), r[2]["finished_div"] or 0, -r[2]["p"])
        cpd, epc = self._rates()
        for label, steps, r in sorted(rows, key=key):
            iid = tv.insert("", "end", values=(
                label, f"{r['p'] * 100:.2f}%" if r["p"] else "can't",
                ("at least " if r["missing"] else "") + PR.fmt_div(r["finished_div"], cpd, epc) if r["finished_div"] else "—",
                ", ".join(sorted(r["missing"]))[:40]))
            self.pl_best_rows[iid] = steps
        kids = tv.get_children()
        if kids:
            tv.selection_set(kids[0])
            best = rows and sorted(rows, key=key)[0]
            works, whole = best and best[2]["finished_div"], best and not best[2]["missing"]
            self.pl_best_lbl.config(text=f"Cheapest: {best[0]}" if works and whole else
                                    "Every route has a price missing, so nobody can say which is cheapest." if works else
                                    "No route reaches your goal at these settings.",
                                    foreground=GREEN if works and whole else "#e0a050")

    def _pl_best_use(self):
        sel = self.pl_best_tree.selection()
        steps = self.pl_best_rows.get(sel[0]) if sel else None
        if not steps:
            return
        self.pl_steps = [dict(s) for s in steps]
        self._pl_draw()
        self._pl_save()
        self._save_config(quiet=True)
        self.pl_best_lbl.config(text="Route loaded above.", foreground=GREEN)
        self.pl_simulate()

    def _pl_market(self):
        """Craft for profit: live trade prices of the plain base and of the finished item."""
        if not self.targets:
            self.pl_market_lbl.config(text="Choose your stats first.", fg=RED)
            return
        cls, base, _pool = self._pl_base_pool()
        if not base:
            self.pl_market_lbl.config(text="Choose a base first.", fg=RED)
            return
        ilvl = self._num("est_ilvl", 1, 100)
        need = self._num("need", 1, self.need_max())
        groups = []
        for t in self.targets:
            rows = t.family.tiers.get(t.tiers[-1]) or t.family.tiers.get("T1") or []
            if rows:
                groups.append(TR.tier_line(rows[0]["Mod"]))
        league = (self.vars["league"].get() or "").strip()
        manual = bool(self.vars["league_manual"].get())

        def num(k):
            try:
                return AX.number(self.vars[k].get())
            except Exception:
                return 0.0
        cpd, epc = num("chaos_per_div"), num("ex_per_chaos")
        try:
            orb_prices = json.loads(self.vars["orb_prices"].get() or "{}")
        except Exception:
            orb_prices = {}
        local = cls in TR.LOCAL_CLASSES or any(r["Category"] == "Weapons" for f in self.affixes.classes.get(cls, {})
                                               .values() for r in f.tiers.get("T1", [])[:1])
        cache = os.path.join(DATA_DIR, "trade_stats.json")
        self.pl_market_lbl.config(text=f"Asking the trade site about {base}...", fg=MUTED)

        def work():
            try:
                lg = league
                if not manual:
                    try:
                        lg = AX.pick_league(league, AX.fetch_leagues())
                    except Exception:
                        pass
                lg = lg or "Standard"
                index = TR.StatIndex(TR.load_stats(cache))
                fq, used, skipped = TR.finished_query(cls, base, ilvl, groups, need, index, local)
                client = TR.TradeClient(APP_VERSION)
                base_total, base_p = client.prices(TR.base_query(base, ilvl), lg)
                fin_total, fin_p = client.prices(fq, lg)
                conv = lambda ps: [TR.to_chaos(p, cpd, epc, orb_prices) for p in ps]
                fixed = TR.looks_price_fixed(fin_p)
                self.after(0, lambda: self._pl_market_show(lg, base, base_total, TR.price_summary(conv(base_p)),
                                                           fin_total, TR.price_summary(conv(fin_p)), skipped,
                                                           fixed=fixed))
            except TR.RateLimited as e:
                self.after(0, lambda e=e: self.pl_market_lbl.config(text=f"Trade site busy: {e}.", fg="#e0a050"))
            except Exception as e:
                msg = f"{type(e).__name__}: {e}"
                self.after(0, lambda: self.pl_market_lbl.config(
                    text=f"Market check failed ({msg}). The trade site may be down or refusing the request: "
                         "use Price check on a real item instead.", fg=RED))
        threading.Thread(target=work, daemon=True).start()

    def _pl_market_show(self, league, base, base_total, base_s, fin_total, fin_s, skipped, fixed=False):
        few = lambda s: bool(s) and s["n"] < TR.MIN_SELLERS

        def fmt(s):
            if not s:
                return "no prices"
            if few(s):
                return (f"{s['low']:,.1f} Chaos (cheapest {s['min']:,.1f}; only {self._sellers(s['n'])}: rough, "
                        "not a market price yet)")
            return f"{s['low']:,.1f} Chaos (cheapest {s['min']:,.1f}, {self._sellers(s['n'])})"
        parts = [f"Market ({league}): plain {base}: {fmt(base_s)}, {base_total} listed.",
                 f"Finished item: {fmt(fin_s)}, {fin_total} listed."]
        if fixed:
            parts.append("⚠ The cheapest finished items look price-fixed (odd currencies): check the trade site.")
        if skipped:
            parts.append("Not searchable: " + "; ".join(skipped[:3]))
        filled, held = [], []                      # a price from 1-2 sellers or a price-fixed page never sets the profit
        if base_s:
            if few(base_s):
                held.append("Base price")
            else:
                self.vars["pl_base_price"].set(f"{base_s['low']:g}")
                filled.append("Base price")
        if fin_s:
            if few(fin_s) or fixed:
                held.append("Sells for")
            else:
                self.vars["pl_sell_price"].set(f"{fin_s['low']:g}")
                filled.append("Sells for")
        elif not fin_total:
            parts.append("Nobody sells it: you'd set the price.")
        if filled:
            parts.append(" and ".join(filled) + (" is" if len(filled) == 1 else " are")
                         + " filled in (average of the 5 cheapest sellers).")
        if "Sells for" in held:
            self.vars["pl_sell_price"].set("")             # an older number would still set the profit
            parts.append("Sells for is cleared, not filled in: too few sellers or price-fixed. Type a price if you "
                         "trust it.")
        if "Base price" in held:
            old_b = str(self.vars["pl_base_price"].get() or "").strip()
            parts.append("Base price is not filled in: too few sellers."
                         + (f" It still says {old_b} from before: change it if that's not right." if old_b else
                            " Type a price if you trust it."))
        self.pl_market_lbl.config(text="  ".join(parts), fg=ORANGE if (held or fixed) else TEXT)
        self._save_config(quiet=True)
        self.pl_simulate()

    def _pl_fetch_prices(self):
        league = (self.vars["league"].get() or "").strip()
        self.pl_note.config(text="Fetching prices from poe.ninja...")

        def work():
            try:
                leagues = AX.fetch_leagues()
                lg = AX.pick_league(league, leagues, self.vars["league_manual"].get())
                prices = AX.fetch_prices(lg)
                c, d, e = prices.get("chaos orb"), prices.get("divine orb"), prices.get("exalted orb")
                if not (c and d and e):
                    raise ValueError("Chaos, Divine or Exalted price missing.")

                def done():
                    self._prices_in(lg, prices)
                    self.pl_note.config(text=f"Prices from poe.ninja ({lg}), {time.strftime('%H:%M')}.")
                self.after(0, done)
            except Exception as err:
                self.after(0, lambda err=err: self.pl_note.config(text=f"Couldn't reach poe.ninja: {err}"))
        threading.Thread(target=work, daemon=True).start()

    # =====================================================================
    # Updates
    # =====================================================================
    def _build_update_bar(self):
        self.update_info = None
        bar = tk.Frame(self, bg=BORDER)
        inner = tk.Frame(bar, bg=CARD, padx=12, pady=8)
        inner.pack(fill="x", padx=1, pady=1)
        self.upd_bar_lbl = tk.Label(inner, text="", bg=CARD, fg=ACCENT, font=("Segoe UI Semibold", 10), anchor="w")
        self.upd_bar_lbl.pack(side="left")
        self.upd_later = ttk.Button(inner, text="Later", command=lambda: self.update_bar.pack_forget())
        self.upd_later.pack(side="right")
        self.upd_notes_btn = ttk.Button(inner, text="What's new", command=self._update_notes)
        self.upd_notes_btn.pack(side="right", padx=(0, 6))
        self.upd_btn = ttk.Button(inner, text="Update", style="Accent.TButton", command=self.do_update)
        self.upd_btn.pack(side="right", padx=(0, 6))
        self.update_bar = bar
        if self.vars["check_updates"].get():
            self.after(2500, lambda: self.check_updates(quiet=True))

    def check_updates(self, quiet=True):
        if not quiet and hasattr(self, "upd_lbl"):
            self.upd_lbl.config(text="Checking...")

        def work():
            try:
                info = UP.fetch_latest_release(edition=EDITION)
            except Exception as e:
                self.q.put(("upd_error", quiet, str(e)[:120]))
                return
            if info and UP.is_newer(info["version"], APP_VERSION):
                self.q.put(("upd_found", info))
            else:
                self.q.put(("upd_none", quiet, info["version"] if info else None))
        threading.Thread(target=work, daemon=True).start()

    def _update_msg(self, kind, args):
        lbl = getattr(self, "upd_lbl", None)
        if kind == "upd_found":
            info = self.update_info = args[0]
            frozen = getattr(sys, "frozen", False)
            can = self._can_update(info)
            if frozen and not info["exe_url"] and not IS_WIN:         # the other systems' files come a little later than Windows'
                if lbl:
                    lbl.config(text=f"Version {info['version']} is out. Its file for {DK.words()['os']} isn't there yet.")
                return
            self.upd_bar_lbl.config(text=f"Update available: version {info['version']}  (you have {APP_VERSION})")
            self.upd_btn.config(state="normal", text="Update" if can else "Open download page")
            self.update_bar.pack(fill="x", padx=12, pady=(8, 0), before=self.tabs)
            if lbl:
                lbl.config(text=f"Version {info['version']} is out (you have {APP_VERSION}).")
            self._log(f"Update available: version {info['version']}.", ACCENT, kind="all")
        elif kind == "upd_none":
            quiet, latest = args
            if lbl:
                lbl.config(text=f"You have the newest version ({APP_VERSION})." if latest else
                           f"You have version {APP_VERSION}. No releases are published yet.")
        elif kind == "upd_error":
            quiet, err = args
            if lbl and not quiet:
                lbl.config(text=f"Couldn't check for updates: {err}")
        elif kind == "upd_progress":
            self.upd_bar_lbl.config(text=f"Downloading the update... {args[0]}%")
        elif kind == "upd_failed":
            self.upd_bar_lbl.config(text=f"Update failed: {args[0]}")
            self.upd_btn.config(state="normal", text="Try again")
            self.upd_later.config(state="normal")
        elif kind == "upd_ready":
            n, backup = args
            self._log(f"Updated {n} files (old ones in {os.path.basename(backup)}). Restarting...", GREEN, kind="all")
            self.upd_bar_lbl.config(text="Update installed. Restarting...")
            self.after(600, self._restart_after_update)

    def _update_notes(self):
        info = self.update_info
        if not info:
            return
        win = tk.Toplevel(self)
        win.title(f"What's new in {info['version']}")
        win.configure(bg=BG)
        fit_window(win, 560, 420, 400, 260)
        box = tk.Text(win, wrap="word", bg=FIELD, fg=TEXT, relief="flat", padx=12, pady=10, font=("Segoe UI", 10))
        box.pack(fill="both", expand=True, padx=12, pady=12)
        box.insert("1.0", info.get("notes") or "No notes for this release.")
        box.config(state="disabled")

    @staticmethod
    def _can_update(info):
        """Can the app put the new version in place itself? Otherwise the button opens the download page."""
        if not getattr(sys, "frozen", False):
            return bool(info["zip_url"])
        return bool(info["exe_url"]) and (IS_WIN or UP.can_replace(DK.own_file()))

    def do_update(self):
        info = self.update_info
        if not info:
            return
        if self._running() or self._countdown_job:
            self.upd_bar_lbl.config(text="Stop the current run first, then update.")
            return
        frozen = getattr(sys, "frozen", False)
        url, sha = (info["exe_url"], info["exe_sha"]) if frozen else (info["zip_url"], info["zip_sha"])
        if not self._can_update(info):
            import webbrowser
            webbrowser.open(info.get("page") or UP.RELEASES_PAGE)
            return
        self.upd_btn.config(state="disabled")
        self.upd_later.config(state="disabled")
        self._save_config(quiet=True)

        def work():
            last = [-1]

            def prog(done, total):
                pct = int(done * 100 / total)
                if pct != last[0]:
                    last[0] = pct
                    self.q.put(("upd_progress", pct))
            try:
                if frozen:
                    old_exe = DK.own_file()
                    new_exe = (os.path.join(tempfile.gettempdir(), "RollsOfExile.update.zip") if IS_MAC else
                               os.path.join(os.path.dirname(old_exe), "RollsOfExile.update" + (".exe" if IS_WIN else "")))
                    UP.download(url, new_exe, sha, prog, min_size=1_000_000)
                    self._upd_exe = (new_exe, old_exe)
                    self.q.put(("upd_ready", 1, os.path.dirname(old_exe)))
                else:
                    tmp = os.path.join(tempfile.gettempdir(), f"RollsOfExile-{info['version']}.zip")
                    UP.download(url, tmp, sha, prog)
                    n, backup = UP.apply_zip(tmp, APP_DIR, APP_VERSION)
                    try:
                        os.remove(tmp)
                    except Exception:
                        pass
                    self.q.put(("upd_ready", n, backup))
            except Exception as e:
                self.q.put(("upd_failed", str(e)[:140]))
        threading.Thread(target=work, daemon=True).start()

    def _restart_after_update(self):
        try:
            if getattr(sys, "frozen", False):
                (UP.swap_exe if IS_WIN else UP.swap_app if IS_MAC else UP.swap_file)(*self._upd_exe)
            else:
                UP.restart_script(os.path.join(APP_DIR, "poe2_roller.py"))
        except Exception as e:
            self.upd_bar_lbl.config(text=f"Updated, but couldn't restart: {e}. Please start it again.")
            return
        self._close()

    # ---------- game language ----------
    def _lang_learned(self):
        try:
            d = json.loads(self.vars["lang_learned"].get() or "{}")
            return d if isinstance(d, dict) else {}
        except Exception:
            return {}

    def _lang_ask(self, text, res):
        """Non-English client: ask once for an item type or base name the program doesn't know yet."""
        box = getattr(self, "chk_teach", None)
        if box is None:
            return
        for w in box.winfo_children():
            w.destroy()
        if self.vars["game_lang"].get() == "English" or "Rarity:" not in (text or ""):
            return
        cls = res.get("item_class") or ""
        if cls and cls not in self.affixes.classes:
            ask, values = cls, sorted(self.affixes.classes)
            q = f"Which item type is \"{cls}\"?"
        else:
            base = PR._base_line(text) if (res.get("rarity") or "").lower() in ("normal", "magic") else ""
            lines = [l.strip() for l in text.splitlines() if l.strip()]
            if (res.get("rarity") or "").lower() == "rare" and len(lines) > 3:
                base = lines[3]
            variants = self.pool.variants(cls) if cls else []
            if not base or not variants or base in variants or any(v in base for v in variants):
                return
            ask, values = base, sorted(variants)
            q = f"Which base is \"{base}\"?"
        tk.Label(box, text=q, bg=CARD, fg="#e0a050", font=("Segoe UI", 9)).pack(side="left", padx=(0, 8))
        var = tk.StringVar(value="")
        cb = ttk.Combobox(box, textvariable=var, values=values, state="readonly", width=28)
        cb.pack(side="left")
        cb.bind("<<ComboboxSelected>>", lambda e: self._lang_teach(ask, var.get()))
        Tooltip(cb, "Asked once: the program remembers it for every item after this.")

    def _lang_teach(self, localized, english):
        d = self._lang_learned()
        d[localized] = english
        self.vars["lang_learned"].set(json.dumps(d, ensure_ascii=False))
        self.__dict__.setdefault("_learned", {})[localized] = english
        self._save_config(quiet=True)
        if getattr(self, "chk_text", ""):
            self.check_text(self.chk_text.replace(localized, english))

    # ---------- profiles ----------
    PROFILE_DIR = os.path.join(DATA_DIR, "profiles")

    def _profiles(self):
        try:
            return sorted(f[:-5] for f in os.listdir(self.PROFILE_DIR) if f.endswith(".json"))
        except OSError:
            return []

    def _prof_name(self):
        n = re.sub(r'[\\/:*?"<>|]+', "", (self.prof_var.get() or "").strip())[:40]
        if not n:
            self.prof_note.config(text="Type or pick a profile name.", foreground="#e0a050")
        return n

    def _prof_save(self):
        n = self._prof_name()
        if not n:
            return
        self._save_config(quiet=True)
        import shutil
        os.makedirs(self.PROFILE_DIR, exist_ok=True)
        shutil.copyfile(CONFIG_FILE, os.path.join(self.PROFILE_DIR, n + ".json"))
        self.prof_box.config(values=self._profiles())
        self.prof_note.config(text=f"Saved as \"{n}\".", foreground=GREEN)

    def _prof_load(self):
        n = self._prof_name()
        path = os.path.join(self.PROFILE_DIR, n + ".json") if n else ""
        if not n or not os.path.exists(path):
            if n:
                self.prof_note.config(text=f"No profile \"{n}\".", foreground=RED)
            return
        if self._running():
            self.prof_note.config(text="Stop the run first.", foreground="#e0a050")
            return
        import shutil
        shutil.copyfile(path, CONFIG_FILE)
        self._no_save = True
        try:
            if getattr(sys, "frozen", False):
                if IS_WIN:
                    subprocess.Popen([sys.executable], close_fds=True, creationflags=0x00000008)
                else:
                    subprocess.Popen(["open", "-n", DK.own_file()] if IS_MAC else [DK.own_file()], env=UP.fresh_env(), close_fds=True, start_new_session=True)
            else:
                UP.restart_script(os.path.join(APP_DIR, "poe2_roller.py"))
        except Exception as e:
            self.prof_note.config(text=f"Loaded; please restart the program ({e}).", foreground="#e0a050")
            return
        self.stop_event.set()
        self.destroy()

    def _prof_delete(self):
        n = self._prof_name()
        path = os.path.join(self.PROFILE_DIR, n + ".json") if n else ""
        if n and os.path.exists(path):
            os.remove(path)
            self.prof_box.config(values=self._profiles())
            self.prof_var.set("")
            self.prof_note.config(text=f"Deleted \"{n}\".", foreground=MUTED)

    def _build_settings(self):
        page = self._tab("Settings")
        head = tk.Frame(page, bg=BG)
        head.pack(fill="x", pady=(0, 14))
        self._head(head, "Settings", "How the program reads, warns you and updates." if SAFE else
                   "How the program clicks, reads, warns you and updates.")
        cols = tk.Frame(page, bg=BG)
        cols.pack(fill="x")
        cols.columnconfigure(0, weight=1, uniform="set")
        cols.columnconfigure(1, weight=1, uniform="set")
        sl = tk.Frame(cols, bg=BG)
        sl.grid(row=0, column=0, sticky="nsew", padx=(0, 7))
        sr = tk.Frame(cols, bg=BG)
        sr.grid(row=0, column=1, sticky="nsew", padx=(7, 0))
        c, f = self._card(sl, "WINDOW")
        c.pack(fill="x", pady=(0, 12))
        tipped(f, ttk.Checkbutton, "Keeps this window above the game.", text="Always on top",
               variable=self.vars["on_top"],
               command=lambda: self.attributes("-topmost", self.vars["on_top"].get())
               ).grid(row=1, column=0, sticky="w")

        lr = ttk.Frame(f, style="Card.TFrame")
        lr.grid(row=2, column=0, sticky="w", pady=(8, 0))
        ttk.Label(lr, text="Game language", style="TLabel").pack(side="left")
        self.lang_note = tk.Label(lr, text=self.vars["game_lang"].get(), bg=CARD, fg=TEXT, font=("Segoe UI Semibold", 10))
        self.lang_note.pack(side="left", padx=(12, 0))
        InfoIcon(lr, "Seen from the items you copy: nothing to choose. When it isn't English, the app reads your items with the game's own words "
                     f"for {len(LN.RARITY) - 1} other languages. A run stops when an item has a line it doesn't know.").pack(side="left", padx=(6, 0))

        c1, f1 = self._card(sl, "CLICKING AND READING")
        c1.pack(fill="x", pady=(0, 12))
        ttk.Label(f1, text="In milliseconds (1000 = 1 second). Try larger numbers when a run misses clicks or can't read your item.",
                  style="Muted.TLabel", wraplength=grown(410), justify="left").grid(row=1, column=0, columnspan=7, sticky="w", pady=(0, 6))
        self._spin_row(f1, 2, "Wait before each click", "aim_ms", *WAITS["aim_ms"], 10,
                       "How long the mouse rests on an orb or item before it clicks. Raise it if a run picks your item up.")
        ttk.Label(f1, text="Wait after each click").grid(row=3, column=0, sticky="w", pady=3)
        InfoIcon(f1, "A run starts with the first number. When the game misses a click, the app tries again and waits longer: first "
                     "halfway to the second number, then all of it. The log says which wait worked. For one fixed wait, set both the "
                     "same.").grid(row=3, column=1, padx=(6, 0))
        two = ttk.Frame(f1, style="Card.TFrame")
        two.grid(row=3, column=2, columnspan=5, sticky="e", padx=(20, 0))
        for key in ("action_ms", "action_max"):
            if key == "action_max":
                ttk.Label(two, text="to", style="Muted.TLabel").pack(side="left", padx=4)
            ttk.Spinbox(two, textvariable=self.vars[key], from_=WAITS[key][0], to=WAITS[key][1], increment=10, width=4).pack(side="left")
        self._spin_row(f1, 4, "Hold the copy keys", "hold_ms", *WAITS["hold_ms"], 10,
                       f"How long {COPY_NAME} stays down. Raise it if items can't be read, or an item's box stays open in the game.")
        self._spin_row(f1, 5, "Wait for item text", "copy_ms", *WAITS["copy_ms"], 10,
                       f"How long to wait for the game to copy the item text after {COPY_NAME}.")
        self._spin_row(f1, 6, "Wait for a roll to show", "verify_ms", *WAITS["verify_ms"], 100,
                       "After each orb the item is copied until it shows the new roll and two copies agree. If nothing changes for at "
                       "least this long, the stack shows whether the orb was used or the game missed the click. Raise it if your "
                       "connection is slow: a roll that comes much later can be rolled over.")
        b = ttk.Button(f1, text="Normal waits", command=self._normal_waits)
        b.grid(row=7, column=0, columnspan=7, sticky="w", pady=(6, 8))
        Tooltip(b, "Puts the waits above back to the app's own: 30, 120 to 360, 50, 150 and 1500 ms.")
        self._spin_row(f1, 8, "Start countdown (s)", "start_delay", 0, 10, 1,
                       "Seconds you get after pressing Start to click into the game window. "
                       f"Starting with {hk_show(HOTKEYS['start'])} in the game needs no countdown.")
        tipped(f1, ttk.Checkbutton, "The run moves the mouse and reads the item but never clicks, and stops "
                                    "after 5 rounds. Use it to check a setup.", text="Dry run (never click)",
               variable=self.vars["dry_run"]).grid(row=9, column=0, columnspan=7, sticky="w", pady=(6, 0))
        tipped(f1, ttk.Button, "Saves your options now. They are also saved when you close the program.",
               text="Save settings", command=self._save_config).grid(row=11, column=0, sticky="w", pady=(10, 0))
        if SAFE:                        # no clicking: only the reading tip stays
            c1.pack_forget()
            cr, fr_ = self._card(sl, "READING ITEMS")
            cr.pack(fill="x", pady=(0, 12))
            amd2 = ttk.Frame(fr_, style="Card.TFrame")
            amd2.grid(row=1, column=0, sticky="w")
            ttk.Label(amd2, style="Muted.TLabel", text=f"Tip: copy items with {COPY_NAME}."
                      ).pack(side="left")
            InfoIcon(amd2, "The copied text has each mod's name and tier. When they aren't in it, the program checks the numbers instead, "
                           "which works for most stats.").pack(side="left", padx=(6, 0))

        cc, fc = self._card(sr, "SCREEN CALIBRATION")
        cc.pack(fill="x", pady=(0, 12))
        try:
            sw, sh = (pyautogui.size() if pyautogui else (self.winfo_screenwidth(), self.winfo_screenheight()))
        except Exception:
            sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        self.cal_screen = (int(sw), int(sh))
        ttk.Label(fc, text=f"Screen {int(sw)} × {int(sh)}", style="TLabel").grid(row=1, column=0, sticky="w")
        ttk.Label(fc, text="Game UI scale %", style="Muted.TLabel").grid(row=1, column=1, sticky="e", padx=(16, 6))
        ttk.Spinbox(fc, textvariable=self.vars["calib_ui"], from_=50, to=150, increment=5, width=5).grid(
            row=1, column=2, sticky="w")
        cb_ = ttk.Frame(fc, style="Card.TFrame")
        cb_.grid(row=2, column=0, columnspan=3, sticky="w", pady=(10, 0))
        tipped(cb_, ttk.Button, "Sets every grid corner (inventory, stash, quad tab) and every orb position (Chaos spam, "
                                "Transmute & Augment, Waystone roller, Run route) and the Forgemaster's Bench from your "
                                "screen size. Orb positions are the Currency tab's slots, so open that tab before a run. "
                                "Your own picks are "
                                "replaced; you can still Pick any of them again.", text="Fill all positions",
               style="Accent.TButton", command=self.calibrate_all).pack(side="left")
        tipped(cb_, ttk.Button, "Shows dots where the positions are, over the game, for 5 seconds (open your "
                                "inventory and the Currency tab first).", text="Show positions",
               command=self.show_positions).pack(side="left", padx=(8, 0))
        self.cal_note = ttk.Label(fc, text="", style="Muted.TLabel", wraplength=grown(420), justify="left")
        self.cal_note.grid(row=3, column=0, columnspan=3, sticky="w", pady=(8, 0))

        if SAFE:
            cc.pack_forget()
        cpr, fpr = self._card(sl, "PROFILES")
        cpr.pack(fill="x", pady=(0, 12))
        fpr.columnconfigure(1, weight=1)
        ttk.Label(fpr, text="Save all your settings under a name (one per character or league) and switch "
                            "between them.", style="Muted.TLabel", wraplength=grown(440), justify="left").grid(
            row=1, column=0, columnspan=3, sticky="w")
        self.prof_var = tk.StringVar(value="")
        self.prof_box = ttk.Combobox(fpr, textvariable=self.prof_var, width=24, values=self._profiles())
        self.prof_box.grid(row=2, column=0, columnspan=2, sticky="w", pady=(8, 0))
        Tooltip(self.prof_box, "Type a new name to save, or pick one to load or delete.")
        pb = ttk.Frame(fpr, style="Card.TFrame")
        pb.grid(row=3, column=0, columnspan=3, sticky="w", pady=(8, 0))
        for text, cmd, tip in (("Save", self._prof_save, "Saves everything as this profile."),
                               ("Load", self._prof_load, "Switches to this profile: the program restarts with it."),
                               ("Delete", self._prof_delete, "Deletes this profile (your current settings stay).")):
            b = ttk.Button(pb, text=text, command=cmd, style="Accent.TButton" if text == "Load" else "TButton")
            b.pack(side="left", padx=(0, 8))
            Tooltip(b, tip)
        self.prof_note = ttk.Label(fpr, text="", style="Muted.TLabel")
        self.prof_note.grid(row=4, column=0, columnspan=3, sticky="w", pady=(6, 0))

        cu, fu = self._card(sr, "UPDATES")
        cu.pack(fill="x", pady=(0, 12))
        tipped(fu, ttk.Checkbutton, "When the program starts it asks GitHub whether there is a newer version. "
                                    "Nothing is downloaded unless you press Update.",
               text="Check for updates when the program starts", variable=self.vars["check_updates"],
               command=lambda: self._save_config(quiet=True)).grid(row=1, column=0, sticky="w")
        tipped(fu, ttk.Button, "Asks GitHub now.", text="Check for updates now",
               command=lambda: self.check_updates(quiet=False)).grid(row=2, column=0, sticky="w", pady=(8, 0))
        self.upd_lbl = ttk.Label(fu, text=f"You have version {APP_VERSION}.", style="Muted.TLabel")
        self.upd_lbl.grid(row=3, column=0, sticky="w", pady=(6, 0))

        cl, fl = self._card(page, "CRAFT LOG")
        if not SAFE:                    # it logs runs, and the Safe edition has none
            cl.pack(fill="x", pady=(0, 12))
        fl.columnconfigure(0, weight=1)
        tipped(fl, ttk.Checkbutton, "Every orb a run uses is written to craft_rolls.csv, and every run to "
                                    "craft_runs.csv, in the program's data folder.",
               text="Log every roll", variable=self.vars["craft_log"],
               command=lambda: (setattr(self.clog, "enabled", bool(self.vars["craft_log"].get())),
                                self._save_config(quiet=True))).grid(row=1, column=0, sticky="w")
        ttk.Label(fl, text="Real cost vs the estimate: uses per finished item from your own runs. More than 1.0x "
                           "means it cost more than estimated.", style="Muted.TLabel", wraplength=grown(640),
                  justify="left").grid(row=2, column=0, sticky="w", pady=(6, 6))
        cols = (("tool", "Tool", 120), ("item_class", "Item type", 110), ("goal", "Goal", 230), ("runs", "Runs", 52),
                ("hits", "Hits", 40), ("uses", "Uses", 54), ("per_hit", "Per hit", 70),
                ("estimate", "Estimate", 70), ("ratio", "Ratio", 56))
        tv = ttk.Treeview(fl, columns=[c[0] for c in cols], show="headings", height=5)
        for key, title, width in cols:
            tv.heading(key, text=title)
            tv.column(key, width=round(width * ui_scale(self)), stretch=key == "goal", anchor="w")
        tv.grid(row=3, column=0, sticky="ew")
        self.clog_tree, self.clog_cols = tv, cols
        bar = ttk.Frame(fl, style="Card.TFrame")
        bar.grid(row=4, column=0, sticky="w", pady=(8, 0))
        for text, tip, cmd in (("Refresh", "Reads the log again.", self._clog_refresh),
                               ("Copy summary", "Copies this table (tab-separated, for a spreadsheet).",
                                self._clog_copy),
                               ("Export mod counts", "Writes craft_mod_counts.csv: how often each mod was rolled, "
                                "per item type and currency. Raw material for better roll weights.",
                                self._clog_export),
                               ("Open folder", "Opens the data folder with the log files.", self._clog_open),
                               ("Clear log", "Deletes the log files.", self._clog_clear)):
            b = ttk.Button(bar, text=text, command=cmd)
            b.pack(side="left", padx=(0, 8))
            Tooltip(b, tip)
        self.after(500, self._clog_refresh)

        if SAFE:
            cv, fv = self._card(sr, "VOICE")
            cv.pack(fill="x", pady=(0, 12))
            tipped(fv, ttk.Checkbutton, "With the live helper open, copy your item in the game (" + COPY_NAME + "): the app says what "
                                        "changed and which orb comes next. Copy an orb or omen, and it says whether it's the right one.",
                   text="Say the result out loud", variable=self.vars["voice_on"],
                   command=lambda: self._save_config(quiet=True)).grid(row=1, column=0, columnspan=3, sticky="w")
            ttk.Label(fv, text="Volume (0 to 100)", style="TLabel").grid(row=2, column=0, sticky="w", pady=(8, 0))
            ttk.Spinbox(fv, from_=0, to=100, increment=10, width=6, textvariable=self.vars["voice_volume"]).grid(
                row=2, column=1, sticky="w", padx=(12, 0), pady=(8, 0))
            tipped(fv, ttk.Button, f"Says one sentence. It's the voice {DK.words()['os']} already has: nothing is downloaded.", text="Test voice",
                   command=self._voice_test).grid(row=2, column=2, sticky="w", padx=(12, 0), pady=(8, 0))
            self.voice_note = ttk.Label(fv, text="", style="Muted.TLabel", wraplength=grown(330), justify="left")
            self.voice_note.grid(row=3, column=0, columnspan=3, sticky="w", pady=(6, 0))

        ca, fa = self._card(sr, "ALERTS")
        ca.pack(fill="x", pady=(0, 12))
        lw = ttk.Label(fa, text="When a run ends", style="TLabel")
        lw.grid(row=1, column=0, sticky="w")
        cb = ttk.Combobox(fa, textvariable=self.vars["alert_when"], values=("Hits only", "Hits and stops"),
                          state="readonly", width=16)
        cb.grid(row=1, column=1, sticky="w", padx=(12, 0))
        if SAFE:                        # no runs: the alerts are for buyers and My shop
            lw.grid_remove()
            cb.grid_remove()
        Tooltip(cb, "Hits only: a roll or route hit, or a scan found keepers. Hits and stops: also when a run stops "
                    "by itself (out of currency, an error, the limit). Never when you stop it.")
        tipped(fa, ttk.Checkbutton, "A short sound.", text="Sound",
               variable=self.vars["alert_sound"]).grid(row=2, column=0, sticky="w", pady=(6, 0))
        tipped(fa, ttk.Checkbutton, "A Windows notification in the corner of the screen. While a full-screen "
                                    "game runs, Windows' Do not disturb may keep it out of sight: it still waits "
                                    "in the notification centre (Windows key + N)." if IS_WIN else
                                    "A notification in the corner of the screen. While a full-screen game runs it can stay out of sight.",
               text=DK.words()["note"], variable=self.vars["alert_toast"]).grid(row=2, column=1, sticky="w",
                                                                                   padx=(12, 0), pady=(6, 0))
        ttk.Label(fa, text="Discord webhook", style="TLabel").grid(row=3, column=0, sticky="w", pady=(8, 0))
        de = ttk.Entry(fa, textvariable=self.vars["alert_discord"], width=34, show="•")
        de.grid(row=3, column=1, columnspan=2, sticky="w", padx=(12, 0), pady=(8, 0))
        Tooltip(de, "Optional. In Discord: Server settings > Integrations > Webhooks > New webhook > Copy webhook "
                    "URL, and paste it here. Messages go to that channel, e.g. to your phone. Kept only on this PC.")
        tipped(fa, ttk.Button, "Sends a test alert with the options above.", text="Test alert",
               command=self.test_alert).grid(row=4, column=0, sticky="w", pady=(10, 0))
        self.alert_msg_lbl = ttk.Label(fa, text="", style="Muted.TLabel", wraplength=grown(330), justify="left")
        self.alert_msg_lbl.grid(row=4, column=1, columnspan=2, sticky="w", padx=(12, 0), pady=(10, 0))

        cp, fp = self._card(sl, "SOMETHING WRONG?")
        cp.pack(fill="x", pady=(0, 12))
        self._fit_wrap(ttk.Label(fp, text="Copies a report (no passwords or webhooks) and opens a GitHub issue: "
                                          "describe what happened and paste the report under it.",
                                 style="Muted.TLabel", wraplength=grown(300), justify="left")
                       ).grid(row=1, column=0, columnspan=2, sticky="w")
        tipped(fp, ttk.Button, "Copies the report and opens GitHub. The report is also saved as "
                               "problem_report.txt in the program's data folder.",
               text="Report a problem", command=self.report_problem).grid(row=2, column=0, sticky="w", pady=(8, 0))

        c2, f2 = self._card(sr, "PLEASE NOTE")
        c2.pack(fill="x")
        self._fit_wrap(ttk.Label(f2, text=SAFE_NOTE if SAFE else RISK_NOTE, style="Muted.TLabel", wraplength=grown(300),
                                 justify="left")).grid(row=1, column=0, sticky="w")
        self._fit_wrap(ttk.Label(f2, text=GGG_NOTICE, style="Muted.TLabel", wraplength=grown(300), justify="left")
                       ).grid(row=3, column=0, sticky="w", pady=(8, 0))
        self._fit_wrap(ttk.Label(f2, text=("Roll weights: " + self.pool.weight_source + ". PoE2's game files don't "
                                           "hold the real weights, so every odds and cost figure is an estimate.")
                                 if self.pool.weight_source else
                                 "Odds count every allowed tier as equally likely: a best case.",
                                 style="Muted.TLabel", wraplength=grown(300), justify="left")
                       ).grid(row=2, column=0, sticky="w", pady=(8, 0))

    # ---------- target stats ----------
    def _refresh_targets(self):
        for w in self.target_box.winfo_children():
            w.destroy()
        cls = self.vars["item_class"].get()
        self.class_lbl.config(text=self._class_base_text(cls, self.vars["est_variant"].get())
                              + (f"  ·  {self._rune(cls)}" if self._rune(cls) else "") + self._cost_basis()
                              if (cls and self.targets) else "No stats chosen yet")
        for t in self.targets:
            fam = t.family
            row = tk.Frame(self.target_box, bg=CARD)
            row.pack(fill="x", pady=2)
            t1 = t.tiers == ("T1",)
            tk.Label(row, text="T1" if t1 else "T1/T2", bg=ACCENT if t1 else BORDER, fg="#14161a" if t1 else TEXT,
                     font=("Segoe UI Semibold", 9), width=6).pack(side="left", padx=(0, 8))
            affix_tag(row, fam.affix).pack(side="left")
            rng = range_text(fam.text("T1")) if t1 else f"{range_text(fam.text('T2'))}  to  {range_text(fam.text('T1'))}"
            tk.Label(row, text=fam.label(), bg=CARD, fg=TEXT, font=("Segoe UI", 10), anchor="w").pack(side="left")
            tk.Label(row, text=rng, bg=CARD, fg=MUTED, font=("Segoe UI", 9), anchor="w").pack(side="left", padx=(10, 0))
        n = self.need_max()
        self.need_box.config(values=[str(i) for i in range(1, n + 1)])
        need = self._num("need", 1, n)
        self.vars["need"].set(need)
        self.need_lbl.config(text=f"of {max(1, len(self.targets))}")

    def _cost_basis(self):
        """What the cost of the picked stats goes by, beside the base: the item level and the fractured mod."""
        frac = self.fractured_spec()
        if isinstance(frac, tuple):
            fam = self.affixes.family(self.vars["item_class"].get(), *frac)
            frac = f"  ·  fractured: {fam.label() if fam else frac[1]}"
        else:
            frac = f"  ·  a {frac.lower()} is fractured" if frac in ("Prefix", "Suffix") else ""
        return f"  ·  item level {self._num('est_ilvl', 1, 100)}{frac}"

    def refresh_cost(self, *pages):
        """The costs on the roller pages ("chaos", "ta", or both) again, after a change of something they share: the item
        level, the fractured mod, the kind of orb or the prices."""
        if "chaos" in (pages or ("chaos",)):
            self._refresh_targets()
            self.update_estimate()
            self.rx_refresh("chaos")
        if "ta" in (pages or ("ta",)):
            self.ta_update_estimate()

    def _class_base_text(self, cls, variant):
        """'Body Armours  ·  Evasion (Dex)', or just the item type when it has one base."""
        if variant in self.pool.variants(cls):
            g = self.pool.group(cls, variant)
            return f"{cls}  ·  {variant}" + (f" ({g})" if g and g != "Standard" else "")
        return cls

    def open_picker(self, mode="chaos"):
        if getattr(self, "picker", None) and self.picker.winfo_exists():
            if self.picker.mode == mode:
                self.picker.lift()
                return
            self.picker.close()
        self.picker = StatPicker(self, mode)

    def set_targets(self, cls, targets, variant=None, estimate=None):
        self.vars["item_class"].set(cls)
        self.targets = list(targets)[:MAX_TARGETS]
        if variant is not None:
            self.vars["est_variant"].set(variant)
        self._refresh_targets()
        self._save_config(quiet=True)
        if self.targets:
            self._log(f"Target stats for {cls}: " + "; ".join(t.describe() for t in self.targets), ACCENT)
        self.update_estimate() if not estimate else self._take_estimate(estimate)
        self._pl_show_target()

    def _take_estimate(self, res):
        """The cost the stats window worked out for exactly these stats: nothing to work out again."""
        self._est_seq = self.__dict__.get("_est_seq", 0) + 1          # one still running is for older stats
        cls = self.vars["item_class"].get()
        base = self.vars["est_variant"].get()
        self._est_weighted = self.pool.is_weighted(cls, base)
        self._est_frac = self.picked_fracture(self.pool.with_rune(cls, base, self._rune(cls)) or {}, self.targets,
                                              self.fractured_spec(), self._num("est_ilvl", 1, 100))
        self._show_estimate(res)

    def chaos_min_level(self):
        return AX.CHAOS_TIERS.get(self.vars["est_chaos_tier"].get(), 0)

    def chaos_name(self):
        t = self.vars["est_chaos_tier"].get()
        return "Chaos" if t not in ("Greater", "Perfect") else f"{t} Chaos"

    def chaos_money(self, orbs, hits=600, short=False):
        """'x Divine · y Exalted' for this many Chaos Orbs of the chosen tier, or '' without a price, and how old the prices
        are when they aren't fresh. hits: how many simulated hits the number of orbs comes from (AX.about). short: only
        the Divine Orbs."""
        def num(k):
            try:
                return AX.number(self.vars[k].get())
            except Exception:
                return 0.0
        cpd, epc = num("chaos_per_div"), num("ex_per_chaos")
        tier = self.vars["est_chaos_tier"].get()
        if tier in ("Greater", "Perfect"):
            try:
                prices = json.loads(self.vars["orb_prices"].get() or "{}")
            except Exception:
                prices = {}
            each_div = prices.get(f"{tier.lower()} chaos orb")
            if not each_div:
                return ""
        else:
            if cpd <= 0:
                return ""
            each_div = 1 / cpd
        div = orbs * each_div
        parts = [(f"{div:,.1f}" if div < 100 else f"{AX.about(div, hits):,}") + " Divine"]
        if cpd > 0 and epc > 0 and not short:
            parts.append(f"{AX.about(div * cpd * epc, hits):,} Exalted")
        note = self._price_note(*([f"{tier} chaos orb"] if tier in ("Greater", "Perfect") else []))
        return "  ·  ".join(parts) + (f" ({note})" if note else "")

    def fractured_spec(self):
        """est_fractured as simulate() takes it: 'None', 'Prefix', 'Suffix' or (affix, family)."""
        v = self.vars["est_fractured"].get() or "None"
        if "|" in v:
            kind, fam = v.split("|", 1)
            return (kind, fam)
        return v if v in ("Prefix", "Suffix") else "None"

    @staticmethod
    def picked_fracture(pool, targets, fractured, ilvl):
        """The picked stat that is also the fractured one, or None. The item has it, so it counts as one of the stats."""
        if not isinstance(fractured, tuple):
            return None
        there = {m[1] for m in pool.get(fractured[0].lower(), []) if m[0] == fractured[1] and m[2] <= ilvl and m[3] > 0}
        return next((t for t in targets if (t.family.affix, t.family.family) == fractured and AX.target_ids(t) & there), None)

    def cant_happen(self, pool, targets, need, fractured, slots, ilvl, floor):
        """Why `need` of these stats can't be on one item, or "": with this fractured mod (fractured_spec), these prefix and
        suffix places, at this item level, with a Chaos Orb that adds mods of at least level `floor`."""
        kind, family = fractured if isinstance(fractured, tuple) else (fractured, None)
        side = kind == "Suffix"
        left = (slots[0] - (kind == "Prefix"), slots[1] - side) if kind in ("Prefix", "Suffix") else slots
        blocked = AX.blocked_by_fracture(pool, targets, kind, family) if family else []
        rest = [t for t in targets if t not in blocked]
        has = self.picked_fracture(pool, targets, fractured, ilvl)
        if has:
            need -= 1
            if need < 1:
                return f"The item has your fractured stat already (if it is {' or '.join(has.tiers)}), and it is one of these" + (
                    ". Set Stop at to 2 for one more of them, or take it off the list." if rest else ": nothing to roll for.")
        rolls = {m[1] for k in ("prefix", "suffix") for m in AX.eligible(pool.get(k, []), ilvl, floor)}
        can = [t for t in rest if AX.target_ids(t) & rolls]
        if most_at_once(can, left, self.pool) >= need:
            return ""
        if most_at_once(rest, left, self.pool) >= need:              # there is room, but some of them can't roll
            level = {m[1]: m[2] for k in ("prefix", "suffix") for m in pool.get(k, []) if m[3] > 0}
            needs = [(t, min((level[i] for i in AX.target_ids(t) if i in level), default=0)) for t in rest if t not in can]
            low = [f"{' or '.join(t.tiers)} {t.family.label()} needs {n}" for t, n in needs if n > ilvl]
            never = [t.family.label() for t, n in needs if not n]
            return " ".join([f"Can't roll on this base: {', '.join(never)}."] * bool(never)
                            + [f"Can't happen at item level {ilvl}: {', '.join(low)}."] * bool(low))
        if blocked:
            return ("Your fractured mod blocks " + ", ".join(t.family.label() for t in blocked)
                    + ": it can't roll while that mod is on the item.")
        if left == slots:
            return ""
        n = left[side]
        return (f"Can't happen: the fractured {kind.lower()} leaves {n or 'no'} {kind.lower()} place{'s' if n != 1 else ''}. Is "
                "nothing fractured? Set \"Fractured\" to None in the stats window.")

    def update_estimate(self):
        """Works out the roll cost for the chosen stats in the background and shows it on the main tab."""
        self._est_seq = seq = self.__dict__.get("_est_seq", 0) + 1
        self._est_mean = self._est_res = None
        self.est_tip.text = ""
        if not self.targets:
            self.est_lbl.config(text="")
            return
        cls = self.targets[0].family.cls
        rune = self._rune(cls)
        variant = self.vars["est_variant"].get()
        if variant not in self.pool.variants(cls):
            variant = self.pool.best_variant(cls, self.targets, rune)
        pool = self.pool.with_rune(cls, variant, rune) or {}
        self._est_weighted = self.pool.is_weighted(cls, variant)
        targets, need = list(self.targets), self._num("need", 1, self.need_max())
        ilvl, fr, room = self._num("est_ilvl", 1, 100), self.fractured_spec(), self.pool.slots(cls, variant)
        floor = self.chaos_min_level()
        self._est_frac = self.picked_fracture(pool, targets, fr, ilvl)
        why = self.cant_happen(pool, targets, need, fr, room, ilvl, floor)
        if why:
            self.est_lbl.config(text=why, fg=RED)
            return
        self.est_lbl.config(text="Working out the cost...", fg=ACCENT)

        def work():
            try:
                res = AX.summarize(AX.simulate(pool, targets, need, ilvl, fr, trials=600, max_rolls=COST_ORBS,
                                               min_level=floor, budget=COST_ORBS, room=room,
                                               stop=lambda: seq != self._est_seq))
            except Exception:
                res = None
            self.after(0, lambda: seq == self._est_seq and self._show_estimate(res))
        threading.Thread(target=work, daemon=True).start()

    def _show_estimate(self, res):
        w = getattr(self, "_est_weighted", False)
        self._est_mean = res["mean"] if res and w else None      # a best case is no average to be lucky against
        self._est_res = res if res and w else None
        self.est_lbl.config(fg=ACCENT if res else RED)
        if not res:
            self.est_lbl.config(text="Can't roll on this base at this item level.")
            return
        if res["mean"] is None:
            self.est_lbl.config(text=self.chaos_more_than(res["floor"]))
            self.est_tip.text = RARE_GOAL + " " + (WEIGHTED_NOTE if w else WEIGHT_WARN)
            return
        n = lambda x: f"{AX.about(x, res['hits']):,}"
        parts = [(f"≈ {n(res['mean'])} {self.chaos_name()}" if w else f"Best case {n(res['mean'])}+ {self.chaos_name()}")
                 + " (estimate)", f"9 in 10 within {n(res['p90'])}"]
        money = self.chaos_money(res["mean"], res["hits"])
        if money:
            parts.append(money)
        if self._est_frac:
            parts.append(f"your fractured {self._est_frac.family.label()} counts as one if it is {' or '.join(self._est_frac.tiers)}")
        self.est_lbl.config(text="  ·  ".join(parts))
        self.est_tip.text = (f"Average from simulated rolls. Half the time within {n(res['median'])}, "
                              f"9 in 10 within {n(res['p90'])}. " + (WEIGHTED_NOTE if w else WEIGHT_WARN))

    def chaos_more_than(self, floor):
        """For a goal too rare to give an average: 'More than 280,000 Chaos  ·  more than 5,600 Divine'."""
        floor = float(f"{floor:.1e}")                       # two digits are all this is good for
        money = self.chaos_money(floor, short=True)
        return f"More than {floor:,.0f} {self.chaos_name()}" + (f"  ·  more than {money}" if money else "")

    # =====================================================================
    # Transmute & Augment tab
    # =====================================================================
    CELL = {"off": "#0e1013", "sel": SELECT, "work": ACCENT, "hit": GREEN, "miss": "#5c3434", "skip": "#5a606c",
            "empty": "#1c1f26"}

    def _build_ta_tab(self):
        root = self._tab("Transmute & Augment")
        root.columnconfigure(0, weight=0)
        root.columnconfigure(1, weight=1)
        root.rowconfigure(1, weight=1)
        head = tk.Frame(root, bg=BG)
        head.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 14))
        self._head(head, "Transmute & Augment", "Turn normal bases magic until one has your stats.")

        left = tk.Frame(root, bg=BG)
        left.grid(row=1, column=0, sticky="ns", padx=(0, 14))

        c0, f0 = self._card(left, "WHERE ARE THE BASES")
        c0.pack(fill="x", pady=(0, 12))
        for i, (key, text) in enumerate(TA_MODES):
            ttk.Radiobutton(f0, text=text, value=key, variable=self.vars["ta_mode"],
                            command=self._ta_mode_changed).grid(row=1 + i // 2, column=i % 2, sticky="w", padx=(0, 14))

        c1, self.ta_pos_frame = self._card(left, "SCREEN POSITIONS")
        c1.pack(fill="x", pady=(0, 12))

        c2, f2 = self._card(left, "ORBS")
        c2.pack(fill="x", pady=(0, 12))
        tiers = ["Orb", "Greater", "Perfect"]
        for r, (label, key, tip) in enumerate((
                ("Transmutation", "ta_trans_tier", "Greater = mods of level 44 or higher, Perfect = 70 or higher "
                                                   "(a mod type's top tier always counts)."),
                ("Augmentation", "ta_aug_tier", "Greater = mods of level 44 or higher, Perfect = 70 or higher."))):
            ttk.Label(f2, text=label).grid(row=1 + r, column=0, sticky="w", pady=3)
            cb = ttk.Combobox(f2, textvariable=self.vars[key], values=tiers, state="readonly", width=9)
            cb.grid(row=1 + r, column=1, sticky="w", padx=(12, 0))
            cb.bind("<<ComboboxSelected>>", lambda e: self.ta_update_estimate())
            Tooltip(cb, tip)
        ck = ttk.Checkbutton(f2, text="Use Augmentation when it can help", variable=self.vars["ta_use_aug"],
                             command=self.ta_update_estimate)
        ck.grid(row=3, column=0, columnspan=2, sticky="w", pady=(6, 0))
        Tooltip(ck, "After the Transmute, add a second mod with an Augmentation. Skipped when it can't complete "
                    "your stats (for example the open slot is the wrong kind), so no orb is wasted.")

        c3, f3 = self._card(left, "LIMITS")
        c3.pack(fill="x", pady=(0, 12))
        self._spin_row(f3, 1, "Max bases", "ta_max_bases", 1, 600, 1, "The run stops after crafting this many bases.")
        ttk.Label(f3, text="On a hit").grid(row=2, column=0, sticky="w", pady=3)
        cb = ttk.Combobox(f3, textvariable=self.vars["ta_on_hit"], values=["Stop", "Keep going"], state="readonly",
                          width=11)
        cb.grid(row=2, column=2, columnspan=5, sticky="e", padx=(20, 0))
        Tooltip(cb, "Stop at the first base that hits, or keep going and mark every hit on the grid.")

        ctl = tk.Frame(left, bg=BG)
        ctl.pack(fill="x")
        v = {}
        v["start_btn"] = ttk.Button(ctl, text=f"▶ Start ({hk_show(HOTKEYS['start'])})", style="Start.TButton",
                                    command=lambda: self.start(kind="ta"))
        v["start_btn"].pack(side="left", fill="x", expand=True, padx=(0, 5))
        v["pause_btn"] = ttk.Button(ctl, text=f"Pause ({hk_show(HOTKEYS['pause'])})", style="Pause.TButton",
                                    command=self.toggle_pause, state="disabled")
        v["pause_btn"].pack(side="left", fill="x", expand=True, padx=(0, 5))
        v["stop_btn"] = ttk.Button(ctl, text=f"■ Stop ({hk_show(HOTKEYS['stop'])})", style="Stop.TButton",
                                   command=self.stop, state="disabled")
        v["stop_btn"].pack(side="left", fill="x", expand=True)
        diag = tk.Frame(left, bg=BG)
        diag.pack(fill="x", pady=(8, 0))
        for i, (text, tip, cmd) in enumerate((
                ("Test positions", "Moves the mouse over the orbs and the base area. No clicks.", self.ta_test_positions),
                ("Test read", "Copies the first chosen base and shows which of your stats it has.", self.ta_test_read),
                ("Copy log", "Copies the log to your clipboard.", self.copy_log),
                ("Save", "Saves positions, stats and options. Also saved when you close.", self._save_config))):
            b = ttk.Button(diag, text=text, command=cmd)
            b.grid(row=i // 2, column=i % 2, sticky="ew", padx=(0, 6) if i % 2 == 0 else 0, pady=(0, 6))
            Tooltip(b, tip)
        diag.columnconfigure(0, weight=1)
        diag.columnconfigure(1, weight=1)

        right = tk.Frame(root, bg=BG)
        right.grid(row=1, column=1, sticky="nsew")
        right.columnconfigure(0, weight=1)
        right.rowconfigure(3, weight=1)

        # target stats
        c4, f4 = self._card(right, "TARGET STATS")
        c4.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        f4.columnconfigure(0, weight=1)
        self.rxg["ta"] = RegexGoal(self, f4, "ta")
        f4 = self.rxg["ta"].stats
        self.ta_class_lbl = tk.Label(f4, text="", bg=CARD, fg=TEXT, font=("Segoe UI Semibold", 11), anchor="w")
        self.ta_class_lbl.grid(row=1, column=0, columnspan=3, sticky="w")
        self.ta_target_box = tk.Frame(f4, bg=CARD)
        self.ta_target_box.grid(row=2, column=0, columnspan=3, sticky="ew", pady=(6, 4))
        self.ta_est_lbl = tk.Label(f4, text="", bg=CARD, fg=ACCENT, font=("Segoe UI Semibold", 10), anchor="w")
        self.ta_est_lbl.config(justify="left")
        self.ta_est_lbl.grid(row=3, column=0, columnspan=3, sticky="w", pady=(2, 10))
        self._fit_wrap(self.ta_est_lbl)
        self.ta_est_tip = Tooltip(self.ta_est_lbl, "")
        brow = ttk.Frame(f4, style="Card.TFrame")
        brow.grid(row=4, column=0, columnspan=3, sticky="ew")
        b = ttk.Button(brow, text="Choose stats...", style="Accent.TButton", command=lambda: self.open_picker("ta"))
        b.pack(side="left")
        Tooltip(b, "The T1/T2 list for your item type, with odds per base. Pick 1 to 10 stats.")
        nrow = ttk.Frame(brow, style="Card.TFrame")
        nrow.pack(side="right")
        ttk.Label(nrow, text="Stop at", style="Muted.TLabel").pack(side="left", padx=(0, 6))
        self.ta_need_box = ttk.Combobox(nrow, width=3, state="readonly", textvariable=self.vars["ta_need"])
        self.ta_need_box.pack(side="left")
        self.ta_need_box.bind("<<ComboboxSelected>>", lambda e: (self._ta_refresh_targets(), self.ta_update_estimate()))
        self.ta_need_lbl = ttk.Label(nrow, text="", style="Muted.TLabel")
        self.ta_need_lbl.pack(side="left", padx=(6, 0))
        Tooltip(self.ta_need_box, "A magic item has 1 prefix and 1 suffix, so at most 2 of your stats can be on it.")

        # base grid
        self.ta_grid_card, gf = self._card(right, "BASES")
        self.ta_grid_card.grid(row=1, column=0, sticky="ew", pady=(0, 12))
        self.ta_canvas = tk.Canvas(gf, bg=FIELD, highlightthickness=0, width=10, height=10)
        self.ta_canvas.grid(row=1, column=0, rowspan=3, sticky="w")
        legend = ttk.Frame(gf, style="Card.TFrame")
        legend.grid(row=1, column=1, sticky="nw", padx=(16, 0))
        for name, key in (("Selected", "sel"), ("Working", "work"), ("Hit", "hit"), ("Miss", "miss"),
                          ("Skipped", "skip"), ("Not used", "off")):
            row = ttk.Frame(legend, style="Card.TFrame")
            row.pack(anchor="w", pady=1)
            tk.Label(row, bg=self.CELL[key], width=2).pack(side="left", padx=(0, 6))
            ttk.Label(row, text=name, style="Muted.TLabel").pack(side="left")
        brow2 = ttk.Frame(gf, style="Card.TFrame")
        brow2.grid(row=2, column=1, sticky="sw", padx=(16, 0), pady=(8, 0))
        ttk.Button(brow2, text="All", width=5, command=lambda: self._ta_select_all(True)).pack(side="left")
        ttk.Button(brow2, text="None", width=5, command=lambda: self._ta_select_all(False)).pack(side="left", padx=(6, 0))
        self.ta_sel_lbl = ttk.Label(gf, text="", style="Muted.TLabel")
        self.ta_sel_lbl.grid(row=4, column=0, columnspan=2, sticky="w", pady=(6, 0))
        Tooltip(self.ta_canvas, "Left-drag to choose the cells that hold bases, right-drag to remove cells. "
                                "A base bigger than one cell is crafted once.")
        for ev, add in (("<ButtonPress-1>", True), ("<ButtonPress-3>", False)):
            self.ta_canvas.bind(ev, lambda e, a=add: self._ta_press(e, a))
        for ev in ("<B1-Motion>", "<B3-Motion>"):
            self.ta_canvas.bind(ev, self._ta_drag)

        v.update(self._status_card(right, 2, ("Bases", "Hits", "Transmutes", "Augments")))
        v.update(self._log_card(right, 3))
        self.views["ta"] = v
        self.ta_stats = {"bases": 0, "hits": 0, "trans": 0, "augs": 0}
        self.ta_cell_state = {}
        self._ta_mode_changed(first=True)
        self._ta_refresh_targets()

    # ---------- positions and grid ----------
    def _ta_mode_changed(self, first=False):
        mode = self.vars["ta_mode"].get()
        f = self.ta_pos_frame
        for w in f.grid_slaves():
            if int(w.grid_info().get("row", 0)) > 0:
                w.destroy()
        stacks = TA_STACKS if mode in ("stash", "quad") else 1
        row = 1
        for kind, name in (("trans", "Transmutation"), ("aug", "Augmentation")):
            for i in range(1, stacks + 1):
                xk, yk = stack_keys(kind, i)
                label = name if stacks == 1 else f"{name} {i}"
                tip = (f"Your Orbs of {name}." if stacks == 1 else
                       f"Stack {i} of your Orbs of {name} (in your inventory). When a stack runs out the next one "
                       "is used. Leave unused stacks at 0, 0.")
                self._pos_row(f, row, label, xk, yk, tip)
                row += 1
        if mode == "single":
            self._pos_row(f, row, "Base", "ta_item_x", "ta_item_y", "The normal base you are crafting.")
            self.ta_grid_card.grid_remove()
        else:
            name = dict(TA_MODES)[mode].lower()
            self._pos_row(f, row, "Top-left cell", f"{mode}_x1", f"{mode}_y1",
                          f"The centre of the top-left cell of your {name}.")
            self._pos_row(f, row + 1, "Bottom-right", f"{mode}_x2", f"{mode}_y2",
                          f"The centre of the bottom-right cell of your {name}.")
            self.ta_grid_card.grid()
            self._ta_draw_grid()
        if stacks > 1:
            ttk.Label(f, text="Unused stacks: leave at 0, 0.", style="Muted.TLabel").grid(
                row=row + 2, column=0, columnspan=7, sticky="w", pady=(6, 0))
        if not first:
            self._save_config(quiet=True)

    def _ta_area(self):
        mode = self.vars["ta_mode"].get()
        return mode if mode in TA_GRIDS else None

    def _ta_selected(self, area=None):
        area = area or self._ta_area()
        cols, rows = TA_GRIDS[area]
        cells = self.ta_cells.get(area)
        if cells is None:
            cells = self.ta_cells[area] = {(r, c) for r in range(rows) for c in range(cols)}
        return cells

    def _ta_draw_grid(self):
        area = self._ta_area()
        if not area:
            return
        cols, rows = TA_GRIDS[area]
        size = {"inventory": 26, "stash": 20, "quad": 11}[area]
        gap = 2 if area != "quad" else 1
        cv = self.ta_canvas
        cv.delete("all")
        cv.config(width=cols * (size + gap) + gap, height=rows * (size + gap) + gap)
        self.ta_geom = (size, gap, cols, rows)
        self.ta_rects = {}
        sel = self._ta_selected(area)
        for r in range(rows):
            for c in range(cols):
                x, y = gap + c * (size + gap), gap + r * (size + gap)
                st = self.ta_cell_state.get((r, c)) or ("sel" if (r, c) in sel else "off")
                self.ta_rects[(r, c)] = cv.create_rectangle(x, y, x + size, y + size, fill=self.CELL[st], outline="")
        self.ta_sel_lbl.config(text=f"{len(sel)} of {cols * rows} cells chosen")

    def _ta_cell_at(self, e):
        size, gap, cols, rows = self.ta_geom
        c, r = int((e.x - gap) // (size + gap)), int((e.y - gap) // (size + gap))
        return (r, c) if 0 <= r < rows and 0 <= c < cols else None

    def _ta_press(self, e, add):
        if self._running():
            return
        self.ta_cell_state = {}
        self._ta_drag_add = add
        self._ta_drag(e)

    def _ta_drag(self, e):
        if self._running() or not self._ta_area():
            return
        cell = self._ta_cell_at(e)
        if not cell:
            return
        sel = self._ta_selected()
        (sel.add if self._ta_drag_add else sel.discard)(cell)
        self.ta_canvas.itemconfig(self.ta_rects[cell], fill=self.CELL["sel" if cell in sel else "off"])
        cols, rows = TA_GRIDS[self._ta_area()]
        self.ta_sel_lbl.config(text=f"{len(sel)} of {cols * rows} cells chosen")

    def _ta_select_all(self, on):
        area = self._ta_area()
        if not area or self._running():
            return
        cols, rows = TA_GRIDS[area]
        self.ta_cells[area] = {(r, c) for r in range(rows) for c in range(cols)} if on else set()
        self.ta_cell_state = {}
        self._ta_draw_grid()

    def _ta_set_cell(self, r, c, state):
        self.ta_cell_state[(r, c)] = state
        rect = getattr(self, "ta_rects", {}).get((r, c))
        if rect:
            self.ta_canvas.itemconfig(rect, fill=self.CELL.get(state, self.CELL["sel"]))

    def _ta_cells_xy(self):
        """[(row, col, x, y)] of the chosen cells, top row first."""
        mode = self.vars["ta_mode"].get()
        if mode == "single":
            return [(0, 0, self._num("ta_item_x"), self._num("ta_item_y"))]
        cols, rows = TA_GRIDS[mode]
        x1, y1, x2, y2 = (self._num(f"{mode}_{k}") for k in ("x1", "y1", "x2", "y2"))
        px = (x2 - x1) / (cols - 1) if cols > 1 else 0
        py = (y2 - y1) / (rows - 1) if rows > 1 else 0
        return [(r, c, int(round(x1 + c * px)), int(round(y1 + r * py)))
                for r in range(rows) for c in range(cols) if (r, c) in self._ta_selected(mode)]

    # ---------- target stats ----------
    def _ta_refresh_targets(self):
        box = self.ta_target_box
        for w in box.winfo_children():
            w.destroy()
        cls = self.vars["ta_item_class"].get()
        self.ta_class_lbl.config(text=self._class_base_text(cls, self.vars["ta_variant"].get())
                                 if (cls and self.ta_targets) else "No stats chosen yet")
        for t in self.ta_targets:
            fam = t.family
            row = tk.Frame(box, bg=CARD)
            row.pack(fill="x", pady=2)
            t1 = t.tiers == ("T1",)
            tk.Label(row, text="T1" if t1 else "T1/T2", bg=ACCENT if t1 else BORDER, fg="#14161a" if t1 else TEXT,
                     font=("Segoe UI Semibold", 9), width=6).pack(side="left", padx=(0, 8))
            affix_tag(row, fam.affix).pack(side="left")
            rng = range_text(fam.text("T1")) if t1 else f"{range_text(fam.text('T2'))}  to  {range_text(fam.text('T1'))}"
            tk.Label(row, text=fam.label(), bg=CARD, fg=TEXT, font=("Segoe UI", 10), anchor="w").pack(side="left")
            tk.Label(row, text=rng, bg=CARD, fg=MUTED, font=("Segoe UI", 9), anchor="w").pack(side="left", padx=(10, 0))
        n = self.need_max("ta")
        self.ta_need_box.config(values=[str(i) for i in range(1, n + 1)])
        self.vars["ta_need"].set(self._num("ta_need", 1, n))
        self.ta_need_lbl.config(text=f"of {len(self.ta_targets) or 1}")

    def ta_odds(self, targets=None, need=None, variant=None, ilvl=None):
        targets = self.ta_targets if targets is None else targets
        if not targets:
            return None
        cls = targets[0].family.cls
        variant = variant or self.vars["ta_variant"].get()
        if variant not in self.pool.variants(cls):
            variant = self.pool.best_variant(cls, targets)
        pool = self.pool.data.get(cls, {}).get(variant) or {}
        need = need or self._num("ta_need", 1, max_need(targets, 1, self.pool))
        res = AX.transaug_odds(pool, targets, need, ilvl or self._num("est_ilvl", 1, 100),
                               AX.ORB_TIERS.get(self.vars["ta_trans_tier"].get(), 0),
                               AX.ORB_TIERS.get(self.vars["ta_aug_tier"].get(), 0),
                               bool(self.vars["ta_use_aug"].get()))
        if res is not None:
            res["weighted"] = self.pool.is_weighted(cls, variant)
        return res

    def orb_price(self, kind, tier):
        """Price of one orb in Divine Orbs, from the last poe.ninja fetch, or None."""
        try:
            prices = json.loads(self.vars["orb_prices"].get() or "{}")
        except Exception:
            prices = {}
        return prices.get(AX.orb_name(kind, tier))

    def ta_cost_text(self, odds, least=False):
        """The cost per hit in words. least: there is more to the goal than the app knows, so it's no better than this."""
        if not odds or not odds["p"]:
            return "Can't roll on this base with these orbs."
        bases = 1 / odds["p"]
        augs = odds["augs"] / odds["p"]
        first = f"{'At best ' if least else ''}1 hit per ≈ {bases:,.0f} bases" if odds.get("weighted") else \
            f"Best case: 1 hit per {bases:,.0f}+ bases"
        if odds.get("weighted") and not least:
            tries = 1 if odds["p"] >= 0.9 else math.ceil(math.log(0.1) / math.log(1 - odds["p"]))
            first += f"  ·  9 in 10 within {tries:,} bases"
        parts = [f"{bases:,.0f} Transmute + {augs:,.0f} Augment"]
        pt = self.orb_price("Transmutation", self.vars["ta_trans_tier"].get())
        pa = self.orb_price("Augmentation", self.vars["ta_aug_tier"].get())
        if pt is not None and pa is not None:
            div = bases * pt + augs * pa
            try:
                epc = AX.number(self.vars["ex_per_chaos"].get())
                cpd = AX.number(self.vars["chaos_per_div"].get())
                ex = div * cpd * epc
            except Exception:
                ex = 0
            note = self._price_note(AX.orb_name("Transmutation", self.vars["ta_trans_tier"].get()),
                                    AX.orb_name("Augmentation", self.vars["ta_aug_tier"].get()))
            parts.append(f"{div:,.2f} Divine" + (f" ({ex:,.0f} Exalted)" if ex else "") + (f"  ·  {note}" if note else ""))
        return first + "\n" + "  ·  ".join(parts)

    def rx_refresh(self, *kinds):
        """The My regex cards again, after a change of orbs or prices (only the ones in use do anything)."""
        for k in kinds:
            if k in self.__dict__.get("rxg", {}):
                self.rxg[k].refresh()

    def ta_update_estimate(self):
        self.rx_refresh("ta")
        if not hasattr(self, "ta_est_lbl"):
            return
        if not self.ta_targets:
            self.ta_est_lbl.config(text="")
            return
        odds = self.ta_odds()
        self.ta_est_lbl.config(text=self.ta_cost_text(odds))
        self.ta_est_tip.text = TA_TIP + (WEIGHTED_NOTE if odds and odds.get("weighted") else WEIGHT_WARN)

    def set_ta_targets(self, cls, targets, variant=None):
        self.vars["ta_item_class"].set(cls)
        self.ta_targets = list(targets)[:MAX_TARGETS]
        if variant is not None:
            self.vars["ta_variant"].set(variant)
        self._ta_refresh_targets()
        self._save_config(quiet=True)
        if self.ta_targets:
            self._log(f"Target stats for {cls}: " + "; ".join(t.describe() for t in self.ta_targets), ACCENT,
                      kind="ta")
        self.ta_update_estimate()

    # ---------- run ----------
    def _ta_stacks(self, kind):
        """[(x, y)] of the orb stacks in use: 4 in the stash modes (blank ones left out), else stack 1."""
        n = TA_STACKS if self.vars["ta_mode"].get() in ("stash", "quad") else 1
        out = []
        for i in range(1, n + 1):
            xk, yk = stack_keys(kind, i)
            x, y = self._num(xk), self._num(yk)
            if x > 0 and y > 0:
                out.append((x, y))
        return out

    def _ta_ready_check(self):
        if INPUT_ERROR:
            self._log(INPUT_ERROR, RED, kind="ta")
            return False
        if self.rxg["ta"].on():
            if not self._rx_ready("ta"):
                return False
        elif not self.ta_targets:
            self._set_status("NO STATS", RED, "Choose 1 to 10 stats first: \"Choose stats...\".", kind="ta")
            return False
        mode = self.vars["ta_mode"].get()
        keys = ["ta_item_x", "ta_item_y"] if mode == "single" else [f"{mode}_{k}" for k in ("x1", "y1", "x2", "y2")]
        if (not self._ta_stacks("trans") or (self.vars["ta_use_aug"].get() and not self._ta_stacks("aug"))
                or any(self._num(k) <= 0 for k in keys)):
            self._set_status("NO POSITIONS", RED, "Set the orb and base positions with Pick first.", kind="ta")
            return False
        if mode != "single" and not self._ta_selected(mode):
            self._set_status("NO CELLS", RED, "Choose the cells that hold bases on the grid.", kind="ta")
            return False
        return True

    def _ta_launch(self):
        cfg = dict(self._waits(), **{k: self._num(k) for k in ("ta_trans_x", "ta_trans_y", "ta_aug_x", "ta_aug_y", "ta_max_bases")})
        cfg["mode"] = self.vars["ta_mode"].get()
        cfg["cells"] = self._ta_cells_xy()
        cfg["trans_stacks"] = self._ta_stacks("trans")
        cfg["aug_stacks"] = self._ta_stacks("aug")
        cfg["use_aug"] = bool(self.vars["ta_use_aug"].get())
        cfg["stop_on_hit"] = self.vars["ta_on_hit"].get() != "Keep going"
        cfg["need"] = self._num("ta_need", 1, self.need_max("ta"))
        cfg["dry_run"] = bool(self.vars["dry_run"].get())
        self.stop_event.clear()
        self.pause_event.clear()
        self.ta_stats = {"bases": 0, "hits": 0, "trans": 0, "augs": 0}
        self.run_started = time.time()
        self.ta_cell_state = {}
        if cfg["mode"] != "single":
            self._ta_draw_grid()
        self._view("ta")["progress"].config(value=0)
        self._run_buttons(True)
        targets, card = list(self.ta_targets), self.rxg["ta"]
        self._run_rx = None
        if card.on():
            targets, cfg["need"] = [card.goal()], 1
            self._rx_run_starts(card)
        where = dict(TA_MODES)[cfg["mode"]]
        self._log(f"Run started: {where}, {len(cfg['cells'])} cell(s), up to {cfg['ta_max_bases']} bases, stop when "
                  + ("a base matches your regex." if card.on() else
                     f"{cfg['need']} of {len(targets)} stat(s) are on a base.")
                  + ("  DRY RUN: no clicks." if cfg["dry_run"] else ""), ACCENT, kind="ta")
        if not cfg["dry_run"]:
            self._clog_start("Transmute & Augment")
        self.worker = threading.Thread(target=self._ta_run, args=(cfg, targets), daemon=True)
        self.worker.start()

    def _ta_update_stats(self):
        v = self._view("ta")
        st = self.ta_stats
        for lbl, key in zip(v["stats"], ("bases", "hits", "trans", "augs")):
            lbl.config(text=str(st[key]))
        mx = max(1, self._num("ta_max_bases", 1))
        v["progress"].config(value=min(100, st["bases"] * 100 / mx))
        if self.run_kind == "ta" and self._running() and not self.pause_event.is_set() and not self.stop_event.is_set():
            v["status_lbl"].config(text="CRAFTING", fg=GREEN)
            v["detail_lbl"].config(text=f"Base {st['bases']} of up to {mx}.")

    def _ta_run(self, cfg, targets):
        q = self.q
        self._orb_left = {}
        st = {"bases": 0, "hits": 0, "trans": 0, "augs": 0}
        result = ("IDLE", MUTED, "Stopped.")
        goal = targets[0] if isinstance(targets[0], RX.Goal) else None
        want_cls = "" if goal else targets[0].family.cls      # My regex: the type of the first base
        need = cfg["need"]
        limit = 5 if cfg["dry_run"] else cfg["ta_max_bases"]
        single = cfg["mode"] == "single"
        warned_cls = set()
        stacks = {"trans": list(cfg["trans_stacks"]), "aug": list(cfg["aug_stacks"])}
        idx = {"trans": 0, "aug": 0}
        names = {"trans": "Transmutation", "aug": "Augmentation"}

        def use(kind, x, y, before, check):
            """Apply an orb from the current stack, or the next one that isn't empty. A missed click is tried again, _Stuck after 3.
            Returns (text, info, hits) after it applied, or None when every stack is used up."""
            tries = 0
            while idx[kind] < len(stacks[kind]):
                ox, oy = stacks[kind][idx[kind]]
                self._use_ctx = ("Transmute & Augment", names[kind])
                try:
                    self._apply_orb(ox, oy, x, y, cfg)
                except _NoOrb:
                    self._use_ctx = None
                    idx[kind] += 1                    # empty stack, found before any click: try the next one
                    if idx[kind] < len(stacks[kind]):
                        q.put(("log", f"{names[kind]} stack {idx[kind]} is empty, using stack {idx[kind] + 1}.",
                               ACCENT))
                    continue
                text, info, hits = read(x, y, before=before)
                if not text:
                    raise _Gone()
                if cfg["dry_run"] or check(text, info):
                    return text, info, hits
                tries += 1
                if tries == 3:
                    raise _Stuck(f"{names[kind]}: the base did not change 3 times in a row. The game missed the clicks (try larger waits "
                                 "in Settings), or this orb can't be used on it.")
                self._slower(cfg)
            return None

        def push():
            q.put(("ta_stats", dict(st)))

        def read(x, y, quick=False, before=None):
            text = (self._read_result(x, y, before, cfg)[0] if before is not None
                    else self._copy_at(x, y, cfg, quick))
            if not text:
                return text, None, []
            info, hits = self._check(targets, text)
            q.put(("item", text, hits, info))
            return text, info, hits

        try:
            for r, c, x, y in cfg["cells"]:
                if st["bases"] >= limit:
                    break
                self._wait_if_paused()
                if not single:
                    q.put(("cell", r, c, "work"))
                text, info, hits = read(x, y, quick=not single)
                if not text:
                    q.put(("cell", r, c, "empty"))
                    if single:
                        result = ("ERROR", RED, self._cant_read() if self._item_lang else "No item under the Base position.")
                        return
                    continue
                rarity = (info["rarity"] or "").lower()
                if goal and not want_cls and rarity in ("normal", "magic"):
                    want_cls = info["item_class"]
                    q.put(("rx_item", "ta", text))
                    refused = self._rx_refused(goal, text)
                    if rarity == "normal" and hits:
                        refused = ("STOPPED", ACCENT, "Your regex already matches a plain base, so there is nothing to roll "
                                                      "for. Nothing was used.")
                    if refused:
                        q.put(("cell", r, c, "skip"))
                        result = refused
                        return
                if info["item_class"] and want_cls and info["item_class"] != want_cls:
                    q.put(("cell", r, c, "skip"))
                    if info["item_class"] not in warned_cls:
                        warned_cls.add(info["item_class"])
                        q.put(("log", f"Skipping {info['item_class']}: " + (
                            f"this run is for {want_cls}." if goal else f"your stats are for {want_cls}."), MUTED))
                    if single:
                        result = ("WRONG ITEM", RED, f"The base is {info['item_class']}, your stats are for {want_cls}.")
                        return
                    continue
                augment_only = False
                if rarity == "normal":
                    before = text
                    got = use("trans", x, y, before,
                              lambda t, i: t != before and (i["rarity"] or "").lower() == "magic")
                    if got is None:
                        n = len(stacks["trans"])
                        result = ("STOPPED", ACCENT, "Out of Orbs of Transmutation" + (f" (all {n} stacks)" if n > 1
                                 else "") + ". Check the Transmutation position(s).")
                        return
                    st["trans"] += not cfg["dry_run"]
                    text, info, hits = got
                elif rarity == "magic" and single and len(info["blocks"]) <= 1:
                    augment_only = True
                else:
                    q.put(("cell", r, c, "skip"))
                    if single:
                        result = ("NOT NORMAL", RED, f"The base is {info['rarity']}: it needs to be a normal (white) "
                                                     "item.")
                        return
                    continue
                st["bases"] += 1
                if len(hits) < need and cfg["use_aug"] and len(info["blocks"]) <= 1:
                    hit_set = {id(h) for h in hits}
                    have_kind = info["blocks"][0]["affix"].lower() if info["blocks"] else None
                    open_kind = {"prefix": "suffix", "suffix": "prefix"}.get(have_kind)
                    if goal:                   # only when one more mod on the open side can make it match
                        helps = goal.can_finish(self._raw(text), open_kind) if open_kind else True
                    else:
                        helps = len(hits) + 1 >= need and any(
                            id(t) not in hit_set and (open_kind is None or t.family.affix.lower() == open_kind)
                            for t in targets)
                    if helps or augment_only:
                        before = text
                        got = use("aug", x, y, before, lambda t, i: t != before)
                        if got is None:
                            n = len(stacks["aug"])
                            result = ("STOPPED", ACCENT, "Out of Orbs of Augmentation" + (f" (all {n} stacks)" if n > 1
                                     else "") + ". Check the Augmentation position(s).")
                            return
                        st["augs"] += not cfg["dry_run"]
                        text, info, hits = got
                ok = len(hits) >= need
                where = "the base" if single else f"row {r + 1}, column {c + 1}"
                if ok:
                    st["hits"] += 1
                    q.put(("log", f"HIT at {where}: " + "; ".join(h.describe() for h in hits), GREEN))
                if not single:
                    q.put(("cell", r, c, "hit" if ok else "miss"))
                push()
                if ok and (cfg["stop_on_hit"] or single):
                    result = ("HIT", ACCENT, f"Hit at {where} after {st['bases']} base(s).")
                    return
                if single and not cfg["dry_run"]:
                    result = ("MISS", ACCENT, "No hit on this base. PoE2 can't reroll a magic item: try the next base.")
                    return
            if cfg["dry_run"]:
                result = ("DRY RUN DONE", ACCENT, "Positions and reading work. Nothing was clicked.")
            elif st["hits"]:
                result = ("DONE", ACCENT, f"{st['hits']} hit(s) in {st['bases']} base(s): see the green cells.")
            else:
                result = ("DONE", ACCENT, f"No hit in {st['bases']} base(s).")
        except _Stopped:
            result = ("STOPPED", ACCENT, f"Stopped by you after {st['bases']} base(s).")
        except _Stuck as e:
            cfg["clicks"] = {}                        # maybe not missed clicks at all: no advice on the waits
            result = ("STOPPED", ACCENT, str(e))
        except _Gone:
            result = ("ERROR", RED, "The base is gone from its cell: " + GONE)
        except Exception as e:
            if pyautogui and isinstance(e, pyautogui.FailSafeException):
                result = ("ABORTED", RED, "Mouse moved into a screen corner: run aborted.")
            else:
                result = ("ERROR", RED, went_wrong(e))
        finally:
            result = self._hand_free(result)
            self._waits_note(cfg)
            q.put(("ta_stats", dict(st)))
            q.put(("ta_done",) + result)

    # ---------- tests ----------
    def ta_test_positions(self):
        if self._no_input():
            return
        if INPUT_ERROR or self._running() or self._countdown_job:
            return
        spots = [(f"Transmutation stack {i + 1}", x, y) for i, (x, y) in enumerate(self._ta_stacks("trans"))]
        if self.vars["ta_use_aug"].get():
            spots += [(f"Augmentation stack {i + 1}", x, y) for i, (x, y) in enumerate(self._ta_stacks("aug"))]
        cells = self._ta_cells_xy()
        if self._not_picked(self._corners(cells, "ta"), "ta"):
            return
        if cells:
            spots.append(("first base", cells[0][2], cells[0][3]))
            if len(cells) > 1:
                spots.append(("last base", cells[-1][2], cells[-1][3]))

        def go():
            def work():
                try:
                    for lbl, x, y in spots:
                        self.q.put(("log", f"Mouse on {lbl} ({x}, {y})", BLUE))
                        pyautogui.moveTo(x, y, duration=0.25)
                        time.sleep(1.0)
                    self.q.put(("status", "IDLE", MUTED, "Positions shown. Nothing was clicked."))
                except Exception as e:
                    self.q.put(("status", "ERROR", RED, str(e)))
            threading.Thread(target=work, daemon=True).start()
        self._countdown(self._num("start_delay", 0, 10), go, "Showing positions in {}... (no clicks)")

    def ta_test_read(self):
        if self._no_input():
            return
        if INPUT_ERROR or self._running() or self._countdown_job:
            return
        cells = self._ta_cells_xy()
        if not cells or self._not_picked(self._corners(cells, "ta"), "ta"):
            return
        x, y = cells[0][2], cells[0][3]
        cfg = self._waits()
        targets, goal = list(self.ta_targets), self.rxg["ta"].goal()

        def go():
            def work():
                self.stop_event.clear()
                try:
                    text = self._copy_at(x, y, cfg)
                    if not text:
                        self.q.put(("status", "ERROR", RED, "Could not read a base there. Check the positions."))
                        return
                    if goal:
                        self._rx_tested(goal, text)
                        return
                    info, hits = self._check(targets, text)
                    self.q.put(("item", text, hits, info))
                    self.q.put(("status", "IDLE", MUTED, f"Read {info['item_class'] or 'item'} "
                                f"({info['rarity'] or '?'}): {len(hits)} of {len(targets)} of your stats on it."))
                except Exception as e:
                    self.q.put(("status", "ERROR", RED, str(e)))
            threading.Thread(target=work, daemon=True).start()
        self._countdown(self._num("start_delay", 0, 10), go, "Reading the first base in {}... (nothing is used)")

    # ---------- run control ----------
    def _running(self):
        return bool(self.worker and self.worker.is_alive())

    def _ready_check(self):
        if INPUT_ERROR:
            self._log(INPUT_ERROR, RED)
            return False
        if self.rxg["chaos"].on():
            if not self._rx_ready("chaos"):
                return False
        elif not self.targets:
            self._set_status("NO STATS", RED, "Choose 1 to 10 stats first: \"Choose stats...\".")
            return False
        for k in ("orb_x", "orb_y", "item_x", "item_y"):
            if self._num(k) <= 0:
                self._set_status("NO POSITIONS", RED, "Set the Chaos Orb and Item positions with Pick first.")
                return False
        return True

    def _tab_changed(self):
        try:
            page = self.tabs.tab(self.tabs.select(), "text")
        except Exception:
            page = ""
        if page == "Prices" and not self.book.prices and not getattr(self, "_mk_fetching", False):
            self._mk_fetching = True
            self._mk_refresh()
        if page == "Is it safe?":
            self._tu_sites()
        k = self._visible_kind()
        if k in ("chaos", "ta", "wr", "pl", "sc", "bn") and not (self._running() or self._countdown_job):
            self.work_kind = k

    def _run_buttons(self, running):
        for v in self.views.values():
            if "start_btn" not in v:
                continue
            v["start_btn"].config(state="disabled" if running else "normal")
            v["pause_btn"].config(state="normal" if running else "disabled",
                                  text=f"Pause ({hk_show(HOTKEYS['pause'])})")
            v["stop_btn"].config(state="normal" if running else "disabled")

    def _fit_wrap(self, lbl, pad=4):
        """Wrap a label's text at its card's width (follows the window size), so it never runs past the edge."""
        box = lbl.master

        def fit(e=None):
            try:
                w = int(box.winfo_width())
            except Exception:
                return
            try:                                   # a card's inner frame pads its content (12 px a side)
                pads = re.findall(r"\d+", str(box.cget("padding")))
                inset = 2 * int(pads[0]) if pads else 0
            except Exception:
                inset = 24
            if w > 50:
                wl = max(120, w - inset - pad)          # inside the card's own padding
                try:
                    cur = int(float(str(lbl.cget("wraplength")) or 0))
                except Exception:
                    cur = 0
                hist = getattr(lbl, "_fw_hist", [])
                # never chase tiny changes, and stop if the size flips back and forth (a resize loop would freeze
                # the window: the label rewraps, its box resizes, the label rewraps again...)
                if abs(wl - cur) < 4 or (len(hist) >= 2 and wl == hist[-2] and cur == hist[-1]):
                    return
                hist = (hist + [wl])[-4:]
                lbl._fw_hist = hist
                if lbl.winfo_exists():                    # it can be gone by now
                    lbl.configure(wraplength=wl)
        box.bind("<Configure>", fit, add="+")
        return lbl

    def _no_input(self):
        """Safe edition: True (and a short note) instead of anything that would click, type or move the mouse."""
        if not SAFE:
            return False
        self._log("The Safe edition never clicks, presses keys or moves your mouse.", MUTED)
        return True

    def start(self, from_hotkey=False, kind=None):
        if self._no_input():
            return
        if self._running() or self._countdown_job:
            return
        kind = kind or self.work_kind
        if kind == "ta":
            if not self._ta_ready_check():
                return
            launch = self._ta_launch
        elif kind == "wr":
            if not self._wr_ready_check():
                return
            launch = self._wr_launch
        elif kind == "pl":
            if not self._pl_ready_check():
                return
            launch = self._pl_launch
        elif kind == "sc":
            if not self._sc_ready_check():
                return
            launch = self._sc_launch
        elif kind == "bn":
            if not self._bn_ready_check():
                return
            launch = self._bn_launch
        else:
            kind = "chaos"
            if not self._ready_check():
                return
            launch = self._launch
        self.run_kind = kind
        self._save_config(quiet=True)
        delay = 0 if from_hotkey else self._num("start_delay", 0, 10)
        self._countdown(delay, launch, "Click into the game window now. Starting in {}...")

    def _countdown(self, n, then, msg):
        if n <= 0:
            self._countdown_job = None
            then()
            return
        self._set_status("STARTING", ACCENT, msg.format(n))
        self._countdown_job = self.after(1000, lambda: self._countdown(n - 1, then, msg))

    def _cancel_countdown(self):
        if self._countdown_job:
            self.after_cancel(self._countdown_job)
            self._countdown_job = None
            self._set_status("IDLE", MUTED, "Cancelled.")
            self.run_kind = None

    def _launch(self):
        cfg = dict(self._waits(), **{k: self._num(k) for k in ("orb_x", "orb_y", "item_x", "item_y", "max_chaos", "stall_limit")})
        cfg["need"] = self._num("need", 1, self.need_max())
        cfg["dry_run"] = bool(self.vars["dry_run"].get())
        cfg["fast"] = bool(self.vars["fast"].get()) and IS_WIN and not cfg["dry_run"]
        cfg["keep_orb"] = bool(self.vars["keep_orb"].get()) or cfg["fast"]
        busy = KY.in_the_way(True) if cfg["keep_orb"] and not cfg["dry_run"] else []
        self._shift_slot(busy)
        if self.vars["shift_empty"].get():
            busy = [b for b in busy if b not in KY.slots(busy)]
        cfg["keep_orb"] = cfg["keep_orb"] and not busy
        cfg["fast"] = cfg["fast"] and cfg["keep_orb"]
        cfg["gap"] = FM.gap(self._num("fast_speed", 1, FM.NO_LIMIT)) if cfg["fast"] else 0
        self.stop_event.clear()
        self.pause_event.clear()
        self.used = 0
        self.run_started = time.time()
        self._view("chaos")["progress"].config(value=0)
        self._run_buttons(True)
        targets, card = list(self.targets), self.rxg["chaos"]
        cfg["orb_name"] = self.chaos_name() + " Orb"     # replaced by the stack's own name once it is read
        cfg["tier"] = self.vars["est_chaos_tier"].get()
        self._run_rx = None
        self._run_goal = dict(self._luck_goal(), res=self.__dict__.get("_est_res"))        # for the luck card
        if card.on():
            targets, cfg["need"] = [card.goal()], 1
            self._rx_run_starts(card)
        if not cfg["dry_run"]:
            self._clog_start("Chaos spam", (card.mean if card.on() else getattr(self, "_est_mean", None)) or "")
        self._log(f"Run started: up to {cfg['max_chaos']} Chaos Orbs, stop when "
                  + ("the item matches your regex." if card.on() else
                     f"{cfg['need']} of {len(targets)} stat(s) are on the item.")
                  + ("  DRY RUN: no clicks." if cfg["dry_run"] else "  The orb stays in hand (Shift)." if cfg["keep_orb"] else ""),
                  ACCENT)
        if busy:
            self._log(f"In the game, {KY.words(busy)}. Holding Shift for the orb would set that off and close your stash, so this run "
                      "right-clicks every orb instead. Give it another key in the game (Options > Input) to keep the orb in hand"
                      + (", which Fast mode needs, too." if self.vars["fast"].get() else ".")
                      + (" No skill in that slot? Then tick \"My skill slot on Shift is empty\" under the orb settings."
                         if busy == KY.slots(busy) else ""), ACCENT)
        self.worker = threading.Thread(target=self._run, args=(cfg, targets), daemon=True)
        self.worker.start()

    def _shift_slot(self, busy):
        """Shows the "slot is empty" switch to players who have a skill slot on Shift."""
        row = self.__dict__.get("shift_row")
        if row is not None and busy and KY.slots(busy):
            row.grid(row=9, column=0, columnspan=7, sticky="w", pady=(6, 0))

    def _speed_show(self):
        """Fast mode's speed: only on the page while Fast mode is ticked, and what the player's orbs take with it."""
        if not self.vars["fast"].get():
            self.speed_row.grid_remove()
            return
        speed = self._num("fast_speed", 1, FM.NO_LIMIT)
        self.speed_word.config(text=FM.speed_words(speed))
        self.speed_note.config(text=FM.how_long(self._num("max_chaos", 1, 100000), speed) + " (estimate)")
        self.speed_row.grid(row=8, column=0, columnspan=7, sticky="ew", padx=(24, 0), pady=(8, 0))

    def stop(self):
        if self._countdown_job:
            self._cancel_countdown()
            return
        if self._running():
            self.stop_event.set()
            self.pause_event.clear()
            self._set_status("STOPPING", ACCENT, "Finishing the current step...")

    def toggle_pause(self):
        if not self._running():
            return
        pause_btn = self._view().get("pause_btn")
        if self.pause_event.is_set():
            self.pause_event.clear()
            if pause_btn:
                pause_btn.config(text=f"Pause ({hk_show(HOTKEYS['pause'])})")
            self._set_status("RUNNING", GREEN, "Resumed.")
            self._log("Resumed.", MUTED)
        else:
            self.pause_event.set()
            if pause_btn:
                pause_btn.config(text=f"Resume ({hk_show(HOTKEYS['pause'])})")
            self._set_status("PAUSED", PURPLE, f"Paused. Press Resume ({hk_show(HOTKEYS['pause'])}) to go on.")
            self._log("Paused.", MUTED)

    def _stop_pressed(self):
        self.stop_event.set()
        self.pause_event.clear()
        self.q.put(("hotkey", "stop"))

    def _key_filter(self, msg, data):
        """Windows: every key before any program gets it. While a run is on, the Stop key is the app's alone. F8 is also the game's
        screenshot key, and the game misses keys while it saves one: the orb stayed on the mouse (seen in the game, 23 Dec 2026).
        Safe: also hears the player's own copy key (_hear_copy); it always goes on to the game."""
        if SAFE:
            try:
                if data.vkCode == 0x43:
                    self._hear_copy(msg in (0x100, 0x104), data.flags)
            except Exception:
                pass                                  # whatever went wrong here, the keys go on working
            return
        keep = False
        try:
            if data.vkCode == STOP_VK:
                down = msg in (0x100, 0x104)          # WM_KEYDOWN, WM_SYSKEYDOWN
                keep = self._stop_kept or down and self._running()        # one press to its end, also when the run is over by then
                if keep and not self._stop_kept:
                    self._stop_pressed()
                self._stop_kept = keep and down
        except Exception:
            keep = False                              # whatever went wrong here, the keys go on working
        if keep:
            self.hotkeys.suppress_event()

    def _helper_look(self):
        """For the listener's thread, which can't ask the window: is the live helper open?"""
        self._ears = SAFE and bool(self.__dict__.get("sw_on") or self._helper_open())

    def _hear_copy(self, down, flags):
        """The C key went down or up. With Ctrl and Alt (or only Ctrl, when another program has Ctrl+Alt+C: KY.copy_taken), in the game, with the live helper open, it is the player copying an item:
        then the clipboard is read once. Held down is one press, and a press that another program sent (flags) doesn't count:
        Grinding Gear Games allows one read per manual key press."""
        if not down:
            self._copy_held = False
            return
        if self.__dict__.get("_copy_held"):
            return
        self._copy_held = True
        if (self.__dict__.get("_ears") and not self.__dict__.get("_copy_busy") and not flags & 0x12
                and VO.key_down(0x11) and VO.game_in_front() and (VO.key_down(0x12) or KY.copy_taken())):
            self._copy_busy = True
            threading.Thread(target=self._read_copy, args=(VO.clip_count(),), daemon=True).start()

    def _read_copy(self, before):
        """Waits until the game has put the item on the clipboard (Windows counts the changes: nothing is read for that), then reads
        it once. Nothing under the mouse, nothing copied: nothing is read."""
        try:
            end = time.time() + 1.0
            while VO.clip_count() == before:
                if time.time() > end:
                    return
                time.sleep(0.01)
            seen, still = VO.clip_count(), 0
            while still < 3:                          # emptied, then filled: wait for the last change
                time.sleep(0.01)
                now = VO.clip_count()
                still = still + 1 if now == seen else 0
                seen = now
            text = self._tr(pyperclip.paste() or "")
            self.q.put(("copied", text))
        except Exception as e:
            self.q.put(("log", f"The copied item couldn't be read: {e}", RED))
        finally:
            self._copy_busy = False

    def _say(self, text):
        """Safe: out loud, when the player wants that."""
        if not SAFE or not text or not self.vars["voice_on"].get():
            return
        if self.voice.problem and self.voice.problem != self.__dict__.get("_voice_told"):
            self._voice_told = self.voice.problem
            self._log(self.voice.problem, "#e0a050", kind="all")
        self.voice.say(text, self._num("voice_volume", 0, 100))

    def _voice_test(self):
        """Settings: one sentence at the volume that is set, also with the voice switched off."""
        self.voice.say("Got maximum Life, tier 1. Next: Regal Orb.", self._num("voice_volume", 0, 100))
        self.voice_note.config(text="")
        self.after(1500, lambda: self.voice_note.config(text=self.voice.problem))

    def _on_key(self, key):
        """Global hotkeys, from any window (runs on the listener's thread)."""
        name = getattr(key, "name", None) or getattr(key, "char", None)
        if not name:
            return
        name = str(name).lower()
        if SAFE:                        # only the keys that read what the player copied
            if name == HOTKEYS["check"]:
                self.q.put(("hotkey", "check"))
            elif name == HOTKEYS["price"]:
                self.q.put(("hotkey", "price"))
            elif self.chat_keys.get(name) == "odds":
                self.q.put(("chat_key", "odds"))
            return
        if name == HOTKEYS["stop"]:
            self._stop_pressed()
        elif name == HOTKEYS["pause"]:
            self.q.put(("hotkey", "pause"))
        elif name == HOTKEYS["start"]:
            self.q.put(("hotkey", "start"))
        elif name == HOTKEYS["check"]:
            self.q.put(("hotkey", "check"))
        elif name == HOTKEYS["price"]:
            self.q.put(("hotkey", "price"))
        elif name in getattr(self, "chat_keys", {}):
            self.q.put(("chat_key", self.chat_keys[name]))

    # ---------- game input (worker thread) ----------
    def _sleep(self, ms):
        end = time.time() + ms / 1000.0
        while time.time() < end:
            if self.stop_event.is_set():
                raise _Stopped()
            time.sleep(0.01)

    def _pace(self, cfg, early=0):
        """Fast mode's speed limit, before every click that uses an orb: the one before is at least cfg["gap"] seconds old then. early: seconds to be back
        before that, for a look at the item. True: it had to wait."""
        left = self.__dict__.get("_orb_time", 0) + cfg.get("gap", 0) - early - time.perf_counter()
        if left <= 0:
            return False
        self._sleep(1000 * left + 1)
        return True

    def _hold_orb(self):
        """Hold Shift after the right-click on an orb: the game keeps it on the cursor, every left-click on the item uses one, the
        item can still be copied, and a click without an orb leaves the item alone (tried in the game, 23 Dec 2026)."""
        shift_down()
        self._orb_held = time.time()
        if self.stop_event.is_set():                  # stopped or closed at this very moment
            self._drop_orb()
            raise _Stopped()

    def _drop_orb(self, missed=False):
        """Nothing on the mouse after this. An orb held with Shift goes when Shift goes up. Else a right-click on the item takes it off,
        and does nothing without one (tried in the game, 23 Dec 2026). Only when an orb can be in hand: the run ended between the two
        clicks, or the game missed the second one (missed: for sure). Left there, the next right-click would only put the orb back, and
        the click after it pick the item up. Not with a press of Shift: a skill on that key closes the stash."""
        held, hand = self.__dict__.pop("_orb_held", False), self.__dict__.get("_in_hand", False)
        if held:
            time.sleep(min(TAP, max(0, held + TAP - time.time())))    # too short, and the game misses it (as with the copy keys)
            let_go("shift")
        elif (hand or missed) and SAFE:
            raise RuntimeError("The Safe edition never clicks or presses keys.")
        elif (hand or missed) and self.__dict__.get("_item_at"):
            x, y, aim, wait, most = self._item_at
            nap = self._sleep if missed else lambda ms: time.sleep(min(ms, 500) / 1000)       # a run that is over isn't stopped again
            nap(wait)                                 # the game may still be at the click before
            for _ in range(2):                        # the game can miss one of these, too
                pyautogui.moveTo(x, y)
                nap(aim)
                release_modifiers()
                pyautogui.click(button="right")
                nap(max(wait, most) if missed else wait)
        self._in_hand = False

    def _hand_free(self, result):
        """At the end of every run: nothing stays on the mouse, where the player's next click would use it. result: (label, color,
        detail). When the run ended between the two clicks, or no click is possible any more, the detail says what to do."""
        hand = self.__dict__.get("_in_hand", False)
        tell = hand is True
        try:
            if hand and not self.__dict__.get("_orb_held") and not game_at(*self._item_at[:2]):
                self._in_hand, tell = False, True     # another window lies over the item
            self._drop_orb()
        except Exception:                             # the mouse is in a screen corner (the emergency stop): it stays there
            shift_down(corner=True)
            time.sleep(TAP)
            let_go("shift")
            self._in_hand, tell = False, True
        return result[:2] + (result[2] + " If an orb hangs on your mouse now, right-click its stack to put it back.",) if tell else result

    def _same_roll(self, cfg):
        """The item is as it was. True: the orb was used and brought the same roll again (its stack has one less). False: the game missed
        the click, and the orb is off the mouse now."""
        left = self._orb_left.get(self._orb_at, 0)
        n = orb_stack(self._copy_at(*self._orb_at, cfg))[0]
        self._orb_left[self._orb_at] = n
        if n <= left and (n or not left):
            self._in_hand = False
            return True
        self._drop_orb(missed=True)
        return False

    def _slower(self, cfg):
        """The game missed a click and the run goes on: wait longer after each click, halfway to the second number in Settings and then
        all the way."""
        now, most = cfg["action_ms"], cfg.get("action_max", 0)
        low = cfg.setdefault("action_low", now)
        if now < most:
            cfg["action_ms"] = min(most, now + (most - low + 1) // 2)
            self.q.put(("log", f"The game missed a click. Waiting {cfg['action_ms']} ms after each click now, not {now} ms.", ACCENT))
        else:
            self.q.put(("log", f"The game missed a click, even with {now} ms after each click.", ACCENT))

    def _waits_note(self, cfg):
        """After a run with missed clicks: which wait worked, for the player's settings."""
        seen = cfg.get("clicks", {})
        if not any(bad for _n, bad in seen.values()) or all(n == bad for n, bad in seen.values()):
            return                                    # nothing missed, or nothing worked: then it isn't the wait
        last = max(seen)
        self.q.put(("log", "Missed clicks: " + ", ".join(f"{bad} of {n} at {ms} ms" for ms, (n, bad) in sorted(seen.items())) + ". "
                    + ("Try larger numbers for Wait after each click in Settings." if seen[last][1] else
                       f"To start with {last} ms, make it the first number of Wait after each click in Settings."), BLUE))

    def destroy(self):
        self._in_hand = False                         # no more clicks
        self._drop_orb()                              # closed in the middle of a run: Shift would stay down in Windows
        super().destroy()

    def _wait_if_paused(self):
        """Blocks while paused. Returns True if it paused (the item may have been changed by hand meanwhile)."""
        paused = False
        while self.pause_event.is_set():
            if not paused:
                self._drop_orb()
            paused = True
            if self.stop_event.is_set():
                raise _Stopped()
            time.sleep(0.05)
        if self.stop_event.is_set():
            raise _Stopped()
        if paused:
            self._orb_left = {}               # orbs may have been used or moved by hand: read the stacks again
        return paused

    def _read_result(self, x, y, before, cfg):
        """_read_result_raw, then the craft log gets the roll (what self._use_ctx says was just used). Returns (text, whether the orb
        was used): False means that the game missed a click."""
        text, changed = self._read_result_raw(x, y, before, cfg)
        if text and not changed and not cfg.get("dry_run"):
            changed = self._same_roll(cfg)
            text, late = self._read_result_raw(x, y, before, cfg, 200)        # once more, right before the next orb: the server can be slow
            if text and late:
                changed, self._orb_left = True, {}
                cfg["verify_ms"] = min(WAITS["verify_ms"][1], 2 * cfg.get("verify_ms", 1500))      # the next answer may be later still
                self.q.put(("log", "The server was slow: this roll came late. The app waits longer for each roll in this run now.", ACCENT))
        if not text:
            self._in_hand = False                     # the click picked the item up or the stash is closed: no more clicks there
        if text and not cfg.get("dry_run"):
            n = cfg.setdefault("clicks", {}).setdefault(cfg.get("action_ms", 0), [0, 0])     # orbs and misses with this wait
            n[0] += 1
            n[1] += not changed
        ctx, self._use_ctx = self._use_ctx, None
        if ctx and text and not cfg.get("dry_run"):
            self.clog.roll(ctx[0], ctx[1], before or "", text, changed)
        return text, changed

    def _read_result_raw(self, x, y, before, cfg, limit=None):
        """Read the item after an orb. Waits until the copied text differs from `before` and two copies in a row
        agree (the game can show the old item for a moment), for up to verify_ms (or limit). Returns (text, changed);
        text is '' when no item is there. Unchanged after the wait = the orb did nothing (or a click missed),
        so the caller never clicks again on an item it has not seen settle."""
        if SAFE:
            raise RuntimeError("The Safe edition never clicks or presses keys.")
        text = self._copy_at(x, y, cfg)
        if cfg.get("dry_run") or not text:
            return text, text != before
        waited, step = 0, 60
        limit = cfg.get("verify_ms", 1500) if limit is None else limit
        while True:
            if text != before:
                self._in_hand = False
                self._sleep(step)
                again = self._copy_at(x, y, cfg)
                if again == text:
                    return text, True
                if not again:
                    return "", True
                text = again                       # still settling: compare the next pair
            elif waited >= limit:
                return text, False
            else:
                self._sleep(step)
                text = self._copy_at(x, y, cfg)
                if not text:
                    return "", True
            waited += step + cfg["copy_ms"]
            if waited >= max(limit, 500) * 2:      # never loop forever on a flickering item
                return text, text != before

    def _copy_item(self, cfg):
        return self._copy_at(cfg["item_x"], cfg["item_y"], cfg)

    def _orb_ready(self, ox, oy, cfg, want=""):
        """Before an orb is right-clicked: is a stack there? With none, the right-click does nothing and the left-click
        after it picks the item up (seen in the game 2026-12-21). The stack is copied (no click) once and counted
        down, so a full stack costs one extra copy; at zero it is read again. Raises _NoOrb when nothing is there, or
        (English text, when `want` is given) a different currency. Returns the orb's name when it read the stack."""
        left = self.__dict__.setdefault("_orb_left", {})
        self._orb_at = ox, oy
        if left.get((ox, oy), 0) > 0:
            left[(ox, oy)] -= 1
            return None
        self._drop_orb()
        text = self._copy_at(ox, oy, cfg)
        n, name = orb_stack(text)
        if not n:
            raise _NoOrb(want, name)
        if want and "Stack Size:" in text and want.lower() not in name.lower():
            raise _NoOrb(want, name)
        left[(ox, oy)] = n - 1
        return name

    def _apply_orb(self, ox, oy, ix, iy, cfg, checked=False):
        """Right-click an orb, then left-click the item (no clicks in a dry run). Raises _NoOrb, before any click,
        when no orb is under (ox, oy). checked: the caller already ran _orb_ready for this use."""
        if SAFE:
            raise RuntimeError("The Safe edition never clicks or presses keys.")
        if not checked:
            self._orb_ready(ox, oy, cfg)
        pyautogui.moveTo(ox, oy)
        self._sleep(cfg.get("aim_ms", 30))
        if not cfg["dry_run"]:
            release_modifiers()
            self._item_at = ix, iy, cfg.get("aim_ms", 30), cfg["action_ms"], cfg.get("action_max", 0)
            self._in_hand = True
            pyautogui.click(button="right")
        self._sleep(cfg["action_ms"])
        pyautogui.moveTo(ix, iy)
        self._sleep(cfg.get("aim_ms", 30))
        if not cfg["dry_run"]:
            pyautogui.click(button="left")
            self._in_hand = "maybe"                   # until the item shows a new roll: the game can miss the click
        self._sleep(cfg["action_ms"])

    def _plain(self):
        """Copy with Ctrl+C instead of Ctrl+Alt+C? When another program has that one for all of Windows, the game never gets it."""
        if self.__dict__.get("_plain_copy") is None:
            self._plain_copy = False
        if not self._plain_copy and not KY.copy_taken():
            return False
        if not self.__dict__.get("_told_plain"):
            self._told_plain = True
            self.q.put(("log", "Another program on this PC uses Ctrl+Alt+C for itself, so the game doesn't get it. The app copies your items with Ctrl+C "
                               "instead, which gives the same text. You don't have to do anything.", BLUE))
        return True

    def _copy_at(self, x, y, cfg, quick=False):
        """Hover a spot and copy the item there with Ctrl+Alt+C, or with Ctrl+C (_plain). Returns '' if nothing came.
        quick: one try with a short wait, for scanning cells that may be empty. Else three: the second one with the other keys."""
        if SAFE:
            raise RuntimeError("The Safe edition never clicks or presses keys.")
        pyautogui.moveTo(x, y)
        self._sleep(max(40, cfg.get("aim_ms", 30)))
        self._item_lang, first = "", self._plain()
        for attempt in range(1 if quick else 3):
            plain = first != (attempt == 1)
            marker = f"poe2roller-wait-{time.time_ns()}"
            try:
                pyperclip.copy(marker)
            except Exception:
                return ""                          # can't clear the clipboard: never risk reading an old item
            send_copy(cfg.get("hold_ms", 50) / 1000, plain)
            waited = 0
            while waited < cfg["copy_ms"] + (150 if quick else 400):
                self._sleep(25)
                waited += 25
                try:
                    text = pyperclip.paste() or ""
                except Exception:
                    text = ""
                if text != marker and ("Rarity:" in text or LN.item_language(text)):
                    if waited < cfg["copy_ms"]:
                        continue
                    if plain and not first:           # Ctrl+Alt+C brought nothing and Ctrl+C did: something is in the way that Windows doesn't know of
                        self._plain_copy = True
                        self._plain()
                    english = self._tr(text)
                    if "Rarity:" in english:
                        return english
                    self._item_lang = LN.item_language(text)       # copied fine, but there is no word list to read it with: see cant_read
                    return ""
        return ""

    def _cant_read(self):
        return cant_read(self.__dict__.get("_item_lang", ""))

    def _check(self, targets, text):
        """(info, hits) of a copied item: the picked stats it has or, for My regex, the lines that match when every part
        does."""
        if targets and isinstance(targets[0], RX.Goal):
            return AX.parse_item(text), targets[0].hits(self._raw(text))
        self._known(text)
        return AX.check_item(targets, text, self.affixes)

    def _raw(self, text):
        return self.__dict__.get("_raws", {}).get(text, text)

    def _rx_run_starts(self, card):
        self._run_rx = {"kind": card.kind, "text": card.text(), "item": None, "mean": card.mean, "res": card.res,
                        "base": card.base_used, "cls": self.vars[f"{card.kind}_rx_cls"].get()}

    def _rx_item(self, kind, text):
        """The first item of a My regex run, or a tested one: the odds go by it from here on, and so do the run's luck
        card and craft log line. An average for another type or base isn't carried over."""
        card, run = self.rxg[kind], self.__dict__.get("_run_rx")
        card.set_item(text)
        if not run or run["kind"] != kind:
            return
        info = AX.parse_item(text)
        place = {"cls": info["item_class"], "base": AX.find_base(text, info, self.pool) or ""}
        run["item"] = text
        if any(run[k] != v for k, v in place.items()):
            run.update(place, mean=None, res=None)
            self._rx_log_run(run)

    def _chaos_tier(self, tier):
        """The run's stack is another kind of Chaos Orb than the cost was for: from here on it goes by that kind."""
        self.vars["est_chaos_tier"].set(tier)
        if self._run_rx:
            self._run_rx.update(mean=None, res=None)
            self._rx_log_run(self._run_rx)
        else:
            if self.clog.run is not None:
                self.clog.run["estimate"] = ""
            if self.__dict__.get("_run_goal"):
                self._run_goal.update(res=None, est_chaos_tier=tier)
        self.update_estimate()
        self.rx_refresh("chaos")
        self._log(f"Your stack is {self.chaos_name()} Orbs: the cost goes by those now.", MUTED)

    def _rx_odds_ready(self, card):
        """A My regex card worked out its odds: the run on that very item and regex uses them."""
        run = self.__dict__.get("_run_rx")
        if run and run["item"] and run["item"] is card.item and (run["kind"], run["text"]) == (card.kind, card.text()):
            run.update(mean=card.mean, res=card.res)
            self._rx_log_run(run)

    def _rx_log_run(self, run):
        if self.clog.run is not None:
            self.clog.run.update(item_class=run["cls"], base=run["base"], estimate=run["mean"] or "")

    def _rx_ready(self, kind):
        """The page's goal is My regex: can it be used? Says why not."""
        g = self.rxg[kind]
        if not g.text():
            self._set_status("NO REGEX", RED, "Paste your regex first, or pick a saved one.", kind=kind)
            return False
        if g.goal() is None:
            self._set_status("BROKEN REGEX", RED, g.error, kind=kind)
            return False
        return True

    def _cant_reach(self, goal, targets, need, text):
        """The result that ends a Chaos spam run before its first orb because no Chaos Orb can bring this item to the goal,
        or None. goal: the run's poe2_regex.Goal, or None for picked stats."""
        if re.search(r"^\s*(?:Twice )?Corrupted\s*$", text, re.M | re.I):
            return "CORRUPTED", RED, "The item is corrupted: Chaos Orbs can't change it. Nothing was used."
        if goal:
            return self._rx_refused(goal, text)
        mods = RX.item_mods(text)
        cls = targets[0].family.cls
        stays = "\n".join([f"Item Class: {cls}"] + [l for m in mods if m[2] for l in m[3]])
        there = [t.describe() for t in self._check(targets, stays)[1]]
        swaps, still = sum(1 for m in mods if not m[2]), need - len(there)
        left = [t for t in targets if t.describe() not in there]
        shut = self._shut_out(cls, left, text) if still > 0 else {}
        if shut:
            free = tuple(n - sum(1 for m in mods if m[2] and m[0] == side)
                         for n, side in zip(AX.mod_slots(cls, text), ("prefix", "suffix")))
            if most_at_once([t for t in left if t.describe() not in shut], free, self.pool) < still:
                t, line = next((t, shut[t.describe()]) for t in left if t.describe() in shut)
                return "BLOCKED", RED, (f"\"{line}\" is fractured on this item, so it stays, and {' or '.join(t.tiers)} "
                                        f"{t.family.label()} can't roll beside it. This item can't reach your goal. Nothing was used.")
        if mods and still > swaps:
            return "TOO FEW MODS", RED, (
                f"This item has {swaps} mod{'s' if swaps != 1 else ''} a Chaos Orb can change, and you want {still} more of your "
                "stats on it. An orb swaps one mod for another, so add mods first (Exalted Orb). Nothing was used.")
        return None

    def _shut_out(self, cls, targets, text):
        """{picked stat: the fractured line of this item that keeps it out}: the same stat in a tier that isn't wanted, or
        another mod of its group."""
        base, out = AX.find_base(text, AX.parse_item(text), self.pool) if cls in self.pool.data else "", {}
        pool = self.pool.with_rune(cls, base, self.pool.rune_named(AX.rune_kind_of(text))) if base else None
        if not pool:
            return out
        names = self.extra.names
        item = RX.recognize(RX.Search("x"), RX.Known(pool, names), names, cls, base, item=text)
        rows = [m for side in ("prefix", "suffix") for m in pool.get(side, [])]
        for _side, mod, _frac, lines in item.fracs:
            for t in targets if mod is not None else ():
                ids = AX.target_ids(t)
                if any(m[1] in ids and mod.groups & set(m[4]) for m in rows):
                    out.setdefault(t.describe(), " / ".join(RX.short(l) for l in lines[1:]))
        return out

    def _rx_refused(self, goal, text):
        """The result that ends a My regex run before its first orb, or None when it can go on. A part that no orb can
        ever bring stops it for good; one the app doesn't know needs a second Start."""
        found = goal.blocked(text)
        if not found:
            return None
        sure, why = found[0] == "never", found[1]
        if sure:
            return "CAN'T MATCH", RED, why + " Nothing was used."
        key = (goal.search.text, goal.on(text).cls)
        ok = self.__dict__.setdefault("_rx_ok", set())
        if key in ok:
            self.q.put(("log", "Rolling anyway: " + why, ACCENT))
            return None
        ok.add(key)
        return "CHECK THE REGEX", ACCENT, (why + " A run could use every orb. Nothing was used yet: press Start again to "
                                                 "roll anyway.")

    def _use_chaos(self, cfg):
        if SAFE:
            raise RuntimeError("The Safe edition never clicks or presses keys.")
        name = self._orb_ready(cfg["orb_x"], cfg["orb_y"], cfg, want="Chaos Orb")
        if name:
            cfg["orb_name"] = name                    # the craft log gets the orb really used
            tier = "Orb" if name == "Chaos Orb" else next((t for t in ("Greater", "Perfect") if name.startswith(t)), "")
            if tier and tier != cfg.get("tier", tier):
                cfg["tier"] = tier
                self.q.put(("chaos_tier", tier))
            if self._use_ctx:
                self._use_ctx = (self._use_ctx[0], name)
        if not self.__dict__.get("_orb_held"):
            pyautogui.moveTo(cfg["orb_x"], cfg["orb_y"])
            self._sleep(cfg.get("aim_ms", 30))
            if not cfg["dry_run"]:
                release_modifiers()
                self._item_at = cfg["item_x"], cfg["item_y"], cfg.get("aim_ms", 30), cfg["action_ms"], cfg.get("action_max", 0)
                self._in_hand = True
                pyautogui.click(button="right")
            self._sleep(cfg["action_ms"])
            if cfg.get("keep_orb") and not cfg["dry_run"]:
                self._hold_orb()
                if not cfg.get("shift_works"):        # once in a run: can the item still be read?
                    if not self._copy_item(cfg):
                        return self._without_shift(cfg)
                    cfg["shift_works"] = True
        pyautogui.moveTo(cfg["item_x"], cfg["item_y"])
        self._sleep(cfg.get("aim_ms", 30))
        self._pace(cfg)
        if not cfg["dry_run"]:
            if self.__dict__.get("_orb_held"):
                self._hold_orb()                      # again: had the player tapped Shift, this click would pick the item up
            pyautogui.click(button="left")
            self._orb_time = time.perf_counter()
            self._in_hand = "maybe"                   # until the item shows a new roll: the game can miss the click

    def _without_shift(self, cfg):
        """The item can't be copied while Shift is down. Let go of it and look again. Still nothing: something on Shift closed the stash.
        There it is: only the copying doesn't work (a player's PC, 23 Dec 2026), so the run goes on with a right-click for every orb."""
        self._drop_orb()
        if not self._copy_item(cfg):
            self._in_hand = False                     # it went when Shift went up, and the stash is closed: no more clicks
            raise _ShiftSkill()
        self._drop_orb(missed=True)                   # had the game not seen Shift at all, the orb would still be on the mouse
        self._orb_left = {}                           # none was used. Read the stack again: only the stash may have closed
        cfg["keep_orb"] = False
        self.q.put(("log", "Your item can't be copied while Shift is down on this PC. This run goes on with a right-click for every orb "
                           "instead. No orb was lost. For one player, resetting the keys in the game (Options > Input) fixed it.", ACCENT))
        self._use_chaos(cfg)

    def _run(self, cfg, targets):
        q = self.q
        used = 0
        result = ("IDLE", MUTED, "Stopped.")
        self._orb_left = {}
        try:
            text = self._copy_item(cfg)
            if not text:
                result = ("ERROR", RED, self._cant_read())
                return
            goal = targets[0] if isinstance(targets[0], RX.Goal) else None
            info, hits = self._check(targets, text)
            self._run_had = len(hits)                         # for the luck card
            q.put(("item", text, hits, info))
            if goal:
                q.put(("rx_item", "chaos", text))
            cls = info["item_class"]
            if not info.get("described", info["advanced"]):
                q.put(("log", "No tier names in the copied text. Checking the numbers instead.", ACCENT))
            want_cls = "" if goal else targets[0].family.cls
            if cls and want_cls and cls != want_cls:
                result = ("WRONG ITEM", RED, f"The item is {cls}, but your stats are for {want_cls}. "
                                             "Choose stats for this item type.")
                return
            if len(hits) >= cfg["need"]:
                result = ("MATCH FOUND", ACCENT, "The item already " + ("matches your regex" if goal else "has your stats")
                          + ". Nothing was used.")
                return
            if info["rarity"] and info["rarity"].lower() != "rare":
                result = ("NOT RARE", RED, f"The item is {info['rarity']}. Chaos Orbs only work on rare items.")
                return
            refused = self._cant_reach(goal, targets, cfg["need"], text)
            if refused:
                result = refused
                return
            prev = text
            stalls = 0
            limit = 5 if cfg["dry_run"] else cfg["max_chaos"]
            fast = self._fast_ready(cfg, targets, goal, text, hits) if cfg.get("fast") and cfg.get("keep_orb") else None
            while used < limit:
                if self._wait_if_paused():
                    text = self._copy_item(cfg)           # paused: look again before clicking
                    if text and text != prev:
                        info, hits = self._check(targets, text)
                        q.put(("item", text, hits, info))
                        if cls and info["item_class"] != cls:
                            result = ("WRONG ITEM", RED, f"A different item ({info['item_class']}) is under the Item position now. "
                                                         "Nothing more was used.")
                            return
                        if len(hits) >= cfg["need"]:
                            result = ("MATCH FOUND", ACCENT, f"Hit after {used} Chaos Orb(s): "
                                      + "; ".join(h.describe() for h in hits))
                            return
                        prev = text
                n, why = self._fast_orbs(cfg, fast, limit - used, used) if fast else (0, "")
                used += n
                self.clog.unread(n)
                if why == "late":                     # nothing new came after the last click: from here on as without Fast mode
                    prev = self._copy_item(cfg)
                elif not n:
                    self._use_ctx = ("Chaos spam", cfg.get("orb_name", "Chaos Orb"))
                    self._use_chaos(cfg)
                if why == "late" or not n:
                    used += 1
                    if not cfg["dry_run"]:
                        q.put(("used", used))
                    self._sleep(cfg["action_ms"])
                    text, changed = self._read_result(cfg["item_x"], cfg["item_y"], prev, cfg)
                else:                                 # n orbs, each with a new roll on the screen: read what is on the item now
                    text, changed = self._read_result_raw(cfg["item_x"], cfg["item_y"], prev, cfg)[0], True
                    self._in_hand = bool(self.__dict__.get("_orb_held")) and self._in_hand
                if fast and text:
                    fast = self._fast_true(fast, text, why)
                if not text:
                    used -= 1                         # most likely the game missed the right-click on the stack: it still has it
                    if not cfg["dry_run"]:
                        q.put(("used", used))
                    result = ("ERROR", RED, "No item under the Item position any more: " + GONE)
                    return
                info, hits = self._check(targets, text)
                q.put(("item", text, hits, info))
                if info["item_class"] and cls and info["item_class"] != cls:
                    result = ("ERROR", RED, f"A different item ({info['item_class']}) is under the Item "
                                            "position now. Stopped.")
                    return
                if len(hits) >= cfg["need"]:
                    result = ("MATCH FOUND", ACCENT, f"Hit after {used} Chaos Orb(s): "
                              + "; ".join(h.describe() for h in hits))
                    return
                if not changed and not cfg["dry_run"]:
                    used -= 1                         # the stack still has it
                    q.put(("used", used))
                    stalls += 1
                    if stalls >= cfg["stall_limit"]:
                        cfg["clicks"] = {}            # maybe not missed clicks at all: no advice on the waits
                        result = ("STOPPED", ACCENT, f"The item did not change {stalls} times in a row. The game missed the clicks "
                                                     "(try larger waits in Settings), or a Chaos Orb can't be used on this item.")
                        return
                    self._slower(cfg)
                else:
                    stalls = 0
                prev = text
            if cfg["dry_run"]:
                result = ("DRY RUN DONE", ACCENT, "5 rounds without clicking. Positions and reading work.")
            else:
                result = ("STOPPED", ACCENT, f"Used the maximum of {used} Chaos Orbs without a hit.")
        except _NoOrb as e:
            if used and not e.found and not cfg["dry_run"]:
                result = ("OUT OF ORBS", ACCENT, f"Out of Chaos Orbs after {used}. The item was not clicked again "
                                                 "and is still in place.")
            else:
                result = ("NO CHAOS ORB", RED, e.text() + " Nothing was clicked.")
        except _ShiftSkill:
            result = ("SHIFT IN THE WAY", RED, "Your item can't be read any more since the app pressed Shift. Most likely a skill or the dodge "
                                               "is on Shift or Shift + Ctrl in the game: using it closes your stash. Give it another key "
                                               "there (Options > Input), or turn off \"Keep the orb in hand\". Nothing was used.")
        except _Stopped:
            result = ("STOPPED", ACCENT, f"Stopped by you after {used} round(s) of the dry run: nothing was used."
                      if cfg.get("dry_run") else f"Stopped by you after {used} Chaos Orb(s).")
        except Exception as e:
            if pyautogui and isinstance(e, pyautogui.FailSafeException):
                result = ("ABORTED", RED, "Mouse moved into a screen corner: run aborted.")
            else:
                result = ("ERROR", RED, went_wrong(e))
        finally:
            result = self._hand_free(result)
            self._waits_note(cfg)
            q.put(("done", 0 if cfg.get("dry_run") else used) + result)

    # ---------- Fast mode: the stash search says when an orb hit (poe2_fast) ----------
    def _type_search(self, text):
        """Put a text into the search box of the open stash: Ctrl+F, all, paste, Enter. "" empties it."""
        if SAFE:
            raise RuntimeError("The Safe edition never clicks or presses keys.")
        pyperclip.copy(text)
        release_modifiers()
        pyautogui.hotkey("ctrl", "f")
        self._sleep(80)
        pyautogui.hotkey("ctrl", "a")
        if text:
            pyautogui.hotkey("ctrl", "v")
        else:
            pyautogui.press("delete")
        self._sleep(40)
        pyautogui.press("enter")
        self._sleep(350)                              # the light follows in a frame or two; the paste can take a moment

    def _fast_ready(self, cfg, targets, goal, text, hits):
        """Types the search for the wanted stats and finds the line around the item that lights up. A poe2_fast.Watch, or None: then the log says why,
        and the run goes on as always."""
        if SAFE:
            raise RuntimeError("The Safe edition never clicks or presses keys.")
        typed = False
        def off(why):
            if typed:
                self._type_search("")                 # or his whole stash stays grey
            self.q.put(("log", f"Fast mode is off for this run: {why}. It goes on the normal way.", ACCENT))
        raw = self._raw(text)
        if goal:
            want, why = goal.search.text, ""
        elif raw != text:
            return off("picked stats need the game in English. Your own regex works in every language")
        else:
            have = {i for i, t in enumerate(targets) if any(h is t for h in hits)}
            want, why = FM.stat_search([t.family.names(t.tiers) for t in targets], have, cfg["need"])
        own = FM.own_search(raw, plain=bool(goal))
        if not want or not own:
            return off(why or "the copied item shows no mod names")
        grab, rect = FM.screen(), game_rect()
        if not grab or not rect:
            return off("the app can't see the game's window")
        fast, x, y = FM.Watch(grab, RX.Search(want)), cfg["item_x"], cfg["item_y"]
        try:
            box, shots = fast.around(x, y, rect), []
            for words in (own, FM.NOTHING):
                typed = True
                self._type_search(words)
                shots.append(fast.picture(box))
            if not fast.learn_line(box, *shots, x, y):
                return off("the item didn't light up in the stash search. It has to be in your stash (a normal tab, or the big slot in the Currency "
                           "tab), not in your inventory")
            self._type_search(want)
            if fast.light() != ("lit" if fast.search.matches(raw) else "grey"):
                return off("the light of the stash search doesn't fit the item")
        except LookupError as e:
            return off(str(e))
        fast.rect = rect
        most = f", at most {round(1 / cfg['gap'])} orb{'' if cfg['gap'] == 1 else 's'} a second" if cfg.get("gap") else ", with no speed limit"
        self.q.put(("log", f"Fast mode is on{most}: the app reads the item when the stash search lights it up, and once every "
                           f"{FM.EVERY} orbs. Leave the search box alone until the run is over.", GREEN))
        return fast

    def _fast_box(self, cfg, fast):
        """Finds the item's box on the screen while the orb is in hand (it is in another place then). The mouse leaves the item for a moment, for an
        empty spot under the stash. No clicks."""
        x, y, rect = cfg["item_x"], cfg["item_y"], fast.rect
        box, H = fast.wide(rect), rect[3] - rect[1]
        pyautogui.moveTo(rect[0] + int(.152 * H), rect[1] + int(.731 * H))
        self._sleep(200)
        off = fast.picture(box)
        pyautogui.moveTo(x, y)
        self._sleep(300)
        looks = []
        for _ in range(8):
            looks.append(fast.picture(box))
            self._sleep(20)
        return fast.learn_box(box, off, looks)

    def _fast_orbs(self, cfg, fast, most, used):
        """Orb after orb while the item stays grey. (orbs that brought a new roll, why it stopped): "lit", "look" (time to read the item once), "stack" (it
        is empty), "pause", "late" (one more click, and nothing new came), "" (the screen isn't clear, or it can't start yet)."""
        if SAFE:
            raise RuntimeError("The Safe edition never clicks or presses keys.")
        x, y, at, n = cfg["item_x"], cfg["item_y"], (cfg["orb_x"], cfg["orb_y"]), 0
        def alive():
            if self.stop_event.is_set():
                raise _Stopped()
        if not self.__dict__.get("_orb_held") or self._orb_left.get(at, 0) <= 0:
            return 0, ""                              # the first orb of a stack goes the normal way: it is picked up and held then
        try:
            if fast.window is None and not self._fast_box(cfg, fast):
                fast.why = "the item's box can't be seen clearly"
                return 0, ""
            text, light = fast.look()
            while n < most:
                alive()
                if light == "grey" and n < FM.EVERY and not self.pause_event.is_set() and self._pace(cfg, .05):
                    light = fast.look()[1]            # it waited: is everything still as it was? (two pictures: .035 s)
                if self.pause_event.is_set():
                    return n, "pause"
                if light != "grey" or not fast.there(text) or tuple(pyautogui.position()) != (x, y):
                    return n, "lit" if light == "lit" else ""
                if n >= FM.EVERY:
                    return n, "look"
                if self._orb_left.get(at, 0) <= 0:
                    return n, "stack"
                self._pace(cfg)                       # the last few milliseconds
                self._orb_left[at] -= 1
                self._orb_at, self._item_at = at, (x, y, cfg.get("aim_ms", 30), cfg["action_ms"], cfg.get("action_max", 0))
                self._hold_orb()                      # again: had the player tapped Shift, this click would pick the item up
                pyautogui.click(button="left")
                self._orb_time = time.perf_counter()
                self._in_hand = "maybe"
                got = fast.next_roll(text, time.perf_counter, cfg.get("verify_ms", 1500) / 1000, alive)
                if not got:
                    return n, "late"
                text, light = got
                self._in_hand, n = False, n + 1
                self.q.put(("used", used + n))
            return n, "look"
        except LookupError as e:
            fast.why = str(e)
            return n, "late" if self._in_hand == "maybe" else ""

    def _fast_true(self, fast, text, why):
        """After the item was read: does the light tell the truth? The Watch, or None to go on without it."""
        try:
            light = fast.light()
        except LookupError:
            light = ""
        says = "lit" if fast.search.matches(self._raw(text)) else "grey"
        if light != says or why == "late":
            fast.strikes += 1
        if fast.why or light and light != says or fast.strikes >= 4:
            why = fast.why or ("the light and the item's text don't agree (was the search changed?)" if light and light != says else
                               "the screen or the server isn't steady enough")
            self.q.put(("log", f"Fast mode is off for the rest of this run: {why}.", ACCENT))
            return None
        return fast

    # ---------- Craft planner: run the route in the game ----------
    def _pl_ready_check(self):
        if INPUT_ERROR:
            self._log(INPUT_ERROR, RED, kind="pl")
            return False
        if not self.targets:
            self._set_status("NO STATS", RED, "Choose your stats first (Choose stats...).", kind="pl")
            return False
        if not self.pl_steps:
            self._set_status("NO ROUTE", RED, "Add some steps first.", kind="pl")
            return False
        pos = self._pl_positions()
        missing = [n for n, _w in self._pl_slots() if pos.get(n, (0, 0))[0] <= 0]
        if missing:
            self._set_status("NO POSITIONS", RED, "Pick these positions first: " + ", ".join(missing) + ".", kind="pl")
            return False
        where = self.vars["pl_where"].get()
        if where != "single":
            if any(self._num(f"{where}_{k}") <= 0 for k in ("x1", "y1", "x2", "y2")):
                self._set_status("NO POSITIONS", RED, "Pick the top-left and bottom-right cells first.", kind="pl")
                return False
            if not self.pl_grid.selected(where):
                self._set_status("NO CELLS", RED, "Choose the cells with your bases on the grid.", kind="pl")
                return False
        return True

    def _pl_launch(self):
        cfg = self._waits()
        cfg["max_total"] = self._num("pl_max_total", 1, 5000)
        cfg["need"] = self._num("need", 1, self.need_max())
        cfg["dry_run"] = bool(self.vars["dry_run"].get())
        cfg["pos"] = self._pl_positions()
        cfg["stop_hit"] = bool(self.vars["pl_stop_hit"].get())
        cells = None if self.vars["pl_where"].get() == "single" else self._pl_cells_xy()
        if cells:
            self.pl_grid.state = {}
            self.pl_grid.draw()
        self.stop_event.clear()
        self.pause_event.clear()
        self.pl_stats = {"total": 0, "step": 0, "used": {}, "item": 0, "items": len(cells or []), "hits": 0, "had": 0}
        if not cfg["dry_run"]:
            self._clog_start("Run route", getattr(self, "_pl_last_mean", "") or "")
        self.run_started = time.time()
        self._view("pl")["progress"].config(value=0)
        self._run_buttons(True)
        steps = [dict(st) for st in self.pl_steps]
        self._log(f"Route started: {len(steps)} step(s)" + (f" on {len(cells)} cell(s)" if cells else "") +
                  f", up to {cfg['max_total']} uses, stop when {cfg['need']} of {len(self.targets)} stat(s) are on "
                  "the item." + ("  DRY RUN: no clicks." if cfg["dry_run"] else ""), ACCENT, kind="pl")
        if any(TL.run_omen_slot(st) for st in steps):
            self._log("Omens: keep them in your inventory, all switched off (no red border). The app switches on the one a step needs, "
                      "and off again afterwards.", BLUE, kind="pl")
        elif steps:
            self._log("Make sure that no omen in your inventory is switched on (red border): an orb would use it up.", BLUE, kind="pl")
        self.worker = threading.Thread(target=self._pl_run, args=(cfg, steps, list(self.targets), cells), daemon=True)
        self.worker.start()

    def _pl_update_stats(self):
        v = self._view("pl")
        st = getattr(self, "pl_stats", {"total": 0, "step": 0})
        uses, step, tm = v["stats"]
        uses.config(text=str(st.get("total", 0)))
        if st.get("items"):
            step.config(text=f"cell {st.get('item', 0)}/{st['items']} · {st.get('hits', 0)} hit")
        else:
            step.config(text=f"{st.get('step', 0)} / {len(self.pl_steps)}")
        if self.run_started:
            secs = max(1, int(time.time() - self.run_started))
            tm.config(text=f"{secs // 60}:{secs % 60:02d}")
        mx = max(1, self._num("pl_max_total", 1))
        v["progress"].config(value=min(100, st.get("total", 0) * 100 / mx))

    def _click_at(self, x, y, button, cfg):
        if SAFE:
            raise RuntimeError("The Safe edition never clicks or presses keys.")
        pyautogui.moveTo(x, y)
        self._sleep(cfg.get("aim_ms", 30))
        if not cfg["dry_run"]:
            release_modifiers()
            pyautogui.click(button=button)
        self._sleep(cfg["action_ms"])

    # Omens of a route. A right-click switches one on, a second one off again, and when one of a stack was used the rest stays on (tried in
    # the game, 23 Dec 2026): a right-click before every orb left every second one without its omen. So the app looks for the red border.
    OMEN_VIEW = 110                                   # points around the spot: a cell is 53 wide on a 1080p screen, 105 on a 2160p one

    def _omen_look(self, x, y):
        """(is the omen at this spot switched on, the picture). None instead of yes or no where it can't be seen."""
        part = None if self.__dict__.get("_omen_blind") else screen_part(x, y, self.OMEN_VIEW)
        if not part or len(set(part)) < 10:           # one colour: the screen can't be read
            return None, None
        on = TL.omen_on(part, 2 * self.OMEN_VIEW)
        self._omen_red = self.__dict__.get("_omen_red") or on                 # seen once: from then on "no border" can be trusted
        return on, part

    def _omen_switch(self, name, on, cfg):
        """Makes sure that this omen of the route is on, or off. Clicks only when it isn't yet. False when it can't be done."""
        if SAFE:
            raise RuntimeError("The Safe edition never clicks or presses keys.")
        x, y = cfg["pos"][name]
        pyautogui.moveTo(x, y)
        self._sleep(max(60, cfg.get("aim_ms", 30)))
        for n in range(4):
            now, before = self._omen_look(x, y)
            if (self._omens.get(name, False) if now is None else now) == on:
                if n < 2 or now is None:
                    break
                self._sleep(300)                      # clicked twice: a late answer to the first click would switch it back
                if self._omen_look(x, y)[0] == on:
                    break
            if n == 3:
                self._omens[name] = not on
                return False
            release_modifiers()
            self._omens[name] = not (self._omens.get(name, False) if now is None else now)        # known also when Stop comes right now
            self._omen_pic = name, before
            pyautogui.click(button="right")
            self._sleep(cfg["action_ms"])
            waited, (now, after) = 0, self._omen_look(x, y)
            while now is not None and now != on and waited < cfg["verify_ms"]:
                self._sleep(60)
                waited += 60
                now, after = self._omen_look(x, y)
            if now is None or on and not now and before and TL.points_changed(before, after, 2 * self.OMEN_VIEW) > 60:
                self._omen_blind = True               # something changed, but not to the game's red: from here on the clicks count
                break
        self._omens[name] = on
        return True

    def _omens_only(self, want, cfg):
        """Before an orb: this omen on (None: none), the route's others off. Returns the one that can't be switched, or None."""
        for name in [n for n, on in self._omens.items() if on and n != want]:
            if not self._omen_switch(name, False, cfg):
                return name
        return want if want and not self._omen_switch(want, True, cfg) else None

    def _omens_seen(self, steps, cfg):
        """At the start and after a pause: which omens of the route are on already?"""
        if SAFE:
            raise RuntimeError("The Safe edition never clicks or presses keys.")
        for name in dict.fromkeys(TL.run_omen_slot(st) for st in steps):
            if name and not cfg["dry_run"]:
                x, y = cfg["pos"][name]
                pyautogui.moveTo(x, y)
                self._sleep(max(60, cfg.get("aim_ms", 30)))
                now = self._omen_look(x, y)[0]
                if now is not None:
                    self._omens[name] = now
                if not self.__dict__.get("_omen_red"):        # then the stacks tell whether one was used that shouldn't be
                    self._omen_left[name] = orb_stack(self._copy_at(x, y, cfg, quick=True))[0]

    def _omens_wrong(self, want, cfg):
        """After an orb, as long as no red border was ever seen: [(another omen of the route that it used up, too, how many)]."""
        out = []
        for name, had in self._omen_left.items():
            if name != want and had and (self._omen_blind or not self._omen_red):
                left = orb_stack(self._copy_at(*cfg["pos"][name], cfg, quick=had < 2))[0]
                if left < had:
                    out.append((name, had - left))
                    self._omen_left[name], self._omens[name] = left, left > 0
        return out

    def _pl_paused(self, steps, cfg):
        """_wait_if_paused for a route: its omens are off meanwhile, or the player's own orbs would use one up."""
        stuck = self._omens_only(None, cfg) if self.pause_event.is_set() else None
        if stuck:
            self.q.put(("log", f"Your {stuck} is still switched on (red border): your own orbs would use it.", ACCENT))
        paused = self._wait_if_paused()
        if paused:
            self._omens_seen(steps, cfg)
        return paused

    def _omens_off(self, result, cfg):
        """At the end of a route its omens go off, or the player's next orb would use one up. result: (label, color, detail)."""
        if SAFE:
            raise RuntimeError("The Safe edition never clicks or presses keys.")
        on, left = [], []
        for name, believed in self._omens.items():
            if result[0] in ("ABORTED", "ERROR"):     # no more clicks: the mouse is in a screen corner, or the item hangs on it
                left += [name] * believed
                continue
            try:
                x, y = cfg["pos"][name]
                now = believed
                if game_at(x, y):
                    pyautogui.moveTo(x, y)
                    time.sleep(0.15)                  # the border of a click just before takes 0.1 s
                    seen, part = self._omen_look(x, y)
                    last, pic = self.__dict__.get("_omen_pic", (None, None))
                    if believed and seen is False and last == name and pic and TL.points_changed(pic, part, 2 * self.OMEN_VIEW) > 60:
                        self._omen_blind, seen = True, None                   # on, in another color
                    now = believed if seen is None else seen
                    for _ in range(3):
                        if not now:
                            break
                        on += [name] * (name not in on)
                        release_modifiers()
                        pyautogui.click(button="right")
                        time.sleep(0.4)
                        now = self._omen_look(x, y)[0] or False               # can't be seen: the click counts
                left += [name] * now
            except Exception:                         # the mouse is in a screen corner now
                left += [name] * believed
        self._omens = {}
        if left:
            return result[:2] + (result[2] + f" Your {' and '.join(left)} {'is' if len(left) == 1 else 'are'} still switched on (red "
                                 "border): right-click to switch it off, or your next orb uses it.",)
        if on:
            self.q.put(("log", f"Switched off: {', '.join(on)}." + (" Check that there's no red border: the app can't see it here."
                                                                    if self._omen_blind or not self._omen_red else ""), MUTED))
        return result

    def _pl_one(self, cfg, steps, targets, ix, iy, used, cnt):
        """Walk the route on the item at (ix, iy). Every use is checked first (TL.can_use: a step that doesn't fit
        the item is skipped, never clicked) and read back after (_read_result: no change = out of currency or a
        wrong position, so the run stops instead of clicking blind).
        Returns (kind, label, color, detail): kind 'hit', 'end' (route over, no hit), 'empty' (no item there),
        'wrong' (another item type) or 'fatal' (stop the whole run)."""
        q = self.q
        pos = cfg["pos"]
        need = cfg["need"]

        def push(step):
            q.put(("pl_stats", {"total": cnt["total"], "step": step, "used": dict(used), "item": cnt.get("item", 0),
                                "items": cnt.get("items", 0), "hits": cnt.get("hits", 0)}))

        def look(text):
            info, hits = self._check(targets, text)
            q.put(("item", text, hits, info))
            return info, hits

        def hit_text(hits):
            return "; ".join(h.describe() for h in hits)

        text = self._copy_at(ix, iy, cfg, quick=bool(cnt.get("items")))
        if not text:
            return ("empty", "ERROR", RED, self._cant_read())
        info, hits = look(text)
        cls = info["item_class"]
        if not info.get("described", info["advanced"]) and not cnt.get("warned"):
            cnt["warned"] = True
            q.put(("log", "No tier names in the copied text. Checking the numbers instead.", ACCENT))
        want_cls = targets[0].family.cls
        if cls and want_cls and cls != want_cls:
            return ("wrong", "WRONG ITEM", RED, f"The item is {cls}, but your stats are for {want_cls}.")
        if len(hits) >= need:
            cnt["had"] = cnt.get("had", 0) + 1
            return ("hit", "MATCH FOUND", ACCENT, "The item already has your stats. Nothing was used.")
        for i, st in enumerate(steps):
            k = st.get("kind")
            label = f"Step {i + 1} ({k})"
            push(i + 1)
            if k in TL.RUN_BY_HAND:
                if cfg["dry_run"]:
                    q.put(("log", f"{label}: done by hand, skipped in a dry run.", MUTED))
                    continue
                self.pause_event.set()
                q.put(("pl_hand", f"{label}: do this by hand now, then press Resume "
                                  f"({hk_show(HOTKEYS['pause'])}) to go on."))
                self._pl_paused(steps, cfg)
                text = self._copy_at(ix, iy, cfg)
                if not text:
                    return ("fatal", "ERROR", RED, f"After {label} there is no item under the Item position.")
                info, hits = look(text)
                if len(hits) >= need:
                    return ("hit", "MATCH FOUND", ACCENT, f"Hit after {label}: {hit_text(hits)}")
                continue
            rep = st.get("repeat", "Once")
            try:
                mx = 1 if rep == "Once" else max(1, int(float(st.get("max", 1) or 1)))
            except (TypeError, ValueError):
                mx = 1
            before = len(hits)
            slot, omen = TL.run_slot(st, i), TL.run_omen_slot(st)
            n = 0
            while n < mx:
                if cnt["total"] >= cfg["max_total"]:
                    return ("fatal", "STOPPED", ACCENT, f"Used the most allowed ({cnt['total']}) without your goal.")
                if self._pl_paused(steps, cfg):
                    text = self._copy_at(ix, iy, cfg) or text      # paused: look again before clicking
                    info, hits = look(text)
                    if cls and info["item_class"] != cls:
                        return ("fatal", "WRONG ITEM", RED, f"A different item ({info['item_class']}) is under the Item position now. "
                                                            "Nothing more was used.")
                    if len(hits) >= need:
                        return ("hit", "MATCH FOUND", ACCENT, f"Hit: {hit_text(hits)}")
                ok, why = TL.can_use(st, TL.item_state(text))
                if not ok:
                    q.put(("log", f"{label}: {'skipped' if n == 0 else 'done'}, {why}.", MUTED))
                    break
                try:
                    self._orb_ready(*pos[slot], cfg)         # before the omen goes on: an empty cell lifts the item
                except _NoOrb:
                    return ("fatal", "STOPPED", ACCENT, f"{label}: no {slot} at its position (out of them, or the "
                            "position is wrong). The item was not clicked.")
                had = 0
                if omen:
                    # an empty omen stack would let the orb go through without it: read the stack first
                    held = self._copy_at(*pos[omen], cfg, quick=True)
                    if not cfg["dry_run"] and omen.lower() not in held.lower():
                        return ("fatal", "STOPPED", ACCENT, f"{label}: no {omen} at its position (out of them, or "
                                "the position is wrong). Nothing was used for this step.")
                    had = self._omen_left[omen] = orb_stack(held)[0]
                if not cfg["dry_run"]:
                    stuck = self._omens_only(omen, cfg)
                    if stuck:
                        return ("fatal", "STOPPED", ACCENT, f"{label}: the app couldn't switch your {stuck} {'on' if stuck == omen else 'off'} "
                                f"(red border = on). Nothing was used for this step. Check it before going on.")
                self._apply_orb(*pos[slot], ix, iy, cfg, checked=True)
                spent = [] if cfg["dry_run"] else [slot, omen] if omen else [slot]        # nothing is used in a dry run
                for x in spent:
                    used[x] = used.get(x, 0) + 1
                cnt["total"] += bool(spent)
                n += 1
                push(i + 1)
                new, changed = self._read_result(ix, iy, text, cfg)
                gone = spent if not new or not changed else []                            # not used after all
                if omen and new and changed and spent:
                    # a real check, not only the border: is one of the stack gone?
                    left = orb_stack(self._copy_at(*pos[omen], cfg, quick=had < 2))[0]
                    self._omens[omen], self._omen_left[omen] = 0 < left < had, left
                    gone = [omen] if left >= had else []
                more = self._omens_wrong(omen, cfg) if new and changed and spent else []
                for x, k in more:
                    used[x] = used.get(x, 0) + k
                for x in gone:
                    used[x] -= 1
                    if not used[x]:
                        del used[x]
                cnt["total"] -= slot in gone
                if gone or more:
                    push(i + 1)
                without = f" This {slot} was used without your {omen}: none of them is gone." if omen in gone and changed and new else ""
                too = f" This {slot} used your {more[0][0]}, too: it was still switched on." if more else ""
                if not new:
                    return ("fatal", "ERROR", RED, "No item under the Item position any more: " + GONE)
                if spent:
                    self.clog.roll("Run route", " + ".join([x for x in spent if x not in gone or x == slot] + [x for x, _k in more]), text, new,
                                   changed)
                info, hits = look(new)
                if info["item_class"] and cls and info["item_class"] != cls:
                    return ("fatal", "ERROR", RED, f"A different item ({info['item_class']}) is under the Item "
                                                   "position now. Stopped.")
                if len(hits) >= need:
                    return ("hit", "MATCH FOUND", ACCENT, f"Hit after {cnt['total']} use(s): {hit_text(hits)}" + ("." + without + too) * bool(without + too))
                if cfg["dry_run"]:
                    break                                        # one look per step: nothing changes anyway
                if not changed:
                    return ("fatal", "STOPPED", ACCENT, f"{label}: the item did not change. The {slot} position is wrong, or the game "
                            "missed a click (try larger waits in Settings).")
                if without:
                    return ("fatal", "STOPPED", ACCENT, f"{label}:{without}{too} It was switched on before the run, or the game missed the "
                            "click. Make sure it's off (no red border) and start again.")
                if too:
                    return ("fatal", "STOPPED", ACCENT, f"{label}:{too} Make sure it's off (no red border) and start again.")
                text = new
                if rep == "Until a stat lands" and len(hits) > before:
                    break
        if cfg["dry_run"]:
            return ("end", "DRY RUN DONE", ACCENT, "Went through every step without clicking. Positions and reading "
                                                   "work.")
        return ("end", "ROUTE DONE", ACCENT, f"The route ended with {len(hits)} of {need} stat(s). Put a new base "
                                             "under the Item position to try again.")

    def _pl_run(self, cfg, steps, targets, cells=None):
        """Run the route on one item (cells None) or on every chosen cell [(row, col, x, y)] of the inventory or a
        stash tab: each base gets the whole route; empty cells and other item types are skipped."""
        q = self.q
        self._orb_left, self._omens, self._omen_left, self._omen_blind, self._omen_red, self._omen_pic = {}, {}, {}, False, False, (None, None)
        used = {}
        cnt = {"total": 0, "item": 0, "items": len(cells or []), "hits": 0, "had": 0}      # had: finished before the first orb
        result = ("STOPPED", ACCENT, "Stopped.")
        try:
            self._omens_seen(steps, cfg)
            if not cells:
                kind, label, color, detail = self._pl_one(cfg, steps, targets, *cfg["pos"]["Item"], used, cnt)
                cnt["hits"] += kind == "hit"
                result = (label, color, detail)
                return
            result = self._pl_cells(cfg, steps, targets, cells, used, cnt)
        except _Stopped:
            result = ("STOPPED", ACCENT, f"Stopped by you after {cnt['total']} use(s).")
        except Exception as e:
            if pyautogui and isinstance(e, pyautogui.FailSafeException):
                result = ("ABORTED", RED, "Mouse moved into a screen corner: run aborted.")
            else:
                result = ("ERROR", RED, went_wrong(e))
        finally:
            result = self._omens_off(self._hand_free(result), cfg)
            q.put(("pl_stats", {"total": cnt["total"], "used": dict(used), "hits": cnt["hits"], "had": cnt["had"],
                                "item": cnt["item"], "items": cnt["items"]}))
            q.put(("pl_done",) + result)

    def _pl_cells(self, cfg, steps, targets, cells, used, cnt):
        """The route on every chosen cell; returns (label, colour, detail). Raises _Stopped."""
        q = self.q
        done = 0
        for n, (r, c, x, y) in enumerate(cells):
            self._pl_paused(steps, cfg)
            cnt["item"] = n + 1
            where = f"Cell {c + 1},{r + 1}"
            q.put(("wcell_pl", r, c, "work"))
            before = cnt["total"]
            kind, label, color, detail = self._pl_one(cfg, steps, targets, x, y, used, cnt)
            done += 1
            if kind == "fatal":
                q.put(("wcell_pl", r, c, "miss"))
                return (label, color, f"{where}: {detail}")
            if kind == "hit":
                cnt["hits"] += 1
                q.put(("wcell_pl", r, c, "hit"))
                q.put(("log", f"{where}: HIT. {detail}", GREEN))
                if cfg["stop_hit"]:
                    return ("MATCH FOUND", ACCENT, f"{where}: {detail}")
            elif kind in ("empty", "wrong") or cnt["total"] == before:
                q.put(("wcell_pl", r, c, "skip"))
                if kind == "wrong":
                    q.put(("log", f"{where}: skipped, {detail}", MUTED))
            else:
                q.put(("wcell_pl", r, c, "miss"))
                q.put(("log", f"{where}: route done, no hit.", MUTED))
            q.put(("pl_stats", {"total": cnt["total"], "item": n + 1, "items": len(cells), "hits": cnt["hits"],
                                "used": dict(used)}))
        if cfg["dry_run"]:
            return ("DRY RUN DONE", ACCENT, f"Looked at {done} cell(s) without clicking.")
        return ("DONE", ACCENT, f"{cnt['hits']} hit(s) in {done} cell(s): see the green cells."
                if cnt["hits"] else f"No hit in {done} cell(s).")

    def pl_test_positions(self):
        if self._no_input():
            return
        if INPUT_ERROR or self._running() or self._countdown_job:
            return
        pos = self._pl_positions()
        slots = [(n, pos[n]) for n, _w in self._pl_slots() if pos.get(n, (0, 0))[0] > 0]

        def go():
            def work():
                try:
                    for name, (x, y) in slots:
                        self.q.put(("log", f"Mouse on {name} ({x}, {y})", BLUE))
                        pyautogui.moveTo(x, y, duration=0.25)
                        time.sleep(1.0)
                    self.q.put(("status", "IDLE", MUTED, "Positions shown. Nothing was clicked."))
                except Exception as e:
                    self.q.put(("status", "ERROR", RED, str(e)))
            threading.Thread(target=work, daemon=True).start()
        self.run_kind = "pl"
        self._countdown(self._num("start_delay", 0, 10), lambda: (setattr(self, "run_kind", None), go()),
                        "Showing positions in {}... (no clicks)")

    # ---------- tests ----------
    def open_wizard(self, tool="chaos"):
        if self._no_input():
            return
        if INPUT_ERROR:
            self._log(INPUT_ERROR, RED)
            return
        if self._running():
            return
        SetupWizard(self, tool)

    def pick_position(self, label, xk, yk):
        if self._no_input():
            return
        if INPUT_ERROR:
            self._log(INPUT_ERROR, RED)
            return
        if self._running():
            return

        def grab():
            x, y = pyautogui.position()
            self.vars[xk].set(int(x))
            self.vars[yk].set(int(y))
            self._set_status("IDLE", MUTED, f"{label} position set to {x}, {y}.")
            self._log(f"{label} position: {x}, {y}", GREEN)
            self._save_config(quiet=True)
        self._countdown(3, grab, f"Hover the {label} in the game. Taking the position in {{}}...")

    def _corners(self, cells, kind):
        """What to pick for some cells [(row, column, x, y)], for _not_picked: the one item, or the grid's corners."""
        names = ("Top-left cell", "Bottom-right") if self.vars[f"{kind}_mode"].get() != "single" else \
            ("Base" if kind == "ta" else "Item",)
        return [(name, c[2], c[3]) for name, c in zip(names, cells[:1] + cells[-1:])]

    def _not_picked(self, spots, kind):
        """True, with a word to the player, when one of these [(name, x, y)] has no position yet: the mouse would go to
        the screen's corner, which pyautogui takes for an emergency stop."""
        names = [name for name, x, y in spots if x <= 0 or y <= 0]
        if names:
            self._set_status("NO POSITIONS", RED, f"Set the {' and '.join(names)} position{'s' * (len(names) > 1)} with Pick "
                                                  "first.", kind=kind)
        return bool(names)

    def test_positions(self):
        if self._no_input():
            return
        if INPUT_ERROR or self._running() or self._countdown_job:
            return
        cfg = {k: self._num(k) for k in ("orb_x", "orb_y", "item_x", "item_y")}
        if self._not_picked((("Chaos Orb", cfg["orb_x"], cfg["orb_y"]), ("Item", cfg["item_x"], cfg["item_y"])), "chaos"):
            return

        def go():
            def work():
                try:
                    for lbl, x, y in (("Chaos Orb", cfg["orb_x"], cfg["orb_y"]), ("Item", cfg["item_x"], cfg["item_y"])):
                        self.q.put(("log", f"Mouse on {lbl} ({x}, {y})", BLUE))
                        pyautogui.moveTo(x, y, duration=0.25)
                        time.sleep(1.2)
                    self.q.put(("status", "IDLE", MUTED, "Positions shown. Nothing was clicked."))
                except Exception as e:
                    self.q.put(("status", "ERROR", RED, str(e)))
            threading.Thread(target=work, daemon=True).start()
        self._countdown(self._num("start_delay", 0, 10), go, "Showing positions in {}... (no clicks)")

    def test_read(self):
        if self._no_input():
            return
        if INPUT_ERROR or self._running() or self._countdown_job:
            return
        cfg = dict(self._waits(), item_x=self._num("item_x"), item_y=self._num("item_y"))
        if self._not_picked((("Item", cfg["item_x"], cfg["item_y"]),), "chaos"):
            return
        targets, goal = list(self.targets), self.rxg["chaos"].goal()

        def go():
            def work():
                self.stop_event.clear()
                try:
                    text = self._copy_item(cfg)
                    if not text:
                        self.q.put(("status", "ERROR", RED, self._cant_read()))
                        return
                    if goal:
                        self._rx_tested(goal, text)
                        return
                    info, hits = self._check(targets, text)
                    self.q.put(("item", text, hits, info))
                    have = f"{len(hits)} of {len(targets)}" if targets else "no stats chosen"
                    self.q.put(("status", "IDLE", MUTED, f"Read {info['item_class'] or 'item'} "
                                f"({info['rarity'] or '?'}): {have} of your stats are on it."))
                    if not info.get("described", info["advanced"]):
                        self.q.put(("log", "No tier names in the copied text.", ACCENT))
                    if info["item_class"] and info["item_class"] not in self.affixes.classes:
                        self.q.put(("log", f"No T1/T2 list for item type '{info['item_class']}'.", RED))
                except Exception as e:
                    self.q.put(("status", "ERROR", RED, str(e)))
            threading.Thread(target=work, daemon=True).start()
        self._countdown(self._num("start_delay", 0, 10), go, "Reading the item in {}... (nothing is used)")

    def _rx_tested(self, goal, text):
        """Test on item for My regex (on the reading thread): which parts match, and whether a run could start."""
        info, missing = AX.parse_item(text), goal.missing(self._raw(text))
        self.q.put(("item", text, [], info))
        self.q.put(("rx_item", goal.mode, text))
        n = len(goal.search.terms)
        found = goal.blocked(text) if missing else None
        if not missing:
            say = "it matches your whole regex, so a run wouldn't start"
        else:
            say = f"{n - len(missing)} of {n} part{'s' if n != 1 else ''} match. Not yet: " + ", ".join(missing[:4]) \
                  + (f" and {len(missing) - 4} more" if len(missing) > 4 else "")
            if found:
                say += ". " + found[1].rstrip(".")
        self.q.put(("status", "IDLE", RED if found and found[0] == "never" else MUTED,
                    f"Read {info['item_class'] or 'item'} ({info['rarity'] or '?'}): {say}."))

    def _clog_rows(self):
        return CL.summary(self.clog.runs())

    def _clog_refresh(self):
        tv = getattr(self, "clog_tree", None)
        if tv is None:
            return
        tv.delete(*tv.get_children())
        for g in self._clog_rows():
            vals = []
            for k, _t, _w in self.clog_cols:
                v = g.get(k)
                vals.append("" if v is None else (f"{v}x" if k == "ratio" else v))
            tv.insert("", "end", values=vals)

    def _clog_copy(self):
        lines = ["\t".join(t for _k, t, _w in self.clog_cols)]
        for g in self._clog_rows():
            lines.append("\t".join("" if g.get(k) is None else str(g.get(k)) for k, _t, _w in self.clog_cols))
        self._clip_put("\n".join(lines))
        self._set_status("COPIED", GREEN, f"Craft log summary copied ({len(lines) - 1} row(s)).")

    def _clog_export(self):
        import csv
        counts = CL.mod_counts(self.clog.rolls())
        path = os.path.join(DATA_DIR, "craft_mod_counts.csv")
        try:
            with open(path, "w", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                w.writerow(("item_class", "kind", "mod", "tier", "times"))
                for (cls, kind, name, tier), n in sorted(counts.items(), key=lambda x: (x[0][0], -x[1])):
                    w.writerow((cls, kind, name, tier, n))
            self._set_status("EXPORTED", GREEN, f"{len(counts)} mod(s) written to craft_mod_counts.csv.")
        except OSError as e:
            self._set_status("ERROR", RED, f"Could not write the file: {e}")

    def _clog_open(self):
        try:
            if sys.platform == "win32":
                os.startfile(DATA_DIR)
            else:
                import subprocess
                subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", DATA_DIR])
        except Exception as e:
            self._set_status("ERROR", RED, f"Could not open the folder: {e}")

    def _clog_clear(self):
        from tkinter import messagebox
        if not messagebox.askyesno("Clear the craft log", "Delete craft_rolls.csv and craft_runs.csv? This can't "
                                                          "be undone."):
            return
        self.clog.clear()
        self._clog_refresh()
        self._set_status("CLEARED", MUTED, "Craft log cleared.")

    def _clog_start(self, tool, estimate=""):
        self.clog.enabled = bool(self.vars["craft_log"].get())
        ta = tool == "Transmute & Augment"                # with stats of its own: a route has those of Chaos spam
        card = self.rxg["ta" if ta else "chaos"]
        if tool in ("Chaos spam", "Transmute & Augment") and card.on():
            self.clog.start_run(tool, self.vars[f"{card.kind}_rx_cls"].get(), card.base_used, "regex " + card.text()[:200],
                                "", estimate)
            return
        targets = self.ta_targets if ta else self.targets
        self.clog.start_run(tool, targets[0].family.cls if targets else "", self.vars["ta_variant" if ta else "est_variant"].get(),
                            " + ".join(t.describe() for t in targets)[:200],
                            self._num("ta_need" if ta else "need", 1, self.need_max("ta" if ta else "chaos")) if targets else "",
                            estimate)

    def _alert(self, tool, label, detail, hits=0, test=False):
        """Sound / notification / Discord when a run ends, as chosen in Settings."""
        if not test:
            self.after(300, self._clog_refresh)
        try:
            event = "hit" if test else AL.event_of(tool, label, detail, hits)
            if not event or not AL.wanted(event, self.vars["alert_when"].get()):
                return
            hook = self.vars["alert_discord"].get().strip()
            if hook and not AL.valid_webhook(hook):
                self._log("Discord alert skipped: the webhook should start with https://discord.com/api/webhooks/",
                          ACCENT)
                hook = ""
            sound, toast = bool(self.vars["alert_sound"].get()), bool(self.vars["alert_toast"].get())
            AL.send(event, f"{APP_NAME}: {label}" if not test else f"{APP_NAME}: test alert", detail,
                    sound=sound, toast=toast, webhook=hook, report=lambda m: self._alert_problem(m, test))
            if test:
                ways = [w for w, on in (("sound", sound), (DK.words()["note"], toast), ("Discord", hook)) if on]
                msg = "Test alert sent: " + (", ".join(ways) if ways else "nothing is switched on") + "."
                self._log(msg, GREEN if ways else ACCENT)
                self._alert_note(msg, GREEN if ways else ACCENT)
        except Exception as e:
            self._log(f"Alert failed: {e}", RED)

    def _alert_problem(self, msg, test=False):
        """From an alert thread: say once per session (every time for a test) why an alert did not show."""
        seen = self.__dict__.setdefault("_alert_seen", set())
        if test or msg not in seen:
            seen.add(msg)
            self.q.put(("alert_note", msg, ACCENT))

    def _alert_note(self, msg, color):
        """Show an alert result under the Test alert button (and in the log)."""
        lbl = getattr(self, "alert_msg_lbl", None)
        if lbl is not None:
            try:
                lbl.configure(text=msg, foreground=color)
            except Exception:
                pass

    def test_alert(self):
        self._alert("test", "TEST", "This is how an alert looks. Hits only / Hits and stops sets when they come.",
                    test=True)
        self._save_config(quiet=True)

    def report_problem(self):
        import platform
        import webbrowser
        try:
            sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        except Exception:
            sw = sh = "?"
        try:
            tab = self.tabs.tab(self.tabs.select(), "text").strip()
        except Exception:
            tab = "?"
        info = {"Version": APP_VERSION + (" (exe)" if getattr(sys, "frozen", False) else " (script)"),
                "Python": sys.version.split()[0], "System": platform.platform(),
                "Screen": f"{sw} x {sh}", "Tab": tab, "Data folder": DATA_DIR,
                "Weights": self.pool.weight_source or "none (equal tiers)",
                "Game input": INPUT_ERROR or "ok"}
        cfg = {k: v.get() for k, v in self.vars.items()}
        text = TL.problem_report(info, cfg, self.log_lines, getattr(self, "chk_text", "") or "")
        try:
            with open(os.path.join(DATA_DIR, "problem_report.txt"), "w", encoding="utf-8") as f:
                f.write(text)
        except OSError:
            pass
        self._clip_put(text)
        url = TL.issue_url(f"Problem in {APP_VERSION}: ",
                           "What happened:\n\n\nWhat you expected:\n\n\n"
                           "(The report is on your clipboard: paste it below this line.)\n")
        try:
            webbrowser.open(url)
        except Exception:
            pass
        self._set_status("REPORT COPIED", GREEN, "Report copied and GitHub opened: paste it into the issue.")
        self._log("Problem report copied (also saved as problem_report.txt in the data folder).", GREEN)

    def copy_log(self):
        try:
            self.clipboard_clear()
            self.clipboard_append("\n".join(self.log_lines))
            v = self._view()
            self._set_status(v["status_lbl"].cget("text"), v["status_lbl"].cget("fg"), "Log copied.")
        except Exception:
            pass

    # ---------- UI updates (main thread) ----------
    def _poll(self):
        self._helper_look()
        try:
            self._sync_prices()
        except Exception as e:                          # never a reason for the window to stop listening to its runs
            log_error("prices", type(e), e, e.__traceback__)
        try:
            while True:
                msg = self.q.get_nowait()
                kind = msg[0]
                if kind == "used":
                    self.used = msg[1]
                    self._update_stats()
                elif kind == "item":
                    _, text, hits, info = msg
                    self._set_item(text, hits)
                    if hits:
                        self._log("On the item: " + "; ".join(h.describe() for h in hits), GREEN)
                elif kind == "chaos_tier":
                    self._chaos_tier(msg[1])
                elif kind == "rx_item":
                    self._rx_item(msg[1], msg[2])
                elif kind == "log":
                    self._log(msg[1], msg[2])
                elif kind == "alert_note":
                    self._log(msg[1], msg[2])
                    self._alert_note(msg[1], msg[2])
                elif kind == "status":
                    self._set_status(msg[1], msg[2], msg[3])
                elif kind == "done":
                    _, used, label, color, detail = msg
                    self.used = used
                    self._update_stats()
                    self._set_status(label, color, detail)
                    secs = int(time.time() - (self.run_started or time.time()))
                    self._log(f"{label}: {detail}  ({used} Chaos Orbs, {secs // 60}m {secs % 60}s)",
                              GREEN if label == "MATCH FOUND" else color)
                    self._alert("Chaos spam", label, detail)
                    self.clog.end_run(label, int(label == "MATCH FOUND"))
                    self._luck_after_chaos(used, label)
                    self._run_finished()
                elif kind == "ta_done":
                    _, label, color, detail = msg
                    self._ta_update_stats()
                    self._set_status(label, color, detail)
                    secs = int(time.time() - (self.run_started or time.time()))
                    st = self.ta_stats
                    self._log(f"{label}: {detail}  ({st['bases']} bases, {st['hits']} hit(s), {st['trans']} "
                              f"Transmute, {st['augs']} Augment, {secs // 60}m {secs % 60}s)",
                              GREEN if st["hits"] else color)
                    self._alert("Transmute & Augment", label, detail, st["hits"])
                    self.clog.end_run(label, st["hits"])
                    self._run_finished()
                elif kind == "cell":
                    self._ta_set_cell(msg[1], msg[2], msg[3])
                elif kind == "wcell_pl":
                    self.pl_grid.set_cell(msg[1], msg[2], msg[3])
                elif kind == "wcell_sc":
                    self.sc_grid.set_cell(msg[1], msg[2], msg[3])
                elif kind == "wcell":
                    self.wr_grid.set_cell(msg[1], msg[2], msg[3])
                elif kind == "wr_stats":
                    self.wr_stats.update(msg[1])
                    self._wr_update_stats()
                elif kind == "wr_done":
                    _, label, color, detail = msg
                    self._wr_update_stats()
                    self._set_status(label, color, detail)
                    secs = int(time.time() - (self.run_started or time.time()))
                    st = self.wr_stats
                    self._log(f"{label}: {detail}  ({st['items']} item(s), {st['good']} done, {st['chaos']} Chaos, "
                              f"{st['alch']} Alchemy, {st['exalt']} Exalted, {secs // 60}m {secs % 60}s)",
                              GREEN if st["good"] else color)
                    self._alert("Waystone roller", label, detail, st["good"])
                    self.clog.end_run(label, st["good"] - st.get("had", 0))
                    self._run_finished()
                elif kind == "pl_stats":
                    self.pl_stats.update(msg[1])
                    self._pl_update_stats()
                elif kind == "pl_hand":
                    v = self._view("pl")
                    v["pause_btn"].config(text=f"Resume ({hk_show(HOTKEYS['pause'])})")
                    self._set_status("YOUR TURN", PURPLE, msg[1], kind="pl")
                    self._log(msg[1], BLUE, kind="pl")
                elif kind == "pl_done":
                    _, label, color, detail = msg
                    self._pl_update_stats()
                    self._set_status(label, color, detail, kind="pl")
                    secs = int(time.time() - (self.run_started or time.time()))
                    used = ", ".join(f"{n} {k}" for k, n in self.pl_stats.get("used", {}).items()) or "nothing"
                    self._log(f"{label}: {detail}  (used {used}; {secs // 60}m {secs % 60}s)",
                              GREEN if label == "MATCH FOUND" else color, kind="pl")
                    self._alert("Run route", label, detail, self.pl_stats.get("hits", 0))
                    self.clog.end_run(label, self.pl_stats.get("hits", 0) - self.pl_stats.get("had", 0))
                    self._run_finished()
                elif kind == "sc_row":
                    self._sc_add_row(msg[1])
                elif kind == "sc_stats":
                    self.sc_stats.update(msg[1])
                    self._sc_update_stats()
                elif kind == "sc_done":
                    _, label, color, detail = msg
                    self._sc_update_stats()
                    self._set_status(label, color, detail, kind="sc")
                    self._log(f"{label}: {detail}", GREEN if self.sc_stats.get("keep") else color, kind="sc")
                    self._sc_best_fill()
                    self._alert("Stash scanner", label, detail, self.sc_stats.get("keep", 0))
                    self._run_finished()
                elif kind == "wcell_bn":
                    if msg[3] == "hit":
                        self.bn_new.add(msg[1:3])
                    self.bn_grid.set_cell(msg[1], msg[2], msg[3])
                elif kind == "bn_stats":
                    self.bn_stats.update(msg[1])
                    self._bn_update_stats()
                elif kind == "bn_list":
                    self._bn_show(msg[1])
                elif kind == "bn_row":
                    self._bn_mark(msg[1], msg[2])
                elif kind == "bn_more":
                    self._bn_add_rows(msg[1])
                elif kind == "bn_done":
                    self._bn_finished(*msg[1:])
                elif kind == "ta_stats":
                    self.ta_stats.update(msg[1])
                    self._ta_update_stats()
                elif kind == "hotkey":
                    if msg[1] == "stop":
                        self.stop()
                    elif msg[1] == "pause":
                        self.toggle_pause()
                    elif msg[1] == "start":
                        self.start(from_hotkey=True)
                    elif msg[1] == "check":
                        self.check_hovered()
                    elif msg[1] == "price":
                        self.check_hovered(price=True)
                elif kind == "trust":
                    self._tu_busy = False
                    self.tu_note.config(text=msg[2], fg={"real": GREEN, "changed": RED}.get(msg[1], ORANGE))
                    self._tu_sites()
                elif kind == "engine":
                    msg[1]()
                elif kind.startswith("upd_"):
                    self._update_msg(kind, msg[1:])
                elif kind == "check":
                    if self.__dict__.get("sw_on"):   # the stash sweep takes what the player copies
                        self._sw_read(msg[1])
                    elif self._helper_open():        # the live helper is what the player is looking at
                        self.g_helper.read(msg[1])
                        self.check_text(msg[1])
                    else:
                        self.tabs.select(self.check_tab_index)
                        self.check_text(msg[1], popup=True)
                elif kind == "language":
                    self.vars["game_lang"].set(msg[1])
                    self.lang_note.config(text=msg[1])
                    self._save_config(quiet=True)
                elif kind == "copied":
                    if self.__dict__.get("sw_on"):
                        self._sw_read(msg[1])
                    elif self._helper_open():
                        self.g_helper.heard(msg[1])
                elif kind == "check_price":
                    self.check_text(msg[1])
                    if "Rarity:" in (msg[1] or ""):
                        self.price_item(msg[1], popup=True)
                        if self.vars["price_open_trade"].get():
                            self.price_check()
                elif kind == "price_result":
                    self._mk_show(msg[1], msg[2])
                elif kind == "log_event":
                    self._log_event(msg[1])
                elif kind == "chat_key":
                    self._chat_action(msg[1], from_game=True)
                elif kind == "shop_result":
                    self._shop_show(*msg[1:])
                elif kind == "shop_error":
                    self._shop_busy = False
                    self.sh_note.config(text=f"Shop check failed: {msg[1]}", foreground=RED)
                elif kind == "odds":
                    self.open_odds(msg[1])
                elif kind == "odds_icons":
                    ov = getattr(self, "odds_win", None)
                    if ov is not None:
                        ov.icons_ready()
                elif kind == "shop_done":
                    self._shop_done.add(msg[1])
                    self._shop_fill()
        except queue.Empty:
            pass
        if self.run_started:
            self._update_stats()
        self.after(100, self._poll)

    def _run_finished(self):
        self._run_buttons(False)
        self.run_started = None
        self.run_kind = None
        try:
            self.bell()
        except Exception:
            pass

    def _update_stats(self):
        if self.run_kind == "ta":
            self._ta_update_stats()
            return
        if self.run_kind == "wr":
            self._wr_update_stats()
            return
        if self.run_kind == "pl":
            self._pl_update_stats()
            return
        if self.run_kind == "sc":
            self._sc_update_stats()
            return
        if self.run_kind == "bn":
            self._bn_update_stats()
            return
        v = self._view("chaos")
        used, rate, tm = v["stats"]
        used.config(text=str(self.used))
        if self.run_started:
            secs = max(1, int(time.time() - self.run_started))
            tm.config(text=f"{secs // 60}:{secs % 60:02d}")
            rate.config(text=f"{self.used * 60 / secs:.0f}")
        mx = max(1, self._num("max_chaos", 1))
        v["progress"].config(value=min(100, self.used * 100 / mx))
        if self._running() and not self.pause_event.is_set() and not self.stop_event.is_set():
            v["status_lbl"].config(text="ROLLING", fg=GREEN)
            v["detail_lbl"].config(text=f"Chaos Orb {self.used} of {self._num('max_chaos', 1)}.")

    def _set_status(self, label, color, detail="", kind=None):
        v = self._view(kind)
        v["status_lbl"].config(text=label, fg=color)
        v["detail_lbl"].config(text=detail)

    def _set_item(self, text, hits=(), kind=None):
        box = self._view(kind)["item_box"]
        box.config(state="normal")
        box.delete("1.0", "end")
        box.insert("1.0", text.strip())
        box.config(state="disabled")

    def _log(self, msg, color=TEXT, kind=None):
        line = time.strftime("%H:%M:%S  ") + msg
        self.log_lines.append(line)
        tag = {MUTED: "muted", GREEN: "green", RED: "red", ACCENT: "gold", BLUE: "blue"}.get(color)
        views = list(self.views.values()) if kind == "all" else [self._view(kind)] if self.views else []
        for v in views:
            box = v.get("log_box")
            if box is None:
                continue
            box.config(state="normal")
            box.insert("end", line + "\n", tag)
            box.see("end")
            box.config(state="disabled")

    def _close(self):
        self._log_stop = True
        self.stop_event.set()
        self._save_config(quiet=True)
        if getattr(self, "en", None) is not None:
            self.en.close()
        self.destroy()


class CellGrid:
    """A grid of inventory or stash cells to choose with the mouse (left-drag adds, right-drag removes), which
    also shows the state of each cell during a run. cells: {area: set of (row, col) or None}."""
    LEGEND = (("Selected", "sel"), ("Working", "work"), ("Done", "hit"), ("Gave up", "miss"), ("Skipped", "skip"),
              ("Not used", "off"))

    def __init__(self, app, parent, cells, area_fn, legend=None):
        self.app, self.cells, self.area_fn = app, cells, area_fn
        self.state, self.rects, self.geom, self.add = {}, {}, (10, 2, 1, 1), True
        self.legend_items = legend or self.LEGEND
        self.canvas = tk.Canvas(parent, bg=FIELD, highlightthickness=0, width=10, height=10)
        self.canvas.grid(row=1, column=0, rowspan=3, sticky="w")
        legend = ttk.Frame(parent, style="Card.TFrame")
        legend.grid(row=1, column=1, sticky="nw", padx=(16, 0))
        for name, key in self.legend_items:
            row = ttk.Frame(legend, style="Card.TFrame")
            row.pack(anchor="w", pady=1)
            tk.Label(row, bg=app.CELL[key], width=2).pack(side="left", padx=(0, 6))
            ttk.Label(row, text=name, style="Muted.TLabel").pack(side="left")
        brow = ttk.Frame(parent, style="Card.TFrame")
        brow.grid(row=2, column=1, sticky="sw", padx=(16, 0), pady=(8, 0))
        ttk.Button(brow, text="All", width=5, command=lambda: self.select_all(True)).pack(side="left")
        ttk.Button(brow, text="None", width=5, command=lambda: self.select_all(False)).pack(side="left", padx=(6, 0))
        self.lbl = ttk.Label(parent, text="", style="Muted.TLabel")
        self.lbl.grid(row=4, column=0, columnspan=2, sticky="w", pady=(6, 0))
        Tooltip(self.canvas, "Left-drag to choose the cells that hold items, right-drag to remove cells.")
        for ev, add in (("<ButtonPress-1>", True), ("<ButtonPress-3>", False)):
            self.canvas.bind(ev, lambda e, a=add: self._press(e, a))
        for ev in ("<B1-Motion>", "<B3-Motion>"):
            self.canvas.bind(ev, self._drag)

    def area(self):
        a = self.area_fn()
        return a if a in TA_GRIDS else None

    def selected(self, area=None):
        area = area or self.area()
        if not area:
            return set()
        cols, rows = TA_GRIDS[area]
        cells = self.cells.get(area)
        if cells is None:
            cells = self.cells[area] = {(r, c) for r in range(rows) for c in range(cols)}
        return cells

    def draw(self):
        area = self.area()
        if not area:
            return
        cols, rows = TA_GRIDS[area]
        size = {"inventory": 26, "stash": 20, "quad": 11}[area]
        gap = 2 if area != "quad" else 1
        cv = self.canvas
        cv.delete("all")
        cv.config(width=cols * (size + gap) + gap, height=rows * (size + gap) + gap)
        self.geom = (size, gap, cols, rows)
        self.rects = {}
        sel = self.selected(area)
        for r in range(rows):
            for c in range(cols):
                x, y = gap + c * (size + gap), gap + r * (size + gap)
                st = self.state.get((r, c)) or ("sel" if (r, c) in sel else "off")
                self.rects[(r, c)] = cv.create_rectangle(x, y, x + size, y + size, fill=self.app.CELL[st],
                                                         outline="")
        self.lbl.config(text=f"{len(sel)} of {cols * rows} cells chosen")

    def _at(self, e):
        size, gap, cols, rows = self.geom
        c, r = int((e.x - gap) // (size + gap)), int((e.y - gap) // (size + gap))
        return (r, c) if 0 <= r < rows and 0 <= c < cols else None

    def _press(self, e, add):
        if self.app._running():
            return
        self.state = {}
        self.add = add
        self._drag(e)

    def _drag(self, e):
        if self.app._running() or not self.area():
            return
        cell = self._at(e)
        if not cell or cell not in self.rects:
            return
        sel = self.selected()
        (sel.add if self.add else sel.discard)(cell)
        self.canvas.itemconfig(self.rects[cell], fill=self.app.CELL["sel" if cell in sel else "off"])
        cols, rows = TA_GRIDS[self.area()]
        self.lbl.config(text=f"{len(sel)} of {cols * rows} cells chosen")

    def select_all(self, on):
        area = self.area()
        if not area or self.app._running():
            return
        cols, rows = TA_GRIDS[area]
        self.cells[area] = {(r, c) for r in range(rows) for c in range(cols)} if on else set()
        self.state = {}
        self.draw()

    def set_cell(self, r, c, state):
        self.state[(r, c)] = state
        rect = self.rects.get((r, c))
        if rect:
            self.canvas.itemconfig(rect, fill=self.app.CELL.get(state, self.app.CELL["sel"]))

    def clear_states(self):
        self.state = {}
        self.draw()


class SearchBox:
    """A player's own search text (poe2_regex.Search): the box to paste it in, the saved searches and what is wrong with it.
    kind: which settings it uses ("<kind>_rx")."""
    MODES = ("Own", "Gear", "Waystones", "Tablet")        # the saved searches it offers
    TEST_HINT = ""

    def __init__(self, app, kind):
        self.app, self.kind = app, kind
        self.error, self._parsed, self._replace = "", (None, None), ""

    def _build(self, f, height=3, buttons=()):
        """Rows 0 to 4 of f: the saved searches, the box, its buttons ((text, tip, command) more), a name to save it under
        and a note."""
        app = self.app
        r0 = ttk.Frame(f, style="Card.TFrame")
        r0.grid(row=0, column=0, sticky="ew", pady=(0, 6))
        ttk.Label(r0, text="Saved", style="Muted.TLabel").pack(side="left", padx=(0, 8))
        self.saved_var = tk.StringVar(value="")
        self.saved_box = ttk.Combobox(r0, textvariable=self.saved_var, state="readonly", width=34)
        self.saved_box.pack(side="left")
        self.saved_box.bind("<<ComboboxSelected>>", lambda e: self.pick_saved(self.saved_var.get()))
        self.saved_box.bind("<Button-1>", lambda e: self.saved_box.config(values=self.saved_labels()))
        Tooltip(self.saved_box, "The same list as SAVED SEARCHES on the Search regex page.")

        self.entry = tk.Text(f, wrap="char", bg=FIELD, fg=ACCENT, insertbackground=TEXT, relief="flat", padx=8, pady=6,
                             height=height, width=40, font=("Consolas", 10), highlightthickness=1,
                             highlightbackground=BORDER, highlightcolor=ACCENT, undo=True)
        self.entry.grid(row=1, column=0, sticky="ew")
        self.entry.insert("1.0", app.vars[f"{self.kind}_rx"].get())
        self.entry.bind("<KeyRelease>", lambda e: self._typed())

        r2 = ttk.Frame(f, style="Card.TFrame")
        r2.grid(row=2, column=0, sticky="ew", pady=(8, 0))
        for text, tip, cmd in (("Paste", "Puts the regex you copied in the box.", self.paste),
                               ("Save as...", "Keeps this regex under a name, for all three rollers, the Forgemaster's Bench "
                                              "and the Search regex page.", self._ask_name)) + tuple(buttons):
            b = ttk.Button(r2, text=text, command=cmd)
            b.pack(side="left", padx=(0, 6))
            Tooltip(b, tip)
        self.name_row = ttk.Frame(f, style="Card.TFrame")
        self.name_row.grid(row=3, column=0, sticky="w", pady=(8, 0))
        self.name_var = tk.StringVar(value="")
        en = ttk.Entry(self.name_row, textvariable=self.name_var, width=28)
        en.pack(side="left")
        en.bind("<Return>", lambda e: self._save_clicked())
        ttk.Button(self.name_row, text="Save", style="Accent.TButton", command=self._save_clicked).pack(
            side="left", padx=(6, 0))
        self.name_entry = en
        self.name_row.grid_remove()
        self.note = tk.Label(f, text="", bg=CARD, fg=MUTED, font=("Segoe UI", 9), anchor="w", justify="left")
        self.note.grid(row=4, column=0, sticky="ew", pady=(6, 0))
        app._fit_wrap(self.note)
        self._say("")

    # ---------- the text ----------
    def text(self):
        return (self.app.vars[f"{self.kind}_rx"].get() or "").strip()

    def search(self):
        """The poe2_regex.Search of the text, or None (self.error says why)."""
        text = self.text()
        if self._parsed[0] != text:
            try:
                self._parsed, self.error = (text, RX.Search(text)), ""
            except RX.SearchError as e:
                self._parsed, self.error = (text, None), str(e)
        return self._parsed[1]

    def set_text(self, text):
        text = RX.clean(text)
        self._say("")
        self.app.vars[f"{self.kind}_rx"].set(text)
        self.entry.delete("1.0", "end")
        self.entry.insert("1.0", text)
        self.refresh()

    def _typed(self):
        text = RX.clean(self.entry.get("1.0", "end"))
        if text != self.text():
            self.app.vars[f"{self.kind}_rx"].set(text)
            self.saved_var.set("")
            self._say("")
            self.refresh()

    def paste(self):
        try:
            text = self.app.clipboard_get()
        except Exception:
            text = ""
        if not (text or "").strip():
            self._say("Nothing to paste: copy your regex first.", RED)
        elif "Rarity:" in text and "--------" in text:
            self._say("That's an item, not a regex." + self.TEST_HINT, RED)
        else:
            self.saved_var.set("")
            self.set_text(text)

    def _say(self, text, color=MUTED):
        self.note.config(text=text, fg=color)
        (self.note.grid if text else self.note.grid_remove)()

    def refresh(self):
        """After every change of the text."""

    # ---------- saved searches (one list with the Search regex page) ----------
    def _saved(self):
        """{label: name} of the saved searches this page can use."""
        return {self.app._rx_saved_label(n, e): n for n, e in sorted(self.app._rx_saved_all().items(),
                                                                    key=lambda x: x[0].lower())
                if isinstance(e, dict) and e.get("mode") in self.MODES}

    def saved_labels(self):
        return list(self._saved())

    def pick_saved(self, label):
        name = self._saved().get(label)
        if name:
            self.set_text(self.app.rx_saved_text(name))

    def _ask_name(self):
        if self.name_row.winfo_ismapped():
            self.name_row.grid_remove()
            return
        self._replace = ""
        self.name_row.grid()
        self.name_entry.focus_set()

    def _save_clicked(self):
        msg = self.save_as(self.name_var.get())
        done = msg.startswith("Saved")
        self._say(msg, GREEN if done else ORANGE)
        if done:
            self.name_row.grid_remove()

    def save_as(self, name):
        """Keeps the regex in the saved searches. Returns what to tell the player; a taken name asks once first."""
        name = (name or "").strip()
        if not name:
            return "Type a name first."
        if self.search() is None:
            return self.error
        saved = self.app._rx_saved_all()
        if name in saved and self._replace != name:
            self._replace = name
            return f'"{name}" is already saved. Press Save again to replace it.'
        self._replace = ""
        saved[name] = {"mode": "Own", "text": self.text()}
        self.app._rx_store(saved, select=name)
        self.saved_box.config(values=self.saved_labels())
        self.saved_var.set(next((l for l, n in self._saved().items() if n == name), ""))
        return f'Saved "{name}".'


class _BenchHands:
    """What a run at the Forgemaster's Bench does to the game (see poe2_bench.Run): every look and every click is one of the
    app's own, so Stop, Pause and the Safe edition's block count for them too."""

    def __init__(self, app, cfg):
        self.app, self.cfg = app, cfg

    def copy(self, spot, sure=False):
        return self.app._copy_at(*spot, self.cfg, quick=not sure)

    def raw(self, text):
        return self.app._raw(text)

    def move(self, spot):
        self.app._ctrl_click(*spot, self.cfg)

    def press(self, spot):
        self.app._click_at(*spot, "left", self.cfg)

    def hover(self, spot):
        pyautogui.moveTo(*spot)

    def wait(self, ms=None):
        self.app._sleep(self.cfg["action_ms"] if ms is None else ms)

    def pause(self):
        self.app._wait_if_paused()

    def identify(self, spot, text):
        scroll = self.cfg["scroll"]
        try:
            self.app._orb_ready(*scroll, self.cfg, "Scroll of Wisdom")
        except _NoOrb as e:
            raise BN.NoScrolls(e.text() if e.found else "You're out of Scrolls of Wisdom.") from None
        self.app._apply_orb(*scroll, *spot, self.cfg, checked=True)
        text, changed = self.app._read_result_raw(*spot, text, self.cfg)
        if not changed or not text:
            if text:                                  # else the item was picked up: no more clicks there
                self.app._drop_orb(missed=True)
            self.app._in_hand = False
            raise BN.Stop("STOPPED", "The scroll didn't identify the new item. Check the Scroll of Wisdom position.")
        return text


class KeepSearch(SearchBox):
    """What must never go into the Forgemaster's Bench: the player's own search text."""

    def __init__(self, app, parent):
        super().__init__(app, "bn")
        self._build(parent, height=2)
        self.refresh()

    def refresh(self):
        broken = bool(self.text()) and self.search() is None
        self._say(f"This search can't be used: {self.error}" if broken else "", RED)
        self.app.bn_stale = self.app._running()          # a run keeps its own list: this one follows when it's over
        if self.app.bn_things and not self.app.bn_stale:
            self.app._bn_replan()


class RegexGoal(SearchBox):
    """The "Pick stats / My regex" switch on a roller's goal card, and what My regex shows: the player's own search text,
    the stats the app recognizes in it, their odds and the cost (poe2_regex does the reading). kind: "chaos", "ta" or
    "wr". The page builds its picked stats into .stats, which shows while the switch is on the first choice."""
    FIRST = {"chaos": "Pick stats", "ta": "Pick stats", "wr": "Pick mods"}
    MARKS = {"ok": ("✓", GREEN), "unknown": ("?", ORANGE), "never": ("✕", RED)}
    SHOW = 3                                      # stats named per part before "and N more"
    TEST_HINT = " Use Test on item to check one."

    def __init__(self, app, parent, kind):
        super().__init__(app, kind)
        self.item = None                          # the copied item the odds go by (Test on item, or a run's first read)
        self.rec, self.status, self.mean, self.res, self.shown, self.tag_note = None, "", None, None, [], ""
        self.found = self.cost = self.tip_text = self.base_used = ""
        self._known, self._others, self._kinds, self.same_base = {}, {}, {}, False
        self._seq, self._job = 0, None
        V = app.vars
        sw = ttk.Frame(parent, style="Card.TFrame")
        sw.grid(row=1, column=0, columnspan=6, sticky="w", pady=(0, 10))
        for i, (key, text) in enumerate((("stats", self.FIRST[kind]), ("regex", "My regex"))):
            b = ttk.Radiobutton(sw, text=text, value=key, variable=V[f"{kind}_goal"], command=self.mode_changed)
            b.pack(side="left", padx=(0, 14))
        Tooltip(b, "Paste a search you already use in the game (from poe2.re, for example). The run stops when the "
                   "item matches it, the way the game's search box would.")
        self.stats = ttk.Frame(parent, style="Card.TFrame")
        self.stats.grid(row=2, column=0, columnspan=6, sticky="ew")
        self.stats.columnconfigure(0, weight=1)
        self.box = f = ttk.Frame(parent, style="Card.TFrame")
        f.grid(row=2, column=0, columnspan=6, sticky="ew")
        f.columnconfigure(0, weight=1)
        self._build(f, buttons=(("Test on item", "Copies the item under your saved position and shows which parts match. "
                                 "Nothing is used. The odds then go by that item.", self.test),))

        if kind != "wr":
            r5 = ttk.Frame(f, style="Card.TFrame")
            r5.grid(row=5, column=0, sticky="w", pady=(6, 0))
            ttk.Label(r5, text="Odds for", style="Muted.TLabel").pack(side="left", padx=(0, 8))
            self.cls_var = tk.StringVar(value=V[f"{kind}_rx_cls"].get() or "Auto")
            self.cls_box = ttk.Combobox(r5, textvariable=self.cls_var, state="readonly", width=20,
                                        values=["Auto"] + app.affixes.class_names())
            self.cls_box.pack(side="left")
            self.cls_box.bind("<<ComboboxSelected>>", lambda e: self._cls_picked(self.cls_var.get()))
            Tooltip(self.cls_box, "Auto: the app works out which item types your regex fits.")
            self.base_btn = ttk.Button(r5, text="Any base  ▾", command=self._pick_base)
            self.base_btn.pack(side="left", padx=(6, 0))
            Tooltip(self.base_btn, "Which base the odds are for. Only the odds use it: the run goes by the item itself.")
            r6 = ttk.Frame(f, style="Card.TFrame")
            r6.grid(row=6, column=0, sticky="w", pady=(6, 0))
            if kind == "chaos":
                ttk.Label(r6, text="Chaos Orb", style="Muted.TLabel").pack(side="left", padx=(0, 8))
                cb = ttk.Combobox(r6, textvariable=V["est_chaos_tier"], values=["Orb", "Greater", "Perfect"],
                                  state="readonly", width=9)
                cb.pack(side="left", padx=(0, 14))
                cb.bind("<<ComboboxSelected>>", lambda e: (app.update_estimate(), self.refresh()))
                Tooltip(cb, "Regular, Greater (added mod is level 35+) or Perfect (50+). A run reads your stack and sets "
                            "this by itself.")
            ttk.Label(r6, text="Item level", style="Muted.TLabel").pack(side="left", padx=(0, 8))
            sp = ttk.Spinbox(r6, textvariable=V["est_ilvl"], from_=1, to=100, increment=1, width=5,
                             command=self._ilvl_changed)
            sp.pack(side="left")
            sp.bind("<KeyRelease>", lambda e: self._ilvl_changed())
            Tooltip(sp, "The item level the odds are for. Test on item, or a run, uses your item's own.")
        self.found_lbl = tk.Label(f, text="", bg=CARD, fg=MUTED, font=("Segoe UI", 9), anchor="w")
        self.found_lbl.grid(row=7, column=0, sticky="w", pady=(10, 2))
        self.list = tk.Frame(f, bg=CARD)
        self.list.grid(row=8, column=0, sticky="ew")
        self.list.columnconfigure(3, weight=1)
        self.list.bind("<Configure>", self._wrap)
        self.cost_lbl = tk.Label(f, text="", bg=CARD, fg=ACCENT, font=("Segoe UI Semibold", 10), anchor="w",
                                 justify="left")
        self.cost_lbl.grid(row=9, column=0, sticky="ew", pady=(8, 0))
        app._fit_wrap(self.cost_lbl)
        self.cost_tip = Tooltip(self.cost_lbl, "")
        ttk.Label(f, text={"chaos": "Stops when the item matches the whole regex.",
                           "ta": "A base is a hit when it matches the whole regex.",
                           "wr": "An item is done when it matches the whole regex."}[kind],
                  style="Muted.TLabel").grid(row=10, column=0, sticky="w", pady=(6, 0))
        self._wraps = []
        self.mode_changed(first=True)

    # ---------- the switch ----------
    def on(self):
        return self.app.vars[f"{self.kind}_goal"].get() == "regex"

    def mode_changed(self, first=False):
        show, hide = (self.box, self.stats) if self.on() else (self.stats, self.box)
        hide.grid_remove()
        show.grid()
        if self.on():
            self.refresh()
        if not first:
            self.app._save_config(quiet=True)

    def test(self):
        {"chaos": self.app.test_read, "ta": self.app.ta_test_read, "wr": self.app.wr_test_read}[self.kind]()

    @property
    def MODES(self):
        return ("Own", self.app.vars["wr_table"].get()) if self.kind == "wr" else ("Own", "Gear")

    def pick_saved(self, label):
        name = self._saved().get(label)
        entry = self.app._rx_saved_all().get(name) or {}
        if entry.get("mode") == "Gear" and entry.get("cls") in self.app.pool.data:
            self.app.vars[f"{self.kind}_rx_cls"].set(entry["cls"])
            self.app.vars[f"{self.kind}_rx_base"].set("")
            self.item = None
        super().pick_saved(label)

    # ---------- the item and base the odds are for ----------
    def set_item(self, text):
        """The odds go by this copied item: its type, base, item level and the mods that stay on it."""
        info = AX.parse_item(text)
        if self.kind != "wr" and info["item_class"] in self.app.pool.data:
            self.app.vars[f"{self.kind}_rx_cls"].set(info["item_class"])
            self.app.vars[f"{self.kind}_rx_base"].set(AX.find_base(text, info, self.app.pool) or "")
        self.item = text
        self.refresh()

    def base_changed(self):
        self.item = None
        self.refresh()

    def _cls_picked(self, cls):
        self.app.vars[f"{self.kind}_rx_cls"].set("" if cls == "Auto" else cls)
        self.app.vars[f"{self.kind}_rx_base"].set("")
        self.base_changed()

    def _ilvl_changed(self):
        self.item = None                                  # the tested item has a level of its own
        self.app.refresh_cost()

    def _base_label(self):
        """The base the odds are for. Without a choice: "Any base" when it makes no difference for this search, else
        "Like <base>" for the one that was used."""
        if self.app.vars[f"{self.kind}_rx_base"].get() or not self.base_used:
            return self.base_used or "Any base"
        return "Any base" if self.same_base else f"Like {self.base_used}"

    def _cls(self):
        """The item type the odds are for: the chosen one, or on Auto the one that fits."""
        return self.app.vars[f"{self.kind}_rx_cls"].get() or (self.rec.cls if self.rec else "")

    def _pick_base(self):
        cls = self._cls()
        if cls not in self.app.pool.data:
            self._say("Choose an item type first.", RED)
            return

        def picked(base):
            self.app.vars[f"{self.kind}_rx_cls"].set(cls)
            self.app.vars[f"{self.kind}_rx_base"].set(base)
            self.base_changed()
        BaseMenu(self.app, self.base_btn, self.app.pool, cls, self.base_used, picked)

    def known_for(self, cls, base, item=None):
        """poe2_regex.Known for a base (base "": every base of the type), with the mods a rune in the item adds."""
        table = {"Waystones": "Waystones", "Tablet": "Tablet"}.get(cls)
        if self.kind == "wr" or table == "Waystones":
            key = ("maps", table or "Waystones", "")
        else:
            rune = self.app.pool.rune_named(AX.rune_kind_of(item)) if item else ""
            key = (cls, base, rune if rune in self.app.pool.runes_for(cls) else "")
        if key not in self._known:
            if len(self._known) > 80:
                self._known.clear()
            if key[0] == "maps":
                self._known[key] = RX.known_maps(self.app.extra.maps.get(key[1], []), key[1] == "Waystones")
            else:
                A, pools = self.app, self.app.pool.data.get(cls, {})
                pools = [A.pool.with_rune(cls, base, key[2])] if base in pools else \
                    list({id(p): p for p in pools.values()}.values())
                if cls not in self._others:
                    self._others[cls] = RX.other_groups(cls, A.pool.data, A.extra, A._g_essences())
                self._known[key] = RX.known_union(pools, A.extra.names, own=A.pool.own_lines(cls, base),
                                                  implicits=A.pool.implicits(base), others=self._others[cls])
        return self._known[key]

    def _base_of(self, cls, text):
        return AX.find_base(text, AX.parse_item(text), self.app.pool) if cls in self.app.pool.data else ""

    def goal(self):
        """The goal of a run: a poe2_regex.Goal, or None when picked stats are the goal or the regex is broken."""
        search = self.search() if self.on() else None
        if search is None:
            return None
        return RX.Goal(search, self.known_for, self.app.extra.names, self._base_of, mode=self.kind,
                       min_level=self.app.chaos_min_level() if self.kind == "chaos" else 0)

    # ---------- odds and cost ----------
    def refresh(self, now=False):
        """Works out the list and the cost again, a moment after the last change and off the window's thread."""
        self._seq += 1
        if self._job:
            try:
                self.app.after_cancel(self._job)
            except Exception:
                pass
            self._job = None
        if not self.on():
            return
        if now:
            self._start()
        else:
            self._job = self.app.after(350, lambda: self._start(thread=True))

    def _start(self, thread=False):
        self._job = None
        seq, search, A, V, k = self._seq, self.search(), self.app, self.app.vars, self.kind
        if search is None:
            self._show(seq, None, None, {})
            return
        opt = {"cls": "Waystones" if k == "wr" else V[f"{k}_rx_cls"].get(), "base": "", "item": self.item,
               "ilvl": A._num("est_ilvl", 1, 100), "min": A.chaos_min_level() if k == "chaos" else 0}
        if k == "wr":
            opt["cls"] = V["wr_table"].get()
        else:
            opt["base"] = V[f"{k}_rx_base"].get()
        if k == "ta":
            opt.update(trans=AX.ORB_TIERS.get(V["ta_trans_tier"].get(), 0), aug=AX.ORB_TIERS.get(V["ta_aug_tier"].get(), 0),
                       use_aug=bool(V["ta_use_aug"].get()))

        def show(rec, res):
            if not thread:
                self._show(seq, rec, res, opt)
                return
            try:
                A.after(0, lambda: self._show(seq, rec, res, opt))
            except Exception:                            # the window was closed meanwhile
                pass

        def work():
            try:
                if k != "wr" and not opt["cls"]:
                    fits, why = self._types(search, opt)
                    if len(fits) != 1:
                        show(None, {"types": why})
                        return
                    opt["cls"] = fits[0]
                rec = self._recognize(search, opt)
                show(rec, None)
                res = self._cost(rec, opt, lambda: seq != self._seq)
                show(rec, res or {})
            except Exception as e:                       # a surprise in a player's regex must not kill the card
                log_error("my regex", type(e), e, e.__traceback__)
                show(None, {"error": f"Couldn't work out the odds: {e}"})
        if thread:
            threading.Thread(target=work, daemon=True).start()
        else:
            work()

    def _types(self, search, opt):
        """(item types, what to tell the player) for a regex without a chosen type: where all of it can be on one item.
        With parts the app doesn't know, the types that have the most of the rest."""
        A, fits, have, lost = self.app, {}, [], None
        for cls in A.affixes.class_names():
            rec = RX.recognize(search, self.known_for(cls, ""), A.extra.names, cls, "", self.kind, None, opt["ilvl"],
                               opt["min"], (9, 9))                    # room is judged later, base by base
            here = {r.term.text for r in rec.rows if r.kind == "unknown"}
            lost = here if lost is None else lost & here
            if rec.status() == "done" and not any(r.own for r in rec.rows):
                return [cls], ""                                      # only about the item itself: any type says so
            if rec.status() == "done":
                have.append(cls)                                      # each item of this type has it: nothing to roll for
            elif rec.status() not in ("never", "none", "noodds"):
                fits[cls] = len(here)
        if have and not fits:
            fits = {cls: 0 for cls in have}
        best = [c for c in fits if fits[c] == min(fits.values())]
        if not best:
            return [], ("The app doesn't recognize " + " or ".join(f'"{x}"' for x in sorted(lost)) + "." if lost else
                        "No item type can have all of this at this item level.")
        names = " and ".join(best) if len(best) < 3 else f"{len(best)} item types ({', '.join(best[:4])}" + \
            ("..." if len(best) > 4 else "") + ")"
        return best, f"This fits {names}. Choose one for the odds."

    def _recognize(self, search, opt):
        """The search on the chosen base; with none chosen, the best base that can roll for every part."""
        A, cls, base = self.app, opt["cls"], opt["base"]
        get = lambda b: RX.recognize(search, self.known_for(cls, b, opt["item"]), A.extra.names, cls, b, self.kind,
                                     opt["item"], opt["ilvl"], opt["min"], A.pool.slots(cls, b))
        self.same_base = False
        if self.kind == "wr" or base or cls not in A.pool.data:
            return get(base)
        seen, best = {}, {}                                   # seen: one base of each kind that differs for this search
        for b, key, forms in self._base_kinds(cls):
            own = [RX.own_match(t.rx, forms) for t in search.terms]
            seen.setdefault((key, tuple((line, bool(some)) for line, some in own)), b)
        # "Any base" when the usual ones are all alike; one that has a wanted part anyway is only cheaper
        usual = [b for (key, own), b in seen.items() if key[1] == A.pool.slots(cls)
                 and not any(line and not t.neg for t, (line, _some) in zip(search.terms, own))]
        for b in seen.values():
            rec = get(b)
            if rec.status() not in ("never", "done"):
                self.same_base = usual == [b]
                return rec
            best.setdefault(rec.status(), rec)
        return best.get("done") or best.get("never") or get("")

    def _base_kinds(self, cls):
        """[(base, its mods and slots, its own lines)] of an item type, best bases first, without the ones where only the
        numbers of their own lines differ."""
        if cls not in self._kinds:
            pool, kinds = self.app.pool, {}
            for b in sorted(pool.data[cls], key=lambda b: -pool.level(cls, b)):
                own = RX.Own(pool.own_lines(cls, b), pool.implicits(b))
                key = (id(pool.data[cls][b]), pool.slots(cls, b))
                kinds.setdefault((key, own.shape()), (b, key, own.forms()))
            self._kinds[cls] = list(kinds.values())
        return self._kinds[cls]

    def _cost(self, rec, opt, stop):
        """The simulated cost where the odds are known (poe2_affixes.summarize), or {"p", "augs"} per base."""
        if rec.status() not in ("exact", "atleast"):
            return None
        if self.kind == "ta":
            return rec.transaug(opt["ilvl"] if not opt["item"] else None, opt["trans"], opt["aug"], opt["use_aug"])
        sim = rec.simulate(trials=600, max_rolls=COST_ORBS, budget=COST_ORBS, stop=stop)
        return AX.summarize(sim) or {"easy": sim["easy"]}

    def _show(self, seq, rec, res, opt):
        """Fills the card. res None: the cost is still being worked out."""
        if seq != self._seq:
            return
        self.rec, self.mean, self.res, self.shown, self.tip_text, self.tag_note = rec, None, None, [], "", ""
        if rec is None:
            self.base_used, self.found = "", ""
            self.status = "types" if (res or {}).get("types") else "broken"
            self.cost = (res or {}).get("types") or (res or {}).get("error") or self.error
        else:
            self.base_used, self.status = rec.base, rec.status()
            self.shown, self.tag_note = [self._row(r, opt) for r in rec.rows], self._tag_text(rec)
            asked = [s for r, s in zip(rec.rows, self.shown) if not r.implied]
            known = sum(1 for s in asked if s["mark"] != "unknown")
            auto = "" if self.kind == "wr" or self.app.vars[f"{self.kind}_rx_cls"].get() else f"  ·  {rec.cls}"
            self.found = f"Recognized {known} of {len(asked)} part{'s' if len(asked) != 1 else ''}" + (
                "" if self.kind == "wr" else "  ·  odds for your item" if self.item else auto + f"  ·  item level {rec.ilvl}")
            self.cost = self._cost_text(rec, res)
            if res is not None:
                self.app._rx_odds_ready(self)
        self._draw()

    def _cost_text(self, rec, res):
        A, status = self.app, rec.status()
        if status == "never":                             # the list already says why, when one part is to blame
            return "This regex can never match this item." if any(r.kind == "never" for r in rec.rows) else rec.why_never()
        if status == "noodds":
            return "No odds for this item type: nobody knows how likely its mods are."
        if status == "done":
            return "The item itself matches this already, so there is nothing to roll for."
        if status == "none":
            return "Cost unknown: no stat recognized."
        if status == "unknown":
            return "Cost unknown: " + ("your item already has every part the app recognizes." if rec.has_known() else
                                       "it only works with a mod your item has now, which an orb can take off for good."
                                       if rec.only_now() else
                                       "something the app has no odds for could finish it sooner.")
        if res is None:
            return "Working out the cost..."
        if res.get("easy"):
            return "Almost any rare matches this already: 1 or 2 Chaos (estimate)."
        if "mean" not in res and "p" not in res:
            return "Can't roll on this base at this item level."
        weighted, least = A.pool.is_weighted(rec.cls, rec.base), status == "atleast"
        notes = (WEIGHTED_NOTE if weighted else WEIGHT_WARN) + " Two mods that only match added up aren't counted."
        if self.kind == "ta":
            text = A.ta_cost_text(dict(res, weighted=weighted), least)
            self.tip_text = TA_TIP + notes
            return re.sub(r"bases", "bases (estimate)", text, count=1) if res["p"] else text
        if res["mean"] is None:
            self.tip_text = RARE_GOAL + " " + notes
            return A.chaos_more_than(res["floor"]).replace(A.chaos_name(), A.chaos_name() + " (estimate)", 1)
        n = lambda x: f"{AX.about(x, res['hits']):,}"
        self.res = res if weighted and not least else None               # what a run's luck is measured against
        self.mean = res["mean"] if self.res else None
        text = f"{'At least ' if least else ''}≈ {n(res['mean'])} {A.chaos_name()} (estimate)" if weighted or least \
            else f"Best case {n(res['mean'])}+ {A.chaos_name()} (estimate)"
        money = A.chaos_money(res["mean"], res["hits"])
        self.tip_text = ("Average from simulated Chaos Orbs, starting from " + (
            "your item as it is. " if rec.mods else "a rare with all its mods. ") + (
            f'The app doesn\'t know the fractured "{rec.lost_mod}": it could keep out some of these. ' if rec.lost_mod else
            "The parts the app has no odds for come on top. " if least else
            f"Half the time within {n(res['median'])}, 9 in 10 within {n(res['p90'])}. ") + notes)
        return text + ("" if least else f"  ·  9 in 10 within {n(res['p90'])}") + (f"  ·  {money}" if money else "")

    def _tag_text(self, rec):
        """Parts that may find mods by a tag above them that nobody has seen on an item yet (poe2_regex._TAG_NAMES)."""
        if self.kind == "wr":                                 # waystones and tablets have none
            return ""
        hit, out = ([f'"{"!" * neg}{r.term.text}"' for r in rec.rows if r.tags and r.term.neg == neg]
                    for neg in (False, True)), []
        for parts, end in zip(hit, ("find more mods by the tags above them, so it can stop sooner",
                                    "keep out more mods by the tags above them")):
            if parts:
                out.append(f"{' and '.join(parts)} may {end}.")
        return " ".join(out)

    def _row(self, r, opt):
        """One part of the search as the card shows it."""
        out = {"mark": {"unknown": "unknown", "never": "never"}.get(r.kind, "ok"), "tiers": "", "side": "", "chance": "",
               "unknown": "", "note": "", "text": ""}
        lost = [f'"{p.text}"' for p in r.pieces if not p.known]
        can = [p for p in r.pieces if p.known and not p.note.startswith("can't")]

        def names(pieces, joint):
            texts = [(f"{p.tiers} " if len(pieces) > 1 and p.tiers not in ("", "any tier") else "") + p.text for p in pieces]
            more = len(texts) - self.SHOW
            return joint.join(texts[:self.SHOW]) + (f" and {more} more" if more > 0 else "")
        if r.kind == "unknown":
            note = next((p.note for p in r.pieces if p.note), "")
            out["text"] = " or ".join(lost) + (f" isn't recognized ({note})" if note else " isn't recognized")
        elif r.kind == "never":
            out["text"] = r.why
        elif r.kind == "keep out":
            out["text"] = "Keeps out: " + names(can, ", ") if can else "Keeps out mods this base can't have"
            if lost:
                note = next((f" ({p.note})" for p in r.pieces if not p.known and p.note), "")
                out["mark"] = "unknown"
                more = "Keeps out " + " and ".join(lost) + ", which the app doesn't recognize" + note
                out["text"], out["unknown"] = (out["text"], more) if can else (more, "")
        elif r.kind == "have" and r.own:
            out["text"] = "Always there: " + r.pieces[0].text
            out["note"] = (f"Every {self.rec.base or 'item of this type'} has that line, so nothing is rolled for this part. Write "
                           "more of the mod's words to ask for a mod.")
        elif r.kind == "have":
            out["text"] = "Stays on the item: " + r.pieces[0].text
        elif r.kind == "item":
            out["text"] = "About the item itself: " + names(r.pieces, " or ")
        else:
            out["text"] = names(can, " or ")
            if len(can) == 1:
                out["tiers"] = can[0].tiers
            if can and len({p.side for p in can}) == 1:
                out["side"] = can[0].side
            if lost:
                out["unknown"] = " or ".join(lost) + (" isn't recognized" if len(lost) == 1 else " aren't recognized")
        if r.implied:
            out["note"] = f'Needed too: only this mod changes the item\'s "{r.implied}", which your regex keeps out.' \
                if not r.term.neg else f'Not in your regex, but with this mod the game\'s search no longer finds the end of "{r.implied}".'
        if r.kind == "stat" and self.rec.known.odds:
            if self.kind == "ta":
                t = self.rec.transaug(None if opt.get("item") else opt["ilvl"], opt["trans"], opt["aug"], opt["use_aug"],
                                      only=r)
                out["chance"] = f"1 in {one_in(t['p'])} bases" if t and t["p"] else ""
            else:
                p = self.rec.per_orb(r)
                out["chance"] = f"1 in {one_in(p)}" if p else ""
        return out

    # ---------- drawing ----------
    def _draw(self):
        for w in self.list.winfo_children():
            w.destroy()
        self._wraps = []
        if self.kind != "wr":
            self.cls_var.set(self.app.vars[f"{self.kind}_rx_cls"].get() or "Auto")
            self.base_btn.config(text=self._base_label() + "  ▾")
        wide = [24] + [room if any(s[k] for s in self.shown) else 0 for k, room in (("tiers", 68), ("side", 50))]
        for i, s in enumerate(self.shown):
            sign, color = self.MARKS[s["mark"]]
            tk.Label(self.list, text=sign, bg=CARD, fg=color, font=("Segoe UI Semibold", 10), width=2, anchor="w").grid(
                row=2 * i, column=0, sticky="nw", pady=1)
            if s["tiers"]:
                tk.Label(self.list, text=s["tiers"], bg=BORDER, fg=TEXT, font=("Segoe UI Semibold", 9), padx=6).grid(
                    row=2 * i, column=1, sticky="nw", padx=(0, 8), pady=2)
            if s["side"]:
                affix_tag(self.list, s["side"]).grid(row=2 * i, column=2, sticky="nw", pady=3)
            col = 3 if s["side"] else 2 if s["tiers"] else 1
            lbl = tk.Label(self.list, text=s["text"], bg=CARD, fg=TEXT if s["mark"] == "ok" else color,
                           font=("Segoe UI", 10), anchor="w", justify="left")
            lbl.grid(row=2 * i, column=col, columnspan=(4 if s["chance"] else 5) - col, sticky="ew", pady=1)
            self._wraps.append((lbl, sum(wide[:col]) + ((125 if self.kind == "ta" else 105) if s["chance"] else 8)))
            if s["chance"]:
                tk.Label(self.list, text=s["chance"], bg=CARD, fg=MUTED, font=("Segoe UI", 9), anchor="e").grid(
                    row=2 * i, column=4, sticky="ne", padx=(12, 0), pady=2)
            if s["unknown"] or s["note"]:
                lbl = tk.Label(self.list, text="?  " + s["unknown"] if s["unknown"] else s["note"], bg=CARD, fg=ORANGE,
                               font=("Segoe UI", 9), anchor="w", justify="left")
                lbl.grid(row=2 * i + 1, column=1, columnspan=4, sticky="ew")
                self._wraps.append((lbl, 40))
        if self.tag_note:
            lbl = tk.Label(self.list, text=self.tag_note, bg=CARD, fg=MUTED, font=("Segoe UI", 9), anchor="w", justify="left")
            lbl.grid(row=2 * len(self.shown), column=0, columnspan=5, sticky="ew", pady=(4, 0))
            self._wraps.append((lbl, 8))
        self.found_lbl.config(text=self.found)
        for w in (self.found_lbl, self.list):             # no gap while there is nothing to list
            (w.grid if self.shown else w.grid_remove)()
        bad = self.status in ("broken", "never")
        self.cost_lbl.config(text=self.cost, fg=(MUTED if not self.text() else RED) if bad else
                             ACCENT if self.status in ("exact", "atleast") else MUTED)
        self.cost_tip.text = self.tip_text
        self._wrap()

    def _wrap(self, e=None):
        try:
            width = int(self.list.winfo_width())
        except Exception:
            return
        if width > 100:
            for lbl, rest in self._wraps:
                lbl.config(wraplength=max(160, width - rest))


class _Stopped(Exception):
    pass


class _Gone(Exception):
    """The item under the cursor disappeared mid-craft."""


class _Stuck(Exception):
    """An orb changed nothing on the item, three times in a row."""


class _ShiftSkill(Exception):
    """The item can't be read any more since Shift went down, also not after letting go of it: a skill or the dodge closed the stash.
    Only when the game's settings file didn't tell (KY.in_the_way): else the run doesn't press Shift."""


class _NoOrb(Exception):
    """No orb (or the wrong one) under an orb position, found before any click. A right-click on an empty cell does
    nothing and the left-click after it picks the item up, so the run must stop here (seen in the game 2026-12-21)."""

    def __init__(self, want="", found=""):
        super().__init__(want, found)
        self.want, self.found = want or "orb", found

    def text(self):
        if self.found:
            return f"The {self.want} position has {self.found} on it, not a {self.want}."
        return f"There's no {self.want} under the {self.want} position: you're out of them, or the position is off."


class BaseMenu(tk.Toplevel):
    """Searchable base list in collapsible sections (open by default), like the item type menu.
    Opens under `anchor`; calls on_pick(base name) and closes."""

    def __init__(self, picker, anchor, pool, cls, current, on_pick):
        super().__init__(picker)
        self.pool, self.cls, self.current, self.on_pick = pool, cls, current, on_pick
        self.title(f"Base - {cls}")
        self.configure(bg=BORDER)
        self.transient(picker)
        try:
            self.attributes("-topmost", bool(picker.attributes("-topmost")))
        except Exception:
            pass
        w, h = 380, 460
        try:
            x, y = anchor.winfo_rootx(), anchor.winfo_rooty() + anchor.winfo_height() + 2
            self.geometry(f"{w}x{h}+{x}+{y}")
        except Exception:
            self.geometry(f"{w}x{h}")
        inner = tk.Frame(self, bg=CARD)
        inner.pack(fill="both", expand=True, padx=1, pady=1)
        top = tk.Frame(inner, bg=CARD)
        top.pack(fill="x", padx=10, pady=(10, 6))
        self.q = tk.StringVar(value="")
        e = ttk.Entry(top, textvariable=self.q)
        e.pack(fill="x")
        e.focus_set()
        self.q.trace_add("write", lambda *a: self._fill())
        self.count = tk.Label(inner, text="", bg=CARD, fg=MUTED, font=("Segoe UI", 8), anchor="w")
        self.count.pack(fill="x", padx=12)
        self.sf = ScrollFrame(inner)
        self.sf.canvas.configure(bg=CARD)
        self.sf.inner.configure(bg=CARD)
        self.sf.pack(fill="both", expand=True, pady=(4, 6))
        self.closed = set()
        self.bind("<Escape>", lambda ev: self.destroy())
        e.bind("<Return>", lambda ev: self._pick_first())
        self._fill()

    def _groups(self, words):
        out = {}
        for b in self.pool.variants(self.cls):
            g = self.pool.group(self.cls, b) or "Bases"
            hay = f"{b} {g}".lower()
            if words and not all(w in hay for w in words):
                continue
            out.setdefault(g, []).append(b)
        return out

    def _fill(self):
        for w in self.sf.inner.winfo_children():
            w.destroy()
        words = (self.q.get() or "").lower().split()
        groups = self._groups(words)
        self.first = None
        n = 0
        for g, names in groups.items():
            opened = g not in self.closed or bool(words)
            head = tk.Label(self.sf.inner, text=("▾  " if opened else "▸  ") + f"{g.upper()}   ({len(names)})",
                            bg=CARD, fg=ACCENT, font=("Segoe UI Semibold", 9), anchor="w", padx=10, pady=4,
                            cursor="hand2")
            head.pack(fill="x")
            head.bind("<Button-1>", lambda ev, g=g: self._toggle(g))
            if not opened:
                continue
            for b in names:
                n += 1
                self.first = self.first or b
                sel = b == self.current
                row = tk.Frame(self.sf.inner, bg=SELECT if sel else CARD, cursor="hand2")
                row.pack(fill="x")
                lbl = tk.Label(row, text=b, bg=row.cget("bg"), fg=TEXT,
                               font=("Segoe UI Semibold", 10) if sel else ("Segoe UI", 10), anchor="w", padx=24, pady=2)
                lbl.pack(side="left", fill="x", expand=True)
                lv = tk.Label(row, text=f"lvl {self.pool.level(self.cls, b)}", bg=row.cget("bg"), fg=MUTED,
                              font=("Segoe UI", 8), padx=10)
                lv.pack(side="right")
                for w in (row, lbl, lv):
                    w.bind("<Button-1>", lambda ev, b=b: self._pick(b))
                    if not sel:
                        w.bind("<Enter>", lambda ev, ws=(row, lbl, lv): [x.config(bg=FIELD) for x in ws])
                        w.bind("<Leave>", lambda ev, ws=(row, lbl, lv): [x.config(bg=CARD) for x in ws])
        total = len(self.pool.variants(self.cls))
        self.count.config(text=f"{n} of {total} bases" + ("" if words else "   ·   click a heading to fold it"))
        if not groups:
            tk.Label(self.sf.inner, text="No base matches.", bg=CARD, fg=MUTED, padx=12, pady=8).pack(anchor="w")

    def _toggle(self, g):
        (self.closed.discard if g in self.closed else self.closed.add)(g)
        self._fill()

    def _pick_first(self):
        if self.first:
            self._pick(self.first)

    def _pick(self, b):
        self.destroy()
        self.on_pick(b)


class SetupWizard(tk.Toplevel):
    """Sets the screen positions one at a time: hover what it asks for, and the position is taken after a short
    countdown. Nothing is clicked."""

    WAIT = 3

    def __init__(self, app, tool="chaos"):
        super().__init__(app)
        self.app = app
        self.title("Setup wizard - screen positions")
        self.configure(bg=BG)
        fit_window(self, 620, 430, 560, 380)
        try:
            self.attributes("-topmost", True)
        except Exception:
            pass
        self.tool = tk.StringVar(value=tool)
        self.where = tk.StringVar(value="single")
        self.steps, self.i, self.job = [], 0, None
        self.body = tk.Frame(self, bg=BG)
        self.body.pack(fill="both", expand=True, padx=18, pady=16)
        self._choose()

    # ---- page 1: what to set up ----
    def _clear(self):
        if self.job:
            self.after_cancel(self.job)
            self.job = None
        for w in self.body.winfo_children():
            w.destroy()

    def _choose(self):
        self._clear()
        tk.Label(self.body, text="What do you want to set up?", bg=BG, fg=TEXT, font=("Segoe UI Semibold", 14),
                 anchor="w").pack(anchor="w")
        tk.Label(self.body, text="Open the game with your inventory (and stash, if you use it) showing, the way you "
                                 "will craft. Keep the game window in the same place afterwards.", bg=BG, fg=MUTED,
                 font=("Segoe UI", 9), wraplength=grown(560), justify="left", anchor="w").pack(anchor="w", pady=(2, 12))
        for v, t in (("chaos", "Chaos spam: a Chaos Orb stack and one rare item"),
                     ("ta", "Transmute & Augment: orb stacks and your normal bases"),
                     ("wr", "Waystone roller: orb stacks and your waystones or tablets"),
                     ("bn", "Forgemaster's Bench: its slots, its button and your inventory")):
            ttk.Radiobutton(self.body, text=t, value=v, variable=self.tool, command=self._where_box).pack(anchor="w")
        self.where_fr = tk.Frame(self.body, bg=BG)
        self.where_fr.pack(anchor="w", pady=(12, 0))
        self._where_box()
        bar = tk.Frame(self.body, bg=BG)
        bar.pack(side="bottom", fill="x")
        ttk.Button(bar, text="Start", style="Accent.TButton", command=self._start).pack(side="right")
        ttk.Button(bar, text="Cancel", command=self.destroy).pack(side="right", padx=(0, 8))

    def _where_box(self):
        for w in self.where_fr.winfo_children():
            w.destroy()
        if self.tool.get() in ("chaos", "bn"):
            return
        key = "ta_mode" if self.tool.get() == "ta" else "wr_mode"
        self.where.set(self.app.vars[key].get() or "single")
        tk.Label(self.where_fr, text="Where are the items?", bg=BG, fg=MUTED, font=("Segoe UI", 9)).pack(anchor="w")
        for v, t in TA_MODES:
            ttk.Radiobutton(self.where_fr, text=t, value=v, variable=self.where).pack(side="left", padx=(0, 10))

    def plan(self):
        """[(label, what to hover, x key, y key)] for the chosen tool and place."""
        tool, where, a = self.tool.get(), self.where.get(), self.app
        if tool == "chaos":
            return [("Chaos Orb", "your Chaos Orb stack", "orb_x", "orb_y"),
                    ("Item", "the rare item you will roll", "item_x", "item_y")]
        if tool == "bn":
            out = [(label, what, f"bn_{key}_x", f"bn_{key}_y") for (key, label, _t), what in zip(a.BN_SPOTS, (
                "the bench's left slot (open the bench first)", "the bench's right slot", "the bench's Reforge button",
                "the slot above the three, where the new item comes out"))]
            if a.vars["bn_again"].get():
                out.append(("Scroll of Wisdom", "your Scrolls of Wisdom in the inventory", "bn_scroll_x", "bn_scroll_y"))
            return out + [("Top-left cell", "the centre of the top-left cell of your inventory", "inventory_x1", "inventory_y1"),
                          ("Bottom-right cell", "the centre of the bottom-right cell of your inventory", "inventory_x2",
                           "inventory_y2")]
        out = []
        if tool == "ta":
            for kind, name in (("trans", "Orb of Transmutation"), ("aug", "Orb of Augmentation")):
                xk, yk = stack_keys(kind, 1)
                out.append((name, f"your {name} stack" + (" (stack 1)" if where in ("stash", "quad") else ""), xk, yk))
            if where == "single":
                return out + [("Base", "the normal base you will craft", "ta_item_x", "ta_item_y")]
        else:
            names = dict(a.WR_ORBS)
            for kind in a._wr_used_orbs():
                xk, yk = a._wr_keys(kind, 1)
                out.append((f"{names[kind]} Orb", f"your {names[kind]} Orb stack", xk, yk))
            if where == "single":
                return out + [("Item", "the waystone or tablet you will roll", "wr_item_x", "wr_item_y")]
        name = dict(TA_MODES)[where].lower()
        return out + [("Top-left cell", f"the centre of the top-left cell of your {name}", f"{where}_x1", f"{where}_y1"),
                      ("Bottom-right cell", f"the centre of the bottom-right cell of your {name}",
                       f"{where}_x2", f"{where}_y2")]

    def _start(self):
        if self.tool.get() in ("ta", "wr"):
            self.app.vars["ta_mode" if self.tool.get() == "ta" else "wr_mode"].set(self.where.get())
        self.steps, self.i = self.plan(), 0
        self._step()

    # ---- one position per page ----
    def _step(self):
        self._clear()
        if self.i >= len(self.steps):
            return self._done()
        label, what, xk, yk = self.steps[self.i]
        tk.Label(self.body, text=f"Step {self.i + 1} of {len(self.steps)}: {label}", bg=BG, fg=MUTED,
                 font=("Segoe UI", 10)).pack(anchor="w")
        tk.Label(self.body, text=f"Hover {what} in the game.", bg=BG, fg=TEXT, font=("Segoe UI Semibold", 15),
                 wraplength=grown(560), justify="left", anchor="w").pack(anchor="w", pady=(4, 6))
        cur = (self.app.vars[xk].get(), self.app.vars[yk].get())
        tk.Label(self.body, text="Now set to " + (f"{cur[0]}, {cur[1]}" if any(cur) else "nothing yet") + ".",
                 bg=BG, fg=MUTED, font=("Segoe UI", 9)).pack(anchor="w")
        self.count = tk.Label(self.body, text="", bg=BG, fg=ACCENT, font=("Segoe UI Semibold", 26))
        self.count.pack(anchor="w", pady=(18, 0))
        bar = tk.Frame(self.body, bg=BG)
        bar.pack(side="bottom", fill="x")
        ttk.Button(bar, text="Capture in 3 s", style="Accent.TButton", command=self._arm).pack(side="right")
        ttk.Button(bar, text="Skip", command=self._next).pack(side="right", padx=(0, 8))
        if self.i:
            ttk.Button(bar, text="Back", command=self._back).pack(side="left")
        ttk.Button(bar, text="Cancel", command=self.destroy).pack(side="left", padx=(8, 0))
        self.count.config(text="Press Capture, then move the mouse there.")
        self.count.config(font=("Segoe UI", 11))

    def _arm(self, n=None):
        n = self.WAIT if n is None else n
        if n <= 0:
            return self._grab()
        self.count.config(text=str(n), font=("Segoe UI Semibold", 26))
        self.job = self.after(1000, lambda: self._arm(n - 1))

    def _grab(self):
        self.job = None
        label, _what, xk, yk = self.steps[self.i]
        x, y = pyautogui.position() if pyautogui else (0, 0)
        self.app.vars[xk].set(int(x))
        self.app.vars[yk].set(int(y))
        self.app._log(f"{label} position: {x}, {y}", GREEN)
        self.count.config(text=f"✓ {x}, {y}", fg=GREEN)
        self.job = self.after(900, self._next)

    def _next(self):
        self.i += 1
        self._step()

    def _back(self):
        self.i = max(0, self.i - 1)
        self._step()

    def _done(self):
        self.app._save_config(quiet=True)
        for m in ("_ta_mode_changed", "_wr_mode_changed"):
            try:
                getattr(self.app, m)()
            except Exception:
                pass
        tk.Label(self.body, text="All set", bg=BG, fg=GREEN, font=("Segoe UI Semibold", 15)).pack(anchor="w")
        lines = [f"{lbl}: {self.app.vars[xk].get()}, {self.app.vars[yk].get()}" for lbl, _w, xk, yk in self.steps]
        tk.Label(self.body, text="\n".join(lines), bg=BG, fg=TEXT, font=("Consolas", 10), justify="left",
                 anchor="w").pack(anchor="w", pady=(8, 8))
        tip = ("Next: choose your stats, then try a Dry run (Settings) to watch the mouse without any clicks."
               if self.tool.get() == "chaos" else
               "Next: pick the cells on the grid in the tab, choose your goal, then try a Dry run first.")
        tk.Label(self.body, text=tip, bg=BG, fg=MUTED, font=("Segoe UI", 9), wraplength=grown(560), justify="left",
                 anchor="w").pack(anchor="w")
        bar = tk.Frame(self.body, bg=BG)
        bar.pack(side="bottom", fill="x")
        ttk.Button(bar, text="Close", style="Accent.TButton", command=self.destroy).pack(side="right")
        if self.tool.get() == "chaos":
            ttk.Button(bar, text="Show positions (no clicks)",
                       command=lambda: (self.destroy(), self.app.test_positions())).pack(side="right", padx=(0, 8))
        ttk.Button(bar, text="Start over", command=self._choose).pack(side="left")


class LuckSession:
    """The live helper's tally for a luck card: each time the copied item has changed since the last read, one use
    of the currency the helper told you to use is counted (an estimate: the helper can't see what you really used)."""

    def __init__(self, price, base_div=0.0, fmt=None):
        self.price, self.spent, self.uses = price, base_div or 0.0, 0
        self.fmt = fmt or (lambda d: f"{d:.2f} Div")
        self.unknown, self.pending, self.last, self.shown = set(), [], None, False

    def saw(self, text, names):
        if text == self.last:
            return
        if self.last is not None:
            self.uses += 1
            for n in self.pending:
                v = self.price(n)
                if v is None:
                    self.unknown.add(n)
                else:
                    self.spent += v
        self.pending, self.last = list(names or []), text

    def card(self, title, R):
        share = None if self.unknown else LK.sample_share(R.costs, R.runs - R.done, self.spent)
        mean = R.mean_cost()
        sub = (f"Spent about {self.fmt(self.spent)}" + (f"  ·  average {self.fmt(mean)}" if mean != float("inf") else "")
               + " (estimate)")
        if self.unknown:
            sub += "  ·  no price for " + ", ".join(sorted(self.unknown))
        return LK.card(title, f"Crafted in {self.uses} use{'s' if self.uses != 1 else ''}", sub, share)


class LuckCard(tk.Toplevel):
    """A finished craft's luck card: the result, how lucky it was (estimate), Copy for Discord."""

    def __init__(self, app, c):
        super().__init__(app)
        self.app, self.c = app, c
        self.title("Craft luck card")
        self.configure(bg=ACCENT)
        try:
            self.attributes("-topmost", True)
        except Exception:
            pass
        inner = tk.Frame(self, bg=CARD, padx=22, pady=18)
        inner.pack(padx=2, pady=2)
        tk.Label(inner, text=c.get("title") or "", bg=CARD, fg=MUTED, font=("Segoe UI", 9)).pack(anchor="w")
        tk.Label(inner, text=c["headline"], bg=CARD, fg=TEXT, font=("Segoe UI Semibold", 20)).pack(anchor="w")
        if c.get("luck"):
            good = (c.get("share") or 0) >= 0.5
            tk.Label(inner, text=c["luck"][0].upper() + c["luck"][1:] + " (estimate)", bg=CARD,
                     fg=GREEN if good else ORANGE, font=("Segoe UI Semibold", 12)).pack(anchor="w", pady=(4, 0))
        if c.get("sub"):
            tk.Label(inner, text=c["sub"], bg=CARD, fg=MUTED, font=("Segoe UI", 9), wraplength=grown(420),
                     justify="left").pack(anchor="w", pady=(4, 0))
        tk.Label(inner, text=LK.APP_LINE, bg=CARD, fg="#5f6570", font=("Segoe UI", 8)).pack(anchor="w", pady=(10, 0))
        bar = tk.Frame(inner, bg=CARD)
        bar.pack(fill="x", pady=(12, 0))
        self.note = tk.Label(bar, text="", bg=CARD, fg=GREEN, font=("Segoe UI", 9))
        ttk.Button(bar, text="Copy for Discord", style="Accent.TButton", command=self.copy).pack(side="left")
        ttk.Button(bar, text="Close", command=self.destroy).pack(side="right")
        self.note.pack(side="left", padx=(10, 0))

    def copy(self):
        try:
            self.app._clip_put(LK.discord_text(self.c))
            self.note.config(text="Copied: paste it on Discord.")
        except Exception as e:
            self.note.config(text=f"Couldn't copy: {e}", fg=RED)


class GuideHelper(tk.Toplevel):
    """Craft planner's live helper: says which step you're on and what to use next. It reads your item once per key
    press (the item check key) or click on "Read my item", never by itself: Grinding Gear Games allows one
    clipboard read per manual key press. Full edition: the key copies the hovered item and reads it. Safe edition:
    the player's own Ctrl+Alt+C is enough (heard()), the result is said out loud, and a copied orb or omen is checked against the step."""

    def __init__(self, app, res):
        super().__init__(app)
        self.app = app
        self.title("Live helper - Craft planner")
        self.configure(bg=BG)
        fit_window(self, 1000, 640, 760, 480)
        try:
            self.attributes("-topmost", bool(app.vars["on_top"].get()))
        except Exception:
            pass
        self.last_text = None
        self.res = None
        self.policy = None
        outer = tk.Frame(self, bg=BG, padx=18, pady=16)
        outer.pack(fill="both", expand=True)
        outer.columnconfigure(1, weight=1)
        head = tk.Frame(outer, bg=BG)
        head.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 12))
        tk.Label(head, text="Live helper", bg=BG, fg=TEXT, font=("Segoe UI Semibold", 15)).pack(anchor="w")
        self.status = tk.Label(head, text=self.how_to(), bg=BG, fg=MUTED, font=("Segoe UI", 9))
        self.status.pack(side="left", anchor="w")
        tipped(head, ttk.Button, "Reads the item on your clipboard once (copy it in the game with Ctrl+Alt+C first).",
               text="Read my item", command=self.read_clipboard).pack(side="right")
        self.verdict = None
        if SAFE:
            vb = ttk.Checkbutton(head, text="Voice", variable=app.vars["voice_on"], style="Bg.TCheckbutton",
                                 command=lambda: app._save_config(quiet=True))
            vb.pack(side="right", padx=(0, 14))
            Tooltip(vb, "Says the result out loud. The volume is in Settings.")
        lc = tk.Frame(outer, bg=BORDER)
        lc.grid(row=1, column=0, sticky="nsew", padx=(0, 14))
        self.item_box = tk.Frame(lc, bg=CARD, padx=14, pady=12)
        self.item_box.pack(fill="both", expand=True, padx=1, pady=1)
        right = tk.Frame(outer, bg=BG)
        right.grid(row=1, column=1, sticky="nsew")
        right.columnconfigure(0, weight=1)
        if SAFE:                                       # what was said, for those who can't or don't want to hear it
            self.verdict = tk.Label(right, text="", bg=BG, fg=TEXT, font=("Segoe UI Semibold", 13), anchor="w", justify="left",
                                    wraplength=grown(520))
            self.verdict.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        nc = tk.Frame(right, bg=ACCENT)
        nc.grid(row=1, column=0, sticky="ew")
        self.next_box = tk.Frame(nc, bg=CARD, padx=16, pady=14)
        self.next_box.pack(fill="both", expand=True, padx=2, pady=2)
        rc = tk.Frame(right, bg=BORDER)
        rc.grid(row=2, column=0, sticky="ew", pady=(12, 0))
        self.route_box = tk.Frame(rc, bg=CARD, padx=14, pady=12)
        self.route_box.pack(fill="both", expand=True, padx=1, pady=1)
        self.set_route(res)
        self.protocol("WM_DELETE_WINDOW", self.close)

    @staticmethod
    def how_to():
        key = HOTKEYS["check"].upper()
        if SAFE:
            return (f"Press {COPY_NAME} on your item in the game. On an orb or omen, it tells you if that's the right one."
                    + (f" Nothing happens? Copy your item, then press {key} or click Read my item." if IS_MAC else ""))
        return f"Hover your item in the game and press {key} (or copy it and click Read my item)."

    def set_route(self, res):
        self.res = res
        self.policy = res.policy
        app = self.app
        try:
            base_div = app._g_ex_to_div(AX.number(app.vars["g_base_price"].get() or 0))
        except Exception:
            base_div = 0.0
        self.luck = LuckSession(app._g_price, base_div, app._g_money)
        R = self.app.g_routes
        self.steps = GD.guide(res, R["base"], R["ilvl"],
                              start_label=R.get("part_label") if res is R.get("part") else None)
        self.last_text = self.item = self.adv = None       # the item of the last copy, and what comes next for it
        self._tell("")
        self._show(None)

    def _tell(self, words, color=TEXT, out_loud=True):
        """Safe: shows the words, and says them."""
        if self.__dict__.get("verdict") is not None:
            self.verdict.config(text=words, fg=color)
        if words and out_loud:
            self.app._say(words)

    def _light(self):
        """Safe: a stash search text for the stats the item still needs, on the clipboard. The game itself then shows a hit."""
        if self.app.vars["game_lang"].get() != "English":
            self._tell("The search text only works with the game in English: it looks for the mods' English names.", ORANGE, out_loud=False)
            return
        wants = VO.missing_wants(self.policy.goal, self.item["mods"] if self.item else [])
        text, left, also = VO.light_text(self.app.extra.names, self.policy.pool, wants)
        without = (f" It can't look for {' or '.join(left)}." if left else "") + (
            f" It also lights up for {' or '.join(also)}: they share a name." if also and text else "")
        if not text:
            self._tell("Your item has every stat you asked for." if not wants else without.strip(), ORANGE, out_loud=False)
            return
        self.app._clip_put(text)
        gone = set(left)
        look = list(dict.fromkeys(x for x in (VO.plain_stat(w.label) for w in wants) if x not in gone))
        self._tell(f"Copied. Paste it in your stash's search box: the item lights up when it gets {' or '.join(look)}.{without}",
                   GREEN if not without else ORANGE, out_loud=False)

    def heard(self, text):
        """Safe: what the player just copied in the game: an orb or omen to check, or the item."""
        size, name = orb_stack(text)
        if size and name:
            words, right = VO.orb_words(name, self.adv)
            self._tell(words, GREEN if right else RED if right is False else ORANGE)
            self.status.config(text=f"You copied: {name} ({size} in the stack).", fg=MUTED)
        elif "Item Class:" in (text or ""):
            self.read(text, heard=True)

    def close(self):
        self.destroy()

    def read_clipboard(self):
        """The Read my item button: one clipboard read per click."""
        try:
            text = self.app._clip_get()
        except Exception:
            text = ""
        self.read(text)

    def read(self, text, heard=False):
        """heard: the player's own copy key, so the same text again means that nothing changed. The item check key and the button
        can come after it for the same copy: nothing new to say then."""
        app = self.app
        if not text or ("Item Class:" not in text and "Rarity:" not in text):
            self.status.config(text="Nothing copied. " + self.how_to(), fg=ORANGE)
            return
        again = text == self.last_text
        info = AX.analyze_item(text, app.affixes, app.pool, app.extra)
        cls = app.g_routes["cls"]
        if info.get("item_class") != cls:
            if SAFE and info.get("item_class") in app.pool.data:
                self._tell("That's not your item.", ORANGE)
            self.status.config(text=f"That's {info.get('item_class') or 'not an item'}, not {cls}. Copy the item "
                                    f"you're crafting.", fg=ORANGE)
            return
        self.last_text = text
        item = GD.item_from_analysis(info, self.policy.pool)
        rows = [r for r in info.get("mods", []) if (r.get("kind") or "").lower() in ("prefix", "suffix")]
        item["tiers"] = {m[1]: r["tier"] for r, m in zip(rows, item["mods"]) if r.get("tier")}
        try:
            adv = GD.advise(self.policy, item)
            if SAFE and (heard or not again):
                words = VO.item_words(self.policy.goal, self.item, item, adv, VO.needs(self.adv), again)
                self._tell(words, GREEN if words.startswith(("Got", "Stop")) else ORANGE if words.startswith(("Lost", "Close")) else TEXT)
            self.item, self.adv = item, adv
            self.luck.saw(text, adv.get("names") or [])
            if adv.get("step") == "done" and self.luck.uses and not self.luck.shown:
                self.luck.shown = True
                app._luck_show(self.luck.card(info.get("name") or info.get("base") or "", self.res))
        except Exception as e:                  # the card must never break the helper
            app._log(f"Luck card: {e}", MUTED)
        self.status.config(text=f"Read your item at {time.strftime('%H:%M:%S')}. After each step: "
                                + self.how_to()[0].lower() + self.how_to()[1:], fg=GREEN)
        self._show(item, info)

    def _step_n(self, sid):
        for st in self.steps:
            if st["id"] == sid:
                return st["n"]
        return None

    def _show(self, item, info=None):
        for box in (self.item_box, self.next_box, self.route_box):
            for w in box.winfo_children():
                w.destroy()
        g = self.policy.goal
        # ---- your item
        tk.Label(self.item_box, text="YOUR ITEM", bg=CARD, fg=BLUE, font=("Segoe UI Semibold", 9)).pack(anchor="w")
        if item is None:
            tk.Label(self.item_box, text="Nothing read yet.", bg=CARD, fg=MUTED, font=("Segoe UI", 9)).pack(
                anchor="w", pady=(6, 0))
        else:
            name = (info or {}).get("name") or (info or {}).get("base") or ""
            tk.Label(self.item_box, text=name, bg=CARD, fg="#e8d36a" if item["rarity"] == "rare" else
                     BLUE if item["rarity"] == "magic" else TEXT, font=("Segoe UI Semibold", 12)).pack(anchor="w",
                                                                                                    pady=(6, 0))
            tk.Label(self.item_box, text=f"{(info or {}).get('base', '')}  ·  {item['rarity'].title()}", bg=CARD,
                     fg=MUTED, font=("Segoe UI", 9)).pack(anchor="w", pady=(0, 8))
            rows = (info or {}).get("mods", [])
            op = (info or {}).get("open") or {}
            for side in ("prefix", "suffix"):
                mine = [(r, m) for r, m in zip([r for r in rows if (r.get("kind") or "").lower() in
                                                ("prefix", "suffix")], item["mods"]) if m[5] == side]
                for r, m in mine:
                    row = tk.Frame(self.item_box, bg=CARD)
                    row.pack(fill="x", pady=1)
                    affix_tag(row, side.title()).pack(side="left")
                    good = g.good(m)
                    tk.Label(row, text=" / ".join(r.get("lines") or [])[:60], bg=CARD, fg=TEXT if good else MUTED,
                             font=("Segoe UI", 9)).pack(side="left", padx=(4, 6))
                    tk.Label(row, text="✓" if good else "✗", bg=CARD, fg=GREEN if good else RED,
                             font=("Segoe UI Semibold", 10)).pack(side="right")
                    if r.get("tier"):
                        tk.Label(row, text=f"T{r['tier']}", bg=CARD, fg=MUTED, font=("Segoe UI", 9)).pack(
                            side="right", padx=(0, 8))
                for _ in range(op.get(side, 0)):
                    row = tk.Frame(self.item_box, bg=CARD)
                    row.pack(fill="x", pady=1)
                    affix_tag(row, side.title()).pack(side="left")
                    tk.Label(row, text="open", bg=CARD, fg=MUTED, font=("Segoe UI", 9)).pack(side="left", padx=4)
            prog = tk.Frame(self.item_box, bg=BG, padx=10, pady=8)
            prog.pack(fill="x", pady=(10, 0))
            for (have, need), (n, ws) in zip(g.progress(item["mods"]), g.groups):
                label = "Must have" if n == len(ws) else f"Any {n} of {len(ws)}"
                tk.Label(prog, text=f"{label}:  {min(have, need)} of {need}", bg=BG,
                         fg=GREEN if have >= need else TEXT, font=("Segoe UI", 9)).pack(anchor="w")
        # ---- do this next
        if item is None:
            tk.Label(self.next_box, text="DO THIS NEXT", bg=CARD, fg=ACCENT, font=("Segoe UI Semibold", 9)).pack(
                anchor="w")
            tk.Label(self.next_box, text=self.how_to() + " The next step shows here.", bg=CARD,
                     fg=TEXT, font=("Segoe UI", 11), wraplength=grown(480), justify="left").pack(anchor="w", pady=(6, 0))
            cur = None
        else:
            adv = GD.advise(self.policy, item)
            cur = adv["step"]
            n = self._step_n(cur)
            title = {"done": "Done: every stat you asked for is on the item.",
                     "restart": "Put this one aside and start a new base (step 1).",
                     "stuck": "This item can't get there with this route: start a new base."}.get(cur)
            if title is None:
                st = next((s for s in self.steps if s["id"] == cur), None)
                title = st["title"] if st else GD._act_text(self.policy, cur)
            tk.Label(self.next_box, text="DO THIS NEXT" + (f"  ·  STEP {n}" if n and cur != "done" else ""),
                     bg=CARD, fg=ACCENT, font=("Segoe UI Semibold", 9)).pack(anchor="w")
            tt = title.replace("After a miss: ", "") if title else ""
            tk.Label(self.next_box, text=tt[:1].upper() + tt[1:],
                     bg=CARD, fg=GREEN if cur == "done" else TEXT, font=("Segoe UI Semibold", 13),
                     wraplength=grown(480), justify="left").pack(anchor="w", pady=(6, 8))
            if adv["chance"] is not None and cur not in ("done", "restart", "stuck"):
                removal = adv["action"]["use"] in ("Annulment",) or adv["action"].get("low")
                what = "removes a mod you don't want" if removal else "lands a stat you want"
                tk.Label(self.next_box, text=f"Chance it {what}: {GD.one_in(adv['chance'])}", bg=CARD, fg=GREEN,
                         font=("Segoe UI", 10)).pack(anchor="w")
            if cur not in ("done",):
                tk.Label(self.next_box, text="Then press Ctrl+Alt+C on the item again.", bg=CARD, fg=MUTED,
                         font=("Segoe UI", 9)).pack(anchor="w", pady=(6, 0))
        if SAFE and cur != "done":
            tipped(self.next_box, ttk.Button, "Copies a search text for the stats your item still needs. Paste it in your stash's search box "
                   "(Ctrl+F) and roll by hand: the item lights up in the game when one of them lands, so you don't have to copy it after "
                   "every orb. Good for many bases side by side. The item has to be in the stash. Your orbs look grey while a search is on, "
                   "but they still work.", text="Copy search text", command=self._light).pack(anchor="w", pady=(10, 0))
        # ---- the route
        tk.Label(self.route_box, text="THE ROUTE", bg=CARD, fg=ACCENT, font=("Segoe UI Semibold", 9)).pack(
            anchor="w", pady=(0, 6))
        for st in self.steps:
            if st["id"] == "intro":
                continue
            here = st["id"] == cur or (cur == "restart" and st["id"] == "buy")
            row = tk.Frame(self.route_box, bg=CARD)
            row.pack(fill="x", pady=1)
            tk.Label(row, text="▶" if here else "○", bg=CARD, fg=ACCENT if here else MUTED,
                     font=("Segoe UI", 9), width=2).pack(side="left")
            tk.Label(row, text=f"{st['n']}  {st['title']}", bg=CARD, fg=TEXT if here else MUTED,
                     font=("Segoe UI Semibold" if here else "Segoe UI", 9), wraplength=grown(440), justify="left",
                     anchor="w").pack(side="left")
            if here:
                tk.Label(row, text="you are here", bg=CARD, fg=ACCENT, font=("Segoe UI", 9)).pack(side="right")


class StatPicker(tk.Toplevel):
    """Item types in a side menu, every T1/T2 stat of the chosen type with its odds, up to MAX_TARGETS chosen stats,
    and a cost estimate panel on the right."""

    MAX = MAX_TARGETS

    def __init__(self, app, mode="chaos"):
        super().__init__(app)
        self.app = app
        self.mode = mode                      # "chaos", "ta" or "guide" (Craft planner)
        self.ta = mode == "ta"
        self.guide = mode == "guide"
        if self.guide:
            self.group_of = {}                # family -> StringVar "Must have" / "Any of"
        self._cls_key = "g_class" if self.guide else "ta_item_class" if self.ta else "item_class"
        self._var_key = "g_base" if self.guide else "ta_variant" if self.ta else "est_variant"
        self.title("Choose stats - Craft planner" if self.guide else "Choose stats" if SAFE else
                   "Choose stats - " + ("Transmute & Augment" if self.ta else "Chaos spam"))
        self.configure(bg=BG)
        fit_window(self, 1550, 780, 1160, 560)
        try:
            self.attributes("-topmost", bool(app.vars["on_top"].get()))
        except Exception:
            pass
        self.data = app.affixes
        self.pool = app.pool
        first = self.data.class_names()[0] if self.data.class_names() else ""
        cls_var = app.vars[self._cls_key].get()
        self.cls = cls_var if cls_var in self.data.classes else first
        self.search_var = tk.StringVar(value="")
        if self.guide:
            self.chosen = []
            for fam, depth, group in app.guide_chosen():
                if fam.cls == self.cls:
                    self.chosen.append((fam, tk.StringVar(value=GUIDE_DEPTHS.get(depth, "T1 or T2"))))
                    self.group_of[fam] = tk.StringVar(value=group)
        else:
            self.chosen = [(t.family, tk.StringVar(value="T1 only" if t.tiers == ("T1",) else "T1 or T2"))
                           for t in (app.ta_targets if self.ta else app.targets) if t.family.cls == self.cls]
        self.rows = {}
        self._calc_job = None
        self._calc_seq = 0
        self._before = self._shared()
        self.protocol("WM_DELETE_WINDOW", self.close)

        page = tk.Frame(self, bg=BG)
        page.pack(fill="both", expand=True, padx=14, pady=12)
        page.columnconfigure(1, weight=1)
        page.rowconfigure(0, weight=1)

        # ---- left: item types ----
        side_outer = tk.Frame(page, bg=BORDER)
        side_outer.grid(row=0, column=0, sticky="nsw", padx=(0, 10))
        tk.Label(side_outer, text="ITEM TYPE", bg=CARD, fg=ACCENT, font=("Segoe UI Semibold", 10), anchor="w",
                 padx=12, pady=8).pack(fill="x", padx=1, pady=(1, 0))
        sf = ScrollFrame(side_outer)
        sf.configure(width=round(200 * ui_scale(self)))
        sf.canvas.configure(width=round(200 * ui_scale(self)), bg=CARD)
        sf.inner.configure(bg=CARD)
        sf.pack(fill="both", expand=True, padx=1, pady=(0, 1))
        self.side = sf.inner
        self.side_items = {}
        self.sections = []
        for cat, classes in self.data.by_category():
            self._section(cat, classes)
        tk.Button(side_outer, text="From clipboard", command=self._class_from_clipboard, bg=FIELD, fg=TEXT,
                  activebackground=BORDER, activeforeground=TEXT, relief="flat", bd=0, padx=10, pady=6,
                  font=("Segoe UI", 9), cursor="hand2").pack(fill="x", padx=1, pady=(0, 1))

        # ---- middle: stats ----
        mid = tk.Frame(page, bg=BG)
        mid.grid(row=0, column=1, sticky="nsew")
        mid.columnconfigure(0, weight=1)
        mid.rowconfigure(1, weight=1)
        top = ttk.Frame(mid, style="Card.TFrame", padding=10)
        top.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        top.columnconfigure(4, weight=1)
        self.top_row = top
        self.cls_lbl = tk.Label(top, text="", bg=CARD, fg=TEXT, font=("Segoe UI Semibold", 13))
        self.cls_lbl.grid(row=0, column=0, sticky="w", padx=(0, 14))
        self.base_word = ttk.Label(top, text="Base")
        self.base_word.grid(row=0, column=1, padx=(0, 8))
        self.variant_var = tk.StringVar(value="")
        self.base_field = tk.Frame(top, bg=FIELD, cursor="hand2", highlightthickness=1, highlightbackground=BORDER)
        self.base_field.grid(row=0, column=2, sticky="w", padx=(0, 18))
        self.base_lbl = tk.Label(self.base_field, text="", bg=FIELD, fg=TEXT, font=("Segoe UI", 10), anchor="w",
                                 width=30, padx=8, pady=4, cursor="hand2")
        self.base_lbl.pack(side="left")
        arrow = tk.Label(self.base_field, text="▾", bg=FIELD, fg=MUTED, padx=6, cursor="hand2")
        arrow.pack(side="right")
        for w in (self.base_field, self.base_lbl, arrow):
            w.bind("<Button-1>", lambda e: self._open_bases())
        Tooltip(self.base_lbl, "Which base you are crafting. Only stats that can roll on it are listed: an Energy "
                               "Shield base can't roll Armour, a Fire wand can't roll Cold spell damage, and so on.")
        sw = self.search_row = ttk.Frame(top, style="Card.TFrame")
        self.search_word = ttk.Label(sw, text="Search")
        self.search_word.pack(side="left", padx=(0, 8))
        self.search_box = ttk.Entry(sw, textvariable=self.search_var, width=20)
        self.search_box.pack(side="left")
        self.search_var.trace_add("write", lambda *a: self._fill())
        pb = self.paste_btn = ttk.Button(sw, text="Paste stats", command=self._paste_stats)
        pb.pack(side="left", padx=(6, 0))
        self.add_all_btn = ttk.Button(sw, text="Add all shown", command=self._add_shown)
        Tooltip(self.add_all_btn, f"Adds every stat the search shows (up to {self.MAX} in all). Search \"level of "
                                  f"all\" on amulets and this adds all the +3 skill stats; then Stop at 1 rolls "
                                  "until any one of them is on the item.")
        Tooltip(pb, "Copy stat lines (or a whole item, Ctrl+Alt+C in the game) and click this: every stat they "
                    "name is added. The numbers don't matter: \"+38% to Fire Resistance\" finds Fire Resistance.")
        self.rune_var = tk.StringVar(value=(app.vars["g_rune" if self.guide else "item_rune"].get() or NO_RUNE)
                                     if not self.ta else NO_RUNE)
        self.rune_row = ttk.Frame(top, style="Card.TFrame")
        if not self.ta:                       # Transmute & Augment works on normal bases: no rune there
            self.rune_row.grid(row=1, column=1, columnspan=5, sticky="w", pady=(8, 0))
        ttk.Label(self.rune_row, text="Rune").pack(side="left", padx=(0, 8))
        self.rune_box = ttk.Combobox(self.rune_row, textvariable=self.rune_var, state="readonly", width=34)
        self.rune_box.pack(side="left")
        self.rune_box.bind("<<ComboboxSelected>>", lambda e: self._base_changed())
        InfoIcon(self.rune_row, RUNE_TIP).pack(side="left", padx=(8, 0))
        self._search_low = None
        self._fit_top()
        top.bind("<Configure>", lambda e: self._fit_top(e.width))

        tree_outer = tk.Frame(mid, bg=BORDER)
        tree_outer.grid(row=1, column=0, sticky="nsew")
        cols = ("stat", "t1", "t2", "o1", "o2")
        st = ttk.Style(self)
        st.configure("Pick.Treeview", rowheight=round(28 * ui_scale(self)))
        self.tree = ttk.Treeview(tree_outer, columns=cols, show="headings", selectmode="browse", style="Pick.Treeview")
        for c, txt, anchor in (("stat", "Stat", "w"), ("t1", "T1", "w"), ("t2", "T2", "w"), ("o1", "T1 odds*", "e"),
                               ("o2", "T1 or T2*", "e")):
            self.tree.heading(c, text=txt, anchor=anchor)
            self.tree.column(c, anchor=anchor)
        fit_columns(self.tree, {"stat": 330, "t1": 120, "t2": 120, "o1": 90, "o2": 90}, "stat", ("t1", "t2"))
        self.tree.tag_configure("prefix_head", foreground=PREFIX_C, background=CARD, font=("Segoe UI Semibold", 10))
        self.tree.tag_configure("suffix_head", foreground=SUFFIX_C, background=CARD, font=("Segoe UI Semibold", 10))
        self.tree.tag_configure("gap", background=FIELD)
        self.tree.tag_configure("chosen", foreground=ACCENT, font=("Segoe UI Semibold", 10))
        self.tree.tag_configure("rune", foreground=PURPLE)
        self.tree.tag_configure("essence", foreground=BLUE)
        self.tree_bar = ttk.Scrollbar(tree_outer, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=self.tree_bar.set)
        self.tree_bar.pack(side="right", fill="y", pady=1)         # first: what is packed last gets what is left
        self.tree.pack(side="left", fill="both", expand=True, padx=(1, 0), pady=1)
        # a click is a press and a release on the same row: a release alone (the base menu closing on its press
        # above the table) must not add the stat under the mouse
        self.tree.bind("<ButtonPress-1>", lambda e: setattr(self, "_press_row", self.tree.identify_row(e.y)))
        self.tree.bind("<ButtonRelease-1>", self._click_row)
        self.tree.bind("<Return>", lambda e: self._toggle(self._selected_fam()))
        self.tree.bind("<<TreeviewSelect>>", lambda e: self._show_detail())
        self.detail = tk.Label(mid, text="", bg=BG, fg=MUTED, font=("Segoe UI", 9), anchor="w")
        self.detail.grid(row=3, column=0, sticky="ew", pady=(4, 0))
        mid.rowconfigure(3, weight=0)

        bottom = ttk.Frame(mid, style="Card.TFrame", padding=10)
        bottom.grid(row=4, column=0, sticky="ew", pady=(8, 0))
        bottom.columnconfigure(0, weight=1)
        ttk.Label(bottom, text=f"CHOSEN STATS  (up to {self.MAX})", style="Title.TLabel").grid(row=0, column=0, sticky="w")
        self.chosen_box = tk.Frame(bottom, bg=CARD)
        self.chosen_box.grid(row=1, column=0, sticky="ew", pady=(6, 6))
        btns = ttk.Frame(bottom, style="Card.TFrame")
        btns.grid(row=2, column=0, sticky="ew")
        clear = ttk.Button(btns, text="Clear", command=self._clear)
        b = ttk.Button(btns, text="Craft of Exile ↗", command=self._open_coe)
        Tooltip(b, "Opens Craft of Exile (PoE2), which has community-estimated mod weights, to check a stat's "
                   "real odds.")
        ttk.Button(btns, text="Cancel", command=self.close).pack(side="right")
        self.ok_btn = ttk.Button(btns, text="Use these stats", style="Hero.TButton", command=self._ok)
        self.ok_btn.pack(side="right", padx=(0, 8))
        clear.pack(side="left")               # the main button first: in a small window the last one gets cut
        b.pack(side="left", padx=(6, 0))

        # ---- right: cost estimate (the Craft planner finds routes on its own page instead) ----
        if self.guide:
            self._build_guide_side(page)
        else:
            self._build_cost(page)

        self._select_class(self.cls, keep_chosen=True)

    def _fit_top(self, width=None):
        """The search box beside the base, or in its own row when the window is too narrow for both. It counts with the
        longest item type and with "Add all shown", so that it doesn't jump while you use the window."""
        low = False
        try:
            width = width or self.top_row.winfo_width()
            if width > 1:
                font = self.cls_lbl.cget("font")
                need = 104 + max(int(self.tk.call("font", "measure", font, c)) for c in self.data.class_names()) + sum(
                    w.winfo_reqwidth() for w in (self.base_word, self.base_field, self.search_word, self.search_box,
                                                 self.paste_btn, self.add_all_btn))
                low = need > width
        except Exception:
            low = False
        if low == self._search_low:
            return
        self._search_low = low
        if low:
            self.search_row.grid(row=2, column=1, columnspan=5, sticky="w", pady=(8, 0))
        else:
            self.search_row.grid(row=0, column=3, columnspan=2, sticky="w", pady=0)

    # ---------- side menu ----------
    def _section(self, title, classes):
        head = tk.Label(self.side, text="", bg=CARD, fg=ACCENT, font=("Segoe UI Semibold", 10), anchor="w",
                        padx=10, pady=5, cursor="hand2")
        head.pack(fill="x")
        body = tk.Frame(self.side, bg=CARD)
        body.pack(fill="x")
        sec = {"title": title, "head": head, "body": body, "open": True}
        head.bind("<Button-1>", lambda e, s=sec: self._toggle_section(s))
        for c in classes:
            lbl = tk.Label(body, text=c, bg=CARD, fg=TEXT, font=("Segoe UI", 10), anchor="w", padx=24, pady=3,
                           cursor="hand2")
            lbl.pack(fill="x")
            lbl.bind("<Button-1>", lambda e, c=c: self._select_class(c))
            lbl.bind("<Enter>", lambda e, l=lbl, c=c: l.config(bg=FIELD if c != self.cls else l.cget("bg")))
            lbl.bind("<Leave>", lambda e, l=lbl, c=c: l.config(bg=CARD if c != self.cls else SELECT))
            self.side_items[c] = lbl
        self.sections.append(sec)
        self._draw_head(sec)

    def _draw_head(self, sec):
        sec["head"].config(text=("▾  " if sec["open"] else "▸  ") + sec["title"].upper())

    def _toggle_section(self, sec):
        sec["open"] = not sec["open"]
        if sec["open"]:
            # put the body back right under its header
            sec["body"].pack(fill="x", after=sec["head"])
        else:
            sec["body"].pack_forget()
        self._draw_head(sec)

    def _select_class(self, cls, keep_chosen=False):
        if cls != self.cls and not keep_chosen:
            self.chosen = []
        self.cls = cls
        for c, lbl in self.side_items.items():
            lbl.config(bg=SELECT if c == cls else CARD, fg=TEXT,
                       font=("Segoe UI Semibold", 10) if c == cls else ("Segoe UI", 10))
        self.cls_lbl.config(text=cls)
        runes = self.pool.runes_for(cls)
        self.rune_box.config(values=[NO_RUNE] + [self.app._rune_label(r) for r in runes])
        r = self.app._rune_from_label(self.rune_var.get())
        self.rune_var.set(self.app._rune_label(r) if r in runes else NO_RUNE)
        (self.rune_row.grid() if runes and not self.ta else self.rune_row.grid_remove())
        variants = self.pool.variants(cls)
        saved = self.app.vars[self._var_key].get()
        saved_cls = self.app.vars[self._cls_key].get()
        if saved in variants and saved_cls == cls:
            self.variant_var.set(saved)
        else:
            self.variant_var.set(self.pool.best_variant(cls, self._targets(), self._rune()) if variants else "")
        self._show_base()
        if not self.ta and not self.guide:
            self._frac_options()
        self._fill()
        self._show_chosen()

    def _pool_ids(self):
        pool = self._pool()
        return {m[1] for k in ("prefix", "suffix") for m in pool.get(k, [])}

    def _on_base(self, fam, ids=None):
        """Can this stat roll on the chosen base?"""
        ids = self._pool_ids() if ids is None else ids
        return bool(ids & {r["Mod ID"] for r in fam.rows(AX.TIERS)})

    def _des_on_base(self, fam):
        """A Well of Souls stat this base's desecration pool has."""
        one = self.app.extra.desecrated_pool(self.cls, self.variant_var.get())
        ids = {m[1] for k in ("prefix", "suffix") for m in one.get(k, [])}
        return any(r["Mod ID"] in ids for r in fam.rows(fam.tier_names()))

    def _blood_on_base(self, fam):
        """A Bloodforged stat a Bloodmark can give on this base."""
        ids = {r[1] for r in self.app.extra.blood_pool(self.cls, self.variant_var.get())}
        return any(r["Mod ID"] in ids for r in fam.rows(fam.tier_names()))

    def _special_ok(self, fam):
        """Well of Souls / Bloodforged stats: only those this base can get."""
        if fam.desecrated:
            return self._des_on_base(fam)
        if getattr(fam, "bloodforged", False):
            return self._blood_on_base(fam)
        return True

    @staticmethod
    def _ess_on_base(fam, pool):
        """An essence stat this base rolls as one of its own tiers: it's listed as that normal stat."""
        r = fam.tiers[fam.tier_names()[0]][0]
        try:
            return GD.essence_row_on_base(pool, fam.affix.lower(), int(r["Item level"]), r.get("Groups") or ())
        except (TypeError, ValueError):
            return False

    def _show_base(self):
        b = self.variant_var.get()
        g = self.pool.group(self.cls, b)
        self.base_lbl.config(text=b + (f"   ·   {g}" if g and g != "Standard" else ""))

    def _open_bases(self):
        if getattr(self, "base_menu", None) and self.base_menu.winfo_exists():
            self.base_menu.destroy()
            return
        self.base_menu = BaseMenu(self, self.base_field, self.pool, self.cls, self.variant_var.get(), self._set_base)

    def _set_base(self, b):
        self.variant_var.set(b)
        self._show_base()
        self._base_changed()

    def _keeps(self, fam, ids):
        """A chosen stat the new base can still get: its own pool, the Well of Souls, or an essence."""
        if self._on_base(fam, ids):
            return True
        if getattr(fam, "desecrated", False) or getattr(fam, "bloodforged", False):
            return self._special_ok(fam)
        return bool(getattr(fam, "essence", False))

    def _base_changed(self):
        ids = self._pool_ids()
        dropped = [f for f, _ in self.chosen if not self._keeps(f, ids)]
        if dropped:
            self.chosen = [(f, v) for f, v in self.chosen if self._keeps(f, ids)]
        if not self.ta and not self.guide:
            self._frac_options()
        self._fill()
        self._show_chosen()
        if dropped:
            self.detail.config(text="Removed (can't roll on this base): " + ", ".join(f.label() for f in dropped))

    def _frac_options(self):
        opts = [("None", "None"), ("A prefix (don't know which)", "Prefix"), ("A suffix (don't know which)", "Suffix")]
        seen = set()
        ids = self._pool_ids()
        for fam in self.data.families(self.cls):
            if ids and not self._on_base(fam, ids):
                continue
            label = f"{fam.affix}: {fam.label()}"
            while label in seen:
                label += " "
            seen.add(label)
            opts.append((label, f"{fam.affix}|{fam.family}"))
        self.frac_map = dict(opts)
        self.frac_box.config(values=[o[0] for o in opts])
        cur = self.app.vars["est_fractured"].get()
        shown = next((d for d, v in opts if v == cur), None)
        if shown is None:
            shown = "None"
            self.app.vars["est_fractured"].set("None")
        self.frac_var.set(shown)

    def _frac_changed(self):
        self.app.vars["est_fractured"].set(self.frac_map.get(self.frac_var.get(), "None"))
        self._recalc()

    def _class_from_clipboard(self):
        try:
            text = self.clipboard_get()
        except Exception:
            text = ""
        cls = AX.parse_item(text)["item_class"]
        if cls in self.data.classes:
            self._select_class(cls)
        else:
            self.app._log(f"No item type found on the clipboard{': ' + cls if cls else ''}. Hover the item in the "
                          "game and press Ctrl+C first.", RED)

    # ---------- stat list ----------
    def _rune(self):
        r = self.app._rune_from_label(self.rune_var.get()) if not self.ta else ""
        return r if r in self.pool.runes_for(self.cls) else ""

    def _pool(self):
        return self.pool.with_rune(self.cls, self.variant_var.get(), self._rune()) or {}

    def _ilvl(self):
        try:
            return max(1, int(self.app.vars["g_ilvl" if self.guide else "est_ilvl"].get()))
        except Exception:
            return 82

    @staticmethod
    def _odds_text(p):
        return f"1 in {1 / p:,.0f}" if p else "-"

    def _fill(self):
        self.tree.delete(*self.tree.get_children())
        self.rows = {}
        self.shown = []                       # stats in the list, in order (Add all shown)
        raw = self.search_var.get() or ""
        words = raw.lower().split()
        pool, ilvl = self._pool(), self._ilvl()
        chosen = {id(f) for f, _ in self.chosen}
        groups = {"Prefix": [], "Suffix": []}
        ids = self._pool_ids()
        # a pasted stat line ("+38% to Fire Resistance"): match by its text with the numbers left out
        line_hits = None
        if any(ch.isdigit() for ch in raw):
            line_hits = {id(f) for f in self.data.families_from_text(self.cls, raw, essence=self.guide)}
        for fam in self.data.families(self.cls, essence=self.guide):
            if ids and not (fam.essence or fam.desecrated or fam.bloodforged) and not self._on_base(fam, ids):
                continue
            if fam.essence and self._ess_on_base(fam, pool):
                continue
            if not self._special_ok(fam):
                continue
            if line_hits is not None:
                if id(fam) in line_hits:
                    groups.setdefault(fam.affix, []).append(fam)
                continue
            hay = " ".join([fam.affix, fam.label(), fam.text("T1"), fam.text("T2"), fam.family,
                            " ".join(fam.all_names()), " ".join(fam.essences),
                            "essence" if fam.essence else "", "well of souls desecrated" if fam.desecrated else "",
                            "bloodmark bloodforged bloodvial" if fam.bloodforged else ""]).lower()
            if words and not all(w in hay for w in words):
                continue
            groups.setdefault(fam.affix, []).append(fam)
        first = True
        for affix in ("Prefix", "Suffix"):
            fams = groups.get(affix) or []
            if not fams:
                continue
            if not first:
                self.tree.insert("", "end", values=("", "", "", "", ""), tags=("gap",))
            first = False
            head = "PREFIXES" if affix == "Prefix" else "SUFFIXES"
            self.tree.insert("", "end", values=(f"{head}   ({len(fams)})", "", "", "", ""),
                             tags=("prefix_head" if affix == "Prefix" else "suffix_head",))
            for fam in fams:
                mark = "✓  " if id(fam) in chosen else "    "
                if fam.essence or fam.desecrated or fam.bloodforged:
                    kind = "essence" if fam.essence else "Bloodmark" if fam.bloodforged else "Well of Souls"
                    vals = (mark + fam.label() + f"  ·  {kind} only", range_text(fam.text("T1")) or fam.text("T1"),
                            (range_text(fam.text("T2")) or fam.text("T2")) if fam.text("T2") else "-",
                            kind, kind)
                    iid = self.tree.insert("", "end", values=vals, tags=("chosen",) if id(fam) in chosen else
                                           ("essence",))
                    self.rows[iid] = fam
                    self.shown.append(fam)
                    continue
                o1 = self._row_odds(pool, fam, ("T1",), ilvl)
                o2 = self._row_odds(pool, fam, ("T1", "T2"), ilvl)
                vals = (mark + fam.label() + (f"  ·  {self.pool.runes.get(fam.rune, {}).get('kind', '')}"
                                              if fam.rune else ""), range_text(fam.text("T1")),
                        range_text(fam.text("T2")) if fam.text("T2") else "-",
                        self._odds_text(o1), self._odds_text(o2))
                iid = self.tree.insert("", "end", values=vals, tags=("chosen",) if id(fam) in chosen else
                                       ("rune",) if fam.rune else ())
                self.rows[iid] = fam
                self.shown.append(fam)
        btn = self.__dict__.get("add_all_btn")
        if btn is not None:                   # only while searching: "all" of an unsearched list means nothing
            if raw.strip() and self.shown:
                btn.pack(side="left", padx=(6, 0))
            else:
                btn.pack_forget()
        self._show_detail()

    def _row_odds(self, pool, fam, tiers, ilvl):
        if not pool:
            return None
        if self.ta:
            r = self.app.ta_odds([AX.Target(fam, tiers)], 1, self.variant_var.get(), ilvl)
            return r["p"] if r else None
        fr, room = self.app.fractured_spec(), list(self._slots())
        kind = fr[0] if isinstance(fr, tuple) else fr
        if kind in ("Prefix", "Suffix"):                  # the fractured mod stays, so the others go more often
            room[kind == "Suffix"] -= 1
        return AX.odds_per_orb(pool, fam, tiers, ilvl, self.app.chaos_min_level(), room)

    def _slots(self):
        """Prefix and suffix slots of a rare on this base."""
        return self.pool.slots(self.cls, self.variant_var.get())

    def _show_detail(self):
        sel = self.tree.selection()
        fam = self.rows.get(sel[0]) if sel else None
        if fam is None:
            self.detail.config(text=("*Odds = chance per base with one Transmute and, if it helps, one Augment. "
                                     if self.ta else "*Odds = chance per Chaos Orb on a full rare. ")
                               + ("Weights: Craft of Exile's community estimates." if self._weighted() else
                                  "Best case: every allowed tier counts as equally likely, but top tiers are much "
                                  "rarer in the game (often 10 to 50 times)."))
            return
        if fam.bloodforged:
            self.detail.config(text="Suffix   ·   Bloodforged: only a Bloodmark (Bloodvial) at the Reforging Bench "
                                    "gives this, picked at random from this item type's list. The planner adds the "
                                    "Bloodvial step for you.")
            return
        if fam.desecrated:
            nm = fam.tiers[fam.tier_names()[0]][0]["Affix name"]
            self.detail.config(text=f"{fam.affix}   ·   only the Well of Souls offers this ({nm}): an orb never rolls "
                                    f"it. The planner adds the bone and the Well of Souls steps for you.")
            return
        if fam.essence:
            parts = [f"T{i + 1} {fam.tiers[t][0]['Affix name']}" for i, t in enumerate(fam.tier_names())
                     if fam.tiers.get(t)]
            self.detail.config(text=f"{fam.affix}   ·   only an essence gives this stat (an orb never rolls it): "
                                    + ", ".join(parts) + ". The planner adds the essence step for you.")
            return
        t1 = ", ".join(sorted(fam.names(("T1",))))
        t2 = ", ".join(sorted(fam.names(("T2",))))
        txt = f"{fam.affix}   ·   T1 {t1} (item level {fam.ilvl('T1')})"
        if fam.text("T2"):
            txt += f"   ·   T2 {t2} (item level {fam.ilvl('T2')})"
        txt += f"   ·   {fam.count} tiers   ·   bases: {fam.applies_text()}"
        self.detail.config(text=txt)

    def _selected_fam(self):
        sel = self.tree.selection()
        return self.rows.get(sel[0]) if sel else None

    def _click_row(self, event):
        if self.tree.identify_region(event.x, event.y) != "cell":
            return
        iid = self.tree.identify_row(event.y)
        pressed, self._press_row = getattr(self, "_press_row", None), None
        if iid != pressed:
            return
        fam = self.rows.get(iid)
        if fam is not None:
            self._toggle(fam)

    def _toggle(self, fam):
        """Click once to add a stat, click again to take it off."""
        if fam is None:
            return
        if any(f is fam for f, _ in self.chosen):
            self._remove(fam)
            return
        if len(self.chosen) >= self.MAX:
            self.bell()
            self.detail.config(text=f"Up to {self.MAX} stats. Click a chosen stat to remove it first.")
            return
        self.chosen.append((fam, tk.StringVar(value="T1 only" if not self.guide else "T1 or T2")))
        if self.guide:
            self.group_of[fam] = tk.StringVar(value="Must have")
        self._show_chosen()
        self._fill_keep()

    def _paste_stats(self):
        """Add every stat the clipboard names (stat lines, or a whole copied item of this item type)."""
        text = self.app._clip_get()
        if not text.strip():
            self.detail.config(text="The clipboard is empty: copy stat lines or an item first.")
            return
        m = re.search(r"Item Class:\s*(.+)", text)
        if m and m.group(1).strip() != self.cls and m.group(1).strip() in self.data.classes:
            self._select_class(m.group(1).strip())
        fams = self.data.families_from_text(self.cls, text, essence=self.guide)
        ids = self._pool_ids()
        pool = self._pool()
        on = [f for f in fams if not (f.essence and self._ess_on_base(f, pool)) and
              self._special_ok(f) and
              (not ids or f.essence or f.desecrated or f.bloodforged or self._on_base(f, ids))]
        off = len(fams) - len(on)
        added = 0
        for fam in on:
            if any(f is fam for f, _ in self.chosen):
                continue
            if len(self.chosen) >= self.MAX:
                break
            self.chosen.append((fam, tk.StringVar(value="T1 only" if not self.guide else "T1 or T2")))
            if self.guide:
                self.group_of[fam] = tk.StringVar(value="Must have")
            added += 1
        self._show_chosen()
        self._fill_keep()
        if not fams:
            msg = f"No {self.cls} stat found in what you copied."
        else:
            msg = f"Added {added} stat{'s' if added != 1 else ''} from the clipboard."
            if off:
                msg += f" {off} can't roll on this base."
            if len(self.chosen) >= self.MAX and added < len(on):
                msg += f" Up to {self.MAX} stats."
        self.detail.config(text=msg)

    def _add_shown(self):
        """Add every stat the search shows, up to MAX. In the Craft planner they go in as "Any of"."""
        if not (self.search_var.get() or "").strip():
            self.detail.config(text="Search first (for example \"level of all\"), then Add all shown.")
            return
        added = 0
        for fam in self.__dict__.get("shown", []):
            if any(f is fam for f, _ in self.chosen):
                continue
            if len(self.chosen) >= self.MAX:
                break
            self.chosen.append((fam, tk.StringVar(value="T1 only" if not self.guide else "T1 or T2")))
            if self.guide:
                self.group_of[fam] = tk.StringVar(value="Any of")
            added += 1
        self._show_chosen()
        self._fill_keep()
        msg = f"Added {added} stat{'s' if added != 1 else ''}."
        if len(self.chosen) >= self.MAX and added < len(self.__dict__.get("shown", [])):
            msg += f" Up to {self.MAX} stats."
        if added and not self.guide:
            msg += " Stop at 1 rolls until any one of them is on the item."
        self.detail.config(text=msg)

    def _add(self):
        self._toggle(self._selected_fam()) if self._selected_fam() and not any(
            f is self._selected_fam() for f, _ in self.chosen) else None

    def _fill_keep(self):
        """Refill the list but keep the scroll position and selected row."""
        top = self.tree.yview()[0] if self.tree.get_children() else 0
        sel = self._selected_fam()
        self._fill()
        for iid, fam in self.rows.items():
            if fam is sel:
                self.tree.selection_set(iid)
                break
        self.tree.yview_moveto(top)

    def _clear(self):
        self.chosen = []
        self._show_chosen()
        self._fill()

    def _remove(self, fam):
        self.chosen = [(f, v) for f, v in self.chosen if f is not fam]
        self._show_chosen()
        self._fill_keep()

    def _show_chosen(self):
        for w in self.chosen_box.winfo_children():
            w.destroy()
        if not self.chosen:
            tk.Label(self.chosen_box, text="None yet. Click a stat in the list above to add it, click it again to remove it.", bg=CARD, fg=MUTED,
                     font=("Segoe UI", 10)).pack(anchor="w")
        for fam, var in self.chosen:
            row = tk.Frame(self.chosen_box, bg=CARD)
            row.pack(fill="x", pady=2)
            if self.guide:
                gv = self.group_of.setdefault(fam, tk.StringVar(value="Must have"))
                gb = ttk.Combobox(row, textvariable=gv, values=list(GUIDE_GROUPS), state="readonly", width=10)
                gb.pack(side="left", padx=(0, 6))
                gb.bind("<<ComboboxSelected>>", lambda e: self._show_chosen())
            if self.guide and (fam.desecrated or fam.bloodforged or fam.essence and len(fam.tier_names()) == 1):
                tk.Label(row, text="Well of Souls" if fam.desecrated else "Bloodmark" if fam.bloodforged else
                         "Essence", bg=FIELD, fg=BLUE,
                         font=("Segoe UI", 9), width=12, pady=2).pack(side="left")
            else:
                cb = ttk.Combobox(row, textvariable=var, state="readonly", width=9,
                                  values=list(GUIDE_DEPTHS.values()) if self.guide else ["T1 only", "T1 or T2"])
                cb.pack(side="left")
                cb.bind("<<ComboboxSelected>>", lambda e: self._recalc())
            affix_tag(row, fam.affix).pack(side="left", padx=(10, 0))
            ttk.Button(row, text="Remove", width=8, command=lambda f=fam: self._remove(f)).pack(side="right")
            tk.Label(row, text=fam.label(), bg=CARD, fg=TEXT, font=("Segoe UI", 10), anchor="w").pack(side="left")
        n = max_need([f for f, _ in self.chosen], 1 if self.ta else self._slots(), self.pool) if self.chosen else 1
        if self.guide:
            n_any = sum(1 for f, _v in self.chosen if self.group_of.get(f) and self.group_of[f].get() == "Any of")
            if not n_any:
                # every stat is "Must have": the count has nothing to count, so don't show a lone "1"
                self.need_box.config(values=["-"], state="disabled")
                self.need_var.set("-")
                self._recalc()
                return
            self.need_box.config(state="readonly")
            n = n_any
        self.need_box.config(values=[str(i) for i in range(1, n + 1)])
        try:
            need = int(self.need_var.get())
        except Exception:
            need = 1
        self.need_var.set(str(min(max(1, need), n)))
        self._recalc()

    def _targets(self):
        return [AX.Target(f, ("T1",) if v.get() == "T1 only" else ("T1", "T2")) for f, v in self.chosen]

    def _open_coe(self):
        import webbrowser
        webbrowser.open("https://www.craftofexile.com/?game=poe2")

    # ---------- cost estimate ----------
    def _build_cost(self, page):
        outer = tk.Frame(page, bg=BORDER)
        outer.grid(row=0, column=2, sticky="nse", padx=(10, 0))
        f = ttk.Frame(outer, style="Card.TFrame", padding=14)
        f.pack(fill="both", expand=True, padx=1, pady=1)
        f.columnconfigure(1, weight=1)
        hdr = ttk.Frame(f, style="Card.TFrame")
        hdr.grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 10))
        ttk.Label(hdr, text="ROLL COST", style="Title.TLabel").pack(side="left")
        InfoIcon(hdr, ("Exact chance per normal base: one Transmute, then one Augment when it can still help "
                       "(a magic item has 1 prefix + 1 suffix). " if self.ta else
                       "Simulated from thousands of Chaos Orbs on a rare with all its mods (3 prefixes and 3 suffixes; "
                       "jewels, tablets and some amulets and rings hold other numbers). ")
                 + "Uses the real mod pool for the base, with Craft of Exile's community estimates of the roll "
                  "weights where they have them (all gear and jewels). Where they don't (tablets, waystones), "
                  "every allowed tier counts as equally likely: a best case.").pack(side="left",
                                                                                                         padx=(6, 0))
        r = 1
        self.need_var = tk.StringVar(value=str(self.app.vars["ta_need" if self.ta else "need"].get()))
        self.frac_var = tk.StringVar(value="")
        self.frac_map = {}
        rows = [("Item level", lambda: ttk.Spinbox(f, textvariable=self.app.vars["est_ilvl"], from_=1, to=100,
                                                   increment=1, width=6,
                                                   command=lambda: (self._fill(), self._recalc())))]
        if self.ta:
            rows += [("Transmute", lambda: ttk.Combobox(f, textvariable=self.app.vars["ta_trans_tier"],
                                                        values=["Orb", "Greater", "Perfect"], state="readonly", width=9)),
                     ("Augment", lambda: ttk.Combobox(f, textvariable=self.app.vars["ta_aug_tier"],
                                                      values=["Orb", "Greater", "Perfect"], state="readonly", width=9))]
        else:
            rows += [("Chaos Orb", lambda: ttk.Combobox(f, textvariable=self.app.vars["est_chaos_tier"],
                                                        values=["Orb", "Greater", "Perfect"], state="readonly", width=9)),
                     ("Fractured", lambda: ttk.Combobox(f, textvariable=self.frac_var, state="readonly", width=30))]
        rows += [("Stop at", lambda: ttk.Combobox(f, textvariable=self.need_var, state="readonly", width=4))]
        for label, make in rows:
            ttk.Label(f, text=label, style="Muted.TLabel").grid(row=r, column=0, sticky="w", pady=3, padx=(0, 10))
            w = make()
            w.grid(row=r, column=1, sticky="w")
            if label == "Item level":
                w.bind("<KeyRelease>", lambda e: self._recalc())
            elif label == "Stop at":
                self.need_box = w
                w.bind("<<ComboboxSelected>>", lambda e: self._recalc())
            elif label == "Fractured":
                self.frac_box = w
                w.bind("<<ComboboxSelected>>", lambda e: self._frac_changed())
                Tooltip(w, "The mod that is fractured on your base. It is never removed and blocks its own mod "
                           "group, so it changes the odds.")
            elif label == "Chaos Orb":
                w.bind("<<ComboboxSelected>>", lambda e: (self._fill(), self._recalc()))
                Tooltip(w, "Regular, Greater (added mod is level 35+) or Perfect (50+). A mod type's top tier always "
                           "counts. Changes the odds and the price.")
            elif label in ("Transmute", "Augment"):
                w.bind("<<ComboboxSelected>>", lambda e: (self.app.ta_update_estimate(), self._fill(), self._recalc()))
                Tooltip(w, "Greater = mods of level 44+, Perfect = 70+ (a mod type's top tier always counts).")
            else:
                w.bind("<<ComboboxSelected>>", lambda e: self._recalc())
            r += 1

        self.cost_big = tk.Label(f, text="-", bg=CARD, fg=TEXT, font=("Segoe UI Semibold", 24), anchor="w")
        self.cost_big.grid(row=r, column=0, columnspan=2, sticky="w", pady=(18, 0))
        r += 1
        self.cost_money = tk.Label(f, text="", bg=CARD, fg=ACCENT, font=("Segoe UI Semibold", 12), anchor="w")
        self.cost_money.grid(row=r, column=0, columnspan=2, sticky="w")
        r += 1
        self.cost_text = tk.Label(f, text="Pick stats to see the cost.", bg=CARD, fg=MUTED, font=("Segoe UI", 9),
                                  anchor="w", justify="left", wraplength=grown(250))
        self.cost_text.grid(row=r, column=0, columnspan=2, sticky="w", pady=(6, 0))
        r += 1
        self.weight_lbl = tk.Label(f, text="", bg=CARD, fg="#e0a050", font=("Segoe UI Semibold", 9),
                                   anchor="w", justify="left", wraplength=grown(260))
        self.weight_lbl.grid(row=r, column=0, columnspan=2, sticky="w", pady=(8, 0))
        self._show_weight_note()
        r += 1

        tk.Frame(f, bg=BORDER, height=1).grid(row=r, column=0, columnspan=2, sticky="ew", pady=(18, 12))
        r += 1
        ph = ttk.Frame(f, style="Card.TFrame")
        ph.grid(row=r, column=0, columnspan=2, sticky="w", pady=(0, 6))
        ttk.Label(ph, text="PRICES", style="Title.TLabel").pack(side="left")
        InfoIcon(ph, "Get live prices reads Chaos, Divine and Exalted prices from poe.ninja's PoE2 currency "
                     "exchange. You can also type them in: a rate you typed stays until you press Get live prices.").pack(
                         side="left", padx=(6, 0))
        r += 1
        for label, key in (("Chaos per Divine", "chaos_per_div"), ("Exalted per Chaos", "ex_per_chaos")):
            ttk.Label(f, text=label, style="Muted.TLabel").grid(row=r, column=0, sticky="w", pady=3, padx=(0, 10))
            e = ttk.Entry(f, textvariable=self.app.vars[key], width=9)
            e.grid(row=r, column=1, sticky="w")
            e.bind("<KeyRelease>", lambda ev, k=key: self._price_typed(k))
            r += 1
        ttk.Label(f, text="League", style="Muted.TLabel").grid(row=r, column=0, sticky="w", pady=3, padx=(0, 10))
        self.league_box = ttk.Combobox(f, textvariable=self.app.vars["league"], width=16,
                                       values=[self.app.vars["league"].get()] if self.app.vars["league"].get() else [])
        self.league_box.grid(row=r, column=1, sticky="w")
        self.league_box.bind("<<ComboboxSelected>>", lambda ev: self.app.vars["league_manual"].set(True))
        r += 1
        ttk.Button(f, text="Get live prices", command=self._fetch_prices).grid(row=r, column=0, columnspan=2,
                                                                                sticky="ew", pady=(8, 0))
        r += 1
        self.price_note = tk.Label(f, text="", bg=CARD, fg=MUTED, font=("Segoe UI", 8), anchor="w")
        self.price_note.grid(row=r, column=0, columnspan=2, sticky="w", pady=(4, 0))
        self.last = None

    def _build_guide_side(self, page):
        outer = tk.Frame(page, bg=BORDER)
        outer.grid(row=0, column=2, sticky="nse", padx=(10, 0))
        f = ttk.Frame(outer, style="Card.TFrame", padding=14)
        f.pack(fill="both", expand=True, padx=1, pady=1)
        ttk.Label(f, text="YOUR GOAL", style="Title.TLabel").grid(row=0, column=0, columnspan=2, sticky="w",
                                                                 pady=(0, 10))
        ttk.Label(f, text="Item level", style="Muted.TLabel").grid(row=1, column=0, sticky="w", pady=3, padx=(0, 10))
        sp = ttk.Spinbox(f, textvariable=self.app.vars["g_ilvl"], from_=1, to=100, increment=1, width=6,
                         command=self._fill)
        sp.grid(row=1, column=1, sticky="w")
        ttk.Label(f, text="Any of: need", style="Muted.TLabel").grid(row=2, column=0, sticky="w", pady=3,
                                                                    padx=(0, 10))
        self.need_var = tk.StringVar(value=str(self.app.vars["g_any_need"].get()))
        self.need_box = ttk.Combobox(f, textvariable=self.need_var, state="readonly", width=4)
        self.need_box.grid(row=2, column=1, sticky="w")
        tk.Label(f, text="Must have: every one of\nthese stats.\n\nAny of: the item needs\nthat many of these.\n"
                         "(Set a stat to Any of\nto use this box.)\n\n"
                         "Tiers count from the best\nthe item level allows.",
                 bg=CARD, fg=MUTED, font=("Segoe UI", 9), justify="left", anchor="w").grid(
            row=3, column=0, columnspan=2, sticky="w", pady=(12, 0))

    def _shared(self):
        """The settings on this window that the roller pages use too."""
        return [str(self.app.vars[k].get()) for k in ("est_ilvl", "est_fractured", "est_chaos_tier", "chaos_per_div",
                                                      "ex_per_chaos")]

    def close(self):
        """Closed without "Use these stats": the pages never keep a cost for settings that changed here."""
        changed = not self.guide and self._shared() != self._before
        self.destroy()
        if changed:
            self.app.refresh_cost()

    def _recalc(self):
        if getattr(self, "guide", False):
            return
        self.last = None                              # worked out before this change: never hand it to the page
        if self._calc_job:
            self.after_cancel(self._calc_job)
        self._calc_job = self.after(250, self._start_calc)

    def _weighted(self):
        return self.pool.is_weighted(self.cls, self.variant_var.get())

    def _show_weight_note(self):
        if hasattr(self, "weight_lbl"):
            w = self._weighted()
            self.weight_lbl.config(text=(WEIGHTED_SHORT if w else "⚠ " + WEIGHT_WARN_SHORT),
                                   fg=MUTED if w else "#e0a050")

    def _start_calc(self):
        self._calc_job = None
        self._show_weight_note()
        targets = self._targets()
        if not targets:
            self.last = None
            self.cost_big.config(text="-")
            self.cost_text.config(text="Pick stats to see the cost.")
            self.cost_money.config(text="")
            return
        pool = self._pool()
        try:
            need = int(self.need_var.get())
        except Exception:
            need = 1
        ilvl, fr = self._ilvl(), self.app.fractured_spec()
        self._calc_seq += 1
        seq = self._calc_seq
        self.last = None
        if self.ta:
            res = self.app.ta_odds(targets, min(need, 2), self.variant_var.get(), ilvl)
            self.ta_last = res
            if not res or not res["p"]:
                self.cost_big.config(text="-")
                self.cost_money.config(text="")
                self.cost_text.config(text="These stats can't roll on this base with these orbs.")
                return
            bases, augs = 1 / res["p"], res["augs"] / res["p"]
            self.cost_big.config(text=f"≈ {bases:,.0f} bases")
            self.cost_text.config(text=f"per hit: {bases:,.0f} Transmute + {augs:,.0f} Augment\n"
                                       f"{res['p'] * 100:.1f}% chance per base")
            self._show_money()
            return
        room, floor = self._slots(), self.app.chaos_min_level()
        self._frac = self.app.picked_fracture(pool, targets, fr, ilvl)
        why = self.app.cant_happen(pool, targets, need, fr, room, ilvl, floor)
        if why:
            self.cost_big.config(text="-")
            self.cost_money.config(text="")
            self.cost_text.config(text=why)
            return
        self.cost_big.config(text="...")
        self.cost_money.config(text="")
        self.cost_text.config(text="Working it out...")

        def work():
            try:
                res = AX.summarize(AX.simulate(pool, targets, need, ilvl, fr, trials=800, max_rolls=COST_ORBS,
                                               min_level=floor, budget=COST_ORBS, room=room,
                                               stop=lambda: seq != self._calc_seq))
            except Exception as e:
                res = {"error": str(e)}
            self.after(0, lambda: self._show_calc(seq, res, targets, need))
        threading.Thread(target=work, daemon=True).start()

    def _show_calc(self, seq, res, targets, need):
        if seq != self._calc_seq or not self.winfo_exists():
            return
        if not res or res.get("error"):
            self.cost_big.config(text="-")
            self.cost_text.config(text=(res or {}).get("error") or
                                  "These stats can't roll on this base at this item level.")
            self.cost_money.config(text="")
            return
        self.last = res
        if res["mean"] is None:
            self.cost_big.config(text=self.app.chaos_more_than(res["floor"]).split("  ·  ")[0])
            self.cost_text.config(text=RARE_GOAL)
            self._show_money()
            return
        n = lambda x: f"{AX.about(x, res['hits']):,}"
        self.cost_big.config(text=(f"≈ {n(res['mean'])} " if self._weighted() else f"{n(res['mean'])}+ ")
                             + self.app.chaos_name())
        self.cost_text.config(text=f"Half the time within {n(res['median'])}\n9 in 10 within {n(res['p90'])}"
                              + (f"\nYour fractured {self._frac.family.label()} counts as one of them if it is "
                                 f"{' or '.join(self._frac.tiers)}." if self._frac else ""))
        self._show_money()

    def _rates(self):
        def num(k):
            try:
                return AX.number(self.app.vars[k].get())
            except Exception:
                return 0.0
        return num("chaos_per_div"), num("ex_per_chaos")

    def _show_money(self):
        if self.ta:
            res = getattr(self, "ta_last", None)
            txt = self.app.ta_cost_text(res) if res and res["p"] else ""
            money = next((x for x in re.split(r"  ·  |\n", txt) if "Divine" in x), "")
            self.cost_money.config(text=money or ("Get live prices for the orb cost." if res else ""))
            return
        if not self.last:
            self.cost_money.config(text="")
            return
        if self.last["mean"] is None:
            money = self.app.chaos_more_than(self.last["floor"]).partition("  ·  ")[2]
            self.cost_money.config(text=money[:1].upper() + money[1:])
            return
        self.cost_money.config(text=self.app.chaos_money(self.last["mean"], self.last["hits"]) or
                               "Get live prices for the price of this orb.")

    def _price_typed(self, key):
        self.app._rate_typed(key)
        self._show_money()

    def _fetch_prices(self):
        league = (self.app.vars["league"].get() or "").strip()
        self.price_note.config(text="Fetching...")

        def work():
            try:
                leagues = AX.fetch_leagues()
                lg = AX.pick_league(league, leagues, self.app.vars["league_manual"].get())
                prices = AX.fetch_prices(lg)
                c, d, e = prices.get("chaos orb"), prices.get("divine orb"), prices.get("exalted orb")
                if not (c and d and e):
                    raise ValueError("Chaos, Divine or Exalted price missing from poe.ninja's answer.")
                self.after(0, lambda: self._got_prices(lg, leagues, d / c, c / e, None, prices))
            except Exception as err:
                self.after(0, lambda err=err: self._got_prices(league, [], 0, 0, err))
        threading.Thread(target=work, daemon=True).start()

    def _got_prices(self, league, leagues, cpd, epc, err, prices=None):
        if not self.winfo_exists():
            return
        if err:
            self.price_note.config(text="Couldn't reach poe.ninja. Type prices in.")
            self.app._log(f"Price fetch failed: {err}", RED)
            return
        if leagues:
            self.league_box.config(values=leagues)
        self.app._prices_in(league, prices or {}, cpd, epc)
        self._before = self._shared()                 # the pages have these prices now
        self.price_note.config(text=f"poe.ninja, {time.strftime('%H:%M')}")
        self.app._log(f"Prices ({league}): 1 Divine = {cpd:.1f} Chaos, 1 Chaos = {epc:.1f} Exalted.", MUTED)
        self._show_money()

    def _ok(self):
        if self.guide:
            rows = [(f, GUIDE_DEPTH_OF.get(v.get(), 2), self.group_of[f].get() if f in self.group_of else "Must have")
                    for f, v in self.chosen]
            try:
                need = int(self.need_var.get())
            except Exception:
                need = 1
            self.app.guide_set(self.cls, rows, self.variant_var.get(), self._rune(), need)
            self.destroy()
            return
        try:
            self.app.vars["ta_need" if self.ta else "need"].set(int(self.need_var.get()))
        except Exception:
            pass
        if self.ta:
            self.app.set_ta_targets(self.cls, self._targets(), self.variant_var.get())
        else:
            self.app.vars["item_rune"].set(self._rune())
            self.app.set_targets(self.cls, self._targets(), self.variant_var.get(), self.last)
        if self._shared() != self._before:
            self._before = self._shared()             # this page has its cost, the other one needs it too
            self.app.refresh_cost("chaos" if self.ta else "ta")
            self.app.rx_refresh("chaos")
        self.app._save_config(quiet=True)
        self.destroy()


def save_screen(bbox, path):
    """Save a part of the screen as PNG (Pillow if there, else PowerShell's System.Drawing)."""
    try:
        from PIL import ImageGrab
        ImageGrab.grab(bbox=bbox, all_screens=True).save(path)
        return
    except Exception:
        pass
    x1, y1, x2, y2 = bbox
    ps = ("Add-Type -AssemblyName System.Drawing; "
          f"$b = New-Object System.Drawing.Bitmap {x2 - x1}, {y2 - y1}; "
          "$g = [System.Drawing.Graphics]::FromImage($b); "
          f"$g.CopyFromScreen({x1}, {y1}, 0, 0, $b.Size); "
          f"$b.Save('{path}', [System.Drawing.Imaging.ImageFormat]::Png)")
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], timeout=30,
                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def _shots_origin():
    """Where layout-check windows open: POE2ROLLER_SHOTS_AT="x,y" (another monitor), else 40,40."""
    try:
        x, y = (int(v) for v in os.environ.get("POE2ROLLER_SHOTS_AT", "").split(","))
        return x, y
    except Exception:
        return 40, 40


SHOTS_AT = _shots_origin()


def run_shots(app, folder, sizes=((1300, 940), (1240, 800))):
    """Check mode for the layout: show every page at each size, save a picture of it (top, middle and
    bottom when it scrolls), then close without saving settings."""
    os.makedirs(folder, exist_ok=True)
    jobs = []
    for w, h in sizes:
        for i in range(app.tabs.index("end")):
            if app.tabs._pages[i].get("hidden"):
                continue                        # Safe edition: never shown
            for pos in (0.0, 0.5, 1.0):
                jobs.append((w, h, i, pos))
    try:
        app.attributes("-topmost", True)
    except Exception:
        pass

    def step(k=0):
        while k < len(jobs):
            w, h, i, pos = jobs[k]
            page = app.tabs._pages[i]["widget"]
            if pos == 0.0 or getattr(page, "_bar_on", False):
                break
            k += 1                                  # no scrolling there: one picture is enough
        if k >= len(jobs):
            app.destroy()
            return
        w, h, i, pos = jobs[k]
        app.geometry(f"{w}x{h}+{SHOTS_AT[0]}+{SHOTS_AT[1]}")
        app.tabs.select(i)
        page = app.tabs._pages[i]["widget"]
        app.update_idletasks()
        try:
            page.canvas.yview_moveto(pos)
        except Exception:
            pass
        app.after(600, lambda: grab(k))

    def grab(k):
        w, h, i, pos = jobs[k]
        page = app.tabs._pages[i]["widget"]
        if pos and not getattr(page, "_bar_on", False):
            return step(k + 1)
        app.update_idletasks()
        x, y = app.winfo_rootx(), app.winfo_rooty()
        name = re.sub(r"[^A-Za-z0-9]+", "_", app.tabs.tab(i, "text")).strip("_")
        path = os.path.join(folder, f"{w}x{h}_{i:02d}_{name}_{int(pos * 100):03d}.png")
        try:
            save_screen((x, y, x + app.winfo_width(), y + app.winfo_height()), path)
        except Exception as e:
            print("shot failed", path, e)
        step(k + 1)

    app.after(2500, step)


if __name__ == "__main__":
    DK.clean_env()
    if not IS_WIN:
        DK.use_certificates()
    _fonts_back = DK.use_fonts(os.path.join(APP_DIR, "fonts"), DATA_DIR)
    if IS_MAC:
        DK.mac_fonts(os.path.join(APP_DIR, "fonts"), tk, ttk)
    if "--shots" in sys.argv:
        _app = App()
        _app.protocol("WM_DELETE_WINDOW", _app.destroy)
        run_shots(_app, sys.argv[sys.argv.index("--shots") + 1])
        _app.mainloop()
    else:
        _app = App()
        _fonts_back()
        _app.mainloop()
