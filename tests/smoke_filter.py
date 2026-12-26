# The loot filter (Craft planner, "Write filter"): the game's folder is found wherever Windows keeps Documents, the player's filter goes into the copy byte for byte and
# is never changed, and a file that the app didn't make is never written over. Run: python tests/smoke_filter.py          (the Safe edition's part: tests/smoke_safe.py)
import ctypes, os, sys, tempfile, types
__file__ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "smoke_chaos.py")
exec(open(__file__).read().split("a=m.App()")[0])
import poe2_desktop as DK, poe2_filter as FL, poe2_keys as KY, poe2_upgrades as UG
ok = 0
def check(good, what):
    global ok
    if not good:
        print("FAIL", what); raise SystemExit(1)
    ok += 1
def fails(call):
    try: call()
    except (OSError, ValueError) as e: return str(e)
    return ""
def put(*path, data=b"Hide\n"):
    p = os.path.join(*path); os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "wb") as f: f.write(data)
    return p
def read(path):
    with open(path, "rb") as f: return f.read()

# ---- the folder: Windows says where Documents is. It can be on another drive, or in OneDrive under a name in another language; the game writes its own settings there
top = tempfile.mkdtemp()
def pc(name, says=None):
    """A Windows PC whose user folder is empty, and what Windows answers when it's asked for Documents."""
    home = os.path.join(top, name); os.makedirs(home)
    def where(_window, number, _token, _flags, buf):
        if number != 5 or not says: return 1
        buf.value = says; return 0
    return home, (mock.patch.dict(os.environ, {"HOME": home, "USERPROFILE": home}), mock.patch.object(ctypes, "windll", types.SimpleNamespace(shell32=types.SimpleNamespace(SHGetFolderPathW=where)), create=True),
                  mock.patch.object(DK, "game_settings", lambda *a: []))
GAME = os.path.join("My Games", "Path of Exile 2")
for name, docs in (("another drive", os.path.join(top, "D", "Daten")), ("OneDrive", os.path.join(top, "one", "OneDrive", "Dokumente")), ("Korean", os.path.join(top, "ko", "\ubb38\uc11c"))):
    put(docs, GAME, "Mine.filter")
    home, (where_, asks, linux) = pc(name, docs)
    with where_, asks, linux:
        check(FL.filter_folder() == os.path.join(docs, GAME) and FL.list_filters() == ["Mine"], (name, FL.filter_folder(), FL.list_filters()))
        check(os.path.dirname(FL.write("Mine", {"Ruby Ring"}, 80)) == os.path.join(docs, GAME), (name, "the copy goes there, too"))
        check(KY.folders()[0] == os.path.join(docs, GAME) and UG.documents()[0] == docs, (name, "the key check and the Upgrades page ask the same way"))
        put(home, "Documents", GAME, "Old.filter")                       # what was left behind when the folder moved
        check(FL.filter_folder() == os.path.join(docs, GAME), (name, "the folder Windows names comes first"))
for name, usual in (("plain", ("Documents",)), ("plain OneDrive", ("OneDrive", "Documents"))):       # Windows doesn't say
    home, (where_, asks, linux) = pc(name)
    put(home, *usual, GAME, "Mine.filter")
    with where_, asks, linux: check(FL.filter_folder() == os.path.join(home, *usual, GAME) and FL.list_filters() == ["Mine"], (name, FL.filter_folder()))
home, (where_, asks, linux) = pc("no game")
with where_, asks, linux:
    check(FL.filter_folder() is None and FL.list_filters() == [], ("nothing there: it doesn't make one up", FL.filter_folder()))
    check("Path of Exile 2" in fails(lambda: FL.write("", {"Ruby Ring"}, 80)) and not os.listdir(home), "it says what's missing, and makes no folder")
with where_, asks, mock.patch.object(DK, "game_settings", lambda *a: [os.path.join(top, "steam")]):
    os.makedirs(os.path.join(top, "steam"), exist_ok=True)
    check(FL.filter_folder() == os.path.join(top, "steam") == KY.folders()[0], "Linux: Steam's folder, as before")

# ---- the copy: byte for byte, whatever letters are in the player's filter
d = tempfile.mkdtemp()
MINE = "# f\u00fcr Ringe\r\nShow\r\n\tClass \"Rings\"\r\n    SetFontSize 40   \r\n\r\nHide".encode("utf-8")
ANSI = "# f\u00fcr Ringe\nHide\n".encode("cp1252")
for name, data, inside in (("Plain", MINE, MINE), ("Marked", b"\xef\xbb\xbf" + MINE, MINE), ("Ansi", ANSI, ANSI), ("Korean", "# \ubc18\uc9c0\r\nHide\r\n".encode("cp949"), "# \ubc18\uc9c0\r\nHide\r\n".encode("cp949")),
                           ("Wide", "# f\u00fcr \ubc18\uc9c0\r\nHide\r\n".encode("utf-16"), "# f\u00fcr \ubc18\uc9c0\r\nHide\r\n".encode("utf-8")), ("Wide the other way", b"\xfe\xff" + "Hide\n\u00c4".encode("utf-16-be"), "Hide\n\u00c4".encode("utf-8")),
                           ("Empty", b"", b"")):
    mine = put(d, name + ".filter", data=data)
    new = read(FL.write(name, {"Sapphire Ring", "Ruby Ring"}, 81, d))
    check(new.endswith(b"\n" + inside) and new.startswith(FL.MARK_START.encode()) and new.count(FL.MARK_START.encode()) == 1, (name, "the player's text is in it as it was", new[-80:]))
    check(b'BaseType == "Ruby Ring" "Sapphire Ring"' in new and b"ItemLevel >= 81" in new and new.index(b"BaseType ==") < new.index(FL.MARK_END.encode()), (name, "our block is on top"))
    check(read(mine) == data, (name, "the player's own file is as it was"))
