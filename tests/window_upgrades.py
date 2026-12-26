"""The Upgrades page in the real window, with the real engine and a stand-in for the trade site. Started by smoke_upgrades.py on a screen of its own, twice:
the second time with the settings the first one left behind. Usage: python tests/window_upgrades.py FOLDER [again]"""
import json, os, sys, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("POE2ROLLER_EDITION", "safe")
sys.path.insert(0, ROOT); sys.dont_write_bytecode = True
def check(ok, what):
    if not ok:                                                     # it may have run on a machine far away: all there is to know
        now = {k: getattr(a, k, None) for k in ("up_state", "up_sel", "why_open", "up_after", "up_trading", "up_line", "en_label")} if "a" in globals() else ""
        log = open(m.ERROR_LOG, encoding="utf-8").read()[-1500:] if "m" in globals() and os.path.exists(m.ERROR_LOG) else "no errors"
        print("LAST:", *(told[-14:] if "told" in globals() else ()), sep="\n   ")
        print(f"FAILED at line {sys._getframe(1).f_lineno} (from {sys._getframe(1).f_back.f_lineno if sys._getframe(1).f_back else 0}):", what, "\nNOW:", now, a.vars["up_keep"].get() if now else "", "\nLOG:", log, flush=True); os._exit(1)
import urllib.request
def no_net(*a, **k): raise OSError("no network in the tests")
urllib.request.urlopen = no_net
import poe2_build as BD, poe2_engine as EN, poe2_trade as TR, poe2_upgrades as U
import poe2_roller as m
import own_screen
from own_screen import cut_off, larger_text, shot, size
DIR, AGAIN = sys.argv[1], len(sys.argv) > 2
m.DATA_DIR = DIR; m.CONFIG_FILE = os.path.join(DIR, "c.json"); m.ERROR_LOG = os.path.join(DIR, "errors.log")

# ---- a Ranger who has exactly the Intelligence his Spark needs, 6 of it from his ring, and the guide he follows
NEW = open(os.path.join(ROOT, "tests", "builds", "spark_027.xml"), encoding="utf-8").read()
it = lambda name, base, *lines, imp=(): f"Rarity: RARE\n{name}\n{base}\nItem Level: 80\nImplicits: {len(imp)}\n" + "\n".join(list(imp) + list(lines))
OWN = NEW.replace('nodes="50459"', 'nodes="50459,13828,1140,15507,48401,56651,38143,43746,16460"', 1).replace('dexNodes=""', 'dexNodes="1140,15507,48401,38143,43746,16460"', 1)
OWN = U.wear(OWN, "Amulet", it("Mind Charm", "Amber Amulet", "+124 to Intelligence", imp=["{enchant}Allocates Sturdy Mind"]) + "\n" + "\n".join(( "+115% to Fire Resistance", "+115% to Cold Resistance", "+104% to Lightning Resistance")))
OWN = U.wear(OWN, "Ring 1", it("Old Loop", "Sapphire Ring", "+40 to maximum Life", "+6 to Intelligence", "+20% to Fire Resistance", imp=["+25% to Cold Resistance"]))
GUIDE = U.wear(OWN.replace('level="80"', 'level="95"', 1), "Ring 1", it("Guide Loop", "Ruby Ring", "+100 to maximum Life", "Adds 20 to 90 Lightning damage to Spells", "50% increased Lightning Damage", imp=["+28% to Fire Resistance"]))
GUIDE = U.wear(GUIDE, "Belt", it("Guide Cord", "Plate Belt", "+150 to maximum Life", "+40 to Strength"))
FILE = os.path.join(DIR, "My Ranger.xml")

# ---- the trade site's stand-in
STATS = {"entries": [{"id": i, "text": t, "type": i.split(".")[0]} for i, t in (("explicit.life", "# to maximum Life"), ("explicit.spell", "Adds # to # Lightning damage to Spells"), ("explicit.light", "#% increased Lightning Damage"),
                     ("explicit.fireres", "#% to Fire Resistance"), ("explicit.int", "# to Intelligence"), ("explicit.cast", "#% increased Cast Speed"), ("explicit.elem", "#% increased Elemental Damage"))]}
def entry(price, name, *lines, base="Topaz Ring", cur="divine", who="Me"):
    return {"item": {"rarity": "Rare", "name": name, "typeLine": base, "baseType": base, "ilvl": 80, "explicitMods": [{"description": x} for x in lines]},
            "listing": {"price": {"amount": price, "currency": cur}, "account": {"name": who + "#1"}}}
FIT = ("+10 to Intelligence", "+30% to Fire Resistance", "+20% to Cold Resistance")
SALE = [entry(5, "Good Loop", "+60 to maximum Life", *FIT, "Adds 5 to 50 Lightning damage to Spells", "40% increased Lightning Damage"), entry(100, "Cheap Loop", "+70 to maximum Life", *FIT, "20% increased Lightning Damage", cur="exalted", who="You"),
        entry(3, "Dumb Loop", "+80 to maximum Life", "+30% to Fire Resistance", "+20% to Cold Resistance", "Adds 5 to 60 Lightning damage to Spells", "50% increased Lightning Damage"), entry(1, "Weak Loop", *FIT)]
class Site(TR.TradeClient):                                          # the app's own client, only the requests end here
    asked, answer, whites = [], None, 3
    def __init__(self): super().__init__("0"); self.have = []
    def _req(self, url, body=None, max_wait=90):
        if "/fetch/" in url: return {"result": [self.have[int(i)] for i in url.split("/fetch/")[1].split("?")[0].split(",")]}
        if body["query"]["filters"]["type_filters"]["filters"]["rarity"]["option"] == "normal":
            if isinstance(self.whites, Exception): raise self.whites
            self.have = [entry(2, "", cur="exalted", who=f"s{i}") for i in range(self.whites)]
        else:
            self.asked.append(body); self.have = self.look(body)
        return {"id": "q", "total": len(self.have), "result": [str(i) for i in range(len(self.have))]}
    def look(self, q):
        if isinstance(self.answer, Exception): raise self.answer
        return SALE if self.answer is None else self.answer
class Route:                                                       # what the route search answers
    cost_unknown, uses = set(), {"Exalted Orb": 3, m.GD.BASE: 24}
    def mean_cost(self): return 2.5
    def pct_cost(self, q=0.9): return 6.0
    def per_item(self, n): return self.uses[n]
goals_asked = []

larger_text(m.tk); a = m.App(); size(a, 1300, 940)
until = lambda done, s=90: own_screen.until(a, done, s)
words = lambda w: " ".join([str(w.cget("text"))] if w.winfo_class() in ("Label", "TLabel", "TButton") else []) + " ".join(words(c) for c in w.winfo_children())
def buttons(w): return ([w] if w.winfo_class() == "TButton" else []) + [b for c in w.winfo_children() for b in buttons(c)]
def button(w, text): return next(b for b in buttons(w) if b.cget("text") == text)
def label(w, text): return ([w] if w.winfo_class() == "Label" and str(w.cget("text")) == text else []) + [x for c in w.winfo_children() for x in label(c, text)]
told = []                                                          # what happened last, for a check that fails far away
def click(w):
    said_, was = str(w.cget("text"))[:40], (a.vars["up_keep"].get(), sorted(map(str, a.why_open)))
    own_screen.click(w); now = (a.vars["up_keep"].get(), sorted(map(str, a.why_open))); told.append(("click", said_, "changed" if now != was else "NOTHING", a.up_state)); a.update()
def every(w): return [w] + [x for c in w.winfo_children() for x in every(c)]
page = {p["text"]: i for i, p in enumerate(a.tabs._pages)}
a.vars["up_keep"].trace_add("write", lambda *x: told.append(("up_keep", a.vars["up_keep"].get(), " < ".join(f"{f.name}:{f.lineno}" for f in reversed(__import__("traceback").extract_stack()[-7:-1])))))
site = a.trade_client = Site(); a._trade_index = TR.StatIndex(STATS); a._league_now = lambda: "Test"
def route(goal, pool, cls, **k):
    goals_asked.append([(n, len(w)) for n, w in goal.groups]); k["progress"](1, 2); time.sleep(0.4); return {"cheapest": Route()}
m.GD.best_routes = route
done = lambda: until(lambda: a.up_state in ("done", "failed")) and a.up_state == "done"
v = a.vars

