#!/bin/bash
set -eu
cd "$(dirname "$0")"
mkdir -p data models
if ! command -v ffmpeg >/dev/null || ! command -v ffprobe >/dev/null; then
  echo "Install FFmpeg first (on Mac: brew install ffmpeg)."
  exit 1
fi
"${PYTHON:-python3.11}" -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements-ml.txt
if [ -f models/yolo11n.pt ] && [ -z "${BT_MODEL:-}" ]; then export BT_MODEL="$PWD/models/yolo11n.pt"; fi
exec python -m uvicorn server.app:app --host 127.0.0.1 --port 8001
