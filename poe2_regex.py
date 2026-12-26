"""A player's own search text ("regex"), read the way the game's search box reads it. No GUI.

What the search box does, and how we know:
- It reads the same text the app copies, roll ranges and mod header lines included. PoE2 0.5.0 patch notes
  (2026-05-29): "Copying an item's text now always copies the advanced description format." and "Searching by an
  item's text will now match the advanced description format." Players saw it in the game: poe2.re bug reports #185 and
  #189 (digits of the range matched) and #201 (fi.+res matched "{ Implicit Modifier - Elemental, Cold, Resistance }").
- Parts are split at spaces outside quotes and all of them must match. | is either/or. A ! at the start of a part keeps
  out items that have it. Capitals don't matter. Each line is matched on its own, so ^ and $ are the ends of a line
  (PoE wiki "Guide:Regex", poe.re #539). A space at the start of a quoted part is dropped (poe.re #559).
- Tried in the stash search box (1.0.0c, 22 Dec 2026; docs/crafting_mechanics.md, "The stash search box"): a line counts
  in both forms, "+18(16-20)% to Fire Resistance" and "+18% to Fire Resistance"; the item's own lines ("Energy Shield: 62",
  "Requires: Level 40, 58 Int") are searched too; "(augmented)" isn't there; "ilvl: 80" and "tier: 2" as a whole part are
  shortcuts, not text.
- Not confirmed: whether stats added up over two mods are searched as well. They count here, so an item the game might
  light up is never rolled over.
"""
import functools
import itertools
import re
import warnings

import poe2_affixes as AX

try:
    from re import _parser                # Python 3.11 and later
except ImportError:
    import sre_parse as _parser

MAX_LEN = 1500


class SearchError(ValueError):
    """The search text can't be used; str() is the reason in plain words."""


# ---------------------------------------------------------------------------------------------------------------
# reading the search text
# ---------------------------------------------------------------------------------------------------------------
_QUOTES = {ord(c): '"' for c in "“”„‟″«»"}
_QUOTES.update({0xA0: " ", 0x200B: None, 0xFEFF: None})


def clean(text):
    """Pasted search text on one line, with straight quotes and without Discord's code marks."""
    t = (text or "").translate(_QUOTES).strip()
    t = re.sub(r"^```(?:\w*\r?\n)?|```$", "", t).strip().strip("`").strip()
    return re.sub(r"\s*[\r\n]+\s*", " ", t)


def _split(text):
    """The parts of a search: split at spaces outside quotes, quote marks removed."""
    out, cur, quoted, started = [], "", False, False
    for ch in text:
        if ch == '"':
            quoted, started = not quoted, True
        elif ch.isspace() and not quoted:
            if started or cur:
                out.append(cur)
            cur, started = "", False
        elif ch == " " and cur in ("", "!"):
            pass                                   # the game drops a space at the start of a quoted part
        else:
            cur += ch
    if quoted:
        raise SearchError('A closing " is missing.')
    if started or cur:
        out.append(cur)
    return out


def _signs(body):
    """(place, sign) of every ( ) and | in a regex that isn't escaped or inside [ ]."""
    i, cls = 0, -1
    while i < len(body):
        c = body[i]
        if c == "\\":
            i += 1
        elif cls >= 0:
            if c == "]" and i > cls + 1 and body[cls + 1:i] != "^":
                cls = -1
        elif c == "[":
            cls = i
        elif c in "()|":
            yield i, c
        i += 1


def _alternatives(body):
    """Splits at the | that aren't inside ( ) or [ ]."""
    out, depth, last = [], 0, 0
    for i, c in _signs(body):
        if c == "|" and depth == 0:
            out.append(body[last:i])
            last = i + 1
        else:
            depth += {"(": 1, ")": -1}.get(c, 0)
    return out + [body[last:]]


def _narrowed(body):
    """An either/or in ( ), one side at a time: 'all (proj|zzz)' gives ('proj', 'all (?:proj)') and
    ('zzz', 'all (?:zzz)')."""
    depth, start, bars = 0, 0, []
    for i, c in _signs(body):
        if c == "(":
            if not depth:
                start, bars = i, []
            depth += 1
        elif c == ")":
            depth -= 1
            if not depth and bars and not re.match(r"\(\?[^:]", body[start:]):
                first = start + (3 if body.startswith("(?:", start) else 1)
                for x, y in zip([first] + [k + 1 for k in bars], bars + [i]):
                    yield body[x:y], f"{body[:start]}(?:{body[x:y]}){body[i + 1:]}"
        elif depth == 1:
            bars.append(i)


# Python's own matcher goes back and forth: (a+)+ or .*.*.*.*.* can take it years on a line that almost matches, and
# nothing stops it once it runs, not even the stop key. So a regex with many repeats is matched by _Steady instead.
def _repeats(items):
    """How many choices can follow each other in a parsed regex: things of open length and either/ors that begin alike.
    Up to 3 is quick for Python's matcher on any line."""
    n = 0
    for op, arg in items:
        op = str(op)
        if op.endswith("REPEAT"):
            lo, hi, sub = arg
            one_sign = len(sub) == 1 and str(sub[0][0]) in ("ANY", "LITERAL", "NOT_LITERAL", "IN")
            n += (lo != hi) if one_sign else (_repeats(sub) * hi + (lo != hi) if hi <= 8 else 99)
        elif op == "SUBPATTERN":
            n += _repeats(arg[-1])
        elif op == "BRANCH":
            first = [str(side[0]) if len(side) and str(side[0][0]) == "LITERAL" else "" for side in arg[1]]
            n += max(_repeats(side) for side in arg[1]) + (len(set(first)) < len(first) or "" in first)
        elif op in ("ASSERT", "ASSERT_NOT"):
            n += _repeats(arg[1])
    return n


class _Steady:
    """A regex matched by following every way it could go along the line at the same time. Slower than Python's matcher on
    a normal regex, but no regex can make it take long."""
    MOST = 4000                                              # states: a normal regex has a few dozen

    def __init__(self, tree):
        self.free, self.step = [], []                        # per state: moves without a sign, (test, next) with one
        self.end = self._state()
        self.start = self._chain(tree, self.end)

    def _state(self, free=(), step=None):
        if len(self.free) >= self.MOST:
            raise OverflowError("it is too long")
        self.free.append(list(free))
        self.step.append(step)
        return len(self.free) - 1

    def _chain(self, items, after):
        for op, arg in reversed(list(items)):
            after = self._part(str(op), arg, after)
        return after

    def _part(self, op, arg, after):
        if op == "SUBPATTERN":
            return self._chain(arg[-1], after)
        if op == "BRANCH":
            return self._state([(None, self._chain(side, after)) for side in arg[1]])
        if op == "AT":
            return self._state([(str(arg), after)])
        if op in ("MAX_REPEAT", "MIN_REPEAT"):
            lo, hi, sub = arg
            if hi > MAX_LEN:                                 # no upper end: a loop
                loop = self._state()
                self.free[loop] = [(None, self._chain(sub, loop)), (None, after)]
                after = loop
            else:
                done = after
                for _ in range(hi - lo):
                    after = self._state([(None, self._chain(sub, after)), (None, done)])
            for _ in range(lo):
                after = self._chain(sub, after)
            return after
        return self._state(step=(self._sign(op, arg), after))

    def _sign(self, op, arg):
        """A test for one character; capitals don't matter."""
        if op == "ANY":
            return lambda c: c != "\n"
        items, no = (arg, False) if op == "IN" else ([("LITERAL", arg)], op == "NOT_LITERAL")
        if op not in ("IN", "LITERAL", "NOT_LITERAL"):
            raise OverflowError("it looks ahead or back")
        tests = []
        for kind, x in items:
            kind = str(kind)
            if kind == "NEGATE":
                no = True
            elif kind == "LITERAL":
                tests.append(lambda c, x=chr(x): c == x)
            elif kind == "RANGE":
                tests.append(lambda c, x=x: x[0] <= ord(c) <= x[1])
            else:
                word = str(x)
                is_ = str.isdecimal if "DIGIT" in word else str.isspace if "SPACE" in word else \
                    (lambda c: c.isalnum() or c == "_")
                tests.append(lambda c, is_=is_, off="NOT" in word: is_(c) != off)
        return functools.lru_cache(None)(
            lambda c: any(t(v) for v in {c, c.lower()[:1], c.upper()[:1]} for t in tests) != no)

    @staticmethod
    def _holds(what, line, i):
        """^ $ and \\b at place i of the line."""
        if "BOUNDARY" in what:
            word = [0 <= k < len(line) and (line[k].isalnum() or line[k] == "_") for k in (i - 1, i)]
            return (word[0] != word[1]) != ("NON" in what)
        return i == 0 if "BEGINNING" in what else i == len(line)

    def search(self, line):
        """Does it match somewhere in the line?"""
        now = set()
        for i in range(len(line) + 1):
            todo, seen = [*now, self.start], set()
            while todo:
                s = todo.pop()
                if s == self.end:
                    return True
                if s not in seen:
                    seen.add(s)
                    todo += [n for what, n in self.free[s] if what is None or self._holds(what, line, i)]
            if i < len(line):
                now = {self.step[s][1] for s in seen if self.step[s] and self.step[s][0](line[i])}
        return False


