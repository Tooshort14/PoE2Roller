"""A screen of its own for the tests that open real windows: Xvfb on Linux. On Windows only where WINDOW_TESTS is set, as on GitHub's machines: nobody sits
there. Never on the desktop of somebody's own PC."""
import os
import shutil
import subprocess
import sys
import time


def before(size):
    """What goes in front of the command that opens the window, for a screen of this size ("1300x1000"). None: there's no such screen here."""
    if sys.platform.startswith("linux") and shutil.which("xvfb-run"):
        return ["xvfb-run", "-a", "-s", f"-screen 0 {size}x24"]
    if sys.platform == "win32" and os.environ.get("WINDOW_TESTS"):
        return []
    return None


TEXT = float(os.environ.get("TEXT_SIZE") or 1)          # 1.25 or 1.5: as where Windows shows text larger (Settings > Display > Scale)


def larger_text(tk):
    """Before the window opens: what Windows' display setting does. Nothing at 100%."""
    made = tk.Tk.__init__

    def scaled(self, *a, **k):
        made(self, *a, **k)
        self.tk.call("tk", "scaling", 96 / 72 * TEXT)
    if TEXT != 1:
        tk.Tk.__init__ = scaled


def size(window, wide, high):
    """Makes the window as large as it would be then: a width and height at 100%, never larger than the screen."""
    window.geometry(f"{min(round(wide * TEXT), window.winfo_screenwidth())}x{min(round(high * TEXT), window.winfo_screenheight())}+0+0")
    end = time.time() + 1
    while time.time() < end:
        window.update()
        time.sleep(0.02)


def cut_off(box):
    """The texts in it that don't get the room they need, or aren't shown at all for lack of it."""
    out = []
    for w in box.winfo_children():
        out += cut_off(w)
        if w.winfo_class() == "Label" and box.winfo_ismapped() and (not w.winfo_ismapped() or w.winfo_width() < w.winfo_reqwidth() or w.winfo_height() < w.winfo_reqheight()):
            out.append(str(w.cget("text"))[:70])
    return out


def shot(window, name, at=None):
    """A picture of the window, in the folder that the environment variable SHOTS names. Nothing without it. at: the page is scrolled to this one first."""
    folder = os.environ.get("SHOTS")
    if not folder:
        return
    os.makedirs(folder, exist_ok=True)
    if at is not None:
        page = at
        while not (hasattr(page, "canvas") and hasattr(page, "box")):
            page = page.master
        window.update_idletasks()
        page.canvas.yview_moveto(max(0, at.winfo_rooty() - page.box.winfo_rooty() - 60) / max(1, page.box.winfo_height()))
    for _ in range(30):                          # the page is drawn a moment later
        window.update()
        time.sleep(0.02)
    path, (x, y, w, h) = os.path.join(folder, name + ("" if TEXT == 1 else f"_{round(TEXT * 100)}") + ".png"), (window.winfo_rootx(), window.winfo_rooty(), window.winfo_width(), window.winfo_height())
    if sys.platform == "win32":
        from PIL import ImageGrab
        ImageGrab.grab((x, y, x + w, y + h)).save(path)
    else:
        subprocess.run(["import", "-window", "root", "-crop", f"{w}x{h}+{x}+{y}", "+repage", path])
