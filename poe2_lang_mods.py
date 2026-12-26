"""
The game's mods in its other languages, by the game's own files: their names and their lines (no GUI, no website).

The word lists of poe2_lang know one line at a time, and that isn't always enough: the same words can stand for two stats ("Area is overrun by the
Abyssal" on a waystone, "Map ..." on a tablet), a few lines are missing and a few are wrong. A mod's name and all its lines together say which mod it
is, and then its English text is sure.

data/PoE2_game_mods.json: the mods the app knows, each with the same number in every language (tools/build_lang_mods.py, from the same files as the
app's other game data).
"""
import base64
import json
import os
import re
import zlib

FILE = "PoE2_game_mods.json"
_VALUE = r"[+-]?\d+(?:[.,]\d+)?"
_NUM = re.compile(rf"({_VALUE})?\(\s*({_VALUE})\s*[-–]\s*({_VALUE})\s*\)|({_VALUE})")          # 130(120-139), (120-139), 130


def _fold(s):
    return re.sub(r"[\s\u00a0\u202f\u2009]+", " ", s).strip().casefold()


class _Line:
    """One line of a mod: its words with a # for each number, and the numbers: (as written, without signs, in front of a %?). rolls: what the numbers can
    be, to compare two lines of one language."""

    def __init__(self, text):
        self.text, self.nums, self.rolls, at, words = text, [], [], 0, ""
        for m in _NUM.finditer(text):
            words += text[at:m.start()] + "#"
            at = m.end()
            span = [x.lstrip("+").replace(",", ".") for x in _parts(m.group(0))[1:]]
            self.nums.append((m.group(0), [x.lstrip("-") for x in span], text[at:].lstrip()[:1] == "%"))
            self.rolls.append(span)
        self.key = _fold(words + text[at:]).replace("+#", "#").replace("-#", "#")


def _turned(number, like):
    """An item's number as the other language writes it: "25(30-20)" for "-25(-30--20)" where the mod has "(30-20)% less", and "1.5" for "1,5"."""
    down = lambda text: {x.startswith("-") for x in _parts(text)[1:]}
    roll, low, high = _parts(number)
    if len(down(like)) == len(down(number)) == 1 and down(like) != down(number):
        roll, low, high = (x and ("-" if True in down(like) else "") + x.lstrip("+-") for x in (roll, low, high))
    number = ("+" if like.startswith("+") else "") + (f"{roll}({low}-{high})" if roll else low).lstrip("+")
    return re.sub(r"(?<=\d),(?=\d)", ".", number)


def _parts(text):
    """(the roll or "", the lowest, the highest) of a number: "130(120-139)", "(120-139)" or "130"."""
    m = _NUM.fullmatch(text)
    return (m.group(1) or "", m.group(2), m.group(3)) if m.group(2) else ("", m.group(4), m.group(4))


class Mods:
    """The mods of one language (here) and the same ones in another (there): [(name, "line / line")] with the same places. A name can have several
    forms: "Gesunder|Gesunde". sides: "prefix", "suffix", "implicit" (it comes with the base) or "" for each."""

    def __init__(self, here, there, sides):
        self.here = [(name, [_Line(x) for x in text.split(" / ")]) for name, text in here]
        self.there = [(name.split("|")[0], [_Line(x) for x in text.split(" / ")]) for name, text in there]
        self.sides, self.by_name = sides, {}
        for i, (name, _lines) in enumerate(self.here):
            for form in name.split("|"):
                self.by_name.setdefault(_fold(form), []).append(i)

    def find(self, name, lines, side):
        """(the mod's name there, ((a line there, with this item's numbers, the place of the item's line it came from), ...)) for a mod's name and its
        lines on an item, or None when it isn't sure which mod that is. The name is "" when only that isn't sure."""
        mine, best, found = [_Line(x) for x in lines], (0,), {}
        for i in self.by_name.get(_fold(name), ()):
            places = self._places(mine, self.here[i][1]) if self.sides[i] == side else None
            if places is None:
                continue
            same = sum(a.rolls == self.here[i][1][k].rolls for a, k in zip(mine, places))
            score = (1 + same, -len(self.here[i][1]))
            if score >= best:
                found = found if score == best else {}
                best = score
                got = self._write(mine, places, i)
                if got:
                    found.setdefault(tuple(got), set()).add(self.there[i][0])
        if len(found) != 1:
            return None
        got, names = next(iter(found.items()))
        return next(iter(names)) if len(names) == 1 else "", got

    @staticmethod
    def _places(mine, known):
        """Which line of the mod each line of the item is, or None when one of them isn't there."""
        left, out = list(range(len(known))), []
        for a in mine:
            here = [k for k in left if known[k].key == a.key]
            if not here:
                return None
            out.append(next((k for k in here if known[k].rolls == a.rolls), here[0]))
            left.remove(out[-1])
        return out

    def _write(self, mine, places, i):
        here, there = self.here[i][1], self.there[i][1]
        numbers = [(k, was, now) for a, k in zip(mine, places) for was, now in zip(here[k].nums, a.nums)]       # (line, the mod's number, the item's)
        out = []
        for k, line in enumerate(there):
            if len(here) == len(there) and k not in places:
                continue                                  # a line the item doesn't show (what a waystone's mod gives on top)
            text, at = "", 0
            for whole, value, percent in line.nums:
                one = min((n for n in numbers if n[1][1] == value), key=lambda n: (n[0] != k, n[1][2] != percent), default=None)
                if one:
                    numbers.remove(one)
                elif "(" in whole:
                    return None                           # a roll, and the item has no number for it
                start = line.text.index(whole, at)
                text += line.text[at:start] + (_turned(one[2][0], whole) if one else whole)       # else: the number is one of the words there
                at = start + len(whole)
            out.append((text + line.text[at:], places.index(k) if len(here) == len(there) else 0))
        return out


_file, _made = {}, {}


def _unpacked(folder, language):
    if folder not in _file:
        try:
            with open(os.path.join(folder, FILE), encoding="utf-8") as f:
                _file[folder] = json.load(f)
        except (OSError, ValueError):
            _file[folder] = {}
    if language not in _file[folder]:
        return None
    return json.loads(zlib.decompress(base64.b64decode(_file[folder][language])).decode("utf-8"))


def load(folder, language):
    """(Mods from this language to English, {item type here: in English}, {mod id: (name here, "line / line" here, its side, in English)}, {name of a base,
    unique or essence here that the word lists don't have: in English}), or None without the file."""
    if language not in _made:
        english, here = _unpacked(folder, "English"), _unpacked(folder, language)
        if not english or not here or language == "English":
            return None
        _made[language] = (Mods(here["mods"], [x[2:] for x in english], [x[1] for x in english]), here["types"],
                           {i: (name, text, side, there) for (i, side, _name, there), (name, text) in zip(english, here["mods"])}, here.get("items", {}))
    return _made[language]
