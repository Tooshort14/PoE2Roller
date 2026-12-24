"""
The damage and survivability check (no GUI): what a new item does to the player's own build, calculated by Path of Building's own engine.

- data/pob_engine.zip holds that engine (MIT licence, github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2; packed by tools/build_engine.py).
  It is written in Lua and runs in LuaJIT (the library "lupa"), in a process of its own: it takes 3 seconds to start and about 400 MB, so it only
  runs while it is used (Engine.IDLE), and the window never waits for it.
- Engine: the window's side. ask(...) puts a question in the queue, the answer comes back through a function.
- serve(): the other side. One question and one answer per line, as JSON, over the process's own input and output. Nothing goes online.
- carry_over(): codes from Path of Building 0.26 and older keep the campaign's rewards (100 Spirit, life, resistances) in the settings, 0.27 on the
  tree. Without this an older code loses them. A code doesn't say which version wrote it, but it brings the numbers it had: Engine.load tries it
  as it is, then with the rewards, and keeps what comes closer.
- check(): the numbers the code brought along against the engine's own. Tried with three real builds, 24 Dec 2026: 0.26 gives all 345 numbers
  exactly, 0.27 all but the ones it corrects itself (a passive with 1,600 armour that 0.26 left out, one skill's damage).
- damage(), rows(), verdict(): the engine's numbers in the player's words.

Every number is an estimate: the engine knows the game's rules, not the player's fight.
"""
import json
import os
import queue
import re
import subprocess
import sys
import threading
import time
import xml.etree.ElementTree as ET
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
FILE = os.path.join(HERE, "data", "pob_engine.zip")
FLAG = "--pob-engine"
LEFT_OUT = {"Data/TradeSiteStats.lua": b"return {}", "Data/QueryMods.lua": b"return {}", "UpdateCheck.lua": b""}       # not packed: never asked for updates
PICTURES = (".png", ".jpg", ".zst", ".dds", ".webp")

