"""═══ THE WORLD ═════════════════════════════════════════════════════════
What it is:  simple physics for the three robots, in screen units
             (the stage is 900 x 520):
               car  — top-down arena, two-wheel drive
               lf   — top-down track with a black line, 5-sensor bar
               bal  — side view, a robot balancing on two wheels
How it is used: simboard.py steps it about 200 times a second with the
             pins the student's compiled sketch is setting right now, and
             feeds the sensor readings back into the sketch.
What it records: a "sample" 50 times a second (what the code commanded,
             what the wheels really did, what was really under the
             sensors). watchers.py judges those samples.
"""
from __future__ import annotations

import math
import random

from .wiring import FULL_SPEED, NOMINAL_V, PERFECT, Bench, commanded, line_reads, mpu_ok, wheels

SAMPLE_EVERY = 0.02          # seconds between samples (50 Hz)
WHEEL_LAG = 8.0              # 1/s: how quickly a wheel reaches a new speed


# ═══ THE LINE-FOLLOWER TRACK ═══════════════════════════════════════════
TRACK_PATH = ("M 230 110 L 640 110 A 150 150 0 0 1 640 410 L 480 410 "
              "C 400 410 410 300 330 300 L 250 300 A 110 110 0 0 1 230 110 Z")
TRACK_START = (300.0, 110.0, 0.0)          # x, y, heading
LINE_HALF_WIDTH = 9                        # a sensor sees the line within 9 px of its centre


def _arc(x1, y1, r, sweep, x2, y2, n):
    """Points on an SVG arc (no rotation, small arc) from (x1,y1) to (x2,y2)."""
    dx, dy = (x1 - x2) / 2, (y1 - y2) / 2
    d2 = dx * dx + dy * dy
    k = math.sqrt(max(0.0, (r * r - d2) / d2))
    if sweep == 0:              # SVG rule: the sign flips when large-arc == sweep
        k = -k
    cx, cy = k * dy + (x1 + x2) / 2, -k * dx + (y1 + y2) / 2
    a1, a2 = math.atan2(y1 - cy, x1 - cx), math.atan2(y2 - cy, x2 - cx)
    da = a2 - a1
    if sweep == 1 and da < 0:
        da += 2 * math.pi
    if sweep == 0 and da > 0:
        da -= 2 * math.pi
    return [(cx + r * math.cos(a1 + da * t / n), cy + r * math.sin(a1 + da * t / n)) for t in range(1, n + 1)]


def _line(x1, y1, x2, y2):
    n = max(1, int(math.hypot(x2 - x1, y2 - y1) / 2))
    return [(x1 + (x2 - x1) * t / n, y1 + (y2 - y1) * t / n) for t in range(1, n + 1)]


def _cubic(p0, p1, p2, p3, n=80):
    out = []
    for i in range(1, n + 1):
        t = i / n
        a, b, c, d = (1 - t) ** 3, 3 * (1 - t) ** 2 * t, 3 * (1 - t) * t * t, t ** 3
        out.append((a * p0[0] + b * p1[0] + c * p2[0] + d * p3[0], a * p0[1] + b * p1[1] + c * p2[1] + d * p3[1]))
    return out


def _track_points():
    pts = [(230.0, 110.0)]
    pts += _line(230, 110, 640, 110)
    pts += _arc(640, 110, 150, 1, 640, 410, 240)
    pts += _line(640, 410, 480, 410)
    pts += _cubic((480, 410), (400, 410), (410, 300), (330, 300))
    pts += _line(330, 300, 250, 300)
    pts += _arc(250, 300, 110, 1, 230, 110, 180)
    return pts


TRACK = _track_points()
_W, _H = 900, 520
_MASK = bytearray(_W * _H)
for _x, _y in TRACK:
    for _dy in range(-LINE_HALF_WIDTH, LINE_HALF_WIDTH + 1):
        for _dx in range(-LINE_HALF_WIDTH, LINE_HALF_WIDTH + 1):
            if _dx * _dx + _dy * _dy <= LINE_HALF_WIDTH * LINE_HALF_WIDTH:
                _px, _py = int(_x) + _dx, int(_y) + _dy
                if 0 <= _px < _W and 0 <= _py < _H:
                    _MASK[_py * _W + _px] = 1


