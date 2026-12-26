# Client.txt reading without the game. Run: python tests/smoke_clientlog.py
import os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import poe2_clientlog as LG
ok = 0
def check(c, msg):
    global ok
    if not c:
        print("FAIL", msg); sys.exit(1)
    ok += 1
P = "2026/12/17 06:40:43 3360671 2caa05ff [DEBUG Client 2448] "
I = "2026/12/17 06:40:43 3360671 2caa05ff [INFO Client 2448] "
e = LG.parse_line(P + 'Generating level 79 area "MapEpitaph" with seed 2612942605')
check(e == {"type": "area", "level": 79, "area": "MapEpitaph", "seed": "2612942605", "time": "2026/12/17 06:40:43"}, "area")
check(LG.parse_line(I + "[SCENE] Set Source [Twisted Hideout]")["name"] == "Twisted Hideout", "scene")
check(LG.parse_line(I + "[SCENE] Set Source [(null)]") is None, "null scene ignored")
check(LG.parse_line(I + ": TOUCHMYBOTTY has been slain.")["who"] == "TOUCHMYBOTTY", "slain")
lv = LG.parse_line(I + ": Bricked (Ritualist) is now level 94")
check(lv["level"] == 94 and lv["cls"] == "Ritualist", "level")
w = LG.parse_line(I + '@From <GG> Buyer_One: Hi, I would like to buy your Golem Nail, Emerald Ring listed for 1 divine in Conquerors of Wraeclast (stash tab "~price"; position: left 3, top 5)')
check(w["type"] == "whisper_in" and w["who"] == "Buyer_One" and w["guild"] == "GG", "whisper from")
b = w["buy"]
check(b["item"] == "Golem Nail, Emerald Ring" and b["amount"] == "1" and b["currency"] == "divine"
      and b["league"] == "Conquerors of Wraeclast" and b["tab"] == "~price" and (b["left"], b["top"]) == (3, 5), "buy parsed")
b2 = LG.parse_buy("Hi, I would like to buy your Rapture Eye, Ruby in Standard.")
check(b2 and b2["item"] == "Rapture Eye, Ruby" and b2["amount"] == "" and b2["league"] == "Standard", "buy without price")
bulk = LG.parse_buy("Hi, I'd like to buy your 10 Chaos Orb for my 1 Divine Orb in Conquerors of Wraeclast.")
check(bulk["bulk"] and bulk["item"] == "10 Chaos Orb" and bulk["amount"] == "1" and bulk["currency"] == "Divine Orb", "bulk buy")
check(LG.parse_line(I + "@From Pal: hey there").get("buy") is None, "chat is not a buy")
check(LG.parse_line(I + "@To Seller: hi")["type"] == "whisper_out", "whisper to")
check(LG.parse_line(I + ": Trade accepted.")["type"] == "trade_accepted" and LG.parse_line(I + ": AFK mode is now ON. Autoreply \"x\"")["on"], "trade/afk")
check(LG.parse_line("random text") is None, "junk ignored")
check(LG.nice_area("MapCrypt_NoBoss") == "Crypt" and LG.is_map("MapEpitaph") and not LG.is_map("HideoutShrine"), "names")
# tail
d = tempfile.mkdtemp(); f = os.path.join(d, "Client.txt")
open(f, "w").write("old line\n")
t = LG.LogTail(f)
open(f, "a").write(I + ": A has been slain.\n" + I + ": partial")
got = t.poll()
check(len(got) == 1 and "slain" in got[0], "tail gives only new complete lines")
open(f, "a").write(" line\n")
check(t.poll() == [I + ": partial line"], "partial line completed")
open(f, "w").write("x\n")
check(t.poll() == ["x"], "truncated file read again")
open(f, "ab").write(I.encode() + b"@From Pal: hi\r\n")
check(t.poll() == [I + "@From Pal: hi"], "Windows line ends stripped")
# map tracker
clock = [1000.0]
m = LG.MapTracker(d, clock=lambda: clock[0])
area = lambda a, s: {"type": "area", "area": a, "seed": s, "level": 79, "time": "t"}
check(m.feed(area("MapEpitaph", "1"))[0] == "start", "map starts")
clock[0] += 120; m.feed(area("HideoutShrine", "1"))
clock[0] += 300; m.feed(area("MapEpitaph", "1"))        # back through the portal: same map
clock[0] += 60; check(m.feed({"type": "slain", "who": "me"})[0] == "death", "death counted")
clock[0] += 30; m.feed(area("MapCrypt", "2"))
check(len(m.done) == 1 and abs(m.done[0]["secs"] - 210) < 1e-6 and m.done[0]["deaths"] == 1 and m.done[0]["entries"] == 2, "time only inside, portals continue")
check(LG.history(d)[0]["area"] == "MapEpitaph", "saved to maps.csv")
st = m.stats(); check(st["maps"] == 2 and st["deaths"] == 1, "stats")

