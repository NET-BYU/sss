import os
import random
import time

import cv2
import numpy as np

from demos.live.people import PeopleMask
from demos.live.render import Renderer, canvas_size, canvas_to_segments, draw
from demos.live.source import LiveSource

MIN_EYES = 2
MAX_EYES = 4  # Four across is the most that still read as eyes on 48 pixels
PERSON_MIN_AREA = 0.02  # Blobs smaller than this share of the view aren't people
BLINK_SECONDS = 0.16


class Eye:
    """One eye: where it sits, where it looks, how open it is"""

    def __init__(self, x):
        self.x = x  # Center, as a fraction of the sign's width
        self.slot_x = x  # Where the layout wants it
        self.gaze = np.zeros(2)  # -1..1 left/right, up/down
        self.target = np.zeros(2)
        self.open = 0.0  # 0 closed .. 1 open; new eyes open from shut
        self.want_open = 1.0
        self.person = None  # Track id of the person it follows
        self.surprise_until = 0.0


class Eyes:
    """
    Big eyes that look around on their own and lock onto people walking by.
    One person: every eye watches them. Several: each eye takes a person, and
    the sign grows extra eyes (up to MAX_EYES) for a crowd. Uses the camera
    and the live demo's person model; without them the eyes just wander.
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
        # Mirror like a mirror, so "looking at you" matches where you stand
        rotate = int(os.environ.get("SSS_LIVE_ROTATE", "0") or 0)
        self.renderer = Renderer(
            screen.width, screen.height, rotate=rotate, mirror=True
        )
        self.source = None
        self.people = None
        self.eyes = [Eye(0.3), Eye(0.7)]
        self.tracks = {}  # id -> (x, y) of people seen last frame
        self.next_id = 0
        self.next_glance = 0.0
        self.next_blink = time.time() + 2
        self.blink_until = 0.0

    def run(self):
        """Main loop for the demo"""
        self.source = LiveSource("camera")
        self.people = PeopleMask.load()
        shown = np.full((self.screen.height, self.screen.width), 0xFF, np.uint8)
        last_frame = None
        tick = 0
        while True:
            tick += 1
            frame_id, frame = self.source.latest()
            # Finding people costs ~20 ms on the Pi, so do it at 10 fps
            if (
                self.people
                and frame is not None
                and frame_id != last_frame
                and tick % 2
            ):
                last_frame = frame_id
                self.update_people(self.find_people(frame))
            elif frame is None:
                self.update_people([])
            self.animate()
            draw(
                self.screen,
                canvas_to_segments(self.paint(), self.screen.width, self.screen.height),
                shown,
            )
            yield

    def find_people(self, frame):
        """
        People in view as blobs of the person mask.

        Returns:
            list: (x, y) per person; x 0..1 across the sign as seen from the
                front, y 0..1 down, at about head height
        """
        frame = self.renderer._orient(frame)  # Same rotate/mirror as Live
        mask = cv2.resize(self.people.find(frame), (64, 36)) > 0.5
        count, _, stats, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8))
        found = []
        for left, top, w, h, area in stats[1:]:
            if area >= PERSON_MIN_AREA * mask.size:
                found.append(((left + w / 2) / 64, (top + h * 0.12) / 36, area))
        # In a crowd, follow the biggest (nearest) people
        found.sort(key=lambda p: -p[2])
        return [(x, y) for x, y, _ in found[:MAX_EYES]]

    def update_people(self, found):
        """Match people to last frame's by nearest position, so ids stay put"""
        tracks = {}
        unmatched = dict(self.tracks)
        for x, y in found:
            best = min(unmatched, key=lambda i: abs(unmatched[i][0] - x), default=None)
            if best is not None and abs(unmatched[best][0] - x) < 0.25:
                tracks[best] = (x, y)
                del unmatched[best]
            else:
                tracks[self.next_id] = (x, y)
                self.next_id += 1
        self.tracks = tracks

    def animate(self):
        """Move eyes, gaze and lids one step toward where they should be"""
        now = time.time()
        people = sorted(self.tracks.items(), key=lambda t: t[1][0])  # Left to right

        # How many eyes: at least two, one per person up to MAX_EYES
        wanted = max(MIN_EYES, min(MAX_EYES, len(people)))
        open_eyes = [e for e in self.eyes if e.want_open > 0]
        if len(open_eyes) < wanted:
            self.eyes.append(Eye(1.1))  # Slides in from the right, opening
        elif len(open_eyes) > wanted:
            open_eyes[-1].want_open = 0  # Closes, then is removed
        self.eyes = [e for e in self.eyes if e.want_open > 0 or e.open > 0.02]
        live = [e for e in self.eyes if e.want_open > 0]
        for i, eye in enumerate(live):
            eye.slot_x = (i + 0.5) / len(live)

        # Who looks at whom: one person gets every eye; otherwise pair them up
        # left to right so the eyes don't cross
        for i, eye in enumerate(live):
            if not people:
                eye.person = None
                continue
            pid, (px, py) = (
                people[0] if len(people) == 1 else people[min(i, len(people) - 1)]
            )
            if eye.person != pid:
                eye.surprise_until = now + 0.5  # Widen a moment on noticing someone
                eye.person = pid
            # Look from this eye's spot on the sign toward the person
            eye.target = np.clip([(px - eye.x) * 2.4, (py - 0.42) * 2.6], -1, 1)

        # Nobody around: glance about, both eyes together like real eyes
        if not people and now >= self.next_glance:
            look = np.array([random.uniform(-1, 1), random.uniform(-0.8, 0.8)])
            if random.random() < 0.25:
                look[:] = 0  # Sometimes stare straight out
            for eye in self.eyes:
                eye.target = look
            self.next_glance = now + random.uniform(0.6, 2.8)

        if now >= self.next_blink:
            self.blink_until = now + BLINK_SECONDS
            self.next_blink = now + random.uniform(2.5, 6.5)
        blinking = now < self.blink_until

        for eye in self.eyes:
            eye.x += (eye.slot_x - eye.x) * 0.12
            eye.gaze += (eye.target - eye.gaze) * 0.35  # Quick, like a saccade
            want = (
                0.0
                if blinking
                else eye.want_open * (1.2 if now < eye.surprise_until else 1.0)
            )
            eye.open += (want - eye.open) * (0.6 if blinking else 0.25)

    def paint(self):
        """Draw every eye on a canvas the shape of the sign"""
        w, h = self.size
        canvas = np.zeros((h, w), np.uint8)
        count = max(1, len([e for e in self.eyes if e.want_open > 0]))
        radius = min(w / count * 0.42, h * 0.4)
        for eye in self.eyes:
            cx, cy = int(eye.x * w), h // 2
            half_h = int(
                radius * 0.6 * max(0.0, min(eye.open, 1.25))
            )  # Almond, not round
            if half_h < 4:
                # Shut: just the lid line
                cv2.line(
                    canvas, (int(cx - radius), cy), (int(cx + radius), cy), 255, 14
                )
                continue
            opening = np.zeros_like(canvas)
            cv2.ellipse(opening, (cx, cy), (int(radius), half_h), 0, 0, 360, 255, -1)
            # Iris and pupil, moved by the gaze, then clipped to the opening
            iris = np.zeros_like(canvas)
            ix = int(cx + eye.gaze[0] * radius * 0.42)
            iy = int(cy + eye.gaze[1] * radius * 0.25)
            cv2.circle(iris, (ix, iy), int(radius * 0.48), 255, -1)
            cv2.circle(iris, (ix, iy), int(radius * 0.2), 0, -1)
            glint = (int(ix - radius * 0.12), int(iy - radius * 0.14))
            cv2.circle(iris, glint, int(radius * 0.06) + 3, 255, -1)
            canvas |= iris & opening
            cv2.ellipse(canvas, (cx, cy), (int(radius), half_h), 0, 0, 360, 255, 14)
        return canvas

    def stop(self):
        """Release the camera and blank the sign"""
        if self.source is not None:
            self.source.close()
            self.source = None
        self.screen.clear()