def _compile(body):
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            rx, tree = re.compile(body, re.I), _parser.parse(body, re.I)
        return rx if _repeats(tree) <= 3 else _Steady(tree)
    except (re.error, OverflowError, RecursionError) as e:
        why = str(getattr(e, "msg", "") or e)
        for sign, words in (("unterminated subpattern", "A closing ) is missing"),
                            ("unbalanced parenthesis", "There is one ) too many (a real bracket is written \\))"),
                            ("unterminated character set", "A closing ] is missing"),
                            ("to repeat", "+, * or ? has nothing to repeat (a real plus sign is written \\+)"),
                            ("multiple repeat", "+, * or ? has nothing to repeat (a real plus sign is written \\+)"),
                            ("bad character range", "A range in [ ] runs backwards"),
                            ("bad escape", "A \\ is in front of something that doesn't take one")):
            if sign in why:
                raise SearchError(f'{words}: "{body}"') from None
        raise SearchError(f'This part can\'t be used: "{body}" ({why})') from None


class Alt:
    """One side of an either/or."""

    def __init__(self, text, body=None):
        self.text, self.rx = text, _compile(body or text)

    def part(self, body):
        """One side of a ( | ) in it, as a regex of its own."""
        return Alt(body)


# "Item Level:" in the game's ten languages, as poe2_lang's lists have it (tests/smoke_myregex.py compares them); French has a narrow space before its colon
_LEVEL = (r"(?:Item Level|Уровень предмета|Niveau de l'objet|Gegenstandsstufe|Nivel de objeto|Nível do Item|アイテムレベル|아이템 레벨|物品等級|"
          r"เลเวลไอเทม)\s?: ")
# A whole part like these isn't text to the game: ilvl: is the exact item level, tier: finds no mods and no waystones
_ILVL = re.compile(r"ilvl: ?(\d+)", re.I)
_TIER = re.compile(r"tier: ?(\d+)", re.I)


class Term:
    """One part of a search: all parts must match, or for a ! part must not."""

    def __init__(self, body, neg):
        self.text, self.neg = body, neg
        level = None if neg else _ILVL.fullmatch(body)
        if level:
            self.alts = [Alt(body, f"^{_LEVEL}{int(level.group(1))}$")]
            self.rx = self.alts[0].rx
            return
        self.rx = _compile(body)
        parts = _alternatives(body)
        if len(parts) > 1 and any(not p.strip() for p in parts):
            raise SearchError(f'There is nothing on one side of a |, so this part would match every item: "{body}"')
        try:
            self.alts = [Alt(p) for p in parts]
        except SearchError:
            self.alts = [Alt(body)]

    def find(self, lines):
        """The line this part matches (a stat line before a { mod header } line), or None."""
        hits = [l for l in lines if self.rx.search(l)]
        return next((l for l in hits if not l.startswith("{")), hits[0] if hits else None)


class Search:
    """A whole search text. Raises SearchError when it can't be used."""

    def __init__(self, text):
        self.text = clean(text)
        if len(self.text) > MAX_LEN:
            raise SearchError(f"This is {len(self.text)} characters long; the game takes 250.")
        self.terms = []
        for part in _split(self.text):
            neg = part.startswith("!")
            body = part[1:].lstrip() if neg else part
            if not body:
                if neg:
                    raise SearchError("There is a ! with nothing after it.")
                continue
            tier = None if neg else _TIER.fullmatch(body)
            if tier:
                raise SearchError(f'"{body}" finds nothing in the game: it\'s a shortcut there. Write "tier: {tier.group(1)}\\)" '
                                  f'for a mod\'s tier or "tier {tier.group(1)}" for a waystone\'s.')
            self.terms.append(Term(body, neg))
        if not self.terms:
            raise SearchError("Paste a regex first.")

    @staticmethod
    def part(words, neg):
        """A part of the app's own, by what a mod says in English."""
        return Term(words, neg)

    def matches(self, item_text):
        lines = seen_lines(item_text)
        return all((t.find(lines) is None) == t.neg for t in self.terms)

    def report(self, item_text):
        """[(term, ok, the line it matched or None)] for one item. For a mod's { header } line, the mod's stats."""
        lines = seen_lines(item_text)
        out = []
        for t in self.terms:
            line = t.find(lines)
            shown = _stats_under(item_text, line) if line and line.startswith("{") else ""
            out.append((t, (line is None) == t.neg, shown or (short(line) if line else None)))
        return out


# ---------------------------------------------------------------------------------------------------------------
# the item the way the search box sees it
# ---------------------------------------------------------------------------------------------------------------
_N = r"[+-]?\d+(?:[.,]\d+)?"                                                    # 1.5; German, French and others write 1,5
_ROLLED = re.compile(r"(\d+(?:[.,]\d+)?)\(%s-%s\)" % (_N, _N))                 # 168(160-179)
_TAG = re.compile(r"\s*\((?:fractured|crafted|desecrated|enchant|implicit|rune|augmented|unrevealed)\)\s*$", re.I)
_AUGMENTED = re.compile(r"\s*\(augmented\).*$", re.I)       # the box ends a line there: "Requires: Level 33, 40 (augmented) Dex"
_HELP = re.compile(r"(?:Place (?:into an|this item)|Right click |Used automatically |Can (?:only )?be (?:used|equipped)) ?\b")
_UNSCALABLE = re.compile(r"\s+[—–-]\s+Unscalable Value\s*$", re.I)


def short(line):
    """'+168(160-179) to maximum Life (fractured)' -> '+168 to maximum Life'."""
    return _ROLLED.sub(r"\1", _UNSCALABLE.sub("", _TAG.sub("", line)))


def _num(v):
    return f"{v:.2f}".rstrip("0").rstrip(".")


def _below_heads(text):
    """The lines of each prefix and suffix on an item from a game that isn't in English, by the { line } above them: only those two have a name there."""
    out, cur = [], None
    for l in (text or "").replace("\r", "").split("\n") if "Rarity: " not in (text or "") else ():
        if l.startswith("{"):
            cur = [] if re.search('["\u00ab]', l) else None
            out += [cur] if cur is not None else []
        elif not l.strip() or set(l) == {"-"}:
            cur = None
        elif cur is not None:
            cur.append(l)
    return out


def _added_up(text):
    """A stat that two or more of the item's mods share, as one line with the numbers added up."""
    by = {}
    for lines in [b["lines"] for b in AX.parse_item(text)["blocks"]] or _below_heads(text):
        for l in lines:
            by.setdefault(AX.template(l), []).append(l)
    out = []
    for temp, lines in by.items():
        slots = temp.count("#")
        if len(lines) < 2 or not (slots == 1 or (slots == 2 and temp.startswith("adds # to #"))):
            continue
        sums = [sum(v) for v in zip(*(AX.item_values(l) for l in lines))]
        if len(sums) == slots:
            it = iter(sums)
            out.append(re.sub(r"\d+(?:\.\d+)?", lambda m: _num(next(it)), short(lines[0])))
    return out


def _searched(item_text):
    """The lines of a copied item the search box looks through: all but the help text at the bottom ("Place into an allocated
    Jewel Socket on the Passive Skill Tree..."). Tried in the game, 22 Dec 2026: docs/crafting_mechanics.md."""
    lines = [l.strip() for l in (AX.plain_copy(item_text) or "").replace("\r", "").split("\n")]
    out, part, level, heads = [], [], False, any(_MOD_HEAD.match(l) for l in lines)
    for l in lines + ["-"]:
        if l and set(l) == {"-"}:
            free = level and not any(_MOD_HEAD.match(x) for x in part)         # below the item level, and not a mod
            out += [x for x in part if not (free and (_HELP.match(x) or heads and x.endswith((".", "\u3002"))))] + [l]
            level, part = level or any(re.match(_LEVEL, x) for x in part), []
        else:
            part.append(l)
    return out[:-1]