# ---------------------------------------------------------------- what until 0.23.0 made the times wrong. The last map was never written, and a night with the game closed counted as map time
def run(folder=None, at=0.0):
    now = [at]; return LG.MapTracker(folder, clock=lambda: now[0]), now
d3 = tempfile.mkdtemp(); m, now = run(d3)
m.feed(area("MapEpitaph", "1")); now[0] += 240; m.close(); m.close()
check([(r["area"], r["minutes"]) for r in LG.history(d3)] == [("MapEpitaph", "4.0")] and m.cur is None, ("the app is closed: the map is written, once", LG.history(d3)))
m, now = run(); m.feed(area("MapEpitaph", "1")); now[0] += 240; m.feed({"type": "gone"}); now[0] += 9 * 3600
check(m.current_secs() == 240 and not m.inside, ("the game is closed in the map: its clock stops", m.current_secs()))
m.feed({"type": "gone"}); m.feed(area("MapEpitaph", "1")); now[0] += 60; check(m.current_secs() == 300 and m.cur["entries"] == 2, "back in the same map: it goes on")
now[0] += 8 * 3600; m.feed({"type": "gone", "at": now[0] - 8 * 3600 + 30}); check(m.current_secs() == 330, ("the PC slept: up to when it was last awake", m.current_secs()))
m.feed({"type": "gone", "at": 0}); check(m.current_secs() == 330, "never less")
# areas inside a map belong to it, with their time and their deaths; a hideout, a town and a league's hub don't
for side in ("Abyss_Depths1", "Abyss_Boss1", "ExpeditionSubArea_Cavern", "IncursionTemplePresent", "ChayulaLeague_Tower"):
    m, now = run(); m.feed(area("MapEpitaph", "1")); now[0] += 240; m.feed(area(side, "5")); now[0] += 180; m.feed({"type": "slain", "who": "Me"}); m.feed(area("MapEpitaph", "1")); now[0] += 60
    check((m.current_secs(), m.cur["deaths"], m.cur["entries"]) == (480, 1, 1), (side, m.current_secs(), m.cur))
for hub in ("HideoutFelled", "G_Endgame_Town", "G1_town", "Abyss_Hub", "IncursionHubEndgame", "ChayulaLeague", "MapLeaguePortal", "PlayerAtlasHideout", "Conquerors_Endgame_Recruit"):
    m, now = run(); m.feed(area("MapEpitaph", "1")); now[0] += 240; m.feed(area(hub, "5")); now[0] += 600; check(m.current_secs() == 240 and m.cur["area"] == "MapEpitaph", (hub, m.current_secs(), m.cur))
    m.feed({"type": "slain", "who": "Me"}); check(m.cur["deaths"] == 0, hub)
