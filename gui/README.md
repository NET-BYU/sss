# SSS Control

The touchscreen panel for the sign. It runs on the sign's Raspberry Pi and opens
full screen at login on the 7" touchscreen (1024x600) on the back of the sign.

One service does both jobs: it runs the demos on the sign (replacing the kiosk)
and serves the panel page. Because the demos run in the same process, the panel
can mirror exactly what the sign shows, send button presses to Live, and set the
panels' brightness.

## Install on the Pi

From the repo root, as the desktop user:

```bash
./demos/live/setup.sh   # yt-dlp and the person model for Live
./gui/install.sh
```

`install.sh` sets up:

- `sss-gui.service`: runs the sign and the panel (also reachable from the lab
  network on port 8000), starts Shuffle on boot, and restarts itself if
  something crashes. It disables `sss-kiosk`, and the two can't run at once.
- An autostart entry and an **SSS Control** desktop icon that open the panel full
  screen (`gui/launch.sh`).
- A sudo rule so the panel can reboot or shut down the Pi.

To go back to the old kiosk:

```bash
sudo systemctl disable --now sss-gui && sudo systemctl enable --now sss-kiosk
```

## Using it

- **Tap a demo** to put it on the sign. **Shuffle** plays the demos ticked in
  Settings, each for its own time, or 2 minutes for demos without one. **Stop**
  blanks the sign.
- **Live**: camera, saved links, or type a YouTube or stream link (the on-screen
  keyboard pops up). Mode, zoom, people only, swap lit, freeze, rotate and mirror
  act on whatever Live is playing.
- **Games** play with a USB gamepad plugged into the Pi. After 5 minutes with no
  input they go back to Shuffle. Anything else you pick stays until someone
  changes it.
- **Settings** (PIN `0000` by default): brightness, how long games wait, the PIN
  (including turning it off until you turn it back on), which demos Shuffle plays,
  Exit to desktop, Reset panels, Reboot and Shut down. Tap Reboot or Shut down
  twice to confirm.
- After **Exit to desktop**, use the **SSS Control** icon on the desktop to come back.

Settings are saved in `gui/settings.json`, which is not tracked by git.

## Develop

```bash
python -m gui.server -s            # pygame simulator instead of the sign
python -m gui.test_server          # self-checks
```

Then open http://127.0.0.1:8000 (add `#live` or `#settings` to the URL to open
that tab). The page is plain HTML, CSS and JS in `static/`, with no build step.
The API is in `server.py`: `GET /api/state`, `GET /api/frame` (24x48 segment
bytes), and `POST /api/play|stop|shuffle|key|settings|system|unlock`.

On the Pi the service listens on the lab network (`--host 0.0.0.0` in
`install.sh`), so any computer on it can open http://sss2.byu.edu:8000. The
network is private; anyone who can reach it can change the sign, and the PIN
only guards Settings and power. Drop `--host 0.0.0.0` from the service to make
it touchscreen-only again.

Design notes: `PRODUCT.md` (who it's for) and `DESIGN.md` (the visual system).
Fonts: Barlow (OFL) and DSEG7 (OFL), in `static/fonts`.
