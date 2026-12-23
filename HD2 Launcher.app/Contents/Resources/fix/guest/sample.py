#!/usr/bin/env python3
"""Added for HD2 Launcher: one read-only sample of Helldivers 2 inside FX. Reads /proc and FEX's own counters only."""
import os
from pathlib import Path
import struct
import sys
import time

PROC = Path(os.environ.get("PROC_DIR", "/proc"))
SHM = Path(os.environ.get("SHM_DIR", "/dev/shm"))
GAME = "helldivers2.exe"
TICK = os.sysconf("SC_CLK_TCK")
CLOCK = 24_000_000  # Apple M1 virtual counter
HEADER = struct.Struct("<BBH48sIII")
FIELDS = ("jit", "signal", "sigbus", "smc", "float", "miss", "rlock", "wlock", "jits")
ENTRY = struct.Struct("<II9Q")
TIMES = ("jit", "signal", "rlock", "wlock")


def game():
    """The process with the most threads: helpers may share the name."""
    best = (0, None)
    for path in PROC.iterdir():
        if path.name.isdigit():
            try:
                if (path / "comm").read_text().strip() == GAME:
                    best = max(best, (len(os.listdir(path / "task")), path.name))
            except OSError:
                pass
    return best[1]


def threads(pid):
    result = {}
    for task in (PROC / pid / "task").iterdir():
        try:
            name, rest = (task / "stat").read_text().split("(", 1)[1].rsplit(")", 1)
            fields = rest.split()
            result[task.name] = (name, int(fields[11]) + int(fields[12]))
        except (OSError, IndexError, ValueError):
            pass
    return result


def counters(pid):
    """Totals per thread, keyed by thread ID; None without a readable statistics file."""
    try:
        names = [line.split()[-1] for line in (PROC / pid / "status").read_text().splitlines() if line.startswith("NSpid")]
        data = (SHM / f"fex-{(names or [pid])[0]}-stats").read_bytes()
    except OSError:
        return None
    if len(data) < HEADER.size:
        return None
    version, _, size, _, offset, _, _ = HEADER.unpack_from(data)
    if version != 2 or size < ENTRY.size:
        return None
    result, seen = {}, set()
    while offset and offset not in seen and offset + ENTRY.size <= len(data):
        seen.add(offset)
        offset, tid, *values = ENTRY.unpack_from(data, offset)
        result[tid] = values
    return result


def memory():
    info = dict(line.split(":", 1) for line in (PROC / "meminfo").read_text().splitlines() if ":" in line)
    mib = {key: int(info[key].split()[0]) // 1024 for key in ("MemAvailable", "SwapTotal", "SwapFree")}
    return f"vm-avail={mib['MemAvailable']} vm-swap={mib['SwapTotal'] - mib['SwapFree']}"


def main():
    seconds = float(sys.argv[1]) if len(sys.argv) > 1 else 10
    pid = game()
    if not pid:
        time.sleep(seconds)
        print("game not running")
        return
    began, cpu, fex = time.monotonic(), threads(pid), counters(pid)
    time.sleep(seconds)
    after, fex_after = threads(pid), counters(pid)
    spent = time.monotonic() - began
    used = sorted(((ticks - cpu.get(tid, (name, 0))[1]) * 100 / TICK / spent, name) for tid, (name, ticks) in after.items())[::-1]
    line = f"cpu={sum(u for u, _ in used):.0f} top=" + ",".join(f"{name.replace(' ', '_')}:{u:.0f}" for u, name in used[:5])
    if fex is None or fex_after is None:
        line += " fex=none"
    else:
        total = dict.fromkeys(FIELDS, 0)
        for tid, values in fex_after.items():
            # A thread that began during the sample has no earlier values; a reused ID can go backwards.
            for key, new, old in zip(FIELDS, values, fex.get(tid, (0,) * len(FIELDS))):
                total[key] += max(0, new - old)
        for key in FIELDS:
            line += f" {key}={total[key] * 1000 / CLOCK / spent:.0f}ms" if key in TIMES else f" {key}={total[key] / spent:.0f}"
    print(line, memory())


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError) as exc:
        print(f"sample failed: {exc}")
