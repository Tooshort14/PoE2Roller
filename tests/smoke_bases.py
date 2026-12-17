# Base dropdown and per-base stat lists. Run: python tests/smoke_bases.py
import os
__file__ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "smoke_chaos.py")
exec(open(__file__).read().split("a=m.App()")[0])
a = m.App()
a.clog.enabled = False   # tests never write a craft log
P = a.pool
print("item types with bases:", len(P.data), "| total bases:", sum(len(v) for v in P.data.values()))
empty = [c for c in a.affixes.class_names() if not P.variants(c)]
print("item types in the stat list with no base:", empty)
for mode in ("chaos", "ta"):
    p = m.StatPicker(a, mode)
    p._select_class("Wands")
    print(mode, "default wand base:", p.variant_var.get(), "| shown:", p.base_lbl.config.call_args_list[-1][1]["text"])
    names = lambda: {f.label() for f in a.affixes.families("Wands") if p._on_base(f)}
    p._set_base("Volatile Wand")
    fire = names()
    print("  Volatile Wand: fire spell stat?", any("Fire" in l and "Spell" in l for l in fire) or any("Fire Damage" in l for l in fire),
          "| cold spell stat?", any("Cold Damage" in l for l in fire), "| stats:", len(fire))
    p._set_base("Frigid Wand")
    cold = names()
    print("  Frigid Wand: cold?", any("Cold Damage" in l for l in cold), "| fire?", any("Fire Damage" in l for l in cold))
    p._select_class("Body Armours")
    menu = m.BaseMenu(p, p.base_field, P, "Body Armours", p.variant_var.get(), p._set_base)
    menu.q.set("vaal"); menu._fill(); print("  search 'vaal':", menu.count.config.call_args_list[-1][1]["text"])
    menu.q.set(""); menu._toggle("Armour (Str)"); print("  fold Armour (Str):", "Armour (Str)" in menu.closed)
    menu._pick("Vaal Mantle" if "Vaal Mantle" in P.variants("Body Armours") else P.variants("Body Armours")[0])
    print("  picked:", p.variant_var.get(), "->", p.base_lbl.config.call_args_list[-1][1]["text"])
a.set_targets("Wands", [], "Volatile Wand"); a.targets = [m.AX.Target(a.affixes.family("Wands", "Prefix", [f.family for f in a.affixes.families("Wands") if f.affix == "Prefix"][0]), ("T1",))]
a._refresh_targets(); print("main tab:", a.class_lbl.config.call_args_list[-1][1]["text"])
