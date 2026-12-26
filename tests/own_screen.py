"""A screen of its own for the tests that open real windows: Xvfb on Linux. On Windows only where WINDOW_TESTS is set, as on GitHub's machines: nobody sits
there. Never on the desktop of somebody's own PC."""
import os
import shutil
import subprocess
import sys
import time


def windows_screen():
    import ctypes
    return ctypes.windll.user32.GetSystemMetrics(0), ctypes.windll.user32.GetSystemMetrics(1)


def before(size):
    """What goes in front of the command that opens the window, for a screen of this size ("1300x1000"). None: there's no such screen here."""
    if sys.platform.startswith("linux") and shutil.which("xvfb-run"):
        return ["xvfb-run", "-a", "-s", f"-screen 0 {size}x24"]
    if sys.platform == "win32" and os.environ.get("WINDOW_TESTS"):
        wide, high = windows_screen()
        return [] if wide >= 1300 and high >= 1000 else None            # the machine that builds the release has 1024 x 768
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


def until(window, done, seconds):
    """Lets the window work until done() is true. As update() does, but it looks at least every 0.3 s: on Windows update() comes back only when nothing at
    all is left to do, and what was true for a second in between is gone by then."""
    end = time.time() + seconds
    while time.time() < end and not done():
        look = time.time() + 0.3
        while time.time() < look and window.tk.dooneevent(2):                # 2: don't wait for one (_tkinter.DONT_WAIT)
            pass
        time.sleep(0.005)
    return done()


def click(w):
    """A left click on it, once it is on the screen: a widget that was only just made isn't there yet, and Tk drops a click on it without a word."""
    w.update_idletasks()
    if not w.winfo_ismapped():
        raise RuntimeError(f"not on the screen: {w.winfo_class()} {w}")
    w.event_generate("<Button-1>")


def restless(window, widths, high):
    """The widths of the window at which the page never comes to rest: a text that needs one pixel more asks for it, gets it from the column beside it, asks for less, loses it again,
    and the page jumps up and down without end. Each width depends on the letters, so all of them are tried."""
    moved, out = [0], []
    window.bind_all("<Configure>", lambda e: moved.__setitem__(0, moved[0] + 1), add="+")

    def rests(most):
        end, last, was = time.time() + most, time.time(), moved[0]
        while time.time() < end:
            if not window.tk.dooneevent(2):
                time.sleep(0.002)
            if moved[0] != was:
                was, last = moved[0], time.time()
            elif time.time() - last > 0.03:
                return True
        return False
    for w in widths:
        window.geometry(f"{round(w * TEXT)}x{min(round(high * TEXT), window.winfo_screenheight())}")
        if not rests(3):
            out.append(round(w * TEXT))
            window.geometry(f"{round(w * TEXT) + 9}x{high}")
            rests(3)
    return out


def cut_off(box):
    """The texts in it that don't get the room they need, stick out of the box they are in, or aren't shown at all for lack of room."""
    out = []
    for w in box.winfo_children():
        out += cut_off(w)
        if w.winfo_class() in ("Label", "TLabel") and box.winfo_ismapped() and (not w.winfo_ismapped() or w.winfo_width() < w.winfo_reqwidth() or w.winfo_height() < w.winfo_reqheight()
                                                                                or w.winfo_x() + w.winfo_width() > box.winfo_width() + 1):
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