def on_line(x: float, y: float) -> int:
    px, py = int(x), int(y)
    return _MASK[py * _W + px] if 0 <= px < _W and 0 <= py < _H else 0


# ═══ ONE WORLD PER RUN ═════════════════════════════════════════════════
class World:
    def __init__(self, project: str) -> None:
        self.project = project
        self.t = 0.0
        self.wl = self.wr = 0.0
        self.vload = NOMINAL_V
        self.samples: list[dict] = []
        self._fn: str | None = None      # the GOAL function running now, and since when
        self._fn_at = 0.0
        self._since_sample = 0.0
        self.trail: list[tuple[float, float]] = []
        self.toast: str | None = None
        if project == "car":
            self.x, self.y, self.h = 450.0, 300.0, -math.pi / 2
        elif project == "lf":
            self.x, self.y, self.h = TRACK_START
            self.lost = 0.0
            self.reads = self.truly = [0] * 5
            self.resets = 0
            self.last_look = 0.0
            self.last_loss = 0.0
        else:
            self.th, self.om, self.bx, self.bv, self.spin = 0.03, 0.0, 0.0, 0.0, 0.0
            self.fallen = 0.0
            self.upright = 0.0
            self.push = 0.0
            self.nudge_at = 3.0
            self.sensor_ok = True

    # ---- what the sketch's sensors read right now (sent on its stdin) ----
    def sensor_line(self, bench: Bench) -> str:
        if self.project == "lf":
            vals = ",".join("900" if r else "80" for r in self.reads)
            return f"S pwr=0 bus=0 ir={vals}"
        if self.project == "bal":
            ok = int(mpu_ok(bench))
            return (f"S pwr={ok} bus={ok} p={math.degrees(self.th):.3f} r=0 "
                    f"pr={math.degrees(self.om):.3f} rr=0 yr=0")
        return "S pwr=0 bus=0"

    # ---- one physics step; returns events: "lost", "fell", "steady" ----
    def step(self, dt: float, pins: dict[int, float], bench: Bench, fn: str | None) -> list[str]:
        self.t += dt
        self._since_sample += dt
        take = self._since_sample >= SAMPLE_EVERY
        if take:
            self._since_sample = 0.0
        return {"car": self._car, "lf": self._lf, "bal": self._bal}[self.project](dt, pins, bench, fn, take)

    def _wheels_follow(self, dt, tl, tr):
        k = min(1.0, dt * WHEEL_LAG)
        self.wl += (tl - self.wl) * k
        self.wr += (tr - self.wr) * k

    def _expected(self, pins):
        """Commanded, and what perfect wiring at full battery would do."""
        cl, cr = commanded(pins)
        el, er, _ = wheels(pins, PERFECT[self.project])
        return cl, cr, el, er

    def _trail(self):
        if not self.trail or math.hypot(self.trail[-1][0] - self.x, self.trail[-1][1] - self.y) > 3:
            self.trail.append((round(self.x, 1), round(self.y, 1)))
            del self.trail[:-400]

    # ---- car ----
    def _car(self, dt, pins, bench, fn, take):
        if fn != self._fn:
            self._fn, self._fn_at = fn, self.t
        tl, tr, self.vload = wheels(pins, bench)
        self._wheels_follow(dt, tl, tr)
        v = (self.wl + self.wr) / 2 * 200
        self.h += (self.wl - self.wr) * 2.6 * dt
        self.x += math.cos(self.h) * v * dt
        self.y += math.sin(self.h) * v * dt
        if not (70 < self.x < 830 and 50 < self.y < 470):
            self.x, self.y, self.trail = 450.0, 300.0, []
        self._trail()
        if take:
            cl, cr, el, er = self._expected(pins)
            self.samples.append({"t": self.t, "fn": fn, "age": self.t - self._fn_at, "cl": cl, "cr": cr, "ol": tl, "or": tr,
                                 "el": el, "er": er, "vload": self.vload})
            del self.samples[:-1500]
        return []

    # ---- line follower ----
    def _lf(self, dt, pins, bench, fn, take):
        fx, fy = self.x + math.cos(self.h) * 30, self.y + math.sin(self.h) * 30
        truly = []
        for i in range(5):
            off = -26 + i * 13
            truly.append(on_line(fx - math.sin(self.h) * off, fy + math.cos(self.h) * off))
        self.truly, self.reads = truly, line_reads(truly, bench)
        tl, tr, self.vload = wheels(pins, bench)
        self._wheels_follow(dt, tl, tr)
        self.h += (self.wl - self.wr) * 7.5 * dt
        v = (self.wl + self.wr) / 2 * 300
        self.x += math.cos(self.h) * v * dt
        self.y += math.sin(self.h) * v * dt
        self._trail()
        seen = [w for w, on in zip((-2, -1, 0, 1, 2), truly) if on]
        self.lost = 0.0 if seen else self.lost + dt
        if take:
            cl, cr, el, er = self._expected(pins)
            self.samples.append({"t": self.t, "truly": truly, "reads": list(self.reads),
                                 "true_pos": sum(seen) / len(seen) if seen else None,
                                 "cl": cl, "cr": cr, "ol": tl, "or": tr, "el": el, "er": er,
                                 "vload": self.vload})
            del self.samples[:-350]           # a rolling window of the last 7 seconds
        if self.lost > 1.5 or not (40 < self.x < 860 and 20 < self.y < 500):
            self.x, self.y, self.h = TRACK_START
            self.lost, self.trail = 0.0, []
            self.resets += 1
            self.last_loss = self.last_look = self.t
            self.toast = "I lost the line — putting me back at the start."
            return ["lost"]
        if self.t - self.last_look > 6:               # take a look every 6 seconds
            self.last_look = self.t
            return ["look"]
        return []

    # ---- self-balancer ----
    def _bal(self, dt, pins, bench, fn, take):
        events = []
        self.sensor_ok = mpu_ok(bench)
        cl, cr = commanded(pins)
        self.push = (cl + cr) / 2 * 255
        if self.fallen:
            self.fallen += dt
            if self.fallen > 2.5:
                self.th, self.om, self.bx, self.bv = 0.03, 0.0, 0.0, 0.0
                self.fallen = self.upright = 0.0
                self.samples = []
                self.nudge_at = self.t + 3
                self.toast = "Standing the robot back up."
            self.wl = self.wr = 0.0
        else:
            tl, tr, self.vload = wheels(pins, bench)
            self.wl, self.wr = tl, tr
            acc = (tl + tr) / 2 / FULL_SPEED * 4.6       # how hard the wheels push (m/s^2)
            n = 4
            for _ in range(n):
                h = dt / n
                a = 9.8 * math.sin(self.th) - acc * math.cos(self.th)
                self.om += a * h
                self.th += self.om * h
                self.bv += acc * h
                self.bv *= 0.995
                self.bx += self.bv * h
            if self.t > self.nudge_at:                    # a small bump every 3 s
                self.om += 0.35 * random.choice((-1, 1))
                self.nudge_at = self.t + 3
            if take:
                self.samples.append({"t": self.t, "th": math.degrees(self.th), "push": self.push,
                                     "vload": self.vload, "sensor_ok": self.sensor_ok})
                del self.samples[:-200]
            if abs(self.th) > 1.2:
                self.fallen = 0.01
                self.th = math.copysign(1.45, self.th)
                self.om = 0.0
                events.append("fell")
            else:
                before = self.upright
                self.upright += dt
                if before <= 8 < self.upright:
                    events.append("steady")
        if abs(self.bx) > 3:
            self.bx, self.bv = math.copysign(3, self.bx), 0.0
        self.spin += self.bv * dt * 3
        return events

    # ---- what the screen draws ----
    def frame(self) -> dict:
        f = {"p": self.project, "t": round(self.t, 2), "vload": round(self.vload, 2),
             "wl": round(self.wl, 3), "wr": round(self.wr, 3)}
        if self.project in ("car", "lf"):
            f.update(x=round(self.x, 1), y=round(self.y, 1), h=round(self.h, 4))
        if self.project == "lf":
            seen = [w for w, on in zip((-2, -1, 0, 1, 2), self.reads) if on]
            f.update(reads=self.reads, pos=round(sum(seen) / len(seen), 2) if seen else None)
        if self.project == "bal":
            f.update(th=round(math.degrees(self.th), 2), bx=round(self.bx, 3), spin=round(self.spin, 3),
                     push=round(self.push), fallen=bool(self.fallen), upright=round(self.upright, 1),
                     sensor_ok=self.sensor_ok)
        return f