m, now = run(); m.feed(area("MapEpitaph", "1")); now[0] += 60; m.feed(dict(area("G1_4", "5"), level=9)); now[0] += 600; check(m.current_secs() == 60, "an area of a lower level is no part of the map")
m.feed(area("Abyss_Depths1", "5")); now[0] += 60; check(m.current_secs() == 60, "and from outside nothing is")
# the app was started again in the middle of a map: two lines, one map
d4 = tempfile.mkdtemp()
for part, dead in ((120, 1), (180, 2)):
    m, now = run(d4); m.feed(area("MapEpitaph", "1")); now[0] += part; [m.feed({"type": "slain", "who": "Me"}) for _ in range(dead)]; m.close()
m, now = run(d4); m.feed(area("MapEpitaph", "2")); now[0] += 60; m.close()
got = [(r["area"], r["minutes"], r["deaths"], r["entries"]) for r in LG.history(d4)]; check(got == [("MapEpitaph", "5", "3", "2"), ("MapEpitaph", "1.0", "0", "1")], got)
open(os.path.join(d4, "maps.csv"), "a").write("t,MapCrypt,79,9,1.5,,1\nt,MapCrypt,79,9,1.5,2,1\nt,MapMire,79,,2,0,1\nt,MapMire,79,,3,0,1\nt,MapSump,79,4,x,0,1\nt,MapSump,79,4,1,0,1\n")
got = [(r["area"], r["minutes"], r["deaths"], r["entries"]) for r in LG.history(d4)][2:]
check(got[0] == ("MapCrypt", "3", "", "2") and [g[1] for g in got[1:3]] == ["2", "3"] and got[3][0] == "MapSump" and len(got) == 4, ("unknown deaths stay unknown; without a seed nothing is put together; a damaged number is no crash", got))
check(len(LG.history(d4, 2)) == 2 and LG.history(d4, 2)[-1]["area"] == "MapSump", "the last ones")
m, now = run(); [m.feed(area(*x)) for x in (("MapEpitaph", "1"), ("MapCrypt", "2"), ("MapEpitaph", "1"))]; now[0] += 600; check(m.stats()["maps"] == 2 and m.stats()["avg_min"] == 0, ("yours, a friend's, yours again: two maps, and only the friend's is over", m.stats()))
# the average and the maps per hour go by the maps that are over, from the first one on (until 0.23.0 the one just entered pulled the average down, 6:00 became 3:02, and five idle
# hours before the first map made 1.6 maps per hour of 10)
m, now = run(); st = m.stats(); check((st["maps"], st["avg_min"], st["per_hour"], st["deaths"]) == (0, None, None, 0), ("nothing yet: not 0", st))
now[0] += 5 * 3600; m.feed(area("MapEpitaph", "1")); now[0] += 330; check((m.stats()["maps"], m.stats()["avg_min"], m.stats()["per_hour"]) == (1, None, None), ("the first one isn't over", m.stats()))
for i in range(2, 12):
    m.feed(area("HideoutFelled", "5")); now[0] += 30; m.feed(area("MapCrypt", str(i))); check((m.stats()["avg_min"], round(m.stats()["per_hour"], 6)) == (5.5, 10), ("one every 6 minutes", i, m.stats())); now[0] += 330
    check((m.stats()["avg_min"], round(m.stats()["per_hour"], 6)) == (5.5, 10), ("it stays while he plays the next one", i, m.stats()))
m.feed({"type": "gone"}); now[0] += 9 * 3600; check(round(m.stats()["per_hour"], 6) == 10, ("the game was closed for a night", m.stats()))
m.feed(area("HideoutFelled", "5")); now[0] += 30; m.feed(area("MapCrypt", "50")); check(round(m.stats()["per_hour"], 6) == 10 and m.stats()["maps"] == 12, ("and on the next day it goes on", m.stats()))
m.close(); check(round(m.stats()["per_hour"], 3) == round(12 * 60 / 66, 3), ("the app is closed right then: that one counts too", m.stats()))
# the names: the game's own, not the code
check([LG.nice_area(c) for c in ("MapWillow", "MapVaalFoundry", "MapUberBoss_JadeCitadel", "MapHideoutFelled_Claimable", "MapPrecursorTowerSwamp", "MapSpring_", "MapNewLeague_Thing")]
      == ["Willow", "Molten Vault", "The Jade Isles", "Felled Hideout", "Precursor Tower", "Spring", "New League Thing"], "names")
