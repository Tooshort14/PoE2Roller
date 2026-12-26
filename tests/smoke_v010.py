# v0.10.0 pieces without the game: craft log, alerts, problem report, keeper search, market prices, F7, materials.
# Run: python tests/smoke_v010.py
import os, sys, json, tempfile, io, urllib.error
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import poe2_craftlog as CL, poe2_alerts as AL, poe2_tools as TL, poe2_trade as TR
ok = []
def check(c, what):
    assert c, what; ok.append(what)

# ---- craft log ----
d = tempfile.mkdtemp(prefix="p2r-")
log = CL.CraftLog(d)
B = 'Item Class: Bows\nRarity: Rare\nDoom Song\nWarmonger Bow\n--------\nItem Level: 82\n--------\n'
P1 = '{ Prefix Modifier "Heavy" (Tier: 6) — Damage }\n80% increased Physical Damage\n'
HIT = '{ Prefix Modifier "Merciless" (Tier: 1) — Damage }\n175% increased Physical Damage\n'
S1 = '{ Suffix Modifier "of Renown" (Tier: 2) — Speed }\n15% increased Attack Speed\n'
log.start_run("Chaos spam", "Bows", "Warmonger Bow", "T1 phys", 1, 120.0)
log.roll("Chaos spam", "Chaos Orb", B + P1 + S1, B + HIT + S1)
log.roll("Chaos spam", "Chaos Orb", B + HIT + S1, B + HIT + S1, changed=False)
log.end_run("MATCH FOUND", 1)
log.start_run("Chaos spam", "Bows", "Warmonger Bow", "T1 phys", 1, 100.0)
for _ in range(3):
    log.roll("Chaos spam", "Chaos Orb", B + P1, B + S1)
log.end_run("STOPPED", 0)
log.start_run("Chaos spam", "Bows", "", "T1 phys", 1, 50)
log.end_run("STOPPED", 0)                       # nothing used: no row
runs = log.runs()
check(len(runs) == 2 and runs[0]["uses"] == "1" and runs[1]["uses"] == "3", "runs logged with their uses: not the click the game missed")
rolls = log.rolls()
check(len(rolls) == 5 and rolls[0]["added"] == "P|Merciless|1" and rolls[1]["changed"] == "0",
      "rolls: added mods and unchanged rolls")
sm = CL.summary(runs)
check(len(sm) == 1 and sm[0]["runs"] == 2 and sm[0]["hits"] == 1 and sm[0]["uses"] == 4 and sm[0]["per_hit"] == 4.0
      and sm[0]["estimate"] == 110.0, "summary: real uses per hit vs average estimate")
mc = CL.mod_counts(rolls)
check(mc[("Bows", "Prefix", "Merciless", "1")] == 1 and mc[("Bows", "Suffix", "of Renown", "2")] == 3, "mod counts")
check(CL.mods_of('{ Fractured Prefix Modifier "Merciless" (Tier: 1) — x }') == [("Prefix", "Merciless", 1)],
      "fractured headers read")
# the averages (found 23 Dec 2026): an item that had the stats already is no craft of 0 orbs, and "Stop at" is part of the goal
log.start_run("Chaos spam", "Bows", "", "T1 phys", 1, 50)
log.end_run("MATCH FOUND", 1)
check(len(log.runs()) == 2, "a finished item under the position: nothing was crafted, so no row")
old_row = dict(runs[0], uses="0", hits="1")
check(CL.summary(runs + [old_row])[0]["per_hit"] == 4.0, "rows like that from older versions don't count either")
two = [dict(runs[0], goal="T1 phys + T1 speed", need="1", uses="20", hits="1")] * 5 + [dict(runs[0], goal="T1 phys + T1 speed", need="2", uses="300", hits="0")]
rows = {g["goal"]: (g["runs"], g["per_hit"]) for g in CL.summary(two)}
check(rows == {"T1 phys + T1 speed (stop at 1)": (5, 20.0), "T1 phys + T1 speed (stop at 2)": (1, None)}, rows)
log.enabled = False
log.roll("x", "y", B, B)
check(len(log.rolls()) == 5, "logging off writes nothing")
log.clear()
check(log.runs() == [] and log.rolls() == [], "clear")

# ---- alerts ----
check(AL.event_of("t", "MATCH FOUND", "") == "hit" and AL.event_of("t", "DONE", "", 2) == "hit", "hit events")
check(AL.event_of("t", "STOPPED", "Stopped by you after 3") is None, "no alert when you stop it")
check(AL.event_of("t", "STOPPED", "Out of Chaos") == "end" and AL.event_of("t", "DRY RUN DONE", "") is None,
      "stop events; dry runs quiet")
check(AL.wanted("hit", "Hits only") and not AL.wanted("end", "Hits only") and AL.wanted("end", "Hits and stops"),
      "alert setting")
