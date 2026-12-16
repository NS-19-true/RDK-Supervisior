"""═══ THE SUPERVISOR ════════════════════════════════════════════════════
What it is:  one coding session, from "Start session" to "End session".
It connects:  the student's code  -> simboard.py (compile and run)
              what happened       -> watchers.py (judge)
              findings            -> the robot talking + the error log (store.py)
Rules it keeps:
  • the robot is silent while the student edits: once the code on screen
    differs from what is running ("stale"), nothing is judged until Run;
  • a finding is said once; when a later look no longer shows it, the
    robot says it is fixed, and the error log records how long it took;
  • in a revision challenge it also decides when the challenge is passed.
"""
from __future__ import annotations

import hashlib
import re
import threading
import time
from pathlib import Path
from typing import Callable

from . import config
from .sketch import Sketch, blanks_left, read
from .simboard import SimBoard, compile_sketch, first_error
from .store import Store
from .watchers import Finding, Verdict, watch_bal, watch_car_hardware, watch_car_move, watch_lf
from .wiring import Bench

LF_CHALLENGE_S = 20.0       # a line-follower challenge passes after this long on the line


def _slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "student"


class Supervisor:
    def __init__(self, store: Store, broadcast: Callable[[dict], None]) -> None:
        self.store = store
        self.broadcast = broadcast
        self.lock = threading.RLock()
        self.student: dict | None = None
        self.session_id: int | None = None
        self.session_no = 0
        self.project = "car"
        self.challenge: dict | None = None
        self.challenge_progress: dict = {}
        self.run_id: int | None = None
        self.sketch: Sketch | None = None       # what is running
        self.stale = False                      # the code on screen differs from what is running
        self.run_at = 0.0
        self.active: dict[str, dict[str, dict]] = {p: {} for p in config.PROJECTS}
        self.benches = {p: Bench(p) for p in config.PROJECTS}
        self._serial: list[str] = []
        self._car_passed: set[str] = set()       # challenge: car moves seen matching their GOAL
        self.board = SimBoard(self._on_serial, self._on_events, self._on_frame)
        threading.Thread(target=self._ticker, daemon=True).start()

    # ═══ SESSIONS ══════════════════════════════════════════════════════
    def start_session(self, name: str, email: str | None = None, challenge_id: int | None = None) -> dict:
        with self.lock:
            self.stop()
            if self.session_id:
                self.store.end_session(self.session_id)
            self.student = self.store.get_or_create_student(name, email)
            kind = "challenge" if challenge_id else "practice"
            self.session_id = self.store.start_session(self.student["id"], kind, challenge_id)
            self.session_no = len(self.store.sessions(self.student["id"]))
            self.challenge = self.store.challenge(challenge_id) if challenge_id else None
            self.challenge_progress = {}
            self.active = {p: {} for p in config.PROJECTS}
            self.benches = {p: Bench(p) for p in config.PROJECTS}
            if self.challenge:
                self.project = self.challenge["spec"]["project"]
            self.store.log_event(self.session_id, "session_started", {"kind": kind, "challenge_id": challenge_id})
        self.broadcast({"type": "session", **self.status()})
        return self.status()

    def end_session(self) -> dict:
        with self.lock:
            self.stop()
            sid = self.session_id
            if sid:
                now = time.time()
                for recs in self.active.values():
                    for rec in recs.values():        # never fixed: it cost the rest of the session
                        self.store.update_mistake(rec["mistake_id"], time_to_fix_s=now - rec["since"])
                self.store.end_session(sid)
                self.store.log_event(sid, "session_ended", {})
            mistakes = self.store.session_mistakes(sid) if sid else []
            self.session_id = None
            self.challenge = None
        return {"session_id": sid, "mistakes": mistakes}

    def status(self) -> dict:
        return {"student": self.student, "session_id": self.session_id, "session_no": self.session_no,
                "project": self.project, "running": self.board.running, "stale": self.stale,
                "challenge": self.challenge, "challenge_progress": self.challenge_progress,
                "bench": self.benches[self.project].to_dict()}

    # ═══ THE STUDENT'S CODE ════════════════════════════════════════════
    def sketch_path(self, project: str | None = None) -> Path:
        project = project or self.project
        d = config.WORKSPACE_DIR / _slug(self.student["name"] if self.student else "guest")
        if self.challenge and project == self.challenge["spec"]["project"]:
            f = d / f"challenge-{self.challenge['id']}.cpp"
            starter = self.challenge["spec"]["sketch"]
        else:
            f = d / f"{project}.cpp"
            starter = config.PROJECTS[project][1].read_text()
        if not f.exists():
            d.mkdir(parents=True, exist_ok=True)
            f.write_text(starter)
        return f

    def starter(self, project: str | None = None) -> str:
        project = project or self.project
        if self.challenge and project == self.challenge["spec"]["project"]:
            return self.challenge["spec"]["sketch"]
        return config.PROJECTS[project][1].read_text()

    def select_project(self, project: str) -> dict:
        if project not in config.PROJECTS:
            raise ValueError("unknown project")
        with self.lock:
            self.stop()
            self.project = project
            self.board.set_bench(self.benches[project])
        return {**self.status(), "code": self.sketch_path().read_text()}

    def edited(self, code: str) -> None:
        """The student typed: save it, and stop judging until the next Run."""
        with self.lock:
            self.sketch_path().write_text(code)
            if self.board.running and self.sketch and code != self.sketch.source and not self.stale:
                self.stale = True
                self.broadcast({"type": "status", **self.status()})

    def run(self, code: str) -> dict:
        if not self.session_id:
            raise RuntimeError("start a session first")
        path = self.sketch_path()
        path.write_text(code)
        left = blanks_left(code)
        if left:
            return {"ok": False, "error": f"Replace every ___ with your code first ({left} left)."}
        build = compile_sketch(path)
        self.store.log_event(self.session_id, "build", {"ok": build.ok, "log": build.log[:2000]})
        if not build.ok:
            return {"ok": False, "error": first_error(build.log), "log": build.log}
        with self.lock:
            self.stop()
            self.sketch = read(code)
            self.stale = False
            self.run_at = time.time()
            self.run_id = self.store.start_run(self.session_id, f"sim:{self.project}",
                                               hashlib.sha1(code.encode()).hexdigest()[:12], "")
            self.challenge_progress["behaviour"] = False     # each upload has to show it again
            self._car_passed = set()
            self.board.set_bench(self.benches[self.project])
            self.board.start(build.binary, self.project)
            self.store.log_event(self.session_id, "run_started", {"run_id": self.run_id, "project": self.project})
        self.broadcast({"type": "status", **self.status()})
        return {"ok": True, "log": build.log}

    def stop(self) -> None:
        with self.lock:
            self.board.stop()
            if self.run_id:
                self.store.end_run(self.run_id)
                self.run_id = None
            self.stale = False

    def set_bench(self, d: dict) -> dict:
        with self.lock:
            bench = Bench.from_dict({**d, "project": self.project})
            self.benches[self.project] = bench
            self.board.set_bench(bench)
            w = self.board.world
            if w and w.project == "car":
                w.samples = []          # judge the hardware from now on, not from before the change
            if self.session_id:
                self.store.log_event(self.session_id, "bench_changed", bench.to_dict())
        return bench.to_dict()

    # ═══ WATCHING ══════════════════════════════════════════════════════
    def _on_events(self, events: list[str]) -> None:
        with self.lock:
            w, sk = self.board.world, self.sketch
            if not w or not sk or not self.session_id:
                return
            for ev in events:
                if self.stale:
                    if ev == "lost":
                        w.samples = []
                    continue
                if ev.startswith("move:"):
                    fn = ev[5:]
                    found, covers = watch_car_move(sk, fn, w.samples)
                    self._report(found, covers)
                    if self.challenge and covers(f"code:{fn}", {}) and not found:
                        self._car_passed.add(fn)
                    self._report(*watch_car_hardware(w.samples[-300:]))
                    self._grade("move")
                elif ev in ("lost", "look"):
                    settled = w.t - w.last_loss > 12
                    self._report(*watch_lf(sk, w.samples, ev == "lost", settled, self.run_at))
                    if ev == "lost":
                        w.samples = []
                    self._grade(ev)
                elif ev in ("fell", "steady"):
                    self._report(*watch_bal(sk, w.samples, ev == "fell"))
                    self._grade(ev)

    def _report(self, found: list[Finding], covers) -> None:
        """New findings are said once; open ones that a look covers but no
        longer shows are announced as fixed."""
        recs = self.active[self.project]
        now = time.time()
        for fid in list(recs):
            if any(f.id == fid for f in found) or not covers(fid, recs[fid]):
                continue
            rec = recs.pop(fid)
            took = now - rec["since"]
            self.store.update_mistake(rec["mistake_id"], fixed_at=now, time_to_fix_s=took)
            self.store.log_event(self.session_id, "mistake_fixed", {"mistake_id": rec["mistake_id"], "s": took})
            f = rec["finding"]
            text = (f"That did it — {f['fn']}() now does what its GOAL says." if f["kind"] == "code" and f["fn"]
                    else f"That did it — “{f['title']}” is solved.")
            self.broadcast({"type": "say", "kind": "ok", "text": text, "fixed_id": fid,
                            "mistake_id": rec["mistake_id"], "took_s": round(took), "project": self.project})
        for f in found:
            if f.id in recs:
                continue
            fn = self.sketch.functions.get(f.fn) if f.fn else None
            mid = self.store.record_mistake(
                student_id=self.student["id"], session_id=self.session_id, run_id=self.run_id,
                fingerprint=f"{self.project}:{f.id}", rule=f.id, kind=f.kind, concept=f.concept, fn=f.fn,
                channel=self.project, line=f.line, comment=fn.goal if fn else None, code=fn.body if fn else None,
                evidence=f.title, hint_question=f.text, hint_answer=f.answer, hint_source="robot",
                first_seen_at=now,
                seen_before=int(self.store.seen_before(self.student["id"], self.session_id, f.id, f.concept)),
                source="challenge" if self.challenge else "session")
            recs[f.id] = {"finding": f.to_dict(), "since": now, "mistake_id": mid}
            self.store.log_event(self.session_id, "mistake_recorded", {"mistake_id": mid, "rule": f.id})
            self.broadcast({"type": "say", "kind": f.kind, "text": f.text, "title": f.title, "id": f.id,
                            "mistake_id": mid, "suspects": f.suspects, "line": f.line, "has_answer": bool(f.answer),
                            "project": self.project})

    def open_answer(self, mistake_id: int) -> str | None:
        m = self.store.mistake(mistake_id)
        if not m:
            return None
        if not m["answer_opened"]:
            self.store.update_mistake(mistake_id, answer_opened=1, answer_opened_at=time.time())
            self.store.log_event(self.session_id, "answer_opened", {"mistake_id": mistake_id})
        return m["hint_answer"]

    # ═══ REVISION CHALLENGE ════════════════════════════════════════════
    def answer_wiring(self, qid: str, answer: str) -> dict:
        from .challenge import check_wiring_answer
        with self.lock:
            if not self.challenge:
                raise RuntimeError("no challenge running")
            ok = check_wiring_answer(self.challenge, qid, answer)
            self.challenge_progress.setdefault("wiring", {})[qid] = ok
            self.store.log_event(self.session_id, "wiring_answer", {"q": qid, "answer": answer, "ok": ok})
            self._grade("wiring")
            return {"ok": ok}

    def _grade(self, why: str) -> None:
        ch = self.challenge
        if not ch or ch["status"] == "passed" or self.project != ch["spec"]["project"]:
            return
        spec, prog, w = ch["spec"], self.challenge_progress, self.board.world
        open_ = bool(self.active[self.project])
        if spec["project"] == "car":
            goals = [f.name for f in self.sketch.goals if f.kind] if self.sketch else []
            prog["behaviour"] = bool(goals) and all(g in self._car_passed for g in goals) and not open_
            prog["detail"] = (f"{len(self._car_passed & set(goals))} of {len(goals)} moves match their GOAL"
                              if goals else "Not run yet.")
        elif spec["project"] == "lf" and w:
            on_line = w.t - w.last_loss
            prog["behaviour"] = prog.get("behaviour") or (on_line >= LF_CHALLENGE_S and not open_)
            prog["detail"] = f"on the line for {min(on_line, LF_CHALLENGE_S):.0f} of {LF_CHALLENGE_S:.0f} s"
        elif spec["project"] == "bal" and w:
            prog["behaviour"] = prog.get("behaviour") or (why == "steady" and not open_)
            prog["detail"] = "standing for 8 s" if prog["behaviour"] else "stand up for 8 s"
        wiring = prog.get("wiring", {})
        wiring_done = all(wiring.get(q["id"]) for q in spec.get("wiring", []))
        passed = bool(prog.get("behaviour")) and wiring_done
        if passed:
            now = time.time()
            result = {"passed": True, "at": now}
            self.store.update_challenge(ch["id"], status="passed", passed_at=now, result=result,
                                        attempts=ch["attempts"] + 1)
            ch.update(status="passed", passed_at=now, result=result)
            self.store.log_event(self.session_id, "challenge_result", {"challenge_id": ch["id"], **result})
            self.broadcast({"type": "say", "kind": "ok", "project": self.project,
                            "text": "Challenge complete! Every blank works — I did exactly what my GOALs say."})
        self.broadcast({"type": "challenge", "status": ch["status"], "progress": prog})

    # ═══ PLUMBING ══════════════════════════════════════════════════════
    def _on_serial(self, line: str) -> None:
        with self.lock:
            self._serial.append(line)
            del self._serial[:-200]

    def _on_frame(self, frame: dict) -> None:
        self.broadcast({"type": "frame", **frame})

    def _ticker(self) -> None:
        while True:
            time.sleep(0.2)
            with self.lock:
                lines, self._serial = self._serial, []
            if lines:
                self.broadcast({"type": "serial", "lines": lines[-60:]})
