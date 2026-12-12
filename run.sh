#!/usr/bin/env bash
# Start NIGHTJAR and open the browser. Works from any directory.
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
opener=""
for o in xdg-open open; do command -v "$o" >/dev/null 2>&1 && { opener="$o"; break; }; done
echo "NIGHTJAR: $URL  (python: $PY)"
[ -n "$opener" ] && (sleep 1.5; "$opener" "$URL" >/dev/null 2>&1) &
[ -z "$opener" ] && echo "No xdg-open/open found: open the URL above in a browser."
exec "$PY" -m uvicorn server.app:app --port "$PORT"
