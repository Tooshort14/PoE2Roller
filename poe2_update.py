"""Updates for Rolls of Exile from its GitHub releases (no GUI).

A release is tagged like v0.6.3 and has these files attached:
- RollsOfExile-<version>.zip   the program folder; used by the script version
- RollsOfExile.exe             the single-file version
- RollsOfExile-Safe-<version>.zip and RollsOfExile-Safe.exe: the same for the Safe edition (no automation). Each
  edition only ever downloads its own files, so an update never turns one into the other.
- <file>.sha256                checksum next to each file; checked when present
The Safe edition for Linux and Mac (there is no Full one) has a project of its own, OTHER_REPO, so nobody on Windows can take the wrong file
(owner's decision, 23 Dec 2026). Its files: RollsOfExile-Safe-Linux and RollsOfExile-Safe-Mac.zip. Each system only asks its own project.
The rename bridge (from 0.16.0): each release also carries byte-identical copies under the old names
(PoE2Roller-<version>.zip, PoE2Roller.exe, PoE2Roller-Safe...), because apps that still have the old updater only
look for those. This updater prefers the new names and the new repository and falls back to the old ones.

The script version replaces its own files (program, data, launcher, readme) from the zip and keeps the user's
settings; the files it replaces are copied to a backup folder first. Nothing is checked or downloaded unless
the program asks (on start, if the user leaves that on, or with the button).
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
import zipfile

import poe2_desktop as DK

GITHUB_REPO = "Tooshort14/RollsOfExile"
OLD_REPO = "Tooshort14/PoE2Roller"            # before the rename; GitHub forwards it once the repository is renamed
OTHER_REPO = "Tooshort14/RollsOfExile-Linux-Mac"


def home(platform=sys.platform, packed=None):
    """The project this copy's downloads are in. The script version is the same everywhere and stays with the main one."""
    packed = getattr(sys, "frozen", False) if packed is None else packed
    return GITHUB_REPO if platform.startswith("win") or not packed else OTHER_REPO


RELEASES_PAGE = f"https://github.com/{home()}/releases/latest"
EXE_ASSET = "RollsOfExile.exe"
ZIP_RE = re.compile(r"^RollsOfExile-[\d.]+\.zip$", re.I)
OLD_NAME = "PoE2Roller"                       # the release files' name before the rename
# each edition's (exe, zip pattern) choices, new name first, then the old one (an older release)
ASSETS = {"full": ((EXE_ASSET, ZIP_RE),
                   (OLD_NAME + ".exe", re.compile(r"^" + OLD_NAME + r"-[\d.]+\.zip$", re.I))),
          "safe": (("RollsOfExile-Safe.exe", re.compile(r"^RollsOfExile-Safe-[\d.]+\.zip$", re.I)),
                   (OLD_NAME + "-Safe.exe", re.compile(r"^" + OLD_NAME + r"-Safe-[\d.]+\.zip$", re.I)))}
# the single-file version on the other systems: only their own file, never an .exe
OTHERS = {("linux", "safe"): "RollsOfExile-Safe-Linux", ("darwin", "safe"): "RollsOfExile-Safe-Mac.zip"}
LAUNCHERS = ("Start_RollsOfExile", "Start_" + OLD_NAME)    # .bat / .command, new name first
# files and folders an update may write in the program folder; anything else in the zip is ignored
UPDATABLE = re.compile(r"^(poe2_[a-z_]+\.py|data/[A-Za-z0-9_.-]+\.(json|csv|png|zip)|"
                       r"Start_(RollsOfExile|" + OLD_NAME + r")\.(bat|command|sh)|fonts/[A-Za-z0-9_.-]+\.(ttf|txt)|Start-(RollsOfExile|" + OLD_NAME + r")\.ps1|"
                       r"README_FIRST\.txt|README\.md|LICENSE|requirements\.txt)$")
NEVER = {"poe2_roller_config.json"}


def _get(url, timeout=12):
    req = urllib.request.Request(url, headers={"User-Agent": "RollsOfExile-updater",
                                               "Accept": "application/vnd.github+json"})
    return urllib.request.urlopen(req, timeout=timeout)


