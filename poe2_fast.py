"""Fast mode of Chaos spam: the game's own stash search says whether an orb hit (measured in the game, 1.0.1, 24 Dec 2026).

With a search in the stash's box, an item that matches has a thin gold line around its cell and its own colors; one that doesn't has neither. The
line goes on and off together with the item's new text, about 0.1 s after the click. So the app types a search for the wanted stats once, then uses orb
after orb and only looks at the screen; it copies the item when the line lights up. No GUI and no clicks in here: pictures in, answers out.

What a run needs, and how it is found on any screen:
- the line: one picture with a search that only this item matches (its name), one with a search that nothing matches. What changed is the line (frame_around).
- the item's box: one picture with the mouse on the item, one without. It vanishes for one frame when a new roll comes, and its text is another one.
Other things change on the screen, too: a name in Discord's overlay, the app's own window. A few points alone are no new roll (Watch.next_roll).
Pictures are bytes, 4 a point: blue, green, red, nothing. Everything that isn't sure is "", and the run then reads the item the slow way."""
import itertools
import math
import re

BOX = 250                     # letters the game's search box holds
NOTHING = "zzqzz"             # a search that no item matches
EVERY = 25                    # after so many orbs the item is read once, to see that the light still tells the truth
GAP = 4                       # points: something small can lie over the line
ALT = .3                      # seconds: so long the item's box can still show what Alt shows after a copy
DOUBT = .3                    # seconds: a small change that stays alone that long isn't on its way to a new roll
_BRIGHT = bytes(1 if i > 110 else 0 for i in range(256))
_HIGH, _LOW = bytes(1 if i >= 150 else 0 for i in range(256)), bytes(1 if i <= 100 else 0 for i in range(256))


# ---------------------------------------------------------------- the speed the player picked
NO_LIMIT = 7                  # the slider's last place. Before it: that many orbs a second at most
ORB, READ = .13, .5           # seconds: an orb as fast as the game answers (measured), reading the item (about)


def gap(speed):
    """Seconds from one orb to the next, at least."""
    return 0 if speed >= NO_LIMIT else 1 / max(1, speed)


def speed_words(speed):
    return "No limit" if speed >= NO_LIMIT else "1 orb a second" if speed <= 1 else f"{speed} orbs a second"


def how_long(orbs, speed):
    """What all the player's orbs take: an estimate, for a game that answers quickly."""
    t = orbs * max(gap(speed), ORB) + orbs // EVERY * READ
    half = round(t / 1800) / 2
    return f"{orbs:,} orb{'' if orbs == 1 else 's'} in " + (
        "a few seconds" if t < 8 else f"about {round(t / 10) * 10} seconds" if t < 90 else f"about {t / 60:.0f} minutes" if t < 3600 else
        f"about {half:g} hour{'' if half == 1 else 's'}" if half < 10 else f"about {t / 3600:.0f} hours")


# ---------------------------------------------------------------- the search
def _word(name):
    return re.escape(name.lower()).replace("\\ ", " ").replace("\\'", "'").replace("\\-", "-")


def stat_search(names, have, need):
    """(search text, why not). names: the mod names that count, a set for each wanted stat. have: the stats (their places) on the item now. need: how
    many it takes. The search is true for every item that is done, and for some that aren't: those are read and go on. It goes by the mods' names in
    the { Prefix Modifier "Virile" (Tier: 1) } lines, as poe2_voice.light_text does."""
    if not all(names) or not names:
        return "", "one of your stats has no name of its own to search for"
    part = lambda sets: '"r .(' + "|".join(dict.fromkeys(_word(n) for s in sets for n in sorted(s))) + ').'  + '"'
    if need >= len(names) > 1:
        text = " ".join(part([s]) for s in names)
    else:                                              # it can't be done without one that isn't on it yet
        text = part([s for i, s in enumerate(names) if need < 2 or i not in have])
    return (text, "") if len(text) <= BOX else ("", "your stats don't fit in the game's search box")


def by_name(lines):
    """Searches that light up the item with these lines of name, the best one first: the whole first line, then its longest word. The items beside it have other names;
    one of its mods can be on them as well."""
    lines = [re.sub(r"<<[^<>]*>>", "", ln).strip() for ln in lines]                # some languages have marks like <<set:MS>> in a copied name
    words = re.findall(r"[^\W\d_]{4,}", " ".join(lines))
    return [f'"{w}"' for w in dict.fromkeys((re.sub(r"[^\w '-]", ".", lines[0])[:200] if lines else "", max(words, key=len, default=""))) if w]


