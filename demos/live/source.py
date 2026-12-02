"""
Live video sources for the live demo.

Turns whatever is in SSS_LIVE_URL (a camera, a local file, a YouTube link or a
direct stream URL) into frames, and reads them on a background thread so the
display always gets the newest frame instead of falling behind.
"""

import importlib.util
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

import cv2
from loguru import logger

# yt-dlp format choice: the smallest stream at or below 240p, preferring H.264
# because the Pi decodes it cheaply. The sign is only 48x48, so more is waste.
YTDLP_ARGS = [
    "--no-playlist",
    "--no-warnings",
    "-f",
    "bv*/b",
    "-S",
    "res:240,vcodec:h264",
    "-g",
]

# Sites that need yt-dlp to turn a page link into an actual video stream
YTDLP_HOSTS = re.compile(
    r"(youtube\.com|youtu\.be|twitch\.tv|vimeo\.com|dailymotion\.com)", re.I
)

# V4L2 devices on a Pi that are part of the SoC, not cameras someone plugged in
NON_CAMERA_NAMES = ("pispbe", "rpivid", "rp1-cfe", "bcm2835", "hevc", "isp")

# If the reader falls more than this many seconds behind real time, it skips
# frames without decoding them until it catches up
MAX_LAG_SECONDS = 0.5


class SourceError(Exception):
    """Raised when a source can't be opened. The message is shown on the sign."""


def ytdlp_command():
    """
    Find a way to run yt-dlp, preferring the copy installed in this Python
    environment (kept up to date by setup.sh) over a possibly stale system one.

    Returns:
        list | None: Command prefix to run yt-dlp, or None if it isn't installed
    """
    if importlib.util.find_spec("yt_dlp") is not None:
        return [sys.executable, "-m", "yt_dlp"]
    exe = shutil.which("yt-dlp")
    return [exe] if exe else None


def find_camera():
    """
    Find the first V4L2 device that looks like a plugged-in camera.

    Returns:
        str | None: Device path such as /dev/video0, or None if there is none
    """
    sysfs = Path("/sys/class/video4linux")
    if not sysfs.exists():
        return None

    def index(dev):
        return int(re.sub(r"\D", "", dev.name) or 0)

    for dev in sorted(sysfs.iterdir(), key=index):
        try:
            name = (dev / "name").read_text().strip().lower()
        except OSError:
            continue
        if any(skip in name for skip in NON_CAMERA_NAMES):
            continue
        # USB cameras expose a metadata node next to the capture node; the
        # capture node is the one with index 0
        try:
            if (dev / "index").read_text().strip() != "0":
                continue
        except OSError:
            pass
        return f"/dev/{dev.name}"
    return None


def classify(spec):
    """
    Work out what kind of source a SSS_LIVE_URL value is.

    Args:
        spec (str): The value of SSS_LIVE_URL

    Returns:
        str: One of "camera", "file", "ytdlp" or "stream"
    """
    if spec == "camera" or spec.isdigit() or spec.startswith("/dev/video"):
        return "camera"
    if os.path.exists(os.path.expanduser(spec)):
        return "file"
    if YTDLP_HOSTS.search(spec):
        return "ytdlp"
    return "stream"


