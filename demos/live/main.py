import os

import numpy as np
from loguru import logger

from demos.live.people import PeopleMask
from demos.live.render import Renderer
from demos.live.source import LiveSource, classify


def _env_number(name, default):
    """
    Read a number from an environment variable.

    Args:
        name (str): Variable name
        default (float): Value if it is unset or not a number

    Returns:
        float: The number
    """
    try:
        return float(os.environ.get(name, default))
    except ValueError:
        return default


# How long (in frames) to show a mode name or PAUSED after a button press
LABEL_FRAMES = 15


class Live:
    """
    Plays a live feed on the sign in real time: a YouTube or other yt-dlp
    supported link, a direct stream URL (HLS, RTSP, MJPEG, http), a local video
    file, or a plugged-in camera.

    The source comes from the SSS_LIVE_URL environment variable, for example:
        SSS_LIVE_URL="https://www.youtube.com/@LofiGirl/live" python3 main.py demo live
    Leave it unset (or set it to "camera") to use the first camera found.
    SSS_LIVE_ZOOM (1, 1.5, 2 or 3) sets the starting zoom, SSS_LIVE_ROTATE
    (90, 180, 270) rotates a sideways source clockwise, and SSS_LIVE_MIRROR=1/0
    flips it left-right (on by default for cameras).

    SSS_LIVE_AUTOFLIP=0 stops the picture ever swapping which parts are lit on
    its own. SSS_LIVE_PEOPLE=1/0 shows only people, hiding the background (on by
    default for cameras; needs the model from setup.sh).

    Controls: UP/DOWN change the picture mode, LEFT/RIGHT zoom out/in, the
    secondary button toggles people-only, SELECT swaps which parts are lit
    (dark or bright), the primary button freezes the frame.
    """

    demo_time = None  # Only runs when started, never in the kiosk rotation

    # User input is passed through input_queue
    # Game output is passed through output_queue
    # Screen updates are done through the screen object
    def __init__(self, input_queue, output_queue, screen):
        """
        Constructor

        Args:
            input_queue (Queue): Queue for user input
            output_queue (Queue): Queue for game output
            screen (Screen): Screen object
        """
        # Frames per second pushed to the sign. Sources are read at their own
        # rate on a separate thread; each tick shows the newest frame.
        self.frame_rate = 20

        self.input_queue = input_queue
        self.output_queue = output_queue
        self.screen = screen

        self.spec = os.environ.get("SSS_LIVE_URL", "camera")
        self.source = None
        is_camera = classify(self.spec) == "camera"
        self.renderer = Renderer(
            screen.width,
            screen.height,
            zoom=_env_number("SSS_LIVE_ZOOM", 1.0),
            rotate=int(_env_number("SSS_LIVE_ROTATE", 0)),
            # Cameras default to mirrored so people see themselves like a mirror
            mirror=os.environ.get("SSS_LIVE_MIRROR", "1" if is_camera else "0") == "1",
            # Hide the background (show only people): on by default for cameras
            people=PeopleMask.load(),
            people_only=os.environ.get("SSS_LIVE_PEOPLE", "1" if is_camera else "0")
            == "1",
            auto_flip=os.environ.get("SSS_LIVE_AUTOFLIP", "1") == "1",
        )
        self.paused = False

    def run(self):
        """Main loop for the demo"""
        self.source = LiveSource(self.spec)
        logger.info(f"Live demo playing {self.spec} ({self.source.kind})")

        # Segment values currently on the sign; 0xFF never matches a real value,
        # so the first frame draws every digit
        shown = np.full((self.screen.height, self.screen.width), 0xFF, np.uint8)
        last_frame_id = None
        text_on_screen = None  # Text currently drawn instead of video
        label_frames = 0  # Ticks left to show a mode name or PAUSED

        while True:
            for label in self.handle_input():
                self.show_text(label)
                text_on_screen = label
                label_frames = LABEL_FRAMES

            if label_frames > 0:
                label_frames -= 1
                if label_frames == 0:
                    # Label finished: force a full redraw of the video
                    shown[:] = 0xFF
                    last_frame_id = None
                    text_on_screen = None
                yield
                continue

            frame_id, frame = self.source.latest()
            if frame is None:
                # No picture: show why (CONNECTING, NO SIGNAL, NO CAMERA...)
                if text_on_screen != self.source.status:
                    self.show_text(self.source.status)
                    text_on_screen = self.source.status
                    shown[:] = 0xFF
                yield
                continue
            text_on_screen = None

            if self.paused or frame_id == last_frame_id:
                yield
                continue
            last_frame_id = frame_id

            self.draw(self.renderer.render(frame), shown)
            yield

    def handle_input(self):
        """
        Apply button presses.

        Returns:
            list: Labels to flash on screen for the presses that changed something
        """
        labels = []
        while not self.input_queue.empty():
            key = self.input_queue.get_nowait()
            if key == "UP_P":
                labels.append(self.renderer.next_mode(1))
            elif key == "DOWN_P":
                labels.append(self.renderer.next_mode(-1))
            elif key == "RIGHT_P":
                labels.append(self.renderer.next_zoom(1))
            elif key == "LEFT_P":
                labels.append(self.renderer.next_zoom(-1))
            elif key == "SEL_P":
                labels.append(self.renderer.flip_polarity())
            elif key == "SEC_P":
                labels.append(self.renderer.toggle_people())
            elif key == "PRI_P":
                self.paused = not self.paused
                labels.append("PAUSED" if self.paused else "LIVE")
        return labels

    def draw(self, values, shown):
        """
        Draw a frame, sending only the digits that changed.

        Args:
            values (np.ndarray): (height, width) segment values for the new frame
            shown (np.ndarray): Values currently on the sign; updated in place
        """
        # A digit holds two pixels stacked vertically: an even row and the odd
        # row below it. Redraw a digit if either of its pixels changed.
        changed = (values[0::2] != shown[0::2]) | (values[1::2] != shown[1::2])
        for row, x in np.argwhere(changed).tolist():
            # .tolist() gives plain ints; the Pico driver rejects numpy ints
            y = row * 2
            # combine=False wipes the whole digit, then the bottom half is
            # OR'd in, so no segments from the previous frame are left behind
            self.screen.draw_pixel(x, y, int(values[y, x]), combine=False)
            self.screen.draw_pixel(x, y + 1, int(values[y + 1, x]), combine=True)
        shown[:] = values
        self.screen.push()

    def show_text(self, text):
        """
        Clear the sign and show a short centered message.

        Args:
            text (str): Message to show
        """
        self.screen.clear()
        x = max((self.screen.width - len(text)) // 2, 0)
        y = (self.screen.height // 2) & ~1  # draw_text is simplest on even rows
        self.screen.draw_text(x, y - 2, text, push=True)

    def stop(self):
        """Stop reading the source and blank the sign"""
        if self.source is not None:
            self.source.close()
            self.source = None
        self.screen.clear()
