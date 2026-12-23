# A page higher than the window gets a scroll bar, also when its content grows after the page is shown. Uses a real
# window: where there is no screen the test says so and stops. Run: python tests/smoke_scroll.py
import os
import sys
try:
    import tkinter as tk
    root = tk.Tk()
except Exception as e:
    print("skipped, no window here:", e)
    sys.exit(0)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import poe2_roller as m

root.geometry("500x400+0+0")
fits = []
sf = m.ScrollFrame(root)
old = sf._fit
sf.canvas.bind("<Configure>", lambda e: fits.append(1), add="+")
page = tk.Frame(sf.inner)
page.pack(fill="both", expand=True)


def show(ms=250):
    """Lets the window settle and gives (window height, content height, scroll bar, scroll height)."""
    root.after(ms, root.quit)
    root.mainloop()
    return (sf.canvas.winfo_height(), sf.inner.winfo_reqheight(), sf._bar_on,
            int(str(sf.canvas.cget("scrollregion")).split()[3]))


# 2026-12-22: Settings and the Waystone roller were cut off at the bottom, without a scroll bar, until the window was
# resized: a card gets its real height only after it is on the screen, and nobody told the page.
card = m.RoundCard(page)
card.pack(fill="x")
tall = tk.Frame(card.inner, height=700, width=100)
tall.pack()
sf.pack(fill="both", expand=True)
high, content, bar, region = show()
print("a card of 700 in a window of", high, "-> content", content, "bar", bar, "scrolls", region)
assert content > 700 and bar and region == content, (high, content, bar, region)

tall.configure(height=1500)                       # more stats chosen, a longer result...
high, content, bar, region = show()
assert content > 1500 and bar and region == content, (high, content, bar, region)
sf.canvas.yview_moveto(1)
assert sf.canvas.yview()[1] == 1.0

tall.configure(height=100)                        # and back: no scroll bar, and the page starts at the top
high, content, bar, region = show()
assert content < high and not bar and region == high and sf.canvas.yview() == (0.0, 1.0), (high, content, bar, region)
tall.configure(height=high + 60)                  # it fitted when the page was shown, and doesn't any more
high, content, bar, region = show()
assert content > high and bar and region == content, (high, content, bar, region)

sf.pack_forget()                                  # it also grows while another page is open
tall.configure(height=900)
show()
sf.pack(fill="both", expand=True)
high, content, bar, region = show()
assert content > 900 and bar and region == content, (high, content, bar, region)

# a page that fits still fills the window: its lists and logs take what is left
tall.configure(height=50)
rest = tk.Frame(page)
rest.pack(fill="both", expand=True)
high, content, bar, region = show()
assert not bar and sf.inner.winfo_height() == high and rest.winfo_height() > high - 120, (high, rest.winfo_height())
root.geometry("500x650+0+0")
high, content, bar, region = show()
assert sf.inner.winfo_height() == high == sf.winfo_height() and not bar, (high, sf.inner.winfo_height())
n = len(fits)
show(400)
assert len(fits) == n, "the page keeps resizing itself"
root.destroy()
print("scrolling ok")