# ---------------------------------------------------------------------------------------------------------------
# the engine's side
# ---------------------------------------------------------------------------------------------------------------
LUA = r'''
local read, asked = ...
loadfile = function(name)
  local s = read(name)
  if not s then return nil, "cannot open " .. tostring(name) end
  if s:sub(1, 1) == "#" then s = "--" .. s end
  return loadstring(s, "@" .. name)
end
dofile = function(name) return assert(loadfile(name))() end
io.open = function(name, mode)
  if mode and mode:find("[wa+]") then return nil, "nothing is written" end
  local s, at = read(name), 1
  if not s then return nil, name .. ": No such file or directory" end
  local f = {}
  function f:read(what)
    if what == "*a" or what == "a" or what == "*all" then local r = s:sub(at); at = #s + 1; return r end
    if at > #s then return nil end
    local e = s:find("\n", at, true) or #s + 1
    local r = s:sub(at, e - 1); at = e + 1; return r
  end
  function f:lines() return function() return f:read("*l") end end
  function f:seek() return #s end
  function f:close() end
  return f
end
io.read = function() error("the engine stopped: " .. tostring(__mainObject__ and __mainObject__.promptMsg)) end
os.execute, io.popen, os.remove, os.rename = nil, nil, nil, nil
package.path, package.cpath = "", ""
table.insert(package.loaders, 2, function(name)
  local file = name:gsub("%.", "/") .. ".lua"
  local s = read(file) or read(name .. "/init.lua")
  if s then return assert(loadstring(s, "@" .. file)) end
end)
utf8 = { reverse = string.reverse, gsub = string.gsub, find = string.find, sub = string.sub, match = string.match,
         next = function(s, i, d) i = i + d; if i < 1 or i > #s + 1 then return nil end; return i end }
package.loaded["lua-utf8"] = utf8
arg, print = {}, function() end
dofile("HeadlessWrapper.lua")

local GEAR = { "Weapon 1", "Weapon 2", "Helmet", "Body Armour", "Gloves", "Boots", "Amulet", "Ring 1", "Ring 2", "Ring 3", "Belt" }
local KEEP = { "Life", "Spirit", "EnergyShield", "Mana", "SpiritUnreserved", "LifeUnreserved", "ManaUnreserved", "Armour", "Evasion", "FireResist", "ColdResist", "LightningResist", "ChaosResist",
  "FireResistOverCap", "ColdResistOverCap", "LightningResistOverCap", "ChaosResistOverCap", "FireResistMax", "ColdResistMax", "LightningResistMax", "ChaosResistMax",
  "TotalEHP", "PhysicalMaximumHitTaken", "FireMaximumHitTaken", "ColdMaximumHitTaken", "LightningMaximumHitTaken", "ChaosMaximumHitTaken", "EffectiveMovementSpeedMod",
  "TotalDPS", "CombinedDPS", "AverageDamage", "AverageHit", "Speed", "CritChance", "Str", "Dex", "Int", "ReqStr", "ReqDex", "ReqInt", "EffectiveBlockChance", "LifeRegenRecovery", "EnergyShieldRecharge" }

local function numbers(o)
  local r = {}
  for _, k in ipairs(KEEP) do if type(o[k]) == "number" and o[k] == o[k] and math.abs(o[k]) < 1e15 then r[k] = o[k] end end
  if type(o.Minion) == "table" then r.MinionDPS = o.Minion.CombinedDPS or o.Minion.TotalDPS end
  return r
end
local function average() return build.calcsTab.mainEnv.player.mainSkill.skillData.showAverage and true or false end      -- damage a hit, not a second
local function real(name)                      -- the second weapon set has slots of its own
  local set = build.itemsTab.activeItemSet
  return (name == "Weapon 1" or name == "Weapon 2") and set and set.useSecondWeaponSet and name .. " Swap" or name
end
local function settle() for _ = 1, 3 do runCallback("OnFrame") end end
local function worn(slot) slot = real(slot); return build.itemsTab.items[build.itemsTab.slots[slot] and build.itemsTab.slots[slot].selItemId or 0] end
local function item_of(text)
  local ok, it = pcall(function() local i = new("Item"):Item(text); i:BuildModList(); return i end)
  if not ok or not it or not it.base then return nil end
  return it
end
local function places(it)
  local r = {}
  for _, name in ipairs(GEAR) do
    local slot = build.itemsTab.slots[real(name)]
    local third = name == "Ring 3" and not build.calcsTab.mainEnv.modDB:Flag(nil, "AdditionalRingSlot")
    if slot and not slot.inactive and not third and build.itemsTab:IsItemValidForSlot(it, real(name)) then r[#r + 1] = name end
  end
  if it.type == "Jewel" then
    for id, slot in pairs(build.itemsTab.sockets or {}) do
      if build.spec.allocNodes[id] and build.itemsTab:IsItemValidForSlot(it, slot.slotName) then r[#r + 1] = slot.slotName end
    end
  end
  return r
end
local do_ = {}
function do_.load(q)
  loadBuildFromXML(q.xml, "build"); settle()
  if __mainObject__.promptMsg then local m = __mainObject__.promptMsg; __mainObject__.promptMsg = nil; error(m) end
  local slots = {}
  for _, name in ipairs(GEAR) do local it = worn(name); if it then slots[name] = { name = it.name, base = it.baseName, type = it.type, rarity = it.rarity } end end
  local quests = 0
  for _, node in pairs(build.spec.allocNodes) do if node.isQuestReward then quests = quests + 1 end end
  return { now = numbers(build.calcsTab.mainOutput), slots = slots, quests = quests, tree = build.spec.treeVersion, main = build.mainSocketGroup, level = build.characterLevel, average = average() }
end
function do_.skills()
  local r, was = {}, build.mainSocketGroup
  for i, g in ipairs(build.skillsTab.socketGroupList) do
    if g.enabled and g.displaySkillList and #g.displaySkillList > 0 then
      build.mainSocketGroup, build.buildFlag = i, true; settle()
      local n = numbers(build.calcsTab.mainOutput)
      r[#r + 1] = { index = i, label = StripEscapes(g.displayLabel or ""), now = n, average = average() }
    end
  end
  build.mainSocketGroup, build.buildFlag = was, true; settle()
  return { skills = r, main = was }
end
function do_.skill(q)
  build.mainSocketGroup, build.buildFlag = q.index, true; settle()
  return { now = numbers(build.calcsTab.mainOutput), main = build.mainSocketGroup, average = average() }
end
function do_.item(q)
  local it = item_of(q.text)
  if not it then return { places = {}, unknown = true } end
  local calc, base = build.calcsTab:GetMiscCalculator()
  local r = {}
  for _, name in ipairs(places(it)) do
    local old = worn(name)
    r[#r + 1] = { slot = name, old = old and old.name or "", new = numbers(calc({ repSlotName = real(name), repItem = it })) }
  end
  local left = {}
  for _, l in ipairs(it.explicitModLines or {}) do if l.extra then left[#left + 1] = StripEscapes(l.line) end end
  return { now = numbers(base), places = r, left = left, name = it.name }
end
function do_.lines(q)
  -- what each line is worth on one item: worn as it is, and once without each of its lines
  local it = worn(q.slot)
  if not it then return { lines = {} } end
  local calc = build.calcsTab:GetMiscCalculator()
  local raw = it:BuildRaw()
  local whole, r = item_of(raw), {}
  if not whole then return { lines = {} } end
  local slot = real(q.slot)
  local now = numbers(calc({ repSlotName = slot, repItem = whole }))
  for i, l in ipairs(whole.explicitModLines) do
    local less = item_of(raw)
    table.remove(less.explicitModLines, i); less:BuildAndParseRaw()
    r[#r + 1] = { line = StripEscapes(l.line), new = numbers(calc({ repSlotName = slot, repItem = less })), extra = l.extra and true or false }
  end
  return { now = now, lines = r, name = it.name, base = it.baseName }
end
function do_.worth(q)
  -- what each line would bring: the item in this place without its own lines (or the base given, where nothing or a unique is worn), then
  -- with each of the given ones alone
  local calc, old = build.calcsTab:GetMiscCalculator(), worn(q.slot)
  local raw = q.base
  if old and old.rarity == "RARE" then
    local less = item_of(old:BuildRaw())
    less.explicitModLines = {}; less:BuildAndParseRaw(); raw = less:BuildRaw()
  end
  local bare = item_of(raw)
  if not bare then return { worth = {}, unknown = true } end
  local slot = real(q.slot)
  local base, r = numbers(calc({ repSlotName = slot, repItem = bare })), {}
  for i, line in ipairs(q.lines) do
    local it = item_of(raw .. "\n" .. line)
    r[i] = it and numbers(calc({ repSlotName = slot, repItem = it })) or false
  end
  return { now = base, worth = r }
end
return function(what, q) return do_[what](q) end
'''


