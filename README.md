**English** · [Català](README.ca.md) · [Español](README.es.md)

<p align="center"><img src="docs/logo.png" width="128" alt="Pesca logo"></p>

<h1 align="center">Pesca</h1>

<p align="center">AFK fishing helper and earnings dashboard for Minecraft Java on Windows.<br>It keeps fishing while the game window is covered by other windows.</p>

<p align="center"><img src="docs/tauler.png" width="314" alt="Dashboard"></p>

## Features

- **Background fishing.** Reads the game window with `PrintWindow` and casts and reels with window messages, so other windows can be on top.
- **Full-submersion bite detection.** Finds the red bobber next to the crosshair and reels only once it has fully sunk, after a human-like reaction delay (about 250 ms).
- **Anti-AFK, all at random intervals:** a small camera circle every 30–60 s, an A/D step every 5–10 min and `/pesca sellall` every 7–10 min. Mouse actions wait until the keyboard and mouse have been idle for 3 s, and the cursor returns to where it was.
- **Earnings dashboard.** Follows the chat in `latest.log` and shows money per hour, per minute and per fish, total sold, fish caught and sold, and the last sale. Pause and reset buttons.
- **One button** to start and stop automatic fishing.

## Requirements

- Windows 10 or 11 and Minecraft Java Edition (tested on 26.3, CurseForge and the official launcher).
- In game: press **F3 + P** so the game does not pause when it loses focus. The window can be covered but not minimised.
- Aim so the bobber lands close and in the middle of the water. It works best in daylight.
- To run from source: Python 3.13 and `pip install -r requirements.txt`.

## Usage

Run `Pesca.exe` (from Releases) or `python diners.py`, stand in front of the water holding a fishing rod and press **▶ Activa la pesca**.

`python pesca.py prova` makes a single test cast and reports whether the bobber was found.

## Build

```powershell
./build.ps1
```

`python logo.py` regenerates `icona.ico` and `docs/logo.png`.

## Files

| File | Purpose |
|---|---|
| `diners.py` | Dashboard window, chat parser and the start/stop button |
| `pesca.py` | Capture, bobber detection, reeling and anti-AFK actions |
| `logo.py` | Draws the icon |
| `build.ps1` | Builds the single-file executable |

## Disclaimer

Automated fishing may be against the rules of some servers. Check them before using it.

---

<sub>Developed by [Vlarac](https://github.com/Vlarac03)</sub>
