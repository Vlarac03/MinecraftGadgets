**English** · [Català](README.ca.md) · [Español](README.es.md)

<p align="center"><img src="docs/logo.png" width="128" alt="Minecraft Gadgets logo"></p>

<h1 align="center">Minecraft Gadgets</h1>

<p align="center">Small tools for Minecraft Java on Windows: an AFK fishing helper with an earnings dashboard, and an autoclicker.<br>Both live in one resizable window with tabs and a compact stats-only mode, in English, Catalan or Spanish.</p>

<p align="center"><img src="docs/tauler.png" width="260" alt="Fishing tab"> <img src="docs/clicker.png" width="260" alt="Clicker tab"> <img src="docs/ajustos.png" width="260" alt="Settings"></p>

## Fishing tab

- **Background fishing.** Reads the game window with `PrintWindow` and casts and reels with window messages, so other windows can be on top.
- **Full-submersion bite detection.** Finds the red bobber next to the crosshair and reels only once it has fully sunk, after a human-like reaction delay (about 250 ms).
- **Anti-AFK, all at random intervals:** a small camera circle every 30–60 s, an A/D step every 5–10 min and `/pesca sellall` every 7–10 min. In **⚙ Settings › Anti-AFK** (shared with the Clicker) each action can be switched on or off, its time range changed, and the 3 s idle wait disabled; the settings are remembered, and so are the Clicker's (key, mode, target, speed, limit). Mouse actions wait until the keyboard and mouse have been idle for 3 s, and the cursor returns to where it was.
- **Save the rod:** with *stop before the rod breaks* ticked, the durability bar of the rod in hand is checked before every cast and fishing stops when it turns red, or if the bar cannot be seen (it says what to fix).
- **Alerts:** in ⚙ Alerts, for each thing that happens (you get hit, a player shows up, you get moved, the tool breaks, eating fails, it stops for another reason) choose separately whether to stop, play a sound and show a desktop notification. A player is spotted by the name over their head (white or grey; names already in view when starting are ignored).
- **If you get hit:** in ⚙ Alerts. If your hearts go down, fishing or the Clicker can stop at once, turn 180° towards whoever is hitting you from behind (leaving the game in front so you can take over), play a sound and show a desktop notification; each one is switched on separately. Any damage counts (falling, fire, hunger).
- **Stop if you get moved:** in ⚙ General, pick a hotbar slot. If the view changes all at once (teleport, push), fishing or the Clicker stops at once and switches to that slot, so the rod or tool is no longer in your hand. Light changes (rain, dusk), lightning, open menus and the anti-AFK camera moves are ignored.
- **Eat automatically:** in ⚙ General, turn on *eat automatically* and pick the food slot. When the hunger bar is down to 4 drumsticks or less, fishing (between casts) or the Clicker (in a short pause) switches to that slot, eats (about 2 s with the game in front) and goes back to the rod or tool. It warns in the window if it cannot see the hunger bar or the food has run out.
- **Earnings dashboard.** Follows the chat in `latest.log` and shows money per hour, per minute and per fish, total sold, fish caught and sold, and the last sale. Pause and reset buttons.
- **One button** to start and stop automatic fishing.

## Clicker tab

