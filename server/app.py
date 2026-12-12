"""FastAPI app: GET / (web/index.html), /static, WS /ws, POST /cmd."""
import asyncio
import json
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, WebSocket
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles

from server.runner import CmdError, Runner

WEB = Path(__file__).resolve().parent.parent / "web"
runner = Runner()


@asynccontextmanager
async def lifespan(app):
    task = asyncio.create_task(runner.loop())
    yield
    task.cancel()


app = FastAPI(lifespan=lifespan)
WEB.mkdir(exist_ok=True)
app.mount("/static", StaticFiles(directory=WEB), name="static")


@app.get("/")
def index():
    page = WEB / "index.html"
    if not page.is_file():
        return PlainTextResponse("web/index.html not built yet", status_code=404)
    return FileResponse(page)


@app.middleware("http")
async def no_store(request, call_next):
    resp = await call_next(request)
    resp.headers["Cache-Control"] = "no-store"
    return resp


@app.websocket("/ws")
async def ws(sock: WebSocket):
    await sock.accept()
    runner.clients[sock] = 0
    try:
        while True:
            msg = await sock.receive()      # any frame type; client chatter is ignored
            if msg["type"] == "websocket.disconnect":
                break
    except Exception:
        pass
    finally:
        runner.clients.pop(sock, None)


@app.get("/health")
def health():
    return runner.health()


MAX_BODY = 16384


@app.post("/cmd")
async def cmd(request: Request):
    """Runs on the event loop (not a worker thread), so commands never race the sim loop."""
    raw = await request.body()
    if len(raw) > MAX_BODY:
        raise HTTPException(status_code=413, detail=f"body over {MAX_BODY} bytes")
    try:
        body = json.loads(raw)
    except (ValueError, RecursionError):
        raise HTTPException(status_code=400, detail="body must be valid JSON")
    if not isinstance(body, dict):
        raise HTTPException(status_code=400, detail='body must be a JSON object like {"cmd": "go_dark"}')
    try:
        return runner.command(body)
    except CmdError as e:
        raise HTTPException(status_code=400, detail=str(e))


# Mounted last so /ws, /cmd and the explicit routes win; serves index.html's relative links.
app.mount("/", StaticFiles(directory=WEB, html=True), name="root")