check(AL.valid_webhook("https://discord.com/api/webhooks/1/abc") and not AL.valid_webhook("https://evil.com/x"),
      "only Discord webhooks")
# text from other players (the item in a whisper) is only ever data: PowerShell also takes the curly quotes as the end of a text
import base64, re
NASTY = "Ring\u2019 + (6*7) + \u2018x ' \u201a \u201b \u201c \u201d \" ` $(6*7) \r\n; 6*7 #"
code = AL.toast_script("Buyer: " + NASTY, NASTY, AL.APP_ID)
check(code.isascii() and "6*7" not in code and not re.search("[\u2018-\u201f]", code), ("a stranger's words never stand in the program", code))
check(base64.b64encode(("Buyer: " + NASTY).encode()).decode() in code and base64.b64encode(NASTY.encode()).decode() in code, "the note still says all of it")
if sys.platform.startswith("win"):                                     # the release build runs this on Windows, with the real PowerShell
    import subprocess
    r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-EncodedCommand", base64.b64encode((
        "[Console]::OutputEncoding = [Text.Encoding]::ASCII\n[Console]::Write([Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes(" + AL.ps_text(NASTY) + ")))"
        ).encode("utf-16-le")).decode()], capture_output=True, text=True, timeout=60)
    check(base64.b64decode(r.stdout.strip()).decode() == NASTY, ("PowerShell reads it back word for word and runs none of it", r.stdout, r.stderr[-300:]))
ran = []
AL.mac_note("Buyer: x\\", '" & (do shell script "date") & "', run=lambda cmd, **k: ran.append(cmd))
check(ran and "date" not in ran[0][2] and ran[0][-2:] == ["Buyer: x\\", '" & (do shell script "date") & "'], ("a Mac gets the words beside the program too", ran))
sent = []
AL.urllib.request.urlopen, keep = (lambda req, **k: sent.append(json.loads(req.data)) or __import__("io").BytesIO()), AL.urllib.request.urlopen
AL._discord("https://discord.com/api/webhooks/1/a", "Buyer: @everyone", "hi"); AL.urllib.request.urlopen = keep
check(sent and sent[0].get("allowed_mentions") == {"parse": []}, ("a stranger's words can't ping your Discord", sent))
ps2 = AL.toast_script("t", "x", AL.APP_ID)
check(f"CreateToastNotifier({AL.ps_text('RollsOfExile.Alerts')})" in ps2 and "'SETTING=' + $notifier.Setting" in ps2,
      "notification sent under the program's own name, and Windows' setting printed")
check(AL.toast_problem("SETTING=Enabled\n") == "" and AL.toast_problem("") == "", "no problem when Windows takes it")
check("switched off for Rolls of Exile" in AL.toast_problem("SETTING=DisabledForApplication"),
      "says when Windows has the program's notifications off")
check("switched off" in AL.toast_problem("SETTING=DisabledForUser") and
      "Odd" in AL.toast_problem("SETTING=Odd"), "other Windows settings named")
heard = []
AL._safe(lambda: "Windows has notifications switched off", report=heard.append)
def boom():
    raise OSError("no powershell")
boom.label = "Windows notification"
AL._safe(boom, report=heard.append)
AL._safe(lambda: "", report=heard.append)
check(heard == ["Windows has notifications switched off", "Windows notification alert failed: no powershell"],
      "alert problems reported, never raised")
sent = []
AL._bg = lambda fn, *a, report=None: sent.append(fn.__name__)
AL.send("hit", "t", "x", sound=True, toast=False, webhook="")
check(sent == ["_sound"], "only the chosen alerts fire")


# ---- uniques in the item check and price check (live text from the game, 1.0) ----
import poe2_affixes as AX
UNI = ("Item Class: Boots\r\nRarity: Unique\r\nBushwhack\r\nLizardscale Boots\r\n--------\r\nEvasion Rating: 182 "
       "(augmented)\r\n--------\r\nRequires: Level 33, 45 Dex\r\n--------\r\nSockets: S \r\n--------\r\nItem Level: 74"
       "\r\n--------\r\n+13% to Chaos Resistance (rune)\r\n--------\r\n{ Unique Modifier — Speed }\n25(15-25)% increased "
       "Movement Speed\r\n{ Unique Modifier — Evasion }\n54(50-80)% increased Evasion Rating\r\n{ Unique Modifier — "
       "Attribute }\n+20(10-20) to Dexterity\r\n{ Unique Modifier — Physical }\nPhysical Damage is Pinning — Unscalable "
       "Value\r\n--------\r\nBanished for his tragic failure,\r\nErian learned to hunt to survive.\r\n--------\r\n"
       "Corrupted\r\n")