own = sorted(["Plain", "Marked", "Ansi", "Korean", "Wide", "Wide the other way", "Empty"], key=str.lower)
check(FL.list_filters(d) == own, ("the copies aren't offered", FL.list_filters(d)))
again = read(FL.write("Ansi", {"Topaz Ring"}, 70, d))
check(again.count(b"BaseType ==") == 1 and b"Topaz Ring" in again and b"Ruby Ring" not in again, "written again: one block, the new base")
os.replace(os.path.join(d, "Ansi + RollsOfExile.filter"), os.path.join(d, "Renamed.filter"))
again = read(FL.write("Renamed", {"Ruby Ring"}, 80, d))
check(again.count(b"BaseType ==") == 1 and again.endswith(b"\n" + ANSI), ("a copy of our copy doesn't have two blocks", again))
old = (FL.OLD_MARKS[0] + "\r\nShow\r\n    BaseType == \"X\"\r\n" + FL.OLD_MARKS[1] + "\r\n").encode() + MINE
put(d, "Before.filter", data=old)
check(read(FL.write("Before", {"Ruby Ring"}, 80, d)).endswith(FL.MARK_END.encode() + b"\n\n" + MINE), "a block from before the rename is replaced, too")
put(d, "BIG.FILTER")
check("BIG" in FL.list_filters(d) and read(FL.write("BIG", {"Ruby Ring"}, 80, d)).endswith(b"\nHide\n"), "a name in capitals")
alone = FL.write("", {"Ruby Ring"}, 80, d)
check(os.path.basename(alone) == "RollsOfExile.filter" and read(alone).rstrip().endswith(FL.MARK_END.encode()) and "RollsOfExile" not in FL.list_filters(d), "without a filter of the player's: only our block, and it isn't offered as one")

# ---- never over a file that the app didn't make
work = put(d, "Plain + RollsOfExile.filter", data=b"the player's own work\n")
check("didn't make" in fails(lambda: FL.write("Plain", {"Ruby Ring"}, 80, d)) and read(work) == b"the player's own work\n", "a file of that name that isn't ours stays")
check("Marked.filter" in fails(lambda: FL.save(os.path.join(d, "Marked.filter"), b"x")) and read(os.path.join(d, "Marked.filter")) == b"\xef\xbb\xbf" + MINE, "nor over the player's filter")
before = read(put(d, "Wide + RollsOfExile.filter", data=FL.MARK_START.encode() + b"\nold"))
with mock.patch.object(FL.os, "replace", side_effect=PermissionError("in use")): check("in use" in fails(lambda: FL.write("Wide", {"Ruby Ring"}, 80, d)), "a file in use")
check(read(os.path.join(d, "Wide + RollsOfExile.filter")) == before and not [f for f in os.listdir(d) if not f.lower().endswith(".filter")], ("... stays whole, and nothing is left behind", os.listdir(d)))
check(fails(lambda: FL.write("gone", {"Ruby Ring"}, 80, d)), "no such filter")

# ---- the page (Full): it writes into the game's folder, as always
check(not m.SAFE, "this is the Full edition")
buttons, tips = [], []
real_b, real_t = m.tipped, m.Tooltip.__init__
m.tipped = lambda parent, cls, tip, **k: buttons.append((k.get("text"), tip)) or real_b(parent, cls, tip, **k)
m.Tooltip.__init__ = lambda s, w, text, *a_, **k: tips.append(text) or real_t(s, w, text, *a_, **k)
game = tempfile.mkdtemp(); put(game, "Mine.filter", data="# \u00fc\nHide\n".encode("cp1252"))
FL.filter_folder = lambda: game
a = m.App(); a.clog.enabled = False
m.tipped, m.Tooltip.__init__ = real_b, real_t
check([t for t, _tip in buttons if t in ("Write filter", "Save filter...")] == ["Write filter"], "its button")
tip, = [t for t in (t_() if callable(t_) else t_ for t_ in tips) if "Yours is never changed" in str(t)]
check(game in tip and "Item Filter" in tip, tip)
said = {}
a.fl_note.config = lambda **k: said.update(k)
a.vars["g_base"].set("Sapphire Ring"); a.vars["g_ilvl"].set(81); a._pl_base_pool = lambda: ("Rings", "", None)
a.fl_var.set("Mine"); a._fl_write()
check(sorted(os.listdir(game)) == ["Mine + RollsOfExile.filter", "Mine.filter"] and said["foreground"] == m.GREEN and "Mine + RollsOfExile.filter" in said["text"] and "Item Filter" in said["text"], said)
put(game, "Mine + PoE2Roller.filter"); a._fl_write()
check("Mine + PoE2Roller.filter" in said["text"] and "delete it" in said["text"], ("the copy from before the rename", said))
put(game, "Mine + RollsOfExile.filter", data=b"the player's own work\n"); a._fl_write()
check(said["foreground"] == m.RED and "didn't make" in said["text"], said)
a.fl_var.set(""); a._fl_write(); check(said["text"] == "Pick your filter first.", "no filter picked: nothing is made (Full made one that shows only the base and hides nothing)")
FL.filter_folder = lambda: None; a.fl_var.set(a.FL_NONE); a._fl_write()
check(said["foreground"] == m.RED and "Path of Exile 2" in said["text"], ("no folder: it says which one", said))
tip, = [t for t in (t_() if callable(t_) else t_ for t_ in tips) if "Yours is never changed" in str(t)]
check("None" not in tip and "Path of Exile 2" in tip, tip)
print(ok, "checks passed")
