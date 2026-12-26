"""
What is different on Linux and Mac (no GUI). Windows keeps the code it always had; this file is what the others need instead:

- folders: the app's own, the game's log and the game's settings (Steam's libraries, also on another drive or from Flatpak)
- the clipboard on Linux, without any extra program: reading, writing, and how often it changed
- which window is in front and whether the player holds Ctrl, Alt or C
- the mouse wheel, the fonts the window was made with, the names of things

Nothing here presses a key, clicks or moves the mouse: it only looks.
"""
import glob
import os
import re
import select
import sys
import threading
import time

IS_WIN = sys.platform.startswith("win")
IS_MAC = sys.platform == "darwin"
IS_LINUX = sys.platform.startswith("linux")
GAME = "Path of Exile 2"
STEAM_APP = "2694490"                     # the game's number on Steam
CTRL, ALT, KEY_C = 0x11, 0x12, 0x43       # Windows' numbers for these keys: the app uses them everywhere


def words(platform=sys.platform):
    """Names that differ: the system, its notifications, the file that starts the script version."""
    if platform.startswith("win"):
        return {"os": "Windows", "note": "Windows notification", "start": "Start_RollsOfExile.bat"}
    if platform == "darwin":
        return {"os": "macOS", "note": "Mac notification", "start": "Start_RollsOfExile.command"}
    return {"os": "Linux", "note": "Desktop notification", "start": "Start_RollsOfExile.sh"}


# ---------------------------------------------------------------------------------------------------------------
# folders
# ---------------------------------------------------------------------------------------------------------------
def data_base(platform=sys.platform, env=os.environ, home=None):
    """The folder that holds the app's own folder (the packed version; the script version keeps its files beside it)."""
    home = home or os.path.expanduser("~")
    if platform.startswith("win"):
        return env.get("APPDATA") or home
    if platform == "darwin":
        return os.path.join(home, "Library", "Application Support")
    moved = env.get("XDG_DATA_HOME") or ""
    return moved if moved.startswith("/") else os.path.join(home, ".local", "share")


STEAM = (".local/share/Steam", ".steam/steam", ".steam/root", ".var/app/com.valvesoftware.Steam/.local/share/Steam",
         ".var/app/com.valvesoftware.Steam/data/Steam", "snap/steam/common/.local/share/Steam")


def steam_libraries(home):
    """Linux: every folder Steam installs games in. It lists the ones on other drives in a file."""
    found = {}
    for root in (os.path.join(home, *s.split("/")) for s in STEAM):
        for p in _libraries(root):
            if os.path.isdir(os.path.join(p, "steamapps")):
                found.setdefault(os.path.realpath(p), p)
    return list(found.values())


def _libraries(steam):
    """Steam's own folder and the ones on other drives."""
    try:
        with open(os.path.join(steam, "steamapps", "libraryfolders.vdf"), encoding="utf-8", errors="replace") as f:
            return [steam] + [p.replace("\\\\", "\\") for p in re.findall(r'"path"\s+"([^"]+)"', f.read())]
    except OSError:
        return [steam]


def _registry(path, name):
    """A text the programs of this player keep in Windows' registry, or "". Only read."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path) as key:
            return str(winreg.QueryValueEx(key, name)[0])
    except (ImportError, OSError):
        return ""


def game_folders(platform=sys.platform, registry=_registry):
    """Windows: where the launchers put the game, on any drive. Kakao's (Korea) keeps the folder in the registry, as DaumGames until June 2026 (the sources are
    in claude/project-notes.md, "The game in other languages"). Steam has a list of its libraries. Linux and Mac: none, see game_logs."""
    if not platform.startswith("win"):
        return []
    steam = registry(r"Software\Valve\Steam", "SteamPath")
    return [p for p in (registry(rf"Software\{shop}\POE2", "InstallPath") for shop in ("Kakaogames", "DaumGames")) if p] + [
        os.path.join(p, "steamapps", "common", GAME) for p in (_libraries(steam) if steam else [])]


def _newest(paths):
    """The ones that are there, each once, the one written last first."""
    there = {os.path.realpath(p): p for p in reversed(paths) if os.path.exists(p)}
    return sorted(there.values(), key=os.path.getmtime, reverse=True)


def game_logs(platform=sys.platform, home=None):
    """The game's log files on this computer. Windows: none, its list is in poe2_clientlog."""
    home, log = home or os.path.expanduser("~"), os.path.join("logs", "Client.txt")
    if platform.startswith("linux"):
        wine = os.path.join("drive_c", "Program Files (x86)", "Grinding Gear Games", GAME, log)
        return _newest([os.path.join(p, "steamapps", "common", GAME, log) for p in steam_libraries(home)]
                       + [os.path.join(home, ".wine", wine)] + glob.glob(os.path.join(glob.escape(home), "Games", "*", wine)))
    if platform == "darwin":                          # where exactly isn't known yet: every folder named after this game
        lib = os.path.join(glob.escape(home), "Library")
        return _newest([p for place in ("Caches", "Logs", "Application Support") for name in ("*PathOfExile2*", "*Path of Exile 2*")
                        for sub in ("", "[Ll]ogs") for p in glob.glob(os.path.join(lib, place, name, sub, "Client.txt"))])
    return []


