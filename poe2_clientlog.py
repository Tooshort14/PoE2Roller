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
In a game in another language the areas are the same (a player's Korean log, 25 Dec 2026): "Generating level 79 area", then
"[SCENE] Set Source [버드나무]". What starts with ": " and the whispers are in the game's language:
- level-ups and the word before a whisper: the game's own texts, from Exiled Exchange 2's client_strings.js (MIT, made from the game's files).
- a buyer's message: as the trade site writes it, in the seller's language (Awakened PoE Trade's client-log.ts has all of them).
- a death: nobody has the line for sure. For Korean three wordings go around; until one was really seen, the number of deaths is unknown.
- a finished trade: only known in English.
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
_SLAIN = re.compile(r"^: (\S+?)(?: has been slain| has committed suicide|(?:님이|이\(가\)) ?(?:사망했습니다|살해당했습니다|스스로 목숨을 끊었습니다|자살했습니다))\.?$")
LEVELS = {"English": " is now level #", "Deutsch": " ist jetzt Stufe #", "Français": " vient de passer au niveau #", "Español": " es ahora nivel #",
          "Português": " chegou ao nível #", "Русский": " достигает # уровня", "日本語": "は現在レベル#です", "한국어": "의 레벨이 #이(가) 되었습니다",
          "繁體中文": " 現在等級 #", "ไทย": " ขึ้นเลเวล # แล้ว"}
_LEVEL = re.compile(r"^: (\S+?) ?[(（]([^)）]+)[)）](?:" + "|".join(re.escape(x).replace(r"\#", r"(\d+)") for x in LEVELS.values()) + r")\.?$")
_FROM = ("From", "Von", "De", "От кого", "差出人", "수신", "來自", "จาก")
_TO = ("To", "An", "À", "Para", "Кому", "宛先", "발신", "向", "ถึง")
_WHISPER = re.compile(rf"^@({'|'.join(_FROM + _TO)}) (?:<([^>]*)> )?([^:]+): (.*)$")
_JOINED = re.compile(r"^: (\S+) has (joined|left) the area\.$")
_BUY = re.compile(r"(?:Hi, )?I would like to buy your (.+?)(?: listed for ([\d.,]+) (.+?))? in ([^(.]+)"
                  r"(?:\(stash tab \"(.*?)\"; position: left (\d+), top (\d+)\))?", re.I)
# the same in the other languages
_BUYS = [re.compile(p) for p in (
    r'안녕하세요, (?P<league>.+?)(?:\(보관함 탭 "(?P<tab>.*)", 위치: 왼쪽 (?P<left>\d+), 상단 (?P<top>\d+)\))?에 (?:(?P<price>.+?)\(으\)로 )?올려놓은 (?P<item>.+?)\(을\)를 구매하고 싶습니다',
    r"Hi, ich möchte '(?P<item>.+?)' zum angebotenen Preis von (?P<price>.+?) in der (?P<league>.+?)-Liga kaufen"
    r'(?: \(Truhenfach "(?P<tab>.*)"; Position: (?P<left>\d+) von links, (?P<top>\d+) von oben\))?',
    r"Bonjour, je souhaiterais t'acheter (?P<item>.+?) pour (?P<price>.+?) dans la ligue (?P<league>[^(]+)"
    r'(?:\(onglet de réserve "(?P<tab>.*)" ; (?P<left>\d+)e en partant de la gauche, (?P<top>\d+)e en partant du haut\))?',
    r'Hola, quisiera comprar tu (?P<item>.+?) listado por (?P<price>.+?) en (?P<league>[^(]+)(?:\(pestaña de alijo "(?P<tab>.*)"; posición: izquierda ?(?P<left>\d+), arriba (?P<top>\d+)\))?',
    r'Olá, eu gostaria de comprar o seu item (?P<item>.+?) listado por (?P<price>.+?) na (?P<league>[^(]+)(?:\(aba do baú: "(?P<tab>.*)"; posição: esquerda (?P<left>\d+), topo (?P<top>\d+)\))?',
    r'Здравствуйте, хочу купить у вас (?P<item>.+?) за (?P<price>.+?) в лиге (?P<league>[^(]+)(?:\(секция "(?P<tab>.*)"; позиция: (?P<left>\d+) столбец, (?P<top>\d+) ряд\))?',
    r'こんにちは、(?P<league>.+?) リーグで (?P<price>.+?) で売っている、あなたの (?P<item>.+?) を購入したいです(?: \(スタッシュタブ "(?P<tab>.*)"; 位置: 左から (?P<left>\d+), 上から (?P<top>\d+)\))?',
    r'你好，我想購買 (?P<item>.+?) 標價 (?P<price>.+?) 在 (?P<league>[^(]+)(?:\(倉庫頁 "(?P<tab>.*)"; 位置: 左 (?P<left>\d+), 上 (?P<top>\d+)\))?',
    r'สวัสดี, เราต้องการจะชื้อของคุณ (?P<item>.+?) ใน ราคา (?P<price>.+?) ใน (?P<league>[^(]+)(?:\(stash tab "(?P<tab>.*)"; ตำแหน่ง: ซ้าย (?P<left>\d+), บน (?P<top>\d+)\))?')]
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
        who, cls, *level = _LEVEL.match(rest).groups()
        ev = {"type": "level", "who": who, "cls": cls, **next({"level": int(n), "lang": lang} for lang, n in zip(LEVELS, level) if n)}
    elif _WHISPER.match(rest):
        g = _WHISPER.match(rest)
        ev = {"type": "whisper_in" if g.group(1) in _FROM else "whisper_out", "guild": g.group(2) or "",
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


def last_scene(path, most=300_000):
    """The last area the log names, as the game writes it there, or "": it tells the game's language before a new line comes. most: bytes from the end."""
    try:
        with open(path, "rb") as f:
            f.seek(max(0, os.path.getsize(path) - most))
            lines = f.read().decode("utf-8", errors="replace").split("\n")
    except OSError:
        return ""
    return next((ev["name"] for ev in map(parse_line, reversed(lines)) if ev and ev["type"] == "scene"), "")


def parse_buy(msg):
    """A trade-site buy message -> {item, amount, currency, league, tab, left, top, bulk} or None."""
    b = _BULK.search(msg or "")
    if b:
        return {"item": f"{b.group(1)} {b.group(2)}", "amount": b.group(3), "currency": b.group(4),
                "league": b.group(5), "tab": "", "left": None, "top": None, "bulk": True}
    m = _BUY.search(msg or "")
    if not m:
        m = next(filter(None, (p.search(msg or "") for p in _BUYS)), None)
        if not m:
            return None
        price = re.match(r"([\d.,]+)\s*(.+)$", m["price"] or "")
        return {"item": m["item"], "amount": price[1] if price else "", "currency": price[2] if price else m["price"] or "", "league": m["league"].strip(),
                "tab": m["tab"] or "", "left": int(m["left"]) if m["left"] else None, "top": int(m["top"]) if m["top"] else None, "bulk": False}
    return {"item": m.group(1), "amount": m.group(2) or "", "currency": m.group(3) or "", "league": m.group(4).strip(),
            "tab": m.group(5) or "", "left": int(m.group(6)) if m.group(6) else None,
            "top": int(m.group(7)) if m.group(7) else None, "bulk": False}


def is_map(area):
    """A map of its own, opened from the Atlas. The Realmgate (MapLeaguePortal) is only a way to the bosses."""
    a = area or ""
    return a.startswith("Map") and not a.startswith(("MapDevice", "MapLeaguePortal"))


def is_safe(area):
    """Hideouts, towns and the leagues' hubs: the clock of a map stands still there."""
    a = (area or "").lower()
    return not is_map(area) and (a == "chayulaleague" or any(x in a for x in ("hideout", "town", "hub", "kingsmarch", "leagueportal", "recruit")))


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


# The maps whose code isn't their name, by the game's own list of areas (world_areas.json, game 1.0). Six were otherwise in the owner's log of December 2026: the log is right. (Of 50 maps
# in it 44 were as in the list.) While the game runs its own words count, see MapTracker._scene
_NAMES = dict(x.split("=") for x in """
HideoutFarmlands_Claimable=Farmlands Hideout|HideoutPrison_Claimable=Prison Hideout|HideoutShoreline_Claimable=Shoreline Hideout|
HideoutFelled_Claimable=Felled Hideout|HideoutLimestone_Claimable=Limestone Hideout|HideoutShrine_Claimable=Shrine Hideout|
HideoutCanal_Claimable=Canal Hideout|HideoutEstate_Claimable=Estate Hideout|HideoutGardens_Claimable=Gardens Hideout|
HideoutRooftop_Claimable=Rooftop Hideout|HideoutJungle_Claimable=Jungle Hideout|VoidReliquary=The Reliquary Vault|
KingdomsEdge=Deserted|Savanna=Savannah|VaalFoundry=Molten Vault|VaalFactory=The Assembly|PrecursorTowerDesert=Precursor Tower|
PrecursorTowerForest=Precursor Tower|PrecursorTowerGrass=Precursor Tower|PrecursorTowerMountain=Precursor Tower|
PrecursorTowerSwamp=Precursor Tower|SwampTower=Sinking Spire|Ghetto=Ghetto|SevenWaters=Confluence|CavernCity=Sacred Reservoir|
OrbalasCrossing=Orbala's Crossing|Monument=The Monument|Mezzanine=Decay|VaalVault=Sealed Vault|Septic=Epitaph|Excavation=Digsite|
BirdColony=Colony|Cabaret=Seepage|Cloister=Hidden Grotto|Domicile=Bastille|UrbanPark=Riverhold|Suburb=Necropolis|Overlook=Vaal City|Wharf=Port|Plaza=Decay|
UniqueUntaintedParadise=Untainted Paradise|UniqueVault=Vaults of Kamasa|UniqueCastaway=Castaway|UniqueMegalith=The Ezomyte Megaliths|
UniqueLake=The Fractured Lake|UniqueSelenite=The Silent Cave|UniqueMerchant01_Chimeral=Merchant's Campsite|
UniqueMerchant01_Oasis=Jado's Campsite|UniqueMerchant01_Sandswept=Merchant's Campsite|UniqueMerchant02_Crimson=Merchant's Campsite|
UniqueMerchant02_Farmland=Merchant's Campsite|HildaCampsite=Hilda's Campsite|UniqueMerchant03_Beach=Moment of Zen|
UniqueMerchant03_Tropical=Moment of Zen|UniqueMerchant03_Raft=Moment of Zen|UniqueMerchant04_PirateShip=The Voyage|
UniqueMerchant05=Guidance on the Peaks|UniqueMerchant06=Hushed Sanctuary|UniqueWildwood=The Viridian Wildwood|UniqueFreight=Freight|
UberBoss_IronCitadel=The Iron Citadel|UberBoss_CopperCitadel=The Copper Citadel|UberBoss_StoneCitadel=The Stone Citadel|
UberBoss_JadeCitadel=The Jade Isles|UberBoss_Monolith=The Burning Monolith|UberBoss_FallenStar=Ruins of Kingsmarch|
UberBoss_Delirium=The Withered Willow|UberBoss_Ritual=Caer Tarth|UberBoss_Divinity=The Origin Tower|
UberBoss_IronCitadel_Quest=Western Enigma Chamber|UberBoss_CopperCitadel_Quest=The Copper Citadel|
UberBoss_StoneCitadel_Quest=Eastern Enigma Chamber|Mothersoul_Male=The Patriarch Halls|Mothersoul_Female=The Matriarch Halls|
Mothersoul_Male_Quest=The Patriarch Halls|Mothersoul_Female_Quest=The Matriarch Halls|UniqueReactor_01=Western Gateway|
UniqueReactor_02=Ancient Gateway|UniqueReactor_03=Eastern Gateway|UniqueReactor_04=Site of the Chosen|
UniqueInitialTower=Precursor Tower""".replace("\n", "").split("|"))


def nice_area(code):
    """The map's name: 'MapEpitaph' -> 'Epitaph', 'MapGhetto' -> 'Blooming Field'. One that isn't in the list by its code: 'MapSpiderWoods' -> 'Spider Woods'."""
    s = re.sub(r"^Map|_NoBoss$", "", code or "")          # (a map without a boss has the same name: 33 of them in a real log)
    if s.strip("_") in _NAMES:
        return _NAMES[s.strip("_")]
    s = s.replace("_", " ")
    return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", s).strip() or code


MAP_FIELDS = ("start", "area", "level", "seed", "minutes", "deaths", "entries", "name")          # name: as the game wrote it (from 0.24.0 on; older files have no title for it)


class MapTracker:
    """Map runs from area events. A run starts on entering a map area with a new seed, time counts while in it (portals back in continue it) and
    in the areas entered from it (Abyssal Depths, Lost Temple), and it ends when a different map starts or the app is closed. Deaths in there count."""

    def __init__(self, folder=None, clock=None):
        self.folder = folder
        self.clock = clock or time.time
        self.cur = None             # the run in progress
        self.inside = False
        self.entered = 0.0
        self.done = []
        self.first = self.gone_at = None    # when the first map was entered; when the game was closed
        self.away = 0.0             # how long the game was closed since the first map
        self.words = 0              # over 0: the names in the log are the English ones, under 0: they aren't
        self.area = ""              # the area that is being loaded: the next [SCENE] line has its name
        self.seen_death = False     # a death was read, so its line is known

    @property
    def foreign(self):
        """The game isn't in English."""
        return self.words < 0

    @property
    def deaths_known(self):
        """In English, and in another language once the app has read a death: then its line is the one the app looks for."""
        return self.seen_death or not self.foreign

    def language(self, name):
        """The game's language, when the app knows it: from an item or a level-up."""
        self.words = 3 if name == "English" else -3

    def _scene(self, name):
        """The name of the place he comes to, in the game's language. Other letters say enough. Else it's compared with the English name; one alone can be a map that the
        app doesn't know yet, or a name that is the same in both."""
        area, self.area = self.area, ""
        if self.cur and self.inside and area == self.cur["area"]:
            self.cur["name"] = name
        if any(c.isalpha() and ord(c) > 0x24F for c in name):       # no Latin letters
            self.language("")
        elif is_map(area) or area.startswith("Hideout"):
            english = name == nice_area(area) if is_map(area) else name.endswith("Hideout")
            self.words = max(-3, min(3, self.words + (1 if english else -1)))

    def _played(self):
        """Seconds since he entered the first map, without the time the game was closed."""
        now = self.clock()
        return now - self.first - self.away - (now - self.gone_at if self.gone_at is not None else 0) if self.first is not None else 0.0

    def _pause(self, at=None):
        """The clock of the map stops, now or at an earlier moment."""
        if self.cur and self.inside:
            self.cur["secs"] += max(0.0, (self.clock() if at is None else at) - self.entered)
        self.inside = False

    def close(self):
        """Ends the run in progress and writes it: a different map started, or the app is being closed."""
        if not self.cur:
            return None
        self._pause()
        run, self.cur = self.cur, None
        run["minutes"] = round(run["secs"] / 60, 2)
        self.done.append(run)
        self._save(run)
        return run

    def feed(self, ev):
        """Returns ("start"|"death", run) or None."""
        t = ev.get("type")
        if t == "gone":                                      # the game was closed (at: when it was last seen), or the log is switched off
            self._pause(ev.get("at"))
            if self.gone_at is None:
                self.gone_at = max(self.first or 0, min(self.clock(), ev.get("at", self.clock())))
            return None
        if t == "scene":
            self._scene(ev["name"])
        elif t == "level" and ev.get("lang"):
            self.language(ev["lang"])
        if t == "area":
            area, seed = ev["area"], ev["seed"]
            self.area = area
            if self.gone_at is not None:                     # the game is open again
                self.away, self.gone_at = self.away + self.clock() - self.gone_at if self.first is not None else 0.0, None
            if is_map(area):
                if self.cur and self.cur["seed"] == seed:
                    if not self.inside:
                        self.inside, self.entered = True, self.clock()
                        self.cur["entries"] += 1
                    return None
                self.close()
                self.cur = {"start": ev.get("time") or time.strftime("%Y/%m/%d %H:%M:%S"), "area": area,
                            "name": nice_area(area), "level": ev["level"], "seed": seed, "secs": 0.0,
                            "deaths": 0, "entries": 1}
                self.inside, self.entered = True, self.clock()
                self.first = self.entered if self.first is None else self.first
                self.cur["after"] = self._played()
                return ("start", self.cur)
            if is_safe(area) or self.cur and ev["level"] < self.cur["level"]:         # an area inside a map has at least the level of the map
                self._pause()
            return None
        self.seen_death = self.seen_death or t == "slain"
        if t == "slain" and self.cur and self.inside:
            self.cur["deaths"] += 1
            return ("death", self.cur)
        return None

    def current_secs(self):
        if not self.cur:
            return 0.0
        return self.cur["secs"] + ((self.clock() - self.entered) if self.inside else 0.0)

    def stats(self):
        """This session. The average time and the maps per hour go by the maps that are over: from the first one's start to the start of the one in progress. None while
        none is over. deaths: None when the app can't count them (deaths_known)."""
        key = lambda r: (r["area"], r["seed"])                # yours, a friend's and yours again are two maps
        runs = self.done + ([self.cur] if self.cur else [])
        over = [r for r in self.done if not self.cur or key(r) != key(self.cur)]
        n, hours = len({key(r) for r in over}), (self.cur["after"] if self.cur else self._played()) / 3600
        return {"maps": len({key(r) for r in runs}), "avg_min": sum(r["secs"] for r in over) / 60 / n if n else None, "per_hour": n / hours if n and hours > 0 else None,
                "deaths": sum(r["deaths"] for r in runs) if self.deaths_known else None}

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
                w.writerow({k: run.get(k, "") if k != "deaths" or self.deaths_known else "" for k in MAP_FIELDS})
        except OSError:
            pass


def history(folder, limit=500):
    """The last map runs, the newest at the end. A map that went on after the app was started again has two lines with the same seed: they are one map. What one
    of the lines doesn't know (deaths) isn't known for the map."""
    path = os.path.join(folder, "maps.csv")
    if not os.path.exists(path):
        return []
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    out, by = [], {}
    for r in rows:
        r["name"] = r.get("name") or next(iter(r.pop(None, ())), "") or nice_area(r.get("area"))
        first = by.setdefault((r.get("area"), r.get("seed")), r) if r.get("seed") else r
        if first is r:
            out.append(r)
            continue
        for k in ("minutes", "deaths", "entries"):
            try:
                first[k] = f"{float(first[k]) + float(r[k]):.2f}".rstrip("0").rstrip(".") if first[k] and r[k] else ""
            except (KeyError, TypeError, ValueError):
                pass
    return out[-limit:]
