# Updater: zip checks, applying an update, and the app's update bar with a fake release. Run: python tests/smoke_update.py
import os, shutil, tempfile, zipfile
__file__ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "smoke_chaos.py")
exec(open(__file__).read().split("BASE=")[0])
import poe2_roller as m
UP = m.UP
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
bad = os.path.join(work, "bad.zip")
with zipfile.ZipFile(bad, "w") as z: z.writestr("x/hello.txt", "hi")
try: UP.apply_zip(bad, app, "0.7.0")
except RuntimeError as e: print("bad zip refused:", e)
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
shutil.rmtree(work)
