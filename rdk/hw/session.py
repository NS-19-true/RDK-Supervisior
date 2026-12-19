"""═══ THE HARDWARE SESSION ══════════════════════════════════════════════
What it is:  glue between the USB link, the project's checks and the error
             log. Every line from the ESP32 goes to the project; five times
             a second it looks for mistakes. A new mistake is said once and
             logged; one that a look covers but no longer shows is fixed.
Separate:    its own data folder (data-hw/ by default), so the simulator
             dashboard on port 8000 is untouched.
"""
from __future__ import annotations

import collections
import threading
import time
from pathlib import Path
from typing import Callable

from .. import config
from ..protocol import ProtocolError, parse_line
from ..store import Store
from .irservo import IrServo
from .link import SerialLink

STARTER = config.PROJECTS_DIR / "ir_servo.cpp"


class HwSupervisor:
    def __init__(self, data: Path, broadcast: Callable[[dict], None], serial_path: str | None = None,
                 fake: bool = False) -> None:
        self.data = data
        (data / "workspace").mkdir(parents=True, exist_ok=True)
        self.broadcast = broadcast
        self.store = Store(data / "rdk.sqlite")
        self.proj = IrServo(data / "calibration.json")
        self.lock = threading.RLock()
        self.student: dict | None = None
        self.session_id: int | None = None
        self.open: dict[str, dict] = {}                  # finding id -> {finding, since, mistake_id}
        self.serial = collections.deque(maxlen=300)
        self.fake = None
        if fake:
            from .fake_esp import FakeEsp
            self.fake = FakeEsp()
            self.fake.flash(STARTER.read_text())        # the board starts with the starter flashed
            serial_path = self.fake.path
        self.link = SerialLink(self._line, self._status, serial_path)
        self.uploaded_at: float | None = None

    def start(self) -> None:
        self.link.start()
        threading.Thread(target=self._loop, daemon=True, name="rdk-hw-look").start()

    # ═══ FROM THE ESP32 ════════════════════════════════════════════════
    def _line(self, line: str) -> None:
        now = time.monotonic()
        self.serial.append(line)
        try:
            ev = parse_line(line, now)
        except ProtocolError as e:
            self.serial.append(f"(!) {e}")
            return
        with self.lock:
            self.proj.feed(ev, now)
        if ev.kind in ("TEXT", "HELLO", "SERVO"):
            self.broadcast({"type": "serial", "line": line})
        if ev.kind == "HELLO" and self.session_id:
            self.store.log_event(self.session_id, "board_hello", ev.fields)

    def _status(self, connected: bool, port: str | None, note: str) -> None:
        self.broadcast({"type": "link", **self.link_status()})
        if self.session_id:
            self.store.log_event(self.session_id, "link", {"connected": connected, "port": port})

    def link_status(self) -> dict:
        return {"connected": self.link.connected, "port": self.link.port, "note": self.link.note,
                "fake": bool(self.fake)}

    def _loop(self) -> None:
        n = 0
        while True:
            time.sleep(0.1)
            now = time.monotonic()
            with self.lock:
                f = self.proj.frame(now)
                f["link"] = self.link_status()
                self.broadcast(f)
                n += 1
                if n % 2 == 0 and self.session_id:
                    found, covers = self.proj.look(now)
                    self._report(found, covers)

    # ═══ MISTAKES ═════════════════════════════════════════════════════
    def _report(self, found, covers: set[str]) -> None:
        now = time.time()
        ids = {f.id for f in found}
        for fid in list(self.open):
            if fid in ids or fid not in covers:
                continue
            rec = self.open.pop(fid)
            took = now - rec["since"]
            self.store.update_mistake(rec["mistake_id"], fixed_at=now, time_to_fix_s=took)
            self.store.log_event(self.session_id, "mistake_fixed", {"mistake_id": rec["mistake_id"], "s": took})
            f = rec["finding"]
            text = (f"That did it — {f['fn']}() now does what its GOAL says." if fid.startswith("code:angle") and f["fn"]
                    else f"That did it — “{f['title']}” is solved.")
            self.broadcast({"type": "say", "kind": "ok", "text": text, "fixed_id": fid,
                            "mistake_id": rec["mistake_id"], "took_s": round(took), "project": self.proj.project})
        for f in found:
            if f.id in self.open:
                continue
            fn = self.proj.sk.functions.get(f.fn) if (f.fn and self.proj.sk) else None
            mid = self.store.record_mistake(
                student_id=self.student["id"], session_id=self.session_id,
                fingerprint=f"{self.proj.project}:{f.id}", rule=f.id, kind=f.kind, concept=f.concept, fn=f.fn,
                channel=self.proj.project, line=f.line, comment=fn.goal if fn else None,
                code=fn.body if fn else None, evidence=f.title, hint_question=f.text, hint_answer=f.answer,
                hint_source="robot", first_seen_at=now,
                seen_before=int(self.store.seen_before(self.student["id"], self.session_id, f.id, f.concept)),
                source="hardware")
            self.open[f.id] = {"finding": f.to_dict(), "since": now, "mistake_id": mid}
            self.store.log_event(self.session_id, "mistake_recorded", {"mistake_id": mid, "rule": f.id})
            self.broadcast({"type": "say", "kind": f.kind, "text": f.text, "title": f.title, "id": f.id,
                            "mistake_id": mid, "suspects": f.suspects, "line": f.line,
                            "has_answer": bool(f.answer), "project": self.proj.project})

    def open_answer(self, mistake_id: int) -> str | None:
        m = self.store.mistake(mistake_id)
        if not m:
            return None
        if not m["answer_opened"]:
            self.store.update_mistake(mistake_id, answer_opened=1, answer_opened_at=time.time())
            self.store.log_event(self.session_id, "answer_opened", {"mistake_id": mistake_id})
        return m["hint_answer"]

    # ═══ SESSION ══════════════════════════════════════════════════════
    def code_path(self) -> Path:
        name = "".join(c for c in (self.student or {}).get("name", "x") if c.isalnum()) or "x"
        return self.data / "workspace" / f"{name}_ir_servo.cpp"

    def start_session(self, name: str) -> dict:
        with self.lock:
            if self.session_id:
                self.store.end_session(self.session_id)
            self.student = self.store.get_or_create_student(name)
            self.session_id = self.store.start_session(self.student["id"], kind="hardware")
            self.open = {}
            p = self.code_path()
            if not p.exists():
                p.write_text(STARTER.read_text())
            self.proj.set_code(p.read_text())
            self.uploaded_at = None
            self.store.log_event(self.session_id, "hw_session", {"project": self.proj.project})
            return self.status()

    def uploaded(self, source: str) -> dict:
        """The student flashed this code with the Arduino IDE."""
        with self.lock:
            if not self.session_id:
                raise RuntimeError("start a session first")
            self.code_path().write_text(source)
            self.proj.set_code(source)
            self.uploaded_at = time.time()
            self.store.log_event(self.session_id, "code_uploaded", {"chars": len(source)})
            if self.fake:
                self.fake.flash(source)
            return {"goals": [{"fn": f.name, "goal": f.goal, "line": f.line} for f in self.proj.sk.goals]}

    def reset_code(self) -> str:
        src = STARTER.read_text()
        if self.session_id:
            self.code_path().write_text(src)
        return src

    def calibrate(self, which: str) -> dict:
        with self.lock:
            raw = self.proj.calibrate(which)
            if self.session_id:
                self.store.log_event(self.session_id, "calibrate", {which: raw})
            return {"which": which, "raw": raw, "calibrated": self.proj.calibrated,
                    "white_level": self.proj.white_level()}

    def end_session(self) -> dict:
        with self.lock:
            if not self.session_id:
                raise RuntimeError("no session running")
            sid = self.session_id
            self.store.end_session(sid)
            rows = self.store.session_mistakes(sid)
            self.session_id, self.open = None, {}
            return {"session_id": sid, "student": self.student["name"],
                    "mistakes": [{k: r[k] for k in ("rule", "kind", "concept", "evidence", "fixed_at",
                                                     "time_to_fix_s", "answer_opened", "seen_before")} for r in rows]}

    def status(self) -> dict:
        return {"student": self.student["name"] if self.student and self.session_id else None,
                "session_id": self.session_id, "project": self.proj.project, "title": self.proj.title,
                "open": [{**r["finding"], "mistake_id": r["mistake_id"]} for r in self.open.values()],
                "code": self.code_path().read_text() if self.session_id else STARTER.read_text(),
                "uploaded": self.uploaded_at is not None,
                "goals": [{"fn": f.name, "goal": f.goal, "line": f.line} for f in self.proj.sk.goals] if self.proj.sk else [],
                "link": self.link_status(), "serial": list(self.serial)[-80:]}
