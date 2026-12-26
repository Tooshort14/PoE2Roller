"""
The game in another language: what it writes on a copied item, in English, before the app reads it (no GUI, no website).

The words of all nine other languages are in data/PoE2_game_words.json (tools/build_lang.py; from Exiled Exchange 2, MIT): every stat line,
the item names, the labels ("Gegenstandsstufe:") and the line above each mod ("{ Präfix-Modifikator "..." (Level: 1) }"). A rare's own name
stays as it is: the stash search in the game needs it that way. The mods that can roll are in a table of their own, with their names (poe2_lang_mods):
the lists are for all the rest, and for a mod the table doesn't have.

A line the lists don't know stays in the game's language, and Words.read says which: a run has to stop there. It could be the stat it is
rolling for.
"""
import base64
import itertools
import json
import os
import re
import zlib

import poe2_lang_mods as LM

FILE = "PoE2_game_words.json"
SEP = "--------"
# how the second line of a copied item starts in each language of the game
RARITY = {"English": "Rarity:", "Русский": "Редкость:", "Français": "Rareté:", "Deutsch": "Seltenheit:", "Español": "Rareza:",
          "Português": "Raridade:", "日本語": "レアリティ:", "한국어": "아이템 희귀도:", "繁體中文": "稀有度:", "ไทย": "ความหายาก:"}
WEAPONS = ("Bows", "Claws", "Crossbows", "Daggers", "Flails", "One Hand Axes", "One Hand Maces", "One Hand Swords", "Quarterstaves", "Spears",
           "Talismans", "Two Hand Axes", "Two Hand Maces", "Two Hand Swords")
_VALUE = r"[+-]?\d+(?:[.,]\d+)?"
_NUM = re.compile(rf"{_VALUE}(?:\(\s*{_VALUE}\s*(?:[-–]\s*{_VALUE}\s*)?\))?|\({_VALUE}\s*[-–]\s*{_VALUE}\)")     # 130, 130(120-139), (120-139)
_NAME = re.compile(r'["«“]\s*([^"»”]*?)\s*["»”]')
_TAIL = re.compile(r"\s*\((?:implicit|enchant|rune|added rune|crafted|fractured|desecrated|augmented|scourge|unmet)\)$")


def item_language(text):
    """The game's language in a copied item's text, by the name it has there. "" when the text is no item (or a language not listed)."""
    if SEP not in (text or ""):
        return ""
    top = [_spaces(ln) for ln in text.splitlines() if ln.strip()][:5]
    return next((lang for lang, word in RARITY.items() if any(ln.startswith(word) for ln in top)), "")


def is_item(text):
    """Is this the text of a copied item, in any of the languages?"""
    return "Rarity:" in (text or "") or bool(item_language(text))


_LETTERS = (("한국어", "가", "힣"), ("Русский", "Ѐ", "ӿ"), ("ไทย", "\u0e01", "\u0e7f"), ("日本語", "\u3041", "\u30fa"))


def by_letters(text):
    """The game's language, told by the letters of a name it wrote, or "": Latin letters and Chinese characters belong to several."""
    return next((lang for lang, first, last in _LETTERS if any(first <= c <= last for c in text or "")), "")


def _spaces(s):
    """One kind of space (French has narrow ones before its colons), and none around the text."""
    return re.sub(r"[\s\u00a0\u202f\u2009]+", " ", s).replace(" :", ":").strip()


def key(line):
    """A line without its numbers, to look it up: "+130(120-139) to maximum Life" -> "# to maximum life"."""
    return _tidy(_NUM.sub("#", line))


def _tidy(s):
    return _spaces(s).replace("+#", "#").casefold()


def one_line_heads(text):
    """A copied item with every { line above a mod } on one line: two names in Japanese end with a new line."""
    return re.sub(r"(?m)^(\{[^{}\n]*)\n([^{}\n]*\})", r"\1\2", text)


def _in_order(numbers, here, there):
    """The numbers of a line in the order the other language has them ("#초 동안 #%": Korean says the seconds first). here, there: both lines, with a # for
    each number. Percentages stay percentages."""
    a, b = ([bool(re.match(r"\s?%", s[m.end():])) for m in re.finditer("#", s)] for s in (here, there))
    if a == b or sorted(a) != sorted(b):
        return numbers
    left = {kind: iter([n for n, k in zip(numbers, a) if k == kind]) for kind in (True, False)}
    return [next(left[kind]) for kind in b]