class LiveSource:
    """
    Reads frames from one source on a background thread.

    The thread keeps only the newest frame. It paces playback by each frame's
    timestamp, so files and buffered streams play at normal speed, and skips
    frames when it falls behind so live sources stay live. When the source fails
    or ends it reconnects with backoff (re-resolving YouTube links, which expire).
    """

    def __init__(self, spec):
        """
        Constructor

        Args:
            spec (str): Camera number/path, file path, or URL
        """
        self.spec = spec.strip()
        if "://" in self.spec:
            # zsh escapes ? and = when a URL is pasted, and inside quotes the
            # backslashes survive (watch\?v\=...); URLs never need them
            self.spec = self.spec.replace("\\", "")
        self.kind = classify(self.spec)
        self.status = "CONNECTING"  # Shown on the sign while there's no picture
        self.frame_id = 0  # Increases each time a new frame is available

        self._frame = None
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._cap = None
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def latest(self):
        """
        Get the newest frame.

        Returns:
            tuple: (frame_id, BGR frame or None)
        """
        with self._lock:
            return self.frame_id, self._frame

    def close(self):
        """Stop the reader thread and release the source"""
        self._stop.set()
        self._thread.join(timeout=2)
        if self._cap is not None:
            self._cap.release()

    def _open(self):
        """
        Open the source with OpenCV.

        Returns:
            cv2.VideoCapture: An opened capture

        Raises:
            SourceError: If the source can't be opened
        """
        if self.kind == "camera":
            dev = find_camera() if self.spec == "camera" else self.spec
            if dev is None:
                raise SourceError("NO CAMERA")
            dev = int(dev) if str(dev).isdigit() else dev
            cap = cv2.VideoCapture(dev, cv2.CAP_V4L2)
            # Ask for a small frame; most webcams support 320x240 and it saves
            # the Pi from decoding a full HD picture just to shrink it to 48x48
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, 320)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 240)
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        else:
            url = os.path.expanduser(self.spec)
            if self.kind == "ytdlp":
                url = self._resolve_ytdlp()
            cap = cv2.VideoCapture(url, cv2.CAP_FFMPEG)

        if not cap.isOpened():
            cap.release()
            raise SourceError("NO SIGNAL")
        return cap

    def _resolve_ytdlp(self):
        """
        Use yt-dlp to turn a page link into a direct, low-resolution stream URL.

        Returns:
            str: Direct stream URL

        Raises:
            SourceError: If yt-dlp is missing or can't find a stream
        """
        cmd = ytdlp_command()
        if cmd is None:
            raise SourceError("NO YT-DLP")
        try:
            result = subprocess.run(
                cmd + YTDLP_ARGS + [self.spec],
                capture_output=True,
                text=True,
                timeout=60,
            )
        except subprocess.TimeoutExpired:
            raise SourceError("NO SIGNAL")
        urls = result.stdout.split()
        if result.returncode != 0 or not urls:
            logger.error(f"yt-dlp failed: {result.stderr.strip()[-300:]}")
            raise SourceError("NO SIGNAL")
        # With a video-only format yt-dlp prints a single URL
        return urls[0]

    def _run(self):
        """Reader thread: connect, read, and reconnect with backoff forever"""
        backoff = 5
        while not self._stop.is_set():
            try:
                self.status = "CONNECTING"
                self._cap = self._open()
                logger.info(f"Opened {self.kind} source {self.spec}")
                if self._read_loop():
                    backoff = 5  # Got frames, so the next failure starts fresh
                self.status = "NO SIGNAL"
            except SourceError as err:
                self.status = str(err)
                logger.error(f"Live source {self.spec}: {err}")
            except Exception:  # Never let the thread die; just retry
                self.status = "NO SIGNAL"
                logger.exception("Live source crashed")
            finally:
                if self._cap is not None:
                    self._cap.release()
                    self._cap = None

            with self._lock:
                self._frame = None
            # Wait before retrying, waking early if the demo is closing
            self._stop.wait(backoff)
            backoff = min(backoff * 2, 30)

    def _read_loop(self):
        """
        Read frames until the source ends or fails.

        Returns:
            bool: True if at least one frame was read
        """
        cap = self._cap
        paced = self.kind != "camera"  # Cameras deliver frames in real time
        fps = cap.get(cv2.CAP_PROP_FPS)
        frame_period = 1 / fps if 1 <= fps <= 120 else 1 / 30
        clock = _PtsClock(frame_period)
        got_any = False

        while not self._stop.is_set():
            ok, frame = cap.read()
            if not ok or frame is None:
                if self.kind == "file" and got_any:
                    # Loop local files instead of showing NO SIGNAL
                    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                    clock = _PtsClock(frame_period)
                    continue
                return got_any

            if paced:
                # Wait until this frame is due so playback runs at normal speed
                ahead = clock.ahead(cap.get(cv2.CAP_PROP_POS_MSEC) / 1000)
                if ahead > 0:
                    self._stop.wait(ahead)

            got_any = True
            self.status = "LIVE"
            with self._lock:
                self._frame = frame
                self.frame_id += 1

            # Behind real time (slow decode, or a burst of buffered stream
            # segments)? Skip frames without decoding until caught up.
            if paced:
                while clock.ahead(None) < -MAX_LAG_SECONDS:
                    if not cap.grab():
                        break
                    clock.ahead(cap.get(cv2.CAP_PROP_POS_MSEC) / 1000)
        return got_any


class _PtsClock:
    """Maps frame timestamps onto the wall clock to pace playback"""

    def __init__(self, frame_period):
        """
        Constructor

        Args:
            frame_period (float): Seconds per frame, used when timestamps are missing
        """
        self.frame_period = frame_period
        self.start_wall = None  # Wall-clock time that matches start_pts
        self.start_pts = None
        self.pts = None  # Timestamp of the most recent frame

    def ahead(self, pts):
        """
        Record a frame's timestamp and say how early it is.

        Args:
            pts (float | None): Frame timestamp in seconds, or None to just
                re-check the most recent frame against the clock

        Returns:
            float: Seconds until the frame is due (negative means late)
        """
        if pts is not None:
            # Some streams don't report timestamps; assume a steady frame rate
            if self.pts is not None and pts <= self.pts:
                pts = self.pts + self.frame_period
            self.pts = pts
        now = time.monotonic()
        if self.start_wall is None:
            self.start_wall, self.start_pts = now, self.pts
            return 0.0
        ahead = (self.pts - self.start_pts) - (now - self.start_wall)
        if ahead > 2:
            # Timestamp jumped forward (stream discontinuity): re-anchor
            self.start_wall, self.start_pts = now, self.pts
            return 0.0
        return ahead
