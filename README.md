# HD2 Launcher: Helldivers 2 (Steam) on Apple silicon Macs

A small Mac app that guides you through running the Windows version of Helldivers 2 with
[FX Steam Launcher](https://github.com/fxgl/steamac), Proton Experimental, a patched FEX, and DXMT (Direct3D 11 on Metal).
Easy Anti-Cheat is not bypassed or modified: the patched FEX lets the normal anti-cheat start.

**This is unofficial.** It is not affiliated with or approved by Arrowhead, Sony, Valve, Epic or Apple.
A game or anti-cheat update can break it at any time, and there may be a risk to your account. Use it at your own risk.

## What has been confirmed

Confirmed on **one Mac only**: 16-inch MacBook Pro, M1 Max, 32 GB, macOS 27.4, FX 1.11.1, December 2026.

- Easy Anti-Cheat loads, the full training was completed, and an online mission worked.
- Frame rates read by eye, 1080p, Anti-aliasing off:

| Graphics path | Where | FPS |
|---|---|---|
| DirectX 12 over Vulkan | Ship, 900p and 1080p | 18–25 |
| **DirectX 11 over DXMT** | Ship | about 50 |
| **DirectX 11 over DXMT**, High | Training and online mission | about 40–45, lows of 24–25 |

Later recordings at 1080p Low with DXMT averaged about 60 fps on the ship and **30–40 fps in missions**, including Super Helldive and a full squad of four.

On that Mac, graphics quality and resolution made little difference after switching to DXMT, which suggests a processor limit.
FEX `eac-2611.8` was not noticeably faster than `eac-2610.5`. Other Macs are untested.

**[FINDINGS.md](FINDINGS.md) has the full results**: mission recordings, what limits the frame rate, and why Apple's GPTK turned out slower
than DXMT here.

## Requirements

- An Apple silicon Mac with macOS 15.5 or later, and about 150 GB of free storage
- [FX Steam Launcher 1.11.1](https://github.com/fxgl/steamac/releases/tag/v1.11.1)
- Helldivers 2 on your own Steam account
- Apple's Command Line Tools (the app asks macOS to install them)

## Setup

1. Select **Code > Download ZIP** on this page, open the ZIP, and move **HD2 Launcher** to Applications.
2. Open it. The app is not signed or notarised, so macOS blocks it at first. If you trust it, go to
   **System Settings > Privacy & Security** and select **Open Anyway**.
3. Follow the five steps in the app. They install FX, create its SteamOS disk, configure FX, and build and install the patched FEX.
   Sign in to Steam yourself, inside FX. The FEX build takes a while.
4. Turn on the faster graphics path. Read the warning below first.
   - In FX, open **Settings > Advanced**, turn on **Allow DXMT**, then select **Restart VM**.
   - In HD2 Launcher, select **More... > Faster graphics (DXMT)** and wait for **SUCCESS**.
5. Start Helldivers 2 from Steam inside FX. Leave Steam's Launch Options empty and set **Anti-aliasing** to **Off**
   (it causes a grid pattern with DXMT).

> **If the game starts at about 15 fps:** quit **only Helldivers 2**, leave **FX Steam Launcher open**, and start the game again from Steam.
> On the test Mac the ship normally runs at about 60 fps, so check it before you drop in. **More... > Check the ship** does this for you.

> **Security warning for Allow DXMT:** while it is on, programs inside SteamOS can run code on your Mac with your user's rights.
> Use FX only for software you trust. Without DXMT the game still runs, but more slowly.

## Optional tools and experiments

These are under **More...** and are off until you choose them.

| Menu item | What it does | Status |
|---|---|---|
| **Record a mission** | Records what limits the frame rate until you press Control+C, then copies it. Nothing is sent anywhere | Works on the test Mac |
| **Check the ship** | Checks on your ship whether this launch looks healthy, then says "Ready to drop" or "Restart the game" | New. An estimate from one Mac's recordings; matched them when replayed |
| **Fight smoothing ON** | Keeps one of FEX's lookup tables at full size, for this game only | **Experimental.** Fewer stutters in our three test missions, not proven |
| **GPTK graphics** | Draws the game with Apple's D3DMetal instead of DXMT | **Experimental, not recommended.** Reached the ship at about 35 fps, against 54–58 with DXMT. Missions are untested |

- **Account risk:** neither experiment has been tested with Easy Anti-Cheat beyond our own play.
- **To go back:** choose **Fight smoothing OFF** or **Faster graphics (DXMT)**.
- **GPTK needs** Rosetta, your own `D3DMetal.framework` from Apple's Game Porting Toolkit, and **Allow GPTK** in FX. While that is on, programs
  inside SteamOS can send graphics commands to a process running as your Mac user. [How to turn it on](FINDINGS.md#turning-gptk-on-in-fx).

**Updating from an earlier version:** replace the app, open it, and select **Prepare**. Your graphics choice is kept.

## If something goes wrong

| Problem | What to do |
|---|---|
| Error 210, or the game stops starting after a Steam update | **More... > Repair after a Steam update** |
| The game starts at about 15 fps | Quit only the game, not FX, and start it again. Restart FX only if that does not help |
| Crashes when dropping in or during missions, on a very wide monitor | Set the monitor to 2560 x 1440 in macOS. This seemed to stop them on the test Mac |
| DXMT freezes or crashes | **More... > Standard graphics (DirectX 12)**, then turn Allow DXMT off |
| The newer FEX causes problems | **More... > Earlier translation (first FEX)** |
| Crash when changing the resolution in the game | Stay at 1080p; 1440p was not made to work on the test Mac |
| The mouse leaves the window, or disappears in menus | Control+Command+G captures it; Control+Option releases it |
| You want to remove the changes | **More... > Undo the fix** |

**More... > Report a Problem** prints a fault report and copies it to the clipboard. Nothing is sent anywhere. It hides user names,
e-mail and IP addresses, Steam IDs and passwords where it recognises them, so please still read it before posting it.

## How it works

- `HD2 Launcher.app/Contents/MacOS/launcher` is the app: a readable shell script.
- `HD2 Launcher.app/Contents/Resources/fix/` is a modified copy of stmSi's fix. It builds FEX from source inside FX's Linux VM and
  checks the source against a fixed hash. [The changes are listed here](<HD2 Launcher.app/Contents/Resources/fix/CHANGES-HD2-LAUNCHER.md>).
- `guest/hd2_graphics.py` uses FX's own builder and DXMT files to combine DXMT with Proton Experimental.

The app and its changes were written with the help of an AI assistant and tested on the Mac described above.

## Credits

- [stmSi/helldivers2-mac-eac-fix](https://github.com/stmSi/helldivers2-mac-eac-fix): the original fix this is based on (Apache-2.0)
- [StonkGuy/FEX](https://github.com/StonkGuy/FEX): the FEX patches that let Easy Anti-Cheat start (MIT)
- [fxgl/steamac](https://github.com/fxgl/steamac): FX Steam Launcher
- [LSJOP/helldivers2-fx-launcher](https://github.com/LSJOP/helldivers2-fx-launcher): measurements that identified DXMT as the faster path
- [Neptune](https://github.com/osy/virtio-win-mesa), by Turing Software (UTM): the graphics client behind FX's GPTK option (MIT)
- [FEX-Emu](https://github.com/FEX-Emu/FEX), [DXMT](https://github.com/3Shain/dxmt) and [Proton](https://github.com/ValveSoftware/Proton)

Licensed under [Apache-2.0](LICENSE). FX, Proton, DXMT, FEX, Apple's D3DMetal and the game are not included and keep their own licences.
The app includes builds of Neptune, the GPTK client that FX uses, under the
[MIT licence](<HD2 Launcher.app/Contents/Resources/fix/licenses/Neptune-MIT.txt>).
