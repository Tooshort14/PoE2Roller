"""Build data/PoE2_T1_T2_affixes.csv (T1 and T2 of every rollable mod per item class) from the RePoE PoE2
export. POE2_DATA = folder with mods.json, mods_by_base.json, base_items.json (default: the 1.0 export)."""
import json, re, csv, sys
from collections import defaultdict
import os
D=os.environ.get("POE2_DATA","/home/claude/data/poe2_1.0/data/")
OUT=os.path.join(os.path.dirname(os.path.abspath(__file__)),"..","data","PoE2_T1_T2_affixes.csv")
mods=json.load(open(D+"mods.json")); mbb=json.load(open(D+"mods_by_base.json")); bases=json.load(open(D+"base_items.json"))
SKIP={"Hidden Items","Microtransactions","Fishing Rods","Contracts","Blueprints","Heist Gear","Heist Tools","Heist Cloaks","Heist Brooches","Heist Targets","Expedition Logbooks","Expedition Logbook","Memories","Sentinels","Inscribed Ultimatum","Misc Map Items","Coin",""}
ATTR={"str_armour":"Armour (Str)","dex_armour":"Evasion (Dex)","int_armour":"Energy Shield (Int)","str_dex_armour":"Armour/Evasion (Str/Dex)","str_int_armour":"Armour/ES (Str/Int)","dex_int_armour":"Evasion/ES (Dex/Int)","str_dex_int_armour":"Armour/Evasion/ES"}
def _clean(t): return re.sub(r"\[([^\]|]+)\|([^\]]+)\]", r"\2", re.sub(r"\[([^\]|]+)\]", r"\1", t or "")).replace("\n"," / ")
_RNG = re.compile(r"\((-?\d+(?:\.\d+)?)-(-?\d+(?:\.\d+)?)\)")
def clean(t):
    """Mod text without markup, every range written low to high ("(20-10)% reduced" -> "(10-20)% reduced")."""
    return _RNG.sub(lambda m: "(%s-%s)" % (m.group(2), m.group(1)) if float(m.group(1)) > float(m.group(2)) else m.group(0), _clean(t))
rows=[]; agg=defaultdict(set); allbases=defaultdict(set)
for cls,g in mbb.items():
    if cls in SKIP: continue
    for ts,v in g.items():
        rel=[bases[x]["name"] for x in v["bases"] if bases.get(x,{}).get("release_state")=="released"]
        if not rel: continue
        tags=ts.split(",")
        if cls=="Jewels": label=", ".join(sorted(set(rel)))
        else: label=next((ATTR[t] for t in tags if t in ATTR), "All")
        allbases[cls].add(label)
        for gt in ("prefix","suffix"):
            for fam,ml in ((v["mods"] or {}).get(gt) or {}).items():
                ml={k:l for k,l in ml.items() if k in mods and not mods[k].get("is_essence_only")}
                if not ml: continue
                order=sorted(ml, key=lambda k:(ml[k], k), reverse=True)
                agg[(cls,gt,fam,tuple(order))].add(label)
out=[]
for (cls,gt,fam,order),labels in agg.items():
    applies="All" if labels==allbases[cls] else ", ".join(sorted(labels))
    for i,tier in enumerate(order[:2]):
        m=mods[tier]
        out.append({"Item class":cls,"Applies to":applies,"Affix":gt.title(),"Mod family":fam,"Tier":f"T{i+1}",
          "Tiers in family":len(order),"Mod":clean(m["text"]),"Affix name":m.get("name",""),"Item level":m["required_level"],"Mod ID":tier})
out.sort(key=lambda r:(r["Item class"],r["Applies to"]!="All",r["Applies to"],r["Affix"],r["Mod family"],r["Tier"]))
CAT={"Weapons":"Bows Claws Crossbows Daggers Flails|One Hand Axes|One Hand Maces|One Hand Swords|Quarterstaves Sceptres Spears Staves Talismans|Two Hand Axes|Two Hand Maces|Two Hand Swords|Wands Traps",
     "Off-hand":"Bucklers Foci Quivers Shields|Tower Shields|Crest Shields|Targes","Armour":"Body Armours|Boots Gloves Helmets",
     "Jewellery":"Amulets Belts Rings","Jewels":"Jewels","Flasks & charms":"Charms|Life Flasks|Mana Flasks",
     "Endgame":"Tablet Waystones","Sanctum relics":"Relics"}
cat_of={}
for c,s in CAT.items():
    for part in s.split("|"):
        if " " in part and part.split()[0] in ("One","Two","Body","Life","Mana","Tower","Crest"): cat_of[part]=c
        else:
            for x in part.split(): cat_of[x]=c
FIELDS=["Category","Item class","Applies to","Affix","Tier","Mod","Item level","Mod family","Affix name","Tiers in family","Mod ID"]
for r in out: r["Category"]=cat_of.get(r["Item class"],"Other")
w=csv.DictWriter(open(OUT,"w",newline="",encoding="utf-8"),fieldnames=FIELDS); w.writeheader(); w.writerows(out)
print(len(out),"rows"); from collections import Counter
print(Counter(r["Item class"] for r in out))
