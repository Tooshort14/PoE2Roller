"""The tags the game shows above a mod ("— Damage, Physical, Attack"), from its implicit_tags in mods.json. Used by
build_mod_extra.py and build_base_stats.py."""
import re

# Compared with real items (docs/crafting_mechanics.md, "Mod tags"): the game shows the file's tags in the file's order,
# without the ones that sum up others ("physical_damage") and without "defences", "resource", "bleed" and "flask"
HIDDEN = re.compile(r"(?:\w+_(?:damage|resistance|speed|critical)|flat_life_regen|defences|resource|bleed|flask|map_\w+)$")


def shown_tags(mod):
    """'damage physical attack' for a mod of mods.json."""
    return " ".join(t for t in mod.get("implicit_tags") or [] if not HIDDEN.match(t))
