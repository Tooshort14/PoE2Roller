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
print(f"{ok} checks passed")
