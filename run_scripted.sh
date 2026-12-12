#!/usr/bin/env bash
# Start NIGHTJAR (scripted launch) and open the browser. Works from any directory.
# Python: ../.venv, then ./.venv, then python3. Port: $PORT (default 8000).
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT" || exit 1
PORT="${PORT:-8000}"
URL="http://localhost:$PORT"
PY=python3
for c in "$ROOT/../.venv/bin/python" "$ROOT/.venv/bin/python"; do
  [ -x "$c" ] && { PY="$c"; break; }
done
"$PY" -c "import fastapi, uvicorn" 2>/dev/null || {
  echo "fastapi/uvicorn not found for $PY. Run: python3 -m venv .venv && .venv/bin/pip install -r requirements.txt" >&2
  exit 1
}
"$PY" - "$PORT" <<'PYEOF' || {
import socket, sys
s = socket.socket()
s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)   # same as uvicorn: ignore TIME_WAIT
try:
    s.bind(("127.0.0.1", int(sys.argv[1])))
except OSError:
    sys.exit(1)
PYEOF
  echo "Port $PORT is already in use. Is NIGHTJAR already running? Check $URL/health, stop it, or run: PORT=9000 ./run_scripted.sh (or run_user.sh)" >&2
  exit 1
}
opener=""
for o in xdg-open open; do command -v "$o" >/dev/null 2>&1 && { opener="$o"; break; }; done
echo "NIGHTJAR: $URL  (python: $PY)"
[ -n "$opener" ] && (sleep 1.5; "$opener" "$URL" >/dev/null 2>&1) &
[ -z "$opener" ] && echo "No xdg-open/open found: open the URL above in a browser."
echo "scripted: the full scenario runs by itself"
exec "$PY" -m uvicorn server.app:app --port "$PORT"
