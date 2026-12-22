#!/usr/bin/env python3
"""Added for HD2 Launcher: read-only collection of HD2/EAC logs from the running FX guest."""
import paramiko

from fx_guest import Guest

SCRIPT = r'''
S="$HOME/.local/share/Steam"
for id in 553850 1493710 3127680 1826330; do
  m="$S/steamapps/appmanifest_$id.acf"
  if [ -f "$m" ]; then printf '%s: ' "$id"; sed -nE 's/^[[:space:]]*"(name|buildid|StateFlags)"[[:space:]]*"([^"]*)".*/\1=\2/p' "$m" | tr '\n' ' '; echo
  else echo "$id: NOT INSTALLED"; fi
done
T="$S/steamapps/common/FEX-Emu"
echo "FEX in use: $(sed -n 's/^FEX describe[[:space:]]*//p' "$T/VERSIONS.txt" 2>/dev/null)"
grep -q HD2_FX_LOCAL_PROFILE "$T/fex-compat-tool" 2>/dev/null && echo "HD2 profile: installed" || echo "HD2 profile: NOT INSTALLED"
G="$HOME/.local/share/helldivers2-mac-eac-fix/guest/hd2_graphics.py"
[ -f "$G" ] && python3 "$G" status 2>&1
echo "Still running: $(pgrep -xl 'FEXServer|helldivers2.exe|steam' | tr '\n' ' ')"
df -h "$HOME" | awk 'NR==2{print "Free in FX: " $4}'
free -m | sed -n 2,3p
find "$S/steamapps/compatdata/553850/pfx/drive_c/users/steamuser/AppData" -ipath '*easyanticheat*' -name 'anticheatlauncher.log' 2>/dev/null | while IFS= read -r f; do
  echo "--- ${f##*/}"; tail -n 60 "$f"
done
echo "--- system messages"
journalctl -b --no-pager -o cat 2>/dev/null | grep -iE 'hd2|helldivers|FEX|EasyAntiCheat|start_protected|out of memory|oom-kill|segfault|GPU.*(hang|timeout|reset)' | tail -n 60
'''

try:
    with Guest() as guest:
        guest.run(["sh", "-c", SCRIPT], check=False)
except (OSError, RuntimeError, paramiko.SSHException) as exc:
    print(f"(could not read logs inside FX: {exc})")
