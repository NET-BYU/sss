# Live

Plays a live feed on the sign in real time: YouTube (live or regular videos), a
direct stream URL, a local video file, or a plugged-in camera.

## Setup

YouTube links need [yt-dlp](https://github.com/yt-dlp/yt-dlp). Install it into
the SSS Python environment from the `sss` directory:

```bash
./demos/live/setup.sh
```

Run it again whenever YouTube links stop working; YouTube changes often and
yt-dlp keeps up.

## Running

Set `SSS_LIVE_URL` to the source and start the demo:

```bash
SSS_LIVE_URL="https://www.youtube.com/@LofiGirl/live" python3 main.py demo live -s
```

Drop the `-s` to run on the sign (add `-n` for the new Pico hardware).

| `SSS_LIVE_URL`                         | Plays                                   |
| -------------------------------------- | --------------------------------------- |
| unset or `camera`                      | First plugged-in camera                 |
| `0`, `/dev/video0`                     | That camera                             |
| `~/clips/video.mp4`                    | A local file, on loop                   |
| `https://www.youtube.com/watch?v=...`  | A YouTube video or live stream (yt-dlp) |
| `https://.../stream.m3u8`, `rtsp://...` | Any stream ffmpeg can open             |

`SSS_LIVE_ZOOM` (1, 1.5, 2 or 3) sets the starting zoom. `SSS_LIVE_ROTATE`
(90, 180 or 270) rotates a sideways or upside-down source clockwise, and
`SSS_LIVE_MIRROR=1` or `0` flips it left-right; cameras are mirrored by default
so people in front of the sign see themselves like in a mirror. The demo only runs when
started; it is not part of the kiosk rotation.

## Controls

| Button       | Action                                            |
| ------------ | ------------------------------------------------- |
| Up / Down    | Picture mode (see below)                          |
| Left / Right | Zoom out / in: 1, 1.5, 2, 3                        |
| Primary      | Freeze / unfreeze the picture                     |

| Mode   | Shows                                                                 |
| ------ | --------------------------------------------------------------------- |
| SHAPES | The subject as solid shapes (default): the brightest ~40%, or the darkest when the background is bright |
| COLOR  | Like SHAPES, but colorful areas count as bright, so a red shirt on a brown wall stands out |
| DETAIL | All five shades with local contrast boost; busier but shows the most |
| INVERT | SHAPES for the darkest parts, for bright scenes or dark subjects      |

The sign only has 1,152 digits, so big, high-contrast, moving subjects read best.
Busy scenes usually look much better zoomed in.

## How it works

- A background thread reads the source and keeps only the newest frame. It
  paces playback by each frame's timestamp and skips frames when it falls more
  than half a second behind, so live sources stay live.
- yt-dlp picks the smallest H.264 stream at or below 240p: the sign is only
  48x48, and the Pi decodes H.264 cheaply.
- If the source fails or ends, the sign shows `NO SIGNAL` (or `NO CAMERA`,
  `NO YT-DLP`) and keeps retrying in the background, backing off from 5 to 30
  seconds. YouTube links are re-resolved on each retry since they expire.
- Each pixel is half a seven-segment digit, about 5/3 as wide as it is tall,
  so the sign is a 5:3 picture: the middle of the video is cropped to that
  shape (a 16:9 video loses only its edges). Black letterbox bars baked
  into a video (widescreen films) are detected and trimmed first.
- Scattered half-lit segments read as noise on the sign, so the shape modes
  only light the brightest parts, with thresholds that ease over time to avoid
  flicker.
