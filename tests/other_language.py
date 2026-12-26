"""For the tests: a copied English item as the game would copy it in another language, with the game's own words (poe2_lang.Words). None when
that can't be made. The mods' names and tags are left out ("Xyz", "Abc"): the lists don't have them."""
import re

import poe2_lang as LN


def other(text, w, lang):
    d, back, names = w.d, {}, {}
    for src in (d["stats"], d["weapon"]):
        for k, v in src.items():
            back.setdefault(LN.key(v), k)
    for k, v in d["items"].items():
        names.setdefault(v, k)
    turn = lambda x: {v: k for k, v in d[x].items()}
    labels = {**turn("labels"), **turn("top")}
    kinds, flags, rar, lines = turn("kinds"), turn("flags"), turn("rarity"), turn("lines")
    out, head = [], 0
    for ln in text.split("\n"):
        lab = next((k for k in labels if ln.startswith(k)), None)
        if ln == "--------":
            head += 1; out.append(ln)
        elif ln.startswith("{"):
            m = re.match(r'\{ ((?:Fractured |Desecrated |Crafted )*)(.*?)(?: "(.*?)")?(?: \(Tier: (\d+)\))?(?: — .*)? \}', ln)
            if not m or m.group(2) not in kinds:
                return None
            fl = " ".join(flags[x] for x in m.group(1).split())
            q = ("« ", " »") if "«" in w.d["tier"] + "".join(d["kinds"]) or lang == "Français" else ('"', '"')
            out.append("{ " + (fl + " " if fl else "") + kinds[m.group(2)] + (f' {q[0]}Xyz{q[1]}' if m.group(3) else "") +
                       (f" ({d['tier']}{m.group(4)})" if m.group(4) else "") + " — Abc }")
        elif ln.startswith("Rarity:"):
            out.append(LN.RARITY[lang] + " " + rar[ln[8:]])
        elif ln.startswith("Item Class:"):
            out.append(labels["Item Class:"] + " ???")
        elif lab:
            out.append(labels[lab] + ln[len(lab):])
        elif not head:
            best = max((n for n in names if n in ln), key=len, default="")
            out.append(ln.replace(best, names[best]) if best else ln)
        elif ln in lines:
            out.append(lines[ln])
        else:
            tail = re.search(r" \((?:rune|implicit|enchant|crafted|fractured|desecrated)\)$", ln)
            body, fixed_ = ln[:tail.start()] if tail else ln, ""
            if body.endswith(" — Unscalable Value"):
                body, fixed_ = body[:-len(" — Unscalable Value")], " " + d["fixed"]
            nums = [x.group(0) for x in LN._NUM.finditer(body)]
            k = back.get(LN.key(body))
            if k is None or "\n" in str(k):
                out.append(ln)
                continue
            if k.count("#") != len(nums):
                fixed = [n for n in nums if n in k]
                nums = [n for n in nums if n not in fixed]
                if k.count("#") != len(nums):
                    return None
            for n in nums:
                k = k.replace("#", n.replace(".", ",") if lang != "日本語" else n, 1)
            out.append(k + fixed_ + (tail.group(0) if tail else ""))
    return "\n".join(out)
