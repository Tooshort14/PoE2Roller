"""
The Safe edition's ears and voice (no GUI): what the live helper says out loud, and the speech itself.

- item_words(): the player copied the item: what changed since the last copy, and what comes next.
- orb_words(): the player copied the orb or omen they are about to use: is it the right one for this step?
- Voice: speaks through what the system already has (Windows' own speech, `say` on a Mac, spd-say or espeak-ng on Linux). Nothing is
  downloaded.
- key_down(), game_in_front(), clip_count(): what the window needs to hear the player's own Ctrl+Alt+C (Windows; the others: poe2_ears.py).

Nothing here presses a key, clicks or moves the mouse. The clipboard is read once per key press of the player:
Grinding Gear Games allows no more (pathofexile.com/developer/docs, "overlay rules").
"""
import queue
import re
import shutil
import subprocess
import sys
import threading

IS_WIN = sys.platform.startswith("win")
IS_MAC = sys.platform == "darwin"
LOCK = "Hinekora's Lock"
# "+# to Armour" and "#% increased Armour" are two stats: only for these the word "increased" is worth saying
FLAT_TOO = ("armour", "evasion", "energy shield", "spirit", "maximum life", "maximum mana", "stun threshold", "accuracy rating",
            "maximum energy shield")


# ---------------------------------------------------------------------------------------------------------------
# what to say
# ---------------------------------------------------------------------------------------------------------------
def plain_stat(label):
    """'+#% to Fire Resistance' -> 'Fire Resistance', the way a person says it."""
    out = []
    for part in (label or "").split(" / ")[:2]:
        s = part.strip()
        s = re.sub(r"^Adds # to # ", "added ", s)
        s = re.sub(r"^[+-]?[#\d.]+%? to (?=\S)", "", s)
        s = re.sub(r"[+-]?#%? of ", "", s)
        s = re.sub(r"[+-]?[#\d.]+%?\s*", "", s).strip()
        m = re.match(r"increased (.+)", s)
        if m and not m.group(1).lower().startswith(FLAT_TOO):
            s = m.group(1)
        if s:
            out.append(s)
    return " and ".join(out)


def needs(adv):
    """What the step needs, in the order it's used: omens, then Hinekora's Lock, then the orb."""
    names = list((adv or {}).get("names") or [])
    lock = [LOCK] if ((adv or {}).get("action") or {}).get("lock") else []
    return [n for n in names if is_omen(n)] + lock + [n for n in names if not is_omen(n)]


def is_omen(name):
    return (name or "").lower().startswith("omen ")


def next_words(adv):
    """'Next: Regal Orb.' or '' when nothing comes next."""
    step = (adv or {}).get("step")
    if step in ("restart", "stuck"):
        return "Put this one aside."
    if step in (None, "done"):
        return ""
    names = needs(adv)
    if step == "reveal":
        return "Next: reveal it at the Well of Souls" + (f", with {names[0]}." if names else ".")
    return f"Next: {', then '.join(names)}." if names else ""


def another_item(old, new):
    """Is this another item than the one copied before? One orb takes at most one mod off, only on a rare can it put another one in
    its place, and nothing makes an item magic or normal again. (Reforging changes more: then it counts as a new look, too.)"""
    rank = {"normal": 0, "magic": 1, "rare": 2}
    a, b = {m[1] for m in old["mods"]}, {m[1] for m in new["mods"]}
    return rank.get(new["rarity"], 2) < rank.get(old["rarity"], 2) or len(a - b) > 1 or bool(
        new["rarity"] == "magic" and a - b and b - a)


def item_words(goal, old, item, adv, last=(), same=False):
    """What to say about a copied item. old: the item of the copy before (None at the start), last: the names of the step before
    (the same orb again isn't said), same: the copied text is exactly the one from before."""
    step, nxt = adv.get("step"), next_words(adv)
    if step == "done":
        return "Stop, that's it."
    join = lambda *w: " ".join(x for x in w if x)
    if same:
        return join("No change.", nxt)
    now = set(goal.satisfied(item["mods"]))
    if old is None or another_item(old, item):
        have, need = (sum(x) for x in zip(*((min(h, n), n) for h, n in goal.progress(item["mods"]))))
        return join(f"{have} of {need}." if have else "No." if item["mods"] and step != "reveal" else "", nxt)
    before = set(goal.satisfied(old["mods"]))
    tiers = item.get("tiers") or {}

    def called(want, mods):
        t = next((tiers.get(m[1]) for m in mods), None)
        return plain_stat(want.label) + (f", tier {t}" if t else "")
    got = [called(w, [m for m in item["mods"] if m[1] in w.ids]) for w in goal.wants if w in now - before]
    lost = [plain_stat(w.label) for w in goal.wants if w in before - now]
    had = {m[1] for m in old["mods"]}
    news = join(f"Got {' and '.join(got)}." if got else "", f"Lost {' and '.join(lost)}." if lost else "")
    if not news:
        close = [called(w, [m]) for w in goal.wants if w not in now for m in item["mods"]
                 if m[1] not in had and m[0] == w.family and m[5] == w.side]
        news = f"Close, {close[0]}." if close else "No."
    if step == "reveal" and news == "No.":
        return nxt                                    # an unrevealed mod isn't a miss
    return join(news, "" if needs(adv) == list(last) and step not in ("restart", "stuck") else nxt)


