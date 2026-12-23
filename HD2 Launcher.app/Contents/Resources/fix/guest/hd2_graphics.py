#!/usr/bin/env python3
"""Added for HD2 Launcher: run HD2 on FX's DXMT or GPTK files over Proton Experimental, or on Proton Experimental itself.

FX builds its own DXMT tools only over Proton 10.0 and Proton 11.0 (ARM64), where HD2's anti-cheat is reported to stop
(210 and 206). This uses FX's builder (steam-dxmt-tool) and FX's DXMT files on Proton Experimental (x86-64) instead.
Proton itself is never changed: the tool is a separate directory of links plus those files.

GPTK (experimental): the same idea with FX's Neptune client, which sends Direct3D calls to Apple's D3DMetal on the Mac. FX
ships its Linux half for ARM64 Proton only; nptunix/nptunix.so is that half for x86-64. The Direct3D files are FX's source with
nptunix/hd2-launcher.patch.
"""
import argparse
import dataclasses
import importlib.util
from importlib.machinery import SourceFileLoader
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile

APP = "553850"
TOOL = "steamac_dxmt_hd2"
DIRECTORY = "steamac-dxmt-hd2"   # FX recognises steamac-dxmt-*/tool/ as a thin DXMT tool
GPTK_TOOL = "steamac_gptk_hd2"
GPTK_DIRECTORY = "steamac-gptk-hd2"
RENDERERS = {TOOL: "dxmt", GPTK_TOOL: "gptk"}
STOCK = {"name": "proton_experimental", "config": "", "priority": "250"}
FX = Path(os.environ.get("FX_LAYER_LIB", "/usr/lib/steamac"))
STEAM = Path(os.environ.get("STEAM_ROOT", str(Path.home() / ".local/share/Steam")))
STATE = Path(os.environ.get("STATE_DIR", str(Path.home() / ".local/share/helldivers2-mac-eac-fix"))) / "graphics.json"
CMDLINE = Path(os.environ.get("KERNEL_CMDLINE", "/proc/cmdline"))
CONFIG = STEAM / "config/config.vdf"
CLIENT = Path(__file__).resolve().parent / "nptunix"   # HD2 Launcher's builds: shorter waits, and a timing report
WINE = Path("files/lib/wine")
# Where the tool differs from Proton: FX's Direct3D files, and the transport between Wine and the graphics device.
GPTK_FILES = {WINE / "dxvk/x86_64-windows/d3d11.dll": "d3d11.dll", WINE / "dxvk/x86_64-windows/dxgi.dll": "dxgi.dll",
              WINE / "vkd3d-proton/x86_64-windows/d3d12.dll": "d3d12.dll", WINE / "x86_64-windows/nptunix.dll": "nptunix.dll"}
GPTK_MARK = ".hd2-gptk.json"
GPTK_RUN = r"""#!/bin/sh
# Written by hd2_graphics.py. No realpath: proton takes its directory from the path it is started as.
here=${0%/*}
# GPTK switched off in FX since: run the game on Proton Experimental itself.
case " $(cat "${KERNEL_CMDLINE:-/proc/cmdline}") " in *" steamac.gptk=1 "*) ;; *) exec "@STOCK@/proton" "$@" ;; esac
# As FX does: DXVK's d3d10core needs a function that FX's d3d11 lacks.
export WINEDLLOVERRIDES="${WINEDLLOVERRIDES:+$WINEDLLOVERRIDES;}d3d11,dxgi,d3d12=n;d3d10core=;nptunix=b"
# What the game waits for, every 10 seconds; scripts/record.py reads it.
export NPT_DEBUG=profile NPT_PROFILE_PERIOD_MS=10000 NPT_STUTTER_MS=10000 NPT_LOG_FILE='C:\hd2-gptk.log'
if [ -n "${STEAM_COMPAT_DATA_PATH:-}" ]; then
    s=$STEAM_COMPAT_DATA_PATH/pfx/drive_c/windows/system32
    # proton removes files it did not put there when it creates or upgrades a prefix: let it do that first
    want=$(grep -m1 '^CURRENT_PREFIX_VERSION=' "$here/proton" | cut -d'"' -f2)
    have=$(cat "$STEAM_COMPAT_DATA_PATH/version" 2>/dev/null)
    if [ ! -d "$s" ] || [ -z "$want" ] || [ "$have" != "$want" ]; then
        "$here/proton" getcompatpath / >/dev/null 2>&1
    fi
    dll=$here/files/lib/wine/x86_64-windows/nptunix.dll
    case ${1:-} in run|waitforexitandrun) rm -f "$STEAM_COMPAT_DATA_PATH/pfx/drive_c/hd2-gptk.log" ;; esac
    if [ -d "$s" ] && ! cmp -s "$dll" "$s/nptunix.dll"; then
        rm -f "$s/nptunix.dll" && cp "$dll" "$s/nptunix.dll"
    fi
fi
exec "$here/proton" "$@"
"""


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
    return RENDERERS.get((mapping() or {}).get("name"), "vulkan")


def dxmt_allowed():
    return "steamac.gfx=dxmt" in CMDLINE.read_text().split()


def gptk_allowed():
    return "steamac.gptk=1" in CMDLINE.read_text().split()


def check(wanted):
    if wanted == "dxmt" and not dxmt_allowed():
        raise RuntimeError('DXMT is not allowed yet. In FX, open Settings > Advanced, turn on "Allow DXMT", '
                           "select Restart VM, wait for Steam, then try again.")
    if wanted == "gptk" and not gptk_allowed():
        raise RuntimeError('GPTK is not active yet. In FX, open Settings > Advanced, turn on "Allow GPTK", choose Apple\'s '
                           "D3DMetal.framework, check that no red message is shown, select Restart VM, wait for Steam, then try again.")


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


