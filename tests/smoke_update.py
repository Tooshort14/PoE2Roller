# Updater: zip checks, applying an update, coming back after it from every folder, and the app's update bar with a fake release.
# Run: python tests/smoke_update.py          (tests/window_update.py starts the real thing, on Windows)
import io, ntpath, os, re, shutil, tempfile, types, zipfile
__file__ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "smoke_chaos.py")
exec(open(__file__).read().split("BASE=")[0])
import poe2_roller as m
UP = m.UP
ok = 0
def check(good, what):
    global ok
    if not good:
        print("FAIL", what); raise SystemExit(1)
    ok += 1
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
print("versions:", UP.is_newer("v0.6.10", "0.6.2"), UP.is_newer("0.6.2", "0.6.2"), UP.is_newer("0.5.9", "0.6.2"))
work = tempfile.mkdtemp()
app = os.path.join(work, "PoE2Roller"); os.makedirs(os.path.join(app, "data"))
for f in ("poe2_roller.py", "poe2_affixes.py", "poe2_tools.py", "poe2_update.py", "README_FIRST.txt"):
    shutil.copy(os.path.join(root, f), app)
open(os.path.join(app, "poe2_roller_config.json"), "w").write('{"my": "settings"}')
open(os.path.join(app, "data", "PoE2_mod_pool.json"), "w").write("old data")
# the new release zip
zp = os.path.join(work, "PoE2Roller-0.7.0.zip")
with zipfile.ZipFile(zp, "w") as z:
    z.writestr("PoE2Roller/poe2_roller.py", 'APP_VERSION = "0.7.0"\n')
    z.writestr("PoE2Roller/poe2_tools.py", "# new tools\n")
    z.writestr("PoE2Roller/data/PoE2_mod_pool.json", "{}")
    z.writestr("PoE2Roller/poe2_roller_config.json", '{"evil": 1}')         # must not overwrite settings
    z.writestr("PoE2Roller/../../escape.txt", "x")                          # must never be written
    z.writestr("PoE2Roller/random.exe", "x")                                 # not an app file: ignored
print("files the update writes:", sorted(UP.zip_files(zp)))
n, backup = UP.apply_zip(zp, app, "0.6.2")
print("written:", n, "| backup:", os.path.basename(backup), sorted(os.listdir(backup)))
print("new main:", open(os.path.join(app, "poe2_roller.py")).read().strip(),
      "| settings kept:", open(os.path.join(app, "poe2_roller_config.json")).read(),
      "| data:", open(os.path.join(app, "data", "PoE2_mod_pool.json")).read(),
      "| escaped:", os.path.exists(os.path.join(work, "escape.txt")), "| untouched readme:", os.path.exists(os.path.join(app, "README_FIRST.txt")))
check(open(os.path.join(app, "poe2_roller_config.json")).read() == '{"my": "settings"}' and not os.path.exists(os.path.join(work, "escape.txt")) and "random.exe" not in os.listdir(app),
      "an update never touches the player's settings, and writes nothing but the app's own files")
bad = os.path.join(work, "bad.zip")
with zipfile.ZipFile(bad, "w") as z: z.writestr("x/hello.txt", "hi")
try: UP.apply_zip(bad, app, "0.7.0")
except RuntimeError as e: print("bad zip refused:", e)

# ---- Windows: the app comes back from every folder. Up to 0.23.0 it closed and never came back when an umlaut, a Korean letter, a bracket, & or % was in the path: "cmd /c"
# drops the quotes when one of these signs is between them, and a batch file can't hold every letter. So no name may be in what cmd or a batch file reads.
FOLDERS = ("C:\\Games\\Rolls", "C:\\Users\\M\u00fcller\\Desktop", "C:\\Users\\\ud64d\uae38\ub3d9\\Desktop", "C:\\Games\\Rolls (1)", "C:\\Games\\Tom & Co", "C:\\Games\\100% Rolls",
           "C:\\Games\\%TEMP%", "C:\\Games\\Rolls^2, new; [a]=b!", "D:\\")
def on_windows(call, *args, there=()):
    """What a function of the updater does on Windows: ({file: its text}, the command line, how it is started)."""
    files, started = {}, []
    class File(io.StringIO):
        def __init__(s, name, mode="r", encoding=None, newline=None, **k): super().__init__(); s.name, s.encoding_ = name, encoding
        def close(s): files.setdefault(s.name, s.getvalue().encode(s.encoding_)); super().close()
    path = types.SimpleNamespace(**{n: getattr(ntpath, n) for n in ("join", "dirname", "basename", "split", "splitext")}, exists=lambda p: ntpath.basename(p) in there)
    fake = types.SimpleNamespace(path=path, name="nt", sep="\\", environ={"SystemRoot": "C:\\Windows", "PATH": "x", "_PYI_ARCHIVE_FILE": "old", "_MEIPASS2": "old"})
    with mock.patch.object(UP, "os", fake), mock.patch.object(UP, "open", File, create=True), mock.patch.object(UP.subprocess, "Popen", lambda line, **k: started.append((line, k))):
        call(*args)
    check(len(started) == 1, ("one program is started", started))
    return files, *started[0]