def _reader(z, names):
    def read(name):
        name = (name.decode("utf-8", "replace") if isinstance(name, bytes) else str(name)).replace("\\", "/").lstrip("./")
        if name.lower().endswith(PICTURES):
            return b""                                    # the numbers don't need them, only that they are there
        if name in names:
            return z.read(name)
        return LEFT_OUT.get(name)
    return read


def _plain(v, lua_type):
    """A Lua table as Python's own lists and dictionaries."""
    if isinstance(v, bytes):
        return v.decode("utf-8", "replace")
    if lua_type(v) != "table":
        return v
    d = {k.decode() if isinstance(k, bytes) else k: _plain(x, lua_type) for k, x in v.items()}
    return [d[i] for i in range(1, len(d) + 1)] if all(isinstance(k, int) for k in d) else d              # an empty one: a list


def start_engine(path=FILE):
    """(ask function, version). ask("item", {...}) -> the answer as Python values. Raises when the engine or the library isn't there."""
    import lupa.luajit21 as lj
    z = zipfile.ZipFile(path)
    about = json.loads(z.read("engine.json"))
    lua = lj.LuaRuntime(encoding=None, unpack_returned_tuples=True, register_eval=False)
    call = lua.execute(LUA.encode(), _reader(z, set(z.namelist())), None)

    def table(v):
        if isinstance(v, str):
            return v.encode("utf-8", "replace")
        if isinstance(v, dict):
            return lua.table_from({k.encode(): table(x) for k, x in v.items()})
        if isinstance(v, (list, tuple)):
            return lua.table_from([table(x) for x in v])
        return v
    return lambda what, q: _plain(call(what.encode(), table(q)), lj.lua_type), about["version"]


