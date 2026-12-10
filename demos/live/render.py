"""
Turns video frames into 48x48 grids of seven-segment pixel values.

Each pixel is half of a seven-segment digit with four sides it can light:
1 = bottom, 2 = left, 4 = top, 8 = right. Pixels are about 5/3 as wide as they
are tall, so the 48x48 grid is physically a 5:3 widescreen picture.

On the sign, scattered half-lit segments read as noise rather than gray, so the
main modes light few segments: solid shapes for the brightest parts of the
picture, on a dark background.
"""

import time

import cv2
import numpy as np

# Width / height of one pixel (half a digit) on the sign. The simulator draws
# digits 25 wide and 30 tall, i.e. pixels 25 x 15.
PIXEL_ASPECT = 25 / 15

# Segment values used for drawing
OFF = 0x0
HALF = 0xA  # left + right sides
FULL = 0xF  # all four sides
# Five shades from dark to bright (DETAIL mode): none, left, left+right,
# left+top+right, all
SHADES = np.array([0x0, 0x2, 0xA, 0xE, 0xF], dtype=np.uint8)

# Fraction of the picture to leave dark, and to light fully, in the shape modes
DARK_FRACTION = 0.60
FULL_FRACTION = 0.82

ZOOMS = [1.0, 1.5, 2.0, 3.0]

# Letterbox bars: rows/columns no brighter than this count as black bars
BAR_LEVEL = 24
BAR_CHECK_FRAMES = 30

MODES = ["SKETCH", "SHAPES", "COLOR", "DETAIL", "INVERT"]

# Brightness cut-offs (0-1) between the five SHADES when turning a drawing
# into segments; below the first stays dark
CANVAS_LEVELS = np.array([0.12, 0.3, 0.5, 0.7], dtype=np.float32)

# SKETCH mode: how dark (0 = the brightest part of the picture, 1 = the
# darkest) a pixel must be for each shade. The lightest ~40% stays off, so on a
# face the skin is dark on the sign and eyes, brows, hair and shadows are drawn,
# like a pencil sketch. Same split as the pre-processed videos in demos/video.
SKETCH_STEPS = np.array([5, 7, 9, 11], dtype=np.float32) / 13

# A pixel belongs to a person (PEOPLE on) if at least this much of it is person
PERSON_LEVEL = 0.5

# Polarity (whether the dark or the bright parts are lit) is chosen on the first
# frame and then kept. It only flips by itself when the current choice lights
# more than FLIP_LIT of the sign for FLIP_SECONDS straight: one bright shot or a
# mid-gray scene never flips it. The select button flips it by hand.
FLIP_LIT = 0.6
FLIP_SECONDS = 3.0
# ...and only if the other polarity would light at least this much less (a
# mid-gray scene lights a lot either way, and flipping wouldn't help)
FLIP_GAIN = 0.25
# People-only: people must be this much darker (or lighter) than the room, in
# median brightness, to count as darker (lighter)
PERSON_MARGIN = 20

# Clockwise rotations for sources mounted sideways or upside down
ROTATIONS = {
    0: None,
    90: cv2.ROTATE_90_CLOCKWISE,
    180: cv2.ROTATE_180,
    270: cv2.ROTATE_90_COUNTERCLOCKWISE,
}


