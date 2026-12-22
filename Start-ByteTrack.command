#!/bin/bash
set -eu
cd "$(dirname "$0")"
if ! command -v docker >/dev/null 2>&1; then
  echo "Docker Desktop is required. Alternatively, run ./run-native.sh with Python 3.11 and FFmpeg."
  exit 1
fi
if ! docker info >/dev/null 2>&1; then
  echo "Start Docker Desktop and wait for it to finish starting, then run this file again."
  exit 1
fi
mkdir -p data models
if [ -f models/yolo11n.pt ] && [ -z "${BT_MODEL:-}" ]; then
  export BT_MODEL=/app/models/yolo11n.pt
fi
docker compose up --build -d
echo "ByteTrack Command: http://localhost:8001/command/"
if command -v open >/dev/null 2>&1; then open http://localhost:8001/command/; fi
docker compose logs -f