class Gone(Exception):
    """The window closed: nobody is there for the answer."""


def serve(inp=None, out=None):
    """The engine's process: one question per line, one answer per line. It ends when the window does, quietly, whatever it was doing."""
    try:
        _serve(inp or os.fdopen(os.dup(0), "rb"), out or os.fdopen(os.dup(1), "wb", 0))
    except Gone:
        pass


def _serve(inp, out):
    def say(d):
        line = memoryview(json.dumps(d).encode() + b"\n")
        try:
            while line:
                line = line[out.write(line) or 0:]
            out.flush()
        except (OSError, ValueError):
            raise Gone from None
    try:
        ask, version = start_engine()
    except Exception as e:
        say({"id": 0, "error": f"{type(e).__name__}: {e}"[:400]})
        return
    say({"id": 0, "version": version})
    for line in inp:
        q = {}
        try:
            q = json.loads(line)
            t = time.time()
            say({"id": q["id"], "answer": ask(q["do"], q.get("with") or {}), "seconds": round(time.time() - t, 3)})
        except Gone:
            raise
        except Exception as e:
            say({"id": q.get("id"), "error": re.sub(r"\^(x[0-9A-Fa-f]{6}|\d)", "", f"{e}").strip()[:400]})


# ---------------------------------------------------------------------------------------------------------------
# the window's side
# ---------------------------------------------------------------------------------------------------------------
def missing():
    """What the check needs and isn't there: "library", "file" or ""."""
    import importlib.util
    if not getattr(sys, "frozen", False) and importlib.util.find_spec("lupa") is None:
        return "library"
    return "" if os.path.exists(FILE) else "file"


def command():
    if getattr(sys, "frozen", False):
        return [sys.executable, FLAG]
    return [sys.executable, os.path.join(HERE, "poe2_engine.py")]


class Engine:
    """Starts the engine's process for the first question and stops it when nobody asked for a while. Every answer comes to then(answer, error) on
    a thread of its own: the window passes it on to itself. The build is given once and again after a new start."""
    IDLE = 300                            # seconds without a question, then the memory is free again
    PATIENCE = 15                         # seconds it gets to end by itself. A packed app unpacks itself into a folder of 42 MB in the
                                          # temporary files and removes it at its end: killed, it leaves the folder behind, every time

    def __init__(self, cmd=None):
        self.cmd = cmd or command()
        self.q, self.p, self.version = queue.Queue(), None, ""
        self.build = None                 # the question that loads the build, asked again after a new start
        self.skill = None
        threading.Thread(target=self._run, daemon=True).start()

    def load(self, xml, then, saved=None):
        """saved: the numbers that came with the code (poe2_build.Build.stats)."""
        self.q.put(("load", {"xml": xml, "saved": saved or {}}, then, True))

    def pick_skill(self, index, then):
        self.skill = ("skill", {"index": index})
        self.q.put((*self.skill, then, False))

    def ask(self, what, with_, then):
        self.q.put((what, with_, then, False))

    def close(self):
        self.q.put(None)

    def _stop(self):
        p, self.p = self.p, None
        if p is not None:
            try:
                p.stdin.close()                   # no more questions: it ends by itself
            except Exception:
                pass
            try:
                p.wait(self.PATIENCE)
            except Exception:
                p.kill()

    def _start(self):
        flags = {"creationflags": 0x08000000 | 0x00004000} if sys.platform.startswith("win") else {}      # no window, below normal priority
        env = {k: v for k, v in os.environ.items() if not k.startswith(("_PYI", "_MEI"))}
        self.p = subprocess.Popen(self.cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env, **flags)
        hello = self._hear(0)
        self.version = hello.get("version", "")

    def _hear(self, number):
        while True:
            line = self.p.stdout.readline()
            if not line:
                raise RuntimeError("the engine stopped")
            d = json.loads(line)
            if d.get("id") == number:
                if d.get("error"):
                    raise ValueError(d["error"])
                return d

    def _one(self, n, what, with_):
        self.p.stdin.write(json.dumps({"id": n, "do": what, "with": with_}).encode() + b"\n")
        self.p.stdin.flush()
        answer = self._hear(n)["answer"]
        if what == "load":
            answer["slots"] = answer["slots"] or {}        # Lua has one kind of table: an empty one arrives as a list
        return answer

    def _load(self, n, xml, saved):
        """The build as it is, or with the campaign's rewards when that comes closer to the numbers it brought along. Without any numbers: with them
        from level 60, when the campaign is over."""
        self.build, self.skill = ("load", {"xml": xml}), None
        first = self._one(n, *self.build)
        apart = check(saved, first["now"])
        if first["quests"] or not apart[1] and (apart[0] or first["level"] < 60):
            return first
        self.build = ("load", {"xml": carry_over(xml, quests())})
        second = self._one(n, *self.build)
        if len(check(saved, second["now"])[1]) <= len(apart[1]):
            return second
        self.build = ("load", {"xml": xml})
        return self._one(n, *self.build)

    def _run(self):
        n = 0
        while True:
            try:
                job = self.q.get(timeout=self.IDLE if self.p is not None else None)
            except queue.Empty:
                self._stop()
                continue
            if job is None:
                self._stop()
                return
            what, with_, then, is_build = job
            answer, error = None, ""
            for again in (False, True):
                try:
                    if self.p is None:
                        self._start()
                        if self.build and not is_build:
                            n += 1
                            self._one(n, *self.build)
                            if self.skill and what != "skill":
                                n += 1
                                self._one(n, *self.skill)
                    n += 1
                    answer = self._load(n, with_["xml"], with_["saved"]) if is_build else self._one(n, what, with_)
                    error = ""
                    break
                except ValueError as e:                    # the engine's own answer: asking again won't change it
                    error = str(e)
                    break
                except Exception as e:                     # its process is gone: once more with a new one
                    error = f"{type(e).__name__}: {e}"
                    self._stop()
            try:
                then(answer, error)
            except Exception:
                pass