# as in the owner's log (December 2026, and April 2025 for the ones without a boss)
for code, name in dict(MapUrbanPark="Riverhold", MapMausoleum="Mausoleum", MapSuburb="Necropolis", MapKingdomsEdge="Deserted", MapGhetto="Ghetto", MapOverlook="Vaal City", MapVaalFactory="The Assembly", MapUniqueInitialTower="Precursor Tower",
                       MapSavanna="Savannah", MapUniqueReactor_02="Ancient Gateway", Map_HildaCampsite="Hilda's Campsite", MapCrypt_NoBoss="Crypt", MapSwampTower_NoBoss="Sinking Spire", MapSavanna_NoBoss="Savannah").items():
    check(LG.nice_area(code) == name, (code, LG.nice_area(code)))
# the game's own word for the place counts, in its language: in the card and in the history, also in a file from before 0.24.0, which has no title for it
d5 = tempfile.mkdtemp(); open(os.path.join(d5, "maps.csv"), "w", encoding="utf-8").write("start,area,level,seed,minutes,deaths,entries\nt,MapCrypt,79,1,2.5,0,1\n")
m, now = run(d5); m.feed(area("MapWillow", "7")); check(m.cur["name"] == "Willow", "until the game says it"); m.feed({"type": "scene", "name": "버드나무"}); now[0] += 60; m.feed(area("Abyss_Depths1", "5")); m.feed({"type": "scene", "name": "심연"})
check(m.cur["name"] == "버드나무", ("the name of an area inside it isn't the map's", m.cur)); m.feed(area("HideoutFelled", "5")); m.feed({"type": "scene", "name": "은신처"}); check(m.cur["name"] == "버드나무", m.cur); m.close()
check([(r["name"], r["area"], r["minutes"]) for r in LG.history(d5)] == [("Crypt", "MapCrypt", "2.5"), ("버드나무", "MapWillow", "1.0")], LG.history(d5))
d6 = tempfile.mkdtemp(); m, now = run(d6); m.feed(area("MapWillow", "7")); m.feed({"type": "scene", "name": "Weidenhain"}); m.close(); check(LG.history(d6)[0]["name"] == "Weidenhain" and open(os.path.join(d6, "maps.csv"), encoding="utf-8").readline().strip().endswith(",name"), "a new file has the title")

# ---------------------------------------------------------------- where the game's log is: Kakao's version (Korea) has its own folder and calls the file KakaoClient.txt
import time
import poe2_desktop as DK
check(r"C:\Kakaogames\Path of Exile2" in LG.FOLDERS and "KakaoClient.txt" in LG.NAMES and len(set(LG.FOLDERS)) == len(LG.FOLDERS) == 8, "as on a player's PC (25 Dec 2026)")
for folder in (r"C:\Kakaogames\Path of Exile 2", r"C:\Daum Games\Path of Exile2", r"C:\Daum Games\Path of Exile 2", r"C:\Program Files (x86)\Steam\steamapps\common\Path of Exile 2",
               r"C:\Program Files (x86)\Grinding Gear Games\Path of Exile 2", r"C:\Program Files\Steam\steamapps\common\Path of Exile 2", r"C:\Program Files\Grinding Gear Games\Path of Exile 2"):
    check(folder in LG.FOLDERS, folder)
keep = DK.game_logs, DK.game_folders; DK.game_logs = DK.game_folders = lambda *a: []                    # this computer's own don't count here
def put(folder, name, ago=0):
    p = os.path.join(folder, "logs", name); os.makedirs(os.path.dirname(p), exist_ok=True); open(p, "w").write("x\n"); os.utime(p, (time.time() - ago,) * 2); return p
