"""Paths and settings. Everything can be overridden with environment variables."""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get("RDK_DATA", ROOT / "data"))
DB_PATH = DATA / "rdk.sqlite"
RUNS_DIR = DATA / "runs"            # recorded sessions (.jsonl), for replay
BUILD_DIR = DATA / "build"          # simulator binaries
OUTBOX_DIR = DATA / "outbox"        # emails written here when SMTP is not configured
WORKSPACE_DIR = DATA / "workspace"  # each student's sketch (main.cpp)
LLM_CACHE = DATA / "llm_cache.json"

FIRMWARE_LIB = ROOT / "firmware" / "RDK" / "src"
HOSTCORE = ROOT / "sim" / "hostcore"
PROJECTS_DIR = ROOT / "projects"
# The three projects: id -> (title, starter sketch). Every starter works as given.
PROJECTS = {
    "car": ("Car", PROJECTS_DIR / "car.cpp"),
    "lf": ("Line follower", PROJECTS_DIR / "line_follower.cpp"),
    "bal": ("Self-balancer", PROJECTS_DIR / "balancer.cpp"),
}


def ensure_dirs() -> None:
    for d in (DATA, RUNS_DIR, BUILD_DIR, OUTBOX_DIR, WORKSPACE_DIR):
        d.mkdir(parents=True, exist_ok=True)