for folder in FOLDERS:
    for exe in ("RollsOfExile.exe", "RollsOfExile (1).exe", "M\u00fcller & 50%.exe"):
        old = ntpath.join(folder, exe)
        files, line, how = on_windows(UP.swap_exe, ntpath.join(folder, "RollsOfExile.update.exe"), old)
        (bat, text), = files.items()
        check(isinstance(line, str) and line.isascii() and line.endswith(" .\\" + ntpath.basename(bat)) and how["cwd"] == folder == ntpath.dirname(bat), ("the helper is started from its folder, by its bare name", folder, line, how.get("cwd")))
        check([how["env"][n] for n in ("ROE_NEW", "ROE_OLD", "ROE_BAT")] == [".\\RollsOfExile.update.exe", ".\\" + exe, ".\\" + ntpath.basename(bat)], ("... and gets the files' names from its surroundings", exe, how["env"]))
        check(text.isascii() and exe.encode() not in text and b"%" not in text.replace(b"%SystemRoot%", b""), ("no name in its text, and no %name%, whose signs would count", text))
    _f, line, how = on_windows(UP.restart_script, ntpath.join(folder, "poe2_roller.py"), there=("Start_RollsOfExile.bat",))
    check(isinstance(line, str) and line.isascii() and line.endswith(" .\\Start_RollsOfExile.bat") and how["cwd"] == folder, ("the folder version's launcher, too", folder, line, how.get("cwd")))
check(line.startswith('"C:\\Windows\\System32\\cmd.exe" /d '), ("Windows' own cmd, not one that lies in the download folder", line))
check(how.get("env") is None, "the launcher has the same surroundings as the app")
net = "\\\\server\\Tom & Co"                                    # cmd can't be started from a network folder: the whole path there, in the two pairs of quotes /s asks for
files, line, how = on_windows(UP.swap_exe, net + "\\RollsOfExile.update.exe", net + "\\RollsOfExile.exe")
check(line.endswith(f' /d /s /c ""{net}\\RollsOfExile_update.bat""') and how["cwd"] is None and how["env"]["ROE_OLD"] == net + "\\RollsOfExile.exe", ("a network folder", line, how))
check(on_windows(UP.restart_script, net + "\\poe2_roller.py", there=("Start_PoE2Roller.bat",))[1].endswith(f' /d /s /c ""{net}\\Start_PoE2Roller.bat""'), "a network folder: the launcher")
check(how["creationflags"] == 0x08000000, f"no black window meanwhile: {how['creationflags']:#x}")
check(not [n for n in how["env"] if n.startswith(("_PYI", "_MEI"))] and how["env"]["PATH"] == "x", "the new version doesn't get the old one's unpacked files")
text = next(iter(files.values())).decode().replace("\r", "")
tries, then = text.split("\n)\n")
check("goto retry" in tries and then.startswith('start "" "!ROE_OLD!"\n') and "exit" not in text, ("can't the file be replaced for half a minute, the old version opens again", text))
# the launcher: PowerShell takes [ and ] in a path for a search pattern, unless it's told that the path is meant literally. Start-Process can't be told: it starts somewhere else then.
# Everything else stays as it was, in PowerShell's own words: where Windows restricts it (company rules, Smart App Control), it refuses .NET's
ps1 = open(os.path.join(root, "Start-RollsOfExile.ps1"), encoding="utf-8").read()
for name in ("$Script", "$wheels"):
    uses = re.findall(r"Test-Path (.*?)\)", ps1.replace(name + ")", name + " )"))
    check([u for u in uses if name in u] and all(u.strip() == "-LiteralPath " + name for u in uses if name in u), ("[ and ] in the folder's name", name, uses))
check("if ($startIn -match '[\\[\\]]') { $startIn = $Root }" in ps1 and ps1.count("Start-Process -FilePath $pythonw") == 1 and "-WorkingDirectory $startIn" in ps1 and "$startIn = $AppDir\n" in ps1, "the folder it starts in")
check("::Start(" not in ps1 and "ProcessStartInfo" not in ps1, "the program is started by PowerShell's own command")
check(0 < ps1.index('$env:PYTHON_MANAGER_AUTOMATIC_INSTALL = "false"') < ps1.index("& py -3"), "Python's install manager (\"py\") doesn't ask where nobody sees it: on a PC with it and without a Python the launcher hung (seen 25 Dec 2026)")
# app side
a = m.App()
a.clog.enabled = False   # tests never write a craft log
info = {"version": "9.9.9", "zip_url": "https://x/PoE2Roller-9.9.9.zip", "zip_sha": None, "exe_url": None,
        "exe_sha": None, "notes": "New stuff", "page": "https://x"}
