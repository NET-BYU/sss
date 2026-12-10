# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

Plain static HTML/CSS/JS page served by a small Python standard-library HTTP server that lives in the same process as the demo runner (no new Python packages, no JS framework or build step). Shown full screen in Chromium on the Pi's desktop (labwc/Wayland). Everything lives in `gui/`; no existing repo files change.

## Users

- **Lab members** standing at the back of the sign, using the 7" touchscreen to pick what the sign shows, adjust it, and manage the Pi. They cannot see the sign's face from where they stand.
- **Visitors and students** passing the NET Lab who walk up and tap the screen to play something.

## Product Purpose

SSS Control is the on-sign control panel for the Seven Segment Sign (SSS): a 48x48-pixel wall of red seven-segment digits (12 Pico-driven panels) run by a Raspberry Pi 5. It lets anyone switch demos with one tap, lets lab members drive the live camera/video feed and sign settings, and makes the sign run itself (Shuffle) when nobody is touching it. Success: anyone can change what the sign shows in seconds without a terminal, and the sign is never left stuck on a dead demo.

## Positioning

It is the sign's own front panel, not a generic kiosk launcher: it runs the demos itself, mirrors exactly what the panels are showing (live segment preview), and talks in the sign's language (demos, Shuffle, segments, brightness).

## Operating Context

- 7" HDMI touchscreen (QDtech MPI7003), 1024x600, mounted on the back of the sign; used standing, at arm's length, by touch only. No hover, no physical keyboard; Raspberry Pi OS's on-screen keyboard (squeekboard) appears for text fields.
- The Pi autologins to the desktop; SSS Control opens full screen at login. People must be able to exit to the desktop and get back easily.
- Page served on localhost only; network access may be enabled later.
- Shuffle plays on boot. Games time out to Shuffle after 5 minutes without input; anything else picked stays until changed.
- Games are played with a USB gamepad plugged into the Pi; the touchscreen has no game controller.

## Capabilities and Constraints

- Demos come from whatever `demos/*/main.py` folders exist on the Pi (currently ~33), grouped as Live, Games, Animations, Tools. Hidden: `template`, `menu`, `sound_visualizer`, `camera`. `doom` shows as "needs setup" until its engine is built.
- Demo names are shown as friendly titles derived from folder names (e.g. `game_of_life` → "Game of Life", `breakout_ai` → "Breakout · AI"), with a small override table.
- Now playing: live preview of the sign (mirrors the display buffer, ~10 fps), Stop, Shuffle.
- Live feed (`demos/live`): camera or URL (YouTube, streams) plus saved favorites; picture mode (Sketch, Shapes, Color, Detail, Invert), zoom, people only, rotate, mirror, swap lit parts, freeze.
- Settings behind a PIN (default `0000`, can be switched off indefinitely): brightness (16 levels, remembered), Shuffle checklist (default: the 12 timed demos plus the camera; untimed demos get 2 minutes), idle timeout, PIN, Exit to desktop, Reboot, Shut down.
- Games report score/lives through the output queue (available, not required on screen).
- Only one program can drive the sign; the GUI service owns it.

## Brand Commitments

- Name on screen: **SSS Control**.
- Voice: friendly and a little playful, like the sign itself (lab showpiece), never cute at the expense of clarity.
- Dark only. The look echoes the sign: near-black, red/amber segment glow, seven-segment digits (user-confirmed binding constraint).

## Evidence on Hand

- Demo list and behavior: `demos/*/main.py`; kiosk rotation logic: `runners/kiosk.py`.
- Real sign output can be rendered via the display buffer (`display/display.py`, `display_buf`, 24 rows x 48 digits, one segment bitmask byte per digit).
- No logos or brand marks exist beyond the project name.

## Product Principles

1. The sign comes first: every screen shows what the sign is doing right now.
2. One tap to change what's playing; anything riskier (power, exit, settings) sits behind the PIN.
3. Never leave the sign stuck: fall back to Shuffle when idle or when something fails.
4. Built for a finger at arm's length, read in a dim lab.

## Accessibility & Inclusion

Touch-only use by the public: large targets (at least 48px, primary actions larger), high-contrast text on the dark background, no information carried by color alone, no hover-dependent controls.