ui = AX.parse_item(UNI)
check(ui["described"] and not ui["advanced"] and not ui["blocks"], "unique headers: descriptions on, no tiers")
check([b["label"] for b in ui["other"]] == ["Speed", "Evasion", "Attribute", "Physical"]
      and ui["other"][0]["lines"] == ["25(15-25)% increased Movement Speed"], "unique mods read with their labels")
check(AX.roll_quality(["25(15-25)% x"]) == 1.0 and abs(AX.roll_quality(["54(50-80)% x"]) - 4 / 30) < 1e-9
      and AX.roll_quality(["Physical Damage is Pinning"]) is None
      and AX.roll_quality(["Adds 10(8-12) to 20(18-22) x"]) == 0.5, "roll quality")
check(AX.plain_line("+20(10-20) to Dexterity") == "+20 to Dexterity", "plain line")
check(not any("Unique Modifier" in l for l in ui["lines"]), "headers never read as mod lines")
UIDX = TR.StatIndex(TR.parse_stats({"result": [{"id": "explicit", "entries": [
    {"id": "explicit.stat_2250533757", "text": "#% increased Movement Speed", "type": "explicit"},
    {"id": "explicit.stat_3261801346", "text": "+# to Dexterity", "type": "explicit"}]}]}))
uq, uused, uskip = TR.build_query(UNI, UIDX, 90)
check(uq["query"].get("name") == "Bushwhack" and uq["query"].get("type") == "Lizardscale Boots",
      "a unique is searched by its name and base")
uf = {f["id"]: f.get("value", {}).get("min") for f in uq["query"]["stats"][0]["filters"]}
check(uf == {"explicit.stat_2250533757": 22, "explicit.stat_3261801346": 18}
      and "Physical Damage is Pinning" in uskip and not any("rune" in l for l in uused + uskip),
      "unique stats at 90% of the roll; the rune line left out")

# ---- problem report ----
rp = TL.problem_report({"Version": "x"}, {}, [], "Rarity: Rare\r\nName\r\n--------\r\n")
check("\r" not in rp.split("Last item:")[1] and "Rarity: Rare\nName" in rp, "report item text has plain line breaks")

rep = TL.problem_report({"Version": "0.10.0"}, {"alert_discord": "https://discord.com/api/webhooks/SECRET",
                                                "orb_x": 5, "pl_pos": "x" * 400}, [f"l{i}" for i in range(300)],
                        "Rarity: Rare")
check("SECRET" not in rep and "alert_discord" not in rep, "webhook never in a report")
check("orb_x = 5" in rep and "l299" in rep and "l149" not in rep and "(400 characters)" in rep,
      "report: settings, last 150 log lines, long values cut")
# it's pasted on a public page: his account and his name in Windows aren't in it, wherever they stand
rep = TL.problem_report({"Data folder": "C:\\Users\\Jane Doe\\AppData\\Roaming\\RollsOfExile"},
                        {"shop_account": "SomeName#1234", "own_file": "C:/Users/jane doe/Desktop/My Build.xml", "client_log": "D:\\Games\\Path of Exile 2\\logs\\Client.txt",
                         "pl_pos": json.dumps({"file": "C:\\Users\\Jane Doe\\x.png"})},
                        ["My shop: 12 items of somename#1234", "Read /home/jane/games/log.txt and /Users/jane/x"], "Rarity: Rare")
check("somename" not in rep.lower() and "jane" not in rep.lower() and "doe" not in rep.lower(), rep)
check("AppData\\Roaming\\RollsOfExile" in rep and "Desktop/My Build.xml" in rep and "D:\\Games\\Path of Exile 2\\logs" in rep and "My shop: 12 items of" in rep and "/games/log.txt" in rep, ("what helps to find the problem stays", rep))
u = TL.issue_url("Problem in 0.10.0: ", "What happened:\n")
check(u.startswith("https://github.com/Tooshort14/RollsOfExile/issues/new?title=Problem") and "%0A" in u, "issue link")

# ---- keeper search ----
rows = [{"keep": True, "name": "Doom Song", "t1": 1, "t2": 0}, {"keep": True, "name": "Grim Bane", "t1": 2, "t2": 1},
        {"keep": False, "name": "Bad Thing", "t1": 0, "t2": 0}]
t, cov, tot = TL.keeper_search(rows)
check(t == '"grim bane|doom song"' and (cov, tot) == (2, 2), "keeper search text, best first")
check(TL.keeper_search(rows, 14)[0] == '"grim bane"', "keeper search respects the length limit")

# ---- materials (1.0.0.5 names) ----
check(TL.FORGE_MATERIALS["Weapons"][3] == "Sanguar Resin" and TL.FORGE_MATERIALS["Armour"][3] == "Sanguar Thread"
      and TL.FORGE_MATERIALS["Jewellery"][3] == "Sanguar Oil", "Forgemark material names")