def parse_version(v):
    """'v0.6.10' -> (0, 6, 10); junk -> (0,)."""
    nums = re.findall(r"\d+", str(v or ""))
    return tuple(int(n) for n in nums[:4]) or (0,)


def is_newer(remote, local):
    return parse_version(remote) > parse_version(local)


def exe_name(edition="full", platform=sys.platform):
    """The single-file version's name on this system, None when there is none."""
    if platform.startswith("win"):
        return ASSETS.get(edition, ASSETS["full"])[0][0]
    return OTHERS.get(("linux" if platform.startswith("linux") else platform, edition))


def fetch_latest_release(repo=None, edition="full", platform=sys.platform, packed=None):
    """{version, zip_url, zip_sha, exe_url, exe_sha, notes, page} for the newest release, or None if there is
    no release yet. The urls are the given edition's files (None when the release doesn't have them), new names
    first. Without a repo: the new repository, then the old one (before it is renamed the new one answers 404).
    Raises on network errors."""
    choices = ASSETS.get(edition, ASSETS["full"])
    data = None
    mine = home(platform, packed)
    for rp in ([repo] if repo else [mine] if mine == OTHER_REPO else [GITHUB_REPO, OLD_REPO]):
        try:
            with _get(f"https://api.github.com/repos/{rp}/releases/latest") as r:
                data = json.loads(r.read().decode("utf-8"))
            break
        except urllib.error.HTTPError as e:
            if e.code != 404:
                raise
    if data is None:
        return None
    assets = {a.get("name", ""): a.get("browser_download_url") for a in data.get("assets", []) or []}
    if platform.startswith("win"):
        exe_asset = next((x for x, _z in choices if x in assets), choices[0][0])
    else:
        exe_asset = exe_name(edition, platform) or ""
    zip_name = next((n for _x, zre in choices for n in assets if zre.match(n)), None)
    return {"version": str(data.get("tag_name", "")).lstrip("vV"),
            "zip_url": assets.get(zip_name) if zip_name else None,
            "zip_sha": assets.get(f"{zip_name}.sha256") if zip_name else None,
            "exe_url": assets.get(exe_asset), "exe_sha": assets.get(exe_asset + ".sha256"),
            "notes": (data.get("body") or "").strip(), "page": data.get("html_url") or RELEASES_PAGE}


def notes_lines(text):
    """A release's text for the app's own "What's new" window, line by line: [("head" | "item" | "", [(piece, bold)])]. GitHub's marks (###, **, -, `, _ around a line)
    are taken off, the words stay as they are; several empty lines in a row become one."""
    out = []
    for line in (text or "").strip().splitlines():
        line = line.strip()
        head, item = re.match(r"#{1,6}\s+(.+)", line), re.match(r"[-*]\s+(.+)", line)
        body = (head or item).group(1) if head or item else re.sub(r"^_(.+)_$", r"\1", line)
        if not body and out and not out[-1][1]:
            continue
        pieces = [(p.replace("`", ""), bool(i % 2)) for i, p in enumerate(re.split(r"\*\*(\S(?:.*?\S)?)\*\*", body)) if p]
        out.append(("head" if head else "item" if item else "", pieces))
    return out