steam, korea = tempfile.mkdtemp(), tempfile.mkdtemp()
check(LG.find_log(folders=[steam, korea]) == "" == LG.find_log("/not/there.txt", [steam, korea]), "no game here")
old = put(steam, "Client.txt", ago=9999); check(LG.find_log(folders=[steam, korea]) == old, "Steam's")
now = put(korea, "KakaoClient.txt", ago=50); check(LG.find_log(folders=[korea]) == now, "Kakao's name")
check(LG.find_log(folders=[steam, korea]) == now == LG.find_log(folders=[korea, steam]), "both: the game played now, not the one from last year")
put(korea, "Client.txt", ago=5000); check(LG.find_log(folders=[steam, korea]) == now, "both names in one folder: the one the game writes to")
check(LG.find_log(old, [steam, korea]) == old and LG.find_log("/gone.txt", [steam, korea]) == now, "the player's own choice first, as long as it is there")
DK.game_folders = lambda *a: [korea]; check(LG.find_log() == now or os.name == "nt", "where the launcher put it, on any drive")
DK.game_logs, DK.game_folders = keep

# ---------------------------------------------------------------- the log of a Korean game: areas are the same words in every language, the rest isn't. (Lines of my own in the form of a player's file, 25 Dec 2026)
ko = [P + 'Generating level 79 area "MapWillow" with seed 3890620702', I + "[SCENE] Set Source [버드나무]", P + 'Generating level 65 area "HideoutShoreline" with seed 1',
      I + ": 아이템 적용 실패: 아이템에 속성 부여를 추가할 공간이 없습니다.", I + "#아무개: Hi, I would like to buy your Topaz Ring listed for 1 divine in Standard", I + "$아무개: 신성한 오브 팝니다"]
got = [LG.parse_line(l) for l in ko]
check([g and g["type"] for g in got] == ["area", "scene", "area", None, None, None] and (got[0]["area"], got[0]["level"], got[1]["name"]) == ("MapWillow", 79, "버드나무"), got)
k = LG.MapTracker(None, clock=lambda: clock[0])
check(k.feed(got[0])[0] == "start" and k.cur["name"] == "Willow", "a map run starts"); clock[0] += 60; k.feed(got[2])
check(not k.inside and k.cur["secs"] == 60, "and stands still in the hideout")

# ---------------------------------------------------------------- the other languages: whispers and level-ups in the game's own words, a buyer's message as the trade site writes it
LINES = {"한국어": ("@수신 ", "@발신 ", ": Me (의식술사)의 레벨이 94이(가) 되었습니다"), "Deutsch": ("@Von ", "@An ", ": Me (Ritualist) ist jetzt Stufe 94"),
         "Français": ("@De ", "@À ", ": Me (Ritualiste) vient de passer au niveau 94."), "Español": ("@De ", "@Para ", ": Me (Ritualista) es ahora nivel 94"),
         "Português": ("@De ", "@Para ", ": Me (Ritualista) chegou ao nível 94"), "Русский": ("@От кого ", "@Кому ", ": Me (Ритуалист) достигает 94 уровня"),
         "日本語": ("@差出人 ", "@宛先 ", ": Me (リチュアリスト)は現在レベル94です"), "繁體中文": ("@來自 ", "@向 ", ": Me (祭儀師) 現在等級 94"), "ไทย": ("@จาก ", "@ถึง ", ": Me (Ritualist) ขึ้นเลเวล 94 แล้ว")}
