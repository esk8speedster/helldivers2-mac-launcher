import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import setup  # noqa: E402


class FakeGuest:
    fail = None
    current = "vulkan\n"

    def __init__(self):
        self.calls = []
        FakeGuest.last = self

    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass

    def upload(self, *_):
        pass

    def run(self, args, capture=False, sudo=False, check=True):
        line = " ".join(args)
        self.calls.append(line)
        if self.fail and self.fail in line:
            raise RuntimeError("failed")
        return (0, self.current if "current" in line else "/home/steamos") if capture else 0


def run(*argv, fail=None):
    FakeGuest.fail = fail
    with mock.patch.object(setup, "Guest", FakeGuest), mock.patch.object(sys, "argv", ["setup.py", *argv]):
        setup.main()


def position(calls, text):
    return next(i for i, c in enumerate(calls) if text in c)


class SetupTests(unittest.TestCase):
    def test_install_order_and_default_build(self):
        run("install")
        c = FakeGuest.last.calls
        order = [position(c, t) for t in ("build-fex.sh confirmed", "stop steam.service", "install_fex.py install",
                                          "hd2_graphics.py apply vulkan", "hd2_profile.py install --renderer vulkan", "start steam.service")]
        self.assertEqual(order, sorted(order))

    def test_steam_restarts_after_failure(self):
        with self.assertRaises(RuntimeError):
            run("install", "--build", "newer", fail="install_fex.py")
        self.assertIn("start steam.service", FakeGuest.last.calls[-1])

    def test_failed_build_leaves_steam_alone(self):
        with self.assertRaises(RuntimeError):
            run("install", fail="build-fex.sh")
        self.assertFalse([c for c in FakeGuest.last.calls if "steam.service" in c])

    def test_repair_keeps_dxmt(self):
        with mock.patch.object(FakeGuest, "current", "dxmt\n"):
            run("install")
        self.assertTrue(position(FakeGuest.last.calls, "hd2_profile.py install --renderer dxmt"))

    def test_refusal_changes_nothing(self):
        with self.assertRaises(RuntimeError):
            run("profile", "--renderer", "dxmt", fail="check dxmt")
        self.assertFalse([c for c in FakeGuest.last.calls if "steam.service" in c])

    def test_smoothing_keeps_renderer(self):
        with mock.patch.object(FakeGuest, "current", "dxmt\n"):
            run("profile", "--smooth", "on")
            self.assertTrue(position(FakeGuest.last.calls, "hd2_profile.py install --renderer dxmt --smooth on"))
            run("profile", "--renderer", "dxmt")
        self.assertFalse([c for c in FakeGuest.last.calls if "--smooth" in c])

    def test_gptk_uploads_its_part(self):
        self.assertIn("guest/nptunix/nptunix.so", setup.FILES)
        run("profile", "--renderer", "gptk")
        self.assertTrue(position(FakeGuest.last.calls, "hd2_profile.py install --renderer gptk"))

    def test_restore_leaves_dxmt(self):
        run("restore")
        self.assertTrue(position(FakeGuest.last.calls, "hd2_graphics.py apply vulkan"))


if __name__ == "__main__":
    unittest.main()
