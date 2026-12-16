"""The permanent error log (SQLite). Nothing else touches SQL directly, so the
database can be swapped later by replacing this file."""
from __future__ import annotations

import json
import sqlite3
import threading
import time
from pathlib import Path

from . import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS students (
  id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT,
  next_session_at REAL, created_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS sessions (
  id INTEGER PRIMARY KEY, student_id INTEGER NOT NULL REFERENCES students(id),
  started_at REAL NOT NULL, ended_at REAL, kind TEXT NOT NULL DEFAULT 'practice',
  challenge_id INTEGER);
CREATE TABLE IF NOT EXISTS runs (
  id INTEGER PRIMARY KEY, session_id INTEGER NOT NULL REFERENCES sessions(id),
  started_at REAL NOT NULL, ended_at REAL, source TEXT, sketch_hash TEXT, recording TEXT);
CREATE TABLE IF NOT EXISTS mistakes (
  id INTEGER PRIMARY KEY, student_id INTEGER NOT NULL, session_id INTEGER NOT NULL,
  run_id INTEGER, fingerprint TEXT NOT NULL, rule TEXT NOT NULL, kind TEXT NOT NULL,
  concept TEXT NOT NULL, fn TEXT, channel TEXT, line INTEGER, comment TEXT, code TEXT,
  evidence TEXT, hint_question TEXT, hint_answer TEXT, hint_source TEXT,
  first_seen_at REAL NOT NULL, fixed_at REAL, time_to_fix_s REAL,
  answer_opened INTEGER NOT NULL DEFAULT 0, answer_opened_at REAL,
  occurrences INTEGER NOT NULL DEFAULT 1, seen_before INTEGER NOT NULL DEFAULT 0,
  source TEXT NOT NULL DEFAULT 'session');
CREATE TABLE IF NOT EXISTS events (
  id INTEGER PRIMARY KEY, session_id INTEGER, at REAL NOT NULL, type TEXT NOT NULL,
  payload TEXT);
CREATE TABLE IF NOT EXISTS challenges (
  id INTEGER PRIMARY KEY, student_id INTEGER NOT NULL, created_at REAL NOT NULL,
  concepts TEXT NOT NULL, spec TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'pending',
  attempts INTEGER NOT NULL DEFAULT 0, passed_at REAL, result TEXT);
CREATE TABLE IF NOT EXISTS reports (
  id INTEGER PRIMARY KEY, student_id INTEGER NOT NULL, created_at REAL NOT NULL,
  data TEXT NOT NULL, summary TEXT, summary_source TEXT, challenge_id INTEGER,
  html_path TEXT, emailed_at REAL, email_status TEXT);
"""


class Store:
    def __init__(self, path: Path | None = None) -> None:
        config.ensure_dirs()
        self.path = path or config.DB_PATH
        self._lock = threading.RLock()
        self.db = sqlite3.connect(self.path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        self.db.commit()

    # ---------------------------------------------------------------- helpers
    def _exec(self, sql: str, args: tuple = ()) -> sqlite3.Cursor:
        with self._lock:
            cur = self.db.execute(sql, args)
            self.db.commit()
            return cur

    def _all(self, sql: str, args: tuple = ()) -> list[dict]:
        with self._lock:
            return [dict(r) for r in self.db.execute(sql, args).fetchall()]

    def _one(self, sql: str, args: tuple = ()) -> dict | None:
        rows = self._all(sql, args)
        return rows[0] if rows else None

    # ---------------------------------------------------------------- students
    def get_or_create_student(self, name: str, email: str | None = None) -> dict:
        s = self._one("SELECT * FROM students WHERE name = ?", (name,))
        if s:
            if email and email != s["email"]:
                self._exec("UPDATE students SET email = ? WHERE id = ?", (email, s["id"]))
                s["email"] = email
            return s
        cur = self._exec("INSERT INTO students (name, email, created_at) VALUES (?, ?, ?)",
                         (name, email, time.time()))
        return self.student(cur.lastrowid)

    def student(self, sid: int) -> dict | None:
        return self._one("SELECT * FROM students WHERE id = ?", (sid,))

    def students(self) -> list[dict]:
        return self._all("SELECT * FROM students ORDER BY id")

    def update_student(self, sid: int, **fields) -> None:
        for k, v in fields.items():
            if k in ("name", "email", "next_session_at"):
                self._exec(f"UPDATE students SET {k} = ? WHERE id = ?", (v, sid))

    # ---------------------------------------------------------------- sessions & runs
    def start_session(self, student_id: int, kind: str = "practice",
                      challenge_id: int | None = None) -> int:
        return self._exec("INSERT INTO sessions (student_id, started_at, kind, challenge_id) "
                          "VALUES (?, ?, ?, ?)", (student_id, time.time(), kind, challenge_id)).lastrowid

    def end_session(self, session_id: int) -> None:
        self._exec("UPDATE sessions SET ended_at = ? WHERE id = ? AND ended_at IS NULL",
                   (time.time(), session_id))

    def session(self, session_id: int) -> dict | None:
        return self._one("SELECT * FROM sessions WHERE id = ?", (session_id,))

    def sessions(self, student_id: int) -> list[dict]:
        return self._all("SELECT * FROM sessions WHERE student_id = ? ORDER BY id", (student_id,))

    def start_run(self, session_id: int, source: str, sketch_hash: str, recording: str) -> int:
        return self._exec("INSERT INTO runs (session_id, started_at, source, sketch_hash, recording) "
                          "VALUES (?, ?, ?, ?, ?)",
                          (session_id, time.time(), source, sketch_hash, recording)).lastrowid

    def end_run(self, run_id: int) -> None:
        self._exec("UPDATE runs SET ended_at = ? WHERE id = ?", (time.time(), run_id))

    # ---------------------------------------------------------------- events
    def log_event(self, session_id: int | None, type_: str, payload: dict) -> None:
        self._exec("INSERT INTO events (session_id, at, type, payload) VALUES (?, ?, ?, ?)",
                   (session_id, time.time(), type_, json.dumps(payload, default=str)))

    def events(self, session_id: int) -> list[dict]:
        return self._all("SELECT * FROM events WHERE session_id = ? ORDER BY id", (session_id,))

    # ---------------------------------------------------------------- mistakes
    def seen_before(self, student_id: int, session_id: int, rule: str, concept: str) -> bool:
        return self._one("SELECT 1 FROM mistakes WHERE student_id = ? AND session_id < ? "
                         "AND concept = ? LIMIT 1", (student_id, session_id, concept)) is not None

    def record_mistake(self, **m) -> int:
        cols = ", ".join(m)
        marks = ", ".join("?" for _ in m)
        return self._exec(f"INSERT INTO mistakes ({cols}) VALUES ({marks})", tuple(m.values())).lastrowid

    def update_mistake(self, mid: int, **fields) -> None:
        sets = ", ".join(f"{k} = ?" for k in fields)
        self._exec(f"UPDATE mistakes SET {sets} WHERE id = ?", (*fields.values(), mid))

    def mistake(self, mid: int) -> dict | None:
        return self._one("SELECT * FROM mistakes WHERE id = ?", (mid,))

    def mistakes(self, student_id: int, since: float | None = None) -> list[dict]:
        if since is None:
            return self._all("SELECT * FROM mistakes WHERE student_id = ? ORDER BY id", (student_id,))
        return self._all("SELECT * FROM mistakes WHERE student_id = ? AND first_seen_at >= ? "
                         "ORDER BY id", (student_id, since))

    def session_mistakes(self, session_id: int) -> list[dict]:
        return self._all("SELECT * FROM mistakes WHERE session_id = ? ORDER BY id", (session_id,))

    # ---------------------------------------------------------------- challenges
    def create_challenge(self, student_id: int, concepts: list[str], spec: dict) -> int:
        return self._exec("INSERT INTO challenges (student_id, created_at, concepts, spec) "
                          "VALUES (?, ?, ?, ?)",
                          (student_id, time.time(), json.dumps(concepts), json.dumps(spec))).lastrowid

    def challenge(self, cid: int) -> dict | None:
        c = self._one("SELECT * FROM challenges WHERE id = ?", (cid,))
        if c:
            c["concepts"] = json.loads(c["concepts"])
            c["spec"] = json.loads(c["spec"])
            c["result"] = json.loads(c["result"]) if c["result"] else None
        return c

    def pending_challenge(self, student_id: int) -> dict | None:
        c = self._one("SELECT id FROM challenges WHERE student_id = ? AND status != 'passed' "
                      "ORDER BY id DESC LIMIT 1", (student_id,))
        return self.challenge(c["id"]) if c else None

    def challenges(self, student_id: int) -> list[dict]:
        return [self.challenge(r["id"]) for r in
                self._all("SELECT id FROM challenges WHERE student_id = ? ORDER BY id", (student_id,))]

    def update_challenge(self, cid: int, **fields) -> None:
        if "result" in fields:
            fields["result"] = json.dumps(fields["result"])
        sets = ", ".join(f"{k} = ?" for k in fields)
        self._exec(f"UPDATE challenges SET {sets} WHERE id = ?", (*fields.values(), cid))

    # ---------------------------------------------------------------- reports
    def save_report(self, student_id: int, data: dict, summary: str, summary_source: str,
                    challenge_id: int | None, html_path: str) -> int:
        return self._exec("INSERT INTO reports (student_id, created_at, data, summary, summary_source, "
                          "challenge_id, html_path) VALUES (?, ?, ?, ?, ?, ?, ?)",
                          (student_id, time.time(), json.dumps(data), summary, summary_source,
                           challenge_id, html_path)).lastrowid

    def report(self, rid: int) -> dict | None:
        r = self._one("SELECT * FROM reports WHERE id = ?", (rid,))
        if r:
            r["data"] = json.loads(r["data"])
        return r

    def last_report(self, student_id: int) -> dict | None:
        r = self._one("SELECT id FROM reports WHERE student_id = ? ORDER BY id DESC LIMIT 1", (student_id,))
        return self.report(r["id"]) if r else None

    def reports(self, student_id: int) -> list[dict]:
        return self._all("SELECT id, created_at, summary_source, challenge_id, emailed_at, email_status "
                         "FROM reports WHERE student_id = ? ORDER BY id DESC", (student_id,))

    def mark_emailed(self, rid: int, status: str) -> None:
        self._exec("UPDATE reports SET emailed_at = ?, email_status = ? WHERE id = ?",
                   (time.time(), status, rid))
