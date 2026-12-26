# A game that hangs for a moment answers late, and the text of one cell must never be taken for another one's (25 Dec 2026: a finished waystone was rolled over).
# The stand-in game answers a copy with the item that was under the mouse when the keys went down, some ms later; an empty cell answers nothing.
# How late: steady(ms) every answer. hang(at, ms) at that moment the game hangs, and then everything that was asked meanwhile comes at once, in order.
# one(n, ms) only the n-th answer, and rest(share) a few of all, by chance: a real game answers one after the other, but orbs must be safe even then.
# Run: python tests/smoke_late.py
import collections, os, random, re
HERE = os.path.dirname(os.path.abspath(__file__))
_waits = open(os.path.join(HERE, "smoke_waits.py"), encoding="utf-8").read()
__file__ = os.path.join(HERE, "smoke_waits.py")
exec(_waits[:_waits.index("# ---- Chaos spam: the game misses one click")])          # the stubs, the app as `a`, Game, Stone, run()
import poe2_bench as BN

steady = lambda ms: lambda n, now: now + ms
one = lambda nth, ms: lambda n, now: now + (ms if n == nth else 20)
def hang(*when):
    """when: (at, ms) pairs."""
    def back(n, now):
        for at, ms in when:
            if at <= now < at + ms:
                return at + ms + 16                                         # everything waiting comes together: tick() keeps the order
        return now + 20
    return back
def rest(share, seed, low=300, high=1500):
    rnd = random.Random(seed)
    return lambda n, now: now + (rnd.uniform(low, high) if rnd.random() < share else rnd.choice((15, 30, 45)))

class Late(Game):
    """Cells side by side with things of their own. item: {(x, y): Stone, text or None}. late: see above. taken: another program has Ctrl+Alt+C."""
    def __init__(s, cells, late=steady(20), taken=False):
        super().__init__(Stone()); s.cells, s.when, s.taken, s.copies, s.due, s.asked, s.changes = dict(cells), late, taken, 0, [], [], 0
    def here(s): s.item = s.cells.get(s.at, s.item)
    def tick(s, ms):
        end = s.ms + ms
        while s.due and s.due[0][0] <= end:
            s.ms = max(s.ms, s.due[0][0]); clip["t"] = s.due.pop(0)[2]; s.changes += 2        # emptied and filled
        super().tick(end - s.ms)
    def click(s, b):
        s.here()
        if s.at in s.cells and s.item is None:
            s.lefts += b == "left"; s.wrong = True                          # an orb clicked on an empty cell
            return
        super().click(b)
    def down(s, k):
        if k != "c":
            s.here(); super().down(k); return
        s.keys.add(k); s.asked.append(s.at); s.c_down = s.ms
        if s.taken and "alt" in s.keys:
            return
        s.copies += 1; it = s.cells.get(s.at)
        if it is not None:
            s.due.append((s.when(s.copies, s.ms), s.copies, it if isinstance(it, str) else it.text())); s.due.sort()
        elif s.at in s.stacks and s.stacks[s.at][1]:
            s.due.append((s.when(s.copies, s.ms), s.copies, "Item Class: Stackable Currency\nRarity: Currency\n%s\n--------\nStack Size: %d/20\n" % tuple(s.stacks[s.at]))); s.due.sort()

a._clock = lambda: GAME.ms
m.clip_changes = lambda: GAME.changes if COUNTS else 0                      # Windows counts how often the clipboard changes
COUNTS = True
XY = lambda n: [(300 + 70 * i, 400) for i in range(n)]
ring = lambda i: f"Item Class: Rings\nRarity: Rare\nLoop {i}\nTopaz Ring\n--------\nItem Level: {60 + i % 25}\n--------\n+{10 + i} to maximum Life\n"
back = {ring(i).strip(): i for i in range(400)}
SLOW = ([("at once", steady(20))] + [(f"all {ms} ms late", steady(ms)) for ms in (150, 280, 320, 450, 640, 700, 960, 1080, 1300, 1700)]
        + [(f"hangs at {at} for {ms} ms", hang((at, ms))) for at in range(0, 2400, 170) for ms in (350, 700, 1100, 1800)])
ALONE = [(f"answer {n} alone {ms} ms late", one(n, ms)) for n in range(1, 7) for ms in (320, 440, 640, 800, 1000, 1200, 1700)]

# ---- the lists: every item in its own cell, none twice, none missing ----
def start(cells, late, taken=False):
    global GAME
    GAME = Late(cells, late, taken); clip["t"] = ""
    a.__dict__.pop("_plain_copy", None); a.stop_event.clear(); a.pause_event.clear(); a.q.queue.clear()
def heard(kind): return [x for x in list(a.q.queue) if x[0] == kind]
def scan(row, late=steady(20), taken=False):
    """What the stash scanner lists, {column: item}, and its last line."""
    start(dict(zip(XY(len(row)), (None if i is None else ring(i) for i in row))), late, taken)
    a._sc_run(dict(a._waits(), dry_run=False, **a._sc_rules()), [(0, i, x, y) for i, (x, y) in enumerate(XY(len(row)))])
    got = [(x[1]["c"], int(re.search(r"Loop (\d+)", str(x[1]))[1])) for x in heard("sc_row")]
    return got, heard("sc_done")[-1][3]
