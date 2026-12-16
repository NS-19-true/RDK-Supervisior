"""═══ THE KIT ═══════════════════════════════════════════════════════════
What it is:  the wiring and electrics of each robot: an Arduino Nano, an
             L298N motor driver, two motors, a battery pack, and the
             project's sensor (a 5-sensor line bar or an MPU-6050).
How it works: every project starts fully wired. In the Wiring view the
             student can unplug any wire or lower the battery. This module
             works out what that does: which pins still reach the driver,
             how fast each wheel really turns, what the sensors deliver.
Who reads it: only the simulator (world.py, simboard.py). The robot's
             judgement (watchers.py) never looks at the wires; it has to
             work out faults from what happens, like a teacher would.
"""
from __future__ import annotations

from dataclasses import dataclass, field

NOMINAL_V = 7.6          # a healthy 2S battery pack under light load
L298N_DROP = 2.0         # volts lost inside the L298N
MOTOR_START_V = 1.5      # below this a small DC motor doesn't overcome friction
MOTOR_FULL_V = 5.0       # volts above start for full speed
SAG_PER_MOTOR = 0.35     # battery drop per running motor (internal resistance)

# ═══ WIRES PER PROJECT ═════════════════════════════════════════════════
# (from, to, colour, group). The group is what the robot names when it
# asks the student to check something ("the wires to my left motor").
_DRIVE = [
    ("nano.D5", "drv.ENA", "#a855f7", "ctrl"), ("nano.D7", "drv.IN1", "#22c55e", "ctrl"),
    ("nano.D8", "drv.IN2", "#14b8a6", "ctrl"), ("nano.D9", "drv.IN3", "#f97316", "ctrl"),
    ("nano.D10", "drv.IN4", "#a16207", "ctrl"), ("nano.D6", "drv.ENB", "#ec4899", "ctrl"),
    ("nano.GND1", "drv.GND", "#475569", "gnd"),
    ("bat.+", "drv.12V", "#ef4444", "bat"), ("bat.-", "drv.GND", "#475569", "bat"),
    ("drv.OUT1", "ml.M+", "#fb923c", "ml"), ("drv.OUT2", "ml.M-", "#92400e", "ml"),
    ("drv.OUT3", "mr.M+", "#fb923c", "mr"), ("drv.OUT4", "mr.M-", "#92400e", "mr"),
]
_LINE_BAR = [("nano.5V", "ir.VCC", "#ef4444", "irp"), ("nano.GND2", "ir.GND", "#475569", "irp")] + [
    (f"nano.A{i}", f"ir.S{i + 1}", c, f"s{i + 1}")
    for i, c in enumerate(["#38bdf8", "#facc15", "#4ade80", "#f472b6", "#c084fc"])]
_MPU = [("nano.5V", "mpu.VCC", "#ef4444", "mpup"), ("nano.GND2", "mpu.GND", "#475569", "mpup"),
        ("nano.A5", "mpu.SCL", "#facc15", "i2c"), ("nano.A4", "mpu.SDA", "#38bdf8", "i2c")]

KITS = {"car": _DRIVE, "lf": _DRIVE + _LINE_BAR, "bal": _DRIVE + _MPU}


def kit_wires(project: str) -> list[dict]:
    return [{"a": a, "b": b, "color": c, "group": g, "key": f"{a}>{b}"} for a, b, c, g in KITS[project]]


# ═══ THE BENCH: what the student changed ═══════════════════════════════
@dataclass
class Bench:
    project: str = "car"
    unplugged: set[str] = field(default_factory=set)   # wire keys "from>to"
    battery_v: float = NOMINAL_V

    def plugged(self, a: str, b: str) -> bool:
        return f"{a}>{b}" not in self.unplugged

    def to_dict(self) -> dict:
        return {"project": self.project, "unplugged": sorted(self.unplugged),
                "battery_v": round(self.battery_v, 2)}

    @classmethod
    def from_dict(cls, d: dict) -> "Bench":
        project = d.get("project", "car")
        keys = {w["key"] for w in kit_wires(project)}
        return cls(project, {k for k in d.get("unplugged", []) if k in keys},
                   min(8.4, max(3.0, float(d.get("battery_v", NOMINAL_V)))))


PERFECT = {p: Bench(p) for p in KITS}


# ═══ MOTORS ════════════════════════════════════════════════════════════
def commanded(pins: dict[int, float]) -> tuple[float, float]:
    """What the code tells each wheel: signed duty -1..1, read from the pins
    (ENA=D5 IN1=D7 IN2=D8 for the left wheel, ENB=D6 IN3=D9 IN4=D10 for the right).
    Pin levels are 0..255: analogWrite's value, or 0 / 255 for digitalWrite."""
    def side(en: int, a: int, b: int) -> float:
        ia, ib = pins.get(a, 0) > 127, pins.get(b, 0) > 127
        sign = 1 if ia and not ib else (-1 if ib and not ia else 0)
        return sign * pins.get(en, 0) / 255
    return side(5, 7, 8), side(6, 9, 10)


def wheels(pins: dict[int, float], bench: Bench) -> tuple[float, float, float]:
    """How fast each wheel really turns (-1..1) through the wiring and the
    battery, and the battery voltage under that load."""
    ok = bench.plugged
    ground = ok("nano.GND1", "drv.GND")
    power = ok("bat.+", "drv.12V") and ok("bat.-", "drv.GND")
    seen = {}
    for pin, name in ((5, "ENA"), (7, "IN1"), (8, "IN2"), (6, "ENB"), (9, "IN3"), (10, "IN4")):
        seen[pin] = pins.get(pin, 0) if ground and ok(f"nano.D{pin}", f"drv.{name}") else 0
    out = commanded(seen)
    motor_ok = (ok("drv.OUT1", "ml.M+") and ok("drv.OUT2", "ml.M-"),
                ok("drv.OUT3", "mr.M+") and ok("drv.OUT4", "mr.M-"))
    v = bench.battery_v
    speeds = [0.0, 0.0]
    for _ in range(2):                     # twice, so the battery sag feeds back
        for i in range(2):
            if not power or not motor_ok[i]:
                speeds[i] = 0.0
                continue
            volts = max(0.0, v - L298N_DROP) * abs(out[i])
            mag = min(1.0, max(0.0, (volts - MOTOR_START_V) / MOTOR_FULL_V))
            speeds[i] = mag if out[i] > 0 else -mag
        v = bench.battery_v - SAG_PER_MOTOR * sum(1 for s in speeds if s != 0)
    return speeds[0], speeds[1], (v if power else bench.battery_v)


FULL_SPEED = wheels({5: 255, 7: 255, 6: 255, 9: 255}, PERFECT["car"])[0]


# ═══ SENSORS ═══════════════════════════════════════════════════════════
def line_reads(truly: list[int], bench: Bench) -> list[int]:
    """What reaches the Nano from the line bar, given what is really under it."""
    ok = bench.plugged
    powered = ok("nano.5V", "ir.VCC") and ok("nano.GND2", "ir.GND")
    return [1 if t and powered and ok(f"nano.A{i}", f"ir.S{i + 1}") else 0 for i, t in enumerate(truly)]


def mpu_ok(bench: Bench) -> bool:
    ok = bench.plugged
    return (ok("nano.5V", "mpu.VCC") and ok("nano.GND2", "mpu.GND")
            and ok("nano.A5", "mpu.SCL") and ok("nano.A4", "mpu.SDA"))
