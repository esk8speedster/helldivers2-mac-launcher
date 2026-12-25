import contextlib
import io
from pathlib import Path
import sys
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "guest"), str(ROOT / "scripts")]
import ready  # noqa: E402


class ReadyTests(unittest.TestCase):
    def test_reading_needs_a_running_game(self):
        self.assertEqual(ready.reading("cpu=525 top=renderer:88 smc=1 float=8961 miss=6558"), 8961)
        self.assertEqual(ready.reading("cpu=282 top=helldivers2.exe:98 float=181172 miss=92577"), 181172)
        for line in ("game not running", "cpu=44 float=2016", "cpu=525 top=a:1 fex=none vm-avail=1", "sample failed: x", ""):
            self.assertIsNone(ready.reading(line))

    def test_verdict_on_recorded_ships(self):
        for values, fps, expected in (([8961, 11149, 7838, 8512, 8947], 62.5, "Ready to drop"),
                                      ([28112, 24957, 27724, 32025, 34706], 60.3, "Ready to drop"),
                                      ([170979, 148187, 147299, 109789, 106731], 60.3, "Restart the game"),
                                      ([561290, 604968, 600495, 600495, 600495], 13.0, "Restart the game"),
                                      ([9000] * 5, 15.0, "Restart the game"),
                                      ([85000] * 5, None, "Borderline"),
                                      ([9000] * 4, 60.0, "Check not finished")):
            self.assertEqual(ready.verdict(values, fps)[0], expected)

    def check(self, lines):
        guest = mock.MagicMock()
        guest.__enter__.return_value.run.side_effect = [(0, line) for line in lines]
        out = io.StringIO()
        with mock.patch.object(ready, "Guest", return_value=guest), mock.patch.object(ready, "log_size", return_value=0), \
                mock.patch.object(ready, "frames", return_value=" | fps=61.0 mid=60.0 low=30.0 hitches=1"), \
                mock.patch.object(ready.subprocess, "run") as say, contextlib.redirect_stdout(out):
            ready.main()
        return out.getvalue(), say.call_args.args[0]

    def test_paused_samples_are_skipped(self):
        text, spoken = self.check(["cpu=520 float=900000"] * 4 + ["cpu=12 float=5", "game not running"] + ["cpu=520 float=9000"] * 5)
        self.assertIn("READY TO DROP", text)
        self.assertIn("float 9,000, 61 fps", text)
        self.assertEqual(spoken, ["say", "Ready to drop"])

    def test_gives_up(self):
        self.assertIn("CHECK NOT FINISHED", self.check(["game not running"] * ready.TRIES)[0])


if __name__ == "__main__":
    unittest.main()