# ---- market prices ----
check(TR.tier_line("(75-79)% increased Physical Damage / +(175-200) to Accuracy Rating") ==
      ["75% increased Physical Damage", "+175 to Accuracy Rating"], "tier lines at the lowest roll")
check(TR.to_chaos({"amount": 2, "currency": "divine"}, 12, 33.4, {}) == 24 and
      abs(TR.to_chaos({"amount": 334, "currency": "exalted"}, 12, 33.4, {}) - 10) < 1e-9 and
      TR.to_chaos({"amount": 1, "currency": "odd"}, 12, 33.4, {}) is None, "prices to Chaos")
RAW = {"result": [{"id": "explicit", "entries": [
    {"id": "explicit.stat_1509134228", "text": "#% increased Physical Damage", "type": "explicit"},
    {"id": "explicit.stat_210067635", "text": "#% increased Attack Speed (Local)", "type": "explicit"},
    {"id": "explicit.stat_587431675", "text": "#% increased Critical Hit Chance", "type": "explicit"},
    {"id": "explicit.stat_2375316951", "text": "#% increased Critical Hit Chance", "type": "explicit"}]}]}
idx = TR.StatIndex(TR.parse_stats(RAW))
g = [TR.tier_line("(155-169)% increased Physical Damage"), TR.tier_line("(14-16)% increased Attack Speed")]
fq, used, sk = TR.finished_query("Bows", "Gemini Bow", 82, g, 2, idx, True)
st = fq["query"]["stats"][0]["filters"]
check(fq["query"]["type"] == "Gemini Bow" and [f["value"]["min"] for f in st] == [155, 14] and
      fq["query"]["filters"]["type_filters"]["filters"]["rarity"]["option"] == "nonunique", "finished item query")
fq1, _, _ = TR.finished_query("Bows", "Gemini Bow", 82, g + [TR.tier_line("(25-29)% increased Critical Hit Chance")],
                              1, idx, True)
grp = fq1["query"]["stats"]
check(len(grp) == 1 and grp[0]["type"] == "count" and grp[0]["value"]["min"] == 1 and [f["id"][-4:] for f in grp[0]["filters"]] == ["4228", "7635", "1675", "6951"],
      "any 1 of 3 stats: one count group; the crit the site has twice with both, an item has one of them")
bq = TR.base_query("Gemini Bow", 82)
check(bq["query"]["filters"]["misc_filters"]["filters"]["ilvl"]["min"] == 82, "base query with item level")

class Resp:
    def __init__(s, body, headers): s.body, s.headers = body, headers
    def read(s): return json.dumps(s.body).encode()
    def __enter__(s): return s
    def __exit__(s, *a): pass
calls, slept, now = [], [], [1000.0]
def opener(req, timeout=20):
    calls.append((req.get_method(), req.full_url, req.headers.get("User-agent")))
    if "/search/" in req.full_url:
        return Resp({"id": "Q1", "result": [f"i{n}" for n in range(15)], "total": 15},
                    {"X-Rate-Limit-Ip": "5:10:60", "X-Rate-Limit-Ip-State": "4:10:0"})
    return Resp({"result": [{"listing": {"price": {"amount": n, "currency": "chaos"}}} for n in range(10)]}, {})
cl = TR.TradeClient("0.10.0", gap=1.5, opener=opener, sleep=lambda s: (slept.append(s), now.__setitem__(0, now[0] + s)),
                     clock=lambda: now[0])
total, ps = cl.prices(bq, "Conquerors of Wraeclast")
check(total == 15 and len(ps) == 10 and calls[0][0] == "POST" and "Conquerors%20of%20Wraeclast" in calls[0][1]
      and calls[1][1].endswith("query=Q1&realm=poe2") and calls[1][1].count(",") == 9, "search then fetch 10")
check(calls[0][2].startswith("RollsOfExile/0.10.0"), "identifies itself to the trade site")
check(max(slept) < 2, "searches nearly used up: the site counts fetches apart, they go on")
cl.search(bq, "Conquerors of Wraeclast")
check(slept[-1] >= 7, "nearly used-up rate window: waits before the next search")
def busy(req, timeout=20):
    raise urllib.error.HTTPError(req.full_url, 429, "Too Many", {"Retry-After": "30"}, io.BytesIO(b""))
cl2 = TR.TradeClient("0.10.0", opener=busy, sleep=lambda s: None)
try:
    cl2.prices(bq, "Standard"); check(False, "429")
except TR.RateLimited:
    check(True, "429 becomes a clear 'busy' message")
s = TR.price_summary([TR.to_chaos(p, 12, 33, {}) for p in ps])
check(s["n"] == 10 and s["min"] == 0 and s["low"] == 2.0, "cheapest-5 average")
print(f"{len(ok)} checks passed")
