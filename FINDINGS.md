# Findings: Helldivers 2 on an M1 Max

What we tried, what we measured and what did not work, so that others do not have to repeat it.

**Read this first**

- Everything here comes from **one Mac**: 16-inch MacBook Pro, M1 Max, 32 GB, macOS 27.4 beta, FX Steam Launcher 1.11.1,
  8 virtual processors, 12 GB for the VM, fans at maximum, December 2026.
- Missions were normal play, not a repeatable benchmark. Treat small differences as noise.
- "By eye" means read from an on-screen counter. Other figures come from FX's own frame log and FEX's performance counters.
- Nothing here bypasses Easy Anti-Cheat. Changing the translator, or using GPTK, may still carry a risk to your account.

## Summary

| Question | Answer on this Mac |
|---|---|
| Can it be played online? | Yes, including a full Super Helldive |
| Best graphics path | **DXMT** (Direct3D 11 on Metal) |
| Is Apple's GPTK faster? | **No.** It started the game and reached the ship, but at about 35–36 fps against 54–58 |
| What limits heavy fights? | Usually the game's **main thread**, not the graphics chip |
| Most useful tweak | A fixed-size FEX lookup table (`FEX_DYNAMICL1CACHE=0`): probably fewer stutters |
| Game starts at about 15 fps? | **Quit only the game, leave FX open, and start it again** |
| Do other players slow it down? | Not in our four-player test |
| Still unexplained | What puts a launch into the slow, 10–15 fps state |

## Graphics paths

1080p, Native render scale and Low settings unless stated.

| Path | Where | Fps |
|---|---|---|
| Direct3D 12 over Vulkan | Ship, 900p and 1080p (settings varied) | 18–25, by eye |
| **Direct3D 11 over DXMT** | Ship | 54–58 |
| Direct3D 11 over GPTK (D3DMetal 4.0 beta 4) | Ship | 35–36, by eye |

- With DXMT, lowering resolution or quality helped little, which points to the processor.
- Set **Anti-aliasing to Off** with DXMT. Otherwise a grid pattern appears.
- Changing the game to 1440p crashed it repeatedly. We stayed at 1080p.
- FEX `eac-2611.8` was not noticeably faster than `eac-2610.5`.

## Missions with DXMT

"Smoothing" is `FEX_DYNAMICL1CACHE=0`, explained below. Stutters are frames longer than 50 ms.

| Mission | Smoothing | Average fps | 1% low | Stutters |
|---|---|---|---|---|
| Easy, first | On | about 50 | 28.5 | 16 |
| Easy, second | Off | 39 | 18.5 | 553 |
| Easy, third | On | 45 | 23 | 169, of which 138 in one minute |
| Super Helldive, after 80 minutes or more in FX | On | 20 | 11 | not compared |
| Super Helldive, full mission after restarting FX | On | about 36 (26–45) | 20 | not compared |

Later missions, all with smoothing on:

| Mission | Average fps | Slowest 30 s | Typical stutters per 30 s |
|---|---|---|---|
| Super Helldive Eradicate, solo | 32 | 21 | 88 |
| Joined by three players through an SOS beacon, once under way | 30 | 27 | 96 |
| About 33 minutes | 37 | 24 | 1 |
| About 15 minutes | 40 | 32 | 1 |
| About 23 minutes | 35 | 25 | 7 |

In the last two, the VM used about 66% of its eight processors and the graphics chip was at 65–71%.

During the full Super Helldive the graphics chip was at about 58% and the VM used about 550% of 800%. The game's main thread was at about
79% on average, and 84–90% at its busiest. The chip was waiting for that one thread, so lower graphics settings cannot fix it.

## Smoothing: `FEX_DYNAMICL1CACHE=0`

FEX normally grows and shrinks a table that it uses to find translated code. FEX's own description of the option says the dynamic size saves
memory and "can potentially introduce more stutters". Setting the variable to `0` for the game keeps the table at full size.

- Both easy missions with it on had far fewer stutters than the one with it off.
- That is only three missions, and they were not identical. We think it helps, but have not proven it.
- It is untested with Easy Anti-Cheat beyond our own play. We saw no kick or ban that we could link to it.
- In HD2 Launcher it is **More... > Fight smoothing ON (experimental)**. It is off at first.

## GPTK (Apple's D3DMetal)

FX 1.11 has an experimental GPTK option. Direct3D calls leave the VM through a client called Neptune and are drawn on the Mac by Apple's
D3DMetal, in an Intel program running under Rosetta. FX supports it with Proton 11.0 (ARM64) only, which is reported to fail with this game's
anti-cheat. We made it work with **Proton Experimental (x86-64)**, which the anti-cheat fix needs.

HD2 Launcher does the steps below with **More... > GPTK graphics (experimental)**. It uses the version with shorter waits.

### What it took

1. **Build the missing part.** FX ships Neptune's Linux half, `nptunix.so`, for ARM64 only.
   [`build-nptunix.sh`](<HD2 Launcher.app/Contents/Resources/fix/guest/nptunix/build-nptunix.sh>) builds it for x86-64.
2. **Make a separate Steam compatibility tool** of links to Proton Experimental, replacing only:
   - `files/lib/wine/dxvk/x86_64-windows/`: `d3d11.dll` and `dxgi.dll` from FX's `neptune-payload`
   - `files/lib/wine/vkd3d-proton/x86_64-windows/`: `d3d12.dll`
   - `files/lib/wine/x86_64-windows/nptunix.dll` and `files/lib/wine/x86_64-unix/nptunix.so`