class Words:
    """One language. learned: item types and bases the player named himself, for those that aren't in the lists."""

    def __init__(self, data, classes, learned=None):
        self.d, self.classes, self.learned = data, classes, learned if learned is not None else {}
        self.stats = {_tidy(k): v for k, v in data["stats"].items()}
        self.weapon = {_tidy(k): v for k, v in data["weapon"].items()}
        self.items = {_spaces(k).casefold(): v for k, v in data["items"].items()}
        self.longest = sorted(self.items, key=len, reverse=True)
        self.tier = re.compile(r"\(" + data["tier"].replace(" ", r"\s*") + r"\s*(\d+)\)")
        first = lambda d: sorted(((_spaces(k), v) for k, v in d.items() if k), key=lambda x: -len(x[0]))
        self.top, self.labels = first(data["top"]), first(data["labels"])      # apart: "Rarity:" and a waystone's "Item Rarity:" can be the same
        self.kinds, self.flags = first(data["kinds"]), first(data["flags"])
        self.lines = {_spaces(k).casefold(): v for k, v in data["lines"].items()}
        self.rarity = {_spaces(k).casefold(): v for k, v in data["rarity"].items()}
        self.mods, self.types, self.names, self.called = None, {}, {}, {}             # poe2_lang_mods.load; called: see name

    def add(self, items):
        """Names of things that the lists don't have, or have wrong: {here: in English}."""
        self.items.update({_spaces(name).casefold(): english for name, english in items.items()})
        self.longest, self.called = sorted(self.items, key=len, reverse=True), {}

    def name(self, english):
        """What the game calls a thing here, in small letters, by its English name (any letters); "" when the lists don't have it."""
        if not self.called:
            for here, there in self.items.items():
                self.called.setdefault(there.lower(), here)
        return self.called.get(english.lower(), "")

    def stat_lines(self, text, cls=""):
        """Stat lines without an item around them (from a chat or a guide), in English. What the lists don't know stays as it is."""
        return "\n".join(self.stat(ln, cls) or ln for ln in text.splitlines())

    def stat(self, line, cls=""):
        """A stat line in English with this item's numbers (and their ranges), or None when the lists don't have it. cls: the item type: a few
        stats of weapons have the same words as another one elsewhere."""
        s, tail = self._tail(line)
        nums, exact = list(_NUM.finditer(s)), (self.weapon.get(_tidy(s)) if cls in WEAPONS else None) or self.stats.get(_tidy(s))
        if nums and exact and "#" not in exact:
            return exact + tail                              # "1 more essence" has words of its own
        # some numbers are part of the words ("2 additional Projectiles"): first all of them as numbers, then fewer
        for n in range(len(nums), -1, -1):
            for pick in itertools.combinations(range(len(nums)), n):
                for less in (True, False):                   # "-#% recovery" can be the language's way to say "#% less recovery"
                    minus = {i for i in pick if less and nums[i].group(0).startswith("-")}
                    if less and not minus:
                        continue
                    out, at = "", 0
                    for i, m in enumerate(nums):
                        out += s[at:m.start()] + ("-#" if i in minus else "#" if i in pick else m.group(0))
                        at = m.end()
                    k = _tidy(out + s[at:])
                    eng = (self.weapon.get(k) if cls in WEAPONS else None) or self.stats.get(k)
                    if eng is None or eng.count("#") != len(pick):
                        continue
                    pick, parts = _in_order(pick, k, eng), eng.split("#")
                    got = parts[0]
                    for i, rest in zip(pick, parts[1:]):
                        num = re.sub(r"(?<=\d),(?=\d)", ".", nums[i].group(0))[i in minus:]
                        got += (num[1:] if got.endswith("+") and num.startswith("+") else num) + rest
                    return got + tail
            if len(nums) > 6:
                break
        return None

    def _tail(self, line):
        """(a stat line without what the game writes behind it, that part in English: " — Unscalable Value (fractured)")."""
        s = _spaces(line)
        tail = _TAIL.search(s)
        s, tail = (s[:tail.start()], tail.group(0)) if tail else (s, "")
        if self.d.get("fixed") and s.endswith(_spaces(self.d["fixed"])):
            s, tail = s[:-len(_spaces(self.d["fixed"]))].strip(), " — Unscalable Value" + tail
        return s, tail

    def base(self, name, whole=False):
        """The English name of an item, or of the base inside a longer name ("Viriler Topasring des Eises"), or "". whole: only the whole name: a
        rare has its base on a line of its own, and part of an unknown one can be the name of another."""
        s = _spaces(name)
        if s in self.learned:
            return self.learned[s]
        low = s.casefold()
        if low in self.items:
            return self.items[low]
        return "" if whole else next((self.items[k] for k in self.longest if k in low), "")

    def header(self, line):
        """The line above a mod: '{ Fractured Prefix Modifier "..." (Tier: 1) }'."""
        head = _spaces(line.strip("{} ").split("—")[0])
        name = _NAME.search(head)
        words = (head[:name.start()] + " " + head[name.end():] if name else head).casefold()
        kind = next((v for k, v in self.kinds if k.casefold() in words), "")
        if not kind:
            return line
        flags = [v for k, v in self.flags if k.casefold() in words and v.casefold() not in kind.casefold()]
        tier = self.tier.search(head)
        return "{ " + " ".join(flags + [kind]) + (f' "{name.group(1)}"' if name else "") + (f" (Tier: {tier.group(1)})" if tier else "") + " }"

    def read(self, text):
        """(the copied item's text in English, [prefix and suffix lines the lists don't know])."""
        text = one_line_heads((text or "").replace("\r\n", "\n"))
        lines = [ln.rstrip() for ln in text.split("\n")]
        out, missed, section, kind, names, cls, plain, mods = [], [], 0, "", [], 0, SEP not in text, SEP not in text
        described, block = any(ln.startswith("{") for ln in lines), None                # block: the mod whose lines are being read
        for ln in lines:
            s = _spaces(ln)
            if block and (s == SEP or s.startswith("{")):
                block = self._mod(out, missed, block)
            if s == SEP:
                if not section:
                    self._top(out, names, cls)
                section, kind = section + 1, ""
                out.append(SEP)
            elif s.startswith("{"):
                kind = self.header(s)
                block = {"at": len(out), "head": s, "lines": [], "missed": len(missed)}
                out.append(kind)
            elif not s:
                out.append(ln)
            else:
                label = next(((k, v) for k, v in (self.labels if section else self.top) if s.startswith(k)), None)
                if label and label[1] == "Rarity:":
                    word = s[len(label[0]):].strip()
                    out.append("Rarity: " + self.rarity.get(word.casefold(), word))
                elif label and label[1] == "Item Class:":
                    cls = len(out)
                    out.append("Item Class: " + s[len(label[0]):].strip())
                elif not section:
                    names.append(len(out))
                    out.append(s)
                elif label and not kind:
                    out.append(f"{label[1]} {s[len(label[0]):].strip()}")
                    mods = mods or label[1] == "Item Level:"          # what stands above it is the item's own ("Monster Level: 79"), never a mod
                elif s.casefold() in self.lines:
                    out.append(self.lines[s.casefold()])
                elif self.d.get("unidentified") and s.startswith(self.d["unidentified"]):
                    out.append("Unidentified")
                else:
                    got = self.stat(s, out[cls].split(": ", 1)[-1] if section else "")
                    if got is None and mods and (("Prefix" in kind or "Suffix" in kind) if described else re.search(r"\d", s)) and not (
                            s.startswith("(") and s.endswith(")")):
                        missed.append(s)
                    if block and not (s.startswith("(") and s.endswith(")")):
                        block["lines"].append((len(out),) + self._tail(s))
                    out.append(got or s)
        if block:
            self._mod(out, missed, block)
        return "\n".join(out), missed

    def _mod(self, out, missed, block):
        """A whole mod is through: when its name and its lines together say which one it is, its English text takes the place of what the lists made of
        each line."""
        side, name, mine = re.search(r"(Prefix|Suffix|Implicit) Modifier|Corruption Enhancement", out[block["at"]]), _NAME.search(block["head"]), block["lines"]
        got = self.mods.find(name.group(1) if name else "", [body for _at, body, _tail in mine], (side.group(1) or "").lower()) if side and self.mods and mine else None
        if got:
            if got[0]:
                out[block["at"]] = _NAME.sub(lambda m: f'"{got[0]}"', out[block["at"]], count=1)
            first, places = mine[0][0], {at for at, _body, _tail in mine}
            rest = [x for at, x in enumerate(out[first:], first) if at not in places]               # "(Leeched Life is recovered over time)"
            out[first:] = [text + mine[i][2] for text, i in got[1]] + rest
            del missed[block["missed"]:]

    def _top(self, out, names, cls):
        """The lines above the first ----: the item's base, a unique's name and the item type. A rare keeps its own name."""
        rarity = next((ln.split(":", 1)[1].strip() for ln in out if ln.startswith("Rarity:")), "")
        own = len(names) > 1 and rarity in ("Rare", "Unique")
        base = self.base(out[names[-1]], whole=own) if names else ""
        if base:
            if own and rarity == "Unique":
                out[names[0]] = self.base(out[names[0]], whole=True) or out[names[0]]
            out[names[-1]] = base
        if out and out[cls].startswith("Item Class:"):
            word = out[cls].split(":", 1)[1].strip()
            twin = self.d["twins"].get(out[names[-1]], "") if names else ""        # one name for two bases: the item type is sure
            out[cls] = "Item Class: " + (self.learned.get(word) or self.types.get(word) or self.classes.get(base) or twin or word)


_file, _made = {}, {}


def words(folder, language, learned=None):
    """The Words of a language (kept, so asking again is free), or None: English, not listed, or the file isn't there."""
    if language in _made:
        return _made[language]
    if folder not in _file:
        try:
            with open(os.path.join(folder, FILE), encoding="utf-8") as f:
                _file[folder] = json.load(f)
        except (OSError, ValueError):
            _file[folder] = {}
    packed = _file[folder]
    if language not in RARITY or language not in packed:
        return None
    get = lambda name: json.loads(zlib.decompress(base64.b64decode(packed[name])).decode("utf-8"))
    w = _made[language] = Words(get(language), get("classes"), learned)
    w.mods, types, w.names, more = LM.load(folder, language) or (None, {}, {}, {})
    w.add(more)
    w.types = {_spaces(k): v for k, v in types.items()}
    return w
