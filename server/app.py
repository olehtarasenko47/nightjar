"""FastAPI app: GET / (web/index.html), /static, WS /ws, POST /cmd."""
import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Body, FastAPI, HTTPException, WebSocket, WebSocketDisconnect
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
            await sock.receive_text()   # ignore client chatter; detects disconnect
    except WebSocketDisconnect:
        pass
    finally:
        runner.clients.pop(sock, None)


@app.get("/health")
def health():
    return runner.health()


@app.post("/cmd")
def cmd(body: dict = Body(...)):
    try:
        return runner.command(body)
    except CmdError as e:
        raise HTTPException(status_code=400, detail=str(e))


# Mounted last so /ws, /cmd and the explicit routes win; serves index.html's relative links.
app.mount("/", StaticFiles(directory=WEB, html=True), name="root")