3. **Start it with** `WINEDLLOVERRIDES="d3d11,dxgi,d3d12=n;d3d10core=;nptunix=b"`, with `nptunix.dll` also copied to the prefix's `system32`.
4. **Start the game with** `--use-d3d11`. We did not try Direct3D 12 on GPTK.

### Turning GPTK on in FX

FX 1.11.1's window would not let us select `D3DMetal.framework`, probably because macOS treats a framework as a folder. With FX closed,
this sets the same option:

```
defaults write es.fxgam.steamac gptkFramework -string "$HOME/GPTK/D3DMetal.framework"
defaults write es.fxgam.steamac gptk -bool true
```

You need Rosetta and your own copy of the framework from Apple's Game Porting Toolkit. FX warns that SteamOS can then send graphics commands
to a process running as your Mac user, so turn it off again after testing.

### Result

The game started, Easy Anti-Cheat loaded and the ship was playable. We did **not** try a mission.

| Steady on the ship | GPTK | DXMT |
|---|---|---|
| Fps | 35–36, by eye | 54–58 |
| Graphics chip | about 63% | 61–84% |
| VM processor use (of 800%) | about 335% | 520–560% |

- The game showed the graphics device as "AMD Compatibility Mode". That is normal for D3DMetal.
- Nothing was at its limit: the busiest thread of FX's program on the Mac was at about 46%. Both sides were mostly waiting for each other.
- **Shorter waits did not clearly help.** Neptune never sleeps for less than 1 ms while waiting for a reply.
  [`hd2-launcher.patch`](<HD2 Launcher.app/Contents/Resources/fix/guest/nptunix/hd2-launcher.patch>) allows waits from 0.16 ms, and writes Neptune's timing
  report to the file named in `NPT_LOG_FILE`. Graphics chip and processor use stayed about the same. We did not record the fps for that run.
- **What it waited for:** mostly `IDXGIAdapter3::QueryVideoMemoryInfo`, about 8 ms per call and roughly one call every three frames. The command
  buffer to the Mac also often filled up.
- **Rough best case:** if every measured wait vanished, we estimate about 51 fps, still below DXMT. This is an estimate, not a measurement.

Caching the `QueryVideoMemoryInfo` answer is the obvious next experiment. We stopped because it seemed unlikely to beat DXMT.

## Slowdowns

| What we saw | What we know |
|---|---|
| **Game launched at about 15 fps** | We quit only the game, left FX running and started it again. The next launch was healthy, and a 33-minute mission averaged 37 fps. Recorded once |
| About 29 fps alone, then 11–17 fps after one player joined | That launch already looked unhealthy on the ship. A later mission with four players averaged 30 fps |
| Ship stuck at 13 fps, VM processor use about 650% | Cleared by a restart. Cause unknown |
| Super Helldive at 20 fps after a long FX session | About 36 fps in the next mission after restarting FX |
| **10 fps in a mission, main thread at 98%** | Happened less than 20 minutes after an FX restart, so long uptime is not the only cause. About 15 fps was still reported after another restart. **Unsolved** |

**What we would do:** wait about two minutes on the ship and check the frame rate. If it is slow, quit only Helldivers 2 and start it again.
Restart FX only if that does not help.

### FEX's float counter as a warning sign

This counter (`float` in the recorder) shows how often per second FEX calculates an old 80-bit Intel number format in software.

| On the ship, smoothing on | `float` per second |
|---|---|
| Before good missions | about 3,000–55,000 |
| Launches that ran at about 11–17 fps | about 110,000–250,000 |

- **It works only on the ship.** During fights it can pass 200,000 while the game still runs at 30–40 fps.
- **It looks like a symptom, not the cause.** In a healthy session the work was spread over many threads. FEX's signal handling, which rises and falls
  with it, took about 0.8% of the main thread's time. We have not yet recorded the threads during a slow launch.
- We did not try FEX's reduced x87 precision, which would lower the count. It is known to break some games and is untested with this anti-cheat.
- **More... > Check the ship** reads this counter for you. Its limits come from this one Mac.

## Crashes and monitor size

The game closed by itself twice on one evening, once while dropping in and once in a mission. A report made just after showed the monitor at **5120 x 1440**. After
setting it to **2560 x 1440** in macOS, we saw no crash in the missions recorded since. This is a likely cause, not a proven one.

## Other notes

- **Error 210** is what we got with Valve's standard FEX. The patched FEX fixed it. A Steam update could replace the patched files, so if the
  error returns, use **More... > Repair after a Steam update**.
- **One anti-cheat removal:** Easy Anti-Cheat removed us from the game once, before the smoothing and GPTK experiments. The next attempt worked. We do
  not know the cause.
- **A VPN app** was using about one full processor core during one slow session. We also saw an anti-cheat network error on the same evening. We did not
  prove that the VPN caused either, but suggest closing VPN apps while playing.
- **A native GPTK app without the VM** is not a way around this: Easy Anti-Cheat for this game does not start there, according to
  other projects. We did not test it.

## Ideas we did not try

- Caching `QueryVideoMemoryInfo` in Neptune
- Direct3D 12 through GPTK
- Checking for heat throttling during the 10–15 fps drops (`pmset -g therm`)
- Recording which threads are busy during a slow launch
- Any Mac other than this M1 Max

Corrections and results from other Macs are welcome: please open an issue.

*The tests were run by the repository owner. The code, analysis and this page were written with the help of an AI assistant.*