BUYS = {"한국어": '안녕하세요, Standard(보관함 탭 "~price", 위치: 왼쪽 3, 상단 5)에 1 divine(으)로 올려놓은 Golem Nail(을)를 구매하고 싶습니다',
        "Deutsch": 'Hi, ich möchte \'Golem Nail\' zum angebotenen Preis von 1 divine in der Standard-Liga kaufen (Truhenfach "~price"; Position: 3 von links, 5 von oben)',
        "Français": 'Bonjour, je souhaiterais t\'acheter Golem Nail pour 1 divine dans la ligue Standard (onglet de réserve "~price" ; 3e en partant de la gauche, 5e en partant du haut)',
        "Español": 'Hola, quisiera comprar tu Golem Nail listado por 1 divine en Standard (pestaña de alijo "~price"; posición: izquierda3, arriba 5)',
        "Português": 'Olá, eu gostaria de comprar o seu item Golem Nail listado por 1 divine na Standard (aba do baú: "~price"; posição: esquerda 3, topo 5)',
        "Русский": 'Здравствуйте, хочу купить у вас Golem Nail за 1 divine в лиге Standard (секция "~price"; позиция: 3 столбец, 5 ряд)',
        "日本語": 'こんにちは、Standard リーグで 1 divine で売っている、あなたの Golem Nail を購入したいです (スタッシュタブ "~price"; 位置: 左から 3, 上から 5)',
        "繁體中文": '你好，我想購買 Golem Nail 標價 1 divine 在 Standard (倉庫頁 "~price"; 位置: 左 3, 上 5)',
        "ไทย": 'สวัสดี, เราต้องการจะชื้อของคุณ Golem Nail ใน ราคา 1 divine ใน Standard (stash tab "~price"; ตำแหน่ง: ซ้าย 3, บน 5)'}
check(set(LINES) == set(BUYS) == set(LG.LEVELS) - {"English"}, "all nine")
for lang, (come, go, up) in LINES.items():
    e = LG.parse_line(I + come + "<길드 X> Buyer_One: " + BUYS[lang])
    check(e and (e["type"], e["who"], e["guild"]) == ("whisper_in", "Buyer_One", "길드 X"), (lang, "a whisper", e))
    check(e["buy"] == {"item": "Golem Nail", "amount": "1", "currency": "divine", "league": "Standard", "tab": "~price", "left": 3, "top": 5, "bulk": False}, (lang, "what they want to buy", e.get("buy")))
    e = LG.parse_line(I + go + "Seller: 안녕"); check(e and (e["type"], e["who"], e["msg"]) == ("whisper_out", "Seller", "안녕"), (lang, "one of your own", e))
    e = LG.parse_line(I + up); check(e and (e["type"], e["who"], e["level"]) == ("level", "Me", 94), (lang, "a level", e))
check(LG.parse_buy('안녕하세요, 정복자(보관함 탭 "팔 것 (3)", 위치: 왼쪽 12, 상단 1)에 10 신성한 오브(으)로 올려놓은 골렘 손톱 에메랄드 반지(을)를 구매하고 싶습니다 급해요!')
      == {"item": "골렘 손톱 에메랄드 반지", "amount": "10", "currency": "신성한 오브", "league": "정복자", "tab": "팔 것 (3)", "left": 12, "top": 1, "bulk": False}, "Korean names, and a word added")
check(LG.parse_buy("안녕하세요, 파티 하실래요?") is None and LG.parse_line(I + "@수신 Pal: 안녕하세요").get("buy") is None, "a hello is no buyer")
# the seller's language decides the message: an English whisper in a Korean game is a buyer, too
e = LG.parse_line(I + "@수신 Buyer: Hi, I would like to buy your Golem Nail listed for 1 divine in Standard"); check(e["buy"]["item"] == "Golem Nail", e)

# ---------------------------------------------------------------- deaths: in English known; in another language no source has the line for sure. Until one is seen the number is unknown, never 0
for text, who in ((": Me has been slain.", "Me"), (": Me has committed suicide.", "Me"), (": 아무개님이 사망했습니다.", "아무개"), (": 아무개님이 살해당했습니다.", "아무개"), (": 아무개님이 스스로 목숨을 끊었습니다.", "아무개")):
    e = LG.parse_line(I + text); check(e and (e["type"], e["who"]) == ("slain", who), (text, e))
