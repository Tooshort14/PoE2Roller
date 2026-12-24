"""Alerts when a run ends: a sound, a notification of the system (Windows, Mac, Linux), a Discord message. No extra packages.
Every function runs in the background and never raises: an alert must not stop the program."""
import base64
import html
import json
import math
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import urllib.request
import wave

import poe2_desktop as DK

IS_WIN = sys.platform == "win32"
IS_MAC = sys.platform == "darwin"
IS_LINUX = sys.platform.startswith("linux")
# Notifications go out under the program's own name. Windows learns that name from one registry key
# in the user's own part of the registry (no admin, nothing installed), so the notification shows as
# "Rolls of Exile" with its own switch in Windows Settings > System > Notifications.
APP_ID = "RollsOfExile.Alerts"
APP_NAME = "Rolls of Exile"
APP_KEY = r"Software\Classes\AppUserModelId" + "\\" + APP_ID
# Fallback when that key can't be written: an id Windows already knows (it is often switched off).
PS_APP_ID = r"{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\WindowsPowerShell\v1.0\powershell.exe"
# What Windows reports for a notifier, in plain words. Anything else: shown as is.
BLOCKED = {
    "DisabledForApplication": "Windows has notifications switched off for {name}. Turn them on in "
                              "Windows Settings > System > Notifications.",
    "DisabledForUser": "Windows notifications are switched off. Turn them on in Windows Settings > System > "
                       "Notifications.",
    "DisabledByGroupPolicy": "Windows notifications are blocked on this PC by a policy.",
    "DisabledByManifest": "Windows would not accept the notification from {name}.",
}
NO_WINDOW = 0x08000000


def _bg(fn, *a, report=None):
    threading.Thread(target=lambda: _safe(fn, *a, report=report), daemon=True).start()


def _safe(fn, *a, report=None):
    """Run fn; hand any problem it reports (a string), or its error, to report. Never raises."""
    try:
        msg = fn(*a)
    except Exception as e:
        msg = f"{getattr(fn, 'label', fn.__name__.strip('_'))} alert failed: {e}"
    if msg and report:
        try:
            report(msg)
        except Exception:
            pass


def event_of(tool, label, detail, hits=0):
    """'hit', 'end' or None (no alert: the user stopped it, or a check found nothing to do)."""
    if label in ("MATCH FOUND", "HIT") or hits > 0:
        return "hit"
    if label == "STOPPED" and "by you" in (detail or ""):
        return None
    if label in ("IDLE", "DRY RUN DONE"):
        return None
    return "end"


def wanted(event, when):
    """when: 'Hits only' or 'Hits and stops'."""
    return event == "hit" or (event == "end" and when == "Hits and stops")


def _sound(event):
    if IS_WIN:
        import winsound
        winsound.MessageBeep(winsound.MB_ICONASTERISK if event == "hit" else winsound.MB_ICONHAND)
    elif IS_MAC:
        subprocess.run(["afplay", "/System/Library/Sounds/" + ("Glass.aiff" if event == "hit" else "Basso.aiff")],
                       timeout=5)
    elif IS_LINUX:
        return linux_sound(event)


def tone_file(event):
    """Linux has no sound every computer has: two short tones, up for a hit and down for a stop, made here once."""
    path = os.path.join(tempfile.gettempdir(), f"rolls_of_exile_{getattr(os, 'getuid', lambda: 0)()}_{event}.wav")
    rate, notes = 22050, (660, 990) if event == "hit" else (440, 294)
    n = int(rate * 0.16)
    data = b"".join(struct.pack("<h", int(9000 * math.sin(2 * math.pi * f * i / rate) * min(1, i / 200, (n - i) / 1500)))
                    for f in notes for i in range(n))
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(data)
    return path


def linux_sound(event, run=subprocess.run, which=shutil.which):
    path = tone_file(event)
    for cmd in (["pw-play"], ["paplay"], ["aplay", "-q"]):
        if which(cmd[0]) and run(cmd + [path], timeout=10, capture_output=True).returncode == 0:
            return ""
    return "The sound couldn't be played: none of pw-play, paplay and aplay works on this computer."


def linux_note(title, text, run=subprocess.run, which=shutil.which):
    if not which("notify-send"):
        return "Notifications need notify-send. Install libnotify (on Ubuntu: libnotify-bin) with your package manager."
    r = run(["notify-send", "-a", APP_NAME, "--", str(title), html.escape(str(text), quote=False)], timeout=10, capture_output=True, text=True)
    if r.returncode != 0:
        return "The desktop didn't take the notification: " + ((r.stderr or "").strip().splitlines() or [f"exit code {r.returncode}"])[0][:200]
    return ""