def game_settings(platform=sys.platform, home=None):
    """The folders with the game's settings and loot filters. Windows: none, its list is in poe2_filter."""
    home, docs = home or os.path.expanduser("~"), os.path.join("Documents", "My Games", GAME)
    if platform.startswith("linux"):
        user = os.path.join("pfx", "drive_c", "users", "steamuser")
        return _newest([os.path.join(p, "steamapps", "compatdata", STEAM_APP, user, docs) for p in steam_libraries(home)]
                       + glob.glob(os.path.join(glob.escape(home), ".wine", "drive_c", "users", "*", docs)))
    if platform == "darwin":
        base = os.path.join(home, "Library", "Application Support", GAME)
        return _newest([base, os.path.join(base, "Preferences")])
    return []


def documents():
    """The player's Documents folder: where Windows says it is (it can be on another drive, in OneDrive, or have a name in another language), then the
    usual places."""
    found = []
    try:
        import ctypes
        buf = ctypes.create_unicode_buffer(260)
        if not ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, buf) and buf.value:
            found.append(buf.value)
    except Exception:                                 # not on Windows
        pass
    home = os.path.expanduser("~")
    return found + [d for d in (os.path.join(home, "Documents"), os.path.join(home, "OneDrive", "Documents")) if d not in found]


# ---------------------------------------------------------------------------------------------------------------
# the packed app
# ---------------------------------------------------------------------------------------------------------------
def clean_env(env=None, packed=None):
    """A packed app runs with its own libraries. The programs it starts (the browser, the voice) need the computer's: so the setting is
    put back, once, at the start."""
    env = os.environ if env is None else env
    old = env.pop("LD_LIBRARY_PATH_ORIG", None)
    if old is not None:
        env["LD_LIBRARY_PATH"] = old
    elif getattr(sys, "frozen", False) if packed is None else packed:
        env.pop("LD_LIBRARY_PATH", None)


CERTIFICATES = ("/etc/ssl/certs/ca-certificates.crt", "/etc/pki/tls/certs/ca-bundle.crt", "/etc/pki/ca-trust/extracted/pem/tls-ca-bundle.pem",
                "/etc/ssl/ca-bundle.pem", "/etc/ssl/cert.pem")          # Debian, Ubuntu, Arch; Fedora (2); openSUSE; Mac, Alpine


def use_certificates(env=None, known=None, exists=os.path.exists):
    """A packed app looks for the certificates that websites are checked with where the computer it was made on keeps them. Not there: the
    places the other systems use. Every website stays checked; without any certificates nothing loads."""
    env = os.environ if env is None else env
    if env.get("SSL_CERT_FILE") or env.get("SSL_CERT_DIR"):
        return
    if known is None:
        import ssl
        known = ssl.get_default_verify_paths()        # names only what is there
    if known.cafile or known.capath and exists(known.capath):
        return
    place = next((p for p in CERTIFICATES if exists(p)), None)
    if place:
        env["SSL_CERT_FILE"] = place


def own_file(exe=None, platform=sys.platform):
    """The file (on a Mac the app, which is a folder) the player downloaded and starts."""
    exe = exe or sys.executable
    if platform == "darwin" and ".app/Contents/" in exe:
        return exe[:exe.index(".app/Contents/") + 4]
    return exe


