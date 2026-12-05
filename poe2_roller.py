"""
PoE2 Roller - crafting helper for Path of Exile 2.

Tabs: Chaos spam (use Chaos Orbs on one item until it has the T1/T2 stats you picked), Settings.
Look: claude/ui-style.md. Mod data and matching: poe2_affixes.py.
"""
import json
import os
import queue
import sys
import threading
import time
import tkinter as tk
from tkinter import ttk

import poe2_affixes as AX

# Game input. Missing libraries leave the window usable and say what to do.
INPUT_ERROR = None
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
    import pyautogui
    import pyperclip
    from pynput import keyboard
    pyautogui.FAILSAFE = True    # mouse into a screen corner aborts
    pyautogui.PAUSE = 0
except Exception as _e:          # pragma: no cover - depends on the PC
    INPUT_ERROR = (f"Missing library ({_e}). Start the program with Start_PoE2Roller.bat, which installs "
                   "pyautogui, pyperclip and pynput.")
    pyautogui = pyperclip = keyboard = None

APP_NAME = "PoE2 Roller"
APP_VERSION = "0.3.1"


# ---- where settings and logs live ----
def _data_dir():
    """Packaged as an .exe the program runs from a temporary folder, so files go in %APPDATA%.
    As a plain script they stay next to the script."""
    if getattr(sys, "frozen", False):
        base = os.environ.get("APPDATA") or os.path.expanduser("~")
        folder = os.path.join(base, "PoE2Roller")
        try:
            os.makedirs(folder, exist_ok=True)
            return folder
        except Exception:
            return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


DATA_DIR = _data_dir()
CONFIG_FILE = os.path.join(DATA_DIR, "poe2_roller_config.json")

DEFAULTS = {
    "on_top": False,
    # Chaos spam
    "orb_x": 0, "orb_y": 0,          # Chaos Orb stack (stash or inventory)
    "item_x": 0, "item_y": 0,        # the item being crafted
    "max_chaos": 100,                # most Chaos Orbs one run may use
    "stall_limit": 3,                # stop after this many uses in a row change nothing
    "action_ms": 120,                # wait after each click
    "copy_ms": 150,                  # wait for the game to copy the item text
    "need": 1,                       # stop when this many of the chosen stats are on the item
    "item_class": "",
    "start_delay": 3,                # seconds to click into the game after pressing Start
    "dry_run": False,                # move the mouse but never click
    # roll cost estimate
    "est_ilvl": 82,
    "est_fractured": "Prefix",
    "est_variant": "",
    "chaos_per_div": "11.9",         # poe.ninja, Dec 2026; "Get live prices" updates them
    "ex_per_chaos": "33.4",
    "league": "",
}
HOTKEYS = {"start": "f9", "pause": "f10", "stop": "f8"}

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
    c = PREFIX_C if affix.lower().startswith("pre") else SUFFIX_C
    return tk.Label(parent, text=affix.upper(), bg=bg, fg=c, font=("Segoe UI Semibold", 8), width=7, anchor="w")

RISK_NOTE = ("Automating the game goes against Grinding Gear Games' rules and can get an account banned. "
             "Use this at your own risk.")


