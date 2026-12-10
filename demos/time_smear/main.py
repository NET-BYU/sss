import os
from collections import deque

import cv2
import numpy as np

from demos.live.render import Renderer, draw, show_text
from demos.live.source import LiveSource


class TimeSmear:
    """
    A slit-scan mirror: the top row of the sign shows the camera now and each
    row below shows it a moment later in the past. Stand still and it's a
    mirror; move and you stretch, bend and melt. UP/DOWN change how far back
    the bottom row reaches.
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
        rotate = int(os.environ.get("SSS_LIVE_ROTATE", "0") or 0)
        self.renderer = Renderer(
            screen.width, screen.height, rotate=rotate, mirror=True
        )
        self.source = None
        self.lag = 1  # Frames of delay per row: 1 = 2.4 s top to bottom at 20 fps
        self.history = deque(maxlen=screen.height * 4)

    def run(self):
        """Main loop for the demo"""
        self.source = LiveSource("camera")
        shown = np.full((self.screen.height, self.screen.width), 0xFF, np.uint8)
        message = None
        while True:
            while not self.input_queue.empty():
                key = self.input_queue.get_nowait()
                if key in ("UP_P", "DOWN_P"):
                    self.lag = max(1, min(4, self.lag + (1 if key == "UP_P" else -1)))

            _, frame = self.source.latest()
            if frame is None:
                if message != self.source.status:
                    message = self.source.status  # NO CAMERA, CONNECTING...
                    show_text(self.screen, message)
                    shown[:] = 0xFF
                yield
                continue
            message = None

            gray = cv2.cvtColor(self.renderer.crop(frame), cv2.COLOR_BGR2GRAY)
            self.history.append(gray.astype(np.float32))
            # Row r comes from the frame r * lag ticks ago (or the oldest kept)
            rows = np.arange(self.screen.height)
            ages = np.minimum(rows * self.lag, len(self.history) - 1)
            picture = np.stack(
                [self.history[-1 - age][row] for row, age in zip(rows, ages)]
            )
            # Same look as Live's SKETCH mode, polarity rules included
            draw(self.screen, self.renderer._sketch(picture), shown)
            yield

    def stop(self):
        """Release the camera and blank the sign"""
        if self.source is not None:
            self.source.close()
            self.source = None
        self.screen.clear()