# ---------------------------------------------------------------------------------------------------------------
# the window: wheel, fonts, signs
# ---------------------------------------------------------------------------------------------------------------
def monitor_at(x, y, whole):
    """(left, top, right, bottom) of the monitor with this point, without the taskbar. whole: the answer where only the main screen's size is known."""
    if IS_WIN:
        try:
            import ctypes
            from ctypes import wintypes as W

            class Info(ctypes.Structure):
                _fields_ = [("size", W.DWORD), ("all", W.RECT), ("free", W.RECT), ("flags", W.DWORD)]
            u, info = ctypes.WinDLL("user32"), Info(ctypes.sizeof(Info))
            u.MonitorFromPoint.restype, u.MonitorFromPoint.argtypes = W.HMONITOR, [W.POINT, W.DWORD]
            u.GetMonitorInfoW.argtypes = [W.HMONITOR, ctypes.POINTER(Info)]
            if u.GetMonitorInfoW(u.MonitorFromPoint(W.POINT(int(x), int(y)), 2), ctypes.byref(info)):              # 2: the nearest one
                return info.free.left, info.free.top, info.free.right, info.free.bottom
        except Exception:
            pass
    return whole


def popup_at(left, top, high, w, h, area):
    """Where a small window of w x h goes for something at left, top that is `high`: under it, above it when there is no room, never off its monitor."""
    l, t, r, b = area
    y = top + high + 6
    if y + h > b - 8:
        y = top - h - 6 if top - h - 6 >= t + 8 else max(t + 8, b - 8 - h)
    return max(l + 8, min(left + 12, r - 8 - w)), y


def beside(x, y, w, h, area):
    """Where a small window of w x h goes for the mouse at x, y: right of it, left of it when there is no room, never off its monitor and never under the mouse."""
    l, t, r, b = area
    left = x + 24 if x + 24 + w <= r - 8 else x - 24 - w
    return max(l + 8, min(left, r - 8 - w)), max(t + 8, min(y + 16, b - 8 - h))


def wheel_events(platform=sys.platform):
    return ("<MouseWheel>", "<Button-4>", "<Button-5>") if platform.startswith("linux") else ("<MouseWheel>",)


def wheel_steps(event, platform=sys.platform):
    """How far to scroll: up is negative."""
    if event.num in (4, 5):
        return -1 if event.num == 4 else 1
    if platform == "darwin" and abs(event.delta) < 120:
        return -int(event.delta)
    return int(-event.delta / 120)


FONTS = {"Segoe UI": "Selawik", "Segoe UI Semibold": "Selawik Semibold", "Segoe UI Symbol": "DejaVu Sans", "Consolas": "DejaVu Sans Mono"}
SIGNS = {"⌖": "⊕", "⌕": "⚲", "＋": "+", "📌": "⚑"}         # not in the fonts Linux gets


def sign(char, platform=sys.platform):
    return SIGNS.get(char, char) if platform.startswith("linux") else char


def fonts_conf(folder, cache, system):
    """Linux: a font list that gives the window the letters it was made with (as wide as Windows' own, free to share), under Windows'
    names. Ours come before the system's rules, which would put other fonts in their place. No colour emoji: older versions of the
    window library crash on them."""
    q = lambda s: s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    match = "".join(f'<match target="pattern"><test name="family" compare="eq"><string>{a}</string></test>'
                    f'<edit name="family" mode="assign" binding="strong"><string>{b}</string></edit></match>\n' for a, b in FONTS.items())
    return ('<?xml version="1.0"?>\n<!DOCTYPE fontconfig SYSTEM "fonts.dtd">\n<fontconfig>\n'
            f'<dir>{q(folder)}</dir>\n{match}<include ignore_missing="yes">{q(system)}</include>\n<cachedir>{q(cache)}</cachedir>\n'
            '<selectfont><rejectfont><pattern><patelt name="color"><bool>true</bool></patelt></pattern></rejectfont></selectfont>\n'
            '</fontconfig>\n')


def use_fonts(folder, data_dir):
    """Before the window opens. Returns a function for after it: the programs the app starts get the system's own font list again."""
    if not IS_LINUX or not os.path.isdir(folder):
        return lambda: None
    old = os.environ.get("FONTCONFIG_FILE")
    try:
        path, cache = os.path.join(data_dir, "fonts.conf"), os.path.join(data_dir, "font_cache")
        with open(path, "w", encoding="utf-8") as f:
            f.write(fonts_conf(folder, cache, old or "/etc/fonts/fonts.conf"))
    except OSError:
        return lambda: None
    os.environ["FONTCONFIG_FILE"] = path

    def back():
        if old is None:
            os.environ.pop("FONTCONFIG_FILE", None)
        else:
            os.environ["FONTCONFIG_FILE"] = old
    return back