if AGAIN:                                                          # the app was closed and is started again
    check(v["own_split"].get() and a._own_got(), "both builds and the new ring are remembered")
    until(lambda: a.build is not None and a.pb is not None, 10); a.update(); check(a.en is None, "the engine waits until somebody looks")
    a.tabs.select(page["Upgrades"]); check(done(), (a.up_state, a.up_status.cget("text")))
    check(a.up_rows["Ring 1"]["worn"]["title"] == "Good Loop" and "+" in words(a.up_list), "it goes on with the ring he got")
    check(a.up_oname.cget("text") == "Ranger, level 80" and a.up_gname.cget("text") == "Ranger, level 95", (a.up_oname.cget("text"), a.up_gname.cget("text")))
    a._bd_clear(); a.update(); check(a._up_what() is None and a.up_state == "idle" and a.up_oname.cget("text") == "Not loaded yet" and v["build_code"].get() and not a._own_got(), "his character is forgotten, the guide stays")
    check("Load your character" in a.up_status.cget("text") and not a.up_card.winfo_ismapped(), a.up_status.cget("text"))
    # he only imported half of it: the passives, not the gear
    bare = EN.tree(OWN); [bare.find("Items").remove(x) for x in list(bare.find("Items"))]; a._up_mine(BD.encode(EN.ET.tostring(bare, encoding="unicode")))
    check(done() and "There is no gear in it" in a.up_status.cget("text") and "Items and Skills" in a.up_status.cget("text") and "Nothing here" not in a.up_status.cget("text"), a.up_status.cget("text"))
    a._up_mine(v["build_code"].get()); check(done() and not a._own_got(), "a pasted code")
    # a guide from a file has gear but no numbers
    st = a._up_stage(); st.code = ""; a._up_changed(); check(done() and a.up_guide is None and a.up_rows["Ring 1"]["guide"]["name"] == "Guide Loop", a.up_state)
    check("no numbers" in a.up_gnote.cget("text") and "nothing to compare" in a.up_pnote.cget("text"), (a.up_gnote.cget("text"), a.up_pnote.cget("text")))
    check(not os.path.exists(m.ERROR_LOG), open(m.ERROR_LOG).read()[-900:] if os.path.exists(m.ERROR_LOG) else "")
    a._close(); print("window ok", flush=True); os._exit(0)

# ---- nothing loaded, then only a guide
v["chaos_per_div"].set("20"); v["ex_per_chaos"].set("10"); v["orb_prices"].set(json.dumps({"exalted orb": 0.005, "chaos orb": 0.05})); v["prices_when"].set(str(time.time()))
if "check_updates" in v: v["check_updates"].set(False)
a.tabs.select(page["Upgrades"]); a.update()
check("Load your character" in a.up_status.cget("text") and a.up_gname.cget("text") == a.up_oname.cget("text") == "Not loaded yet" and not a.up_card.winfo_ismapped() and a.en is None, words(a.up_list))
a._pb_load(BD.encode(GUIDE), quiet=True); a.update()
check(a.up_gname.cget("text") == "Ranger, level 95" and a.up_mine_btn.winfo_ismapped() and a.en is None and a.build.level == 95, "one build: it's the guide, and it may be his own")
wide_ = [n / own_screen.TEXT for n in range(round(1240 * own_screen.TEXT), min(round(1240 * own_screen.TEXT) + 160, a.winfo_screenwidth()))]
bad_ = own_screen.restless(a, wide_, 940); check(not bad_, ("the page jumps up and down without end in a window this wide", bad_)); size(a, 1300, 940)
a._up_mine("nonsense"); check("isn't a Path of Building 2 code" in a.up_onote.cget("text") and not v["own_split"].get(), a.up_onote.cget("text"))
open(FILE, "w", encoding="utf-8").write(OWN[:3000]); check(a._up_open(FILE) is False and "being saved" in a.up_onote.cget("text"), a.up_onote.cget("text"))
open(FILE, "w", encoding="utf-8").write(OWN)

# ---- his own character
check(a._up_open(FILE) and a.up_oname.cget("text") == "Ranger, level 80" and "My Ranger.xml, saved just now" in a.up_onote.cget("text") and not a.up_mine_btn.winfo_ismapped(), a.up_onote.cget("text"))
check(done(), (a.up_state, a.up_status.cget("text")))
check(set(a.up_rows) == {"Boots", "Amulet", "Ring 1", "Belt"} and a.build.level == 80 and a.pb.level == 95, "his gear, next to the guide's")
check(a.up_guide["label"] == "Spark" and 0 < float(a.up_bars["Damage"][1].cget("text").rstrip("%")) < 100, a.up_bars["Damage"][1].cget("text"))
check(until(lambda: a.up_skill.get().startswith("Spark   ·")), "every skill's damage comes afterwards")
shot(a, "upgrades")
a._up_pick("Ring 1"); a.update()
check("6 Intelligence" in words(a.up_list) and "You have exactly 137, and 6 of it comes from this item" in words(a.up_box) and "at least +6 to Intelligence" in words(a.up_box), words(a.up_box))
check("The guide wears Guide Loop here" in words(a.up_box) and "6 Intelligence short" in words(a.up_box), "the guide's own ring would break his build")
check("NEEDED" in words(a.up_box) and "KEEP" in words(a.up_box) and a.up_sale.winfo_ismapped() and a.up_craft_card.winfo_ismapped(), words(a.up_box))

# ---- a line he keeps, a place he leaves out, what matters most
click(label(a.up_box, "+40 to maximum Life")[0]); check(json.loads(v["up_keep"].get()) == {"Ring 1": ["+40 to maximum Life"]} and done() and "KEPT" in words(a.up_box) and "at least +40 to maximum Life" in words(a.up_box), words(a.up_box))
click(label(a.up_box, "+40 to maximum Life")[0]); check(v["up_keep"].get() == "{}" and done() and "KEPT" not in words(a.up_box), "and lets go again")
click(label(a.up_box, "+6 to Intelligence")[0]); check(done() and "KEPT" in words(a.up_box) and [s.name for s in a.up_rows["Ring 1"]["keep"]].count("Intelligence") == 1 and words(a.up_list).count("6 Intelligence") == 0
                                                         and "+6 to Intelligence" in words(a.up_list), ("needed and kept: on the new ring once", words(a.up_list)))
click(label(a.up_box, "+6 to Intelligence")[0]); check(done() and "anointed" not in words(a.up_box), "")
a._up_pick("Amulet"); a.update(); check("Counted with your anointed passive, Sturdy Mind. A new amulet has to be anointed for it again" in words(a.up_box), words(a.up_box)); a._up_pick("Ring 1"); a.update()
button(a.up_box, "Don't change this one").invoke(); check(done() and "You don't want to change it." in words(a.up_list), words(a.up_list))
click(label(a.up_list, "You don't want to change it.")[0]); check(a.up_sel == "Ring 1" and not a.up_sale.winfo_ismapped() and not a.up_craft_card.winfo_ismapped(), "it can still be looked at")
button(a.up_box, "Change it again").invoke(); check(done() and "You don't want to change it." not in words(a.up_list), "back again")
a._up_set_weight("survivability"); check(done() and v["up_weight"].get() == "survivability", ""); a._up_set_weight("both"); check(done(), "")
real, EN.damage = EN.damage, lambda n: 0.0                         # a skill Path of Building has no number for
a._up_set_weight("damage"); check(done() and "has no damage number for Spark" in a.up_status.cget("text") and "Unknown: no damage number" in words(a.up_list) and "Good as it is" not in words(a.up_list), (a.up_status.cget("text"), words(a.up_list)))
a._up_set_weight("survivability"); check(done(), ""); first = next(w for w in every(a.up_list) if w.winfo_class() == "Label" and str(w.cget("text")) == "▸"); click(first)
check(until(lambda: "YOUR NUMBERS" in words(a.up_list)), words(a.up_list)); box = words(a.up_list).split("NEW")[1].split("YOUR NUMBERS")[0]
check(box.count("unknown") == box.count("%") - box.count("% to") >= 2 and "–" not in box and "Doesn't change damage" not in words(a.up_list), ("behind the arrow an unknown damage is unknown, too, not nothing", words(a.up_list)))
click(next(w for w in every(a.up_list) if w.winfo_class() == "Label" and str(w.cget("text")) == "▾")); a.why_got.clear()
EN.damage = real; a._up_set_weight("both"); check(done() and not a.up_status.winfo_ismapped(), a.up_status.cget("text"))

# ---- his own goals
check(not a.up_goal["Fire"].winfo_ismapped() and a.up_goal["Fire"].get() == "75" and a.up_have["Int"].cget("text") == "137", (a.up_goal["Fire"].get(), a.up_have["Int"].cget("text")))
a.up_goal_btn.invoke(); a.update(); check(a.up_goal["Fire"].winfo_ismapped() and a.up_goal_btn.cget("text") == "Done", "the boxes")
def goal(k, text): a.up_goal[k].delete(0, "end"); a.up_goal[k].insert(0, text); a._up_set_goal(k)
goal("Fire", "75"); check(json.loads(v["up_goals"].get()) == {"Fire": 75}, ("what he types is his, also when it's what he has", v["up_goals"].get())); goal("Fire", ""); goal("Str", "0"); goal("spare", "0"); check(v["up_goals"].get() == "{}" and done(), v["up_goals"].get())
box = a.up_goal["Cold"]; box.focus_force(); a.update(); box.delete(0, "end")
for c in "81": box.event_generate(f"<Key-{c}>"); a.update()
a._up_show_needs(); check(box.get() == "81" and "Cold" in a.up_typed, ("nothing overwrites a number while he types it", box.get()))
a.up_goal["Fire"].focus_force(); until(lambda: v["up_goals"].get() != "{}", 5); check(json.loads(v["up_goals"].get()) == {"Cold": 81} and not a.up_typed, ("he went to another box", v["up_goals"].get()))
box.focus_force(); a.update(); a.up_goal["Fire"].focus_force(); a.update(); check(json.loads(v["up_goals"].get()) == {"Cold": 81}, "only looked at: nothing changes"); goal("Cold", ""); check(done(), "")
goal("Fire", "95"); check(v["up_goals"].get() == "{}" and a.up_goal["Fire"].get() == "75", "95% can't be reached by anyone")
goal("Fire", "82%"); goal("spare", "30"); check(json.loads(v["up_goals"].get()) == {"Fire": 82, "spare": 30} and done(), v["up_goals"].get())
check(until(lambda: "A higher maximum of fire comes from: a shield" in a.up_goal_note.cget("text"), 20) and "7% maximum Fire Resistance" in a.up_goal_note.cget("text") and "(your goal)" in words(a.up_list), (a.up_goal_note.cget("text"), words(a.up_list)))
check(until(a.up_auto.winfo_ismapped, 5) and str(a.up_have["Fire"].cget("fg")) == m.ORANGE, ("what is still missing", a.up_auto.winfo_ismapped(), a.up_auto.winfo_manager(), str(a.up_have["Fire"].cget("fg")))); goal("spare", ""); check(json.loads(v["up_goals"].get()) == {"Fire": 82}, "an empty box: automatic")
goal("Chaos", "10"); a._en_compare("Item Class: Rings\nRarity: Rare\nDoom Loop\nTopaz Ring\n--------\nItem Level: 80\n--------\n+99 to maximum Life\n+10 to Intelligence\n-20% to Chaos Resistance\n", a.vs_calc)
check(until(lambda: "Ring 1" in words(a.vs_calc)) and "under your goal" in words(a.vs_calc), ("Item check knows his goals", words(a.vs_calc)))
a._up_auto(); check(v["up_goals"].get() == "{}" and done() and not a.up_auto.winfo_ismapped(), "all automatic again")

