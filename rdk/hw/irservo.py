"""═══ PROJECT: IR SENSOR BAR → SERVO (real ESP32) ═══════════════════════
What it checks, from what the ESP32 reports (never from the code alone):
  hardware (amber)
    hw:irpower      none of GPIO 25 / 32 / 33 is driven: the bar has no power
    hw:wire:<gpio>  one of those three floats: that sensor's wire is loose
    hw:sensor:<n>   sensor n read the same on white and on black (calibration)
  code (blue)
    code:pins:missing   the code never reads a pin a sensor is wired to
    code:pins:extra     the code reads a pin where nothing is wired
    code:noservo / code:servopin   the servo isn't attached, or on the wrong pin
    code:order      IR_PINS lists the right pins in the wrong order
    code:polarity   LIT is the opposite of what the sensors give on white
    code:angle:<side>   with the line on that side the servo went elsewhere
The rule (the student's GOAL): sensors that see the line are "lit".
  lit = sensors 1..5 that see white;  none or all lit → keep the angle;
  otherwise the middle of the lit numbers: ≤ 1.5 → 180°, ≥ 4.5 → 0°, else 90°.
Only GPIO 25, 32 and 33 get a wire test: 34 and 35 have no pull resistors.
"""
from __future__ import annotations

import json
import re
import time
from pathlib import Path

from ..protocol import Event
from ..sketch import read as read_sketch, strip_comments
from ..watchers import Finding

SENSOR_GPIO = [25, 33, 32, 35, 34]           # sensor 1 (far left) .. 5 (far right)
SERVO_PIN = 19
WIRE_TESTED = [25, 32, 33]
GROUP = {25: "ir1", 33: "ir2", 32: "ir3", 35: "ir4", 34: "ir5"}
SIDE_ANGLE = {"left": 180, "middle": 90, "right": 0}
SIDE_WORDS = {"left": "on the left (sensors 1–2)", "middle": "in the middle (sensors 2–4)",
              "right": "on the right (sensors 4–5)"}
STABLE_S = 0.6                               # the line must sit still this long before judging
TOL = 10                                     # degrees


def side_of(lit: list[bool]) -> str | None:
    """Where the line is, by the rule; None = keep the last angle."""
    on = [i + 1 for i, v in enumerate(lit) if v]
    if not on or len(on) == len(lit):
        return None
    mid = sum(on) / len(on)
    return "left" if mid <= 1.5 else "right" if mid >= 4.5 else "middle"


def _pins(s: str) -> list[int]:
    return [int(x) for x in s.split(",") if x.strip().lstrip("-").isdigit()] if s and s != "-" else []


def _and(xs: list) -> str:
    xs = [str(x) for x in xs]
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]