def fit_window(win, width, height, min_w=720, min_h=520):
    """Size a window to the wanted size, but never larger than the screen, and centre it."""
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
        if self.tip is not None:
            return
        try:
            tw = tk.Toplevel(self.w)
            tw.wm_overrideredirect(True)
            try:
                tw.attributes("-topmost", True)
            except Exception:
                pass
            outer = tk.Frame(tw, bg=ACCENT)
            outer.pack()
            tk.Label(outer, text=self.text, justify="left", wraplength=330, bg=FIELD, fg=TEXT,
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


class ScrollFrame(tk.Frame):
    """A frame whose content scrolls vertically when the window is too short for it, instead
    of being cut off. Put widgets in .inner."""

    def __init__(self, parent):
        super().__init__(parent, bg=BG)
        self.canvas = tk.Canvas(self, bg=BG, highlightthickness=0, borderwidth=0)
        self.vbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.vbar.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.inner = tk.Frame(self.canvas, bg=BG)
        self._win = self.canvas.create_window(0, 0, window=self.inner, anchor="nw")
        self._bar_on = False
        self.inner.bind("<Configure>", self._fit)
        self.canvas.bind("<Configure>", self._fit)
        self.bind_all("<MouseWheel>", self._wheel, add="+")

    def _fit(self, event=None):
        w, h = self.canvas.winfo_width(), self.canvas.winfo_height()
        rh = self.inner.winfo_reqheight()
        self.canvas.itemconfigure(self._win, width=w, height=max(h, rh))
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
            self.canvas.yview_scroll(int(-event.delta / 120), "units")


def hk_show(name):
    return name.upper()


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"{APP_NAME} {APP_VERSION}")
        self.configure(bg=BG)
        fit_window(self, 1040, 940, 900, 560)
        self.vars = {}
        self.log_lines = []
        self.affixes = AX.AffixData()
        self.pool = AX.ModPool()
        self.targets = []                 # AX.Target, at most 3
        self.q = queue.Queue()
        self.stop_event = threading.Event()
        self.pause_event = threading.Event()
        self.worker = None
        self.run_started = None
        self.used = 0
        self._countdown_job = None
        self._build_style()
        self._load_config()
        self._build_ui()
        self.attributes("-topmost", self.vars["on_top"].get())
        self.protocol("WM_DELETE_WINDOW", self._close)
        self._log(f"{APP_NAME} {APP_VERSION} started.", MUTED)
        if self.affixes.error:
            self._log(self.affixes.error, RED)
        if self.pool.error:
            self._log(self.pool.error, RED)
        if INPUT_ERROR:
            self._log(INPUT_ERROR, RED)
            self._set_status("NOT READY", RED, "Start the program with Start_PoE2Roller.bat.")
        else:
            self.hotkeys = keyboard.Listener(on_press=self._on_key)
            self.hotkeys.daemon = True
            self.hotkeys.start()
        self.after(100, self._poll)
        if self.targets:
            self.after(400, self.update_estimate)

    # ---------- style ----------
    def _build_style(self):
        s = ttk.Style(self)
        s.theme_use("clam")
        # scrolling the page with the wheel must not change numbers or dropdowns under the cursor
        for cls_ in ("TSpinbox", "TCombobox"):
            try:
                self.unbind_class(cls_, "<MouseWheel>")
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
                    bordercolor=BORDER, rowheight=24, borderwidth=0)
        s.map("Treeview", background=[("selected", SELECT)], foreground=[("selected", TEXT)])
        s.configure("Treeview.Heading", background=CARD, foreground=ACCENT, relief="flat",
                    font=("Segoe UI Semibold", 10), padding=(6, 6))
        s.map("Treeview.Heading", background=[("active", BORDER)])
        s.configure("Vertical.TScrollbar", background=FIELD, troughcolor=CARD, arrowcolor=MUTED,
                    bordercolor=CARD)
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
        except Exception:
            pass
        saved_targets = data.pop("targets", [])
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
        self.targets = []
        for t in saved_targets if isinstance(saved_targets, list) else []:
            try:
                fam = self.affixes.family(t["cls"], t["affix"], t["family"])
                tiers = tuple(x for x in t.get("tiers", ["T1"]) if x in AX.TIERS) or ("T1",)
                if fam:
                    self.targets.append(AX.Target(fam, tiers))
            except Exception:
                pass
        self.targets = self.targets[:3]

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

    def _save_config(self, quiet=False):
        try:
            data = {}
            for k, v in self.vars.items():
                try:
                    data[k] = v.get()
                except Exception:
                    data[k] = DEFAULTS.get(k)
            data["targets"] = [t.to_json() for t in self.targets]
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
            if not quiet:
                self._log("Settings saved.", MUTED)
        except Exception as e:
            self._log(f"Could not save settings: {e}", RED)

    # ---------- building blocks ----------
    def _card(self, parent, title):
        outer = tk.Frame(parent, bg=BORDER)
        inner = ttk.Frame(outer, style="Card.TFrame", padding=14)
        inner.pack(fill="both", expand=True, padx=1, pady=1)
        ttk.Label(inner, text=title, style="Title.TLabel").grid(
            row=0, column=0, columnspan=6, sticky="w", pady=(0, 10))
        return outer, inner

    def _tab(self, text):
        """A new scrolling tab. Returns the padded page frame to build on."""
        sf = ScrollFrame(self.tabs)
        self.tabs.add(sf, text=f"  {text}  ")
        page = tk.Frame(sf.inner, bg=BG)
        page.pack(fill="both", expand=True, padx=18, pady=16)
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
        self.tabs = ttk.Notebook(self)
        self.tabs.pack(fill="both", expand=True)
        self._build_chaos_tab()
        self._build_settings()

    def _build_chaos_tab(self):
        root = self._tab("Chaos spam")
        root.columnconfigure(0, weight=0)
        root.columnconfigure(1, weight=1)
        root.rowconfigure(1, weight=1)

        head = tk.Frame(root, bg=BG)
        head.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 14))
        ttk.Label(head, text=APP_NAME, style="Head.TLabel").pack(anchor="w")
        tk.Label(head, text=f"v{APP_VERSION}", bg=BG, fg=MUTED, font=("Segoe UI", 9)
                 ).place(relx=1.0, y=2, anchor="ne")
        ttk.Label(head, text="Chaos-spam a rare until it hits your T1/T2 stats.", style="Sub.TLabel").pack(anchor="w")

        # left column
        left = tk.Frame(root, bg=BG)
        left.grid(row=1, column=0, sticky="ns", padx=(0, 14))

        c1, f1 = self._card(left, "SCREEN POSITIONS")
        c1.pack(fill="x", pady=(0, 12))
        self._pos_row(f1, 1, "Chaos Orb", "orb_x", "orb_y",
                      "Where your Chaos Orbs are: the stack in your stash or inventory.")
        self._pos_row(f1, 2, "Item", "item_x", "item_y",
                      "The rare item you are crafting, in your inventory or stash.")

        c2, f2 = self._card(left, "LIMITS")
        c2.pack(fill="x", pady=(0, 12))
        self._spin_row(f2, 1, "Max Chaos Orbs", "max_chaos", 1, 100000, 10,
                       "The run stops after using this many Chaos Orbs.")
        self._spin_row(f2, 3, "Stall limit", "stall_limit", 1, 20, 1,
                       "If this many Chaos Orbs in a row change nothing on the item, the run stops. "
                       "It usually means you are out of orbs or a click is missing.")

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
        self.class_lbl = tk.Label(f3, text="", bg=CARD, fg=TEXT, font=("Segoe UI Semibold", 11), anchor="w")
        self.class_lbl.grid(row=1, column=0, columnspan=3, sticky="w")
        self.target_box = tk.Frame(f3, bg=CARD)
        self.target_box.grid(row=2, column=0, columnspan=3, sticky="ew", pady=(6, 4))
        self.est_lbl = tk.Label(f3, text="", bg=CARD, fg=ACCENT, font=("Segoe UI Semibold", 10), anchor="w")
        self.est_lbl.grid(row=4, column=0, columnspan=3, sticky="w", pady=(2, 10))
        self.est_tip = Tooltip(self.est_lbl, "")
        brow = ttk.Frame(f3, style="Card.TFrame")
        brow.grid(row=5, column=0, columnspan=3, sticky="ew")
        b = ttk.Button(brow, text="Choose stats...", style="Accent.TButton", command=self.open_picker)
        b.pack(side="left")
        Tooltip(b, "The T1/T2 list for your item type, with odds and roll cost. Pick 1 to 3 stats.")
        nrow = ttk.Frame(brow, style="Card.TFrame")
        nrow.pack(side="right")
        ttk.Label(nrow, text="Stop at", style="Muted.TLabel").pack(side="left", padx=(0, 6))
        self.need_box = ttk.Combobox(nrow, width=3, state="readonly", textvariable=self.vars["need"])
        self.need_box.pack(side="left")
        self.need_box.bind("<<ComboboxSelected>>", lambda e: (self._refresh_targets(), self.update_estimate()))
        self.need_lbl = ttk.Label(nrow, text="", style="Muted.TLabel")
        self.need_lbl.pack(side="left", padx=(6, 0))
        Tooltip(self.need_box, "1 = stop when any one of your stats rolls. 2 or 3 = they must all be on the item "
                               "at once.")
        self._refresh_targets()

        c4, f4 = self._card(right, "LIVE STATUS")
        c4.grid(row=1, column=0, sticky="ew", pady=(0, 12))
        for i in range(3):
            f4.columnconfigure(i, weight=1)
        self.status_lbl = tk.Label(f4, text="IDLE", bg=CARD, fg=MUTED, font=("Segoe UI Semibold", 20), anchor="w")
        self.status_lbl.grid(row=1, column=0, columnspan=3, sticky="w")
        self.detail_lbl = ttk.Label(f4, text="Ready.", style="Muted.TLabel", wraplength=560, justify="left")
        self.detail_lbl.grid(row=2, column=0, columnspan=3, sticky="w", pady=(0, 8))
        self.stat_used = self._stat(f4, 3, 0, "Chaos used")
        self.stat_rate = self._stat(f4, 3, 1, "Chaos / min")
        self.stat_time = self._stat(f4, 3, 2, "Elapsed")
        self.progress = ttk.Progressbar(f4, mode="determinate", maximum=100)
        self.progress.grid(row=5, column=0, columnspan=3, sticky="ew", pady=(10, 0))

        c5, f5 = self._card(right, "LAST ITEM  /  LOG")
        c5.grid(row=2, column=0, sticky="nsew")
        f5.columnconfigure(0, weight=1)
        f5.columnconfigure(1, weight=1)
        f5.rowconfigure(1, weight=1)
        self.item_box = self._textbox(f5, 1, 0)
        self.log_box = self._textbox(f5, 1, 1)
        for tag, color in (("muted", MUTED), ("green", GREEN), ("red", RED), ("gold", ACCENT), ("blue", BLUE)):
            self.log_box.tag_config(tag, foreground=color)

    def _build_settings(self):
        page = self._tab("Settings")
        c, f = self._card(page, "WINDOW")
        c.pack(fill="x", pady=(0, 12))
        tipped(f, ttk.Checkbutton, "Keeps this window above the game.", text="Always on top",
               variable=self.vars["on_top"],
               command=lambda: self.attributes("-topmost", self.vars["on_top"].get())
               ).grid(row=1, column=0, sticky="w")

        c1, f1 = self._card(page, "CHAOS SPAM")
        c1.pack(fill="x", pady=(0, 12))
        self._spin_row(f1, 1, "Wait after each click (ms)", "action_ms", 30, 2000, 10,
                       "How long to wait after each click. Raise it if the game misses clicks.")
        self._spin_row(f1, 2, "Wait for item text (ms)", "copy_ms", 50, 2000, 10,
                       "How long to wait for the game to copy the item text after Ctrl+Alt+C.")
        self._spin_row(f1, 3, "Start countdown (s)", "start_delay", 0, 10, 1,
                       "Seconds you get after pressing Start to click into the game window. "
                       f"Starting with {hk_show(HOTKEYS['start'])} in the game needs no countdown.")
        tipped(f1, ttk.Checkbutton, "The run moves the mouse and reads the item but never clicks, and stops "
                                    "after 5 rounds. Use it to check a setup.", text="Dry run (never click)",
               variable=self.vars["dry_run"]).grid(row=4, column=0, columnspan=7, sticky="w", pady=(6, 0))
        ttk.Label(f1, style="Muted.TLabel", wraplength=640, justify="left",
                  text="In the game: turn on Advanced Mod Descriptions (Options > UI) so the copied item text "
                       "shows each mod's tier name. Without it the program checks the numbers instead, which "
                       "works for most stats.").grid(row=5, column=0, columnspan=7, sticky="w", pady=(8, 0))
        tipped(f1, ttk.Button, "Saves your options now. They are also saved when you close the program.",
               text="Save settings", command=self._save_config).grid(row=6, column=0, sticky="w", pady=(10, 0))

        c2, f2 = self._card(page, "PLEASE NOTE")
        c2.pack(fill="x")
        ttk.Label(f2, text=RISK_NOTE, style="Muted.TLabel", wraplength=640, justify="left"
                  ).grid(row=1, column=0, sticky="w")

    # ---------- target stats ----------
    def _refresh_targets(self):
        for w in self.target_box.winfo_children():
            w.destroy()
        cls = self.vars["item_class"].get()
        self.class_lbl.config(text=cls if (cls and self.targets) else "No stats chosen yet")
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
        n = max(1, len(self.targets))
        self.need_box.config(values=[str(i) for i in range(1, n + 1)])
        need = self._num("need", 1, n)
        self.vars["need"].set(need)
        self.need_lbl.config(text=f"of {n}")

    def open_picker(self):
        if getattr(self, "picker", None) and self.picker.winfo_exists():
            self.picker.lift()
            return
        self.picker = StatPicker(self)

    def set_targets(self, cls, targets, variant=None, estimate=None):
        self.vars["item_class"].set(cls)
        self.targets = list(targets)[:3]
        if variant is not None:
            self.vars["est_variant"].set(variant)
        self._refresh_targets()
        self._save_config(quiet=True)
        if self.targets:
            self._log(f"Target stats for {cls}: " + "; ".join(t.describe() for t in self.targets), ACCENT)
        if estimate:
            self._show_estimate(estimate)
        else:
            self.update_estimate()

    def update_estimate(self):
        """Works out the roll cost for the chosen stats in the background and shows it on the main tab."""
        if not self.targets:
            self.est_lbl.config(text="")
            return
        cls = self.targets[0].family.cls
        variant = self.vars["est_variant"].get()
        if variant not in self.pool.variants(cls):
            variant = self.pool.best_variant(cls, self.targets)
        pool = self.pool.data.get(cls, {}).get(variant) or {}
        targets, need = list(self.targets), self._num("need", 1, len(self.targets))
        ilvl, fr = self._num("est_ilvl", 1, 100), self.vars["est_fractured"].get()
        self.est_lbl.config(text="Working out the cost...")

        def work():
            try:
                res = AX.summarize(AX.simulate(pool, targets, need, ilvl, fr, trials=800, max_rolls=5000))
            except Exception:
                res = None
            self.after(0, lambda: self._show_estimate(res))
        threading.Thread(target=work, daemon=True).start()

    def _show_estimate(self, res):
        if not res:
            self.est_lbl.config(text="Can't roll on this base at this item level.")
            return
        try:
            cpd = float(str(self.vars["chaos_per_div"].get()).replace(",", ""))
            epc = float(str(self.vars["ex_per_chaos"].get()).replace(",", ""))
        except Exception:
            cpd = epc = 0
        parts = [f"≈ {res['mean']:,.0f} Chaos"]
        if cpd > 0:
            parts.append(f"{res['mean'] / cpd:,.1f} Divine")
        if epc > 0:
            parts.append(f"{res['mean'] * epc:,.0f} Exalted")
        self.est_lbl.config(text="  ·  ".join(parts))
        self.est_tip.text = (f"Average from simulated rolls. Half the time within {res['median']:,} Chaos, "
                              f"9 in 10 within {res['p90']:,}. A best case: PoE2 hides the real roll weights.")

    # ---------- run control ----------
    def _running(self):
        return bool(self.worker and self.worker.is_alive())

    def _ready_check(self):
        if INPUT_ERROR:
            self._log(INPUT_ERROR, RED)
            return False
        if not self.targets:
            self._set_status("NO STATS", RED, "Choose 1 to 3 stats first: \"Regex: choose stats...\".")
            return False
        for k in ("orb_x", "orb_y", "item_x", "item_y"):
            if self._num(k) <= 0:
                self._set_status("NO POSITIONS", RED, "Set the Chaos Orb and Item positions with Pick first.")
                return False
        return True

    def start(self, from_hotkey=False):
        if self._running() or self._countdown_job:
            return
        if not self._ready_check():
            return
        self._save_config(quiet=True)
        delay = 0 if from_hotkey else self._num("start_delay", 0, 10)
        self._countdown(delay, self._launch, "Click into the game window now. Starting in {}...")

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

    def _launch(self):
        cfg = {k: self._num(k) for k in ("orb_x", "orb_y", "item_x", "item_y", "max_chaos", "stall_limit",
                                          "action_ms", "copy_ms")}
        cfg["need"] = self._num("need", 1, len(self.targets))
        cfg["dry_run"] = bool(self.vars["dry_run"].get())
        self.stop_event.clear()
        self.pause_event.clear()
        self.used = 0
        self.run_started = time.time()
        self.progress.config(value=0)
        self.start_btn.config(state="disabled")
        self.pause_btn.config(state="normal", text=f"Pause ({hk_show(HOTKEYS['pause'])})")
        self.stop_btn.config(state="normal")
        targets = list(self.targets)
        self._log(f"Run started: up to {cfg['max_chaos']} Chaos Orbs, stop when {cfg['need']} of "
                  f"{len(targets)} stat(s) are on the item." + ("  DRY RUN: no clicks." if cfg["dry_run"] else ""),
                  ACCENT)
        self.worker = threading.Thread(target=self._run, args=(cfg, targets), daemon=True)
        self.worker.start()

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
        if self.pause_event.is_set():
            self.pause_event.clear()
            self.pause_btn.config(text=f"Pause ({hk_show(HOTKEYS['pause'])})")
            self._set_status("ROLLING", GREEN, "Resumed.")
            self._log("Resumed.", MUTED)
        else:
            self.pause_event.set()
            self.pause_btn.config(text=f"Resume ({hk_show(HOTKEYS['pause'])})")
            self._set_status("PAUSED", PURPLE, f"Paused. Press Resume ({hk_show(HOTKEYS['pause'])}) to go on.")
            self._log("Paused.", MUTED)

    def _on_key(self, key):
        """Global hotkeys, from any window (runs on the listener's thread)."""
        name = getattr(key, "name", None) or getattr(key, "char", None)
        if not name:
            return
        name = str(name).lower()
        if name == HOTKEYS["stop"]:
            self.stop_event.set()
            self.pause_event.clear()
            self.q.put(("hotkey", "stop"))
        elif name == HOTKEYS["pause"]:
            self.q.put(("hotkey", "pause"))
        elif name == HOTKEYS["start"]:
            self.q.put(("hotkey", "start"))

    # ---------- game input (worker thread) ----------
    def _sleep(self, ms):
        end = time.time() + ms / 1000.0
        while time.time() < end:
            if self.stop_event.is_set():
                raise _Stopped()
            time.sleep(0.01)

    def _wait_if_paused(self):
        while self.pause_event.is_set():
            if self.stop_event.is_set():
                raise _Stopped()
            time.sleep(0.05)
        if self.stop_event.is_set():
            raise _Stopped()

    def _copy_item(self, cfg):
        """Hover the item and copy its text with Ctrl+Alt+C. Returns '' if nothing came."""
        pyautogui.moveTo(cfg["item_x"], cfg["item_y"])
        self._sleep(40)
        for attempt in range(3):
            try:
                pyperclip.copy("")
            except Exception:
                pass
            pyautogui.hotkey("ctrl", "alt", "c")
            waited = 0
            while waited < cfg["copy_ms"] + 400:
                self._sleep(25)
                waited += 25
                try:
                    text = pyperclip.paste() or ""
                except Exception:
                    text = ""
                if "Rarity:" in text:
                    if waited < cfg["copy_ms"]:
                        continue
                    return text
        return ""

    def _use_chaos(self, cfg):
        pyautogui.moveTo(cfg["orb_x"], cfg["orb_y"])
        self._sleep(30)
        if not cfg["dry_run"]:
            pyautogui.click(button="right")
        self._sleep(cfg["action_ms"])
        pyautogui.moveTo(cfg["item_x"], cfg["item_y"])
        self._sleep(30)
        if not cfg["dry_run"]:
            pyautogui.click(button="left")
        self._sleep(cfg["action_ms"])

    def _run(self, cfg, targets):
        q = self.q
        used = 0
        result = ("IDLE", MUTED, "Stopped.")
        try:
            text = self._copy_item(cfg)
            if not text:
                result = ("ERROR", RED, "Could not read the item. Check the Item position and that the game "
                                        "window is in front.")
                return
            info, hits = AX.check_item(targets, text, self.affixes)
            q.put(("item", text, hits, info))
            cls = info["item_class"]
            if not info["advanced"]:
                q.put(("log", "No tier names in the copied text: turn on Advanced Mod Descriptions in the game "
                              "(Options > UI). Checking the numbers instead.", ACCENT))
            want_cls = targets[0].family.cls
            if cls and want_cls and cls != want_cls:
                result = ("WRONG ITEM", RED, f"The item is {cls}, but your stats are for {want_cls}. "
                                             "Choose stats for this item type.")
                return
            if len(hits) >= cfg["need"]:
                result = ("MATCH FOUND", ACCENT, "The item already has your stats. Nothing was used.")
                return
            if info["rarity"] and info["rarity"].lower() != "rare":
                result = ("NOT RARE", RED, f"The item is {info['rarity']}. Chaos Orbs only work on rare items.")
                return
            prev = text
            stalls = 0
            limit = 5 if cfg["dry_run"] else cfg["max_chaos"]
            while used < limit:
                self._wait_if_paused()
                self._use_chaos(cfg)
                used += 1
                q.put(("used", used))
                text = self._copy_item(cfg)
                if not text:
                    result = ("ERROR", RED, "No item under the Item position any more. It may have been "
                                            "picked up or moved: check the game before going on.")
                    return
                info, hits = AX.check_item(targets, text, self.affixes)
                q.put(("item", text, hits, info))
                if info["item_class"] and cls and info["item_class"] != cls:
                    result = ("ERROR", RED, f"A different item ({info['item_class']}) is under the Item "
                                            "position now. Stopped.")
                    return
                if len(hits) >= cfg["need"]:
                    result = ("MATCH FOUND", ACCENT, f"Hit after {used} Chaos Orb(s): "
                              + "; ".join(h.describe() for h in hits))
                    return
                if text == prev and not cfg["dry_run"]:
                    stalls += 1
                    if stalls >= cfg["stall_limit"]:
                        result = ("STOPPED", ACCENT, f"The item did not change {stalls} times in a row: out of "
                                                     "Chaos Orbs, or a click is missing. Check the Chaos Orb "
                                                     "position.")
                        return
                else:
                    stalls = 0
                prev = text
            if cfg["dry_run"]:
                result = ("DRY RUN DONE", ACCENT, "5 rounds without clicking. Positions and reading work.")
            else:
                result = ("STOPPED", ACCENT, f"Used the maximum of {used} Chaos Orbs without a hit.")
        except _Stopped:
            result = ("STOPPED", ACCENT, f"Stopped by you after {used} Chaos Orb(s).")
        except Exception as e:
            if pyautogui and isinstance(e, pyautogui.FailSafeException):
                result = ("ABORTED", RED, "Mouse moved into a screen corner: run aborted.")
            else:
                result = ("ERROR", RED, f"{type(e).__name__}: {e}")
        finally:
            q.put(("done", used) + result)

    # ---------- tests ----------
    def pick_position(self, label, xk, yk):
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

    def test_positions(self):
        if INPUT_ERROR or self._running() or self._countdown_job:
            return
        cfg = {k: self._num(k) for k in ("orb_x", "orb_y", "item_x", "item_y")}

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
        if INPUT_ERROR or self._running() or self._countdown_job:
            return
        cfg = {k: self._num(k) for k in ("item_x", "item_y", "copy_ms")}
        targets = list(self.targets)

        def go():
            def work():
                self.stop_event.clear()
                try:
                    text = self._copy_item(cfg)
                    if not text:
                        self.q.put(("status", "ERROR", RED, "Could not read the item. Check the Item position "
                                                            "and that the game window is in front."))
                        return
                    info, hits = AX.check_item(targets, text, self.affixes)
                    self.q.put(("item", text, hits, info))
                    have = f"{len(hits)} of {len(targets)}" if targets else "no stats chosen"
                    self.q.put(("status", "IDLE", MUTED, f"Read {info['item_class'] or 'item'} "
                                f"({info['rarity'] or '?'}): {have} of your stats are on it."))
                    if not info["advanced"]:
                        self.q.put(("log", "No tier names in the copied text: turn on Advanced Mod Descriptions "
                                           "(Options > UI).", ACCENT))
                    if info["item_class"] and info["item_class"] not in self.affixes.classes:
                        self.q.put(("log", f"No T1/T2 list for item type '{info['item_class']}'.", RED))
                except Exception as e:
                    self.q.put(("status", "ERROR", RED, str(e)))
            threading.Thread(target=work, daemon=True).start()
        self._countdown(self._num("start_delay", 0, 10), go, "Reading the item in {}... (nothing is used)")

    def copy_log(self):
        try:
            self.clipboard_clear()
            self.clipboard_append("\n".join(self.log_lines))
            self._set_status(self.status_lbl.cget("text"), self.status_lbl.cget("fg"), "Log copied.")
        except Exception:
            pass

    # ---------- UI updates (main thread) ----------
    def _poll(self):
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
                elif kind == "log":
                    self._log(msg[1], msg[2])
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
                    self.start_btn.config(state="normal")
                    self.pause_btn.config(state="disabled", text=f"Pause ({hk_show(HOTKEYS['pause'])})")
                    self.stop_btn.config(state="disabled")
                    self.run_started = None
                    try:
                        self.bell()
                    except Exception:
                        pass
                elif kind == "hotkey":
                    if msg[1] == "stop":
                        self.stop()
                    elif msg[1] == "pause":
                        self.toggle_pause()
                    elif msg[1] == "start":
                        self.start(from_hotkey=True)
        except queue.Empty:
            pass
        if self.run_started:
            self._update_stats()
        self.after(100, self._poll)

    def _update_stats(self):
        self.stat_used.config(text=str(self.used))
        if self.run_started:
            secs = max(1, int(time.time() - self.run_started))
            self.stat_time.config(text=f"{secs // 60}:{secs % 60:02d}")
            self.stat_rate.config(text=f"{self.used * 60 / secs:.0f}")
        mx = max(1, self._num("max_chaos", 1))
        self.progress.config(value=min(100, self.used * 100 / mx))
        if self._running() and not self.pause_event.is_set() and not self.stop_event.is_set():
            self.status_lbl.config(text="ROLLING", fg=GREEN)
            self.detail_lbl.config(text=f"Chaos Orb {self.used} of {self._num('max_chaos', 1)}.")

    def _set_status(self, label, color, detail=""):
        self.status_lbl.config(text=label, fg=color)
        self.detail_lbl.config(text=detail)

    def _set_item(self, text, hits=()):
        self.item_box.config(state="normal")
        self.item_box.delete("1.0", "end")
        self.item_box.insert("1.0", text.strip())
        self.item_box.config(state="disabled")

    def _log(self, msg, color=TEXT):
        line = time.strftime("%H:%M:%S  ") + msg
        self.log_lines.append(line)
        box = getattr(self, "log_box", None)
        if box is None:
            return
        tag = {MUTED: "muted", GREEN: "green", RED: "red", ACCENT: "gold", BLUE: "blue"}.get(color)
        box.config(state="normal")
        box.insert("end", line + "\n", tag)
        box.see("end")
        box.config(state="disabled")

    def _close(self):
        self.stop_event.set()
        self._save_config(quiet=True)
        self.destroy()