class Renderer:
    """Converts BGR frames into segment values, with picture modes and zoom"""

    def __init__(
        self,
        width,
        height,
        zoom=1.0,
        rotate=0,
        mirror=False,
        people=None,
        people_only=False,
        auto_flip=True,
    ):
        """
        Constructor

        Args:
            width (int): Screen width in pixels
            height (int): Screen height in pixels
            zoom (float): Starting zoom; snapped to the nearest of ZOOMS
            rotate (int): Clockwise rotation of the source: 0, 90, 180 or 270
            mirror (bool): Flip left-right, like a mirror (natural for a
                camera that faces the people looking at the sign)
            people (PeopleMask | None): Person finder, if its model is installed
            people_only (bool): Start with everything but people left dark
            auto_flip (bool): Let polarity swap by itself when one choice lights
                most of the sign (see FLIP_LIT)
        """
        self.auto_flip = auto_flip
        self.people = people
        self.people_only = people_only and people is not None
        self.rotate = ROTATIONS.get(rotate % 360)
        self.mirror = mirror
        self.width = width
        self.height = height
        self.aspect = width * PIXEL_ASPECT / height  # Physical shape of the sign
        self.mode = 0
        self.zoom_index = int(np.argmin([abs(z - zoom) for z in ZOOMS]))
        self.bars = None  # (top, bottom, left, right) of the picture inside bars
        self.bar_countdown = 0
        self.clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(4, 4))
        # Polarity state survives mode and zoom changes, so pressing a button
        # never inverts the picture by surprise
        self.light_dark = None  # Light the dark parts? None until the first frame
        self.polarity_timer = _Sustained(FLIP_SECONDS)
        self.person_darker = None  # People darker than the room? (people-only)
        self.person_timer = _Sustained(FLIP_SECONDS)
        self.people_active = False  # People-only applied to the current frame
        self._reset_smoothing()

    def _reset_smoothing(self):
        """Forget the previous frame so the next one isn't blended with it"""
        self.prev = None  # Smoothed picture from the last frame
        self.thresholds = None  # Smoothed (half, full) brightness thresholds
        self.stretch = None  # Smoothed (lightest, darkest) levels for SKETCH
        self.prev_mask = None  # Smoothed person mask from the last frame

    @property
    def zoom(self):
        """Current zoom factor"""
        return ZOOMS[self.zoom_index]

    def next_mode(self, step):
        """
        Switch picture mode.

        Args:
            step (int): +1 for the next mode, -1 for the previous one

        Returns:
            str: Label for the new mode
        """
        self.mode = (self.mode + step) % len(MODES)
        self._reset_smoothing()
        return MODES[self.mode]

    def next_zoom(self, step):
        """
        Zoom in or out.

        Args:
            step (int): +1 to zoom in, -1 to zoom out

        Returns:
            str: Label for the new zoom
        """
        self.zoom_index = max(0, min(len(ZOOMS) - 1, self.zoom_index + step))
        self._reset_smoothing()
        return f"ZOOM {self.zoom:g}"

    def flip_polarity(self):
        """
        Swap which parts of the picture are lit (dark or bright) by hand.

        Returns:
            str: Label for the change
        """
        if self.people_active:
            # In people-only, polarity follows this choice
            self.person_darker = not self.person_darker
            self.person_timer.reset()
        self.light_dark = not self.light_dark
        self.polarity_timer.reset()
        self.thresholds = None
        self.stretch = None
        return "FLIP"

    def toggle_people(self):
        """
        Turn people-only on or off.

        Returns:
            str: Label for the new setting
        """
        if self.people is None:
            return "NO MODEL"
        self.people_only = not self.people_only
        self._reset_smoothing()
        return "PEOPLE" if self.people_only else "ALL"

    def crop(self, frame):
        """
        Orient a frame, then crop it to the sign's shape (and zoom) and scale
        it down to one value per pixel.

        Args:
            frame (np.ndarray): BGR frame

        Returns:
            np.ndarray: (height, width, 3) BGR image
        """
        return self._fit(self._orient(frame))

    def _orient(self, frame):
        """
        Rotate, mirror and trim letterbox bars.

        Args:
            frame (np.ndarray): BGR frame

        Returns:
            np.ndarray: The frame as it should appear, without bars
        """
        if self.rotate is not None:
            frame = cv2.rotate(frame, self.rotate)
        if self.mirror:
            frame = cv2.flip(frame, 1)
        return self._trim_bars(frame)

    def _fit(self, frame):
        """
        Crop the middle to the sign's shape (and zoom) and scale down to one
        value per pixel.

        Args:
            frame (np.ndarray): Oriented image (BGR, or a single-channel mask)

        Returns:
            np.ndarray: (height, width[, 3]) image
        """
        h, w = frame.shape[:2]
        if w / h > self.aspect:
            crop_w, crop_h = h * self.aspect, h
        else:
            crop_w, crop_h = w, w / self.aspect
        crop_w, crop_h = int(crop_w / self.zoom), int(crop_h / self.zoom)
        x0, y0 = (w - crop_w) // 2, (h - crop_h) // 2
        # INTER_AREA averages the pixels being merged, which avoids aliasing
        return cv2.resize(
            frame[y0 : y0 + crop_h, x0 : x0 + crop_w],
            (self.width, self.height),
            interpolation=cv2.INTER_AREA,
        )

    def _trim_bars(self, frame):
        """
        Cut off black letterbox/pillarbox bars that are part of the video (a
        widescreen film inside a 16:9 frame), so they don't waste rows of the
        sign. Bars are re-detected every BAR_CHECK_FRAMES frames.

        Args:
            frame (np.ndarray): BGR frame

        Returns:
            np.ndarray: The frame without its bars
        """
        if self.bar_countdown <= 0 or self.bars is None:
            self.bar_countdown = BAR_CHECK_FRAMES
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            h, w = gray.shape
            # A bar row/column is black all the way across; even a very dark
            # scene has some brighter pixels in it
            rows = np.flatnonzero(gray.max(axis=1) > BAR_LEVEL)
            cols = np.flatnonzero(gray.max(axis=0) > BAR_LEVEL)
            if len(rows) == 0 or len(cols) == 0:
                self.bars = (0, h, 0, w)  # All black: nothing to trim
            else:
                top, bottom = rows[0], rows[-1] + 1
                left, right = cols[0], cols[-1] + 1
                # Never trim more than a quarter from any side
                self.bars = (
                    min(top, h // 4),
                    max(bottom, h - h // 4),
                    min(left, w // 4),
                    max(right, w - w // 4),
                )
        self.bar_countdown -= 1
        top, bottom, left, right = self.bars
        return frame[top:bottom, left:right]

    def render(self, frame):
        """
        Render a frame in the current mode.

        Args:
            frame (np.ndarray): BGR frame

        Returns:
            np.ndarray: (height, width) uint8 array of segment values
        """
        name = MODES[self.mode]
        frame = self._orient(frame)
        small = self._fit(frame)
        subject = self._person_mask(frame)  # None, or True where a person is

        if name == "COLOR":
            picture = self._color_contrast(small)
        else:
            picture = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY).astype(np.float32)
        if name == "INVERT":
            picture = 255 - picture

        picture = self._smooth(picture)
        self.people_active = subject is not None
        if subject is not None:
            if np.count_nonzero(subject) < 8:
                # Nobody in view: leave the sign dark
                return np.full(picture.shape, OFF, dtype=np.uint8)
            picture = self._hide_background(picture, subject)

        if name == "SKETCH":
            out = self._sketch(picture)
        elif name == "DETAIL":
            # All five shades, with local contrast boosted so faces and
            # textures show; busier, but shows the most
            boosted = self.clahe.apply(picture.astype(np.uint8)).astype(np.float32)
            level = np.clip(boosted / 256 * len(SHADES), 0, len(SHADES) - 1)
            out = SHADES[level.astype(np.uint8)]
        else:
            out = self._shapes(picture)

        if subject is not None:
            out[~subject] = OFF
        return out

    def _person_mask(self, frame):
        """
        Find people in the frame, if people-only is on.

        Args:
            frame (np.ndarray): Oriented BGR frame

        Returns:
            np.ndarray | None: (height, width) bool array, True on people
        """
        if not (self.people_only and self.people is not None):
            return None
        mask = self._fit(self.people.find(frame))
        # Blend with the last frame so the outline doesn't flicker
        if self.prev_mask is not None:
            mask = 0.5 * mask + 0.5 * self.prev_mask
        self.prev_mask = mask
        return mask >= PERSON_LEVEL

    def _hide_background(self, picture, subject):
        """
        Paint the background the opposite of the people (white behind a dark
        person, black behind a light one). The modes then treat the people as
        the part to light, and shade them relative to the whole picture, which
        keeps a flat subject such as a silhouette fully lit.

        Args:
            picture (np.ndarray): float32 image
            subject (np.ndarray): bool array, True on people

        Returns:
            np.ndarray: The picture with its background replaced
        """
        background = ~subject
        if background.any():
            gap = np.median(picture[background]) - np.median(picture[subject])
            if self.person_darker is None:
                self.person_darker = bool(gap > 0)
            else:
                # Swap only once people have been clearly the other way for
                # seconds; about as bright as the room never swaps
                other_way = -gap if self.person_darker else gap
                if self.auto_flip and self.person_timer.check(
                    other_way > PERSON_MARGIN
                ):
                    self.person_darker = not self.person_darker
        elif self.person_darker is None:
            self.person_darker = True
        # Light the people: their dark parts if they're darker than the room
        # (which is painted white), their bright parts otherwise
        self.light_dark = self.person_darker
        picture = picture.copy()
        picture[background] = 255 if self.person_darker else 0
        return picture

    def _sketch(self, picture):
        """
        Light the dark parts of the picture, in five shades, like pencil on
        paper: on a face, eyes, brows, hair and shadows are drawn and the skin
        is left dark. When most of the picture is dark, the bright parts are
        drawn instead, so the sign always lights the smaller part.

        Args:
            picture (np.ndarray): float32 image

        Returns:
            np.ndarray: (height, width) uint8 array of segment values
        """
        if self.light_dark is None:
            self.light_dark = self._mostly_bright(picture)
        if not self.light_dark:
            # Mostly dark picture (night, a stage): drawing the dark parts
            # would light the whole background, so draw the bright parts
            picture = 255 - picture
        light, dark = np.percentile(picture, (99, 1))
        if self.stretch is not None:
            # Ease the range over time so the picture doesn't pump
            light = 0.7 * self.stretch[0] + 0.3 * light
            dark = 0.7 * self.stretch[1] + 0.3 * dark
        self.stretch = (light, dark)
        # Don't stretch a near-flat picture into noise
        darkness = (light - picture) / max(light - dark, 48)
        darkness = np.clip(darkness, 0, 1)
        out = SHADES[np.searchsorted(SKETCH_STEPS, darkness)]
        # With the other polarity, darkness would run the other way
        lit_other = np.count_nonzero(1 - darkness >= SKETCH_STEPS[0]) / out.size
        self._check_flip(out, lit_other)
        return out

    def _smooth(self, picture):
        """
        Blur slightly and blend with the previous frame, so shape edges don't
        flicker between segments from frame to frame.

        Args:
            picture (np.ndarray): float32 image

        Returns:
            np.ndarray: Smoothed float32 image
        """
        picture = cv2.GaussianBlur(picture, (3, 3), 0)
        if self.prev is not None:
            picture = 0.5 * picture + 0.5 * self.prev
        self.prev = picture
        return picture

    def _shapes(self, picture):
        """
        Light only the brightest parts of the picture: the brightest areas get
        all four sides, the next brightest two, everything else stays dark.

        Args:
            picture (np.ndarray): float32 image

        Returns:
            np.ndarray: (height, width) uint8 array of segment values
        """
        auto = MODES[self.mode] == "SHAPES"  # COLOR and INVERT don't flip
        if auto:
            if self.light_dark is None:
                self.light_dark = self._mostly_bright(picture)
            if self.light_dark:
                # A dark figure on a bright background is drawn as lit
                # segments on a dark sign
                picture = 255 - picture

        half, full = np.percentile(picture, (DARK_FRACTION * 100, FULL_FRACTION * 100))
        # Don't light noise in a nearly flat picture (a dark scene, a fade):
        # thresholds must sit clearly above the darkest part of the frame
        floor = np.percentile(picture, 5)
        half, full = max(half, floor + 24), max(full, floor + 48)
        # Ease thresholds over time so the whole picture doesn't pump when
        # something bright enters the frame
        if self.thresholds is not None:
            half = 0.7 * self.thresholds[0] + 0.3 * half
            full = 0.7 * self.thresholds[1] + 0.3 * full
        self.thresholds = (half, full)

        out = np.full(picture.shape, OFF, dtype=np.uint8)
        # >= so a frame that is mostly one flat white still lights that white
        out[picture >= half] = HALF
        out[picture >= full] = FULL
        if auto:
            # Same thresholds rule applied to the inverted picture
            other = 255 - picture
            other_half = max(
                np.percentile(other, DARK_FRACTION * 100),
                np.percentile(other, 5) + 24,
            )
            self._check_flip(out, np.count_nonzero(other >= other_half) / out.size)
        return out

    @staticmethod
    def _mostly_bright(picture):
        """
        Whether most of the picture is bright, so the subject is the dark part.
        Used once, to pick the starting polarity.

        Args:
            picture (np.ndarray): float32 image

        Returns:
            bool: True if the dark parts should be lit
        """
        low, mid, high = np.percentile(picture, (5, 50, 95))
        return bool(high - low > 24 and mid > (low + high) / 2)

    def _check_flip(self, out, lit_other):
        """
        Flip polarity if the current choice has lit most of the sign for
        FLIP_SECONDS straight and the other choice would clearly light less;
        it takes effect from the next frame.

        Args:
            out (np.ndarray): Segment values just rendered
            lit_other (float): Share of the sign the other polarity would light
        """
        if not self.auto_flip or self.people_active:
            # People-only sets polarity from the people (see _hide_background)
            return
        lit = np.count_nonzero(out) / out.size
        if self.polarity_timer.check(lit > FLIP_LIT and lit_other < lit - FLIP_GAIN):
            self.light_dark = not self.light_dark
            self.thresholds = None  # Old levels were for the other polarity
            self.stretch = None

    def _color_contrast(self, small):
        """
        Brightness that also counts color: how far each pixel's color is from
        the picture's typical color is added to its lightness, so a red sweater
        stands out from a brown wall of the same brightness.

        Args:
            small (np.ndarray): BGR image

        Returns:
            np.ndarray: float32 image in [0, 255]
        """
        lab = cv2.cvtColor(small, cv2.COLOR_BGR2LAB).astype(np.float32)
        lightness, color = lab[..., 0], lab[..., 1:]
        typical = np.median(color.reshape(-1, 2), axis=0)
        distance = np.linalg.norm(color - typical, axis=2)
        mixed = 0.6 * lightness + 1.4 * distance
        return cv2.normalize(mixed, None, 0, 255, cv2.NORM_MINMAX)


class _Sustained:
    """Says yes only once a condition has held continuously for some time"""

    def __init__(self, seconds):
        """
        Constructor

        Args:
            seconds (float): How long the condition must hold
        """
        self.seconds = seconds
        self.since = None  # When the condition last became true

    def reset(self):
        """Forget any time already counted"""
        self.since = None

    def check(self, condition):
        """
        Update with this frame's condition.

        Args:
            condition (bool): Whether the condition holds now

        Returns:
            bool: True if it has held for the full time (the timer then restarts)
        """
        if not condition:
            self.since = None
            return False
        now = time.monotonic()
        if self.since is None:
            self.since = now
        if now - self.since >= self.seconds:
            self.since = None
            return True
        return False


def canvas_size(width, height, scale=10):
    """
    Size of a drawing canvas with the sign's physical shape, so circles drawn
    on it come out round on the sign.

    Args:
        width (int): Screen width in pixels
        height (int): Screen height in pixels
        scale (int): Canvas units per pixel row

    Returns:
        tuple: (canvas width, canvas height)
    """
    return round(width * PIXEL_ASPECT * scale), height * scale


def canvas_to_segments(canvas, width, height):
    """
    Shrink a grayscale drawing (0-255, made at canvas_size) to the sign and
    turn its brightness into the five segment shades.

    Args:
        canvas (np.ndarray): uint8 grayscale drawing
        width (int): Screen width in pixels
        height (int): Screen height in pixels

    Returns:
        np.ndarray: (height, width) uint8 array of segment values
    """
    small = cv2.resize(canvas, (width, height), interpolation=cv2.INTER_AREA)
    return SHADES[np.searchsorted(CANVAS_LEVELS, small.astype(np.float32) / 255)]


def draw(screen, values, shown):
    """
    Draw a frame, sending only the digits that changed.

    Args:
        screen (Display): The sign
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
        screen.draw_pixel(x, y, int(values[y, x]), combine=False)
        screen.draw_pixel(x, y + 1, int(values[y + 1, x]), combine=True)
    shown[:] = values
    screen.push()


def show_text(screen, text):
    """
    Clear the sign and show a short centered message.

    Args:
        screen (Display): The sign
        text (str): Message to show
    """
    screen.clear()
    x = max((screen.width - len(text)) // 2, 0)
    y = (screen.height // 2) & ~1  # draw_text is simplest on even rows
    screen.draw_text(x, y - 2, text, push=True)
