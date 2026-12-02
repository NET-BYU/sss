#!/usr/bin/env bash
# Installs (or updates) yt-dlp for the live demo, into the same Python
# environment that runs the SSS, and downloads the person model. YouTube
# changes often, so re-run this whenever YouTube links stop working.
#
# Usage, from the sss directory:  ./demos/live/setup.sh
set -euo pipefail

cd "$(dirname "$0")/../.."

# Use the SSS virtual environment if there is one, otherwise the current python3
for venv in .venv venv; do
    if [ -x "$venv/bin/python" ]; then
        PYTHON="$venv/bin/python"
        break
    fi
done
PYTHON="${PYTHON:-python3}"

echo "Installing yt-dlp with $PYTHON"
"$PYTHON" -m pip install --upgrade yt-dlp
"$PYTHON" -m yt_dlp --version

# Person model for PEOPLE (hide the background): OpenCV's PP-HumanSeg, ~6 MB
MODEL=demos/live/models/human_segmentation_pphumanseg_2023mar.onnx
if [ ! -s "$MODEL" ]; then
    echo "Downloading the person model"
    mkdir -p "$(dirname "$MODEL")"
    curl -fL -o "$MODEL.part" \
        "https://github.com/opencv/opencv_zoo/raw/main/models/human_segmentation_pphumanseg/human_segmentation_pphumanseg_2023mar.onnx"
    mv "$MODEL.part" "$MODEL"
fi

# OpenCV reads the streams through ffmpeg; the command-line tool is handy for
# checking a stream by hand
if ! command -v ffmpeg >/dev/null; then
    echo "Note: ffmpeg is not installed (sudo apt install ffmpeg) - not required, but useful for debugging"
fi