class _Stopped(Exception):
    pass


class StatPicker(tk.Toplevel):
    """Item types in a side menu, every T1/T2 stat of the chosen type with its odds, up to 3 chosen stats,
    and a cost estimate panel on the right."""

    MAX = 3

    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.title("Choose stats - T1 / T2 list")
        self.configure(bg=BG)
        fit_window(self, 1440, 780, 1100, 560)
        try:
            self.attributes("-topmost", bool(app.vars["on_top"].get()))
        except Exception:
            pass
        self.data = app.affixes
        self.pool = app.pool
        first = self.data.class_names()[0] if self.data.class_names() else ""
        self.cls = app.vars["item_class"].get() if app.vars["item_class"].get() in self.data.classes else first
        self.search_var = tk.StringVar(value="")
        self.chosen = [(t.family, tk.StringVar(value="T1 only" if t.tiers == ("T1",) else "T1 or T2"))
                       for t in app.targets if t.family.cls == self.cls]
        self.rows = {}
        self._calc_job = None
        self._calc_seq = 0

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
        sf.configure(width=200)
        sf.canvas.configure(width=200, bg=CARD)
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
        top.columnconfigure(3, weight=1)
        self.cls_lbl = tk.Label(top, text="", bg=CARD, fg=TEXT, font=("Segoe UI Semibold", 13))
        self.cls_lbl.grid(row=0, column=0, sticky="w", padx=(0, 18))
        ttk.Label(top, text="Search").grid(row=0, column=1, padx=(0, 8))
        e = ttk.Entry(top, textvariable=self.search_var, width=26)
        e.grid(row=0, column=2, sticky="w")
        self.search_var.trace_add("write", lambda *a: self._fill())
        ttk.Label(top, text="Click a stat to add it, click again to remove", style="Muted.TLabel").grid(
            row=0, column=3, sticky="e")

        tree_outer = tk.Frame(mid, bg=BORDER)
        tree_outer.grid(row=1, column=0, sticky="nsew")
        cols = ("stat", "t1", "t2", "o1", "o2")
        st = ttk.Style(self)
        st.configure("Pick.Treeview", rowheight=28)
        self.tree = ttk.Treeview(tree_outer, columns=cols, show="headings", selectmode="browse", style="Pick.Treeview")
        for c, txt, w, stretch, anchor in (("stat", "Stat", 330, True, "w"), ("t1", "T1", 120, False, "w"),
                                           ("t2", "T2", 120, False, "w"), ("o1", "T1 odds", 90, False, "e"),
                                           ("o2", "T1 or T2", 90, False, "e")):
            self.tree.heading(c, text=txt, anchor=anchor)
            self.tree.column(c, width=w, stretch=stretch, anchor=anchor)
        self.tree.tag_configure("prefix_head", foreground=PREFIX_C, background=CARD, font=("Segoe UI Semibold", 10))
        self.tree.tag_configure("suffix_head", foreground=SUFFIX_C, background=CARD, font=("Segoe UI Semibold", 10))
        self.tree.tag_configure("gap", background=FIELD)
        self.tree.tag_configure("chosen", foreground=ACCENT, font=("Segoe UI Semibold", 10))
        vsb = ttk.Scrollbar(tree_outer, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.pack(side="left", fill="both", expand=True, padx=(1, 0), pady=1)
        vsb.pack(side="right", fill="y", pady=1)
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
        ttk.Button(btns, text="Clear", command=self._clear).pack(side="left")
        b = ttk.Button(btns, text="Craft of Exile ↗", command=self._open_coe)
        b.pack(side="left", padx=(6, 0))
        Tooltip(b, "Opens Craft of Exile (PoE2), which has community-estimated mod weights, to check a stat's "
                   "real odds.")
        ttk.Button(btns, text="Cancel", command=self.destroy).pack(side="right")
        ttk.Button(btns, text="Use these stats", style="Hero.TButton", command=self._ok).pack(side="right", padx=(0, 8))

        # ---- right: cost estimate ----
        self._build_cost(page)

        self._select_class(self.cls, keep_chosen=True)

    # ---------- side menu ----------
    def _section(self, title, classes):
        head = tk.Label(self.side, text="", bg=CARD, fg=ACCENT, font=("Segoe UI Semibold", 10), anchor="w",
                        padx=10, pady=5, cursor="hand2")
        head.pack(fill="x")
        body = tk.Frame(self.side, bg=CARD)
        body.pack(fill="x")
        sec = {"title": title, "head": head, "body": body, "open": True}
        head.bind("<Button-1>", lambda e, s=sec: self._toggle(s))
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

    def _toggle(self, sec):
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
        variants = self.pool.variants(cls)
        self.variant_box.config(values=variants)
        self.variant_var.set(self.pool.best_variant(cls, self._targets()) if variants else "")
        self._fill()
        self._show_chosen()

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
    def _pool(self):
        return self.pool.data.get(self.cls, {}).get(self.variant_var.get()) or {}

    def _ilvl(self):
        try:
            return max(1, int(self.app.vars["est_ilvl"].get()))
        except Exception:
            return 82

    @staticmethod
    def _odds_text(p):
        return f"1 in {1 / p:,.0f}" if p else "-"

    def _fill(self):
        self.tree.delete(*self.tree.get_children())
        self.rows = {}
        words = (self.search_var.get() or "").lower().split()
        pool, ilvl = self._pool(), self._ilvl()
        chosen = {id(f) for f, _ in self.chosen}
        groups = {"Prefix": [], "Suffix": []}
        for fam in self.data.families(self.cls):
            hay = " ".join([fam.affix, fam.label(), fam.text("T1"), fam.text("T2"), fam.family,
                            " ".join(fam.all_names())]).lower()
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
                o1 = AX.odds_per_orb(pool, fam, ("T1",), ilvl) if pool else None
                o2 = AX.odds_per_orb(pool, fam, ("T1", "T2"), ilvl) if pool else None
                mark = "✓  " if id(fam) in chosen else "    "
                vals = (mark + fam.label(), range_text(fam.text("T1")),
                        range_text(fam.text("T2")) if fam.text("T2") else "-",
                        self._odds_text(o1), self._odds_text(o2))
                iid = self.tree.insert("", "end", values=vals, tags=("chosen",) if id(fam) in chosen else ())
                self.rows[iid] = fam
        self._show_detail()

    def _show_detail(self):
        sel = self.tree.selection()
        fam = self.rows.get(sel[0]) if sel else None
        if fam is None:
            self.detail.config(text="Odds = chance per Chaos Orb on a full rare (every allowed tier equally likely).")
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
        self.chosen.append((fam, tk.StringVar(value="T1 only")))
        self._show_chosen()
        self._fill_keep()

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
            tk.Label(self.chosen_box, text="None yet. Click a stat in the list above.", bg=CARD, fg=MUTED,
                     font=("Segoe UI", 10)).pack(anchor="w")
        for fam, var in self.chosen:
            row = tk.Frame(self.chosen_box, bg=CARD)
            row.pack(fill="x", pady=2)
            cb = ttk.Combobox(row, textvariable=var, values=["T1 only", "T1 or T2"], state="readonly", width=9)
            cb.pack(side="left")
            cb.bind("<<ComboboxSelected>>", lambda e: self._recalc())
            affix_tag(row, fam.affix).pack(side="left", padx=(10, 0))
            tk.Label(row, text=fam.label(), bg=CARD, fg=TEXT, font=("Segoe UI", 10), anchor="w").pack(side="left")
            ttk.Button(row, text="Remove", width=8, command=lambda f=fam: self._remove(f)).pack(side="right")
        n = max(1, len(self.chosen))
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
        InfoIcon(hdr, "Simulated from thousands of Chaos Orbs on a full rare (3 prefixes, 3 suffixes), using the "
                      "real mod pool for the base. PoE2 hides the true roll weights, so every allowed tier counts "
                      "as equally likely. Real T1s are usually rarer: treat it as a best case.").pack(side="left",
                                                                                                    padx=(6, 0))
        r = 1
        self.variant_var = tk.StringVar(value="")
        self.need_var = tk.StringVar(value=str(self.app.vars["need"].get()))
        for label, make in (("Base", lambda: ttk.Combobox(f, textvariable=self.variant_var, state="readonly", width=20)),
                            ("Item level", lambda: ttk.Spinbox(f, textvariable=self.app.vars["est_ilvl"], from_=1,
                                                               to=100, increment=1, width=6,
                                                               command=lambda: (self._fill(), self._recalc()))),
                            ("Fractured", lambda: ttk.Combobox(f, textvariable=self.app.vars["est_fractured"],
                                                               values=["Prefix", "Suffix", "None"], state="readonly",
                                                               width=8)),
                            ("Stop at", lambda: ttk.Combobox(f, textvariable=self.need_var, state="readonly", width=4))):
            ttk.Label(f, text=label, style="Muted.TLabel").grid(row=r, column=0, sticky="w", pady=3, padx=(0, 10))
            w = make()
            w.grid(row=r, column=1, sticky="w")
            if label == "Base":
                self.variant_box = w
                w.bind("<<ComboboxSelected>>", lambda e: (self._fill(), self._recalc()))
            elif label == "Item level":
                w.bind("<KeyRelease>", lambda e: self._recalc())
            elif label == "Stop at":
                self.need_box = w
                w.bind("<<ComboboxSelected>>", lambda e: self._recalc())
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
                                  anchor="w", justify="left", wraplength=250)
        self.cost_text.grid(row=r, column=0, columnspan=2, sticky="w", pady=(6, 0))
        r += 1

        tk.Frame(f, bg=BORDER, height=1).grid(row=r, column=0, columnspan=2, sticky="ew", pady=(18, 12))
        r += 1
        ph = ttk.Frame(f, style="Card.TFrame")
        ph.grid(row=r, column=0, columnspan=2, sticky="w", pady=(0, 6))
        ttk.Label(ph, text="PRICES", style="Title.TLabel").pack(side="left")
        InfoIcon(ph, "Get live prices reads Chaos, Divine and Exalted prices from poe.ninja's PoE2 currency "
                     "exchange. You can also type them in.").pack(side="left", padx=(6, 0))
        r += 1
        for label, key in (("Chaos per Divine", "chaos_per_div"), ("Exalted per Chaos", "ex_per_chaos")):
            ttk.Label(f, text=label, style="Muted.TLabel").grid(row=r, column=0, sticky="w", pady=3, padx=(0, 10))
            e = ttk.Entry(f, textvariable=self.app.vars[key], width=9)
            e.grid(row=r, column=1, sticky="w")
            e.bind("<KeyRelease>", lambda ev: self._show_money())
            r += 1
        ttk.Label(f, text="League", style="Muted.TLabel").grid(row=r, column=0, sticky="w", pady=3, padx=(0, 10))
        self.league_box = ttk.Combobox(f, textvariable=self.app.vars["league"], width=16,
                                       values=[self.app.vars["league"].get()] if self.app.vars["league"].get() else [])
        self.league_box.grid(row=r, column=1, sticky="w")
        r += 1
        ttk.Button(f, text="Get live prices", command=self._fetch_prices).grid(row=r, column=0, columnspan=2,
                                                                                sticky="ew", pady=(8, 0))
        r += 1
        self.price_note = tk.Label(f, text="", bg=CARD, fg=MUTED, font=("Segoe UI", 8), anchor="w")
        self.price_note.grid(row=r, column=0, columnspan=2, sticky="w", pady=(4, 0))
        self.last = None

    def _recalc(self):
        if self._calc_job:
            self.after_cancel(self._calc_job)
        self._calc_job = self.after(250, self._start_calc)

    def _start_calc(self):
        self._calc_job = None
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
        ilvl, fr = self._ilvl(), self.app.vars["est_fractured"].get()
        self._calc_seq += 1
        seq = self._calc_seq
        self.cost_big.config(text="...")
        self.cost_money.config(text="")
        self.cost_text.config(text="Working it out...")

        def work():
            try:
                res = AX.summarize(AX.simulate(pool, targets, need, ilvl, fr, trials=1200, max_rolls=5000))
            except Exception as e:
                res = {"error": str(e)}
            self.after(0, lambda: self._show_calc(seq, res, targets, need))
        threading.Thread(target=work, daemon=True).start()

    def _show_calc(self, seq, res, targets, need):
        if seq != self._calc_seq or not self.winfo_exists():
            return
        if not res or res.get("error"):
            self.last = None
            self.cost_big.config(text="-")
            self.cost_text.config(text=(res or {}).get("error") or
                                  "These stats can't roll on this base at this item level.")
            self.cost_money.config(text="")
            return
        self.last = res
        self.cost_big.config(text=f"≈ {res['mean']:,.0f} Chaos")
        txt = f"Half the time within {res['median']:,}\n9 in 10 within {res['p90']:,}"
        if res["capped"]:
            txt += "\nSome tries passed 5,000 orbs: very unlikely."
        self.cost_text.config(text=txt)
        self._show_money()

    def _rates(self):
        def num(k):
            try:
                return float(str(self.app.vars[k].get()).replace(",", ""))
            except Exception:
                return 0.0
        return num("chaos_per_div"), num("ex_per_chaos")

    def _show_money(self):
        if not self.last:
            self.cost_money.config(text="")
            return
        cpd, epc = self._rates()
        c = self.last["mean"]
        parts = []
        if cpd > 0:
            parts.append(f"{c / cpd:,.1f} Divine")
        if epc > 0:
            parts.append(f"{c * epc:,.0f} Exalted")
        self.cost_money.config(text="  ·  ".join(parts) if parts else "Enter prices below.")

    def _fetch_prices(self):
        league = (self.app.vars["league"].get() or "").strip()
        self.price_note.config(text="Fetching...")

        def work():
            try:
                leagues = AX.fetch_leagues()
                lg = league if league in leagues else (leagues[0] if leagues else "Standard")
                cpd, epc = AX.fetch_rates(lg)
                self.after(0, lambda: self._got_prices(lg, leagues, cpd, epc, None))
            except Exception as e:
                self.after(0, lambda: self._got_prices(league, [], 0, 0, e))
        threading.Thread(target=work, daemon=True).start()

    def _got_prices(self, league, leagues, cpd, epc, err):
        if not self.winfo_exists():
            return
        if err:
            self.price_note.config(text="Couldn't reach poe.ninja. Type prices in.")
            self.app._log(f"Price fetch failed: {err}", RED)
            return
        if leagues:
            self.league_box.config(values=leagues)
        self.app.vars["league"].set(league)
        self.app.vars["chaos_per_div"].set(f"{cpd:.2f}")
        self.app.vars["ex_per_chaos"].set(f"{epc:.2f}")
        self.price_note.config(text=f"poe.ninja, {time.strftime('%H:%M')}")
        self.app._log(f"Prices ({league}): 1 Divine = {cpd:.1f} Chaos, 1 Chaos = {epc:.1f} Exalted.", MUTED)
        self._show_money()

    def _ok(self):
        try:
            self.app.vars["need"].set(int(self.need_var.get()))
        except Exception:
            pass
        self.app.set_targets(self.cls, self._targets(), self.variant_var.get(), self.last)
        self.app._save_config(quiet=True)
        self.destroy()


if __name__ == "__main__":
    App().mainloop()