def orb_words(name, adv):
    """(what to say, True right / False wrong / None can't tell) about the orb or omen the player is about to use."""
    if adv is None:
        return "Copy your item first.", None
    step = adv.get("step")
    if step == "done":
        return "Stop. Your item is done.", False
    if step in ("restart", "stuck"):
        return "Stop. Put this item aside first.", False
    names = needs(adv)
    if (name or "").strip().lower() in [n.lower() for n in names]:
        if is_omen(name):
            return "Right omen.", True
        return "Right orb." + (" Is your omen on?" if any(is_omen(n) for n in names) else ""), True
    omens, orbs = [n for n in names if is_omen(n)], [n for n in names if not is_omen(n)]
    if is_omen(name) and not omens:
        return "Stop. No omen for this step.", False
    want = omens if is_omen(name) else orbs or omens
    if not want:
        return "Stop. No orb for this step.", False
    return f"Stop. You need {' and '.join(want)}.", False


# ---------------------------------------------------------------------------------------------------------------
# letting the game show it
# ---------------------------------------------------------------------------------------------------------------
BOX = 250                     # characters the game's search box takes


def missing_wants(goal, mods):
    """The wanted stats that would still bring the item closer: not the ones it has, and none of a group that has enough."""
    got = goal.satisfied(mods)
    return [w for (have, need), (_n, ws) in zip(goal.progress(mods), goal.groups) if have < need for w in ws if w not in got]


def light_text(names, pool, wants, around=None):
    """(stash search text, [stats it can't look for], [other stats that light it up, too]): an item in the stash lights up as soon as
    it has one of the wanted stats. It looks for the mods' own names in the { Prefix Modifier "Virile" (Tier: 1) } lines, which the
    game searches, too: so the base's own stats, lower tiers and mixed mods don't count. A name can belong to two stats ("Fecund" on
    belts: life and flask charges). One that many share (Ulaman's) says nothing. names: {mod id: (name, text, ...)}. Tried in the
    game, 23 Dec 2026: the light goes on and off with each roll, also in the crafting slot of the Currency tab. around: in another language what
    stands before and behind the name in that line, and names has them as the game writes them there, "Gesunder|Gesunde" where the item's gender
    decides (poe2_search.Native.light_text)."""
    before, after = around or ("r .", r". \(")
    said = lambda i: [n if around else n.lower() for n in ((names.get(i) or ("",))[0] or "").split("|")]
    word = lambda n: re.escape(n).replace("\\ ", " ").replace("\\-", "-" if around else "\\-")
    text = lambda words: f'"{before}({"|".join(words)}){after}"'
    all_mods = [m for side in ("prefix", "suffix") for m in list(pool.base.get(side, [])) + list(pool.des.get(side, []))]
    wanted = {i for w in wants for i in w.ids}
    found, left, also = [], [], []
    for w in wants:
        mine = list(dict.fromkeys(n for i in sorted(w.ids) for n in said(i)))
        small = {n.lower() for n in mine}
        others = {m[0]: m[1] for m in all_mods if m[1] not in wanted and any(n.lower() in small for n in said(m[1]))}
        words = [n for n in map(word, mine) if n not in found]
        if not all(mine) or len(others) > 2 or len(text(found + words)) > BOX:
            left.append(plain_stat(w.label))
            continue
        found += words
        also += [plain_stat(re.sub(r"\(?\d[\d.]*(?:-\d[\d.]*)?\)?", "#", names[i][1])) for i in others.values()]
    return text(found) if found else "", left, list(dict.fromkeys(also))


# ---------------------------------------------------------------------------------------------------------------
# saying it
# ---------------------------------------------------------------------------------------------------------------
def for_windows(text):
    """The text for Windows' speech, asking for an English voice when the PC has one."""
    safe = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return f'<lang langid="409">{safe}</lang>'


