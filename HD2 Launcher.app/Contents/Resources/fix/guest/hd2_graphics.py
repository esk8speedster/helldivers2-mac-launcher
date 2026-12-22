#!/usr/bin/env python3
"""Added for HD2 Launcher: run HD2 on FX's DXMT files over Proton Experimental, or on Proton Experimental itself.

FX builds its own DXMT tools only over Proton 10.0 and Proton 11.0 (ARM64), where HD2's anti-cheat is reported to stop
(210 and 206). This uses FX's builder (steam-dxmt-tool) and FX's DXMT files on Proton Experimental (x86-64) instead.
Proton itself is never changed: the tool is a separate directory of links plus those files.
"""
import argparse
import dataclasses
import importlib.util
from importlib.machinery import SourceFileLoader
import json
import os
from pathlib import Path
import re
import subprocess
import sys

APP = "553850"
TOOL = "steamac_dxmt_hd2"
DIRECTORY = "steamac-dxmt-hd2"   # FX recognises steamac-dxmt-*/tool/ as a thin DXMT tool
STOCK = {"name": "proton_experimental", "config": "", "priority": "250"}
FX = Path(os.environ.get("FX_LAYER_LIB", "/usr/lib/steamac"))
STEAM = Path(os.environ.get("STEAM_ROOT", str(Path.home() / ".local/share/Steam")))
STATE = Path(os.environ.get("STATE_DIR", str(Path.home() / ".local/share/helldivers2-mac-eac-fix"))) / "graphics.json"
CMDLINE = Path(os.environ.get("KERNEL_CMDLINE", "/proc/cmdline"))
CONFIG = STEAM / "config/config.vdf"


def fx_module(name):
    path = FX / name
    if not path.is_file():
        raise RuntimeError(f"This FX version has no {name}; DXMT needs FX 1.11.1.")
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(FX))
    module_name = "fx_" + name.replace("-", "_")
    spec = importlib.util.spec_from_loader(module_name, SourceFileLoader(module_name, str(path)))
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def mapping():
    return fx_module("steam-compat-default").mappings(CONFIG.read_text()).get(APP)


def renderer():
    return "dxmt" if (mapping() or {}).get("name") == TOOL else "vulkan"


def dxmt_allowed():
    return "steamac.gfx=dxmt" in CMDLINE.read_text().split()


def check(wanted):
    if wanted == "dxmt" and not dxmt_allowed():
        raise RuntimeError('DXMT is not allowed yet. In FX, open Settings > Advanced, turn on "Allow DXMT", '
                           "select Restart VM, wait for Steam, then try again.")


def source():
    manifest = STEAM / "steamapps/appmanifest_1493710.acf"
    found = re.search(r'"installdir"\s*"([^"]+)"', manifest.read_text()) if manifest.is_file() else None
    if not found:
        raise RuntimeError("Install Proton Experimental (not the ARM64 version) in Steam inside FX first.")
    return STEAM / "steamapps/common" / found[1]


def build():
    builder = fx_module("steam-dxmt-tool")
    proton = source()
    if not (proton / "steampipe_fixups.json").is_file():
        raise RuntimeError(f"Unexpected Proton layout (no steampipe_fixups.json in {proton.name}).")
    # FX's own x86-64 variant, over another Proton.
    variant = dataclasses.replace(builder.VARIANTS["x86_64"], name=TOOL, directory=DIRECTORY,
                                  display="HD2 DXMT (Proton Experimental)", source=proton.name)
    changed = builder.install(variant, proton, FX / "dxmt", STEAM / "compatibilitytools.d" / DIRECTORY)
    print("DXMT tool over Proton Experimental:", "built" if changed else "already up to date")


def assign(entry):
    if subprocess.run(["pgrep", "-x", "steam"], capture_output=True).returncode == 0:
        raise RuntimeError("Stop the Steam client before changing the compatibility tool.")
    compat = fx_module("steam-compat-default")
    text = CONFIG.read_text()
    updated = compat.set_mapping(text, APP, entry)
    if compat.mappings(updated).get(APP) != entry:
        raise RuntimeError("Steam's compatibility setting could not be changed; it was left as it was.")
    if updated != text:
        compat.atomic_write(CONFIG, updated)


def apply(wanted):
    check(wanted)
    current = mapping()
    ours = (current or {}).get("name") == TOOL
    if wanted == "dxmt":
        build()
        if not ours:
            STATE.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            STATE.write_text(json.dumps({"previous": current}) + "\n")
        assign({**STOCK, "name": TOOL})
        print("Helldivers 2 now uses DXMT (DirectX 11 on Metal).")
    elif ours:
        previous = json.loads(STATE.read_text())["previous"] if STATE.is_file() else None
        assign(previous or STOCK)
        print("Helldivers 2 now uses", (previous or STOCK)["name"], "again.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("current", "check", "apply", "status"))
    parser.add_argument("renderer", nargs="?", choices=("dxmt", "vulkan"))
    args = parser.parse_args()
    if args.action in ("check", "apply") and not args.renderer:
        parser.error("name a renderer: dxmt or vulkan")
    if args.action == "current":
        print(renderer())
    elif args.action == "check":
        check(args.renderer)
    elif args.action == "apply":
        apply(args.renderer)
    else:
        print("Compatibility tool for HD2:", (mapping() or {}).get("name", "Steam default"))
        print("Allow DXMT active in this VM start:", "yes" if dxmt_allowed() else "no")


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError, KeyError) as exc:
        raise SystemExit(str(exc))
