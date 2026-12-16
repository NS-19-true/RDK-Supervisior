"""Between sessions: error log -> report -> challenge -> email.

run_revision() does the whole chain for one student. The scheduler runs it
for every student whose next session is coming up and who has had a session
since their last report.
"""
from __future__ import annotations

import time

from . import config
from .challenge import create_challenge
from .mailer import Mailer, get_mailer
from .report import build_report_data, render_html, render_text, summarize
from .store import Store


def run_revision(store: Store, student_id: int, send: bool = True, use_ai: bool = True,
                 mailer: Mailer | None = None) -> dict:
    student = store.student(student_id)
    data = build_report_data(store, student_id)
    challenge = create_challenge(store, student_id) if data["concepts"] else None
    summary, summary_source = summarize(data, student["name"], use_ai=use_ai)
    html = render_html(data, summary, student["name"], challenge)
    text = render_text(data, summary, challenge)
    config.ensure_dirs()
    path = config.OUTBOX_DIR / f"report_student{student_id}_{int(time.time())}.html"
    path.write_text(html)
    rid = store.save_report(student_id, data, summary, summary_source,
                            challenge["id"] if challenge else None, str(path))
    store.log_event(None, "report_created", {"report_id": rid, "student_id": student_id})
    status = "not sent"
    if send:
        if not student.get("email"):
            status = "no email address on file"
        else:
            attachments = [("revision-report.html", html.encode(), "text/html")]
            if challenge:
                attachments.append((f"challenge-{challenge['id']}.cpp",
                                    challenge["spec"]["sketch"].encode(), "text/plain"))
            try:
                status = (mailer or get_mailer()).send(
                    student["email"], f"Your RDK revision before the next session — {student['name']}",
                    html, text, attachments)
            except Exception as e:  # report stays saved; only delivery failed
                status = f"email failed: {e}"
        store.mark_emailed(rid, status)
    return {"report_id": rid, "challenge": challenge, "summary": summary,
            "summary_source": summary_source, "email_status": status, "html_path": str(path),
            "data": data}


def due_students(store: Store, lead_hours: float = 12.0, now: float | None = None) -> list[dict]:
    """Students whose next session starts within `lead_hours` and who have had
    a session since their last report."""
    now = now or time.time()
    due = []
    for s in store.students():
        if not s["next_session_at"] or not (now <= s["next_session_at"] <= now + lead_hours * 3600):
            continue
        last = store.last_report(s["id"])
        sessions = [x for x in store.sessions(s["id"]) if x["ended_at"]]
        if sessions and (not last or sessions[-1]["ended_at"] > last["created_at"]):
            due.append(s)
    return due


def scheduler_loop(store: Store, interval_s: float = 300, lead_hours: float = 12.0) -> None:
    while True:
        for s in due_students(store, lead_hours):
            r = run_revision(store, s["id"])
            print(f"[scheduler] {s['name']}: report {r['report_id']} — {r['email_status']}")
        time.sleep(interval_s)