# ---------------------------------------------------------------------------------------------------------------
# the build's code
# ---------------------------------------------------------------------------------------------------------------
def quests(path=FILE):
    with zipfile.ZipFile(path) as z:
        return json.loads(z.read("engine.json"))["quests"]


def carry_over(xml, rewards):
    """The build with the campaign's rewards the way 0.27 takes them. Every reward counted in the old version unless its box was cleared; where the player picks one, the pick is in the settings."""
    root = ET.fromstring(xml)
    cfg = root.find("Config")
    if cfg is None:
        return xml
    for part in [cfg] + cfg.findall("ConfigSet"):
        if part is cfg and cfg.find("ConfigSet") is not None:
            continue
        mine, lines = {i.get("name"): i for i in part.findall("Input")}, []
        for key, line in rewards:
            i = mine.get(key)
            if line:
                lines += [line] if i is None or i.get("boolean") != "false" else []
            elif i is not None and i.get("string") not in (None, "", "None"):
                lines += [x.strip() for x in re.split(r"[\r\n\t]+", i.get("string")) if x.strip()]
        block = ET.SubElement(part, "CustomModifierBlock", {"title": "Campaign", "enabled": "true"})
        block.text = "\n".join(lines)
    return ET.tostring(root, encoding="unicode")


def middle(text):
    """A mod's text with the middle of its ranges, one line for each stat: "+(100-119) to maximum Life" -> "+110 to maximum Life"."""
    def mid(m):
        a, b = float(m.group(1)), float(m.group(2))
        decimals = max(len(x.split(".")[1]) if "." in x else 0 for x in m.groups())
        return f"{round((a + b) / 2, decimals):g}" if decimals else str(int((a + b) / 2 + 0.5))
    return "\n".join(re.sub(r"\((-?[\d.]+)-(-?[\d.]+)\)", mid, text).split(" / "))


def stats_for(pool, names):
    """[(side, family, mod id, text)]: the best tier of every stat this base can roll at the pool's item level. names: {mod id: (name, text, ...)}"""
    out = []
    for side in ("prefix", "suffix"):
        best = {}
        for m in pool.base.get(side, []):
            if m[3] > 0 and m[1] in names and m[2] >= best.get(m[0], (0,))[0]:
                best[m[0]] = (m[2], m[1])
        out += [(side, fam, mid, names[mid][1]) for fam, (_lvl, mid) in best.items()]
    return out


