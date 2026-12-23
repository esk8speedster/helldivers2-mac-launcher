#!/usr/bin/env python3
"""Added for HD2 Launcher: records what limits Helldivers 2, a line every 15 seconds. Read-only; nothing is sent anywhere."""
from pathlib import Path
import re
import subprocess
import time

import paramiko

from fx_guest import Guest, ROOT

DATA = Path.home() / "Library/HD2Launcher"
OUT = DATA / "mission-record.txt"
LOG = Path.home() / "Library/Logs/es.fxgam.steamac/steamac-vm.log"
REMOTE = "/tmp/hd2-sample.py"
FACTS = r'''T="$HOME/.local/share/Steam/steamapps/common/FEX-Emu"
[ -f "$T/.hd2-fx-smooth" ] && echo "Fight smoothing: on" || echo "Fight smoothing: off"
{ dmesg 2>/dev/null; journalctl -kb --no-pager -o cat 2>/dev/null; } | grep -iE 'TSO|arch_timer.*running' | sort -u | tail -n 4
echo "vCPUs $(nproc), VM memory $(free -m | awk 'NR==2{print $2}') MiB"'''


def output(*command):
    try:
        return subprocess.run(command, capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.TimeoutExpired):
        return ""


def number(pattern, text):
    match = re.search(pattern, text, re.M)
    return int(match.group(1)) if match else 0