def download(url, dest, sha_url=None, progress=None, min_size=1000):
    """Download url to dest; check its SHA-256 when sha_url is given. progress(done, total)."""
    expected = None
    if sha_url:
        with _get(sha_url) as r:
            expected = r.read().decode("utf-8", "replace").split()[0].strip().lower()
    h = hashlib.sha256()
    with _get(url, timeout=30) as r, open(dest, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        done = 0
        while True:
            chunk = r.read(1 << 16)
            if not chunk:
                break
            f.write(chunk)
            h.update(chunk)
            done += len(chunk)
            if progress and total:
                progress(done, total)
    if expected and h.hexdigest().lower() != expected:
        os.remove(dest)
        raise RuntimeError("The download did not match its checksum, so it was discarded.")
    if os.path.getsize(dest) < min_size:
        os.remove(dest)
        raise RuntimeError("The download is too small to be the program.")


def zip_files(zip_path):
    """{relative path inside the program folder: zip member} of the files an update may write.
    The zip holds one top folder (RollsOfExile/..., or PoE2Roller/... before the rename) or the files at its root."""
    with zipfile.ZipFile(zip_path) as z:
        names = [n for n in z.namelist() if not n.endswith("/")]
    main = next((n for n in names if n.rsplit("/", 1)[-1] == "poe2_roller.py"), None)
    if not main:
        raise RuntimeError("The download has no poe2_roller.py in it.")
    prefix = main[:-len("poe2_roller.py")]
    out = {}
    for n in names:
        if not n.startswith(prefix):
            continue
        rel = n[len(prefix):]
        if ".." in rel.split("/") or rel.startswith("/") or ":" in rel:
            continue                                    # never write outside the program folder
        if rel in NEVER or not UPDATABLE.match(rel):
            continue
        out[rel] = n
    if "poe2_roller.py" not in out:
        raise RuntimeError("The download is not a Rolls of Exile program folder.")
    return out


def apply_zip(zip_path, app_dir, old_version):
    """Replace the program's files with the zip's. The replaced files go to backup_v<old>/ first.
    Returns (number of files written, backup folder)."""
    files = zip_files(zip_path)
    backup = os.path.join(app_dir, f"backup_v{old_version}")
    stage = tempfile.mkdtemp(prefix="poe2roller_update_")
    try:
        with zipfile.ZipFile(zip_path) as z:            # unpack everything first, so a bad zip changes nothing
            for rel, member in files.items():
                dst = os.path.join(stage, *rel.split("/"))
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                with z.open(member) as src, open(dst, "wb") as f:
                    shutil.copyfileobj(src, f)
        for rel in files:
            cur = os.path.join(app_dir, *rel.split("/"))
            if os.path.exists(cur):
                b = os.path.join(backup, *rel.split("/"))
                os.makedirs(os.path.dirname(b), exist_ok=True)
                shutil.copy2(cur, b)
        for rel in files:
            dst = os.path.join(app_dir, *rel.split("/"))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            tmp = dst + ".new"
            shutil.copyfile(os.path.join(stage, *rel.split("/")), tmp)
            os.replace(tmp, dst)
    finally:
        shutil.rmtree(stage, ignore_errors=True)
    return len(files), backup


def _start_bat(bat, flags, env=None):
    """Windows: starts a batch file of ours, whatever its folder is called. "cmd /c" drops the quotes around a path with ( ) & or ^ in it, so up to 0.23.0 the
    app closed after an update and never came back from such a folder. Now cmd starts in the folder and is told only the file's own name. It can't start in a
    network folder: there it gets the whole path, in the two pairs of quotes that /s asks for."""
    folder, name = os.path.split(bat)
    cmd = os.path.join(os.environ.get("SystemRoot") or "C:\\Windows", "System32", "cmd.exe")          # never one that lies in the download folder
    here = not folder.startswith("\\\\")
    subprocess.Popen(f'"{cmd}" /d /c .\\{name}' if here else f'"{cmd}" /d /s /c ""{bat}""', cwd=folder if here else None, env=env,
                     creationflags=flags, close_fds=True)


def restart_script(script):
    """Start the program again (run after this one has saved and is closing). The launcher is used when it is
    there, so a library a new version needs gets installed; otherwise the same Python runs the script."""
    here = os.path.dirname(script)
    launcher = next((os.path.join(here, n + ".bat") for n in LAUNCHERS if os.path.exists(os.path.join(here, n + ".bat"))),
                    None)
    if os.name == "nt" and launcher:
        _start_bat(launcher, 0x08000000 | 0x00000008)
        return
    mac = next((os.path.join(here, n + ".command") for n in LAUNCHERS
                if os.path.exists(os.path.join(here, n + ".command"))), None)
    if sys.platform == "darwin" and mac:
        try:
            os.chmod(mac, 0o755)                           # a zip update can drop the run permission
        except Exception:
            pass
        subprocess.Popen(["/bin/bash", mac], cwd=os.path.dirname(script), close_fds=True, start_new_session=True)
        return
    if sys.platform.startswith("linux"):
        sh = os.path.join(here, "Start_RollsOfExile.sh")
        subprocess.Popen(["/bin/bash", sh] if os.path.exists(sh) else [sys.executable, script], cwd=here, close_fds=True, start_new_session=True)
        return
    exe = sys.executable
    if os.name == "nt" and exe.lower().endswith("python.exe"):
        w = exe[:-len("python.exe")] + "pythonw.exe"
        if os.path.exists(w):
            exe = w
    flags = 0x00000008 if os.name == "nt" else 0          # DETACHED_PROCESS
    subprocess.Popen([exe, script], cwd=os.path.dirname(script), creationflags=flags, close_fds=True)


# The files' names come from the helper's surroundings, as !name!: a batch file can't hold every letter, and in !name! no sign means anything
SWAP = """@echo off
setlocal EnableExtensions EnableDelayedExpansion
set /a n=0
:retry
"%SystemRoot%\\System32\\ping.exe" -n 2 127.0.0.1 >nul
move /Y "!ROE_NEW!" "!ROE_OLD!" >nul 2>&1
if errorlevel 1 (
  set /a n+=1
  if !n! lss 30 goto retry
)
start "" "!ROE_OLD!"
del "!ROE_BAT!"
"""


def swap_exe(new_exe, old_exe):
    """Exe version: a helper waits for this program to exit, replaces the exe and starts it again: the new one, or after half a minute without luck
    the old one. (Taken over from the PoE1 app.)"""
    folder = os.path.dirname(new_exe)
    bat = os.path.join(folder, "RollsOfExile_update.bat")
    with open(bat, "w", encoding="ascii", newline="\r\n") as f:
        f.write(SWAP)
    env = fresh_env()
    for name, path in (("ROE_NEW", new_exe), ("ROE_OLD", old_exe), ("ROE_BAT", bat)):
        env[name] = path if folder.startswith("\\\\") else ".\\" + os.path.basename(path)       # the helper starts in this folder, see _start_bat
    _start_bat(bat, 0x08000000, env)              # CREATE_NO_WINDOW alone: with DETACHED_PROCESS it doesn't count, and ping opened a black window


def fresh_env():
    """The surroundings for starting the packed app again: without what belongs to the copy that is running."""
    return {k: v for k, v in os.environ.items() if not k.startswith(("_PYI", "_MEI"))}


def swap_file(new, old, start=subprocess.Popen):
    """Linux: the new file takes the old one's place, also while the old one runs, and starts."""
    os.chmod(new, 0o755)
    os.replace(new, old)
    start([old], env=fresh_env(), cwd=os.path.dirname(old), close_fds=True, start_new_session=True)


def can_replace(path):
    """May the app put a new version in its own place? A Mac runs a freshly downloaded app from a hidden read-only copy, and a player
    can have it in a folder only the administrator may change."""
    return "/AppTranslocation/" not in path and os.access(os.path.dirname(path), os.W_OK) and os.access(path, os.W_OK)


def swap_app(zip_path, app, start=subprocess.Popen, run=subprocess.run):
    """Mac: unpacks the new app beside the old one and swaps the two. The old one is still running, so it is deleted a moment later, by
    the line that starts the new one."""
    stage = tempfile.mkdtemp(prefix=".rolls_update_", dir=os.path.dirname(app))
    old = os.path.join(stage, "old")
    try:
        run(["ditto", "-x", "-k", zip_path, stage], check=True, timeout=300)
        new = next((os.path.join(stage, n) for n in os.listdir(stage) if n.endswith(".app")), None)
        if not new:
            raise RuntimeError("The download has no app in it.")
        os.rename(app, old)
        try:
            os.rename(new, app)
        except OSError:
            os.rename(old, app)
            raise
    except Exception:
        shutil.rmtree(stage, ignore_errors=True)
        raise
    start(["/bin/sh", "-c", 'sleep 3; rm -rf "$1"; open -n "$2"', "update", stage, app], env=fresh_env(), close_fds=True, start_new_session=True)
