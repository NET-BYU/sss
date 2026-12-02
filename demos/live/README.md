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

The demo crops the center square of the picture and only runs when started; it
is not part of the kiosk rotation.

## Controls

| Button       | Action                                            |
| ------------ | ------------------------------------------------- |
| Up / Down    | Picture mode: GRAY, CONTRAST, EDGES, INVERT       |
| Primary      | Freeze / unfreeze the picture                     |

## How it works

- A background thread reads the source and keeps only the newest frame. It
  paces playback by each frame's timestamp and skips frames when it falls more
  than half a second behind, so live sources stay live.
- yt-dlp picks the smallest H.264 stream at or below 240p: the sign is only
  48x48, and the Pi decodes H.264 cheaply.
- If the source fails or ends, the sign shows `NO SIGNAL` (or `NO CAMERA`,
  `NO YT-DLP`) and keeps retrying in the background, backing off from 5 to 30
  seconds. YouTube links are re-resolved on each retry since they expire.
- Each pixel is half a seven-segment digit. Lighting 0-4 of its sides gives
  five shades; GRAY mode dithers between them, EDGES mode lights the sides that
  match each edge's direction.