def pages():
    text = output("vm_stat")
    return {"unpack": number(r"^Decompressions:\s+(\d+)", text), "pack": number(r"^Compressions:\s+(\d+)", text),
            "packed": number(r"occupied by compressor:\s+(\d+)", text) * 16 // 1024}


def log_size():
    return LOG.stat().st_size if LOG.exists() else 0


def frames(start):
    """FX's frame-rate lines written since byte `start`; FX writes one about every 30 seconds."""
    if not LOG.exists():
        return ""
    with LOG.open("rb") as log:
        log.seek(start if start <= log_size() else 0)
        text = log.read().decode(errors="replace")
    found = re.findall(r"game frames: \d+ s ([\d.]+) FPS avg, p50 ([\d.]+), 1% low ([\d.]+), hitches>50ms (\d+)", text)
    return " | fps={} mid={} low={} hitches={}".format(*found[-1]) if found else ""


def worker():
    """GPTK only: total and busiest-thread processor use of FX's Mac program that runs Apple's graphics layer."""
    found = []
    for pid in output("pgrep", "-f", "virgl_render_server").split():
        rows = [re.search(r"\s(\d+\.\d)\s", row) for row in output("ps", "-M", "-p", pid).splitlines()[1:]]
        loads = [float(row.group(1)) for row in rows if row]
        if loads:
            found.append((sum(loads), max(loads)))
    return " mac-gptk={:.0f}/{:.0f}".format(*max(found)) if found else ""


def guest_log(guest, command):
    return guest.run(["sh", "-c", f'L=$(ls -t "$HOME"/.local/share/Steam/steamapps/compatdata/553850/pfx/drive_c/hd2-gptk.log '
                      f'2>/dev/null | head -n 1); [ -n "$L" ] && {command} || true'], capture=True, check=False)[1]


def waits(text):
    """What the game waited for, from the GPTK client's running totals: the difference between its first and last report."""
    reports = {}
    for line in text.splitlines():
        match = re.match(r"(\S+) neptune: NPT-PROF-(GUEST|THREAD|GUEST-METHOD) (.*)", line)
        if not match:
            continue
        who, kind, rest = match.groups()
        values = dict(re.findall(r"(\w+)=(\w+)", rest))
        dumps = reports.setdefault(who, [])
        if kind == "GUEST":
            dumps.append({"total": values})
        elif dumps:
            key = "thread " + values["tid"] if kind == "THREAD" else rest.split()[1]
            dumps[-1][key] = {"count": values.get("count", values.get("sync")), "reply_ns": values["reply_ns"]}
    result = []
    for who, dumps in reports.items():
        # The last report may be cut off by the end of the recording.
        first, last, seconds = dumps[0], dumps[-2] if len(dumps) > 2 else dumps[-1], 10 * max(1, len(dumps) - (2 if len(dumps) > 2 else 1))
        if len(dumps) < 2:
            continue

        def rate(name, key):
            return (int(last[name][key]) - int(first[name][key])) / seconds
        lines = [f"GPTK waits {who} over {seconds} s, per second: commands={rate('total', 'submits'):.0f} "
                 f"replies={rate('total', 'reply_waits'):.0f} waited={rate('total', 'reply_ns') / 1e6:.0f}ms "
                 f"full={rate('total', 'full_waits'):.0f} sending={rate('total', 'submit_ns') / 1e6:.0f}ms"]
        shared = [name for name in last if name != "total" and name in first]
        for start, most in (("thread ", 4), ("", 14)):
            names = [name for name in shared if name.startswith("thread ") == bool(start)]
            names = sorted(names, key=lambda name: (rate(name, "reply_ns"), rate(name, "count")), reverse=True)[:most]
            lines.append("  " + "; ".join(f"{name} n={rate(name, 'count'):.0f} {rate(name, 'reply_ns') / 1e6:.0f}ms" for name in names))
        result.append((rate("total", "submits"), lines))
    return [line for _, lines in sorted(result, reverse=True)[:3] for line in lines]


def tick(guest, began, start):
    before = pages()
    status, line = guest.run(["python3", REMOTE, "12"], capture=True, check=False)
    after, spent = pages(), max(1, time.monotonic() - began)
    gpu = number(r'"Device Utilization %"=(\d+)', output("ioreg", "-r", "-d", "1", "-w", "0", "-c", "IOAccelerator"))
    return (f"{time.strftime('%T')} gpu={gpu} unpack={(after['unpack'] - before['unpack']) / spent:.0f} "
            f"pack={(after['pack'] - before['pack']) / spent:.0f} packedMB={after['packed']} | "
            f"{line.strip() if not status else 'no sample'}{worker()}{frames(start)}")


def main():
    DATA.mkdir(parents=True, exist_ok=True)
    print("Recording. Play a mission, then return here and press Control+C once.\n", flush=True)
    lines = [f"HD2 MISSION RECORD {time.strftime('%F %T')}"]
    try:
        with Guest() as guest:
            guest.upload(ROOT / "guest/sample.py", REMOTE)
            lines += guest.run(["sh", "-c", FACTS], capture=True, check=False)[1].strip().splitlines()
            print("\n".join(lines), flush=True)
            position = log_size()
            skip = guest_log(guest, 'wc -l < "$L"').strip() or "0"
            try:
                while True:
                    began, start = time.monotonic(), position
                    position = log_size()
                    lines.append(tick(guest, began, start))
                    print(lines[-1], flush=True)
                    OUT.write_text("\n".join(lines) + "\n")
                    time.sleep(max(0, 15 - (time.monotonic() - began)))
            except KeyboardInterrupt:
                print("\nFinishing...", flush=True)
            report = waits(guest_log(guest, f'tail -n +{int(skip) + 1} "$L" | grep -aE "NPT-PROF-(GUEST|THREAD|GUEST-METHOD) "'))
            print("\n".join(report))
            lines += report
    except KeyboardInterrupt:
        pass
    except (OSError, RuntimeError, paramiko.SSHException, EOFError) as exc:
        lines.append(f"Recording stopped: {exc}")
        print(lines[-1])
    OUT.write_text("\n".join(lines) + "\n")
    copied = subprocess.run(["pbcopy"], input="\n".join(lines).encode()).returncode == 0
    print("\nCOPIED. Paste it with Command+V where you ask for help." if copied else f"\nSaved as {OUT}")


if __name__ == "__main__":
    main()