# ---- for sale: found, nothing, busy, and one he got
held_ = lambda: a.up_sale_note.cget("text")
def find(kind="rare"): a._up_find(kind); check(until(lambda: not a.up_trading), "no answer"); return a.up_sale_note.cget("text") + " | " + words(a.up_sale_box)
a._up_pick("Ring 1"); v["up_budget"].set("x"); check("Type the most you want to pay." in find() and not site.asked, "no price"); v["up_budget"].set("5")
said = find(); n = len(site.asked)
check(n == 4 and ": all 4 that fit, for up to 5 Divine with three or more of the stats that help you." in said and "Tried on your build at " in said and "Counted with" not in said and "5 div" in said and "100 ex (≈ 0.5 div)" in said and "most for its price" in said and "Weak Loop" not in said, (n, said))
told = [json.dumps(q) for q in site.asked]; groups = [q["query"]["stats"][0] for q in site.asked]
check([(g["type"], g["value"]["min"]) for g in groups] == [("count", 3), ("count", 2), ("count", 1), ("count", 3)] and not any("weight" in t for t in told), ("no weighted sum: the site refuses it without a login", groups))
check(site.asked[0]["query"]["filters"]["trade_filters"]["filters"]["price"] == {"max": 1000} and ["pseudo.pseudo_total_intelligence" in t for t in told] == [True, True, True, False], "the last search is without what passives can give")
check(said.index("Good Loop") < said.index("Cheap Loop") < said.index("Dumb Loop") and "Fix: switch 2 attribute passives from Dexterity to Intelligence" in said, said)
opened = []; a._open_url = opened.append; button(a.up_sale_box, "Open").invoke(); button(a.up_sale_box, "Open the whole list").invoke(); check(len(opened) == 2 and "Me%231" in opened[0] and "statgroup.0" in opened[1], opened)
a._up_set_weight("damage"); check(done() and "Good Loop" in words(a.up_sale_box) and "Fix: switch 2 attribute passives" in words(a.up_sale_box) and len(site.asked) == n, "another wish: the same items, put in order again, no new request"); a._up_set_weight("both"); check(done(), "")
keep = {k: v[k].get() for k in ("prices_when", "orb_prices")}
v["prices_when"].set(""); v["orb_prices"].set("{}"); n = len(site.asked); check("There are no prices yet and poe.ninja doesn't answer" in find() and len(site.asked) == n, ("the rates the app came with aren't prices", a.up_sale_note.cget("text")))
v["orb_prices"].set(keep["orb_prices"]); check("Counted with old prices" in find(), a.up_sale_note.cget("text"))
# "up to 5 Divine": the site counts with rates of its own and in whole orbs. What costs more than that at the rates of this page isn't offered
site.answer = [*SALE, entry(5.02, "Dear Loop", "+90 to maximum Life", *FIT, "Adds 9 to 90 Lightning damage to Spells"), entry(1003, "Dearer Loop", "+90 to maximum Life", *FIT, "Adds 9 to 90 Lightning damage to Spells", cur="exalted", who="E")]
said = find(); check("Dear Loop" not in said and "Dearer Loop" not in said and "Good Loop" in said and ": all 4 that fit" in said, said); site.answer = None; find()

# ---- nothing is cut off: with a long name and all that can stand beside it, a price in Exalted Orbs, and the smallest window
site.answer = [entry(80, "Pandemonium Spiral", "+70 to maximum Life", *FIT, "20% increased Lightning Damage", "Nobody has seen this line before", cur="exalted", who="L"), *SALE]; site.answer[0]["item"]["corrupted"] = True; find()
for wide in (1300, 1240):
    size(a, wide, 940); said = words(a.up_sale_box); check(all(x in said for x in ("Pandemonium Spiral", "most for its price", "corrupted", "not all counted", "Fix: switch 2 attribute passives")), said); shot(a, f"upgrades_long_{wide}", a.up_sale_box)
    check(not any(cut_off(x) for x in (a.up_sale_box, a.up_list, a.up_box, a.up_craft_box)), (f"cut off in a window {wide} wide", [cut_off(x) for x in (a.up_sale_box, a.up_list, a.up_box, a.up_craft_box)]))
size(a, 1300, 940); site.answer = None; find()

# ---- the arrow: which stats bring that, and one he doesn't want to lose
def arrows(w): return ([w] if w.winfo_class() == "Label" and str(w.cget("text")) in ("▸", "▾") else []) + [x for c in w.winfo_children() for x in arrows(c)]
shut = lambda w: "".join(str(x.cget("text")) for x in arrows(w))
said = words(a.up_sale_box); check(shut(a.up_sale_box) == "▸" * 3 and "CHANGED" not in said and "click its arrow" in a.up_sale_note.cget("text"), (shut(a.up_sale_box), said))
click(arrows(a.up_sale_box)[0]); check(until(lambda: "CHANGED" in words(a.up_sale_box)), words(a.up_sale_box)); said = words(a.up_sale_box)
check(shut(a.up_sale_box) == "▾▸▸" and all(x in said for x in ("NEW", "40% increased Lightning Damage", "Adds 5 to 50 Lightning damage to Spells", "+40 → +60 to maximum Life", "+25% → +20% to Cold Resistance", "YOUR NUMBERS", "a second", "Each stat is counted on its own", f"{a.up_all['now']['TotalEHP']:,.0f} → "))
      and "GONE" not in said and "Keep it" not in said, ("the first one, the only one that is open", said))
shot(a, "upgrades_arrow", a.up_sale_box)
gain = next(r for r in a.up_found[("Ring 1", "rare")]["rows"] if r["name"] == "Good Loop"); got = next(x for k, x in a.why_got.items() if k[3] == gain["text"])
check(abs(got["damage"] - gain["damage"]) < 1e-6 and abs(got["survivability"] - gain["survivability"]) < 1e-6, ("the same numbers as in the row", got["damage"], gain["damage"]))
click(arrows(a.up_sale_box)[2]); check(until(lambda: "GONE" in words(a.up_sale_box)) and "2 attribute passives: Dexterity → Intelligence" in words(a.up_sale_box) and "+6 to Intelligence" in words(a.up_sale_box).split("GONE")[1], ("the one that needs passives", words(a.up_sale_box)))
gain = a.up_found[("Ring 1", "rare")]["fixed"][0]; n = len(a.why_got); click(arrows(a.up_sale_box)[2]); click(arrows(a.up_sale_box)[0]); check(shut(a.up_sale_box) == "▸" * 3 and "CHANGED" not in words(a.up_sale_box) and gain["name"] == "Dumb Loop", "closed again")
click(arrows(a.up_sale_box)[0]); check("CHANGED" in words(a.up_sale_box) and len(a.why_got) == n, "opened again: at once, the engine isn't asked twice"); click(arrows(a.up_sale_box)[0])
todo = U.order(list(a.up_rows.values()))[0]; was = a.up_sel; check(shut(a.up_list) == "▸" * len(todo) and "or its arrow" in a.up_rest.cget("text"), (shut(a.up_list), len(todo)))
for i, row in enumerate(todo):
    click(arrows(a.up_list)[i]); check(until(lambda: "YOUR NUMBERS" in words(a.up_list)) and a.up_sel == was, ("the arrow doesn't pick the place", row["slot"], words(a.up_list))); his = row["guide"] and row["guide"].get("score") is not None
    if not i: shot(a, "upgrades_next", a.up_list)
    for wide in (1240, 1300) if i < 2 else ():
        size(a, wide, 940); check("YOUR NUMBERS" in words(a.up_list) and not cut_off(a.up_list), (f"cut off in a window {wide} wide", cut_off(a.up_list)))
    got = next(x for k, x in a.why_got.items() if k[2:5] == (row["slot"], row["text"], True)); one = m.WY.with_passives(got, "", row["new"]) if row.get("fix") else got; d, s = EN.verdict(a.up_all["now"], row["new"])
    check(abs(one["damage"] - d) < 1e-6 and abs(one["survivability"] - s) < 1e-6 and "An example of a good one, with middle rolls." in words(a.up_list), ("what the list says for a good rare", row["slot"], one["damage"], d)); click(arrows(a.up_list)[i]); check("YOUR NUMBERS" not in words(a.up_list), "closed")