def machine(path):
    """Processor type of a Windows or Linux file, so that a wrong or damaged one is never installed."""
    data = path.read_bytes()
    if data[:4] == b"\x7fELF":
        return struct.unpack_from("<H", data, 18)[0]
    offset = struct.unpack_from("<I", data, 60)[0] if data[:2] == b"MZ" else len(data)
    return struct.unpack_from("<H", data, offset + 4)[0] if data[offset:offset + 4] == b"PE\0\0" else None


def build_gptk():
    builder = fx_module("steam-dxmt-tool")
    proton = source().resolve()
    payload = FX / "neptune-payload/x86_64-windows"
    files = {target: (payload if name == "nptunix.dll" else CLIENT) / name for target, name in GPTK_FILES.items()}
    files[WINE / "x86_64-unix/nptunix.so"] = CLIENT / "nptunix.so"
    for path in files.values():
        if not path.is_file():
            raise RuntimeError(f"This FX version has no {path.name} for GPTK; it needs FX 1.11.1.")
        if machine(path) != (62 if path.suffix == ".so" else 0x8664):
            raise RuntimeError(f"Unexpected file type: {path}")
    manifest = (proton / "toolmanifest.vdf").read_text()
    if builder.ARGV0_BASE not in (proton / "proton").read_text() or builder.COMMANDLINE not in manifest \
            or not (proton / WINE / "x86_64-unix/ntdll.so").is_file():
        raise RuntimeError("Unexpected Proton Experimental layout; GPTK was not set up.")
    receipt = json.dumps({"proton": str(proton), "run": GPTK_RUN,
                          "files": {str(p): builder.digest(p) for p in [*files.values(), proton / "version", proton / "proton"]}})
    destination = STEAM / "compatibilitytools.d" / GPTK_DIRECTORY
    if destination.is_symlink() or destination.exists() and not (destination / GPTK_MARK).is_file():
        raise RuntimeError(f"Refusing to replace {destination}: HD2 Launcher did not make it.")
    if destination.exists() and (destination / GPTK_MARK).read_text() == receipt:
        print("GPTK tool over Proton Experimental: already up to date")
        return
    destination.parent.mkdir(parents=True, exist_ok=True)
    real = sorted({parent for target in files for parent in target.parents}, key=lambda path: len(path.parts))
    with tempfile.TemporaryDirectory(prefix=".gptk-tool-", dir=destination.parent) as scratch:
        stage = Path(scratch) / "stage"
        tool = stage / "tool"
        stage.mkdir()
        for relative in real:
            (tool / relative).mkdir()
            for entry in (proton / relative).iterdir() if (proton / relative).is_dir() else ():
                inside = relative / entry.name
                if inside not in real and inside not in files and entry.name not in (".steamac-dxmt", "run") \
                        and (relative != Path(".") or entry.name not in builder.SKIP):
                    (tool / inside).symlink_to(entry)
        for target, path in files.items():
            shutil.copyfile(path, tool / target)
        builder.apply_fixups(proton, tool)
        (tool / "run").write_text(GPTK_RUN.replace("@STOCK@", str(proton)))
        (tool / "run").chmod(0o755)
        (tool / "toolmanifest.vdf").write_text(manifest.replace(builder.COMMANDLINE, '"/run %verb%"'))
        (stage / "compatibilitytool.vdf").write_text(
            '"compatibilitytools" { "compat_tools" { "' + GPTK_TOOL + '" {\n"install_path" "tool"\n'
            '"display_name" "HD2 GPTK (Proton Experimental)"\n"from_oslist" "windows"\n"to_oslist" "linux"\n} } }\n')
        (stage / GPTK_MARK).write_text(receipt)
        if destination.exists():
            destination.rename(Path(scratch) / "previous")
        stage.rename(destination)
    print("GPTK tool over Proton Experimental: built")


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
    ours = (current or {}).get("name") in RENDERERS
    if wanted in RENDERERS.values():
        build() if wanted == "dxmt" else build_gptk()
        if not ours:
            STATE.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            STATE.write_text(json.dumps({"previous": current}) + "\n")
        assign({**STOCK, "name": TOOL if wanted == "dxmt" else GPTK_TOOL})
        print("Helldivers 2 now uses", "DXMT (DirectX 11 on Metal)." if wanted == "dxmt" else "GPTK (DirectX 11 on Apple's D3DMetal).")
    elif ours:
        previous = json.loads(STATE.read_text())["previous"] if STATE.is_file() else None
        assign(previous or STOCK)
        print("Helldivers 2 now uses", (previous or STOCK)["name"], "again.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("current", "check", "apply", "status"))
    parser.add_argument("renderer", nargs="?", choices=("dxmt", "gptk", "vulkan"))
    args = parser.parse_args()
    if args.action in ("check", "apply") and not args.renderer:
        parser.error("name a renderer: dxmt, gptk or vulkan")
    if args.action == "current":
        print(renderer())
    elif args.action == "check":
        check(args.renderer)
    elif args.action == "apply":
        apply(args.renderer)
    else:
        print("Compatibility tool for HD2:", (mapping() or {}).get("name", "Steam default"))
        print("Allow DXMT active in this VM start:", "yes" if dxmt_allowed() else "no")
        print("Allow GPTK active in this VM start:", "yes" if gptk_allowed() else "no")


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError, KeyError) as exc:
        raise SystemExit(str(exc))