def ranking(now, worth, stats, which, least=0.1):
    """[(gain in %, side, family, mod id, text)], best first. which: 0 damage, 1 survivability. A line the engine can't read is left out."""
    out = []
    for new, s in zip(worth, stats):
        p = verdict(now, new)[which] if new else None
        if p is not None and p >= least:
            out.append((p, *s))
    return sorted(out, key=lambda x: -x[0])


SAME = ("Life", "Spirit", "EnergyShield", "FireResist", "ColdResist", "LightningResist", "ChaosResist", "Evasion", "TotalEHP")


def check(saved, now):
    """(numbers compared, [(name, in the code, the engine's)] that are more than 1% apart). saved: the numbers Path of Building put in the code."""
    both = [(k, saved[k], now[k]) for k in SAME if saved.get(k) is not None and now.get(k) is not None]
    return len(both), [(k, a, b) for k, a, b in both if abs(a - b) > max(abs(a) * 0.01, 1)]


# ---------------------------------------------------------------------------------------------------------------
# the numbers in the player's words
# ---------------------------------------------------------------------------------------------------------------
def damage(n):
    """The one damage number: what the skill does per second with everything that burns, bleeds or poisons; a minion build's minions; for a skill
    without a rate the average hit."""
    for k in ("MinionDPS", "CombinedDPS", "TotalDPS", "AverageDamage", "AverageHit"):
        if (n.get(k) or 0) > 0:
            return n[k]
    return 0.0


def change(new, old):
    """In percent; None without something to compare with."""
    return (new / old - 1) * 100 if old else None


def verdict(now, new):
    """(damage in %, survivability in %): None where the build has none."""
    return change(damage(new), damage(now)), change(new.get("TotalEHP") or 0, now.get("TotalEHP") or 0)


ROWS = (("Life", "Life", ""), ("EnergyShield", "Energy shield", ""), ("Mana", "Mana", ""), ("Armour", "Armour", ""), ("Evasion", "Evasion", ""),
        ("FireResist", "Fire resistance", "%"), ("ColdResist", "Cold resistance", "%"), ("LightningResist", "Lightning resistance", "%"), ("ChaosResist", "Chaos resistance", "%"),
        ("Str", "Strength", ""), ("Dex", "Dexterity", ""), ("Int", "Intelligence", ""))


def rows(now, new):
    """[(name, before, after, unit)] of what changes, whole numbers."""
    out = []
    for k, name, unit in ROWS:
        a, b = round(now.get(k) or 0), round(new.get(k) or 0)
        if a != b:
            out.append((name, a, b, unit))
    a, b = (round(((n.get("EffectiveMovementSpeedMod") or 1) - 1) * 100) for n in (now, new))
    return out + ([("Movement speed", a, b, "%")] if a != b else [])


def warnings(now, new):
    """What the player loses that a percentage hides."""
    out = []
    for k, name in (("Fire", "fire"), ("Cold", "cold"), ("Lightning", "lightning")):
        cap, r = new.get(k + "ResistMax") or 75, new.get(k + "Resist") or 0
        if r < cap and r < (now.get(k + "Resist") or 0):
            out.append(f"Your {name} resistance falls to {r:.0f}% ({cap - r:.0f}% under the cap).")
    for k, name in (("Str", "Strength"), ("Dex", "Dexterity"), ("Int", "Intelligence")):
        short = (new.get("Req" + k) or 0) - (new.get(k) or 0)
        if short > 0 and short > (now.get("Req" + k) or 0) - (now.get(k) or 0):
            out.append(f"You'd be {short:.0f} {name} short for your gear or gems.")
    if (new.get("SpiritUnreserved") or 0) < 0 and (new.get("SpiritUnreserved") or 0) < (now.get("SpiritUnreserved") or 0):
        out.append(f"You'd be {-new['SpiritUnreserved']:.0f} Spirit short: something you keep up would switch off.")
    return out


def percent(p):
    """"+4.2%", "no change", "unknown"."""
    if p is None:
        return "unknown"
    return "no change" if abs(p) < 0.05 else f"{p:+.1f}%" if abs(p) < 100 else f"{p:+,.0f}%"


if __name__ == "__main__":
    serve()
