#!/bin/bash
# Run this exact source tree with a previously built local ByteTrack image.
set -eu
cd "$(dirname "$0")"
if ! command -v docker >/dev/null 2>&1 || ! docker info >/dev/null 2>&1; then
  echo "Start Docker Desktop first. For offline playback, open ByteTrack-Replay.html."
  exit 1
fi
image=""
for candidate in bytetrack-command-v4-bytetrack bytetrack-command-v3-bytetrack bytetrack-command-v2-bytetrack bytetrack-command-bytetrack; do
  if docker image inspect "$candidate" >/dev/null 2>&1; then image="$candidate"; break; fi
done
if [ -z "$image" ]; then
  echo "No compatible local Compose image found. Nothing downloaded. Open ByteTrack-Replay.html for offline review."
  exit 1
fi
mkdir -p data models
echo "Using local image $image. Leave this window open. Press Control-C to stop."
echo "Open http://127.0.0.1:8002/command/ after Uvicorn reports that startup is complete."
docker run --rm --init --pull=never --name bytetrack-command-v4-local \
  -p 127.0.0.1:8002:8000 -e BT_DATA=/app/data -e BT_DEVICE=cpu \
  -v "$PWD/server:/app/server:ro" -v "$PWD/command:/app/command:ro" \
  -v "$PWD/lab:/app/lab:ro" -v "$PWD/web:/app/web:ro" \
  -v "$PWD/data:/app/data" -v "$PWD/models:/app/models:ro" \
  "$image" python -B -m uvicorn server.app:app --host 0.0.0.0 --port 8000