def ps_text(text):
    """A text for a PowerShell program, as base64: letters, digits and + / = only. The words can come from other players (a whisper), and PowerShell ends a
    text at curly quotes too: written into the program as they are, they could become a part of it."""
    return "[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('" + base64.b64encode(str(text).encode("utf-8", "replace")).decode("ascii") + "'))"


def mac_note(title, text, run=subprocess.run):
    """The words go beside the little program, not into it."""
    run(["osascript", "-e", "on run argv\ndisplay notification (item 2 of argv) with title (item 1 of argv)\nend run", str(title), str(text)], timeout=10)


def toast_script(title, text, app_id=PS_APP_ID):
    """PowerShell that shows a Windows notification (Windows 10/11) and prints Windows' setting for it."""
    return ("[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, "
            "ContentType = WindowsRuntime] > $null\n"
            "$t = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent("
            "[Windows.UI.Notifications.ToastTemplateType]::ToastText02)\n"
            "$x = $t.GetElementsByTagName('text')\n"
            f"$x.Item(0).AppendChild($t.CreateTextNode({ps_text(title)})) > $null\n"
            f"$x.Item(1).AppendChild($t.CreateTextNode({ps_text(text)})) > $null\n"
            "$n = [Windows.UI.Notifications.ToastNotification]::new($t)\n"
            f"$notifier = [Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier({ps_text(app_id)})\n"
            "'SETTING=' + $notifier.Setting\n"
            "$notifier.Show($n)\n")


def register_app_id():
    """Give Windows the program's name for notifications. True if the key is there."""
    if not IS_WIN:
        return False
    try:
        import winreg
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, APP_KEY) as k:
            winreg.SetValueEx(k, "DisplayName", 0, winreg.REG_SZ, APP_NAME)
            winreg.SetValueEx(k, "ShowInSettings", 0, winreg.REG_DWORD, 1)
        return True
    except Exception:
        return False


def toast_problem(output, name=APP_NAME):
    """The plain-words problem in the PowerShell output, or '' if Windows took the notification."""
    setting = ""
    for line in (output or "").splitlines():
        if line.strip().startswith("SETTING="):
            setting = line.strip()[len("SETTING="):].strip()
    if not setting or setting == "Enabled":
        return ""
    return BLOCKED.get(setting, "Windows notification setting: " + setting).format(name=name)


def _toast(title, text):
    if IS_WIN:
        own = register_app_id()
        app_id, name = (APP_ID, APP_NAME) if own else (PS_APP_ID, "Windows PowerShell")
        enc = base64.b64encode(toast_script(title, text, app_id).encode("utf-16-le")).decode("ascii")
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                            "-EncodedCommand", enc], timeout=20, creationflags=NO_WINDOW,
                           stdin=subprocess.DEVNULL, capture_output=True, text=True)
        problem = toast_problem(r.stdout, name)
        if problem:
            return problem
        if r.returncode != 0:
            err = (r.stderr or "").strip().splitlines()
            return "Windows notification failed: " + (err[0][:200] if err else f"exit code {r.returncode}")
    elif IS_MAC:
        mac_note(title, text)
    elif IS_LINUX:
        return linux_note(title, text)
    return ""


def valid_webhook(url):
    u = (url or "").strip()
    return u.startswith(("https://discord.com/api/webhooks/", "https://discordapp.com/api/webhooks/",
                         "https://ptb.discord.com/api/webhooks/", "https://canary.discord.com/api/webhooks/"))


def _discord(url, title, text):
    if not valid_webhook(url):
        return
    body = json.dumps({"username": APP_NAME, "content": f"**{title}**\n{text}"[:1900], "allowed_mentions": {"parse": []}}).encode("utf-8")
    req = urllib.request.Request(url.strip(), data=body, method="POST",
                                 headers={"Content-Type": "application/json", "User-Agent": "RollsOfExile-alerts"})
    urllib.request.urlopen(req, timeout=15).close()
    return ""


_sound.label = "Sound"
_toast.label = DK.words()["note"]
_discord.label = "Discord"


def send(event, title, text, sound=True, toast=True, webhook="", report=None):
    """Fire the chosen alerts in the background. report(msg) hears about any that could not be shown."""
    if sound:
        _bg(_sound, event, report=report)
    if toast:
        _bg(_toast, title, text, report=report)
    if webhook:
        _bg(_discord, webhook, title, text, report=report)
