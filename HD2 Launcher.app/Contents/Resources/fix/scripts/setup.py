#!/usr/bin/env python3
"""Build/install the HD2 FEX runtime in the user's running FX guest."""
import argparse
import json
from pathlib import Path
import sys

import paramiko

from fx_guest import Guest, ROOT

FILES = ("guest/build-fex.sh", "guest/install_fex.py", "guest/dependencies.sh",
         "guest/hd2_profile.py", "guest/hd2_graphics.py", "guest/hd2-launcher.sh",
         "guest/nptunix/nptunix.so", "guest/nptunix/d3d11.dll", "guest/nptunix/dxgi.dll", "guest/nptunix/d3d12.dll",
         "versions.json")

# Games run in their own systemd scopes, so stopping Steam alone can leave them (and FEXServer) running.
STOP_GAMES = "systemctl --user stop 'app-steam-app*.scope' >/dev/null 2>&1 || true"
STOP_ALL = STOP_GAMES + r"""
systemctl --user stop steam.service || exit 1
running() { pgrep -x FEXServer >/dev/null || pgrep -x helldivers2.exe >/dev/null || pgrep -x steam >/dev/null; }
for limit in 45 15; do
  n=0
  while running && [ "$n" -lt "$limit" ]; do sleep 1; n=$((n + 1)); done
  running || exit 0
  # Steam and every game are stopped: what is left has no user.
  pkill -TERM -x FEXServer || true
done
echo "Still running:"; pgrep -xl 'FEXServer|helldivers2.exe|steam'
exit 1
"""


def main():
    builds = json.loads((ROOT / "versions.json").read_text())["builds"]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", nargs="?", default="install", choices=("install", "restore", "status", "profile"))
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--build", choices=tuple(builds), default="confirmed")
    parser.add_argument("--renderer", choices=("dxmt", "gptk", "vulkan"),
                        help="dxmt: Direct3D 11 on FX's DXMT; gptk: Direct3D 11 on Apple's D3DMetal, experimental; vulkan: the game's default Direct3D 12 (default: keep current)")
    parser.add_argument("--smooth", choices=("on", "off"), help="fight smoothing, experimental (default: keep current)")
    args = parser.parse_args()
    if args.jobs < 1 or args.jobs > 32:
        parser.error("--jobs must be between 1 and 32")
    with Guest() as guest:
        _, home = guest.run(["sh", "-c", 'printf %s "$HOME"'], capture=True)
        remote = home + "/.local/share/helldivers2-mac-eac-fix"
        graphics = remote + "/guest/hd2_graphics.py"
        print(f"FX connected. Action: {args.action}", flush=True)
        guest.run(["mkdir", "-p", remote + "/guest/nptunix"])
        for rel in FILES:
            guest.upload(ROOT / rel, remote + "/" + rel)
        if args.action == "status":
            guest.run(["python3", remote + "/guest/install_fex.py", "status"])
            guest.run(["python3", remote + "/guest/hd2_profile.py", "status"])
            guest.run(["python3", graphics, "status"])
            return
        # Settled before anything is closed or built, so that a refusal changes nothing.
        renderer = "vulkan" if args.action == "restore" else args.renderer
        if not renderer:
            renderer = guest.run(["python3", graphics, "current"], capture=True)[1].strip()
        guest.run(["python3", graphics, "check", renderer])
        if args.action == "install":
            print("Closing any running game.", flush=True)
            guest.run(["sh", "-c", STOP_GAMES])
            check = 'for c in clang clang++ cmake ninja ld.lld git python3; do command -v "$c" >/dev/null || exit 1; done'
            if guest.run(["sh", "-c", check], capture=True, check=False)[0]:
                print("Installing SteamOS compiler dependencies (no system upgrade).", flush=True)
                guest.run(["sh", remote + "/guest/dependencies.sh"], sudo=True)
            guest.run(["env", f"JOBS={args.jobs}", "sh", remote + "/guest/build-fex.sh", args.build])
        print("Closing Steam inside FX; it restarts by itself.", flush=True)
        try:
            guest.run(["sh", "-c", STOP_ALL])
            if args.action == "install":
                guest.run(["python3", remote + "/guest/install_fex.py", "install"])
            guest.run(["python3", graphics, "apply", renderer])
            guest.run(["python3", remote + "/guest/hd2_profile.py",
                       "restore" if args.action == "restore" else "install", "--renderer", renderer]
                      + (["--smooth", args.smooth] if args.smooth else []))
            if args.action == "restore":
                guest.run(["python3", remote + "/guest/install_fex.py", "restore"])
        finally:
            guest.run(["systemctl", "--user", "start", "steam.service"], check=False)
    if args.action in ("install", "profile"):
        path = {"dxmt": "DXMT (DirectX 11)", "gptk": "GPTK (DirectX 11, experimental)"}.get(renderer, "Vulkan (DirectX 12)")
        print(f"\nSUCCESS: the HD2 anti-cheat fix is installed. Graphics: {path}. Leave Steam Launch Options empty.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, paramiko.SSHException) as exc:
        print(f"Setup stopped: {exc}", file=sys.stderr)
        raise SystemExit(1)