def speech_form(text, english):
    """(text, flags) for ISpVoice::Speak: goes on at once (1) and cuts off what is being said (2). On an English Windows plain text
    (16); on another one XML (8), to ask for an English voice. Windows' XML reader raises an error inside for every sentence and
    deals with it itself (seen on the owner's PC, 23 Dec 2026): harmless, but not needed on an English Windows."""
    return (text, 1 | 2 | 16) if english else (for_windows(text), 1 | 2 | 8)


class _WindowsSpeech:
    """Windows' own speech (SAPI, part of every Windows). Used from one thread only: the first call sets it up."""
    SPEAK, SET_RATE, SET_VOLUME = 20, 28, 30          # places in the ISpVoice table (sapi.h)

    def __init__(self):
        self.voice = None

    def _call(self, place, kind, *values):
        import ctypes
        table = ctypes.cast(self.voice, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        hr = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *kind)(table[place])(self.voice, *values)
        if hr < 0:
            raise OSError(f"Windows' speech said no (0x{hr & 0xFFFFFFFF:08X})")

    def __call__(self, text, volume):
        import ctypes
        if self.voice is None:
            class GUID(ctypes.Structure):
                _fields_ = [("a", ctypes.c_uint32), ("b", ctypes.c_uint16), ("c", ctypes.c_uint16), ("d", ctypes.c_ubyte * 8)]
            cls = GUID(0x96749377, 0x3391, 0x11D2, (ctypes.c_ubyte * 8)(0x9E, 0xE3, 0x00, 0xC0, 0x4F, 0x79, 0x73, 0x96))
            iid = GUID(0x6C44DF74, 0x72B9, 0x4992, (ctypes.c_ubyte * 8)(0xA1, 0xEC, 0xEF, 0x99, 0x6E, 0x04, 0x22, 0xD4))
            ole, out = ctypes.WinDLL("ole32"), ctypes.c_void_p()
            ole.CoInitializeEx(None, 0)
            hr = ole.CoCreateInstance(ctypes.byref(cls), None, 23, ctypes.byref(iid), ctypes.byref(out))
            if hr < 0 or not out.value:
                raise OSError(f"Windows' speech isn't there (0x{hr & 0xFFFFFFFF:08X})")
            self.voice = out
            self.english = ctypes.WinDLL("kernel32").GetUserDefaultUILanguage() & 0x3FF == 9
            self._call(self.SET_RATE, (ctypes.c_long,), 2)                   # a bit faster than normal: the next click waits for it
        self._call(self.SET_VOLUME, (ctypes.c_ushort,), max(0, min(100, int(volume))))
        words, flags = speech_form(text, self.english)
        self._call(self.SPEAK, (ctypes.c_wchar_p, ctypes.c_ulong, ctypes.c_void_p), words, flags, None)


class _MacSpeech:
    def __init__(self):
        self.p = None

    def __call__(self, text, volume):
        if self.p is not None and self.p.poll() is None:
            self.p.terminate()
        self.p = subprocess.Popen(["say", "-r", "210", f"[[volm {max(0, min(100, int(volume))) / 100:.2f}]] {text}"])


