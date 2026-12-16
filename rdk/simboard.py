"""═══ THE SIMULATED BOARD ═══════════════════════════════════════════════
What it is:  the student's real C++ sketch, compiled for this laptop with
             g++ against a stand-in Arduino core (sim/hostcore), running
             as a "virtual Nano" while world.py moves the robot.
How it works:
  • the sketch's pin writes come out on its stdout ("#SIM PIN 7 1",
    "#SIM PWM 5 200") and become the robot's motor commands;
  • about 200 times a second the world takes a physics step and sends the
    sensor readings back on the sketch's stdin ("S ir=900,80,... p=3.2");
  • "#RDK1 FN fn=goLeft" lines say which GOAL function is running.
Callbacks:   on_serial(line)          every other line, for the Serial tab
             on_events(events)        "move:<fn>", "lost", "fell", "steady"
             on_frame(frame)          about 30 times a second, for the screen
"""
from __future__ import annotations

import hashlib
import subprocess
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from . import config
from .wiring import Bench
from .world import World

STEP_S = 0.005          # physics step
FRAME_S = 0.033         # screen update


# ═══ COMPILE ═══════════════════════════════════════════════════════════
@dataclass
class BuildResult:
    ok: bool
    binary: Path | None
    log: str


def compile_sketch(sketch: Path) -> BuildResult:
    """Compile a sketch with the host Arduino core. Builds are cached by content."""
    config.ensure_dirs()
    sources = [sketch, config.FIRMWARE_LIB / "RDK.cpp", config.HOSTCORE / "hostcore.cpp"]
    headers = list(config.FIRMWARE_LIB.glob("*.h")) + list(config.HOSTCORE.glob("*.h"))
    h = hashlib.sha1()
    for p in sources + headers:
        h.update(p.read_bytes())
    binary = config.BUILD_DIR / f"sketch-{h.hexdigest()[:12]}"
    if binary.exists():
        return BuildResult(True, binary, "(cached build)")
    cmd = ["g++", "-std=c++17", "-O1", "-w", "-include", "Arduino.h",
           f"-I{config.HOSTCORE}", f"-I{config.FIRMWARE_LIB}",
           *map(str, sources), "-o", str(binary), "-pthread"]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    log = proc.stderr.replace(str(sketch), "main.cpp")
    if proc.returncode != 0:
        return BuildResult(False, None, log)
    return BuildResult(True, binary, log or "build ok")


def first_error(log: str) -> str:
    """The first compiler error, shortened for the status chip."""
    for line in log.splitlines():
        if "error:" in line:
            where, _, msg = line.partition("error:")
            ln = where.split(":")[1] if where.count(":") >= 2 else "?"
            return f"line {ln}: {msg.strip()}"
    return log.strip().splitlines()[-1] if log.strip() else "unknown error"


# ═══ THE BOARD ═════════════════════════════════════════════════════════
class SimBoard:
    def __init__(self, on_serial: Callable[[str], None], on_events: Callable[[list[str]], None],
                 on_frame: Callable[[dict], None]) -> None:
        self.on_serial, self.on_events, self.on_frame = on_serial, on_events, on_frame
        self.bench = Bench()
        self.world: World | None = None
        self.proc: subprocess.Popen | None = None
        self.pins: dict[int, float] = {}
        self.fn: str | None = None
        self._next_fn: str | None = None
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    @property
    def running(self) -> bool:
        return self.proc is not None and self.proc.poll() is None

    # ---- start / stop ----
    def start(self, binary: Path, project: str) -> None:
        self.stop()
        with self._lock:
            self.world = World(project)
            self.pins, self.fn, self._next_fn = {}, None, None
        self.proc = subprocess.Popen([str(binary)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     text=True, bufsize=1)
        self._push()
        threading.Thread(target=self._reader, args=(self.proc,), daemon=True).start()
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread and self._thread is not threading.current_thread():
            self._thread.join(timeout=2)
        self._thread = None
        p, self.proc = self.proc, None
        if p and p.poll() is None:
            try:
                p.stdin.close()
            except OSError:
                pass
            p.kill()
            p.wait(timeout=2)

    def set_bench(self, bench: Bench) -> None:
        with self._lock:
            self.bench = bench

    # ---- the sketch's output ----
    def _reader(self, proc: subprocess.Popen) -> None:
        for line in proc.stdout:
            if proc is not self.proc:
                break
            if line.startswith("#SIM PIN ") or line.startswith("#SIM PWM "):
                _, kind, pin, val = line.split()
                with self._lock:
                    self.pins[int(pin)] = 255.0 * int(val) if kind == "PIN" else float(val)
                continue
            if line.startswith("#RDK1 FN "):
                fn = line.rsplit("fn=", 1)[-1].strip()
                with self._lock:
                    self._next_fn = fn
            self.on_serial(line.rstrip("\n"))

    def _push(self) -> None:
        p, w = self.proc, self.world
        if not p or not w or p.poll() is not None:
            return
        try:
            p.stdin.write(w.sensor_line(self.bench) + "\n")
            p.stdin.flush()
        except (BrokenPipeError, OSError, ValueError):
            pass

    # ---- real-time loop ----
    def _loop(self) -> None:
        last = time.monotonic()
        last_frame = 0.0
        while not self._stop.is_set():
            time.sleep(STEP_S)
            now = time.monotonic()
            dt, last = min(0.03, now - last), now
            events: list[str] = []
            with self._lock:
                w = self.world
                if self._next_fn is not None:
                    if self.fn and self._next_fn != self.fn:
                        events.append(f"move:{self.fn}")      # the previous move just finished
                    self.fn, self._next_fn = self._next_fn, None
                events += w.step(dt, dict(self.pins), self.bench, self.fn)
                frame = None
                if now - last_frame >= FRAME_S:
                    last_frame = now
                    frame = w.frame()
                    frame["fn"] = self.fn
                    if w.project != "bal":
                        frame["trail_n"] = len(w.trail)     # the screen keeps its own trail; it shrinks on a reset
                    if w.toast:
                        frame["toast"], w.toast = w.toast, None
            self._push()
            if events:
                self.on_events(events)
            if frame:
                self.on_frame(frame)
            if not self.running:
                self.on_serial("[the program stopped]")
                break