def own_search(item_text, plain=False):
    """A search that this item matches now: the name of a mod it has. plain: works in any game language."""
    m = re.search(r'^\{[^"\n]*"([^"\n]+)"', item_text or "", re.M)
    if not m:
        return ""
    return f'"{_word(m.group(1))}"' if plain else f'"r .({_word(m.group(1))})."'


# ---------------------------------------------------------------- the line
def _marks(lit, grey):
    """1 for each point that is bright with the light on and dark without."""
    both = int.from_bytes(lit[2::4].translate(_HIGH), "little") & int.from_bytes(grey[2::4].translate(_LOW), "little")
    return both.to_bytes(len(lit) // 4, "little")


def frame_around(lit, grey, w, h, cx, cy, least=20):
    """[left, top, right, bottom] of the smallest closed line around a spot that is there in one picture and not in the other, or None. In a full tab the lines of the
    other items are right beside it: taken for one with them, a hit didn't show (found 25 Dec 2026). One side can be missing: PoE1 draws none on the left in a tab's first column."""
    d = _marks(lit, grey)
    got = _closed(d, w, h, cx, cy, least)
    for _turn in range(4 if not got else 0):
        got = got or _open_left(d, w, h, cx, cy, least)
        # a quarter turn to the right: four of them, and every side was the left one once
        d, w, h, cx, cy = b"".join(d[(h - 1) * w + x::-w] for x in range(w)), h, w, h - 1 - cy, cx
        got = got and (w - 1 - got[3], got[0], w - 1 - got[1], got[2])
    return got


def _near(line, places, at, least):
    """The rows (columns) with enough points beside the spot, the nearest first."""
    a, b = max(0, at - 2 * least), at + 2 * least
    return {i: line(i) for i in places if sum(line(i)[a:b]) >= least}


def _side(c, a, b, whole=.7):
    """Is this stretch one side of it? Something small can lie over the line, a corner too, but it goes all the way."""
    return sum(c[a:b + 1]) >= whole * (b + 1 - a) and any(c[a + 1:a + 2 * GAP]) and any(c[max(0, b - 2 * GAP + 1):b])


def _closed(d, w, h, cx, cy, least):
    row, col = (lambda y: d[y * w:(y + 1) * w]), (lambda x: d[x::w])
    up, down = _near(row, range(cy - 1, -1, -1), cx, least), _near(row, range(cy + 1, h), cx, least)
    left, right = _near(col, range(cx - 1, -1, -1), cy, least), _near(col, range(cx + 1, w), cy, least)
    size, best = math.inf, None
    for x1, x2 in sorted(itertools.product(left, right), key=lambda p: p[1] - p[0]):
        if x2 - x1 < least:
            continue
        if (x2 - x1) * least >= size:
            break
        tops, bottoms = ([y for y, r in rows.items() if _side(r, x1, x2)][:3] for rows in (up, down))
        for y1, y2 in itertools.product(tops, bottoms):
            if y2 - y1 < least or (x2 - x1) * (y2 - y1) >= size or not _side(left[x1], y1, y2) or not _side(right[x2], y1, y2):
                continue
            all_ = up[y1][x1:x2 + 1] + down[y2][x1:x2 + 1] + left[x1][y1:y2 + 1] + right[x2][y1:y2 + 1]
            if sum(all_) >= .85 * len(all_):
                size, best = (x2 - x1) * (y2 - y1), (x1, y1, x2, y2)
    return best


def _open_left(d, w, h, cx, cy, least):
    """The same without a side on the left: the other three are there, and the two beside the gap end at the same place."""
    row, col = (lambda y: d[y * w:(y + 1) * w]), (lambda x: d[x::w])
    up, down = _near(row, range(cy - 1, -1, -1), cx, least), _near(row, range(cy + 1, h), cx, least)
    for x2, side in _near(col, range(cx + 1, w), cy, least).items():
        for y1, y2 in sorted(itertools.product(up, down), key=lambda p: p[1] - p[0]):
            if y2 - y1 < least or not _side(side, y1, y2, .9):
                continue
            for x1 in sorted({_end(r, x2) for r in (up[y1], down[y2])}):         # letters can lie over the end of one of them
                if x1 < cx and x2 - x1 >= least and _side(up[y1], x1, x2) and _side(down[y2], x1, x2):
                    return x1, y1, x2, y2
    return None


def _end(line, x2):
    """How far a line goes to the left from x2, with something small over it here and there."""
    end, n = x2, 0
    for x in range(x2, -1, -1):
        n += line[x]
        if line[x] and n >= .7 * (x2 + 1 - x):
            end = x
    return end


def edge(box, w, step=3):
    """Where the points of a frame are in a picture w wide."""
    x1, y1, x2, y2 = box
    return [(y * w + x) * 4 for x in range(x1, x2 + 1, step) for y in (y1, y2)] + [(y * w + x) * 4 for y in range(y1, y2 + 1, step) for x in (x1, x2)]


class Line:
    """The points of the line and how red each is with the light: 224 of 255 on the owner's screen, and never under 200. Without it a point is at 15,
    after an orb up to 100 (a golden glow lies over the item for 0.4 s), and while an orb is in hand it goes up and down between 83 and 153: the game
    shows that way what the orb can be used on. So the limit is close to the light, not in the middle."""

    def __init__(self, spots, lit, grey):
        self.spots = [(s + 2, .86 * lit[s + 2], .78 * lit[s + 2]) for s in spots if lit[s + 2] - grey[s + 2] >= 50]

    def read(self, raw):
        """"lit", "grey", or "" when it isn't clear."""
        n = len(self.spots)
        if n < 24:
            return ""
        on = sum(1 for s, up, _low in self.spots if raw[s] >= up)
        off = sum(1 for s, _up, low in self.spots if raw[s] < low)
        return "lit" if on >= .85 * n and off <= .1 * n else "grey" if off >= .85 * n and on <= .1 * n else ""


# ---------------------------------------------------------------- the item's box
ROWS = 2                      # every second row of the box is enough to see a changed letter, and takes half the time


def ink(raw, box, part):
    """The bright points (the letters) in a part of a picture, as one big number. box, part: see cut."""
    w, l, t, n = (box[2] - box[0]) * 4, (part[0] - box[0]) * 4 + 1, part[1] - box[1], (part[2] - part[0]) * 4
    return int.from_bytes(b"".join(raw[(t + y) * w + l:(t + y) * w + l + n - 1:4] for y in range(0, part[3] - part[1], ROWS)).translate(_BRIGHT), "little")


_bits = getattr(int, "bit_count", None) or (lambda n: bin(n).count("1"))


def quiet_window(off, looks, w, h, cell, wide, high, tile=(32, 16), keep_out=()):
    """(window, mask) or None. off: a picture without the item's box; looks: some with it. The window is the part, at most wide x high, right of, over,
    left of or under the item's cell where most of the box is; its mask leaves out what moves by itself (torches, the character) and the parts in
    keep_out (the app's own window, which counts the orbs)."""
    flat = lambda raw: raw[1::4].translate(_BRIGHT)
    first, base = flat(looks[0]), flat(off)
    n = len(first)
    xor = lambda a, b: (int.from_bytes(a, "little") ^ int.from_bytes(b, "little"))
    box, moves = xor(first, base).to_bytes(n, "little"), 0
    for r in looks[1:]:
        moves |= xor(first, flat(r))
    moves, tw, th = moves.to_bytes(n, "little"), *tile

    def taken(x, y):
        """Does this tile touch the item's own cell, or a part to keep out of?"""
        return any(x < b[2] + 2 and x + tw > b[0] - 2 and y < b[3] + 2 and y + th > b[1] - 2 for b in (cell, *keep_out))
    good = []
    for ty in range(h // th):
        rows = [(ty * th + i) * w for i in range(th)]
        if not any(box[rows[0]:rows[-1] + w]):
            continue
        for tx in range(w // tw):
            at = [r + tx * tw for r in rows]
            if sum(box[a:a + tw].count(1) for a in at) >= 6 and not any(moves[a:a + tw].count(1) for a in at) and not taken(tx * tw, ty * th):
                good.append((tx * tw, ty * th))
    x1, y1, x2, y2 = cell
    cx = (x1 + x2) // 2
    best = None
    for l, t in ((x2 + 1, 0), (cx - wide // 2, y1 - high), (x1 - wide, 0), (cx - wide // 2, y2 + 1)):
        win = (max(0, l), max(0, t), min(w, l + wide), min(h, t + high))
        inside = [(x, y) for x, y in good if win[0] <= x and x + tw <= win[2] and win[1] <= y and y + th <= win[3]]
        if len(inside) >= 12 and (best is None or len(inside) > len(best)):
            best = inside
    if not best:
        return None
    win = (min(x for x, _y in best), min(y for _x, y in best), max(x for x, _y in best) + tw, max(y for _x, y in best) + th)
    # a new roll can bring longer lines: everything quiet inside the window counts, not only where letters are now
    ww, wh = win[2] - win[0], win[3] - win[1]
    mask = bytearray(b"\1" * (ww * wh))
    for ty in range(0, wh, th):
        for tx in range(0, ww, tw):
            X, Y = win[0] + tx, win[1] + ty
            if taken(X, Y) or any(moves[(Y + i) * w + X:(Y + i) * w + X + tw].count(1) for i in range(th)):
                for i in range(th):
                    mask[(ty + i) * ww + tx:(ty + i) * ww + tx + tw] = b"\0" * tw
    return win, int.from_bytes(b"".join(mask[y * ww:(y + 1) * ww] for y in range(0, wh, ROWS)), "little")


def cut(raw, box, part):
    """A part of a picture. box: where the picture is on the screen, part: the same for the part."""
    w, l, t, n = (box[2] - box[0]) * 4, (part[0] - box[0]) * 4, part[1] - box[1], (part[2] - part[0]) * 4
    return b"".join(raw[(t + y) * w + l:(t + y) * w + l + n] for y in range(part[3] - part[1]))


# ---------------------------------------------------------------- one run
class Watch:
    """What one run knows. grab([left, top, right, bottom]) -> picture of that part of the screen, or None."""

    def __init__(self, grab, search):
        self.grab, self.search = grab, search
        self.line = self.cell = self.window = self.why = self.known = None         # known: what the box shows with the roll that is on the item, if that was seen
        self.strikes = self.seen = 0              # times that nothing new showed after a click; good orbs since the last of them
        self.blinks, self.took = 0, []            # rolls in a row at which the item's box was seen to vanish for a moment; how long the last ones took

    def picture(self, box):
        raw = self.grab(box)
        if not raw or len(raw) != (box[2] - box[0]) * (box[3] - box[1]) * 4:
            raise LookupError("the screen can't be read")
        return raw

    def around(self, x, y, rect):
        """The part of the screen in which the cell of an item at x, y can be: a cell is at most 4 squares high."""
        r = max(120, int(.34 * (rect[3] - rect[1])))
        return (max(rect[0], x - r), max(rect[1], y - r), min(rect[2], x + r), min(rect[3], y + r))

    def learn_line(self, box, lit, grey, x, y):
        """False when no line lit up around the item."""
        w, h = box[2] - box[0], box[3] - box[1]
        got = frame_around(lit, grey, w, h, x - box[0], y - box[1])
        if not got:
            return False
        self.cell = (got[0] + box[0], got[1] + box[1], got[2] + box[0], got[3] + box[1])
        c = self.cell_box = (self.cell[0], self.cell[1], self.cell[2] + 1, self.cell[3] + 1)
        a, b = cut(lit, box, c), cut(grey, box, c)
        self.line = Line(edge((0, 0, c[2] - c[0] - 1, c[3] - c[1] - 1), c[2] - c[0]), a, b)
        return self.line.read(a) == "lit" and self.line.read(b) == "grey"

    def light(self):
        return self.line.read(self.picture(self.cell_box))

    def wide(self, rect):
        """The part of the game's window in which the item's box can be."""
        H = rect[3] - rect[1]
        return (max(rect[0], int(self.cell[0] - .9 * H)), rect[1], min(rect[2], int(self.cell[2] + .9 * H)), rect[3])

    def learn_box(self, box, off, looks, keep_out=()):
        """False when the item's box can't be told from the rest. keep_out: parts of the screen that change by themselves."""
        H, here = box[3] - box[1], lambda b: (b[0] - box[0], b[1] - box[1], b[2] - box[0], b[3] - box[1])
        got = quiet_window(off, looks, box[2] - box[0], H, here(self.cell), int(.76 * H), int(.76 * H), keep_out=[here(b) for b in keep_out])
        if not got:
            return False
        win, self.mask = got
        self.window = (win[0] + box[0], win[1] + box[1], win[2] + box[0], win[3] + box[1])
        c, v = self.cell_box, self.window
        self.both = (min(c[0], v[0]), min(c[1], v[1]), max(c[2], v[2]), max(c[3], v[3]))
        self.bare = ink(off, box, self.window) & self.mask
        self.how_much(ink(looks[0], box, self.window) & self.mask)
        return True

    def how_much(self, text):
        """How many points of the text may differ between two looks at the same roll, and how many do at least when another mod is there. Real Chaos Orbs changed 21% of a
        part of the box, and once only a number: 1% (tests/fast_text.z). A name that lights up in Discord's overlay is less than 1% (PoE1, 25 Dec 2026)."""
        self.full = max(1, _bits(self.bare ^ text))
        self.still, self.other = max(8, self.full // 400), max(16, self.full // 25)

    def look(self):
        """(the item's text as a picture, the light). One look takes one refresh of the screen, 16.7 ms."""
        raw = self.picture(self.both)
        return ink(raw, self.both, self.window) & self.mask, self.line.read(cut(raw, self.both, self.cell_box))

    def there(self, text):
        """Is the item's box on the screen?"""
        return _bits(self.bare ^ text) > .3 * self.full

    def is_other(self, before, text):
        """Is this clearly the text of another roll?"""
        return _bits(before ^ text) > self.other

    def steady(self, tries=36):
        """look(), as soon as three in a row show the same. Right after a copy the item's box can still show what Alt shows: when it is known what the box showed before that,
        and nothing happened to the item since, it has to be back to it (or as many looks as that takes at most have passed)."""
        known, self.known = self.known, None
        last, same = self.look(), 0
        for _ in range(tries):
            now = self.look()
            same = same + 1 if now[1] == last[1] and _bits(now[0] ^ last[0]) <= self.still else 0
            last = now
            if same >= 2 and (known is None or not self.is_other(known, now[0])):
                break
        return last

    def next_roll(self, before, clock, limit, alive):
        """Waits for the roll after a click. (text, light), or None when none is there for sure after `limit` seconds: the game missed the click, the server is slow, or the
        same roll came again. A new roll: the item's box vanished for a moment and its text is another one, then two looks in a row are the same and the light is clear. A screen
        doesn't show every frame, so without that moment a text counts that is clearly another one. But a name in Discord's overlay, or a message that pops up, changes the picture,
        too: with the real roll still on its way the next orb landed on that one, also on a hit (seen in PoE1, 25 Dec 2026). So the less it is like a roll, the longer it waits:
        until a roll had the time to come, or for good. When a little change stays alone, None: the run asks the stack."""
        start, last, gone, odd = clock(), None, False, None
        while True:
            alive()
            text, light = self.look()
            here, moved, now = self.there(text), _bits(before ^ text), clock()
            gone = gone or not here
            calm = here and bool(light) and last is not None and _bits(last ^ text) <= self.still
            late, always = now - start - max(self.took, default=.2), self.blinks >= 5              # always: here the box was seen to vanish at each of the last rolls
            if calm and (gone and moved > self.still or moved > 4 * self.other and late > (.25 if always else -9) or moved > self.other and late > .05 and not always):
                self.blinks = self.blinks + 1 if gone else 0
                self.took = (self.took + [now - start] * (gone or late < .05))[-8:]
                return text, light
            odd = (odd or now) if calm and (gone or moved > self.still) else None
            if now > start + limit or odd and now - odd > DOUBT:
                return None
            last = text if here else None


# ---------------------------------------------------------------- the screen (Windows)
def screen():
    """grab(box) for Watch, or None where the screen can't be read. It keeps its picture of each size: a look costs a refresh, not more."""
    try:
        import ctypes
        P, N, U = ctypes.c_void_p, ctypes.c_int, ctypes.c_uint
        u, g = ctypes.WinDLL("user32"), ctypes.WinDLL("gdi32")
        for f, res, args in ((u.GetDC, P, [P]), (g.CreateCompatibleDC, P, [P]), (g.SelectObject, P, [P, P]), (g.GdiFlush, N, []),
                             (g.CreateDIBSection, P, [P, P, U, P, P, U]), (g.DeleteObject, N, [P]), (g.DeleteDC, N, [P]), (u.ReleaseDC, N, [P, P]),
                             (g.BitBlt, N, [P, N, N, N, N, P, N, N, U])):
            f.restype, f.argtypes = res, args
    except Exception:
        return None
    kept = {}

    def grab(box):
        w, h = box[2] - box[0], box[3] - box[1]
        if (w, h) not in kept:
            if len(kept) >= 4:
                close()
            dc = u.GetDC(None)
            mem, at = g.CreateCompatibleDC(dc), P()
            head = (ctypes.c_uint32 * 10)(40, w, (-h) & 0xFFFFFFFF, 1 | 32 << 16, 0, 0, 0, 0, 0, 0)
            bmp = g.CreateDIBSection(mem, head, 0, ctypes.byref(at), None, 0)
            if not bmp:
                return None
            kept[(w, h)] = dc, mem, bmp, at, g.SelectObject(mem, bmp)
        dc, mem, _bmp, at, _old = kept[(w, h)]
        if not g.BitBlt(mem, 0, 0, w, h, dc, box[0], box[1], 0x00CC0020):
            return None
        g.GdiFlush()
        return ctypes.string_at(at, w * h * 4)

    def close():
        for dc, mem, bmp, _at, old in kept.values():
            g.SelectObject(mem, old)
            g.DeleteObject(bmp)
            g.DeleteDC(mem)
            u.ReleaseDC(None, dc)
        kept.clear()
    grab.close = close
    return grab