class _LinuxSpeech:
    """What the desktop has: speech-dispatcher (spd-say, part of most) or espeak-ng. The first one that works stays."""

    def __init__(self, run=subprocess.run, start=subprocess.Popen, which=shutil.which):
        self.run, self.start, self.which = run, start, which
        self.p, self.broken = None, set()

    def __call__(self, text, volume):
        volume = max(0, min(100, int(volume)))
        if self.p is not None and self.p.poll() is None:
            self.p.terminate()
        self.p = None
        if self.which("spd-say") and "spd-say" not in self.broken:
            self.run(["spd-say", "-C"], timeout=5, capture_output=True)                       # the sentence before
            r = self.run(["spd-say", "-N", "Rolls of Exile", "-l", "en", "-r", "20", "-i", str(volume * 2 - 100), "--", text],
                         timeout=10, capture_output=True)
            if r.returncode == 0:
                return
            self.broken.add("spd-say")
        for name in ("espeak-ng", "espeak"):
            if self.which(name):
                self.p = self.start([name, "-v", "en", "-s", "190", "-a", str(volume), "--", text],
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                return
        raise OSError("there is no voice on this computer. Install speech-dispatcher or espeak-ng with your package manager.")


def system_speech():
    return _WindowsSpeech() if IS_WIN else _MacSpeech() if IS_MAC else _LinuxSpeech() if sys.platform.startswith("linux") else None


class Voice:
    """Says short sentences in the background. The newest one counts: it cuts off the one before. Never raises; .problem says why
    nothing was heard."""

    def __init__(self, engine="system"):
        self.engine = system_speech() if engine == "system" else engine
        self.problem = "" if self.engine else "No speech on this system."
        self.q, self.worker = queue.Queue(), None

    def say(self, text, volume=100):
        if not self.engine or not text or int(volume) <= 0:
            return False
        if self.worker is None:
            self.worker = threading.Thread(target=self._run, daemon=True)
            self.worker.start()
        self.q.put((text, volume))
        return True

    def _run(self):
        while True:
            job, n = self.q.get(), 1
            while not self.q.empty():
                job, n = self.q.get(), n + 1
            try:
                self.engine(*job)
                self.problem = ""
            except Exception as e:
                self.problem = f"The voice didn't work: {e}"
            for _ in range(n):
                self.q.task_done()

    def wait(self):
        self.q.join()


# ---------------------------------------------------------------------------------------------------------------
# hearing the player's own copy key (Windows)
# ---------------------------------------------------------------------------------------------------------------
def key_down(vk):
    """Is this key held right now?"""
    import ctypes
    return bool(ctypes.windll.user32.GetAsyncKeyState(vk) & 0x8000)


def is_folder(u, hwnd):
    """A folder window? The game's own folder in Documents has the game's name, and so has its window."""
    import ctypes
    kind = ctypes.create_unicode_buffer(64)
    u.GetClassNameW(ctypes.c_void_p(hwnd), kind, 64)
    return kind.value == "CabinetWClass"


def is_game(title, kind):
    """The game's own window, by its title and its kind (Windows' class name)? Kakao's version may write something behind the name. A browser, a folder and other programs that show something about the
    game have its name in their title, too: "Path of Exile 2 on Steam - Google Chrome"."""
    title = title.strip().lower()
    if not title.startswith("path of exile 2") or kind in ("CabinetWClass", "MozillaWindowClass") or kind.startswith("Chrome_WidgetWin"):
        return False
    return not re.search(r"\s[-|\u2013\u2014]\s|:", title)


def game_there():
    """Is the game's window open, in front or not? False also when that can't be told."""
    if not IS_WIN:
        return False
    try:
        import ctypes
        from ctypes import wintypes as T
        u, found = ctypes.WinDLL("user32"), []
        u.IsWindowVisible.argtypes, u.GetWindowTextW.argtypes, u.GetClassNameW.argtypes = [T.HWND], [T.HWND, T.LPWSTR, ctypes.c_int], [T.HWND, T.LPWSTR, ctypes.c_int]
        kind = ctypes.WINFUNCTYPE(T.BOOL, T.HWND, T.LPARAM)

        def each(h, _x):
            title, cls = ctypes.create_unicode_buffer(200), ctypes.create_unicode_buffer(64)
            if u.IsWindowVisible(h) and u.GetWindowTextW(h, title, 200) and u.GetClassNameW(h, cls, 64) and is_game(title.value, cls.value):
                found.append(h)
            return not found
        u.EnumWindows.argtypes = [kind, T.LPARAM]
        u.EnumWindows(kind(each), 0)
        return bool(found)
    except Exception:
        return False


def own_in_front():
    """Is one of this app's own windows the one the player is in? False also when that can't be told."""
    if not IS_WIN:
        return False
    try:
        import ctypes
        import os
        from ctypes import wintypes as T
        u, pid = ctypes.WinDLL("user32"), T.DWORD()
        u.GetForegroundWindow.restype, u.GetWindowThreadProcessId.argtypes = T.HWND, [T.HWND, ctypes.POINTER(T.DWORD)]
        u.GetWindowThreadProcessId(u.GetForegroundWindow(), ctypes.byref(pid))
        return pid.value == os.getpid()
    except Exception:
        return False


def game_in_front():
    """Is Path of Exile 2 the window the player is in?"""
    if not IS_WIN:
        return False
    try:
        import ctypes
        from ctypes import wintypes as T
        u = ctypes.WinDLL("user32")
        u.GetForegroundWindow.restype = T.HWND
        u.GetWindowTextW.argtypes = [T.HWND, T.LPWSTR, ctypes.c_int]
        title, kind, hwnd = ctypes.create_unicode_buffer(200), ctypes.create_unicode_buffer(64), u.GetForegroundWindow()
        u.GetWindowTextW(hwnd, title, 200)
        u.GetClassNameW(ctypes.c_void_p(hwnd), kind, 64)
        return is_game(title.value, kind.value)
    except Exception:
        return False


def clip_count():
    """How often the clipboard has changed. This doesn't read what is on it."""
    import ctypes
    return ctypes.windll.user32.GetClipboardSequenceNumber()
