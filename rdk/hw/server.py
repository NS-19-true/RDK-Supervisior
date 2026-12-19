"""═══ THE HARDWARE SUPERVISOR'S WEB APP (port 8001) ═════════════════════
What it is:  `rdk hardware`: the page at http://127.0.0.1:8001 for testing
             with a real ESP32 on USB. The simulator dashboard (port 8000)
             is a different app and isn't touched.
Main calls:  POST /api/session             start (name)
             POST /api/code                "I've uploaded this code"
             POST /api/calibrate/{white|black}
             GET  /api/answer/{mistake_id} show the answer to a hint
             POST /api/session/end
             POST /api/fake                only with --fake: move the line, loosen wires
"""
from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path

from fastapi import Body, FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from .. import config
from .session import HwSupervisor

WEB = Path(__file__).resolve().parent.parent / "web"
app = FastAPI(title="RDK hardware")
app.mount("/static", StaticFiles(directory=WEB), name="static")

_clients: set[asyncio.Queue] = set()
_loop: asyncio.AbstractEventLoop | None = None
sup: HwSupervisor | None = None


@app.middleware("http")
async def _no_cache(request: Request, call_next):
    resp = await call_next(request)
    if request.url.path == "/" or request.url.path.startswith("/static/"):
        resp.headers["Cache-Control"] = "no-cache"
    return resp


def broadcast(msg: dict) -> None:
    if not _loop:
        return
    data = json.dumps(msg, default=str)
    for q in list(_clients):
        _loop.call_soon_threadsafe(_put, q, data, msg.get("type") == "frame")


def _put(q: asyncio.Queue, data: str, droppable: bool) -> None:
    if q.qsize() < (40 if droppable else 500):
        q.put_nowait(data)


@app.on_event("startup")
async def _startup() -> None:
    global _loop
    _loop = asyncio.get_running_loop()


def _sup() -> HwSupervisor:
    assert sup is not None
    return sup


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return (WEB / "hw.html").read_text()


@app.get("/api/events")
async def events() -> StreamingResponse:
    q: asyncio.Queue = asyncio.Queue()
    _clients.add(q)

    async def gen():
        try:
            yield "retry: 1500\n\n"
            while True:
                try:
                    yield f"data: {await asyncio.wait_for(q.get(), timeout=15)}\n\n"
                except asyncio.TimeoutError:
                    yield ": keep-alive\n\n"
        finally:
            _clients.discard(q)

    return StreamingResponse(gen(), media_type="text/event-stream")


@app.get("/api/state")
def state() -> dict:
    return _sup().status()


@app.post("/api/session")
def start_session(body: dict = Body(...)) -> dict:
    name = (body.get("name") or "").strip()
    if not name:
        raise HTTPException(400, "name is required")
    return _sup().start_session(name)


@app.post("/api/code")
def uploaded(body: dict = Body(...)) -> dict:
    try:
        return _sup().uploaded(body.get("source", ""))
    except RuntimeError as e:
        raise HTTPException(400, str(e))


@app.post("/api/code/reset")
def reset_code() -> dict:
    return {"source": _sup().reset_code()}


@app.post("/api/calibrate/{which}")
def calibrate(which: str) -> dict:
    if which not in ("white", "black"):
        raise HTTPException(404)
    try:
        return _sup().calibrate(which)
    except RuntimeError as e:
        raise HTTPException(400, str(e))


@app.get("/api/answer/{mid}")
def answer(mid: int) -> dict:
    a = _sup().open_answer(mid)
    if a is None:
        raise HTTPException(404)
    return {"answer": a}


@app.post("/api/session/end")
def end_session() -> dict:
    try:
        return _sup().end_session()
    except RuntimeError as e:
        raise HTTPException(400, str(e))


@app.post("/api/fake")
def fake(body: dict = Body(...)) -> dict:
    s = _sup()
    if not s.fake:
        raise HTTPException(404, "only with rdk hardware --fake")
    s.fake.set(line=body.get("line"), auto=body.get("auto"), loose=body.get("loose"), dead=body.get("dead"))
    return {"ok": True}


def main(host: str = "127.0.0.1", port: int = 8001, serial_path: str | None = None, fake: bool = False,
         data: str | None = None) -> None:
    global sup
    import uvicorn

    d = Path(data or os.environ.get("RDK_HW_DATA", config.ROOT / "data-hw"))
    sup = HwSupervisor(d, broadcast, serial_path, fake)
    sup.start()
    print(f"RDK hardware supervisor: http://{host}:{port}")
    print(f"Project: IR sensors → servo · data in {d}")
    print("ESP32: " + ("pretend board (--fake)" if fake else serial_path or "looking for it on USB…"))
    uvicorn.run(app, host=host, port=port, log_level="warning")
