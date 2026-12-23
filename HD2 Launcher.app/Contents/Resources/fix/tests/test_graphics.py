"""Runs hd2_graphics.py against FX 1.11.1's real helper scripts (set FX_SOURCE to a steamac checkout)."""
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
FX_SOURCE = os.environ.get("FX_SOURCE")
CONFIG = '''"InstallConfigStore"
{
	"Software"
	{
		"Valve"
		{
			"Steam"
			{
				"Secret"		"keep me"
				"CompatToolMapping"
				{
					"553850"
					{
						"name"		"proton_experimental"
						"config"		""
						"priority"		"250"
					}
					"570"
					{
						"name"		"proton_11"
						"config"		""
						"priority"		"250"
					}
				}
			}
		}
	}
}
'''


def pe():
    head = bytearray(b"MZ" + bytes(126))
    head[64:80] = b"Wine builtin DLL"
    struct.pack_into("<I", head, 60, 128)
    return bytes(head) + b"PE\0\0" + struct.pack("<H", 0x8664) + b"dxmt"


@unittest.skipUnless(FX_SOURCE, "FX_SOURCE is not set")
class GraphicsTests(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir)
        self.fx, self.steam = self.dir / "fx", self.dir / "steam"
        shutil.copytree(Path(FX_SOURCE) / "guest/layer/usr/lib/steamac", self.fx)
        self.put(self.fx / "dxmt/x86_64-unix/winemetal.so", b"\x7fELF\x02\x01" + bytes(12) + struct.pack("<H", 62) + bytes(60))
        for dll in ("d3d11", "dxgi", "d3d10core", "winemetal"):
            self.put(self.fx / f"dxmt/x86_64-windows/{dll}.dll", pe())
        self.proton = self.steam / "steamapps/common/Proton - Experimental"
        wine = self.proton / "files/lib/wine"
        self.put(self.proton / "proton", b'#!/bin/sh\n# Proton(os.path.dirname(sys.argv[0]))\nCURRENT_PREFIX_VERSION="11.0-100"\necho "proton $*"\n')
        (self.proton / "proton").chmod(0o755)
        self.put(self.proton / "version", b"1 experimental\n")
        self.put(self.proton / "toolmanifest.vdf", b'"manifest" { "commandline" "/proton %verb%" "require_tool_appid" "4183110" }\n')
        self.put(self.proton / "steampipe_fixups.json", b'{"empty_dirs": [], "no_write_paths": []}')
        self.put(wine / "x86_64-unix/ntdll.so", b"ntdll")
        self.put(wine / "x86_64-windows/ntdll.dll", b"ntdll")
        for dll in ("d3d11", "dxgi", "d3d10core", "d3d9"):
            self.put(wine / f"dxvk/x86_64-windows/{dll}.dll", b"stock dxvk " + dll.encode())
        (self.proton / "files/share/default_pfx/drive_c/windows/system32").mkdir(parents=True)
        self.put(self.steam / "steamapps/appmanifest_1493710.acf", b'"AppState" { "installdir"\t\t"Proton - Experimental" }')
        self.config = self.steam / "config/config.vdf"
        self.put(self.config, CONFIG.encode())
        self.cmdline("console=hvc0 steamac.gfx=dxmt")
        self.tool = self.steam / "compatibilitytools.d/steamac-dxmt-hd2/tool"

    def put(self, path, data):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def cmdline(self, text):
        (self.dir / "cmdline").write_text(text + "\n")

    def run_tool(self, *args, ok=True):
        env = {**os.environ, "FX_LAYER_LIB": str(self.fx), "STEAM_ROOT": str(self.steam),
               "STATE_DIR": str(self.dir / "state"), "KERNEL_CMDLINE": str(self.dir / "cmdline")}
        done = subprocess.run([sys.executable, str(ROOT / "guest/hd2_graphics.py"), *args], env=env, capture_output=True, text=True)
        self.assertEqual(done.returncode == 0, ok, done.stdout + done.stderr)
        return done.stdout + done.stderr

    def stock(self):
        return {str(p.relative_to(self.proton)): p.read_bytes() for p in self.proton.rglob("*") if p.is_file()}

    def test_dxmt_and_back(self):
        before = self.stock()
        self.assertEqual(self.run_tool("current").strip(), "vulkan")
        self.run_tool("apply", "dxmt")
        self.assertEqual(self.run_tool("current").strip(), "dxmt")
        wine = self.tool / "files/lib/wine"
        for dll in ("d3d11", "dxgi", "d3d10core"):
            data = (wine / f"dxvk/x86_64-windows/{dll}.dll").read_bytes()
            self.assertIn(b"dxmt", data)
            self.assertNotIn(b"Wine builtin DLL", data)
        self.assertEqual((wine / "dxvk/x86_64-windows/d3d9.dll").read_bytes(), b"stock dxvk d3d9")
        self.assertIn(b"Wine builtin DLL", (wine / "x86_64-windows/winemetal.dll").read_bytes())
        self.assertTrue((wine / "x86_64-unix/winemetal.so").is_file())
        manifest = (self.tool / "toolmanifest.vdf").read_text()
        self.assertIn('"/run %verb%"', manifest)
        self.assertIn("4183110", manifest)
        self.assertEqual(self.stock(), before)
        self.assertIn("already up to date", self.run_tool("apply", "dxmt"))
        self.run_tool("apply", "vulkan")
        self.assertEqual(self.run_tool("current").strip(), "vulkan")
        self.assertEqual(sorted(self.config.read_text().split()), sorted(CONFIG.split()))   # FX's helper moves the entry

    def neptune(self):
        for dll in ("d3d11", "dxgi", "d3d12", "nptunix"):
            self.put(self.fx / f"neptune-payload/x86_64-windows/{dll}.dll", pe() + b" neptune " + dll.encode())
        for dll in ("d3d12", "d3d12core"):
            self.put(self.proton / f"files/lib/wine/vkd3d-proton/x86_64-windows/{dll}.dll", b"stock " + dll.encode())
        self.cmdline("console=hvc0 steamac.gfx=dxmt steamac.gptk=1")
        self.gptk = self.steam / "compatibilitytools.d/steamac-gptk-hd2/tool"

    def test_gptk_and_back(self):
        self.neptune()
        before = self.stock()
        self.run_tool("apply", "dxmt")
        self.assertIn(": built", self.run_tool("apply", "gptk"))
        self.assertEqual(self.run_tool("current").strip(), "gptk")
        wine = self.gptk / "files/lib/wine"
        for name in ("dxvk/x86_64-windows/d3d11", "dxvk/x86_64-windows/dxgi", "vkd3d-proton/x86_64-windows/d3d12", "x86_64-windows/nptunix"):
            own = ROOT / "guest/nptunix" / (Path(name).name + ".dll")
            self.assertEqual((wine / (name + ".dll")).read_bytes(), own.read_bytes()) if own.is_file() \
                else self.assertIn(b"neptune", (wine / (name + ".dll")).read_bytes())
            self.assertFalse((wine / (name + ".dll")).is_symlink())
        self.assertEqual((wine / "x86_64-unix/nptunix.so").read_bytes(), (ROOT / "guest/nptunix/nptunix.so").read_bytes())
        for name in ("vkd3d-proton/x86_64-windows/d3d12core.dll", "x86_64-windows/ntdll.dll", "x86_64-unix/ntdll.so"):
            self.assertTrue((wine / name).is_file())
        self.assertIn('"/run %verb%"', (self.gptk / "toolmanifest.vdf").read_text())
        self.assertEqual(self.stock(), before)
        self.assertIn("already up to date", self.run_tool("apply", "gptk"))
        self.put(self.proton / "version", b"2 experimental\n")
        self.assertIn(": built", self.run_tool("apply", "gptk"))
        self.run_tool("apply", "dxmt")
        self.assertEqual(self.run_tool("current").strip(), "dxmt")
        self.run_tool("apply", "gptk")
        self.run_tool("apply", "vulkan")
        self.assertEqual(sorted(self.config.read_text().split()), sorted(CONFIG.split()))
        self.assertEqual([p.name for p in self.gptk.parents[1].iterdir() if p.name.startswith(".")], [])

    def test_gptk_run_script(self):
        self.neptune()
        self.put(self.proton / "proton", b'#!/bin/sh\n# Proton(os.path.dirname(sys.argv[0]))\nCURRENT_PREFIX_VERSION="11.0-100"\n'
                 b'echo "$0 $* [$WINEDLLOVERRIDES]"\n')
        self.run_tool("apply", "gptk")
        data = self.dir / "compat"
        self.put(data / "version", b"11.0-100\n")
        entry = data / "pfx/drive_c/windows/system32/nptunix.dll"
        entry.parent.mkdir(parents=True)
        env = {**os.environ, "STEAM_COMPAT_DATA_PATH": str(data), "KERNEL_CMDLINE": str(self.dir / "cmdline")}

        def launch():
            return subprocess.run([str(self.gptk / "run"), "run", "game.exe"], capture_output=True, text=True, env=env).stdout.strip()
        self.cmdline("console=hvc0 steamac.gptk=0")
        self.assertEqual(launch(), f"{self.proton.resolve()}/proton run game.exe []")
        self.assertFalse(entry.exists())
        self.cmdline("console=hvc0 steamac.gptk=1")
        self.assertEqual(launch(), f"{self.gptk}/proton run game.exe [d3d11,dxgi,d3d12=n;d3d10core=;nptunix=b]")
        self.assertIn(b"neptune", entry.read_bytes())

    def test_gptk_refused(self):
        self.neptune()
        self.put(self.fx / "neptune-payload/x86_64-windows/nptunix.dll", b"damaged" * 20)
        self.assertIn("Unexpected file type", self.run_tool("apply", "gptk", ok=False))
        self.cmdline("console=hvc0 steamac.gfx=dxmt")
        self.assertIn("Allow GPTK", self.run_tool("apply", "gptk", ok=False))
        self.assertEqual(self.config.read_text(), CONFIG)
        self.assertFalse(self.gptk.exists())

    def test_run_script_puts_winemetal_in_the_prefix(self):
        self.run_tool("apply", "dxmt")
        data = self.dir / "compat"
        self.put(data / "version", b"11.0-100\n")
        (data / "pfx/drive_c/windows/system32").mkdir(parents=True)
        done = subprocess.run([str(self.tool / "run"), "waitforexitandrun", "game.exe"], capture_output=True, text=True,
                              env={**os.environ, "STEAM_COMPAT_DATA_PATH": str(data)})
        self.assertEqual(done.stdout.strip(), "proton waitforexitandrun game.exe")
        self.assertTrue((data / "pfx/drive_c/windows/system32/winemetal.dll").is_file())

    def test_fx_leaves_the_choice_alone(self):
        self.run_tool("apply", "dxmt")
        chosen = self.config.read_bytes()
        for mode in ("dxmt", "vulkan"):
            subprocess.run([sys.executable, str(self.fx / "steam-compat-default"), mode], capture_output=True, env={
                **os.environ, "STEAMAC_STEAM_ROOT": str(self.steam), "STEAMAC_GFX_STATE": str(self.dir / "gfx"),
                "STEAMAC_DXMT_DIR": str(self.fx / "dxmt")})
            self.assertEqual(self.config.read_bytes(), chosen)

    def test_refused_until_allowed_in_fx(self):
        self.cmdline("console=hvc0 steamac.gfx=vulkan")
        self.assertIn("Allow DXMT", self.run_tool("apply", "dxmt", ok=False))
        self.assertEqual(self.config.read_text(), CONFIG)
        self.assertFalse(self.tool.exists())

    def test_proton_update_rebuilds(self):
        self.run_tool("apply", "dxmt")
        self.put(self.proton / "version", b"2 experimental\n")
        self.assertIn(": built", self.run_tool("apply", "dxmt"))
        self.assertEqual(json.loads((self.dir / "state/graphics.json").read_text())["previous"]["name"], "proton_experimental")


if __name__ == "__main__":
    unittest.main()
