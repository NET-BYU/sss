import json
import math
import threading
import time
import urllib.request

import cv2
import numpy as np
from loguru import logger

from demos.live.render import canvas_size, canvas_to_segments, draw

# BYU campus, rounded to about a kilometer; the radar is centered here
HOME = (40.25, -111.65)
RANGE_NM = 20  # Top-to-bottom radius of the radar, nautical miles
# Free ADS-B feed (adsb.lol, ODbL): every plane within a radius of a point
FEED = "https://api.adsb.lol/v2/lat/{lat}/lon/{lon}/dist/{dist}"
POLL_SECONDS = 5
TRAIL_SECONDS = 90  # How long a plane's trail lasts
LABEL_SECONDS = 4  # How long the bottom line stays on one plane
RADAR_ROWS = 44  # Pixel rows for the radar; the last digit row is the label


class Feed:
    """Polls the ADS-B feed on a background thread and keeps the latest planes"""

    def __init__(self):
        self.planes = {}  # hex -> plane dict, positions as of `fetched`
        self.fetched = 0.0
        self.ok = None  # None until the first answer
        self._stop = threading.Event()
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self):
        url = FEED.format(lat=HOME[0], lon=HOME[1], dist=int(RANGE_NM * 2))
        while not self._stop.is_set():
            try:
                request = urllib.request.Request(
                    url, headers={"User-Agent": "sss-sign-demo"}
                )
                with urllib.request.urlopen(request, timeout=8) as reply:
                    aircraft = json.load(reply).get("ac", [])
                # Parked planes don't move and crowd the airport; leave them off
                self.planes = {
                    a["hex"]: a
                    for a in aircraft
                    if "lat" in a and "lon" in a and a.get("alt_baro") != "ground"
                }
                self.fetched = time.time()
                self.ok = True
            except Exception as err:  # Network trouble: keep the last picture
                logger.warning(f"Plane feed: {err}")
                self.ok = False
            self._stop.wait(POLL_SECONDS)

    def close(self):
        self._stop.set()


def to_nm(lat, lon):
    """Position relative to HOME in nautical miles (east, north); flat is fine at 40 nm"""
    return (lon - HOME[1]) * 60 * math.cos(math.radians(HOME[0])), (lat - HOME[0]) * 60


class Planes:
    """
    Live radar of the planes over campus: every plane is a bright dot with a
    fading trail, moving smoothly between feed updates. The bottom line names
    the nearest planes in turn, and the one being named blinks.
    """

    demo_time = 60

    def __init__(self, input_queue, output_queue, screen):
        """
        Constructor

        Args:
            input_queue (Queue): Queue for user input
            output_queue (Queue): Queue for game output
            screen (Screen): Screen object
        """
        self.frame_rate = 20
        self.input_queue = input_queue
        self.output_queue = output_queue
        self.screen = screen
        self.size = canvas_size(screen.width, screen.height)
        self.feed = None
        self.trails = {}  # hex -> list of (time, x, y) on the canvas
        self.label_index = 0
        self.label_since = 0.0
        self.label = None

    def run(self):
        """Main loop for the demo"""
        self.feed = Feed()
        shown = np.full((self.screen.height, self.screen.width), 0xFF, np.uint8)
        while True:
            now = time.time()
            planes = self.positions(now)
            selected = self.pick_label(planes, now)
            canvas = self.paint(planes, selected, now)
            values = canvas_to_segments(canvas, self.screen.width, self.screen.height)
            values[RADAR_ROWS:] = 0  # The label row is drawn as text below
            draw(self.screen, values, shown)
            self.write_label(planes, selected)
            yield

    def positions(self, now):
        """Each plane moved along its track by the time since the feed updated"""
        out = {}
        dt = now - self.feed.fetched
        for key, a in self.feed.planes.items():
            x, y = to_nm(a["lat"], a["lon"])
            speed = (a.get("gs") or 0) / 3600 * min(dt, 30)  # nm travelled since
            track = math.radians(a.get("track") or 0)
            x, y = x + speed * math.sin(track), y + speed * math.cos(track)
            out[key] = {**a, "x": x, "y": y, "dist": math.hypot(x, y)}
        return out

    def pick_label(self, planes, now):
        """Cycle the bottom line through the nearest named planes"""
        named = sorted(
            (p for p in planes.values() if (p.get("flight") or p.get("r"))),
            key=lambda p: p["dist"],
        )[:5]
        if not named:
            return None
        if now - self.label_since > LABEL_SECONDS:
            self.label_index += 1
            self.label_since = now
        return named[self.label_index % len(named)]["hex"]

    def to_canvas(self, x_nm, y_nm):
        """Nautical miles from HOME to canvas pixels"""
        w, h = self.size
        radar_h = h * RADAR_ROWS / self.screen.height
        scale = radar_h / (2 * RANGE_NM)
        return int(w / 2 + x_nm * scale), int(radar_h / 2 - y_nm * scale)

    def paint(self, planes, selected, now):
        w, h = self.size
        canvas = np.zeros((h, w), np.uint8)
        # Home: a small cross; a faint ring at half range for scale
        cx, cy = self.to_canvas(0, 0)
        cv2.line(canvas, (cx - 25, cy), (cx + 25, cy), 200, 8)
        cv2.line(canvas, (cx, cy - 15), (cx, cy + 15), 200, 8)
        ring = self.to_canvas(RANGE_NM / 2, 0)[0] - cx
        cv2.ellipse(canvas, (cx, cy), (ring, ring), 0, 0, 360, 70, 5)

        for key, p in planes.items():
            point = self.to_canvas(p["x"], p["y"])
            trail = self.trails.setdefault(key, [])
            if not trail or now - trail[-1][0] > 1:
                trail.append((now, *point))
            # Trail: older segments fade
            for (t1, x1, y1), (t2, x2, y2) in zip(trail, trail[1:]):
                fade = 1 - (now - t2) / TRAIL_SECONDS
                cv2.line(canvas, (x1, y1), (x2, y2), int(200 * max(fade, 0)), 9)
            blink = key == selected and int(now * 3) % 2
            cv2.circle(
                canvas, point, 22 if key == selected else 15, 0 if blink else 255, -1
            )
        # Forget trails of planes that left, and old trail points
        self.trails = {
            k: [pt for pt in v if now - pt[0] < TRAIL_SECONDS]
            for k, v in self.trails.items()
            if k in planes
        }
        return canvas

    def write_label(self, planes, selected):
        """Bottom line: callsign and altitude of the plane being named"""
        if self.feed.ok is None:
            text = "FINDING PLANES"
        elif not self.feed.ok and not planes:
            text = "NO RADAR"
        elif selected is None:
            text = "NO PLANES"
        else:
            p = planes[selected]
            name = (p.get("flight") or p.get("r") or "").strip()
            alt = p.get("alt_baro")
            alt = "GROUND" if alt == "ground" else f"{alt}FT" if alt else ""
            text = f"{name}  {alt}"
        text = text[: self.screen.width].center(self.screen.width)
        if text != self.label:
            self.label = text
            self.screen.draw_text(0, self.screen.height - 2, text, push=True)

    def stop(self):
        """Stop polling and blank the sign"""
        if self.feed is not None:
            self.feed.close()
            self.feed = None
        self.screen.clear()