check(LG.parse_line(I + "#아무개: 님이 사망했습니다") is None and LG.parse_line(I + "%아무개: X님이 사망했습니다.") is None, "chat about a death is no death")
d2 = tempfile.mkdtemp(); k = LG.MapTracker(d2, clock=lambda: clock[0])
check(k.deaths_known and k.stats()["deaths"] == 0, "English until something says otherwise")
k.feed(LG.parse_line(I + "[SCENE] Set Source [버드나무]")); check(not k.deaths_known, "a place with a Korean name: a Korean game")
k.feed(area("MapWillow", "7")); check(k.stats()["deaths"] is None, k.stats())
k.feed(area("MapCrypt", "8")); check(LG.history(d2)[0]["deaths"] == "", ("the list says nothing instead of 0", LG.history(d2)))
k.feed(LG.parse_line(I + ": Me님이 사망했습니다.")); check(k.deaths_known and k.stats()["deaths"] == 1, "one was read, so the app knows that line: from now on it counts")
k.feed(area("MapEpitaph", "9")); check(LG.history(d2)[1]["deaths"] == "1", LG.history(d2))
k = LG.MapTracker(None); k.language("Deutsch"); check(not k.deaths_known, "said by the app: from the last copied item"); k.language("English"); check(k.deaths_known, "and back")
# a game in a language with Latin letters: the names of the places and the level-ups say it before any item is copied (a German game had "0 deaths" until 0.23.0)
D = I.replace("INFO", "DEBUG"); gen = lambda code: D + f'Generating level 79 area "{code}" with seed 5'
def heard(*lines):
    k = LG.MapTracker(None)
    for x in lines:
        e = LG.parse_line(x); k.feed(e) if e else None
    return k.deaths_known, k.stats()["deaths"]
place = lambda code, name: (gen(code), I + f"[SCENE] Set Source [{name}]")
check(heard(*place("HideoutFelled", "Gefällter Unterschlupf")) == (False, None), "a hideout with another name")
check(heard(*place("MapWillow", "Weidenhain"), I + ": Me wurde getötet.") == (False, None) and heard(*place("MapWillow", "Saules")) == (False, None), "a map with another name")
for name in ("Willow", "(null)"): check(heard(*place("MapWillow", name), I + ": Me has been slain.") == (True, 1) and heard(*place("MapWillow", name)) == (True, 0), ("an English one", name))
check(heard(I + "[SCENE] Set Source [Act 1]", *place("HideoutCelestialNebula", "Celestial Nebula Hideout"), *place("MapNextLeague_Thing", "The Dreaming Isle"), *place("MapUniqueOasis_New", "Mirage")) == (False, None), "two names that nobody knows after one that is English: not sure")
check(heard(*place("HideoutFelled", "Felled Hideout"), *place("MapNextLeague_Thing", "The Dreaming Isle")) == (True, 0), "a new map in an English game")
check(heard(*place("HideoutFelled", "Felled Hideout"), *place("MapOasis", "Oasis"), *place("MapWillow", "Sauce"), *place("MapCrypt", "Cripta"), *place("MapMire", "Lodazal")) == (False, None), "some names are the same in Spanish")
for lang, text in LG.LEVELS.items():
    e = LG.parse_line(I + ": Me (Ritualist)" + text.replace("#", "94")); check((e["type"], e["level"], e["lang"]) == ("level", 94, lang), (lang, e))
    check(heard(I + ": Me (Ritualist)" + text.replace("#", "94"))[0] == (lang == "English"), ("a level-up", lang))
check(heard(*place("MapWillow", "Weidenhain"), I + ": Me has been slain.") == (True, 1), "a death it can read: that's the line it looks for")
print(f"{ok} checks passed")
