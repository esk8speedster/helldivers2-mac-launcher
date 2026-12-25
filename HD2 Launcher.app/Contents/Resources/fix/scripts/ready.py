#!/usr/bin/env python3
"""Added for HD2 Launcher: checks on the ship whether this session looks healthy enough for a mission. Read-only.

The limits come from one Mac's recordings (M1 Max, DXMT, 1080p Low). FEX's float counter was about 3,000-55,000 a second on
the ship before good missions, 110,000-170,000 before a mission at 11-17 fps, and 600,000 on a ship that ran at 13 fps."""
import re
import statistics
import subprocess

import paramiko

from fx_guest import Guest, ROOT
from record import REMOTE, frames, log_size

GOOD, BAD = 70_000, 100_000   # float counter, per second
SLOW = 40                     # fps on the ship; healthy sessions ran at 49-70
BUSY = 380                    # processor use in %; below this the game is paused, loading or in a menu
NEEDED, TRIES = 5, 16         # samples in a row, and samples before giving up


def reading(line):
    """The float counter of one sample, or None if the game was not really running."""
    values = dict(re.findall(r"\b(cpu|float)=(\d+)", line))
    if "float" not in values:
        return None
    level = int(values["float"])
    # A very slow session also uses little processor time, but only a running game counts this high.
    return level if int(values["cpu"]) >= BUSY or level > BAD else None


def verdict(values, fps):
    """A short result to speak, and the reason."""
    if len(values) < NEEDED:
        return "Check not finished", ("The game was paused, loading or not running for most of the check. "
                                      "Stand on the ship, keep the game in front, and check again.")
    level = statistics.median(values)
    facts = f"float {level:,.0f}" + (f", {fps:.0f} fps" if fps else ", fps not reported")
    if level > BAD or (fps and fps < SLOW):
        return "Restart the game", (f"This session looks unhealthy ({facts}). Quit only Helldivers 2, leave FX open, start the game "
                                    "again and repeat this check. Restart FX only if that does not help.")
    if level > GOOD:
        return "Borderline", f"This session is between good and bad ({facts}). Wait a minute on the ship and check again."
    return "Ready to drop", f"This session looks healthy ({facts})."


def main():
    print("Checking the ship. Stand on your ship and keep the game in front.\n"
          "This takes one to four minutes. The result is also spoken aloud.\n", flush=True)
    values, fps = [], None
    try:
        with Guest() as guest:
            guest.upload(ROOT / "guest/sample.py", REMOTE)
            for _ in range(TRIES):
                position = log_size()
                status, line = guest.run(["python3", REMOTE, "12"], capture=True, check=False)
                value = None if status else reading(line)
                if value is None:
                    values, fps = [], None   # FX's next frame-rate line would include the pause
                    print("  waiting: the game is paused, loading or not running", flush=True)
                    continue
                values.append(value)
                # FX's line covers the last 30 seconds, so it counts only after that much play.
                rate = re.search(r"fps=([\d.]+)", frames(position)) if len(values) > 2 else None
                fps = float(rate.group(1)) if rate else fps
                print(f"  {len(values)} of {NEEDED}: float {value:,}", flush=True)
                if len(values) == NEEDED:
                    break
    except KeyboardInterrupt:
        print("\nStopped.")
        return
    except (OSError, RuntimeError, paramiko.SSHException, EOFError) as exc:
        print(f"The check could not read FX: {exc}")
        return
    result, reason = verdict(values, fps)
    print(f"\n{result.upper()}\n{reason}\n\nThis is an estimate from a few recorded sessions, not a guarantee.", flush=True)
    try:
        subprocess.run(["say", result], timeout=15, check=False)
    except (OSError, subprocess.TimeoutExpired):
        pass


if __name__ == "__main__":
    main()
