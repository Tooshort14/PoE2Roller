"""
Reads Path of Exile 2's log file (logs/Client.txt; Kakao's version: logs/KakaoClient.txt) as the game writes it: area
changes, map runs, deaths, level-ups, whispers (buy requests), trades. Reading the log is read-only and never touches the game.

Line formats, checked against a real PoE2 1.0 Client.txt (2026-12-17):
  ... [DEBUG Client 2448] Generating level 79 area "MapEpitaph" with seed 2612942605
  ... [INFO Client 2448] [SCENE] Set Source [Twisted Hideout]
  ... [INFO Client 2448] : Name has been slain.
  ... [INFO Client 2448] : Name (Ritualist) is now level 94
  ... [INFO Client 2448] @From <GUILD> Name: Hi, I would like to buy your X, Base listed for 1 divine in ...
  ... [INFO Client 2448] : Trade accepted.   /  : Trade cancelled.  /  : AFK mode is now ON. ...
In a game in another language only the areas are the same (a player's Korean log, 25 Dec 2026): "Generating level 79 area" and
"[SCENE] Set Source [버드나무]". What starts with ": " and the whispers are in the game's language.
"""
import csv
import os
import re
import time

import poe2_desktop as DK

# Where the game is when nobody chose another folder. Kakao's version (Korea) has a launcher and names of its own: C:\Kakaogames\Path of Exile2 on a player's PC
# (25 Dec 2026) and in Kakao's notices, without a space before the 2; C:\Daum Games until June 2026
FOLDERS = (r"C:\Program Files (x86)\Steam\steamapps\common\Path of Exile 2", r"C:\Program Files (x86)\Grinding Gear Games\Path of Exile 2",
           r"C:\Program Files\Steam\steamapps\common\Path of Exile 2", r"C:\Program Files\Grinding Gear Games\Path of Exile 2",
           r"C:\Kakaogames\Path of Exile2", r"C:\Kakaogames\Path of Exile 2", r"C:\Daum Games\Path of Exile2", r"C:\Daum Games\Path of Exile 2")
NAMES = ("Client.txt", "KakaoClient.txt")

_STAMP = re.compile(r"^(\d{4}/\d\d/\d\d \d\d:\d\d:\d\d)\s+\d+\s+\S+\s+\[\w+ Client \d+\]\s?(.*)$")
_AREA = re.compile(r'^Generating level (\d+) area "([^"]+)" with seed (\d+)')
_SCENE = re.compile(r"^\[SCENE\] Set Source \[(.+)\]$")
_SLAIN = re.compile(r"^: (\S+) has been slain\.$")
_LEVEL = re.compile(r"^: (\S+) \(([^)]+)\) is now level (\d+)$")
_WHISPER = re.compile(r"^@(From|To) (?:<([^>]*)> )?([^:]+): (.*)$")
_JOINED = re.compile(r"^: (\S+) has (joined|left) the area\.$")
_BUY = re.compile(r"(?:Hi, )?I would like to buy your (.+?)(?: listed for ([\d.,]+) (.+?))? in ([^(.]+)"
                  r"(?:\(stash tab \"(.*?)\"; position: left (\d+), top (\d+)\))?", re.I)
_BULK = re.compile(r"(?:Hi, )?I'd like to buy your ([\d.,]+) (.+?) for my ([\d.,]+) (.+?) in (.+?)\.?$", re.I)


def find_log(custom="", folders=None):
    """The game's log file, or "". custom: the player's own choice, always first. Of several the one written last: that's the game played now (Steam's version and
    Kakao's can both be there). folders: where the game can be, else where the launchers put it and the usual places."""
    if custom and os.path.isfile(custom):
        return custom
    logs = (os.path.join(f, "logs", name) for f in (DK.game_folders() + list(FOLDERS) if folders is None else folders) for name in NAMES)
    return max([p for p in logs if os.path.isfile(p)] + list(DK.game_logs()), key=os.path.getmtime, default="")


def parse_line(line):
    """One log line -> an event dict, or None for lines we don't use."""
    m = _STAMP.match(line.rstrip("\r\n"))
    if not m:
        return None
    when, rest = m.group(1), m.group(2)
    ev = None
    a = _AREA.match(rest)
    if a:
        ev = {"type": "area", "level": int(a.group(1)), "area": a.group(2), "seed": a.group(3)}
    elif _SCENE.match(rest):
        name = _SCENE.match(rest).group(1)
        if name != "(null)":
            ev = {"type": "scene", "name": name}
    elif _SLAIN.match(rest):
        ev = {"type": "slain", "who": _SLAIN.match(rest).group(1)}
    elif _LEVEL.match(rest):
        g = _LEVEL.match(rest)
        ev = {"type": "level", "who": g.group(1), "cls": g.group(2), "level": int(g.group(3))}
    elif _WHISPER.match(rest):
        g = _WHISPER.match(rest)
        ev = {"type": "whisper_in" if g.group(1) == "From" else "whisper_out", "guild": g.group(2) or "",
              "who": g.group(3).strip(), "msg": g.group(4)}
        buy = parse_buy(g.group(4))
        if buy:
            ev["buy"] = buy
    elif _JOINED.match(rest):
        g = _JOINED.match(rest)
        ev = {"type": g.group(2), "who": g.group(1)}
    elif rest.startswith(": Trade accepted"):
        ev = {"type": "trade_accepted"}
    elif rest.startswith(": Trade cancelled"):
        ev = {"type": "trade_cancelled"}
    elif rest.startswith(": AFK mode is now"):
        ev = {"type": "afk", "on": "ON" in rest[:24]}
    if ev:
        ev["time"] = when
    return ev