def mac_font(font):
    """("Segoe UI", 10, "bold") as a Mac needs it: the font's other name, and larger, because a Mac counts 72 dots to an inch and Windows 96."""
    if not isinstance(font, (tuple, list)) or len(font) < 2 or not isinstance(font[1], (int, float)):
        return font
    name = "Apple Symbols" if font[0] == "Segoe UI Symbol" else FONTS.get(font[0], font[0])
    return (name, round(font[1] * 4 / 3) if font[1] > 0 else font[1]) + tuple(font[2:])


def mac_fonts(folder, tk, ttk):
    """Mac: adds the fonts for this program only, and passes every font the window asks for through mac_font."""
    try:
        import CoreText
        import Foundation
        for name in os.listdir(folder):
            if name.endswith(".ttf"):
                CoreText.CTFontManagerRegisterFontsForURL(Foundation.NSURL.fileURLWithPath_(os.path.join(folder, name)), 1, None)
    except Exception:
        pass                                          # then the Mac's own font is used
    patch_fonts(tk, ttk)


def patch_fonts(tk, ttk):
    def fix(options):
        return dict(options, font=mac_font(options["font"])) if isinstance(options, dict) and "font" in options else options
    plain, style = tk.Misc._options, ttk.Style.configure
    tk.Misc._options = lambda self, cnf, kw=None: plain(self, fix(cnf), fix(kw))
    ttk.Style.configure = lambda self, name, query_opt=None, **kw: style(self, name, query_opt, **fix(kw))


def text_dpi(d=None):
    """Linux: the text size the player set in the desktop's settings, as dots per inch (96 is normal). None when it doesn't say."""
    try:
        d = d or _open()
        from Xlib import Xatom
        got = d.screen().root.get_full_property(Xatom.RESOURCE_MANAGER, Xatom.STRING)
        text = got.value.decode("latin-1") if got and isinstance(got.value, bytes) else str(got.value if got else "")
        m = re.search(r"^Xft\.dpi:\s*([\d.]+)", text, re.M)
        return float(m.group(1)) if m else None
    except Exception:
        return None


# ---------------------------------------------------------------------------------------------------------------
# Linux: the screen's clipboard, keys and windows
# ---------------------------------------------------------------------------------------------------------------
_lock = threading.RLock()
_screen = {}                              # "ask": the connection for questions, "count": the one that hears of changes


def _open():
    from Xlib import display
    return display.Display()


def forget():
    """Drops the connections: the next question opens new ones."""
    with _lock:
        for d in (_screen.pop("ask", None), _screen.pop("count", None)):
            try:
                d and d.close()
            except Exception:
                pass
        _screen.clear()


def _ask(question, otherwise):
    """question(connection) on the one kept open. The screen's connection can end (log out, a crash): then a new one, next time."""
    with _lock:
        try:
            if "ask" not in _screen:
                _screen["ask"] = _open()
            return question(_screen["ask"])
        except Exception:
            forget()
            return otherwise


def _property(d, win, name):
    got = win.get_full_property(d.intern_atom(name), 0)
    return got.value if got else None


def _title(d, win):
    from Xlib.error import XError
    try:
        raw = _property(d, win, "_NET_WM_NAME")
        name = raw.decode("utf-8", "replace") if isinstance(raw, bytes) else win.get_wm_name() or ""
        return str(name), " ".join(win.get_wm_class() or ())
    except XError:                                    # closed meanwhile
        return "", ""


def is_game(title, kind=""):
    """Steam gives every game's window a name of its own; the title alone could also be a browser's ("Path of Exile 2 trade")."""
    return "steam_app_" + STEAM_APP in kind.lower() or title.strip().lower() == GAME.lower()


def _x_front(d):
    root = d.screen().root
    ids = _property(d, root, "_NET_ACTIVE_WINDOW")
    if ids is not None and len(ids) and ids[0]:
        return is_game(*_title(d, d.create_resource_object("window", ids[0])))
    win = d.get_input_focus().focus                   # a desktop that doesn't say: the window with the keyboard, or one around it
    while hasattr(win, "query_tree") and win.id != root.id:
        if is_game(*_title(d, win)):
            return True
        win = win.query_tree().parent
    return False


