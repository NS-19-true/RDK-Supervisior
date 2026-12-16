"""═══ THE DASHBOARD SERVER ══════════════════════════════════════════════
What it is:  the local web app at http://127.0.0.1:8000 — one screen with
             the robot (World / Wiring views), the student's code and the
             robot's messages. Live updates go to the browser as
             server-sent events (/api/events).
Main calls:  POST /api/session      start a session (name, optional email)
             POST /api/project/{p}  switch project: car, lf, bal
             POST /api/code         the student edited (robot goes quiet)
             POST /api/run          compile + run what is on screen
             POST /api/bench        unplug wires / change the battery
             POST /api/session/end  end, build the report + challenge, email it
             POST /api/challenge/{id}/start   do a revision challenge
"""
from __future__ import annotations

import asyncio
import json
import threading
from pathlib import Path

from fastapi import Body, FastAPI, HTTPException
from fastapi.responses import FileResponse, HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from . import config, llm
from .revision import run_revision
from .session import Supervisor
from .store import Store
from .wiring import kit_wires
from .world import TRACK

WEB = Path(__file__).parent / "web"

app = FastAPI(title="RDK Supervisor")
app.mount("/static", StaticFiles(directory=WEB), name="static")


@app.middleware("http")
async def _always_fresh(request, call_next):
    """Make the browser re-check the page and its scripts every time, so an
    updated RDK shows up without clearing the browser's cache."""
    response = await call_next(request)
    if request.url.path == "/" or request.url.path.startswith("/static/"):
        response.headers["Cache-Control"] = "no-cache"
    return response

_clients: set[asyncio.Queue] = set()
_loop: asyncio.AbstractEventLoop | None = None


def broadcast(msg: dict) -> None:
    if not _loop:
        return
    data = json.dumps(msg, default=str)
    for q in list(_clients):
        _loop.call_soon_threadsafe(_put, q, data, msg.get("type") == "frame")


def _put(q: asyncio.Queue, data: str, droppable: bool) -> None:
    if q.qsize() < (60 if droppable else 500):   # a slow browser skips frames, never messages
        q.put_nowait(data)


store = Store()
sup = Supervisor(store, broadcast)
_revision_lock = threading.Lock()


@app.on_event("startup")
async def _startup() -> None:
    global _loop
    _loop = asyncio.get_running_loop()
    config.ensure_dirs()


def _need_session() -> None:
    if not sup.session_id:
        raise HTTPException(400, "start a session first")


def _public_challenge(ch: dict | None) -> dict | None:
    """A challenge as the browser may see it: no answers."""
    if not ch:
        return None
    spec = dict(ch["spec"])
    spec["blanks"] = [{k: v for k, v in b.items() if k != "answer"} for b in spec.get("blanks", [])]
    spec["wiring"] = [{k: v for k, v in q.items() if k != "accept"} for q in spec.get("wiring", [])]
    return {**ch, "spec": spec}


def _status() -> dict:
    s = sup.status()
    s["challenge"] = _public_challenge(s["challenge"])
    return s


# ═══ PAGE AND LIVE EVENTS ══════════════════════════════════════════════
@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return (WEB / "index.html").read_text()


@app.get("/api/events")
async def events() -> StreamingResponse:
    q: asyncio.Queue = asyncio.Queue()
    _clients.add(q)

    async def gen():
        try:
            yield "retry: 1500\n\n"
            while True:
                try:
                    data = await asyncio.wait_for(q.get(), timeout=15)
                    yield f"data: {data}\n\n"
                except asyncio.TimeoutError:
                    yield ": keep-alive\n\n"
        finally:
            _clients.discard(q)

    return StreamingResponse(gen(), media_type="text/event-stream")


@app.get("/api/state")
def state() -> dict:
    pending = store.pending_challenge(sup.student["id"]) if sup.student else None
    return {"session": _status(), "llm": llm.status(),
            "projects": {k: v[0] for k, v in config.PROJECTS.items()},
            "wires": {p: kit_wires(p) for p in config.PROJECTS},
            "track": [[round(x, 1), round(y, 1)] for x, y in TRACK[::3]],
            "pending_challenge": _public_challenge(pending),
            "code": sup.sketch_path().read_text() if sup.session_id else None}