def _views(raw_lines):
    """The forms of some copied lines a search can match: as copied, without the (fractured) kind of tag, and short. A
    requirement your character doesn't meet counts with and without "(unmet)": what the box sees there isn't known."""
    out = {}
    for raw in raw_lines:
        l = _AUGMENTED.sub("", raw.strip())
        if not l or set(l) == {"-"}:
            continue
        out[l] = out[_UNSCALABLE.sub("", _TAG.sub("", l))] = out[short(l)] = out[l.replace(" (unmet)", "")] = True
    return [l for l in out if l]


def _stats_under(item_text, head):
    """The stats below a { mod header } line of a copied item, in the short form: '+18% to Cold Resistance'."""
    out, here = [], False
    for l in (item_text or "").replace("\r", "").split("\n"):
        l = l.strip()
        if not l or l.startswith("{") or set(l) == {"-"}:
            if out:
                break
            here = l == head
        elif here:
            out.append(short(l))
    return " / ".join(out)


def seen_lines(item_text):
    """Every line a search can match on a copied item, with shared stats also added up."""
    return list(dict.fromkeys(_views(_searched(item_text)) + _added_up(item_text)))


# ---------------------------------------------------------------------------------------------------------------
# which stats a search looks for
# ---------------------------------------------------------------------------------------------------------------
# The item types of the game (Item Class line). tests/smoke_regex.py checks that every type with a mod pool is here.
ITEM_CLASSES = ("Amulets", "Belts", "Body Armours", "Boots", "Bows", "Bucklers", "Charms", "Claws", "Crest Shields",
                "Crossbows", "Daggers", "Flails", "Foci", "Gloves", "Helmets", "Jewels", "Large Relics", "Life Flasks",
                "Mana Flasks", "Medium Relics", "One Hand Axes", "One Hand Maces", "One Hand Swords", "Quarterstaves",
                "Quivers", "Relics", "Rings", "Sceptres", "Small Relics", "Spears", "Stackable Currency", "Staves", "Tablet",
                "Talismans", "Targes", "Tower Shields", "Traps", "Two Hand Axes", "Two Hand Maces", "Two Hand Swords",
                "Wands", "Waystones")
_ABOUT = re.compile(r"^(?:Item Class|Rarity|Item Level|Sockets|Quality(?: \([^)]*\))?|Note|Grants Skill): |"
                    r"^(?:Corrupted|Mirrored|Unidentified|Unmodifiable)\b", re.I)
_MOD_HEAD = re.compile(r"^\{.*\}$")
_PROPERTY = re.compile(r"^[A-Z][^:{]{2,40}: ")
_TOTALS = (("Item Rarity", "Item Rarity: +%d%%", 400, "%"),
           ("Pack Size", "Pack Size: +%d%%", 200, "%"),
           ("Waystone Drop Chance", "Waystone Drop Chance: +%d%%", 900, "%"),
           ("Monster Rarity", "Monster Rarity: +%d%%", 400, "%"),
           ("Monster Effectiveness", "Monster Effectiveness: +%d%%", 200, "%"),
           ("Revives", "Revives Available: %d", 6, ""))
_GEAR_TOTALS = ("Armour", "Evasion Rating", "Energy Shield", "Physical Damage", "Elemental Damage", "Chaos Damage",
                "Critical Hit Chance", "Attacks per Second", "Block chance", "Spirit", "Reload Time")
# Lines no mod brings to an item: an item of a base the app doesn't know has them for good. "Physical Damage" isn't one,
# since "Adds 5 to 9 Physical Damage" gives it to a weapon without any
_STAYS = ("Requires", "Critical Hit Chance", "Attacks per Second", "Reload Time", "Block chance", "Armour", "Evasion Rating",
          "Energy Shield", "Runic Ward", "Spirit")
_ONE_OF = re.compile(r"Grants Skill: |Has \d ")                          # each item has its own, and no orb changes it
_RANGE = {"Monster Level": range(65, 91), "Revives Available": range(6)}                   # a waystone's
_HIGHEST = {"Attacks per Second": 1.6, "Critical Hit Chance": 2.5, "Block chance": 2, "Spirit": 2, "Reload Time": 1}
_ANY_NUM = re.compile(r"\((-?\d+(?:\.\d+)?)-(-?\d+(?:\.\d+)?)\)|\d+(?:\.\d+)?")
_MAX_ROLLS = 4000              # the line with the most rolls has 3,519


def _values(lo, hi):
    """Every value a range can roll: whole numbers, or steps of the decimals it is written with."""
    places = max(len(s.split(".")[1]) if "." in s else 0 for s in (lo, hi))
    k = 10 ** places
    a, b = sorted((round(float(lo) * k), round(float(hi) * k)))
    return [f"{v / k:.{places}f}" if places else str(v) for v in range(a, b + 1)]


def _spread(vals, n):
    return vals if len(vals) <= n else [vals[round(i * (len(vals) - 1) / (n - 1))] for i in range(n)]


@functools.lru_cache(maxsize=3000)
def _rolls(line, most=_MAX_ROLLS):
    """(template, [(numbers, as copied, short form)]) for every roll of one data line, '+(140-159) to maximum Life'.
    Lines with more than `most` rolls get that many, evenly spread."""
    slots, pos, pieces = [], 0, []
    for m in _ANY_NUM.finditer(line):
        pieces.append(line[pos:m.start()])
        pos = m.end()
        slots.append((_values(m.group(1), m.group(2)), f"({m.group(1)}-{m.group(2)})") if m.group(1)
                     else ([m.group(0)], ""))
    tail = line[pos:]
    total = 1
    for vals, _r in slots:
        total *= len(vals)
    if total > most:
        moving = sum(1 for vals, _r in slots if len(vals) > 1)
        n = max(2, int(most ** (1 / moving)))
        slots = [(_spread(vals, n), r) for vals, r in slots]
    out = []
    for combo in itertools.product(*(vals for vals, _r in slots)):
        long = "".join(p + v + r for p, v, (_vals, r) in zip(pieces, combo, slots)) + tail
        out.append((combo, long, "".join(p + v for p, v in zip(pieces, combo)) + tail))
    return "#".join(pieces + [tail]), out