site.answer = [entry(1, "Thin Loop", *FIT, "Adds 5 to 50 Lightning damage to Spells", "40% increased Lightning Damage")]; find(); click(arrows(a.up_sale_box)[0]); check(until(lambda: "GONE" in words(a.up_sale_box)) and "+40 to maximum Life" in words(a.up_sale_box).split("GONE")[1], words(a.up_sale_box))
shot(a, "upgrades_keep", a.up_sale_box)
click(arrows(a.up_list)[0]); check(until(lambda: "YOUR NUMBERS" in words(a.up_list)), ""); n = len(site.asked); places = len(arrows(a.up_list)); button(a.up_sale_box, "Keep it").invoke(); a.update_idletasks()
check(json.loads(v["up_keep"].get()) == {"Ring 1": ["+40 to maximum Life"]} == a.up_after, (v["up_keep"].get(), a.up_after))
check(a.up_state != "done" and a.up_card.winfo_ismapped() and a.up_sale.winfo_ismapped() and len(arrows(a.up_list)) == places and "Good as it is" in words(a.up_list) and str(a.up_find_btn.cget("state")) == str(a.up_craft_btn.cget("state")) == "disabled",
      ("while it works everything out again, what was there stays on the page", a.up_state, len(arrows(a.up_list)), places, words(a.up_list)))
check("Looking for ones that have that, too" in held_() and "Thin Loop" in words(a.up_sale_box) and "It doesn't have what you want to keep: +40 to maximum Life." in words(a.up_sale_box), ("the ones found before are looked at again at once", held_(), words(a.up_sale_box)))
check(done() and until(lambda: len(site.asked) > n and not a.up_trading) and '{"id": "explicit.life", "disabled": false, "value": {"min": 40}}' in json.dumps(site.asked[n]) and not a.up_after, ("looked for again at once, only with it", site.asked[n:n + 1]))
said = words(a.up_sale_box); check("It doesn't have what you want to keep: +40 to maximum Life." in said and "KEPT" in said and "Keep it" not in said and shut(a.up_sale_box) == "▾", ("still open, and it says why this one is out", said))
check(str(a.up_find_btn.cget("state")) == str(a.up_craft_btn.cget("state")) == "normal", ""); click(label(a.up_box, "+40 to maximum Life")[0]); check(v["up_keep"].get() == "{}" and done() and not a.up_after, "let go again: nothing is looked for")
class Slower(Site):                                                 # two lines, one after the other, the second while the site is still being asked
    def look(self, q): time.sleep(1.0); return [entry(1, "Thin Loop", "+30% to Fire Resistance", "+20% to Cold Resistance", "Adds 5 to 50 Lightning damage to Spells", "40% increased Lightning Damage")]
a.trade_client = Slower(); find(); click(arrows(a.up_sale_box)[0]); check(until(lambda: words(a.up_sale_box).count("Keep it") == 2), words(a.up_sale_box)); button(a.up_sale_box, "Keep it").invoke(); check(until(lambda: a.up_trading and a.up_state == "done"), "it looks again")
check("Asking the trade site" in held_() and "Thin Loop" in words(a.up_sale_box) and words(a.up_sale_box).count("Keep it") == 1, ("the list stays while the site is asked", held_(), words(a.up_sale_box))); n = len(site.asked)
button(a.up_sale_box, "Keep it").invoke(); check("Thin Loop" in words(a.up_sale_box) and until(lambda: a.up_state == "done" and not a.up_trading and not a.up_after) and len(json.loads(v["up_keep"].get())["Ring 1"]) == 2 and len(site.asked) > n
                                                 and "explicit.life" in json.dumps(site.asked[-1]) and words(a.up_sale_box).count("KEPT") == 2, ("both are kept, and it looked again for both", v["up_keep"].get(), words(a.up_sale_box)))
v["up_keep"].set("{}"); a._up_again(); check(done(), ""); find(); check(until(lambda: "Keep it" in words(a.up_sale_box)), words(a.up_sale_box)); button(a.up_sale_box, "Keep it").invoke(); line = json.loads(v["up_keep"].get())["Ring 1"][0]; n = len(site.asked)
check(str(button(a.up_craft_box, "Open in Craft planner").cget("state")) == "disabled", "not with the stats from before he kept another one"); was_ = v["g_targets"].get(); a._up_to_planner(); check(v["g_targets"].get() == was_, "")
a._up_toggle_line("Ring 1", line); check(done() and not a.up_after and not a.up_trading and len(site.asked) == n, ("kept and let go again at once: no question to the site", len(site.asked) - n)); check(str(button(a.up_craft_box, "Open in Craft planner").cget("state")) == "normal", "")
a.trade_client = site; site.answer = None
check("YOUR NUMBERS" in words(a.up_list), "worked out again: what was open stays open"); click(arrows(a.up_list)[0]); check("YOUR NUMBERS" not in words(a.up_list), ""); find()
v["prices_when"].set(str(time.time() - 12.5 * 86400)); check("Counted with prices 12 days old: press Load prices" in find(), a.up_sale_note.cget("text"))
for k, x in keep.items(): v[k].set(x)
v["prices_league"].set("The old one"); check("Counted with prices from The old one: press Load prices" in find(), ("poe.ninja has none for the new league yet", a.up_sale_note.cget("text"))); v["prices_league"].set("Test")
check("Counted" not in find(), ""); real = time.time; time.time = lambda: real() + 3 * 86400; a._up_still_true(); time.time = real; check("Counted with prices 3 days old" in a.up_sale_note.cget("text"), ("the app was open for three days", a.up_sale_note.cget("text")))
site.answer = SALE[:2]; said = find(); check("Good Loop" in said, said); v["league"].set("Another"); a._up_still_true(); check("Good Loop" not in words(a.up_sale_box) and "Click Find it on trade" in a.up_sale_note.cget("text"), ("items of another league", a.up_sale_note.cget("text")))
many = [entry(round(1 + i / 13, 2), f"Loop {i}", "+60 to maximum Life", *FIT, "Adds 5 to 50 Lightning damage to Spells", who=f"m{i}") for i in range(50)]; site.answer = many; n = len(site.asked); said = find()
check("20 of the 50 that fit, for up to 5 Divine with three or more of the stats that help you, the cheapest and some dearer ones." in said and len(site.asked) == n + 1, (said[:300], len(site.asked) - n))
site.answer = [SALE[0]]; check(": the only one that fits, for up to 5 Divine with three or more of the stats that help you." in find() and "Also tried" not in held_(), a.up_sale_note.cget("text"))
class One(Site):                                                    # one with everything, two more without the Intelligence
    def look(self, q): return SALE[:1] if "pseudo.pseudo_total_intelligence" in json.dumps(q) else SALE[:3]
a.trade_client = One(); check("the only one that fits" in find() and "Also tried: 2 without the Intelligence your build needs, because passives can give it." in held_(), held_()); a.trade_client = site
class Cut(Site):                                                    # the site has enough after ten items
    def _req(self, url, body=None, max_wait=90):
        if "/fetch/" in url: self.n = getattr(self, "n", 0) + 1
        if "/fetch/" in url and self.n > 1: raise TR.RateLimited("too many requests: try again in 9 minutes")
        return super()._req(url, body)
a.trade_client = Cut(); a.trade_client.answer = many; said = find(); check("10 of the 50 that fit" in said and "the cheapest and some" not in said and "The trade site got busy on the way (too many requests: try again in 9 minutes): there is more to look at." in said and str(a.up_sale_note.cget("fg")) == m.ORANGE, said); a.trade_client = site
site.answer = []; check("Nobody sells one" in find(), a.up_sale_note.cget("text"))
site.answer = TR.RateLimited("wait 60 seconds"); check("busy" in find(), a.up_sale_note.cget("text")); site.answer = OSError("x"); check("didn't answer" in find(), a.up_sale_note.cget("text"))
class Lost(Site):                                                   # nobody has the Intelligence as well
    def look(self, q): return [] if "pseudo.pseudo_total_intelligence" in json.dumps(q) else [SALE[2]]
a.trade_client = Lost(); check("Nobody sells one with everything your build needs for up to 5 Divine. This one needs a few passives switched for it." in find() and "Fix: switch 2" in words(a.up_sale_box), a.up_sale_note.cget("text")); a.trade_client = site
site.answer = [SALE[2]]; check("It needs a few passives switched, too." in find() and "Fix: switch 2" in words(a.up_sale_box), a.up_sale_note.cget("text"))
site.answer = [entry(1, "Cold Loop", "+90 to maximum Life", "+10 to Intelligence", "Adds 5 to 60 Lightning damage to Spells")]; said = find(); check("None fits without a loss. You see the best ones and what each would cost you." in said and "Cold Loop" in said and "Your fire resistance falls" in words(a.up_sale_box) and "I got it" in said, said)
site.answer = [entry(1, "Bare Loop", "+90 to maximum Life", "Adds 5 to 60 Lightning damage to Spells")]; said = find(); check(all(x in said for x in ("Your fire resistance falls", "Your cold resistance falls", "6 Intelligence short")), ("every loss, not only the first two", said))
site.answer = [entry(1, "New Loop", "+60 to maximum Life", *FIT, base="Ring From The Next Patch")]; said = find(); check("1 for sale, but Path of Building doesn't know its base yet" in said and "Try a higher price" not in said and "Nobody sells" not in said, said)
a._up_toggle_line("Ring 1", "+40 to maximum Life"); check(done(), ""); site.answer = [entry(3, "Plain Loop", "+30% to Fire Resistance", "+20% to Cold Resistance", "Adds 5 to 60 Lightning damage to Spells", "50% increased Lightning Damage")]; said = find()
check("Fix:" not in said and "Plain Loop" in said and "It doesn't have what you want to keep: +40 to maximum Life." in said and "6 Intelligence short" in said, ("passives don't bring back the line he keeps", said)); a._up_toggle_line("Ring 1", "+40 to maximum Life"); check(done(), "")
site.answer = TR.TooComplex("x"); n = len(site.asked); check("too complex" in find() and len(site.asked) == n + 3 and "pseudo" not in json.dumps(site.asked[-1]), ("asked in simpler ways first", a.up_sale_note.cget("text")))
class Strict(Site):                                                 # a site that only takes simple searches
    def look(self, q):
        if "pseudo" in json.dumps(q): raise TR.TooComplex("x")
        return SALE