a._update_msg("upd_found", (info,))
print("bar:", a.upd_bar_lbl.config.call_args_list[-1][1]["text"], "|", a.upd_btn.config.call_args_list[-1][1])
a._update_msg("upd_none", (False, "0.6.2")); print("settings:", a.upd_lbl.config.call_args_list[-1][1]["text"])
a._update_msg("upd_none", (False, None)); print("settings:", a.upd_lbl.config.call_args_list[-1][1]["text"])
a._update_msg("upd_error", (False, "timed out")); print("settings:", a.upd_lbl.config.call_args_list[-1][1]["text"])
# a run that was started while the update came in isn't ended: the app waits for "Restart now"
said, btn, gone, swaps = [], {}, [], []
a.upd_bar_lbl.config, a.upd_btn.config = lambda **k: said.append(k.get("text", "")), lambda **k: btn.update(k)
a._close = lambda: gone.append(1)
restart, fails = [], []
def start_again(script):
    if fails: raise OSError("no")
    restart.append(script)
with mock.patch.object(UP, "restart_script", start_again), mock.patch.object(UP, "swap_exe", lambda *f: start_again(f)), mock.patch.object(m, "IS_WIN", True):
    a.worker = types.SimpleNamespace(is_alive=lambda: True)
    a._restart_after_update()
    check(not gone and not restart and btn.get("text") == "Restart now" and btn.get("state") == "normal" and "Restart now" in said[-1], ("a run is going", gone, restart, btn, said))
    btn["command"]()
    check(not gone and not restart, "pressed too early: the run goes on")
    a.worker = None
    btn["command"]()
    check(gone == [1] and len(restart) == 1, ("the run is over: the app starts again", gone, restart))
    # the new version can't be started. Folder version: it is in place. Single file: the helper hasn't put it there yet, so nothing is updated
    gone.clear(); fails.append(1)
    a._restart_after_update()
    check(not gone and "start it again" in said[-1], ("the folder version", said[-1]))
    a._upd_exe = ("new", "old")
    with mock.patch.object(m.sys, "frozen", True, create=True):
        a._restart_after_update()
    check(not gone and said[-1].startswith("Update failed") and btn.get("text") == "Try again" and btn["command"] == a.do_update, ("the single file", said[-1], btn))
# loading a profile starts the app again, too: a packed copy must not get the folder that the closing one deletes (tried with a packed program: it crashed at the start)
a.PROFILE_DIR, a.destroy = os.path.join(work, "profiles"), lambda: gone.append("window")
os.makedirs(a.PROFILE_DIR); open(os.path.join(a.PROFILE_DIR, "Mine.json"), "w").write("{}")
a._prof_name = lambda: "Mine"
for windows in (True, False):
    begun = []; gone.clear()
    with mock.patch.object(m.subprocess, "Popen", lambda what, **k: begun.append((what, k))), mock.patch.object(m, "IS_WIN", windows), \
            mock.patch.object(m.sys, "frozen", True, create=True), mock.patch.dict(os.environ, {"_PYI_ARCHIVE_FILE": "this copy", "_MEIPASS2": "its folder"}):
        a._prof_load()
    (what, how), = begun
    check(gone == ["window"] and what == [m.DK.own_file()] and "PATH" in how["env"] and not [n for n in how["env"] if n.startswith(("_PYI", "_MEI"))], ("the new copy unpacks itself again", windows, what, how))
# "What's new" in the app: GitHub's marks turn into headings, bold words and dots, and no word is lost
said = UP.notes_lines("### New in 9.9\r\n\r\n**New**\r\n- **Budget plan:** say `x` what\r\n\r\n\r\n_It was called that._\r\nplain 2 * 3 ** 4\r\n")
check(said == [("head", [("New in 9.9", False)]), ("", []), ("", [("New", True)]), ("item", [("Budget plan:", True), (" say x what", False)]), ("", []),
               ("", [("It was called that.", False)]), ("", [("plain 2 * 3 ** 4", False)])], said)
real_ = open(os.path.join(root, "docs", "whats-new.md"), encoding="utf-8").read(); shown = "\n".join("".join(t for t, _b in ps) for _k, ps in UP.notes_lines(real_))
check(shown.split() == re.sub(r"^- |^#+ |\*\*|`", "", real_, flags=re.M).split() and "**" not in shown and "#" not in shown and any(k == "item" for k, _p in UP.notes_lines(real_)), shown)
check(UP.notes_lines("") == [] and UP.notes_lines(None) == [], "a release without notes")
a.update_info = {"version": "9.9", "notes": real_}; a._update_notes()
shutil.rmtree(work)
print(ok, "checks passed")
