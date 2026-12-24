"""
Linux and Mac: hears the player's own Ctrl+Alt+C for the Safe edition's live helper (no GUI). On Windows the app's key listener does that
(App._key_filter), with the same rules:

- only while the live helper is open and Path of Exile 2 is the window in front;
- one press of the key, one look at the clipboard, however long the key is held (Grinding Gear Games allows one read per manual key press);
- nothing was copied: nothing is read.

It looks at three keys, 50 times a second. It never presses one.
"""
import threading
import time

import poe2_desktop as DK


class Ears:
    LOOK = 0.02                           # seconds between two looks: a quick press lasts about 0.05
    WAIT = 1.0                            # how long the game may take to copy

    def __init__(self, listening, read, heard, problem=lambda e: None):
        """listening(): is the live helper open? read(): the clipboard's text. heard(text), problem(error): what to do with it."""
        self.listening, self.read, self.heard, self.problem = listening, read, heard, problem
        self.on = True

    def start(self):
        threading.Thread(target=self._run, daemon=True).start()

    def stop(self):
        self.on = False

    def _run(self):
        held, count = True, None                      # a key that is already down when it starts to listen isn't a press
        while self.on:
            time.sleep(self.LOOK)
            try:
                if not self.listening():
                    held, count = True, None
                    continue
                now, down = DK.clip_count(), DK.key_down(DK.KEY_C)
                if down and not held and count is not None and DK.key_down(DK.CTRL) and DK.key_down(DK.ALT) and DK.game_in_front():
                    if self._copied(count):           # counted before the press: the game can be quicker than the look
                        self.heard(self.read() or "")
                    now, down = DK.clip_count(), True
                held, count = down, now
            except Exception as e:
                self.problem(e)
                held = True

    def _copied(self, before):
        """Waits until the clipboard has changed, and until it stays the same for a moment (emptied first, then filled)."""
        end, seen, still = time.time() + self.WAIT, before, 0
        while time.time() < end:
            time.sleep(0.01)
            now = DK.clip_count()
            still = still + 1 if now == seen else 0
            seen = now
            if now != before and still >= 3:
                return True
        return False