a.up_lean, a.trade_client = 0, Strict(); n = len(site.asked); check("Good Loop" in find() and a.up_lean == 1, a.up_lean); k = len(site.asked) - n; check("Good Loop" in find() and len(site.asked) - n == 2 * k - 1, "the next time it asks in the simpler way at once")
a.up_lean, a.trade_client, site.answer = 0, site, None
class Slow(Site):                                                   # he changes his mind while the site is thinking
    def look(self, q): time.sleep(0.6); return []
a.trade_client = Slow(); a._up_find(); a.update_idletasks(); a._up_set_weight("damage"); check(until(lambda: not a.up_trading) and done() and "Asking" not in a.up_sale_note.cget("text"), a.up_sale_note.cget("text")); a._up_set_weight("both"); check(done(), "")
class Tired(Site):                                                  # the last search is one too many: what was found before counts
    def look(self, q):
        if "pseudo.pseudo_total_intelligence" not in json.dumps(q): raise TR.RateLimited("later")
        return SALE
more = "The trade site got busy on the way (later): there is more to look at."
a.trade_client = Tired(); said = find(); check("Good Loop" in said and more in said and str(a.up_sale_note.cget("fg")) == m.ORANGE, ("the ones without the Intelligence weren't asked for", said))
class Tired0(Tired):                                                # and nobody sells one with the Intelligence
    def look(self, q): return super().look(q) and []
a.trade_client = Tired0(); said = find(); check("Nobody sells one with what your build needs" in said and more in said, said); a.trade_client = site
site.answer = [entry(1 + i / 10, f"Loop {i}", "+60 to maximum Life", *FIT, "Adds 5 to 50 Lightning damage to Spells", who=f"o{i}", **({} if i % 2 else {"base": "Ring From The Next Patch"})) for i in range(16)]; said = find()
check("8 of the 16 that fit, for up to 5 Divine with three or more of the stats that help you. Path of Building doesn't know the base of 8 more yet: what those do for you is unknown." in said and "the cheapest" not in said, ("half of them can't be tried", said)); site.answer = None
class Held(Site):                                                   # the app's own brake: he sees that it waits, and how long
    def look(self, q): self.brake.pause = self.clock() + 30; time.sleep(1.6); self.brake.pause = 0; return SALE
a.trade_client = Held(); a._up_find(); held = lambda: a.up_sale_note.cget("text"); said = "Asking the trade site... It allows only so many questions in ten minutes: going on in "; check(until(lambda: held().startswith(said + "30 s") or held().startswith(said + "2"), 9), held()); check(until(lambda: not a.up_trading) and "going on" not in held(), held())
a.trade_client = Slow(); a._up_find(); a._up_pick("Belt"); check(str(a.up_find_btn.cget("state")) == "normal", "the button works for another place, too"); a.up_find_btn.invoke(); a._up_pick("Amulet"); a.up_find_btn.invoke()
check(held() == "First Ring 1 and Belt, then this one.", held()); a._up_pick("Belt")
check("First Ring 1, then this one." in held() and str(a.up_find_btn.cget("state")) == "disabled", held()); check(until(lambda: not a.up_trading and not a.up_line) and "Nobody sells one" in held(), held()); a._up_pick("Ring 1"); check("Nobody sells one" in held(), held())
a._up_find(); a._up_pick("Belt"); a._up_find(); a._up_set_weight("damage"); check(until(lambda: not a.up_trading) and done() and not a.up_line and "Click Find it on trade" in held(), ("another wish: both are off", held())); a._up_set_weight("both"); check(done(), "")
a._up_pick("Ring 1"); a.trade_client, site.answer = site, TR.TooComplex("x"); find(); check("Open the whole list" in words(a.up_sale_box), "too complex without a login: the link to it"); site.answer = TR.RateLimited("too many requests: try again in 10 minutes"); find()
check("The trade site is busy (too many requests: try again in 10 minutes)." == held() and "Open the whole list" not in words(a.up_sale_box), held()); site.answer = None
nav = a.tabs; TR.BRAKE.pause = time.monotonic() + 40; check(until(lambda: "Trade site: waits 3" in words(nav.side) or "Trade site: waits 40 s" in words(nav.side), 9), "on every page: it waits, it doesn't hang"); TR.BRAKE.pause = 0; check(until(lambda: "Trade site" not in words(nav.side) or not nav.note.winfo_ismapped(), 9), "")
class Strange(Site):                                                # a base that does something the engine can't count
    def look(self, q): e = entry(1, "Odd Loop", "+60 to maximum Life", *FIT, "Adds 5 to 50 Lightning damage to Spells"); e["item"]["implicitMods"] = [{"description": "Your Strikes are Holyflame Boosted"}]; return [e, SALE[0]]
a.trade_client = Strange(); find(); check(words(a.up_sale_box).count("not all counted") == 1, words(a.up_sale_box)); a.trade_client = site
cord = lambda n, who: {"item": {"rarity": "Rare", "name": f"Cord {n}", "typeLine": "Linen Belt", "baseType": "Linen Belt", "ilvl": 80, "implicitMods": [{"description": f"Has {n} Charm Slots"}], "explicitMods": [{"description": "+90 to maximum Life"}]}, "listing": {"price": {"amount": 1, "currency": "divine"}, "account": {"name": who}}}
a._up_got("Belt", it("Three Cord", "Linen Belt", "+5 to maximum Life", imp=["Has 3 Charm Slots"])); check(done(), ""); a._up_pick("Belt"); site.answer = [cord(3, "x"), cord(1, "y")]; said = find()
check(said.count("You'd lose: 2 of your 3 charm slots.") == 1 and said.count("I got it") == 2, ("it fits, and says what it takes away", said)); site.answer = None; a._up_wear([]); check(done(), ""); a._up_pick("Ring 1"); a.update(); find()

# ---- or craft it
a._up_craft(); busy = lambda: a.up_crafts["Ring 1"]["busy"]; check(until(lambda: "Finding the cheapest way: 50%" in words(a.up_craft_box)), "how far it is"); check(until(lambda: not busy()), busy()); said = words(a.up_craft_box); check(goals_asked, (said, open(m.ERROR_LOG).read()[-900:] if os.path.exists(m.ERROR_LOG) else "")); go = len(a.up_rows["Ring 1"]["go"]); k = a.up_crafts["Ring 1"]["n"]
check("≈ 2.5 div" in said and "Unlucky: ≈ 6.0 div" in said and "Damage: " in said and goals_asked[-1] == [(len(a.up_rows["Ring 1"]["keep"]), len(a.up_rows["Ring 1"]["keep"])), (k, go)] and 1 <= k < go, (said, goals_asked[-1], k, go))
check("With about 24 white" in said and "≈ 40 ex each." not in said and "≈ 2 ex each." in said and "None of the" not in said, said)
click(label(a.up_craft_box, f"all {go}")[0]); check(until(lambda: not busy()) and a.up_crafts["Ring 1"]["n"] == go and len(goals_asked) == 2 and len(goals_asked[-1]) == 1 and "with all of them" in words(a.up_craft_box), goals_asked)
click(label(a.up_craft_box, f"any {k}")[0]); check(a.up_crafts["Ring 1"]["n"] == k and len(goals_asked) == 2, "worked out already")
def craft(n=None): a.trade_client.brake.known.clear(); a._up_craft(n); check(until(lambda: not busy()), busy()); return words(a.up_craft_box)
site.answer = SALE; find(); said = words(a.up_craft_box); check("As good for sale: from ≈" in said or "None of the 4 tried is as good." in said, said)
site.answer = [entry(round(1 + i / 13, 2), f"Loop {i}", "+90 to maximum Life", *FIT, "Adds 5 to 90 Lightning damage to Spells", "60% increased Lightning Damage", who=f"m{i}") for i in range(50)]; find(); said = words(a.up_craft_box)
check("As good for sale: ≈ 1.0 div, 20 sellers. The cheapest of the 20 tried: there can be cheaper ones." in said and "from ≈" not in said, said)
site.answer = [SALE[3]]; find(); check("The one tried isn't as good." in words(a.up_craft_box), words(a.up_craft_box)); site.answer = None
class Short(Site):                                                  # as good ones, all without the Intelligence he needs: the best two are the dear ones
    many = 10
    def look(self, q):
        if "pseudo.pseudo_total_intelligence" in json.dumps(q): return [SALE[3]]
        return [entry(1 + i / 10, f"Loop {i}", f"+{90 + i % 10} to maximum Life", "+30% to Fire Resistance", "+20% to Cold Resistance", "Adds 5 to 90 Lightning damage to Spells", "60% increased Lightning Damage", who=f"p{i}") for i in range(self.many)]