def parse_buy(msg):
    """A trade-site buy message -> {item, amount, currency, league, tab, left, top, bulk} or None."""
    b = _BULK.search(msg or "")
    if b:
        return {"item": f"{b.group(1)} {b.group(2)}", "amount": b.group(3), "currency": b.group(4),
                "league": b.group(5), "tab": "", "left": None, "top": None, "bulk": True}
    m = _BUY.search(msg or "")
    if not m:
        return None
    return {"item": m.group(1), "amount": m.group(2) or "", "currency": m.group(3) or "", "league": m.group(4).strip(),
            "tab": m.group(5) or "", "left": int(m.group(6)) if m.group(6) else None,
            "top": int(m.group(7)) if m.group(7) else None, "bulk": False}


def is_map(area):
    a = area or ""
    return a.startswith("Map") and not a.startswith("MapDevice")


def is_safe(area):
    """Hideouts and towns: where a map run pauses or ends."""
    a = (area or "").lower()
    return a.startswith("hideout") or a.endswith("_town") or "town" in a or a.startswith("kingsmarch")


class LogTail:
    """Follows the log from its current end: poll() returns the new complete lines. Survives the file being
    replaced or truncated."""

    def __init__(self, path, from_start=False):
        self.path, self.pos, self.buf = path, 0, ""
        try:
            self.pos = 0 if from_start else os.path.getsize(path)
        except OSError:
            self.pos = 0

    def poll(self, max_bytes=2_000_000):
        try:
            size = os.path.getsize(self.path)
        except OSError:
            return []
        if size < self.pos:
            self.pos, self.buf = 0, ""
        if size == self.pos:
            return []
        with open(self.path, "rb") as f:
            f.seek(self.pos)
            data = f.read(min(max_bytes, size - self.pos))
        self.pos += len(data)
        text = self.buf + data.decode("utf-8", errors="replace")
        lines = text.split("\n")
        self.buf = lines.pop()
        return [l.rstrip("\r") for l in lines]     # Windows ends lines with \r\n


def nice_area(code):
    """'MapEpitaph' -> 'Epitaph', 'MapCrypt_NoBoss' -> 'Crypt No Boss'."""
    s = re.sub(r"^Map", "", code or "")
    s = s.replace("_", " ")
    return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", s).strip() or code


MAP_FIELDS = ("start", "area", "level", "seed", "minutes", "deaths", "entries")


class MapTracker:
    """Map runs from area events. A run starts on entering a map area with a new seed, time counts while in
    it (portals back in continue it), and it ends when a different map starts. Deaths while in the map count."""

    def __init__(self, folder=None, clock=None):
        self.folder = folder
        self.clock = clock or time.time
        self.cur = None             # the run in progress
        self.inside = False
        self.entered = 0.0
        self.done = []
        self.session_start = self.clock()

    def _close(self):
        if not self.cur:
            return None
        if self.inside:
            self.cur["secs"] += self.clock() - self.entered
            self.inside = False
        run, self.cur = self.cur, None
        run["minutes"] = round(run["secs"] / 60, 2)
        self.done.append(run)
        self._save(run)
        return run

    def feed(self, ev):
        """Returns ("start"|"end"|"death", run) or None."""
        t = ev.get("type")
        if t == "area":
            area, seed = ev["area"], ev["seed"]
            if is_map(area):
                if self.cur and self.cur["seed"] == seed:
                    if not self.inside:
                        self.inside, self.entered = True, self.clock()
                        self.cur["entries"] += 1
                    return None
                ended = self._close()
                self.cur = {"start": ev.get("time") or time.strftime("%Y/%m/%d %H:%M:%S"), "area": area,
                            "name": nice_area(area), "level": ev["level"], "seed": seed, "secs": 0.0,
                            "deaths": 0, "entries": 1}
                self.inside, self.entered = True, self.clock()
                return ("start", self.cur)
            if self.cur and self.inside:
                self.cur["secs"] += self.clock() - self.entered
                self.inside = False
            return None
        if t == "slain" and self.cur and self.inside:
            self.cur["deaths"] += 1
            return ("death", self.cur)
        return None

    def current_secs(self):
        if not self.cur:
            return 0.0
        return self.cur["secs"] + ((self.clock() - self.entered) if self.inside else 0.0)

    def stats(self):
        runs = self.done + ([dict(self.cur, secs=self.current_secs())] if self.cur else [])
        if not runs:
            return {"maps": 0, "avg_min": 0, "deaths": 0, "per_hour": 0}
        hours = max((self.clock() - self.session_start) / 3600, 1e-6)
        return {"maps": len(runs), "avg_min": sum(r["secs"] for r in runs) / 60 / len(runs),
                "deaths": sum(r["deaths"] for r in runs), "per_hour": len(self.done) / hours}

    def _save(self, run):
        if not self.folder:
            return
        path = os.path.join(self.folder, "maps.csv")
        new = not os.path.exists(path)
        try:
            with open(path, "a", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=MAP_FIELDS)
                if new:
                    w.writeheader()
                w.writerow({k: run.get(k, "") for k in MAP_FIELDS})
        except OSError:
            pass


def history(folder, limit=500):
    path = os.path.join(folder, "maps.csv")
    if not os.path.exists(path):
        return []
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    return rows[-limit:]
