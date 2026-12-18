"""Builds the tester/release zip from the committed files: dist/PoE2Roller-<version>.zip and its .sha256.
Run from the repo: python tools/make_release_zip.py. Attach both files to a GitHub release tagged v<version>
so the in-app updater finds them."""
import hashlib
import os
import re
import subprocess
import sys
import time
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILES = ["poe2_roller.py", "poe2_affixes.py", "poe2_tools.py", "poe2_update.py", "poe2_trade.py", "poe2_alerts.py",
         "poe2_craftlog.py", "poe2_market.py", "poe2_prices.py", "poe2_clientlog.py", "poe2_calib.py", "poe2_automation.py", "poe2_filter.py", "poe2_build.py", "poe2_lang.py", "poe2_shop.py", "poe2_overlay.py", "poe2_vaal.py",
         "Start_PoE2Roller.bat", "Start-PoE2Roller.ps1", "Start_PoE2Roller.command", "README_FIRST.txt", "README.md",
         "LICENSE", "requirements.txt"]


def main(out_dir=None):
    src = open(os.path.join(ROOT, "poe2_roller.py"), encoding="utf-8").read()
    version = re.search(r'APP_VERSION = "([^"]+)"', src).group(1)
    tracked = subprocess.run(["git", "-C", ROOT, "ls-files"], capture_output=True, text=True).stdout.split()
    files = [f for f in FILES if f in tracked] + sorted(f for f in tracked if f.startswith("data/"))
    missing = [f for f in FILES if f not in tracked]
    if missing:
        sys.exit(f"Not committed: {missing}")
    out_dir = out_dir or os.path.join(ROOT, "dist")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, f"PoE2Roller-{version}.zip")
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for f in files:
            blob = subprocess.run(["git", "-C", ROOT, "show", f"HEAD:{f}"], capture_output=True).stdout
            info = zipfile.ZipInfo(f"PoE2Roller/{f}", date_time=time.localtime()[:6])
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = (0o755 if f.endswith(".command") else 0o644) << 16   # Mac launcher runnable
            z.writestr(info, blob)
    sha = hashlib.sha256(open(path, "rb").read()).hexdigest()
    with open(path + ".sha256", "w") as f:
        f.write(f"{sha}  {os.path.basename(path)}\n")
    print(path, os.path.getsize(path), "bytes,", len(files), "files, sha256", sha)
    return path


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