a.trade_client = Short(); said = find(); box = words(a.up_craft_box); fixed = a.up_found[("Ring 1", "rare")]["fixed"]
check(len(fixed) == 10 and "As good for sale: from ≈ 1.0 div, 10 sellers (with the passives switched)" in box and "there can be cheaper" not in box, ("the cheapest that is as good, not the best two", len(fixed), box))
check(said.count("Fix: switch") == 3 and all(x in said for x in ("Loop 9 ", "Loop 8 ", "Loop 0 ")) and said.count("most for its price") == 1 and "Each of these needs a few passives switched" in said, ("the best two, and the one that brings the most for its price", said))
Short.many = 40; find(); box = words(a.up_craft_box); check("As good for sale: ≈ 1.0 div, 10 sellers (with the passives switched). The cheapest of the 11 tried: there can be cheaper ones." in box, ("ten of forty were tried", box)); a.trade_client = site
v["prices_when"].set(str(time.time() - 3 * 86400)); n = len(goals_asked); said = craft(k); check(len(goals_asked) == n + 1 and "The costs use prices 3 days old: press Load prices on the Craft planner" in said and not any(x != k for x in a.up_crafts["Ring 1"]["res"]), ("other prices: worked out again, and it says how old they are", said))
v["prices_when"].set(str(time.time())); site.whites = 1; said = craft(k); check("from only 1 seller: not a market price" in said and "days old" not in said, said)
v["prices_when"].set(str(time.time() + 1)); site.whites = OSError("x"); said = craft(k); check("≈ 2.5 div + about 24 white" in said and "(no price)" in said and "Unlucky: unknown without that price" in said and "6.0 div" not in said, ("a base without a price is never free", said))
check("The trade site didn't answer." in said, said); v["prices_when"].set(str(time.time() + 2)); site.whites = TR.RateLimited("too many requests: try again in 9 minutes"); check("The trade site is busy (too many requests: try again in 9 minutes)." in craft(k), words(a.up_craft_box))
v["prices_when"].set(str(time.time() + 3)); site.whites = 0; said = craft(k); check("Nobody sells a white" in said and "(no price)" in said, said)
v["prices_when"].set(""); keep = v["orb_prices"].get(); v["orb_prices"].set("{}"); check("there are no prices yet" in craft(k), words(a.up_craft_box)); v["orb_prices"].set(keep); v["prices_when"].set(str(time.time())); site.whites = 3; said = craft(k); check("≈ 2.5 div" in said, said)
other = k % go + 1; craft(other); craft(k); check(a.up_crafts["Ring 1"]["n"] == k and "≈ 2.5 div" in words(a.up_craft_box), "back to the first one"); was = v["league"].get(); v["league"].set("A third one"); a._up_still_true()
check("≈ 2.5 div" not in words(a.up_craft_box) and "What it would cost" in words(a.up_craft_box), ("a craft with the old league's prices", words(a.up_craft_box))); v["league"].set(was); craft(k)
button(a.up_craft_box, "Open in Craft planner").invoke(); a.update()
rows = json.loads(v["g_targets"].get()); check(v["g_class"].get() == "Rings" and sum(x["group"] == "Any of" for x in rows) == go and int(v["g_any_need"].get()) == k and any(x["family"] == "Intelligence" and x["group"] == "Must have" for x in rows), rows)
a.tabs.select(page["Upgrades"]); a.update(); check(a.up_state == "done", "nothing changed: no work again")

# ---- the budget plan: for all places together
BELTS = [entry(2, "Life Cord", "+120 to maximum Life", base="Plate Belt", who="B"), entry(10, "Thin Cord", "+60 to maximum Life", base="Plate Belt", cur="exalted", who="C"), entry(90, "Dear Cord", "+190 to maximum Life", base="Plate Belt", who="D")]
kind_of = lambda q: q["query"]["filters"]["type_filters"]["filters"].get("category", {}).get("option", "")
class Bazaar(Site):                                                  # something for the rings and the belt, nothing for the other places
    def look(self, q):
        most, have = q["query"]["filters"]["trade_filters"]["filters"]["price"]["max"], {"accessory.ring": SALE[:2] + SALE[3:], "accessory.belt": BELTS}.get(kind_of(q), [])
        return [e for e in have if e["listing"]["price"]["amount"] * (200 if e["listing"]["price"]["currency"] == "divine" else 1) <= most]
def plan_says(): a.update(); return a.up_buy_note.cget("text") + " | " + words(a.up_buy_box) + " | " + a.up_buy_rest.cget("text")
def buy(money=None):
    if money is not None: v["up_money"].set(money)
    a.up_buy_btn.invoke(); check(until(lambda: not a.up_buy_busy), "no answer"); return plan_says()
a.trade_client, n = Bazaar(), len(site.asked); got = lambda: [x["item"]["name"] for x in a.up_buy_plan["rows"]]
check(a.up_buy_card.winfo_ismapped() and "What to buy with it" in a.up_buy_note.cget("text") and str(a.up_buy_btn.cget("state")) == "normal", a.up_buy_note.cget("text"))
check("Type how much you want to spend" in buy("x") and len(site.asked) == n and a.up_buy_plan is None, plan_says())
said = buy("8"); n = len(site.asked); rows = a.up_buy_plan["rows"]
check(sorted(got()) == ["Good Loop", "Life Cord"] and [x["paid"] for x in rows] in ([2, 7], [5, 7]) and "2 items for ≈ 7.0 div" in said and "Dear Cord" not in said and "Found at " in said, (got(), said))
check("5 div" in said and "2 div" in said and "≈ 7.0 div" in words(a.up_buy_box) and " ex " not in words(a.up_buy_box) and rows[-1]["survivability"] > rows[0]["survivability"] and EN.percent(rows[-1]["survivability"]) in said and "of the guide's damage (now " in said and all(x["bad"] == [] for x in rows), said)
check("Nobody sells one with what your build needs for that money: Boots." in said and "Amulet" not in said and "can't be counted" not in said and "out of 5 for sale" in said, ("the amulet is good as it is: not asked for", said)); check("cost extra on a new item" in said and "Counted with" not in said, said)
check(buy("8") and len(site.asked) == n and sorted(got()) == ["Good Loop", "Life Cord"], "the same money within ten minutes: nothing is asked twice")
said = buy("3"); check(len(site.asked) > n and sorted(got()) == ["Cheap Loop", "Life Cord"] and "≈ 2.5 div" in said, (got(), said))
said = buy("0.6"); check(got() in (["Cheap Loop", "Thin Cord"], ["Thin Cord", "Cheap Loop"]) and "≈ 0.5 div" in said and ("≈ 0.1 div" in said or "≈ 0.6 div" in said), ("all of it in Divine Orbs, not the first ones in Exalted", said))
said = buy("0.02"); check("Nothing for sale for that money." in said and "I got it" not in said and "Nobody sells one" in said, said)
buy("8"); bad_ = own_screen.restless(a, wide_[::2], 940); check(not bad_, ("with a plan, too, the page comes to rest at every width", bad_)); size(a, 1300, 940)
# his money in another orb: each number has its own drop-down. What is on the page stays as it was asked for, the next plan and the next search count in the new one
coins = [w for w in every(a) if w.winfo_class() == "TCombobox" and tuple(w.cget("values")) == ("Divine", "Chaos", "Exalted")]
check(len(coins) == 2 and [w.get() for w in coins] == ["Divine"] * 2, ("at the plan and at the items for sale", len(coins)))
def coin(name, box=0): coins[box].set(name); coins[box].event_generate("<<ComboboxSelected>>"); a.update()
cpd, epc = a._rates(); said = buy("8"); plan_, n, shown_ = a.up_buy_plan, len(site.asked), plan_says(); check(" for 8 Divine: 2 items for ≈ 7.0 div" in said, said); coin("Chaos")
whole = lambda x: f"{x:,.0f}" if x >= 10 else f"{x:g}"
check([v[k].get() for k in ("up_money_in", "up_money", "up_budget_in", "up_budget")] == ["Chaos", "8", "Divine", "5"] and a.up_buy_plan is plan_ and len(site.asked) == n, "nothing is asked for that, and what he typed stays")
check(plan_says() == shown_, ("the plan is for 8 Divine, whatever stands in the box now", plan_says()))
said = buy(str(round(8 * cpd))); check(sorted(got()) == ["Good Loop", "Life Cord"] and len(site.asked) == n, ("the same money in Chaos: the same plan, and nothing is asked twice", got(), len(site.asked) - n))
check(f" for {round(8 * cpd):,} Chaos: 2 items for ≈ {whole(7 * cpd)} chaos" in said and f"5 div (≈ {whole(5 * cpd)} chaos)" in said, said)
said = buy(str(round(2.6 * cpd))); check(sorted(got()) == ["Cheap Loop", "Life Cord"], ("Chaos, not Divine", got()))
coin("Exalted"); said = buy(str(round(2.6 * cpd * epc))); check(sorted(got()) == ["Cheap Loop", "Life Cord"] and "100 ex" in words(a.up_buy_box) and "100 ex (" not in words(a.up_buy_box) and " ex)" in words(a.up_buy_box), (got(), said))
check("Type how much you want to spend." in buy("x"), plan_says()); coin("Divine"); check("≈ 2.5 div" in plan_says() or "≈ 2.5 div" in buy("3"), plan_says())
a.trade_client = site; site.answer = None; a._up_pick("Ring 1"); most = lambda: site.asked[-1]["query"]["filters"]["trade_filters"]["filters"]["price"]["max"]
one = find(); n, was_ = len(site.asked), [q["query"]["filters"]["trade_filters"]["filters"]["price"]["max"] for q in site.asked[-1:]]; check("for up to 5 Divine" in one and "100 ex (≈ 0.5 div)" in one and "5 div " in one, one)
two = words(a.up_sale_box); coin("Chaos", 1); check(words(a.up_sale_box) == two and "for up to 5 Divine" in a.up_sale_note.cget("text") and len(site.asked) == n and v["up_money_in"].get() == "Divine", (two, a.up_sale_note.cget("text")))
v["up_budget"].set(f"{5 * cpd:g}"); three = find(); check(f"5 div (≈ {whole(5 * cpd)} chaos)" in three and f"100 ex (≈ {whole(100 / epc)} chaos)" in three and f"for up to {U.plain(5 * cpd)} Chaos" in three and most() == was_[0] and [w for w in ("Good Loop", "Cheap Loop", "Dumb Loop") if w in three] == [w for w in ("Good Loop", "Cheap Loop", "Dumb Loop") if w in one], ("the same money, the same question", three, most(), was_))
v["up_budget"].set("1,234,567"); coin("Exalted", 1); four = find(); check("for up to 1,234,567 Exalted" in four and "e+" not in four, ("a big number is written out", four))
v["up_budget"].set("5"); coin("Divine", 1); a.up_found.clear(); a._up_show_found(); a.trade_client = Bazaar()
# the arrow in the plan: with the ones above it on
said = buy("8"); rows = a.up_buy_plan["rows"]; check(shut(a.up_buy_box) == "▸▸" and "NEW" not in said and "The arrow shows which stats do it." in said, said)
for i in (1, 0): click(arrows(a.up_buy_box)[i]); check(until(lambda: words(a.up_buy_box).count("YOUR NUMBERS") == 2 - i), words(a.up_buy_box))
check(words(a.up_buy_box).count("Counted with the ones above it on.") == 1 and "→" in words(a.up_buy_box) and "KEPT" not in words(a.up_buy_box), words(a.up_buy_box))
one, two = (next(r for k, r in a.why_got.items() if k[3] == x["item"]["text"] and k[2] == x["slot"] and json.loads(k[6]) == [{}, {rows[0]["slot"]: rows[0]["item"]["raw"]}][i]) for i, x in enumerate(rows))
check(one["with"] == rows[0]["item"]["new"] == two["now"] and two["with"] == rows[1]["item"]["new"] and "Keep it" not in words(a.up_buy_box), "each line goes on from the one above it")
class Thin(Bazaar):                                                 # the best ring for the money has no life on it
    def look(self, q): return super().look(q) + ([entry(4, "Thin Loop", *FIT, "Adds 5 to 90 Lightning damage to Spells", "60% increased Lightning Damage", who="T")] if kind_of(q) == "accessory.ring" else [])
