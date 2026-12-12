#!/usr/bin/env bash
# Start NIGHTJAR on :8000 and open the browser.
cd "$(dirname "$0")"
PY=python3; [ -x .venv/bin/python ] && PY=.venv/bin/python
(sleep 1.5; xdg-open http://localhost:8000 2>/dev/null || open http://localhost:8000 2>/dev/null) &
exec "$PY" -m uvicorn server.app:app --port 8000
