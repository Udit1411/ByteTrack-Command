#!/bin/bash
set -eu
cd "$(dirname "$0")"
mkdir -p data models
docker compose -f compose.yaml -f compose.core.yaml up --build -d
echo "http://localhost:8001/command/ (simulation only; real-video dependencies omitted)"
if command -v open >/dev/null 2>&1; then open http://localhost:8001/command/; fi