a.trade_client = Thin(); a.up_stock.clear(); buy("8"); check("Thin Loop" in got() and shut(a.up_buy_box)[got().index("Thin Loop")] == "▸", ("a new one: closed", got(), shut(a.up_buy_box))); click(arrows(a.up_buy_box)[got().index("Thin Loop")]); check(until(lambda: "Keep it" in words(a.up_buy_box)), words(a.up_buy_box))
coin("Chaos"); v["up_money"].set("3"); before_ = a.up_buy_plan; seen_, say_ = [], a._up_say; a._up_say = lambda w, text, *k: (seen_.append(text), say_(w, text, *k))[1]; button(a.up_buy_box, "Keep it").invoke(); a.update(); check((v["up_money"].get(), v["up_money_in"].get()) == ("8", "Divine"), "the new plan is for the same money as the one he clicked in")
check(any("The list above first, then a new plan with it" in x for x in seen_) and json.loads(v["up_keep"].get()) == {"Ring 1": ["+40 to maximum Life"]}, ("said while the list is worked out (on a slow screen that is over before the next look)", seen_, plan_says(), v["up_keep"].get())); a._up_say = say_
check(done() and until(lambda: a.up_buy_plan is not before_ and not a.up_buy_busy) and not a.up_buy_next and "changed since" not in plan_says() and sorted(got()) == ["Good Loop", "Life Cord"], ("a new plan, every ring in it has the life", got(), plan_says())); v["up_keep"].set("{}"); a._up_again(); check(done(), ""); a.trade_client = Bazaar(); a.up_stock.clear()
# he bought one of them: from then on he has what is left, also for the new plan after Keep it (that one was for the whole 8 again: the number check of 25 Dec 2026)
a.trade_client = Thin(); a.up_stock.clear(); buy("8"); cord = next(x for x in a.up_buy_plan["rows"] if x["item"]["name"] == "Life Cord"); left_ = U.plain(8 - cord["item"]["price"]); a._up_buy_got(cord); check(done() and (v["up_money"].get(), v["up_money_in"].get()) == (left_, "Divine"), ("what he has left stands in the box", v["up_money"].get(), left_))
before_ = a.up_buy_plan; key_ = next(("buy", x["slot"], x["item"]["text"]) for x in a.up_buy_plan["rows"] if x["item"]["name"] == "Thin Loop"); a.why_open.add(key_); a._up_buy_show(); check(until(lambda: "Keep it" in words(a.up_buy_box)), words(a.up_buy_box)); v["up_money"].set("70"); coin("Exalted"); button(a.up_buy_box, "Keep it").invoke(); a.update()
check((v["up_money"].get(), v["up_money_in"].get()) == (left_, "Divine") and done() and until(lambda: a.up_buy_plan is not before_ and not a.up_buy_busy), ("the new plan goes by it", v["up_money"].get(), v["up_money_in"].get())); check(a.up_buy_plan["rows"] and cord["item"]["price"] + a.up_buy_plan["rows"][-1]["paid"] <= 8 + 1e-9, ("in all no more than he had", cord["item"]["price"], [(x["item"]["name"], x["paid"]) for x in a.up_buy_plan["rows"]]))
a.up_buy_plan["money"] = ("8", "Divine"); a._up_wear([]); check(done(), ""); v["up_money"].set("5"); check(a._up_left() == "5", "less in the box, in the same orb: that counts"); v["up_money"].set("20"); check(a._up_left() == "8", "more in the box: not that"); v["up_money"].set("x"); check(a._up_left() == "8", "nothing to read in the box"); v["up_keep"].set("{}"); a._up_again(); check(done(), ""); a.up_buy_plan = None; a.trade_client = Bazaar(); a.up_stock.clear()
# what can't be counted is said, a price of now beats the one from before, and another league's name while the prices come in changes nothing
class Odd(Bazaar):
    def look(self, q): return super().look(q) + ([entry(1, "Mirror Cord", "+150 to maximum Life", base="Plate Belt", cur="mirror-shard", who="E"), entry(1, "Next Cord", "+150 to maximum Life", base="Belt From The Next Patch", who="F")] if kind_of(q) == "accessory.belt" else [])
a.trade_client = Odd(); a.up_stock.clear(); said = buy("8"); check(sorted(got()) == ["Good Loop", "Life Cord"] and "2 more can't be counted: no price in an orb the app knows, or a base Path of Building doesn't know yet." in said, said)
class Cheaper(Bazaar):
    def look(self, q): return [dict(e, listing=dict(e["listing"], price={"amount": 3, "currency": "divine"})) if e["item"]["name"] == "Good Loop" else e for e in super().look(q)]
a.trade_client = Bazaar(); a.up_found.clear(); a._up_pick("Ring 1"); a._up_find("rare"); check(until(lambda: not a.up_trading), ""); a.trade_client = Cheaper(); a.up_stock.clear(); real_ = a._sync_prices; was = v["league"].get()
a._sync_prices = lambda: (v["league"].set("The new one"), real_())[1]; said = buy("8"); a._sync_prices = real_; a._up_still_true(); check([x["item"]["price"] for x in a.up_buy_plan["rows"] if x["item"]["name"] == "Good Loop"] == [3.0] and "3 div" in plan_says(), plan_says())
v["league"].set(was); a.up_found.clear(); a.up_stock.clear(); a.trade_client = Bazaar()
# found at one rate, bought at another: every price of a plan counts at the rates of the plan
a.up_buy_plan = None; rates_ = a._rates; a._rates = lambda: (20.0, 10.0); a._up_pick("Ring 1"); a._up_find("rare"); check(until(lambda: not a.up_trading), ""); a._rates = lambda: (20.0, 5.0); coin("Exalted"); a.up_stock.clear()
class Few(Bazaar):                                                  # the site's list has the cheap ring no more, only the search from before knows it
    def look(self, q): return [e for e in super().look(q) if e["item"]["name"] not in ("Cheap Loop", "Good Loop")]
