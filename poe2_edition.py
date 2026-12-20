"""Which edition this copy of Rolls of Exile is.

full  everything, including the pages that click and type in the game (at the player's own risk).
safe  the same program with no automation at all: it never presses a key, clicks or moves the mouse. It only
      reads what the player copies and the game's log file. The Safe builds (RollsOfExile-Safe.exe and the
      RollsOfExile-Safe-<version>.zip) replace this file with one line: EDITION = "safe".

POE2ROLLER_EDITION lets the tests start the full source as the Safe edition."""
import os

EDITION = "safe" if os.environ.get("POE2ROLLER_EDITION", "").lower() == "safe" else "full"