def _x_keys(d):
    """{key: the numbers it has on this keyboard}. C is the one that types a c, or the one in its place on a keyboard without one."""
    from Xlib import XK
    now = time.time()
    if now - _screen.get("keys_at", 0) > 10:          # the player can switch keyboards any time
        first, last = d.display.info.min_keycode, d.display.info.max_keycode
        signs = {}
        for i, row in enumerate(d.get_keyboard_mapping(first, last - first + 1)):
            for s in row:
                signs.setdefault(s, set()).add(first + i)
        by = lambda *names: set().union(*(signs.get(XK.string_to_keysym(n), set()) for n in names))
        _screen.update(keys_at=now, keys={CTRL: by("Control_L", "Control_R"), ALT: by("Alt_L", "Alt_R"), KEY_C: by("c") or {54}})
    return _screen["keys"]


def _x_down(vk):
    def question(d):
        codes, held = _x_keys(d).get(vk, ()), d.query_keymap()
        return any(held[c >> 3] >> (c & 7) & 1 for c in codes)
    return _ask(question, False)


def _x_count():
    """How often the clipboard got a new owner. A copy with the same text counts, too."""
    from Xlib.ext import xfixes
    with _lock:
        try:
            if "count" not in _screen:
                d = _screen["count"] = _open()
                d.xfixes_query_version()
                d.xfixes_select_selection_input(d.screen().root, d.intern_atom("CLIPBOARD"), xfixes.XFixesSetSelectionOwnerNotifyMask)
                d.sync()
                _screen["changes"] = _screen.get("changes", 0)
            d = _screen["count"]
            while d.pending_events():
                d.next_event()
                _screen["changes"] += 1
            return _screen["changes"]
        except Exception:
            forget()
            return 0


def clip_get(wait=1.5):
    """Linux: the text on the clipboard, "" without any."""
    from Xlib import X
    d = _open()
    try:
        win = d.screen().root.create_window(0, 0, 1, 1, 0, X.CopyFromParent, event_mask=X.PropertyChangeMask)
        clip, place, parts = d.intern_atom("CLIPBOARD"), d.intern_atom("ROLLS_OF_EXILE"), d.intern_atom("INCR")
        end = [time.time() + wait]

        def event(wanted):
            while True:
                while d.pending_events():
                    e = d.next_event()
                    if wanted(e):
                        return e
                left = end[0] - time.time()
                if left <= 0:
                    return None
                select.select([d.fileno()], [], [], left)

        for kind, code in (("UTF8_STRING", "utf-8"), ("STRING", "latin-1")):
            win.convert_selection(clip, d.intern_atom(kind), place, X.CurrentTime)
            d.flush()
            e = event(lambda e: e.type == X.SelectionNotify)
            if e is None:
                return ""
            if e.property == X.NONE:
                continue
            got = win.get_full_property(place, X.AnyPropertyType)
            if got is None:
                return ""
            if got.property_type != parts:
                win.delete_property(place)
                return _bytes(got.value).decode(code, "replace")
            data = []                                 # a long text comes in parts
            win.delete_property(place)
            d.flush()
            while True:
                end[0] = time.time() + wait
                if event(lambda e: e.type == X.PropertyNotify and e.atom == place and e.state == X.PropertyNewValue) is None:
                    return ""
                got = win.get_full_property(place, X.AnyPropertyType)
                win.delete_property(place)
                d.flush()
                if got is None or not len(got.value):
                    return b"".join(data).decode(code, "replace")
                data.append(_bytes(got.value))
        return ""
    finally:
        d.close()


def _bytes(value):
    return value if isinstance(value, bytes) else value.encode("latin-1") if isinstance(value, str) else bytes(value)


