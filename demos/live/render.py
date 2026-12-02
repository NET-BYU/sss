"""
Turns video frames into 48x48 grids of seven-segment pixel values.

Each pixel is half of a seven-segment digit with four sides it can light:
1 = bottom, 2 = left, 4 = top, 8 = right. Lighting more sides makes the pixel
look brighter, which gives five shades of gray.
"""

import cv2
import numpy as np

# Five shades from dark to bright: none, left, left+right, left+top+right, all
SHADES = np.array([0x0, 0x2, 0xA, 0xE, 0xF], dtype=np.uint8)

# Segment patterns for the edge mode, chosen to follow the direction of the edge
EDGE_VERTICAL = 0xA  # left + right: a vertical stroke
EDGE_HORIZONTAL = 0x5  # top + bottom: a horizontal stroke
EDGE_BOTH = 0xF  # a corner or very strong edge

# 4x4 ordered-dither thresholds in [0, 1). A fixed pattern (rather than error
# diffusion) keeps still areas from shimmering from one frame to the next.
BAYER4 = (
    np.array(
        [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]],
        dtype=np.float32,
    )
    + 0.5
) / 16

MODES = ["GRAY", "CONTRAST", "EDGES", "INVERT"]


class Renderer:
    """Converts BGR frames into segment values, with a few picture modes"""

    def __init__(self, width, height):
        """
        Constructor

        Args:
            width (int): Screen width in pixels
            height (int): Screen height in pixels
        """
        self.width = width
        self.height = height
        self.mode = 0
        self.dither = np.tile(BAYER4, (height // 4 + 1, width // 4 + 1))[
            :height, :width
        ]
        self.clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(4, 4))
        # Smoothed brightness range, so auto-contrast doesn't flicker
        self.low = None
        self.high = None

    def next_mode(self, step):
        """
        Switch picture mode.

        Args:
            step (int): +1 for the next mode, -1 for the previous one

        Returns:
            str: Name of the new mode
        """
        self.mode = (self.mode + step) % len(MODES)
        return MODES[self.mode]

    def crop_square(self, frame, size):
        """
        Crop the center square of a frame and scale it to size x size grayscale.

        Args:
            frame (np.ndarray): BGR frame
            size (tuple): (width, height) to scale to

        Returns:
            np.ndarray: float32 grayscale image in [0, 255]
        """
        h, w = frame.shape[:2]
        side = min(h, w)
        y0, x0 = (h - side) // 2, (w - side) // 2
        gray = cv2.cvtColor(frame[y0 : y0 + side, x0 : x0 + side], cv2.COLOR_BGR2GRAY)
        # INTER_AREA averages the pixels being merged, which avoids aliasing
        return cv2.resize(gray, size, interpolation=cv2.INTER_AREA).astype(np.float32)

    def render(self, frame):
        """
        Render a frame in the current mode.

        Args:
            frame (np.ndarray): BGR frame

        Returns:
            np.ndarray: (height, width) uint8 array of segment values
        """
        name = MODES[self.mode]
        if name == "EDGES":
            return self._edges(frame)

        gray = self.crop_square(frame, (self.width, self.height))
        if name == "CONTRAST":
            # Local contrast boost, then hard steps with no dithering
            boosted = self.clahe.apply(gray.astype(np.uint8)).astype(np.float32)
            level = np.clip(boosted / 256 * len(SHADES), 0, len(SHADES) - 1)
            return SHADES[level.astype(np.uint8)]

        level = self._stretch(gray)
        if name == "INVERT":
            level = 1 - level
        # Spread values across the five shades using the dither pattern
        level = np.floor(level * (len(SHADES) - 1) + self.dither)
        return SHADES[np.clip(level, 0, len(SHADES) - 1).astype(np.uint8)]

    def _stretch(self, gray):
        """
        Auto-contrast: map the frame's darkest and brightest few percent to
        black and white, easing the range over time to avoid flicker.

        Args:
            gray (np.ndarray): float32 grayscale image

        Returns:
            np.ndarray: float32 image in [0, 1]
        """
        low, high = np.percentile(gray, (2, 98))
        if self.low is None:
            self.low, self.high = low, high
        else:
            self.low += 0.2 * (low - self.low)
            self.high += 0.2 * (high - self.high)
        # Don't stretch near-flat frames into noise
        span = max(self.high - self.low, 32)
        return np.clip((gray - self.low) / span, 0, 1)

    def _edges(self, frame):
        """
        Draw edges with segments that follow their direction: vertical edges
        light the left and right sides, horizontal edges the top and bottom.

        Args:
            frame (np.ndarray): BGR frame

        Returns:
            np.ndarray: (height, width) uint8 array of segment values
        """
        # Find edges at 4x resolution, then pool, so thin lines aren't lost
        big = self.crop_square(frame, (self.width * 4, self.height * 4))
        big = cv2.GaussianBlur(big, (3, 3), 0)
        gx = np.abs(cv2.Sobel(big, cv2.CV_32F, 1, 0, ksize=3))
        gy = np.abs(cv2.Sobel(big, cv2.CV_32F, 0, 1, ksize=3))
        size = (self.width, self.height)
        gx = cv2.resize(gx, size, interpolation=cv2.INTER_AREA)
        gy = cv2.resize(gy, size, interpolation=cv2.INTER_AREA)

        mag = np.hypot(gx, gy)
        # Keep roughly the strongest fifth of the picture as edges
        threshold = max(np.percentile(mag, 80), 20)
        edge = mag > threshold

        out = np.zeros(mag.shape, dtype=np.uint8)
        # A large x-gradient means brightness changes left-to-right: a vertical edge
        out[edge & (gx > 1.5 * gy)] = EDGE_VERTICAL
        out[edge & (gy > 1.5 * gx)] = EDGE_HORIZONTAL
        out[edge & (out == 0)] = EDGE_BOTH
        return out