# ═══ SESSION ═══════════════════════════════════════════════════════════
@app.post("/api/session")
def start_session(body: dict = Body(...)) -> dict:
    name = (body.get("name") or "").strip()
    if not name:
        raise HTTPException(400, "name is required")
    sup.start_session(name, (body.get("email") or "").strip() or None)
    if body.get("next_session_at"):
        store.update_student(sup.student["id"], next_session_at=float(body["next_session_at"]))
    return {"session": _status(), "code": sup.sketch_path().read_text(),
            "pending_challenge": _public_challenge(store.pending_challenge(sup.student["id"]))}


@app.post("/api/session/end")
def end_session(body: dict = Body(default={})) -> dict:
    _need_session()
    student_id = sup.student["id"]
    if body.get("next_session_at"):
        store.update_student(student_id, next_session_at=float(body["next_session_at"]))
    ended = sup.end_session()
    with _revision_lock:
        r = run_revision(store, student_id, send=body.get("send", True))
    broadcast({"type": "status", **_status()})
    return {"mistakes": [{k: m[k] for k in ("id", "kind", "concept", "evidence", "channel", "fixed_at",
                                            "time_to_fix_s", "answer_opened", "source")}
                         for m in ended["mistakes"]],
            "report_id": r["report_id"], "email_status": r["email_status"],
            "challenge": _public_challenge(r["challenge"]), "summary": r["summary"]}


# ═══ PROJECTS AND CODE ═════════════════════════════════════════════════
@app.post("/api/project/{project}")
def project(project: str) -> dict:
    _need_session()
    if project not in config.PROJECTS:
        raise HTTPException(404, "no such project")
    r = sup.select_project(project)
    return {"session": _status(), "code": r["code"]}


@app.post("/api/code")
def code_edited(body: dict = Body(...)) -> dict:
    _need_session()
    sup.edited(body["code"])
    return {"stale": sup.stale}


@app.post("/api/code/reset")
def code_reset() -> dict:
    _need_session()
    code = sup.starter()
    sup.edited(code)
    return {"code": code}


@app.post("/api/run")
def run(body: dict = Body(...)) -> dict:
    _need_session()
    r = sup.run(body["code"])
    return {**r, "session": _status()}


@app.post("/api/stop")
def stop() -> dict:
    sup.stop()
    broadcast({"type": "status", **_status()})
    return {"session": _status()}


@app.post("/api/bench")
def bench(body: dict = Body(...)) -> dict:
    _need_session()
    return sup.set_bench(body)


@app.post("/api/answer/{mistake_id}")
def open_answer(mistake_id: int) -> dict:
    return {"answer": sup.open_answer(mistake_id)}


# ═══ REVISION ══════════════════════════════════════════════════════════
@app.post("/api/challenge/{cid}/start")
def start_challenge(cid: int) -> dict:
    ch = store.challenge(cid)
    if not ch or not sup.student or ch["student_id"] != sup.student["id"]:
        raise HTTPException(404, "challenge not found")
    sup.start_session(sup.student["name"], challenge_id=cid)
    return {"session": _status(), "code": sup.sketch_path().read_text()}


@app.post("/api/challenge/wiring")
def challenge_wiring(body: dict = Body(...)) -> dict:
    try:
        return sup.answer_wiring(body["id"], body.get("answer", ""))
    except RuntimeError as e:
        raise HTTPException(400, str(e))


@app.get("/api/report/{rid}", response_class=HTMLResponse)
def report_html(rid: int):
    r = store.report(rid)
    if not r:
        raise HTTPException(404)
    return FileResponse(r["html_path"], media_type="text/html")


def main(host: str = "127.0.0.1", port: int = 8000) -> None:
    import uvicorn

    print(f"RDK dashboard: http://{host}:{port}   (AI: {llm.status()['mode']})")
    print(f"Running the code in: {Path(__file__).parent.parent}")
    uvicorn.run(app, host=host, port=port, log_level="warning")


if __name__ == "__main__":
    main()
