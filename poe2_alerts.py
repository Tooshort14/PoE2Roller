"""Alerts when a run ends: a sound, a Windows (or Mac) notification, a Discord message. No extra packages.
Every function runs in the background and never raises: an alert must not stop the program."""
import base64
import json
import subprocess
import sys
import threading
import urllib.request

IS_WIN = sys.platform == "win32"
IS_MAC = sys.platform == "darwin"
# An app id Windows already knows, so the notification shows without installing anything.
PS_APP_ID = r"{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\WindowsPowerShell\v1.0\powershell.exe"
NO_WINDOW = 0x08000000


def _bg(fn, *a):
    threading.Thread(target=lambda: _safe(fn, *a), daemon=True).start()


def _safe(fn, *a):
    try:
        fn(*a)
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


def _ps_quote(text):
    return "'" + str(text).replace("'", "''") + "'"


def toast_script(title, text):
    """PowerShell that shows a Windows notification (Windows 10/11)."""
    return ("[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, "
            "ContentType = WindowsRuntime] > $null\n"
            "$t = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent("
            "[Windows.UI.Notifications.ToastTemplateType]::ToastText02)\n"
            "$x = $t.GetElementsByTagName('text')\n"
            f"$x.Item(0).AppendChild($t.CreateTextNode({_ps_quote(title)})) > $null\n"
            f"$x.Item(1).AppendChild($t.CreateTextNode({_ps_quote(text)})) > $null\n"
            "$n = [Windows.UI.Notifications.ToastNotification]::new($t)\n"
            f"[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier({_ps_quote(PS_APP_ID)})"
            ".Show($n)\n")


def _toast(title, text):
    if IS_WIN:
        enc = base64.b64encode(toast_script(title, text).encode("utf-16-le")).decode("ascii")
        subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                        "-EncodedCommand", enc], timeout=20, creationflags=NO_WINDOW,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    elif IS_MAC:
        t = str(text).replace('"', "'")
        h = str(title).replace('"', "'")
        subprocess.run(["osascript", "-e", f'display notification "{t}" with title "{h}"'], timeout=10)


def valid_webhook(url):
    u = (url or "").strip()
    return u.startswith(("https://discord.com/api/webhooks/", "https://discordapp.com/api/webhooks/",
                         "https://ptb.discord.com/api/webhooks/", "https://canary.discord.com/api/webhooks/"))


def _discord(url, title, text):
    if not valid_webhook(url):
        return
    body = json.dumps({"username": "PoE2 Roller", "content": f"**{title}**\n{text}"[:1900]}).encode("utf-8")
    req = urllib.request.Request(url.strip(), data=body, method="POST",
                                 headers={"Content-Type": "application/json", "User-Agent": "PoE2Roller-alerts"})
    urllib.request.urlopen(req, timeout=15).close()


def send(event, title, text, sound=True, toast=True, webhook=""):
    """Fire the chosen alerts in the background."""
    if sound:
        _bg(_sound, event)
    if toast:
        _bg(_toast, title, text)
    if webhook:
        _bg(_discord, webhook, title, text)
