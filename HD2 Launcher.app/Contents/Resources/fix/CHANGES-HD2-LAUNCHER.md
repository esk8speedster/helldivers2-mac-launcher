HD2 Launcher 1.4. Based on https://github.com/stmSi/helldivers2-mac-eac-fix, commit f33fa7130454cf8361e84c3d5d545784510673fd
(Apache-2.0). FEX is built from https://github.com/StonkGuy/FEX (MIT).

Changes made for HD2 Launcher:
- versions.json, guest/build-fex.sh, scripts/setup.py: build StonkGuy/FEX eac-2610.5 (reported to load EAC in Helldivers 2 on
  the official FX app) or eac-2611.8 (faster, optional) instead of eac-2610.3 plus patches/fex-hd2.patch. Sources are verified by tree hash.
- scripts/setup.py: closes games and Steam in the VM and waits for FEX to exit, instead of stopping with an error.
- configure-fx.command: Macs with 32 GB or more give the VM 16 GiB instead of 12 GiB.
- guest/hd2_graphics.py, scripts/setup.py: "--renderer dxmt" now really selects DXMT on FX 1.11.1, as a separate tool made
  by FX's own builder over Proton Experimental. Without "--renderer" the current choice is kept (Direct3D 12 at first).
- scripts/collect_logs.py, tests/test_setup.py, tests/test_graphics.py: added.
The documents in docs/ describe the original project and its tested versions.
