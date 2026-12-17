# Item check tab. Run: python tests/smoke_check.py
import os
__file__ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "smoke_chaos.py")
exec(open(__file__).read().split("a=m.App()")[0])
a = m.App()
a.clog.enabled = False   # tests never write a craft log
ITEM = """Item Class: Body Armours
Rarity: Rare
Doom Shell
Warlord Cuirass
--------
Armour: 1200
--------
Requires: Level 65, 121 Str
--------
Item Level: 82
--------
{ Fractured Prefix Modifier "Prime" (Tier: 1) — Life }
+(190-199) to maximum Life
{ Suffix Modifier "of the Volcano" (Tier: 3) — Elemental, Fire, Resistance }
+(31-35)% to Fire Resistance
--------
Fractured Item
"""
res = a.check_text(ITEM, popup=False)
print("title:", a.chk_title.config.call_args_list[-1][1]["text"])
print("summary:", a.chk_sum.config.call_args_list[-1][1]["text"])
for line in a.chk_lines: print(" ", line)
bad = a.check_text("hello", popup=False)
print("not an item:", a.chk_title.config.call_args_list[-1][1]["text"])
a.check_text(ITEM.replace(' (Tier: 1)', '').replace(' (Tier: 3)', '').replace('{ Fractured Prefix Modifier "Prime" — Life }\n', '').replace('{ Suffix Modifier "of the Volcano" — Elemental, Fire, Resistance }\n', ''))
print("plain copy:", a.chk_sum.config.call_args_list[-1][1]["text"])
print("hotkey f6:", m.HOTKEYS["check"], "| tab index:", a.check_tab_index)
# a unique, as the game copies it with Advanced Mod Descriptions on (1.0)
UNI = ("Item Class: Boots\r\nRarity: Unique\r\nBushwhack\r\nLizardscale Boots\r\n--------\r\nEvasion Rating: 182 "
       "(augmented)\r\n--------\r\nItem Level: 74\r\n--------\r\n+13% to Chaos Resistance (rune)\r\n--------\r\n"
       "{ Unique Modifier — Speed }\n25(15-25)% increased Movement Speed\r\n{ Unique Modifier — Evasion }\n"
       "54(50-80)% increased Evasion Rating\r\n{ Unique Modifier — Physical }\nPhysical Damage is Pinning — "
       "Unscalable Value\r\n--------\r\nCorrupted\r\n")
a.check_text(UNI, popup=False)
t = a.chk_title.config.call_args_list[-1][1]["text"]
su = a.chk_sum.config.call_args_list[-1][1]["text"]
print("unique:", t, "|", su)
print("  lines:", a.chk_lines)
assert "Bushwhack" in t and "Unique" in t, t
assert "Advanced Mod Descriptions" not in su and "57% on average" in su and "1 of 2 at the top" in su, su
assert a.chk_lines[1:] == ["[100%] Unique: 25(15-25)% increased Movement Speed",
                           "[13%] Unique: 54(50-80)% increased Evasion Rating",
                           "[—] Unique: Physical Damage is Pinning — Unscalable Value"], a.chk_lines
print("unique check OK")
