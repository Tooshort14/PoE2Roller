"""Builds data/PoE2_mod_extra.json: names/texts of all pool mods, desecrated pools per base, waystone/tablet mod table."""
import json, re
import os
D=os.environ.get("POE2_DATA","/home/claude/data/poe2_1.0/data/")
mods=json.load(open(D+"mods.json")); mbb=json.load(open(D+"mods_by_base.json")); bases=json.load(open(D+"base_items.json"))
pool=json.load(open("/home/claude/PoE2Roller/data/PoE2_mod_pool.json"))
def _ranges(t):
    # game files write some negative ranges backwards: "-(4-3)%" and "(24-20)% reduced"; show them low to high
    t = re.sub(r"-\((\d+)-(\d+)\)", lambda m: "(-%s--%s)" % (max(int(m[1]), int(m[2])), min(int(m[1]), int(m[2]))), t)
    return re.sub(r"\((\d+)-(\d+)\)", lambda m: "(%s-%s)" % tuple(sorted((int(m[1]), int(m[2])))), t)
def clean(t): return _ranges(re.sub(r"\[([^\]|]+)\|([^\]]+)\]", r"\2", re.sub(r"\[([^\]|]+)\]", r"\1", t or "")).replace("\n"," / "))
def weight(m,tags):
    for sw in m.get("spawn_weights",[]):
        if sw["tag"] in tags: return sw["weight"]
    return 0
names={}
for cls,pp in pool["pools"].items():
    for p in pp.values():
        for k in ("prefix","suffix"):
            for fam,mid,lvl,w,g in p[k]:
                m=mods[mid]; names[mid]=[m.get("name") or "", clean(m.get("text"))]
# desecrated pools, keyed like the normal pools: the base's pool key
des={}
for cls,blist in pool["bases"].items():
    want={b[0] for b in blist}; per={}
    for ts,v in mbb[cls].items():
        rel={bases[x]["name"] for x in v["bases"] if bases.get(x,{}).get("release_state")=="released"} & want
        if not rel: continue
        tags=set(ts.split(","))
        dp={"prefix":[],"suffix":[]}
        for mid,m in mods.items():
            if m["domain"]!="desecrated" or m["generation_type"] not in dp: continue
            w=weight(m,tags)
            if w>0:
                dp[m["generation_type"]].append([m.get("type") or mid, mid, m["required_level"], w, m.get("groups") or [mid]])
                names[mid]=[m.get("name") or "", clean(m.get("text"))]
        for n in rel: per[n]=dp
    des[cls]=per
# waystone and tablet mods with their bonuses
BONUS={"map_map_item_drop_chance_+%_final_from_map":"waystones","map_item_drop_rarity_+%_final_from_map":"rarity",
       "map_pack_size_+%_final_from_map":"pack","map_number_of_magic_and_rare_packs_+%_final_and_rare_monster_modifiers_chance_+%_final_from_map":"magic_rare",
       "map_monster_potency_+%_final_from_map":"effectiveness"}
maps={}
for cls in ("Waystones","Tablet"):
    rows={}
    for key,p in pool["pools"][cls].items():
        for k in ("prefix","suffix"):
            for fam,mid,lvl,w,g in p[k]:
                rows[mid]=(k,fam,lvl)
    for cls_d,per in des.get(cls,{}).items(): pass
    for n,dp in des.get(cls,{}).items():
        for k in ("prefix","suffix"):
            for fam,mid,lvl,w,g in dp[k]: rows[mid]=(k,fam,lvl,"desecrated")
    if cls=="Waystones":
        # mods poe2db lists on waystones that carry no roll weight in the exported files: keep them in the table
        for mid,m in mods.items():
            if mid.startswith("Map") and mid not in rows and m.get("domain")=="area" and m.get("generation_type") in ("prefix","suffix") \
               and not mid.startswith("MapSimulacrum") and any(st["id"]=="map_map_item_drop_chance_+%_final_from_map" or st["id"]=="map_map_item_drop_chance_+%" for st in m["stats"]):
                rows[mid]=(m["generation_type"],m.get("type") or mid,m["required_level"])
    out=[]
    for mid,info in rows.items():
        m=mods[mid]; b={}
        lines=[]
        for s in m["stats"]:
            if s["id"] in BONUS: b[BONUS[s["id"]]]=s["max"]
            elif s["id"]=="map_map_item_drop_chance_+%": b["waystones"]=s["max"]
        text=clean(m.get("text"))
        main=" / ".join(l for l in text.split(" / ") if not re.search(r"(?:more|increased) (Waystones|Rare Monsters$|Rarity|Pack size|Magic and Rare|Effectiveness)|Rare Monsters have \d+% more chance|Monsters have \d+% more Effectiveness", l)) or text
        out.append({"id":mid,"kind":info[0],"family":info[1],"level":info[2],"desecrated":len(info)>3,"name":m.get("name") or "","text":main,"full":text,"bonus":b})
    maps[cls]=sorted(out,key=lambda r:(r["kind"],r["family"],r["level"]))
json.dump({"names":names,"desecrated":{c:{n:k for n,k in v.items()} for c,v in des.items()},"maps":maps},open("/tmp/x.json","w"))
# compress desecrated: pools by key
dkeys={}; dout={}; dbase={}
for cls,per in des.items():
    dout[cls]={}; dbase[cls]={}
    for n,dp in per.items():
        s=json.dumps(dp,sort_keys=True)
        if s not in dkeys: dkeys[s]=str(len(dkeys))
        dout[cls][dkeys[s]]=dp; dbase[cls][n]=dkeys[s]
json.dump({"names":names,"desecrated_pools":dout,"desecrated_bases":dbase,"maps":maps},open("/home/claude/PoE2Roller/data/PoE2_mod_extra.json","w"),separators=(",",":"))
import os; print("size", os.path.getsize("/home/claude/PoE2Roller/data/PoE2_mod_extra.json"), "names", len(names))
for r in maps["Waystones"][:5]+[x for x in maps["Waystones"] if x["desecrated"]][:2]: print(r["kind"], r["level"], r["text"][:60], r["bonus"], "DES" if r["desecrated"] else "")
print("waystone mods:", len(maps["Waystones"]), "tablet mods:", len(maps["Tablet"]))
print("tablet sample:", [(r["text"][:50], r["bonus"]) for r in maps["Tablet"][:3]])
