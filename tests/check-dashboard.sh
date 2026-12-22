#!/bin/bash
# Start an isolated, loopback-only instance in the same process environment as the harness.
set -eu
cd "$(dirname "$0")/.."
export BT_DATA="$(mktemp -d)"
port="${BT_TEST_PORT:-18749}"
python -m uvicorn server.app:app --host 127.0.0.1 --port "$port" >"$BT_DATA/test-server.log" 2>&1 &
pid=$!
cleanup() {
  kill "$pid" 2>/dev/null || true
  wait "$pid" 2>/dev/null || true
  rm -rf "$BT_DATA"
}
trap cleanup EXIT
for ((i=0;i<120;i++)); do
  if ! kill -0 "$pid" 2>/dev/null; then cat "$BT_DATA/test-server.log"; exit 1; fi
  if grep -q "Uvicorn running on" "$BT_DATA/test-server.log"; then break; fi
  sleep .15
done
grep -q "Uvicorn running on" "$BT_DATA/test-server.log" || exit 1
node tests/command_dom.cjs "http://127.0.0.1:$port"