class _Owner:
    """Linux: a program that copies keeps the text and hands it to whoever asks. This does so, on a thread of its own."""
    PART = 200_000

    def __init__(self):
        from Xlib import X
        self.d = _open()
        self.win = self.d.screen().root.create_window(0, 0, 1, 1, 0, X.CopyFromParent)
        self.new, self.wake, self.data = None, os.pipe(), b""
        self.done, self.dead = threading.Event(), False
        threading.Thread(target=self._run, daemon=True).start()

    def put(self, text):
        self.done.clear()
        self.new = text.encode("utf-8", "replace")
        os.write(self.wake[1], b"x")
        return self.done.wait(2) and not self.dead

    def _run(self):
        from Xlib import X
        try:
            while True:
                if self.new is not None:
                    self.data, self.new = self.new, None
                    self.win.set_selection_owner(self.d.intern_atom("CLIPBOARD"), X.CurrentTime)
                    self.d.sync()
                    self.done.set()
                while self.d.pending_events():
                    e = self.d.next_event()
                    if e.type == X.SelectionRequest:
                        self._answer(e)
                ready, _, _ = select.select([self.d.fileno(), self.wake[0]], [], [])
                if self.wake[0] in ready:
                    os.read(self.wake[0], 100)
        except Exception:
            self.dead = True
            self.done.set()

    def _answer(self, e):
        from Xlib import X, Xatom
        from Xlib.protocol import event
        at, place, asker = self.d.intern_atom, e.property or e.target, e.requestor
        texts = [at("UTF8_STRING"), at("text/plain;charset=utf-8"), at("text/plain"), at("TEXT"), Xatom.STRING]
        ignore = lambda *a: None                      # whoever asked can be gone by now
        if e.target == at("TARGETS"):
            asker.change_property(place, Xatom.ATOM, 32, [at("TARGETS")] + texts, onerror=ignore)
        elif e.target in texts:
            kind = at("UTF8_STRING") if e.target == at("TEXT") else e.target
            data = self.data.decode("utf-8").encode("latin-1", "replace") if kind == Xatom.STRING else self.data
            for i in range(0, max(len(data), 1), self.PART):
                asker.change_property(place, kind, 8, data[i:i + self.PART], X.PropModeAppend if i else X.PropModeReplace, onerror=ignore)
        else:
            place = X.NONE
        asker.send_event(event.SelectionNotify(time=e.time, requestor=asker, selection=e.selection, target=e.target, property=place), onerror=ignore)
        self.d.flush()


def clip_set(text):
    """Linux: puts text on the clipboard. True when it's there."""
    with _lock:
        own = globals().get("_owner")
        if own is None or own.dead:
            own = globals()["_owner"] = _Owner()
    return own.put(str(text))


def use_clipboard(pyperclip):
    """Linux: pyperclip needs a program most computers don't have (xclip). The app's own way needs none."""
    if not IS_LINUX or not getattr(pyperclip, "__file__", None):
        return False                                  # another system, or a stand-in from the tests
    try:
        _open().close()
    except Exception:
        return False
    pyperclip.copy, pyperclip.paste = clip_set, clip_get
    return True


# ---------------------------------------------------------------------------------------------------------------
# Mac
# ---------------------------------------------------------------------------------------------------------------
def _mac_front():
    import AppKit
    app = AppKit.NSWorkspace.sharedWorkspace().frontmostApplication()
    return bool(app) and (is_game(str(app.localizedName() or "")) or "pathofexile2" in str(app.bundleIdentifier() or "").lower().replace("-", ""))


def _mac_down(vk):
    import Quartz
    hardware = 1                                      # the keys on the player's desk, not presses that other programs send
    if vk == KEY_C:
        return bool(Quartz.CGEventSourceKeyState(hardware, 8))
    held = Quartz.CGEventSourceFlagsState(hardware)
    return bool(held & (0x80000 if vk == ALT else 0x40000 | 0x100000))       # Option; Control or Command


def _mac_count():
    import AppKit
    return int(AppKit.NSPasteboard.generalPasteboard().changeCount())


# ---------------------------------------------------------------------------------------------------------------
# the same three questions, on both
# ---------------------------------------------------------------------------------------------------------------
def game_in_front():
    """Is Path of Exile 2 the window the player is in?"""
    try:
        return _ask(_x_front, False) if IS_LINUX else _mac_front() if IS_MAC else False
    except Exception:
        return False


def key_down(vk):
    """Is this key held right now?"""
    try:
        return _x_down(vk) if IS_LINUX else _mac_down(vk) if IS_MAC else False
    except Exception:
        return False


def clip_count():
    """How often the clipboard has changed. This doesn't read what is on it."""
    try:
        return _x_count() if IS_LINUX else _mac_count() if IS_MAC else 0
    except Exception:
        return 0
