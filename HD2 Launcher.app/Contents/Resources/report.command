#!/bin/bash
# Prints a fault report, copies it to the clipboard and saves it. Nothing is sent anywhere.
DATA="$HOME/Library/HD2Launcher"; FIX="$DATA/fix"; OUT="$DATA/fault-report.txt"; RAW=$(mktemp)
FXLOG="$HOME/Library/Logs/es.fxgam.steamac/steamac-vm.log"
trap 'rm -f "$RAW"' EXIT
mkdir -p "$DATA"

section() { printf '\n== %s ==\n' "$1"; }
last() { if [ -s "$1" ]; then tail -n "$2" "$1"; else echo "(no log)"; fi; }

redact() {   # user name, home folder, e-mail, Steam IDs, IPv4 addresses, passwords and tokens
  sed -E -e "s#$HOME#~#g" -e "s#$(id -un)#<user>#g" -e "s#$(hostname -s)#<mac>#g" \
    -e 's/[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}/<email>/g' \
    -e 's/7656119[0-9]{10}/<steamid>/g' -e 's/U:1:[0-9]+/<steamid>/g' -e 's#userdata/[0-9]+#userdata/<id>#g' \
    -e 's/([^0-9.])((25[0-5]|2[0-4][0-9]|1?[0-9]?[0-9])\.){3}(25[0-5]|2[0-4][0-9]|1?[0-9]?[0-9])([^0-9.]|$)/\1<ip>\5/g' \
    -e 's/([Pp]assword|[Tt]oken|[Ss]ecret)([" ]*[:= ][" ]*)[^ "]+/\1\2<hidden>/g' | cut -c1-400
}

echo "Collecting fault information..."
{
  section "Mac"
  echo "macOS $(sw_vers -productVersion), $(sysctl -n machdep.cpu.brand_string), $(( $(sysctl -n hw.memsize) / 1073741824 )) GB"
  df -h "$HOME" | awk 'NR==2{print "Free storage: " $4}'
  echo "Power: $(pmset -g batt | head -1), mode $(pmset -g | awk '$1=="powermode"||$1=="lowpowermode"{print $2; exit}')"
  echo "VM: $(defaults read es.fxgam.steamac cpus 2>/dev/null) CPUs, $(defaults read es.fxgam.steamac memMiB 2>/dev/null) MiB"
  echo "Allow DXMT setting: $(defaults read es.fxgam.steamac wmtr 2>/dev/null || echo off)"
  echo "FX version: $(defaults read '/Applications/FX Steam Launcher.app/Contents/Info' CFBundleShortVersionString 2>/dev/null || echo 'not installed')"
  pgrep -x steamac-vm >/dev/null && echo "FX: running" || echo "FX: not running (anti-cheat and game logs need FX open)"
  section "Game, anti-cheat and Steam (inside FX)"
  if [ -x "$FIX/.venv/bin/python" ]; then "$FIX/.venv/bin/python" "$FIX/scripts/collect_logs.py" 2>&1
  else echo "(the fix has not been installed yet)"; fi
  section "Fix installation";  last "$DATA/install.log" 40
  section "FX (routine messages removed)"
  if [ -s "$FXLOG" ]; then tail -n 4000 "$FXLOG" | grep -vE "virglrenderer: vkr: (shm resource|host memory import)|kk: encoder|\] memory: t=|shader-model caps" | tail -n 40; else echo "(no log)"; fi
  section "HD2 Launcher";      last "$DATA/launcher.log" 20
} > "$RAW" 2>&1

{
  echo "HD2 LAUNCHER FAULT REPORT  $(date '+%Y-%m-%d %H:%M')"
  echo "Fault codes found:"
  grep -hoE "Launcher finished with: ?.*|Setup stopped: .*|Guest command failed.*|HELLDIVERS[^|]*error.*|[Ee]rror [Cc]ode:? ?[0-9A-Fa-fx]+.*" "$RAW" | sort -u | tail -n 12 | sed 's/^/  /' | grep . || echo "  (none recognised; see the logs below)"
  cat "$RAW"
} | redact > "$OUT"

cat "$OUT"
printf '\n------------------------------------------------------------\n'
if pbcopy < "$OUT"; then echo "COPIED. Paste it with Command+V where you ask for help. Read it through before posting it publicly."
else echo "Automatic copying failed. Select the text above and press Command+C."; fi
echo "Also saved as: $OUT"
