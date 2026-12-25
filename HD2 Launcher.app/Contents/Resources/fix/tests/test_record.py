import contextlib
import io
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "guest"), str(ROOT / "scripts")]
import record  # noqa: E402
import sample  # noqa: E402

ENTRY_SIZE = 128   # FEX eac-2611.8: 2 x uint32 + 15 x uint64


def stats(entries, version=2):
    data = struct.pack("<BBH48sIII", version, 1, ENTRY_SIZE, b"", 64 if entries else 0, 4096, 0)
    for i, (tid, values) in enumerate(entries):
        following = 64 + (i + 1) * ENTRY_SIZE if i + 1 < len(entries) else 0
        data += struct.pack("<II9Q", following, tid, *values).ljust(ENTRY_SIZE, b"\0")
    return data


class GptkTests(unittest.TestCase):
    def dump(self, who, n):
        head = f"{who} neptune: NPT-PROF-"
        return [f"{head}GUEST-RING reason=periodic ring_id=1 submits=5",
                f"{head}GUEST reason=periodic submits={n * 1000} async=1 sync={n * 10} full_waits=0 reply_waits={n * 100} submit_ns={n * 10**7} reply_ns={n * 5 * 10**8}",
                f"{head}THREAD reason=periodic tid=7 submits=9 submit_ns=1 sync={n * 20} reply_ns={n * 4 * 10**8}",
                f"{head}GUEST-METHOD cmd=0xff002b0e com.iface43.m14 count={n * 30} submit_ns=1 reply_ns={n * 3 * 10**8} bytes=1"]

    def test_waits_are_rates_of_the_busiest_client(self):
        text = "\n".join(line for n in range(1, 5) for line in self.dump("8:0x1", n) + self.dump("9:0x2", 0))
        lines = record.waits(text)
        self.assertIn("8:0x1 over 20 s, per second: commands=100 replies=10 waited=50ms", lines[0])
        self.assertIn("thread 7 n=2 40ms", lines[1])
        self.assertIn("com.iface43.m14 n=3 30ms", lines[2])

    def test_no_report(self):
        self.assertEqual(record.waits(""), [])
        self.assertEqual(record.waits("\n".join(self.dump("8:0x1", 1))), [])

    def test_worker_reads_every_thread(self):
        table = "USER PID TT %CPU STAT PRI STIME UTIME COMMAND\nuser 11 ?? 6.8 S 31T 0:01.23 0:04.56 /x/virgl_render_server\n     11      45.9 R 31T 0:01.23 0:04.56\n"
        with mock.patch.object(record, "output", lambda *command: "11\n" if command[0] == "pgrep" else table):
            self.assertEqual(record.worker(), " mac-gptk=53/46")


class SampleTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        for pid, count in (("10", 1), ("20", 2)):
            for tid in range(int(pid), int(pid) + count):
                (self.root / pid / "task" / str(tid)).mkdir(parents=True)
                self.cpu(pid, tid, 0)
                (self.root / pid / "task" / str(tid) / "comm").write_text("a b\n")
                (self.root / pid / "task" / str(tid) / "status").write_text(f"Name:\tx\nNSpid:\t{tid}\t{tid + 100}\n")
            (self.root / pid / "comm").write_text("helldivers2.exe\n")
            (self.root / pid / "status").write_text(f"Name:\tx\nNSpid:\t{pid}\t7\n")
        (self.root / "meminfo").write_text("MemAvailable: 2097152 kB\nSwapTotal: 4096 kB\nSwapFree: 2048 kB\n")
        for name in ("PROC", "SHM"):
            patch = mock.patch.object(sample, name, self.root)
            patch.start()
            self.addCleanup(patch.stop)

    def cpu(self, pid, tid, ticks):
        (self.root / pid / "task" / str(tid) / "stat").write_text(f"{tid} (a (b) c) R " + "0 " * 10 + f"{ticks} 0 0 0")

    def run_sample(self, change=lambda: None):
        out = io.StringIO()
        with mock.patch.object(sample.time, "sleep", lambda _: change()), contextlib.redirect_stdout(out), \
                mock.patch.object(sample.time, "monotonic", side_effect=[0, 10]), mock.patch.object(sys, "argv", ["x", "10"]):
            sample.main()
        return out.getvalue()

    def test_rates_from_two_samples(self):
        path = self.root / "fex-7-stats"
        path.write_bytes(stats([(20, (0,) * 9), (21, (5,) * 9)]))

        def change():
            self.cpu("20", 21, 10 * sample.TICK)
            path.write_bytes(stats([(20, (sample.CLOCK, 0, 100, 50, 0, 1000, 0, 0, 30)), (21, (5,) * 9), (22, (0,) * 8 + (10,))]))
        line = self.run_sample(change)
        for part in ("cpu=100 ", "top=a_(b)_c:100", "jit=100ms", "sigbus=10 ", "smc=5 ", "miss=100 ", "jits=4 ", "vm-avail=2048", "vm-swap=2"):
            self.assertIn(part, line)

    def test_counters_by_thread(self):
        path = self.root / "fex-7-stats"
        path.write_bytes(stats([(120, (0,) * 9), (121, (0,) * 9)]))
        after = stats([(120, (0, sample.CLOCK, 0, 0, 5000, 0, 0, 0, 0)), (121, (0, 0, 0, 0, 200, 0, 0, 0, 0)), (999, (0, 0, 0, 0, 10, 0, 0, 0, 0))])
        line = self.run_sample(lambda: path.write_bytes(after))
        self.assertIn("float-by=main:500,a_b:20,ended:1 signal-by=main:100 ", line)

    def test_missing_or_unknown_statistics(self):
        self.assertIn("fex=none", self.run_sample())
        for data in (b"", stats([], 3), stats([(1, (0,) * 9)])[:80]):
            (self.root / "fex-7-stats").write_bytes(data)
            self.run_sample()

    def test_game_not_running(self):
        for pid in ("10", "20"):
            (self.root / pid / "comm").write_text("steam\n")
        self.assertIn("game not running", self.run_sample())


class RecordTests(unittest.TestCase):
    def test_line_from_mac_and_guest(self):
        runs = {"vm_stat": iter(["Compressions: 0.\nDecompressions: 0.\n",
                                 "Compressions: 150.\nDecompressions: 300.\nPages occupied by compressor: 64000.\n"]),
                "ioreg": iter(['"PerformanceStatistics" = {"Tiler Utilization %"=1,"Device Utilization %"=88}'])}
        guest = mock.Mock(run=mock.Mock(return_value=(0, "cpu=400\n")))
        with tempfile.TemporaryDirectory() as temp:
            log = Path(temp) / "log"
            log.write_text("game frames: 30 s 9.0 FPS avg, p50 9.0, 1% low 9.0, hitches>50ms 9\n")
            start = log.stat().st_size
            with mock.patch.object(record, "LOG", log), mock.patch.object(record, "output", lambda *c: next(runs[c[0]]) if c[0] in runs else ""), \
                    mock.patch.object(record.time, "monotonic", return_value=15):
                with log.open("a") as f:
                    f.write("game frames: 30 s 13.3 FPS avg, p50 13.5, 1% low 10.0, hitches>50ms 400, long>150ms 0\n")
                line = record.tick(guest, 0, start)
        self.assertIn("gpu=88 unpack=20 pack=10 packedMB=1000 | cpu=400 | fps=13.3 mid=13.5 low=10.0 hitches=400", line)


if __name__ == "__main__":
    unittest.main()
