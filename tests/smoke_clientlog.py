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
check(LG.nice_area("MapCrypt_NoBoss") == "Crypt No Boss" and LG.is_map("MapEpitaph") and not LG.is_map("HideoutShrine"), "names")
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
print(f"{ok} checks passed")