def _forms(line, known=True, lighter=False):
    """A line of the item itself with the numbers its mods can give it. known: it has the base's own numbers, and mods only
    raise those. A required level can be anything from there up to 100; the attributes stay, unless the base can have
    "reduced Attribute Requirements" (lighter): "Requires: Level 33, 40". A line that is one of several has the forms of
    each."""
    if isinstance(line, tuple):
        return [f for one in line for f in _forms(one, known, lighter)]
    label = line.split(":")[0]
    if label in _RANGE:
        return [f"{label}: {n}" for n in _RANGE[label]]
    if "#" in line:                                                          # "Grants Skill: Level # Chaos Bolt"
        return [line.replace("#", str(n)) for n in range(1, 41)]
    if label == "Requires":
        level = re.search(r"Level (\d+)", line)
        start = int(level.group(1)) if level and known else 1
        cuts = [line] + [re.sub(r"(\d+) (?:Str|Dex|Int)\b.*", lambda m: str(int(m[1]) * (100 - cut) // 100), line)
                         for cut in (range(5, 36, 5) if lighter else ())]              # the box ends the line at a changed number
        return [re.sub(r"Level \d+", f"Level {n}", l) for l in cuts for n in (range(start, 101) if level else (0,))]
    low, high = (0.4 if label == "Reload Time" else 1.0 if known else 0.1), _HIGHEST.get(label, 12)
    return list(dict.fromkeys(
        re.sub(r"\d+(?:\.(\d+))?", lambda m: f"{float(m[0]) * low * (high / low) ** (i / 24):.{len(m[1] or '')}f}", line)
        for i in range(25)))


class Own:
    """The lines of the item itself that stay on it whatever its mods are. lines: the ones every item of the base has
    (poe2_affixes.ModPool.own_lines; a tuple: one of these), implicits: its implicit mods (ModPool.implicits). lighter: see
    _forms."""

    def __init__(self, lines=(), implicits=(), lighter=False):
        self.lines, self.implicits = tuple(lines), tuple((tuple(ls), tags) for ls, tags in implicits)
        self.lighter, self._made = lighter, None

    def heads(self):
        """The header lines above the implicits: '{ Implicit Modifier — Elemental, Cold, Resistance }'. A belt's charm slots
        have one too."""
        slots = ["charm"] * any(isinstance(l, tuple) and "Charm Slot" in l[-1] for l in self.lines)
        return ["{ Implicit Modifier" + (f" — {_tag_text(tags)}" if _tag_text(tags) else "") + " }"
                for tags in [t for _l, t in self.implicits] + slots]

    def shape(self):
        """The same for two bases when only the numbers of their own lines differ."""
        return tuple(re.sub(r"\d+(?:\.\d+)?", "#", "|".join(l) if isinstance(l, tuple) else l) for l in self.lines), self.implicits

    def forms(self, item_text=None):
        """[(line, [its forms, each as the texts the search box sees])]. For a copied item its implicits aren't here: they
        are in fixed_lines, with their own numbers. What it says itself counts for a base the app doesn't know."""
        if self._made is None:
            self._made = ([(l, [(f,) for f in _forms(l, True, self.lighter)]) for l in self.lines],
                          [(l, [x[1:] for x in _rolls(l, 400)[1]]) for ls, _tags in self.implicits for l in ls])
        lines, implicits = self._made
        if not item_text:
            return lines + implicits
        lines = [x for x in lines if (" Damage: " in x[0][-1] if isinstance(x[0], tuple) else "#" not in x[0])]    # it says itself
        have, more = {l.split(":")[0] for l in self.lines if not isinstance(l, tuple)}, []
        for raw in item_text.replace("\r", "").split("\n"):
            l = _AUGMENTED.sub("", raw.strip())
            label = l.split(":")[0]
            if _PROPERTY.match(l) and label not in have and (label in _STAYS or label == "Physical Damage" and not self.lines
                                                             and l == raw.strip()):
                more.append((l, [(f,) for f in _forms(l, False, self.lighter)]))
        return lines + more

    def others(self):
        """The same for the lines a base's items have one of for good: a skill and its level, a number of charm slots."""
        self.forms()
        return [x for x in self._made[0] if (_ONE_OF.match(x[0][-1]) if isinstance(x[0], tuple) else "#" in x[0])]


def own_match(rx, forms):
    """(the line of the item itself that this always matches or "", the one it matches only at some of its numbers, or that
    only some items have, or "")."""
    some = ""
    for line, texts in forms:
        got = sum(1 for one in texts if any(rx.search(x) for x in one))
        name = next(l for l in line if l) if isinstance(line, tuple) else line
        if got == len(texts):
            return re.sub(r"\d+", "#", name) if isinstance(line, tuple) else name, ""
        if got and not (isinstance(line, tuple) and line[-1].startswith("Elemental Damage: ") and any(
                rx.search(_head("prefix", "", 1, f"Damage, Elemental, {e}, Attack")) for e in ("Fire", "Cold", "Lightning"))):
            some = some or name                                      # (a second element comes with a mod that matches by itself)
    return "", some


_TAG_NAMES = {t: t.replace("_", " ").title() for t in (
    "damage", "elemental", "fire", "cold", "lightning", "chaos", "physical", "attack", "caster", "speed", "critical", "life",
    "mana", "armour", "evasion", "energy_shield", "resistance", "attribute", "gem", "ailment", "minion", "charm")}


def _tag_text(tags, every=False):
    """'damage curse' -> 'Damage', or with every: 'Damage, Curse'."""
    return ", ".join(_TAG_NAMES.get(t) or t.replace("has_", "").replace("_mod", "").replace("_", " ").title()
                     for t in tags.split() if every or t in _TAG_NAMES)


def _head(side, name, tier, tags=""):
    """The line the game puts above a mod."""
    return f'{{ {side.title()} Modifier "{name}" (Tier: {tier})' + (f" — {tags} }}" if tags else " }")


class _English:
    """The mods the app knows, as the search box sees them. The app has them in English; poe2_search.Native has the same three for a game in another
    language. mod: its id."""
    language = ""

    @staticmethod
    def rolls(_mod, line, most=_MAX_ROLLS):
        """(the line with a # for each number, [(its numbers, as copied, short form)]) for every roll of a mod's line."""
        return _rolls(line, most)

    @staticmethod
    def head(_mod, side, name, tier, tags=""):
        """The line above it."""
        return _head(side, name, tier, tags)

    @staticmethod
    def named(_mod, name, tags):
        """The same without the words that every mod has there."""
        return _head("prefix", name, 1, tags)[len("{ Prefix "):]


Alt.say = Search.say = _English


class _Mod:
    __slots__ = ("side", "family", "id", "level", "weight", "groups", "name", "tier", "tiers", "lines", "tags", "maybe")


class Known:
    """Every mod one base can have, with the lines the search box would see for each of its rolls. odds: False when
    nobody knows how likely the mods are (waystones, tablets). own, implicits: the lines of the item itself that every item
    of the base has (poe2_affixes.ModPool.own_lines and .implicits). others: {(side, line without numbers): mod groups} of
    mods a Chaos Orb doesn't add, so that an essence or desecrated mod on an item keeps out what it should (other_groups)."""

    def __init__(self, pool, names, odds=True, own=(), implicits=(), others=None):
        self.pool, self.mods, self.odds, self.others = pool or {}, [], odds, others or {}
        for side in ("prefix", "suffix"):
            fams = {}
            for row in self.pool.get(side, []):
                fams.setdefault(row[0], []).append(row)
            for rows in fams.values():
                for i, (fam, mid, lvl, w, groups) in enumerate(sorted(rows, key=lambda r: -r[2])):
                    m = _Mod()
                    m.side, m.family, m.id, m.level, m.weight, m.groups = side, fam, mid, lvl, w, frozenset(groups)
                    m.name, text, tags, shown = (list(names.get(mid) or ()) + [""] * 4)[:4]
                    m.tier, m.tiers, m.lines = i + 1, len(rows), [p for p in (shown or text).split(" / ") if p]
                    m.tags, m.maybe = _tag_text(tags), _tag_text(tags, every=True)
                    self.mods.append(m)
        self.own = Own(own, implicits, any("reduced attribute requirements" in l.lower() for m in self.mods for l in m.lines))


def other_groups(cls, pools, extra, essences):
    """Known.others for an item type: essence, desecrated and Bloodforged mods and those of its other bases, first the ones
    of the type itself. extra: poe2_affixes.ModExtra, essences: poe2_guide.load_essences()."""
    here, rest = {}, {}

    def add(own, side, text, groups):
        lines = [AX.template(l) for l in re.split(r" / |(?<=[a-z])(?=[+(]\d|\(\d)", (text or "").replace("\u2014", "-")) if l]
        for key in lines + ([frozenset(lines)] if len(lines) > 1 else []):          # a mod of several lines also as a whole
            (here if own else rest).setdefault((side, key), frozenset(groups))
    for c, bases in pools.items():
        for p in {id(p): p for p in bases.values()}.values():
            for side in ("prefix", "suffix"):
                for row in p.get(side, []):
                    add(c == cls, side, (extra.names.get(row[1]) or ("", ""))[1], row[4])
    for e in essences.values():
        for c, rows in (e.get("classes") or {}).items():
            for row in rows:
                add(c == cls, row[0], row[5], row[4])
    for c, keys in extra.des_pools.items():
        for p in keys.values():
            for side in ("prefix", "suffix"):
                for row in p.get(side, []):
                    add(c == cls, side, (extra.names.get(row[1]) or ("", ""))[1], row[4])
    for rows in extra.blood_pools.values():
        for row in rows:
            add(False, "suffix", (extra.names.get(row[1]) or ("", ""))[1], row[4])
    return {**rest, **here}


def known_union(pools, names, **more):
    """All the mods of several bases (used when the item's base isn't known)."""
    out = {"prefix": {}, "suffix": {}}
    for p in pools:
        for side in out:
            for row in p.get(side, []):
                out[side].setdefault(row[1], row)
    return Known({side: list(rows.values()) for side, rows in out.items()}, names, **more)


def known_maps(rows, waystones=False, can=None):
    """The waystone or tablet mod table (poe2_affixes.ModExtra.maps) as a Known. Desecrated mods get weight 0: a
    Chaos Orb can't add them. can: the ids that roll on this kind of tablet (None: not known), the others get 0, too.
    Each mod is a family of its own: a waystone's tier decides which version of a mod it can get, so the game calls
    every one of them Tier 1."""
    pool, names = {"prefix": [], "suffix": []}, {}
    for r in rows:
        never = r["desecrated"] or can is not None and r["id"] not in can
        pool[r["kind"]].append([r["id"], r["id"], r["level"], 0.0 if never else 1.0, [r["family"]]])
        names[r["id"]] = (r["name"], r["text"], "", r.get("shown", ""))
    known = Known(pool, names, odds=False, own=tuple(f"{l}: #" for l in _RANGE) if waystones else ())
    for m in known.mods:
        m.tiers = 0                                                   # nothing to tell apart
    return known


class Piece:
    """One stat a part looks for (or a bit of regex nothing matches: known False)."""

    def __init__(self, text, side="", tiers="", known=True, note=""):
        self.text, self.side, self.tiers, self.known, self.note = text, side, tiers, known, note


class Row:
    """One part of the search. kind: "stat" (rolls), "have" (on the item for good), "item" (about the item itself),
    "total" (a waystone's header total), "keep out" (a ! part), "unknown", "never" (this item can't get it; why says
    so). unsure: something the app has no odds for matches it too, so the real chance could be higher. own: for "have", the
    line of the item itself that always matches. tags: it finds mods by a tag nobody has seen on an item yet. implied: not
    in the search, but needed for it, since only that mod changes this line of the item itself."""

    def __init__(self, term, index, implied=""):
        self.term, self.index, self.kind, self.pieces, self.why, self.unsure = term, index, "unknown", [], "", False
        self.sure = False                       # for "never": the item itself rules it out, not the app's mod list
        self.implied = implied
        self.own, self.tags = "", False


class _Hits:
    """The rolls of one line (same words, any numbers) that an either/or side matches."""

    def __init__(self):
        self.lo, self.hi, self.tiers, self.fams, self.sides, self.weight = None, None, {}, set(), set(), 0.0

    def add(self, mod, combos):
        for c in combos:
            v = [float(x) for x in c]
            self.lo = v if self.lo is None else [min(a, b) for a, b in zip(self.lo, v)]
            self.hi = v if self.hi is None else [max(a, b) for a, b in zip(self.hi, v)]
        self.tiers.setdefault((mod.side, mod.family), set()).add(mod.tier)
        self.fams.add((mod.side, mod.family, mod.tiers))
        self.sides.add(mod.side)
        self.weight += mod.weight

    def piece(self, temp):
        nums = iter([_num(a) if a == b else f"({_num(a)}-{_num(b)})" for a, b in zip(self.lo or [], self.hi or [])])
        text = re.sub("#", lambda m: next(nums, "#"), temp)
        tiers = ""
        if len(self.fams) == 1 and next(iter(self.fams))[2]:
            side, fam, n = next(iter(self.fams))
            got = sorted(self.tiers[(side, fam)])
            if n > 1 and len(got) == n:
                tiers = "any tier"
            elif got == list(range(got[0], got[-1] + 1)):
                tiers = f"T{got[0]}" if len(got) == 1 else f"T{got[0]}-T{got[-1]}"
            else:
                tiers = ", ".join(f"T{t}" for t in got)
        return Piece(text, next(iter(self.sides)).title() if len(self.sides) == 1 else "", tiers)


_ELSEWHERE = {}


def _elsewhere(alt, names):
    """The stat this matches somewhere in the game ('+# to maximum Energy Shield'), or ''."""
    key = (id(names), alt.say.language, alt.text)
    if key not in _ELSEWHERE:
        found = ""
        for mod, (name, text, tags) in ((i, (list(v) + [""])[:3]) for i, v in names.items()):
            for line in text.split(" / "):
                temp, rolls = alt.say.rolls(mod, line, 12)
                if any(alt.rx.search(a) or alt.rx.search(b) for _c, a, b in rolls):
                    found = temp
                    break
            if found:
                break
            if name and alt.rx.search(alt.say.named(mod, name, _tag_text(tags))):
                found = text
                break
        if len(_ELSEWHERE) > 2000:
            _ELSEWHERE.clear()
        _ELSEWHERE[key] = found
    return _ELSEWHERE[key]


def _about_item(alt, bases):
    """True for a regex about the item type, rarity, item level, base...: nothing a Chaos Orb changes."""
    def lines():
        for r in ("Normal", "Magic", "Rare", "Unique"):
            yield f"Rarity: {r}"
        for c in ITEM_CLASSES:
            yield f"Item Class: {c}"
        for n in range(1, 101):
            yield f"Item Level: {n}"
        for n in range(1, 17):
            yield f"Waystone (Tier {n})"
            yield f"Waystone Tier: {n}"
        for n in range(1, 21):
            yield f"{n} uses remaining"
        yield from ("Corrupted", "Mirrored", "Unidentified", "Sockets: S", "Sockets: S S S", "Quality: +20%")
        yield from bases
    return any(alt.rx.search(l) for l in lines())


def fixed_lines(item_text, mode="chaos"):
    """The lines of a copied item that no orb of a run changes: item type, item level, base, implicit and fractured
    mods, runes. mode "ta" also swaps the rarity for Magic, what the base becomes."""
    raw = _searched(item_text)
    heads = any(_MOD_HEAD.match(l) for l in raw)
    rarity = next((l.split(":", 1)[1].strip().lower() for l in raw if l.startswith("Rarity:")), "")
    keep, changing, section, after = [], False, 0, False
    for l in raw:
        if not l:
            continue
        if set(l) == {"-"}:
            changing, section = False, section + 1
            continue
        if _MOD_HEAD.match(l):
            changing = bool(re.search(r"\b(Prefix|Suffix) Modifier\b", l, re.I)) and "fractured" not in l.lower()
        if l.startswith("Rarity:"):
            keep.append("Rarity: Magic" if mode == "ta" else l)
            continue
        tagged = bool(_TAG.search(l)) and not re.search(r"\((augmented|crafted|desecrated)\)$", l, re.I)
        if "(fractured)" in l.lower() or tagged:
            keep.append(l)
        elif changing:
            continue
        elif _PROPERTY.match(l) and not _ABOUT.match(l):
            continue                                       # Armour: 45, Requires: Level 72, Item Rarity: +30%
        elif not heads and after and rarity not in ("normal", ""):
            continue                                       # an old copy without mod headers: any line could be a mod
        elif section == 0 and rarity == "magic":
            continue                                       # a magic item's name comes from its mods
        else:
            keep.append(l)
        after = after or l.startswith("Item Level:")
    return _views(keep)


_AFFIX = re.compile(r'^\{(.*?)\b(Prefix|Suffix) Modifier(?:\s+"([^"]*)")?', re.I)


def item_mods(item_text):
    """The prefixes and suffixes of a copied item: [(side, name, fractured, its header and lines)]."""
    out, cur = [], None
    for l in (item_text or "").replace("\r", "").split("\n"):
        l = l.strip()
        m = _AFFIX.match(l)
        if m:
            cur = [m.group(2).lower(), m.group(3) or "", "fractured" in m.group(1).lower(), [l]]
            out.append(cur)
        elif not l or set(l) == {"-"} or _MOD_HEAD.match(l):
            cur = None
        elif cur:
            cur[3].append(l)
            cur[2] = cur[2] or "(fractured)" in l.lower()
    return [tuple(x) for x in out]


class _Ids:
    """Stands in for poe2_affixes.Target: a set of mod ids."""

    def __init__(self, ids):
        self.family, self.tiers, self._ids = self, (), ids

    def rows(self, _tiers):
        return [{"Mod ID": i} for i in self._ids]


class Recognized:
    """What a search means on one base. Made by recognize()."""

    def __init__(self, search, known, names, cls, base, mode, item, ilvl, min_level, slots):
        self.search, self.known, self.cls, self.base, self.mode = search, known, cls, base, mode
        self.item, self.ilvl, self.min_level = item, ilvl, min_level
        self.slots = (1, 1) if mode == "ta" else slots
        rarity = "Magic" if mode == "ta" else "Rare"
        self.fixed = fixed_lines(item, mode) if item else _views(
            [f"Item Class: {cls}", f"Rarity: {rarity}"] + ([base] if base else []) + [f"Item Level: {ilvl}"]
            + known.own.heads())
        self.own, self.not_here = known.own.forms(item), known.own.others() if item else []
        # "!dex" on a bow that says "Requires: Level 79, 163 Dex": only a mod that lowers the requirement takes the Dex away.
        # "dex" is there until that mod comes
        plain = Own(known.own.lines, known.own.implicits).forms(item) if known.own.lighter else []
        lines = {i: own_match(t.rx, plain)[0] for i, t in enumerate(search.terms) if not own_match(t.rx, self.own)[0]}
        self.lowered = {i: line for i, line in lines.items() if line and search.terms[i].neg}
        self.kept = {i: line for i, line in lines.items() if line and not search.terms[i].neg}
        self.rows = [Row(t, i) for i, t in enumerate(search.terms)]
        self.low_row = len(self.rows)
        for these, neg in ((self.lowered, False), (self.kept, True)):
            if these:
                self.rows.append(Row(search.part("reduced attribute requirements", neg), len(self.rows), next(iter(these.values()))))
        # the item's own mods: (side, the mod or None, fractured, its header and lines). A run starts from these
        on = [(side, self._mod(side, name, lines), frac, lines) for side, name, frac, lines in item_mods(item)]
        self.fracs = [m for m in on if m[2]]
        self.lost_mod = next((" / ".join(short(l) for l in m[3][1:]) for m in self.fracs if not m[1]), "") if known.odds else ""
        self.mods = on if re.search(r"^Rarity: Rare", item or "", re.M | re.I) else []
        self.dead = next((l.strip().lower() for l in (item or "").split("\n") if re.match(r"\s*(?:Twice )?Corrupted\s*$", l)), "")
        self.dist = {}                                # mod id -> {bits of the parts one roll of it matches: chance}
        self._read(names)
        self._judge(names)

    def _mod(self, side, name, lines):
        """The mod of this header and lines: one of the base's, or for an essence, desecrated or other mod one that only has
        its groups; None when the app knows nothing about it."""
        temps = [AX.template(short(l)) for l in lines[1:]]
        # several mods can have the name and a line in common ("Medved's", "+# to maximum Mana"): the one with all lines first
        named = [(m, {AX.template(l) for l in m.lines}) for m in self.known.mods if m.side == side and m.name == name]
        known = next((m for m, has in named if has == set(temps)), None) or next((m for m, has in named if has & set(temps)), None)
        whole = self.known.others.get((side, frozenset(temps)))
        groups = [whole] if whole else [g for g in (self.known.others.get((side, t)) for t in temps) if g]
        if known or not groups:
            return known
        m = _Mod()
        m.groups = frozenset().union(*groups)
        return m

    def _read(self, names):
        """Matches every roll of every mod with every part."""
        terms, say = [r.term for r in self.rows], self.search.say
        self.hits = [[{} for _a in t.alts] for t in terms]           # [part][side of |] -> {template: _Hits}
        for m in self.known.mods:
            head = say.head(m.id, m.side, m.name, m.tier, m.tags)
            maybe = say.head(m.id, m.side, m.name, m.tier, m.maybe) if m.maybe != m.tags else ""
            named = 0
            for i, t in enumerate(terms):
                if t.rx.search(head):
                    named |= 1 << i
            dist, matched = {named: 1.0}, set()
            for line in m.lines:
                temp, rolls = say.rolls(m.id, line)
                bits = [0] * len(rolls)
                for i, t in enumerate(terms):
                    got = [k for k, (_c, a, b) in enumerate(rolls) if t.rx.search(a) or t.rx.search(b)]
                    if not got:
                        continue
                    for k in got:
                        bits[k] |= 1 << i
                    for j, alt in enumerate(t.alts):
                        combos = [rolls[k][0] for k in got if alt.rx.search(rolls[k][1]) or alt.rx.search(rolls[k][2])]
                        if combos:
                            matched.add((i, j))
                            self.hits[i][j].setdefault(temp, _Hits()).add(m, combos)
                here = {}
                for b in bits:
                    here[b] = here.get(b, 0) + 1
                step = {}
                for b1, p1 in dist.items():
                    for b2, n in here.items():
                        step[b1 | b2] = step.get(b1 | b2, 0.0) + p1 * (n / len(rolls))
                dist = step
            for i, t in enumerate(terms):
                if maybe and t.rx.search(maybe) and any(p > 0 and not b >> i & 1 for b, p in dist.items()):
                    self.rows[i].tags = True
            if named:                                                 # matched by its name, tier or tags only
                for i, t in enumerate(terms):
                    for j, alt in enumerate(t.alts):
                        if named >> i & 1 and (i, j) not in matched and alt.rx.search(head):
                            temp = " / ".join(_rolls(l)[0] for l in m.lines)
                            every = [sum(c, ()) for c in itertools.product(*((_rolls(l)[1][0][0], _rolls(l)[1][-1][0])
                                                                             for l in m.lines))]
                            self.hits[i][j].setdefault(temp, _Hits()).add(m, every)
            self.dist[m.id] = dist

    def _judge(self, names):
        """The kind of each part."""
        bases = [self.base] if self.base else []
        for row in self.rows:
            t = row.term
            line = t.find(self.fixed)
            own, some = (self.kept[row.index], "") if row.index in self.kept else own_match(t.rx, self.own)
            if own and line and line.startswith("{"):
                line = None                                  # say the stat, not the line above it
            part = Piece(t.text, known=False, note="only some of these items have it" if _ONE_OF.match(some)
                         else "a total on the item: no odds for that")
            if t.neg:
                row.kind = "keep out"
                for alt, hits in zip(t.alts, self.hits[row.index]):
                    row.pieces += self._pieces(alt, hits, names) + self._lost_sides(alt, names)
                if row.index in self.lowered:
                    row.pieces = [p for p in row.pieces if p.known] + [Piece(self.lowered[row.index])]
                elif some and all(p.known for p in row.pieces):
                    row.pieces.append(part)
                if line or own:
                    row.kind, row.sure = "never", True
                    row.why = f'The item always has "{short(line or own)}", and "!{t.text}" keeps that out.'
                continue
            if line or own:
                row.kind = "item" if line and (_ABOUT.match(line) and not _ONE_OF.match(line) or line == self.base) else "have"
                row.pieces, row.own = [Piece(short(line or own))], "" if line else own
                continue
            rolls = asks = False
            unknown = []
            now = [m for m in self.mods if not m[2] and t.find(_views(m[3]))]
            for alt, hits in zip(t.alts, self.hits[row.index]):
                can = {k: h for k, h in hits.items() if h.weight > 0}
                total = self._total(alt)
                if can:
                    rolls = True
                    lost = self._lost_sides(alt, names)
                    row.pieces += self._pieces(alt, can, names) + lost
                    unknown += lost
                elif total:
                    row.kind = "total"
                    row.pieces.append(total)
                elif _about_item(alt, bases):
                    asks = True
                    row.pieces.append(Piece(alt.text, note="about the item itself"))
                else:
                    piece = self._pieces(alt, hits, names)[0]
                    row.pieces.append(piece)
                    if not piece.known:
                        unknown.append(alt)
                        piece.note = piece.note or part.note * bool(some)
            if some and not unknown and row.kind != "total":
                unknown.append(part)
                row.pieces.append(part)
            if now and not rolls and row.kind != "total":
                row.kind, row.pieces = "stat", [Piece(" / ".join(short(l) for l in now[0][3][1:]), now[0][0].title(), "")]
                continue
            if unknown and not rolls and row.kind != "total" and own_match(t.rx, self.not_here) != ("", ""):
                row.kind, row.why = "never", f'"{t.text}": only some of these items have it, and this one doesn\'t.'
                continue
            row.unsure = bool(unknown or row.tags) and (rolls or row.kind == "total")
            if rolls:
                row.kind = "stat"
            elif row.kind == "total" or unknown:
                pass
            elif asks and not self.item and not any(
                    a.rx.search(l) for a in t.alts for l in [f"Rarity: {r}" for r in ("Normal", "Magic", "Rare", "Unique")]
                    + [f"Item Class: {c}" for c in ITEM_CLASSES] + [f"Item Level: {n}" for n in range(1, 101)]):
                row.kind = "item"                            # base, sockets, quality...: seen when a run reads the item
            else:
                row.kind, row.sure = "never", asks
                row.why = self._why_never(t, asks)

    def _why_never(self, t, asks):
        if asks:
            for label in ("Item Level", "Item Class", "Rarity"):
                line = next((l for l in self.fixed if l.startswith(label + ":")), None)
                probe = {"Item Level": [f"Item Level: {n}" for n in range(1, 101)],
                         "Item Class": [f"Item Class: {c}" for c in ITEM_CLASSES],
                         "Rarity": [f"Rarity: {r}" for r in ("Normal", "Magic", "Rare", "Unique")]}[label]
                if line and any(t.rx.search(p) for p in probe):
                    return f'"{t.text}" doesn\'t fit this item ({line}), and no orb here changes that.'
            return f'"{t.text}" is about the item itself, and this item doesn\'t have it.'
        return f'"{t.text}" can\'t roll on {self.base or self.cls or "this item"}.'

    def _total(self, alt):
        """A waystone's header total: 'Item Rarity 50% or more'."""
        if self.cls != "Waystones":
            return None
        for label, fmt, top, unit in _TOTALS:
            got = [n for n in range(top + 1) if alt.rx.search(fmt % n) or alt.rx.search(short(fmt % n))]
            if got and len(got) <= top:
                if got[-1] == top and top > 6:
                    return Piece(f"{label} {got[0]}{unit} or more")
                return Piece(f"{label} {got[0]}{unit}" if len(got) == 1 else f"{label} {got[0]}-{got[-1]}{unit}")
        return None

    def _pieces(self, alt, hits, names):
        if hits:
            return [h.piece(temp) for temp, h in sorted(hits.items(), key=lambda x: -x[1].weight)]
        temp = _elsewhere(alt, names)
        if temp:
            return [Piece(temp, note="can't roll on this base")]
        for label in _GEAR_TOTALS:
            if any(alt.rx.search(f"{label}: {n}") or alt.rx.search(f"{label}: {n}%")
                   for n in itertools.chain(range(0, 100), range(100, 1000, 5), range(1000, 5000, 50))):
                return [Piece(alt.text, known=False, note="a total on the item: no odds for that")]
        return [Piece(alt.text, known=False)]

    def _lost_sides(self, alt, names):
        """The sides of an either/or inside ( ) that match nothing the app knows in the game."""
        out, say = [], self.search.say
        for side, body in _narrowed(alt.text):
            if not re.search(r"[a-z]{3}", re.sub(r"\\.", " ", side), re.I):
                continue                                         # digits and bits of words: 1(5[5-9]|[67]\\d)
            one = alt.part(body)
            seen = any(one.rx.search(x) for m in self.known.mods for l in m.lines for _c, *forms in say.rolls(m.id, l)[1] for x in forms) \
                or any(one.rx.search(say.head(m.id, m.side, m.name, m.tier, m.maybe)) for m in self.known.mods)
            if not seen and not _elsewhere(one, names) and not _about_item(one, [self.base]) and not self._total(one):
                out.append(Piece(body.replace("(?:", "(", 1) if body != f"(?:{side})" else side, known=False))
        return out

    # ---------- odds ----------
    def _wanted(self):
        return [r for r in self.rows if r.kind == "stat"]

    def _bad(self):
        return sum(1 << r.index for r in self.rows if r.term.neg)

    def status(self):
        """How well the odds are known: "never" (can't happen), "noodds" (waystones), "done" (nothing to roll for),
        "none" (nothing recognized), "unknown" (it could be cheaper than the known parts), "atleast" (what the app
        doesn't know comes on top), "exact"."""
        kinds = [r.kind for r in self.rows]
        if "never" in kinds:
            return "never"
        if self.item and self.search.matches(self.item):
            return "done" if self.known.odds else "noodds"
        if self.dead:
            return "never"
        if not self.known.odds:
            return "noodds"
        lost = bool(self.lost_mod) or any(
            r.kind == "unknown" or r.term.neg and (r.tags or not all(p.known for p in r.pieces)) for r in self.rows)
        out = sum(1 << r.index for r in self.rows if r.term.neg and not r.implied)
        rolls = "stat" in kinds or any(b & out for m in self.known.mods for b in self.dist[m.id])
        if lost and not rolls:
            return "none"
        if not self._wanted() and not rolls:
            return "done"
        if not self.fits():
            return "never"
        if any(r.unsure for r in self.rows) or lost and self.has_known() or self.only_now():
            return "unknown"
        return "atleast" if lost else "exact"

    def _bits(self, lines):
        """The parts that some lines of an item match."""
        views = _views(lines)
        return sum(1 << r.index for r in self.rows if any(r.term.rx.search(l) for l in views))

    def has_known(self):
        """The item has every part the app knows already: what is missing is something it doesn't know."""
        want, bits = sum(1 << r.index for r in self._wanted()), 0
        for m in self.mods:
            bits |= self._bits(m[3])
        return bool(self.mods) and bits & want == want and not bits & self._bad()

    def _eligible(self, side, min_level=None):
        return AX.eligible(self.known.pool.get(side, []), self.ilvl, self.min_level if min_level is None else min_level)

    def _swaps(self):
        """How many of the item's mods can change: a Chaos Orb swaps one for another, so it never gets more than that."""
        return sum(1 for m in self.mods if not m[2]) if self.mods else sum(self.slots) - len(self.fracs)

    def only_now(self):
        """Works only with a mod the item has now: an orb can take it off, and none of these brings it back."""
        return bool(self.mods) and bool(self._wanted()) and self.fits() and not self.fits(kept=False)

    def fits(self, ilvl=None, swaps=None, kept=True):
        """Can the parts that roll all be on one item: enough prefixes and suffixes, enough mods that can change (swaps: that
        many instead), no two of one mod group? kept: the mods it has now can stay."""
        want = sum(1 << r.index for r in self._wanted())
        bad = self._bad()
        room = dict(zip(("prefix", "suffix"), self.slots))
        for m in self.fracs:
            room[m[0]] -= 1
        blocked = self._held()
        options = {}
        for side in ("prefix", "suffix"):
            for _fam, mid, _lvl, _w, groups in AX.eligible(self.known.pool.get(side, []), ilvl or self.ilvl,
                                                           self.min_level):
                g = frozenset(groups)
                if g & blocked:
                    continue
                for bits, p in self.dist[mid].items():
                    if p > 0 and bits & want and not bits & bad:
                        options[(side, bits & want, g)] = True
        for side, mod, frac, lines in self.mods if kept else ():
            bits, g = self._bits(lines), mod.groups if mod else frozenset()
            if not frac and bits & want and not bits & bad and not g & blocked:
                options[(side, bits & want, g)] = True
        options = sorted(options, key=lambda o: -bin(o[1]).count("1"))
        steps = [200000]

        def search(left, pre, suf, used, swaps):
            if not left:
                return True
            steps[0] -= 1
            if steps[0] < 0:
                return True                                          # too many ways to try: don't claim it's impossible
            low = left & -left
            for side, bits, g in options if swaps > 0 else ():
                if bits & low and not g & used and (pre if side == "prefix" else suf) > 0:
                    if search(left & ~bits, pre - (side == "prefix"), suf - (side == "suffix"), used | g, swaps - 1):
                        return True
            return False
        return search(want, room["prefix"], room["suffix"], blocked, self._swaps() if swaps is None else swaps)

    def _held(self):
        """The mod groups the item's fractured mods keep for themselves."""
        return frozenset().union(*(m[1].groups for m in self.fracs if m[1]))

    def per_orb(self, row):
        """Chance that one Chaos Orb adds something this part matches, on the item (or a full rare, as
        poe2_affixes.odds_per_orb): one of its mods that aren't fractured goes, and a mod comes where there is room."""
        room = dict(zip(("prefix", "suffix"), self.slots))
        count = {s: sum(1 for m in self.mods if m[0] == s) for s in room} if self.mods else dict(room)
        free = {s: count[s] - sum(1 for m in self.fracs if m[0] == s) if self.mods else room[s] for s in room}
        held, bit, tot, good = self._held(), 1 << row.index, {}, {}
        for s in room:
            ms = [m for m in self._eligible(s) if not held & frozenset(m[4])]
            tot[s] = sum(m[3] for m in ms)
            good[s] = sum(m[3] * sum(p for b, p in self.dist[m[1]].items() if b & bit) for m in ms)
        out = 0.0
        for gone in (s for s in room if free[s] > 0):
            open_ = [s for s in room if count[s] - (s == gone) < room[s]]
            all_ = sum(tot[s] for s in open_)
            if all_:
                out += free[gone] / sum(free.values()) * sum(good[s] for s in open_) / all_
        return out or None

    def _split_pool(self):
        """The base's pool with every mod cut into the rolls that match the same parts."""
        keep = sum(1 << r.index for r in self._wanted()) | self._bad()
        pool, ids = {}, {}
        for side in ("prefix", "suffix"):
            pool[side] = []
            for f, mid, lvl, w, groups in self.known.pool.get(side, []):
                parts = {}
                for bits, p in self.dist[mid].items():
                    parts[bits & keep] = parts.get(bits & keep, 0.0) + p
                for bits, p in parts.items():
                    if p > 0:
                        pool[side].append([f, f"{mid}~{bits}", lvl, w * p, groups])
                        ids[f"{mid}~{bits}"] = bits
        return pool, ids

    def simulate(self, ilvl=None, fractured=None, trials=600, max_rolls=30000, seed=None, min_level=None, budget=None,
                 stop=None):
        """Chaos Orbs until every part matches: poe2_affixes.simulate on this search, from the item as it is (without one,
        or with `fractured`, from random full rares)."""
        pool, ids = self._split_pool()
        start = None
        if fractured is None and self.mods:
            start = []
            for i, (side, mod, frac, lines) in enumerate(self.mods):
                ids[f"own{i}"] = self._bits(lines)
                start.append((side, f"own{i}", mod.groups if mod else (), frac))
        bad = self._bad()
        targets = [_Ids({i for i, bits in ids.items() if bits >> r.index & 1}) for r in self._wanted()]
        return AX.simulate(pool, targets, len(targets), ilvl or self.ilvl, fractured or "None", trials=trials,
                           max_rolls=max_rolls, seed=seed, min_level=self.min_level if min_level is None else min_level,
                           avoid={i for i, bits in ids.items() if bits & bad}, budget=budget, room=self.slots, stop=stop,
                           start=start)

    def transaug(self, ilvl=None, trans_min=0, aug_min=0, use_aug=True, only=None):
        """{"p": chance per normal base, "augs": Augmentations per base} with one Transmutation and, when it can still
        finish the job, one Augmentation. only: one Row, for its own chance."""
        rows = [only] if only is not None else self._wanted()
        want, bad = sum(1 << r.index for r in rows), 0 if only is not None else self._bad()
        ilvl = ilvl or self.ilvl

        def table(side, floor):
            return [(m[3] * p, bits, frozenset(m[4])) for m in AX.eligible(self.known.pool.get(side, []), ilvl, floor)
                    for bits, p in self.dist[m[1]].items() if p > 0]
        trans = {s: table(s, trans_min) for s in ("prefix", "suffix")}
        aug = {s: table(s, aug_min) for s in ("prefix", "suffix")}
        tot = sum(w for s in trans for w, _b, _g in trans[s])
        if not tot:
            return None
        p = augs = 0.0
        memo = {}
        for side in trans:
            other = "suffix" if side == "prefix" else "prefix"
            for w, bits, groups in trans[side]:
                if bits & want == want and not bits & bad:
                    p += w / tot
                    continue
                if not use_aug or bits & bad:
                    continue
                key = (other, bits & want, groups)
                if key not in memo:
                    can = [(aw, ab) for aw, ab, ag in aug[other] if not ag & groups]
                    a_tot = sum(aw for aw, _b in can)
                    good = sum(aw for aw, ab in can if (ab | bits) & want == want and not ab & bad)
                    memo[key] = good / a_tot if a_tot else 0.0
                if memo[key]:
                    augs += w / tot
                    p += w / tot * memo[key]
        return {"p": p, "augs": augs}

    # ---------- during a run ----------
    def can_finish(self, item_text, side):
        """A magic item that doesn't match yet: can one more mod on this side ("Prefix"/"Suffix") finish it?"""
        left = 0
        for t, ok, _line in self.search.report(item_text):
            if ok:
                continue
            i = self.search.terms.index(t)
            if t.neg and (i not in self.lowered or any(t.rx.search(l) for m in item_mods(item_text) for l in _views(m[3]))):
                return False
            left |= 1 << (self.low_row if t.neg else i)
        rows = [r for r in self.rows if left >> r.index & 1]
        need = sum(1 << r.index for r in rows if r.kind not in ("unknown", "total"))
        if not need:
            return bool(rows)
        bad = self._bad()
        return any(bits & need == need and not bits & bad for m in self._eligible(side.lower(), 0)
                   for bits, p in self.dist[m[1]].items() if p > 0)

    def why_never(self):
        """In plain words, why this can't happen on this base ("" when it can)."""
        never = next((r for r in self.rows if r.kind == "never"), None)
        if never:
            return never.why
        if self.dead:
            return f"This item is {self.dead}: no orb here changes it."
        rows, n = self._wanted(), len(self.fracs)
        if not self.known.odds or not rows or self.fits():
            return ""
        stays = f" Its {f'{n} fractured mods stay' if n > 1 else 'fractured mod stays'} on it." if n else ""
        if self.fits(swaps=sum(self.slots)):
            can = self._swaps()
            return (f"This item has {can} mod{'s' if can != 1 else ''} a Chaos Orb can change, and it swaps one for another: "
                    "that is too few for all of these parts. Add mods to the item first, or ask for less.")
        if len(rows) == 1:
            return f'"{rows[0].term.text}" can\'t roll ' + (f"at item level {self.ilvl}." if self.fits(100)
                                                              else "on this item.") + stays
        return ("These parts can't all be on one item: " + ", ".join(f'"{r.term.text}"' for r in rows) + ". They need "
                f"mods of the same group, more than {self.slots[0]} prefixes or {self.slots[1]} suffixes, or a higher "
                "item level." + stays)

    def too_low(self):
        """Is only this item's level in the way? The same item at a higher level could match."""
        return (not self.dead and all(r.kind != "never" for r in self.rows) and bool(self._wanted())
                and not self.fits() and self.fits(100))

    def blocked(self):
        """Why a run on this item can't end, or None. ("never", reason): something on the item itself, that no orb
        changes. ("doubt", reason): by the app's list of mods, which could miss something."""
        sure = next((r for r in self.rows if r.kind == "never" and r.sure), None)
        if sure or self.dead:
            return "never", sure.why if sure else self.why_never()
        why = self.why_never()
        if why:
            return "doubt", why
        if self.only_now():
            return "doubt", ("This only works with a mod the item has now: a Chaos Orb can take it off, and none of these orbs "
                             "brings it back.")
        lost = [r for r in self.rows if r.kind == "unknown"]
        if lost:
            many = len(lost) > 1
            return "doubt", (f"The app doesn't know " + ", ".join(f'"{r.term.text}"' for r in lost)
                             + f" as {'stats' if many else 'a stat'} on {self.cls or 'this item'}.")
        return None


class _Line:
    """What a run says it hit: poe2_affixes.Target has describe() too."""

    def __init__(self, text):
        self._text = text

    def describe(self):
        return self._text


class Goal:
    """A search as the goal of a run. known_for(item class, base, item text) gives the Known of that base (base "" =
    every base of the type), base_of(item class, item text) names the base. The item texts are in English, but for hits and missing: those look at the
    item as the game wrote it. asked: gives the search to ask about an item in English, when the game isn't (poe2_search.Asked)."""

    def __init__(self, search, known_for, names, base_of, mode="chaos", min_level=0, asked=None):
        self.search, self.known_for, self.names, self.base_of, self.asked = search, known_for, names, base_of, asked
        self.mode, self.min_level, self._seen = mode, min_level, {}

    def describe(self):
        return "your regex"

    def hits(self, item_text):
        """The lines that match when every part of the search does, else []."""
        rep = self.search.report(item_text)
        if not all(ok for _t, ok, _l in rep):
            return []
        lines = list(dict.fromkeys(l for t, _ok, l in rep if not t.neg))
        return [_Line(l) for l in lines] or [_Line("none of the mods you keep out")]

    def missing(self, item_text):
        """The parts an item doesn't meet yet, for the player to read."""
        return [f"{line} (kept out)" if t.neg else f'"{t.text}"' for t, ok, line in self.search.report(item_text)
                if not ok]

    def on(self, item_text):
        """The Recognized for this item, worked out once per kind of item."""
        cls = re.search(r"^Item Class: (.+?)\s*$", item_text or "", re.M)
        cls = cls.group(1) if cls else ""
        base = self.base_of(cls, item_text) or ""
        key = (cls, base, tuple(fixed_lines(item_text, self.mode)), sum(1 for m in item_mods(item_text) if not m[2]))
        if key not in self._seen:
            if len(self._seen) > 50:
                self._seen.clear()
            self._seen[key] = recognize(self.asked(item_text) if self.asked else self.search, self.known_for(cls, base, item_text), self.names, cls, base,
                                        self.mode, item_text, min_level=self.min_level)
        return self._seen[key]

    def blocked(self, item_text):
        return self.on(item_text).blocked()

    def can_finish(self, item_text, side):
        return self.on(item_text).can_finish(item_text, side)


def recognize(search, known, names, cls="", base="", mode="chaos", item=None, ilvl=82, min_level=0, slots=None):
    """What each part of a Search means on one base. mode: "chaos", "ta" (Transmute & Augment) or "wr" (waystones and
    tablets). item: a copied item to go by (its fractured and implicit mods, item level, slots); without one, a plain
    rare. slots: the base's prefixes and suffixes (poe2_affixes.ModPool.slots)."""
    if item:
        m = re.search(r"^Item Level: (\d+)", item, re.M)
        ilvl = int(m.group(1)) if m else ilvl
        slots = AX.mod_slots(cls, item)
        have = [b["affix"].lower() for b in AX.parse_item(item)["blocks"]]     # some things add a slot to an item
        slots = max(slots[0], have.count("prefix")), max(slots[1], have.count("suffix"))
    return Recognized(search, known, names, cls, base, mode, item, ilvl, min_level, slots or AX.mod_slots(cls))