a.trade_client = Few(); said = buy("75"); check("Cheap Loop" not in got(), ("100 Exalted Orbs, but only 75 to spend", got(), said)); said = buy("120"); i = got().index("Cheap Loop")
check(sum(x["item"]["price"] for x in a.up_buy_plan["rows"]) * 100 <= 120 and abs(a.up_buy_plan["rows"][i]["item"]["price"] - 1) < 1e-9 and "2 items for ≈ 110 ex" in said, (said, [(x["item"]["name"], x["item"]["price"]) for x in a.up_buy_plan["rows"]]))
a._rates = rates_; coin("Divine"); a.up_found.clear(); a.up_stock.clear(); a.up_buy_plan = None; a.trade_client = Bazaar()
said = buy("8"); opened.clear(); button(a.up_buy_box, "Open").invoke(); check(len(opened) == 1 and ("Me%231" in opened[0] or "B%231" in opened[0]), opened)
seen = lambda w: 0 <= w.winfo_rooty() - a.winfo_rooty() < 900
a.geometry("1300x600+0+0"); a.update(); a._up_scroll(a.up_buy_card); a.update(); check(seen(a.up_buy_card), "the card is in view")
first = a.up_buy_plan["rows"][0]; button(a.up_buy_box, "I got it").invoke(); check(done() and until(lambda: seen(a.up_buy_card) and seen(a.up_buy_note), 5), ("back at the plan when the page is worked out again", a.up_buy_card.winfo_rooty())); a.geometry("1300x940+0+0"); a.update(); check(done() and a.up_rows[first["slot"]]["worn"]["title"] == first["item"]["name"], "he bought the first one")
said = plan_says(); check("(now " + a.up_bars["Damage"][1].cget("text") + ")" in said and shut(a.up_buy_box) == "▸", ("the percentage of now, as in the bar", a.up_bars["Damage"][1].cget("text"), said)); check(said.count("yours now") == 1 and said.count("I got it") == 1 and "changed since" not in said and len(a.up_buy_plan["rows"]) == 2, ("the rest of the list stays", said))
a._up_set_weight("damage"); check(done() and "Something changed since" in plan_says(), plan_says()); a._up_set_weight("both"); check(done() and "changed since" not in plan_says(), plan_says())
a._up_pick(first["slot"]); button(a.up_box, "Take it off again").invoke(); check(done() and "yours now" not in plan_says() and "changed since" not in plan_says(), plan_says())
a._up_got("Boots", it("Fast Trail", "Rawhide Boots", "30% increased Movement Speed")); check(done() and "Something changed since" in plan_says(), plan_says()); a._up_wear([]); check(done() and "changed since" not in plan_says(), plan_says())
a._up_got("Belt", it("Three Cord", "Linen Belt", "+5 to maximum Life", imp=["Has 3 Charm Slots"])); check(done(), ""); said = buy("8"); check("Life Cord" in said and said.count("You'd lose: all of your 3 charm slots.") == 1, ("what an item of the plan takes away", said)); a._up_wear([]); check(done(), "")
was = v["league"].get(); v["league"].set("A fourth one"); a._up_still_true(); check(a.up_buy_plan is None and "Good Loop" not in plan_says(), "items of another league"); v["league"].set(was)
a.up_stock.clear(); a.trade_client = Slow(); a.up_buy_btn.invoke(); a.update(); check(a.up_buy_btn.cget("text") == "Stop" and until(lambda: "Asking the trade site: " in a.up_buy_note.cget("text") and "1 of " in a.up_buy_note.cget("text"), 5), plan_says()); a.up_buy_btn.invoke()
check(not a.up_buy_busy and a.up_buy_btn.cget("text") == "Make a plan" and "What to buy with it" in plan_says(), plan_says()); a.trade_client = Bazaar(); buy("8"); a.up_stock.clear(); a.trade_client = Slow(); time.sleep(0.7)
a.up_buy_btn.invoke(); a.update(); a._up_set_weight("damage"); check(not a.up_buy_busy and "You changed something, so the plan was stopped.\nSomething changed since" in plan_says() and "I got it" in plan_says(), ("the one from before is still there", plan_says())); a._up_set_weight("both"); check(done(), ""); time.sleep(0.7); a.update()
site.answer = TR.RateLimited("too many requests: try again in 10 minutes"); a.trade_client = site; check("The trade site is busy (too many requests: try again in 10 minutes)." in buy("8") and str(a.up_buy_note.cget("fg")) == m.RED, plan_says()); site.answer = OSError("x"); check("The trade site didn't answer" in buy(), plan_says()); site.answer = None
class Half(Bazaar):                                                 # the site gets tired after the first place
    def look(self, q):
        if kind_of(q) == a.half: raise TR.RateLimited("later")
        return super().look(q)
order = [x["slot"] for x in U.order(list(a.up_rows.values()))[0]]; a.half = {"Ring 1": "accessory.ring", "Belt": "accessory.belt"}[max(("Ring 1", "Belt"), key=order.index)]; a.up_stock.clear(); a.trade_client = Half(); said = buy("8")
check(len(a.up_buy_plan["rows"]) == 1 and f"The trade site got busy, so " in said and "not in it" in said and max(("Ring 1", "Belt"), key=order.index) in said.split("got busy, so ")[1].split(" not in it")[0], said)
keep = v["orb_prices"].get(); v["prices_when"].set(""); v["orb_prices"].set("{}"); check("There are no prices yet and poe.ninja doesn't answer" in buy("8"), plan_says()); v["orb_prices"].set(keep); v["prices_when"].set(str(time.time() - 3 * 86400)); a.up_stock.clear(); a.trade_client = Bazaar()
check("Counted with prices 3 days old: press Load prices" in buy("8"), plan_says()); v["prices_when"].set(str(time.time()))
class Waits(Bazaar):
    def look(self, q): self.brake.pause = self.clock() + 200; time.sleep(1.4); self.brake.pause = 0; return super().look(q)
a.up_stock.clear(); a.trade_client = Waits(); a.up_buy_btn.invoke(); check(until(lambda: "It allows only so many questions in ten minutes: going on in 3 min" in a.up_buy_note.cget("text"), 9), plan_says()); a.up_buy_btn.invoke(); until(lambda: False, 2)
a.up_found.clear(); a.trade_client = Bazaar(); a.up_stock.clear(); site.answer = None; a._up_pick("Ring 1"); a.trade_client = site; find(); a.trade_client = Bazaar(); check(buy("8") and a.up_buy_plan["tried"] == 3 + 1 + 2, ("what he found for one place counts, too", a.up_buy_plan["tried"]))
a.trade_client = site

# ---- he got it, and takes it off again
find(); button(a.up_sale_box, "I got it").invoke(); check(done(), a.up_state)
check(a.up_rows["Ring 1"]["worn"]["title"] == "Good Loop" and a.build.item_name("Ring 1").startswith("Good Loop") and BD.Build(a._own()).item_name("Ring 1").startswith("Old Loop"), "on his character here, not in his file's code")
check("With the 1 new item you got since" in a.en_note.cget("text") and "since last time" in " ".join(x[3].cget("text") for x in a.up_bars.values()) and "+" in a.up_bars["Damage"][3].cget("text"), (a.en_note.cget("text"), [x[3].cget("text") for x in a.up_bars.values()]))
a._up_pick("Ring 1"); button(a.up_box, "Take it off again").invoke(); check(done() and a.up_rows["Ring 1"]["worn"]["title"] == "Old Loop" and not a._own_got(), "taken off")

# ---- his file is saved again, half written, gone
time.sleep(0.02); open(FILE, "w", encoding="utf-8").write(OWN[:4000]); until(lambda: False, 4); check(a.up_state == "done" and a.up_rows["Ring 1"]["worn"]["title"] == "Old Loop", "a file that is just being written changes nothing")
open(FILE, "w", encoding="utf-8").write(U.wear(OWN, "Boots", it("New Trail", "Rawhide Boots", "30% increased Movement Speed", "+90 to maximum Life"))); check(until(lambda: a.up_rows.get("Boots") and a.up_rows["Boots"]["worn"]["title"] == "New Trail", 30) and done(), "saved again: read again")
os.remove(FILE); check(until(lambda: "isn't there any more" in a.up_onote.cget("text"), 8) and a.up_state == "done", a.up_onote.cget("text"))

# ---- the Build page shows him, the planner the guide
a.tabs.select(page["Build"]); a.update(); check("New Trail" in words(a.bd_gear) and a.en_plan.cget("text") == "Plan the guide's item" and until(lambda: "What each line gives you" in words(a.en_lines)), words(a.bd_gear))
check("your own character" in str(a.bd_note.cget("text")), a.bd_note.cget("text"))
a._clip_get = lambda: BD.encode(OWN.replace('level="80"', 'level="81"', 1)); a.bd_text.delete("1.0", "end"); a._bd_paste(); a.update()
check(a.build.level == 81 and a.pb.level == 95 and v["own_file"].get() == "" and "From a pasted code" in a.up_onote.cget("text"), ("a code pasted on the Build page is his character, too, and the file isn't read any more", a.build.level, a.pb.level, v["own_file"].get()))
a.tabs.select(page["Upgrades"]); check(done(), ""); a._up_mine(BD.encode(OWN)); check(done(), "")
a._up_got("Ring 1", U.listing_text(SALE[0]["item"])); check(done(), ""); a._save_config(quiet=True)
check(not os.path.exists(m.ERROR_LOG), open(m.ERROR_LOG).read()[-900:] if os.path.exists(m.ERROR_LOG) else "")
a._close(); time.sleep(0.5); check(a.en.p is None, "the engine ends with the app")
print("window ok", flush=True); os._exit(0)