class IrServo:
    project = "irservo"
    title = "IR sensors → servo"

    def __init__(self, calib_path: Path) -> None:
        self.calib_path = calib_path
        try:
            self.calib = json.loads(calib_path.read_text())
        except (OSError, ValueError):
            self.calib = {}
        self.code = ""
        self.sk = None
        self.reset_board()

    # ═══ INPUT ══════════════════════════════════════════════════════════
    def reset_board(self) -> None:
        """The ESP32 rebooted (new code, or the port was opened)."""
        self.hello_at: float | None = None
        self.raw: str | None = None
        self.raw_since = 0.0
        self.wire: dict[int, int] = {}
        self.wire_at = 0.0
        self.pins: dict = {}
        self.pins_at = 0.0
        self.angle: int | None = None
        self.fn: str | None = None
        self.verdicts: dict[str, dict] = {}          # side -> last judgement since this boot
        self.last_line_at = 0.0

    def set_code(self, source: str) -> None:
        """The student says this is the code now on the board."""
        self.code = source
        self.sk = read_sketch(source)
        self.verdicts = {}

    def feed(self, ev: Event, now: float) -> None:
        self.last_line_at = now
        k = ev.kind
        if k == "HELLO":
            self.reset_board()
            self.hello_at = self.last_line_at = now
        elif k == "IR":
            v = ev.fields.get("v", "")
            if len(v) == 5 and set(v) <= {"0", "1"} and v != self.raw:
                self.raw, self.raw_since = v, now
        elif k == "WIRE":
            self.wire = {g: int(ev.fields.get(f"p{g}", "1") == "1") for g in WIRE_TESTED}
            self.wire_at = now
        elif k == "PINS":
            self.pins = {"set": _pins(ev.fields.get("set", "")), "read": _pins(ev.fields.get("read", "")),
                         "servo": int(ev.num("servo", -1)), "a": int(ev.num("a", -1))}
            self.pins_at = now
            if self.pins["a"] >= 0 and self.angle is None:
                self.angle = self.pins["a"]
        elif k == "SERVO":
            self.angle = int(ev.num("a", 0))
            self.fn = ev.fields.get("fn") if ev.fields.get("fn") not in (None, "-") else self.fn
        elif k == "FN":
            self.fn = ev.fields.get("fn") or self.fn

    # ═══ CALIBRATION ════════════════════════════════════════════════════
    def calibrate(self, which: str) -> str:
        if self.raw is None:
            raise RuntimeError("no sensor readings yet: is the ESP32 connected and running rdk.begin()?")
        self.calib[which] = self.raw
        self.calib["at"] = time.time()
        self.calib_path.parent.mkdir(parents=True, exist_ok=True)
        self.calib_path.write_text(json.dumps(self.calib))
        self.verdicts = {}
        return self.raw

    @property
    def calibrated(self) -> bool:
        return bool(self.calib.get("white") and self.calib.get("black"))

    def white_level(self) -> int | None:
        """What most sensors read on white (0 = LOW, 1 = HIGH)."""
        if not self.calibrated:
            return None
        w, b = self.calib["white"], self.calib["black"]
        lv = [int(w[i]) for i in range(5) if w[i] != b[i]]
        return max(set(lv), key=lv.count) if lv else None

    def lit(self) -> list[bool | None] | None:
        """Per sensor: sees white? None = can't tell (dead sensor). None overall = not calibrated."""
        if not self.calibrated or self.raw is None:
            return None
        w, b = self.calib["white"], self.calib["black"]
        return [None if w[i] == b[i] else self.raw[i] == w[i] for i in range(5)]

    # ═══ JUDGING ════════════════════════════════════════════════════════
    def _judge(self, now: float) -> None:
        """Once the line has sat still, did the servo go where the GOAL says?"""
        lit = self.lit()
        if lit is None or None in lit or self.angle is None or now - self.raw_since < STABLE_S:
            return
        if not self.hello_at or now - self.hello_at < 1.5:
            return
        side = side_of(lit)
        if side is None:
            return
        want = SIDE_ANGLE[side]
        inv = side_of([not v for v in lit])
        ok = abs(self.angle - want) <= TOL
        self.verdicts[side] = {"ok": ok, "angle": self.angle, "pattern": self.raw, "at": now,
                               "inverted": (not ok and inv is not None and abs(self.angle - SIDE_ANGLE[inv]) <= TOL)}

    def code_line(self, pattern: str) -> int | None:
        if not self.code:
            return None
        for i, ln in enumerate(self.code.split("\n"), 1):
            if re.search(pattern, re.sub(r"//.*", "", ln)):
                return i
        return None

    def code_pins(self) -> list[int] | None:
        """The 5-number pin list in the editor's code, if there is one."""
        m = re.search(r"\{\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*\}", strip_comments(self.code))
        return [int(x) for x in m.groups()] if m else None

    def look(self, now: float) -> tuple[list[Finding], set[str]]:
        """Everything wrong right now, and which checks this look covers
        (an open finding that is covered but no longer present is fixed)."""
        self._judge(now)
        out: list[Finding] = []
        covers: set[str] = set()
        fresh = lambda t: self.hello_at is not None and t > self.hello_at and now - t < 3.5

        # ---- wires
        if fresh(self.wire_at):
            covers |= {"hw:irpower"} | {f"hw:wire:{g}" for g in WIRE_TESTED}
            loose = [g for g in WIRE_TESTED if not self.wire.get(g, 1)]
            if len(loose) == len(WIRE_TESTED):
                out.append(Finding("hw:irpower", "hw", "sensor power",
                                   "The IR bar seems to have no power",
                                   "None of the sensor outputs I can test (GPIO 25, 32, 33) is driven: they all float. "
                                   "When all of them go quiet at once, it's usually the bar's power, not three loose wires.",
                                   "Check the IR bar's VCC goes to 3V3 and its GND to the GND pin beside GPIO 13.",
                                   suspects=["irpwr"]))
            else:
                for g in loose:
                    n = SENSOR_GPIO.index(g) + 1
                    out.append(Finding(f"hw:wire:{g}", "hw", "loose wire",
                                       f"Sensor {n}'s wire isn't making contact",
                                       f"GPIO {g} floats: nothing is driving it. That's where sensor {n} (OUT{n}) should be.",
                                       f"Push the jumper from the IR bar's OUT{n} firmly onto GPIO {g}, at both ends.",
                                       suspects=[GROUP[g]]))
        # ---- sensors that don't change (from calibration)
        if self.calibrated:
            w, b = self.calib["white"], self.calib["black"]
            for i in range(5):
                covers.add(f"hw:sensor:{i + 1}")
                if w[i] == b[i]:
                    g = SENSOR_GPIO[i]
                    out.append(Finding(f"hw:sensor:{i + 1}", "hw", "sensor adjustment",
                                       f"Sensor {i + 1} reads the same on white and black",
                                       f"During calibration sensor {i + 1} (GPIO {g}) gave {w[i]} on both. "
                                       "So it can't tell the line from the floor.",
                                       f"Check OUT{i + 1} → GPIO {g}, hold the bar 5–10 mm above the surface, "
                                       "and turn that sensor's little potentiometer until its LED changes between white and black.",
                                       suspects=[GROUP[g]]))

        # ---- the pins the code really uses (the ESP32 reports them)
        settled = self.hello_at is not None and self.pins_at > self.hello_at + 1.0 and now - self.pins_at < 3.5
        fn_read = "readSensors" if self.sk and "readSensors" in self.sk.functions else None
        pin_line = self.code_line(r"IR_PINS|\{\s*\d+\s*,\s*\d+\s*,\s*\d+\s*,\s*\d+\s*,\s*\d+\s*\}")
        if settled:
            covers |= {"code:pins:missing", "code:pins:extra", "code:noservo", "code:servopin"}
            read = set(self.pins.get("read", []))
            missing = [g for g in SENSOR_GPIO if g not in read]
            extra = sorted(read - set(SENSOR_GPIO))
            if missing:
                ns = [SENSOR_GPIO.index(g) + 1 for g in missing]
                out.append(Finding("code:pins:missing", "code", "pin numbers",
                                   "Your code doesn't read every sensor",
                                   f"The board never read GPIO {_and(missing)}, and that's where sensor{'s' if len(ns) > 1 else ''} "
                                   f"{_and(ns)} {'are' if len(ns) > 1 else 'is'} wired. Which pins does your code read?",
                                   "The sensors are on GPIO 25, 33, 32, 35, 34 (sensor 1 to 5): put exactly those in IR_PINS.",
                                   suspects=[GROUP[g] for g in missing], fn=fn_read, line=pin_line))
            if extra:
                out.append(Finding("code:pins:extra", "code", "pin numbers",
                                   "Your code reads a pin with nothing on it",
                                   f"The board read GPIO {_and(extra)}, but no wire goes there, so it reads noise.",
                                   "Only GPIO 25, 33, 32, 35 and 34 have sensors on them.",
                                   fn=fn_read, line=pin_line))
            sp = self.pins.get("servo", -1)
            sline = self.code_line(r"attach\s*\(") or self.code_line(r"SERVO_PIN")
            if sp < 0:
                out.append(Finding("code:noservo", "code", "servo setup", "The servo was never attached",
                                   "Your code didn't call servo.attach(...), so servo.write() has nothing to drive.",
                                   "In setup(): servo.attach(19);", suspects=["servo"], fn="setup", line=sline))
            elif sp != SERVO_PIN:
                out.append(Finding("code:servopin", "code", "pin numbers", "The servo is attached to the wrong pin",
                                   f"Your code attached the servo to GPIO {sp}, but its signal wire is on GPIO {SERVO_PIN}.",
                                   f"servo.attach({SERVO_PIN});", suspects=["servo"], fn="setup", line=sline))

        # ---- the editor's own pin list (order) and LIT
        cp = self.code_pins() if self.code else None
        if cp is not None:
            covers.add("code:order")
            if sorted(cp) == sorted(SENSOR_GPIO) and cp != SENSOR_GPIO:
                wrong = [i + 1 for i in range(5) if cp[i] != SENSOR_GPIO[i]]
                out.append(Finding("code:order", "code", "pin numbers", "The sensor pins are in the wrong order",
                                   f"You have the right pins, but in IR_PINS sensor {_and(wrong)} point at the wrong GPIO. "
                                   "Sensor 1 is the far left one.",
                                   "{25, 33, 32, 35, 34}: sensor 1 → 25, 2 → 33, 3 → 32, 4 → 35, 5 → 34.",
                                   suspects=[GROUP[SENSOR_GPIO[i - 1]] for i in wrong], fn=fn_read, line=pin_line))
        wl = self.white_level()
        lit_m = re.search(r"\bLIT\s*=\s*(HIGH|LOW|1|0)\b", strip_comments(self.code)) if self.code else None
        if wl is not None and lit_m:
            covers.add("code:polarity")
            code_lit = 1 if lit_m.group(1) in ("HIGH", "1") else 0
            if code_lit != wl:
                out.append(Finding("code:polarity", "code", "sensor logic", "Black and white are swapped",
                                   f"When a sensor sees white it reads {'HIGH' if wl else 'LOW'} (I measured it when you calibrated), "
                                   f"but your code says LIT = {lit_m.group(1)}. So it thinks the floor is the line.",
                                   f"const int LIT = {'HIGH' if wl else 'LOW'};",
                                   fn=fn_read, line=self.code_line(r"\bLIT\s*=")))
        # ---- where the servo went
        fn_s = self.fn if self.fn and self.fn != "-" else ("pointServo" if self.sk and "pointServo" in self.sk.functions else None)
        polarity_open = any(f.id == "code:polarity" for f in out)
        inverted = [s for s, v in self.verdicts.items() if v["inverted"]]
        if not lit_m and len(inverted) >= 2 and all(self.verdicts[s]["inverted"] for s in self.verdicts if not self.verdicts[s]["ok"]):
            covers.add("code:polarity")
            polarity_open = True
            out.append(Finding("code:polarity", "code", "sensor logic", "Black and white are swapped",
                               "The servo turns as if the floor were the line and the line were the floor.",
                               "Compare against the level a sensor reads on white (calibration) and flip it.", fn=fn_read))
        for side, v in self.verdicts.items():
            if polarity_open and v["inverted"]:
                continue                               # explained by the swapped LIT, not by the angle
            covers.add(f"code:angle:{side}")
            if v["ok"]:
                continue
            want = SIDE_ANGLE[side]
            out.append(Finding(f"code:angle:{side}", "code", "servo angle",
                               f"The line was {side.replace('middle', 'in the middle').replace('left', 'on the left').replace('right', 'on the right')}, the servo went to {v['angle']}°",
                               f"With the line {SIDE_WORDS[side]} your GOAL says turn to that side, "
                               f"but the servo sat at {v['angle']}°. Which write() runs for this case?",
                               f"Line {SIDE_WORDS[side]} → servo.write({want});",
                               suspects=["servo"], fn=fn_s,
                               line=(self.sk.line_of(fn_s) if self.sk and fn_s else None)))
        return out, covers

    # ═══ WHAT THE PAGE DRAWS ════════════════════════════════════════════
    def frame(self, now: float) -> dict:
        lit = self.lit()
        side = side_of(lit) if lit and None not in lit else None
        cp = self.code_pins() if self.code else None
        board_differs = False
        if cp and self.pins.get("read"):
            board_differs = set(cp) != set(self.pins["read"])
            sp = re.search(r"SERVO_PIN\s*=\s*(\d+)", strip_comments(self.code))
            if sp and self.pins.get("servo", -1) >= 0 and int(sp.group(1)) != self.pins["servo"]:
                board_differs = True
        return {"type": "frame", "p": self.project, "raw": self.raw, "reads": lit,
                "angle": self.angle, "want": SIDE_ANGLE.get(side) if side else None, "fn": self.fn,
                "wire": {str(g): v for g, v in self.wire.items()} if now - self.wire_at < 3.5 else {},
                "pins": self.pins if now - self.pins_at < 3.5 else {},
                "calibrated": self.calibrated, "calib": {k: self.calib.get(k) for k in ("white", "black")},
                "board_running": self.hello_at is not None and now - self.last_line_at < 3,
                "board_differs": bool(board_differs),
                "verdicts": {s: {"ok": v["ok"], "angle": v["angle"]} for s, v in self.verdicts.items()}}
