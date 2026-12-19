"""Command line for the RDK supervisor.

  rdk dashboard                         open the web dashboard
  rdk check PROJECT [SKETCH]            run a sketch (default: the starter) on car / lf / bal
  rdk report STUDENT [--send]           build the error report + revision challenge (and email it)
  rdk scheduler [--lead-hours 12]       email reports before each student's next session
  rdk students                          list students
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path


def cmd_check(args) -> None:
    """Run a sketch on one project's simulated robot and print what the robot said."""
    from . import config
    from .session import Supervisor
    from .store import Store

    said = []
    sup = Supervisor(Store(Path(args.db) if args.db else None),
                     lambda m: said.append(m) if m["type"] == "say" else None)
    sup.start_session(args.student)
    sup.select_project(args.project)
    code = Path(args.sketch).read_text() if args.sketch else config.PROJECTS[args.project][1].read_text()
    r = sup.run(code)
    if not r["ok"]:
        sys.exit(r.get("log") or r["error"])
    for i in range(int(args.seconds)):
        time.sleep(1)
        print(f"\r  running… {i + 1}/{int(args.seconds)} s   ", end="", flush=True)
    print()
    sup.stop()
    for m in said:
        print(f"[{m['kind'].upper():4}] {m['text']}")
    if not said:
        print("The robot did what every GOAL says. Nothing to report.")
    sup.end_session()


def cmd_report(args) -> None:
    from .revision import run_revision
    from .store import Store

    store = Store(Path(args.db) if args.db else None)
    s = next((s for s in store.students() if s["name"] == args.student), None)
    if not s:
        sys.exit(f"unknown student {args.student!r}")
    if args.email:
        store.update_student(s["id"], email=args.email)
    r = run_revision(store, s["id"], send=args.send, use_ai=not args.no_ai)
    print(r["summary"], f"\n[summary by {r['summary_source']}]")
    for c in r["data"]["top_concepts"]:
        print(f" - {c['title']}: score {c['score']} ({c['occurrences']}x, {c['time_s']:.0f} s, "
              f"answer opened {c['answers_opened']}x)")
    if r["challenge"]:
        print(f"\nChallenge #{r['challenge']['id']}: {r['challenge']['spec']['title']}\n")
        print(r["challenge"]["spec"]["sketch"])
    print(f"report: {r['html_path']}\nemail:  {r['email_status']}")


def cmd_scheduler(args) -> None:
    from .revision import scheduler_loop
    from .store import Store

    scheduler_loop(Store(), interval_s=args.interval, lead_hours=args.lead_hours)


def cmd_students(args) -> None:
    from .store import Store

    for s in Store().students():
        nxt = time.strftime("%Y-%m-%d %H:%M", time.localtime(s["next_session_at"])) if s["next_session_at"] else "-"
        print(f"{s['id']:>3}  {s['name']:<20} {s['email'] or '-':<30} next session: {nxt}")


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(prog="rdk", description="RDK robotics learning supervisor")
    p.add_argument("--no-ai", action="store_true", help="use templates only, never call a model")
    p.add_argument("--db", help="SQLite file (default data/rdk.sqlite)")
    sub = p.add_subparsers(dest="cmd", required=True)

    d = sub.add_parser("dashboard")
    d.add_argument("--host", default="127.0.0.1")
    d.add_argument("--port", type=int, default=8000)

    c = sub.add_parser("check")
    c.add_argument("project", choices=["car", "lf", "bal"])
    c.add_argument("sketch", nargs="?")
    c.add_argument("--seconds", type=float, default=20)
    c.add_argument("--student", default="cli")

    rep = sub.add_parser("report")
    rep.add_argument("student")
    rep.add_argument("--send", action="store_true")
    rep.add_argument("--email")

    s = sub.add_parser("scheduler")
    s.add_argument("--interval", type=float, default=300)
    s.add_argument("--lead-hours", type=float, default=12)

    sub.add_parser("students")

    h = sub.add_parser("hardware", help="supervise a real ESP32 on USB (port 8001)")
    h.add_argument("--host", default="127.0.0.1")
    h.add_argument("--port", type=int, default=8001)
    h.add_argument("--serial", help="the ESP32's port, e.g. /dev/ttyUSB0 (default: find it)")
    h.add_argument("--fake", action="store_true", help="no board: use a pretend ESP32")
    h.add_argument("--data", help="data folder (default data-hw/)")

    args = p.parse_args(argv)
    if args.no_ai:
        import os
        os.environ["RDK_LLM_DISABLE"] = "1"
    if args.cmd == "dashboard":
        from .server import main as serve
        serve(args.host, args.port)
    elif args.cmd == "hardware":
        from .hw.server import main as serve_hw
        serve_hw(args.host, args.port, args.serial, args.fake, args.data)
    else:
        {"check": cmd_check, "report": cmd_report,
         "scheduler": cmd_scheduler, "students": cmd_students}[args.cmd](args)


if __name__ == "__main__":
    main()
