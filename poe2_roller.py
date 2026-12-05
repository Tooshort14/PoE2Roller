"""
PoE2 Roller - GUI shell.

A fresh start for Path of Exile 2. Only the look of the PoE1 Roller is kept (see claude/ui-style.md);
no PoE1 crafting data or logic is in here. Add PoE2 features as new tabs.
"""
import json
import os
import sys
import time
import tkinter as tk
from tkinter import ttk

APP_NAME = "PoE2 Roller"
APP_VERSION = "0.1.0"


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
}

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


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"{APP_NAME} {APP_VERSION}")
        self.configure(bg=BG)
        fit_window(self, 1020, 940, 900, 560)
        self.vars = {}
        self._build_style()
        self._load_config()
        self._build_ui()
        self.attributes("-topmost", self.vars["on_top"].get())
        self.protocol("WM_DELETE_WINDOW", self._close)
        self._log(f"{APP_NAME} {APP_VERSION} started.", MUTED)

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
                data.update(json.load(f))
        except Exception:
            pass
        for k, v in data.items():
            if isinstance(v, bool):
                self.vars[k] = tk.BooleanVar(value=v)
            elif isinstance(v, int):
                self.vars[k] = tk.IntVar(value=v)
            elif isinstance(v, float):
                self.vars[k] = tk.DoubleVar(value=v)
            else:
                self.vars[k] = tk.StringVar(value=v)

    def _save_config(self, quiet=False):
        try:
            data = {k: v.get() for k, v in self.vars.items()}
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
                      font=("Consolas", 9), state="disabled", highlightthickness=0, height=8)
        box.grid(row=row, column=col, sticky="nsew", padx=(0, 6) if col == 0 else (6, 0))
        return box

    def _stat(self, parent, row, col, label):
        fr = ttk.Frame(parent, style="Card.TFrame")
        fr.grid(row=row, column=col, sticky="w")
        val = tk.Label(fr, text="0", bg=CARD, fg=TEXT, font=("Segoe UI Semibold", 15))
        val.pack(anchor="w")
        ttk.Label(fr, text=label, style="Muted.TLabel").pack(anchor="w")
        return val

    # ---------- UI ----------
    def _build_ui(self):
        self.tabs = ttk.Notebook(self)
        self.tabs.pack(fill="both", expand=True)

        root = self._tab("Home")
        root.columnconfigure(0, weight=0)
        root.columnconfigure(1, weight=1)
        root.rowconfigure(1, weight=1)

        # header
        head = tk.Frame(root, bg=BG)
        head.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 14))
        ttk.Label(head, text=APP_NAME, style="Head.TLabel").pack(anchor="w")
        tk.Label(head, text=f"v{APP_VERSION}", bg=BG, fg=MUTED, font=("Segoe UI", 9)
                 ).place(relx=1.0, y=2, anchor="ne")
        ttk.Label(head, text="Crafting helper for Path of Exile 2. Features are on their way.",
                  style="Sub.TLabel").pack(anchor="w")

        # left column
        left = tk.Frame(root, bg=BG)
        left.grid(row=1, column=0, sticky="ns", padx=(0, 14))
        c0, f0 = self._card(left, "GETTING STARTED")
        c0.pack(fill="x", pady=(0, 12))
        ttk.Label(f0, style="Muted.TLabel", wraplength=260, justify="left",
                  text="This is an empty shell with the PoE Roller look. PoE2 crafting tabs will be "
                       "added here one by one.").grid(row=1, column=0, sticky="w")

        ctl = tk.Frame(left, bg=BG)
        ctl.pack(fill="x")
        for text, style in (("Start", "Start.TButton"), ("Pause", "Pause.TButton"), ("Stop", "Stop.TButton")):
            b = ttk.Button(ctl, text=text, style=style, state="disabled")
            b.pack(side="left", fill="x", expand=True, padx=(0, 5) if text != "Stop" else 0)
            Tooltip(b, "Nothing to run yet.")

        # right column
        right = tk.Frame(root, bg=BG)
        right.grid(row=1, column=1, sticky="nsew")
        right.columnconfigure(0, weight=1)
        right.rowconfigure(1, weight=1)

        c4, f4 = self._card(right, "LIVE STATUS")
        c4.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        for i in range(3):
            f4.columnconfigure(i, weight=1)
        self.status_lbl = tk.Label(f4, text="IDLE", bg=CARD, fg=MUTED,
                                   font=("Segoe UI Semibold", 20), anchor="w")
        self.status_lbl.grid(row=1, column=0, columnspan=3, sticky="w")
        self.detail_lbl = ttk.Label(f4, text="Ready.", style="Muted.TLabel")
        self.detail_lbl.grid(row=2, column=0, columnspan=3, sticky="w", pady=(0, 8))
        self.stat_a = self._stat(f4, 3, 0, "Used")
        self.stat_b = self._stat(f4, 3, 1, "Per minute")
        self.stat_c = self._stat(f4, 3, 2, "Elapsed")
        self.progress = ttk.Progressbar(f4, mode="determinate", maximum=100)
        self.progress.grid(row=5, column=0, columnspan=3, sticky="ew", pady=(10, 0))

        c5, f5 = self._card(right, "LAST ITEM  /  LOG")
        c5.grid(row=1, column=0, sticky="nsew")
        f5.columnconfigure(0, weight=1)
        f5.columnconfigure(1, weight=1)
        f5.rowconfigure(1, weight=1)
        self.item_box = self._textbox(f5, 1, 0)
        self.log_box = self._textbox(f5, 1, 1)
        for tag, color in (("muted", MUTED), ("green", GREEN), ("red", RED), ("gold", ACCENT), ("blue", BLUE)):
            self.log_box.tag_config(tag, foreground=color)

        self._build_settings()

    def _build_settings(self):
        page = self._tab("Settings")
        c, f = self._card(page, "WINDOW")
        c.pack(fill="x", pady=(0, 12))
        tipped(f, ttk.Checkbutton, "Keeps this window above the game.", text="Always on top",
               variable=self.vars["on_top"],
               command=lambda: self.attributes("-topmost", self.vars["on_top"].get())
               ).grid(row=1, column=0, sticky="w")
        tipped(f, ttk.Button, "Saves your options now. They are also saved when you close the program.",
               text="Save settings", command=self._save_config).grid(row=2, column=0, sticky="w", pady=(10, 0))

        c2, f2 = self._card(page, "PLEASE NOTE")
        c2.pack(fill="x")
        ttk.Label(f2, text=RISK_NOTE, style="Muted.TLabel", wraplength=640, justify="left"
                  ).grid(row=1, column=0, sticky="w")

    # ---------- helpers ----------
    def _log(self, msg, color=TEXT):
        tag = {MUTED: "muted", GREEN: "green", RED: "red", ACCENT: "gold", BLUE: "blue"}.get(color)
        self.log_box.config(state="normal")
        self.log_box.insert("end", time.strftime("%H:%M:%S  ") + msg + "\n", tag)
        self.log_box.see("end")
        self.log_box.config(state="disabled")

    def _set_item(self, text):
        self.item_box.config(state="normal")
        self.item_box.delete("1.0", "end")
        self.item_box.insert("1.0", text)
        self.item_box.config(state="disabled")

    def _set_status(self, label, color, detail=""):
        """IDLE = MUTED, running = GREEN, PAUSED = PURPLE, match / stopped = ACCENT, error = RED."""
        self.status_lbl.config(text=label, fg=color)
        self.detail_lbl.config(text=detail)

    def _close(self):
        self._save_config(quiet=True)
        self.destroy()


if __name__ == "__main__":
    App().mainloop()
