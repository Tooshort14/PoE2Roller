"""What the app asks a Mac, tried on a real one (GitHub's). Prints the answers. Used by tools/try_build.sh."""
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import poe2_desktop as DK


def show(what, ask):
    try:
        print(f"{what}: {ask()}", flush=True)
    except Exception as e:
        print(f"{what}: FAILED {type(e).__name__}: {e}", flush=True)


def copied():
    a = DK._mac_count()
    subprocess.run(["pbcopy"], input=b"one")
    b = DK._mac_count()
    subprocess.run(["pbcopy"], input=b"one")
    return a < b < DK._mac_count()


def front():
    import AppKit
    app = AppKit.NSWorkspace.sharedWorkspace().frontmostApplication()
    return app and (str(app.localizedName()), str(app.bundleIdentifier()), DK._mac_front())


def fonts():
    import tkinter as tk
    from tkinter import font, ttk
    DK.mac_fonts(os.path.join(ROOT, "fonts"), tk, ttk)
    r = tk.Tk()
    there = [f for f in ("Selawik", "Selawik Semibold", "DejaVu Sans", "DejaVu Sans Mono", "Apple Symbols") if f in font.families()]
    label = tk.Label(r, text="Rolls of Exile Safe", font=("Segoe UI Semibold", 10))
    r.update()
    got = there, label.cget("font"), label.winfo_reqwidth(), r.tk.call("info", "patchlevel"), r.tk.call("tk", "scaling")
    r.destroy()
    return got


show("macOS", lambda: subprocess.run(["sw_vers", "-productVersion"], capture_output=True, text=True).stdout.strip())
show("each copy is counted, the same text too", copied)
show("the app in front", front)
for name, vk in (("Ctrl or Cmd", DK.CTRL), ("Option", DK.ALT), ("C", DK.KEY_C)):
    show(f"{name} held (should be False)", lambda: DK._mac_down(vk))
t = time.time()
show("a hundred looks at three keys", lambda: [DK._mac_down(k) for _ in range(100) for k in (DK.CTRL, DK.ALT, DK.KEY_C)] and f"{time.time() - t:.3f} s")
show("fonts", fonts)
show("certificates", lambda: (DK.use_certificates(), os.environ.get("SSL_CERT_FILE"), __import__("ssl").get_default_verify_paths().cafile))
show("a website", lambda: __import__("urllib.request").request.urlopen("https://api.github.com/zen", timeout=15).status)
show("voices", lambda: subprocess.run(["say", "-v", "?"], capture_output=True, text=True).stdout.count("\n"))
