HD2 Launcher 1.9.1. Based on https://github.com/stmSi/helldivers2-mac-eac-fix, commit f33fa7130454cf8361e84c3d5d545784510673fd
(Apache-2.0). FEX is built from https://github.com/StonkGuy/FEX (MIT).

Changes made for HD2 Launcher:
- versions.json, guest/build-fex.sh, scripts/setup.py: build StonkGuy/FEX eac-2610.5 (reported to load EAC in Helldivers 2 on
  the official FX app) or eac-2611.8 (faster, optional) instead of eac-2610.3 plus patches/fex-hd2.patch. Sources are verified by tree hash.
- scripts/setup.py: closes games and Steam in the VM and waits for FEX to exit, instead of stopping with an error.
- configure-fx.command: Macs with 32 GB or more give the VM 16 GiB instead of 12 GiB.
- guest/hd2_graphics.py, scripts/setup.py: "--renderer dxmt" now really selects DXMT on FX 1.11.1, as a separate tool made
  by FX's own builder over Proton Experimental. Without "--renderer" the current choice is kept (Direct3D 12 at first).
- guest/hd2-launcher.sh, guest/hd2_profile.py, scripts/setup.py: "--smooth on|off" (experimental, off at first) turns FEX's shrinking
  lookup table off for Helldivers 2. FEX's own performance counters are on; scripts/record.py and guest/sample.py read them.
- guest/hd2_graphics.py, guest/nptunix/: "--renderer gptk" (experimental) runs Helldivers 2 on FX's GPTK client and Apple's D3DMetal
  over Proton Experimental. nptunix.so is the x86-64 build of a part FX ships for ARM64 only (licenses/Neptune-MIT.txt).
  d3d11.dll, dxgi.dll and d3d12.dll there are FX's source plus nptunix/hd2-launcher.patch: waits under 1 ms are really that
  short, and a timing report goes to C:\hd2-gptk.log in the game's prefix. scripts/record.py adds it to the recording.
- guest/sample.py: also shows which threads raise the float and signal counters.
- scripts/ready.py, tests/test_ready.py: a check on the ship, from the same counters, of whether to drop in or restart the game.
- scripts/collect_logs.py, scripts/record.py, guest/sample.py, tests/test_setup.py, tests/test_graphics.py, tests/test_record.py: added.
The documents in docs/ describe the original project and its tested versions.
