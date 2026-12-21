# Stress run for the Build crafter and Appraise (2026-12-21): every stage and item of real builds, every floor
# option, every box view, warnings, prices lines, save-up; Appraise hints for a made-up magic item of every listed
# item type. Not a smoke test (needs build files): python tests/stress_new.py FILE... ; prints every error found.
import os, sys, json, traceback, glob
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
__file__ = os.path.join(ROOT, "tests", "smoke_chaos.py")
exec(open(__file__).read().split("a=m.App()")[0])
import poe2_pobcraft as PC
import poe2_appraise as AP
import poe2_affixes as AXM
errors, done = [], {"items": 0, "floors": 0, "views": 0, "hints": 0}
a = m.App()
a.clog.enabled = False
a._save_config = lambda *x, **k: None
a.after = lambda ms, f=None, *x: f(*x) if f else None
for k, v in (("pb_stage", ""), ("build_code", ""), ("pb_extra", "[]"), ("pb_file", ""), ("pb_done", "[]"),
             ("pb_floors", "{}"), ("pb_prices", "{}")):
    a.vars[k].set(v)


def guard(what, fn, *args):
    try:
        return fn(*args)
    except Exception:
        errors.append((what, traceback.format_exc()))


def walk_build(label):
    if not a.pb:
        errors.append((label, "no build loaded: " + str(a.pb_note.config.call_args_list[-1:])))
        return
    for st in a.pb.stages:
        guard(f"{label} stage {st.title}", a._pb_stage, st.title)
        guard(f"{label} save-up {st.title}", a._pb_saveup_data, st)
        for i, it in enumerate(st.items):
            where = f"{label} / {st.title} / {it.slot} {it.name}"
            guard(where + " pick", a._pb_pick, i)
            guard(where + " warnings", a._pb_warnings, it)
            guard(where + " price lines", a._pb_price_lines, it)
            done["items"] += 1
            if a._pb_current_item() is not it:
                continue
            for v in PC.VIEWS:
                a.vars["g_box_view"].set(v)
                guard(where + f" box {v}", a._g_box_data)
                guard(where + f" draw box {v}", a._g_show_box)
                done["views"] += 1
            rows = a._g_rows()
            for ri, r in enumerate(rows):
                opts = a._g_floor_options(a.vars["g_class"].get(), a.vars["g_base"].get(), r.get("affix"),
                                          r.get("family"))
                for f, _lb in (opts[:1] + opts[-1:]) if opts else []:
                    guard(where + f" floor {r['family']} T{f}", a._g_set_floor, ri, f)
                    done["floors"] += 1
            guard(where + " show goal", a._g_show_goal)


for path in sys.argv[1:]:
    label = os.path.basename(path)
    if path.endswith(".zip") or path.endswith(".build"):
        guard(label + " load file", a._pb_load_path, path)
    else:
        code = open(path, encoding="utf-8").read().strip()
        a._clip_get = lambda c=code: c
        guard(label + " paste", a._pb_paste)
    walk_build(label)

# Appraise hints: a magic item with the two top stats from the list, for every listed item type and base
for cls in AP.WANTED:
    for base in list(a.pool.data.get(cls, {}))[:3]:
        fams = PC.families(a.pool.data[cls][base], a.extra.names)
        want = [f for f in fams if AP.wanted_label(cls, a.extra.names[f.tiers[0][0]][1])]
        pre = next((f for f in want if f.side == "prefix"), None)
        suf = next((f for f in want if f.side == "suffix"), None)
        lines = [f"Item Class: {cls}", "Rarity: Magic", base, "--------", "Item Level: 82", "--------"]
        for f, side in ((pre, "Prefix"), (suf, "Suffix")):
            if f is None:
                continue
            name, text = a.extra.names[f.tiers[0][0]][0], a.extra.names[f.tiers[0][0]][1]
            lines += [f'{{ {side} Modifier "{name}" (Tier: 1) }}'] + [p.strip() for p in AP.plain(text).replace(
                "#", "10").split(" / ")]
        text = "\n".join(lines) + "\n"
        info = guard(f"analyse {cls} {base}", AXM.analyze_item, text, a.affixes, a.pool, a.extra)
        if not info:
            continue
        h = guard(f"hint {cls} {base}", a._ap_hint, info, text)
        guard(f"draw {cls} {base}", a._ap_draw_item, info, text)
        guard(f"job {cls} {base}", a._ap_job, info, text)
        done["hints"] += 1
        if h and h["level"] not in ("look", "maybe") and (pre and suf):
            errors.append((f"hint {cls} {base}", f"two T1 list stats but the hint says {h}"))
print(done)
for what, err in errors:
    print("ERROR", what, "\n", err[-1500:])
print(len(errors), "errors")