- **Global activation key** (default `6`): any keyboard key or a mouse button (right, middle or side buttons), watched in any window.
- **Hold** mode (clicks while the key is held) or **Toggle** mode (press to start and stop).
- **Clicks per second** (1–100), **stop after N clicks** (0 = no limit), click counter, live clicks per second, **STOP** and **Help** buttons.
- **What to click:** left, middle or right mouse button, or a keyboard key.
- **Where to click:** *everywhere* (a real click at the cursor, any window) or *game only* (sent to the Minecraft window in the background, without touching the mouse).
- **How to click:** repeated clicks, or *held* (keeps the button or key pressed the whole time, for mining, and releases it when stopped).
- **Move the camera (anti-AFK):** optionally makes a small camera circle every 30–60 s (same range as the fishing tab), only while the game window is in front.
- **Stop when the tool is about to break:** optionally watches the durability bar of the tool in your hand (or of a fixed hotbar slot; set the game's GUI scale) and stops the Clicker when the bar turns red (about 10 % left or less). It also stops, and says what to fix, if it cannot see the tool (game minimised, a menu open, HUD hidden or wrong GUI scale).
- **Auto sell (`/shop`):** toggled directly on the Clicker tab in *held* (mining) mode. At random intervals (configurable in **⚙ Settings › Clicker**, decimals supported, default `1.5`–`2` min; timer kept across stop/start cycles), pauses mining, sells *Recursos* and *Tierra y piedra* via `/shop`, closes the menu, and resumes mining. Waits for each menu screen to actually change, verifies the menu cursor is visible before clicking the sell funnel, and adds small random pauses between clicks.
- **Vertical sweep and slow pass:** toggled on the Clicker tab in *held* (mining) mode (range, speed and interval configurable in **⚙ Settings › Clicker**). Sweeps the camera smoothly up and down while mining with Minecraft in front, pauses in other windows, returns to center on stop, and performs a slow vertical pass at the configured interval and after each `/shop` sale to break non-instamine blocks.
- **Standalone `/shop` macro:** a **Sell now (`/shop`)** button on the Clicker tab with a configurable global hotkey (defaults to numpad `/`), runnable even while not mining and cancellable by pressing the hotkey again.
- **Mining earnings dashboard (`/shop`):** in *held* mode, reads `/shop` sales from `latest.log` (grouping consecutive lines from the same sale) and displays money per hour, per sale, last sale, total sold and elapsed time, with pause and reset buttons.
- **Auto buy XP books (`/encantamientos`):** toggled directly on the Clicker tab in *clicks* mode. Reads the XP level above the hotbar and, when reaching the chosen level (**30**, **60** or **90**), opens `/encantamientos`, selects the chosen book type (*Pico, Espada, Pala, Hacha, Arco, Azada, Caña, Armadura*), buys and confirms it, verifies XP dropped, and resumes clicking.
- **Quick presets (`Mine` / `Attack`):** one-click profile buttons on the Clicker tab switch between the mining setup (*held* + `/shop` + vertical sweep) and the combat setup (*clicks* + XP books).
- **Compact mode and resizable window:** the `▲`/`▼` button in the top bar collapses the Fishing and Clicker tabs down to a clean stats card with a live active/stopped indicator on Fishing, active-protection icons (`🛡` tool, `🍖` food, `👁` alerts), a countdown to the next sale (`/pesca sellall` or `/shop`), and a compact alert line that appears only when an error or warning occurs. The window can be dragged from very small to half-screen and scales fonts, padding and text wrapping automatically (remembering separate sizes per tab and mode, and saving the compact state between sessions).
- All Clicker options are remembered between sessions.

## Log

The app records what it does (starts, stops and why, game window changes, errors) in `%APPDATA%\MinecraftGadgets\registre.log`. **Copy** and **Save** (to the desktop), in **⚙ Settings › General**, make it easy to attach to a bug report. Chat messages are not recorded.

## Updates

In **⚙ Settings › General**, **Check for updates** looks for a newer release on GitHub and, if you accept, replaces `MinecraftGadgets.exe` and restarts it. Your settings are kept.

## Requirements

- Windows 10 or 11 and Minecraft Java Edition (tested on 26.3; supports CurseForge, Prism Launcher and the official launcher logs).
- In game: press **F3 + P** so the game does not pause when it loses focus. The window can be covered but not minimised.
- Aim so the bobber lands close and in the middle of the water. It works best in daylight.
- To run from source: Python 3.13 and `pip install -r requirements.txt`.

## Usage

Run `MinecraftGadgets.exe` (from Releases), or double-click `MinecraftGadgets.bat` (requires Python 3.13; useful if Windows Smart App Control blocks the unsigned exe). Fishing: stand in front of the water holding a fishing rod and press **▶ Start fishing** or the activation key (default `6`). Clicker: open the **Clicker** tab, choose the options in **⚙ Settings › Clicker** and press the activation key. The same key drives whichever of the two tabs is open; fishing and the clicker never run at the same time.

**⚙ Settings › General** also has the language (English, Catalan or Spanish; the Windows language by default), the game's GUI scale (used by both tool protections) and *always on top*.

`python pesca.py prova` makes a single test cast and reports whether the bobber was found. `python clicker.py prova` checks the click counter, limit and speed.

## Build

```powershell
./build.ps1
```

`python logo.py` regenerates `icona.ico` and `docs/logo.png`.

## Files

| File | Purpose |
|---|---|
| `diners.py` | Main window with the tabs, dashboard, chat parser and the start/stop button |
| `clicker.py` | Clicker tab and its click loop |
| `accions.py` | XP level reader and automated `/shop` and `/encantamientos` menu actions |
| `actualitza.py` | Update check and install from the latest GitHub release |
| `textos.py` | All interface texts in Catalan, Spanish and English |
| `registre.py` | Log of what the app does, to find out why something stopped |
| `pesca.py` | Capture, bobber detection, reeling and anti-AFK actions |
| `logo.py` | Draws the icon |
| `build.ps1` | Builds the single-file executable |
| `MinecraftGadgets.bat` | Installs dependencies if needed and launches the app with Python (no console window) |

## Disclaimer

Automated fishing and autoclickers may be against the rules of some servers. Check them before using them.

---

<sub>Developed by [Vlarac](https://github.com/Vlarac03)</sub>
