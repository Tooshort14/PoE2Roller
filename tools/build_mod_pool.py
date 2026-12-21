import json, csv, re
from collections import defaultdict, OrderedDict
import os
ROOT=os.path.join(os.path.dirname(os.path.abspath(__file__)),"..","data","")
D=os.environ.get("POE2_DATA","/home/claude/data/poe2_1.0/data/")
mods=json.load(open(D+"mods.json")); mbb=json.load(open(D+"mods_by_base.json")); bases=json.load(open(D+"base_items.json"))
classes={r["Item class"] for r in csv.DictReader(open(ROOT+"PoE2_T1_T2_affixes.csv",encoding="utf-8"))}
ATTR={"str_armour":"Armour (Str)","dex_armour":"Evasion (Dex)","int_armour":"Energy Shield (Int)","str_dex_armour":"Armour/Evasion (Str/Dex)","str_int_armour":"Armour/ES (Str/Int)","dex_int_armour":"Evasion/ES (Dex/Int)","str_dex_int_armour":"Armour/Evasion/ES"}
ELEM=("fire","cold","lightning","chaos")
def weight(m,tags):
    for sw in m.get("spawn_weights",[]):
        if sw["tag"] in tags: return sw["weight"]
    return 0
def group_of(cls, tags, names, pool=None):
    t=set(tags)
    fams={m[0] for k in ("prefix","suffix") for m in (pool or {}).get(k,[])}
    if cls=="Jewels": return names[0]
    g=next((ATTR[x] for x in tags if x in ATTR), None)
    if g is None:
        no=[e for e in ELEM if f"no_{e}_spell_mods" in t]
        if len(no)==3: g=[e for e in ELEM if e not in no][0].title()+" spells"
        elif no==["fire","cold","lightning"] or len(no)==4:
            g="Physical spells" if any("PhysicalSpell" in f for f in fams) else "Chaos spells"
        elif "cannon" in t: g="Cannons"
        elif "not_for_sale" in t: g="Special"
        elif all(n.startswith("Golden") for n in names): g="Golden (no defences)"
        else: g="Standard"
    if "runeforged" in t: g+=" · Runeforged"
    return g
pools_out={}; bases_out={}
for cls in sorted(classes):
    g=mbb[cls]; pools=OrderedDict(); blist={}
    for ts,v in g.items():
        tags=ts.split(","); tset=set(tags)
        rel=[bases[x] for x in v["bases"] if bases.get(x,{}).get("release_state")=="released"]
        if not rel: continue
        pool={"prefix":[],"suffix":[]}
        for gt in ("prefix","suffix"):
            for fam,ml in ((v["mods"] or {}).get(gt) or {}).items():
                for mid,lvl in ml.items():
                    m=mods.get(mid)
                    if not m or m.get("is_essence_only"): continue
                    w=weight(m,tset)
                    if w>0: pool[gt].append([fam,mid,lvl,w,m.get("groups") or [fam]])
        key=json.dumps(pool,sort_keys=True)
        if key not in pools: pools[key]=str(len(pools))
        names=sorted({b["name"] for b in rel})
        grp=group_of(cls,tags,names,pool)
        if not (pool["prefix"] or pool["suffix"]): continue          # no normal mods (unique-only bases)
        for b in rel:
            n=b["name"]; lvl=b.get("drop_level") or 0
            if n.startswith("["): continue                            # [DNT] placeholder bases
            if n in blist and blist[n][1]>=lvl: continue
            blist[n]=[grp,lvl,pools[key]]
    pools_out[cls]={k:json.loads(p) for p,k in pools.items()}
    order=sorted(blist.items(), key=lambda kv:(kv[1][0]!="Standard", kv[1][0], -kv[1][1], kv[0]))
    bases_out[cls]=[[n,gp,lv,k] for n,(gp,lv,k) in order]
json.dump({"pools":pools_out,"bases":bases_out},open(ROOT+"PoE2_mod_pool.json","w"),separators=(",",":"))
import os; print("size", os.path.getsize(ROOT+"PoE2_mod_pool.json"))
for cls in ("Wands","Staves","Crossbows","Body Armours","Rings","Jewels","Waystones","Tablet"):
    gs=OrderedDict()
    for n,gp,lv,k in bases_out[cls]: gs.setdefault(gp,[]).append(f"{n}({lv})")
    print(f"{cls}: {len(bases_out[cls])} bases, {len(pools_out[cls])} pools; groups:", {k:len(v) for k,v in gs.items()})
print("Wands groups:", {gp:[n for n,g,l,k in bases_out['Wands'] if g==gp][:3] for gp in {b[1] for b in bases_out['Wands']}})