ROWS = ((1, 2, None, 4, 5, None, None, 8), (None, None, 3, 4, None, 6, 7, 8), (1, 2, 3, 4, 5, 6, 7, None), (1, None, 1, None, None, 6, None, None))
for taken in (False, True):
    for row in ROWS:
        for name, late in SLOW:
            got, end = scan(row, late, taken)
            check(sorted(got) == [(i, n) for i, n in enumerate(row) if n is not None], ("the scanner's list", row, name, "keys taken" if taken else "", got))
            check(f"{len(got)} item(s) in {len(row)} cell(s)" in end, ("and its last line", row, name, end))

# the inventory at the bench, with three of the same beside each other
def bench(row, late):
    cells = {(0, i): p for i, p in enumerate(XY(len(row)))}
    start({p: None if i is None else ring(i) for i, p in zip(row, cells.values())}, late)
    a._bn_read_run(dict(a._waits(), cells=cells, marked=list(cells)))
    return [(t.cell[1], back[t.text.strip()]) for t in heard("bn_list")[-1][1]]
for row in ROWS + ((1, 1, 1, 2, 2, None, 3, 3), (None, 1, 1, 1, None, 2, 1, 1)):
    for name, late in SLOW:
        got = bench(row, late)
        check(got == [(i, n) for i, n in enumerate(row) if n is not None], ("the bench's list, in the order of the cells", row, name, got))

# ---- the runs that use orbs: nothing finished is rolled over, no click on an empty cell, and what is there gets done ----
a.vars["stash_x1"].set(300); a.vars["stash_y1"].set(400); a.vars["stash_x2"].set(1070); a.vars["stash_y2"].set(1170)
a.vars["wr_mode"].set("stash"); a.vars["wr_on_hit"].set("Continue")
def roll(have, late):
    """The Waystone roller over cells with finished (3), unfinished (0) waystones and empty ones (None)."""
    a.wr_cells["stash"] = {(0, i) for i in range(len(have))}
    spots = [(x, y) for _r, _c, x, y in a._wr_cells_xy()]; stones = [None if n is None else Stone() for n in have]
    for one_, n in zip(stones, have):
        if one_: one_.n = n
    start(dict(zip(spots, stones)), late); GAME.stacks[CHAOS][1] = 20; GAME.wrong = False
    a._wr_launch(); done = heard("wr_done")[-1]
    return [None if s is None else s.n for s in stones], done[1], done[3]
TABS = ((3, 0, 3, 3), (0, 3, 0, 3, 0, 3), (3, 0, None, 0, 3), (0, 0, 3, None, 3, 0), (None, 3, None, 0, None, 3))
for have in TABS:
    for name, late in SLOW + ALONE:
        left, label, text = roll(have, late)
        check(all(n == 3 for n, was in zip(left, have) if was == 3) and not GAME.wrong and not GAME.lifted, ("a finished waystone is never rolled over", have, name, left, label, text))
        check("alone" in name or label == "DONE" and left == [None if n is None else 3 for n in have], ("and all of them get done", have, name, left, label, text))
for seed in range(60):                                                      # by chance: 4 in 100 answers late, a longer tab
    rnd = random.Random(seed); have = tuple(rnd.choice((None, 0, 3, 3)) for _ in range(11))
    left, label, text = roll(have, rest(0.04, seed))
    check(all(n == 3 for n, was in zip(left, have) if was == 3) and not GAME.wrong, ("by chance", seed, have, left, label, text))

# longer rows by chance, the game's usual time to answer by chance, and some hangs: nothing in a wrong cell, and hardly anything missing
def jitter(base, hangs, rnd):
    last = [0]
    def back(n, now):
        t = now + base * rnd.uniform(.5, 1.6)
        for at, ms in hangs: t = at + ms + rnd.uniform(1, 30) if at <= now < at + ms or at <= t < at + ms else t
        last[0] = max(t, last[0] + rnd.choice((0, 0, 16))); return last[0]   # one after the other: at once, or a picture later
    return back
for COUNTS, most in ((False, .03), (True, .005)):                           # Windows' count of the clipboard's changes only helps to miss less
    there = missing = 0
    for seed in range(150):
        rnd = random.Random(seed); few = rnd.choice((.15, .4, .7)); row = [None if rnd.random() < few else n for n in rnd.sample(range(300), 20)]
        got = dict(scan(row, jitter(rnd.choice((20, 40, 80, 150)), [(rnd.randrange(8000), rnd.randrange(250, 1900)) for _ in range(rnd.randrange(3))], rnd))[0])
        check(all(row[i] == n for i, n in got.items()), ("nothing in a wrong cell", seed, COUNTS, row, got)); n = sum(n is not None for n in row); there += n; missing += n - len(got)
    check(missing <= most * there, ("hardly anything missing", COUNTS, missing, there)); print("missing after a hang:", missing, "of", there, "with" if COUNTS else "without", "the count")

# ---- a game that answers at once: as quick as before ----
quick = lambda row: (scan(row), len(GAME.asked), GAME.ms)[1:]
n, ms = quick((1, 2, 3, 4, 5, 6, 7, 8)); check(n == 8 and ms < 8 * 330, ("a full tab: one copy for each cell", n, ms))
n, ms = quick((1, None, None, None, None, None, None, None)); check(n == 8 and ms < 330 + 7 * 480 + 2000, ("empty cells: one look each", n, ms))
n, ms = quick((1, None, 3, 4, 5, None, 7, 8)); check(n == 10, ("the item after an empty cell is looked at twice, the ones after that once", n, ms))
print(ok, "checks passed")
