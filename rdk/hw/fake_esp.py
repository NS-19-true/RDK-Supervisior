"""═══ A PRETEND ESP32, FOR TRYING `rdk hardware` WITHOUT THE KIT ════════
What it is:  a thread that writes the same #RDK1 lines the real firmware
             sends, into a pseudo-terminal that the app then opens like a
             USB port. So everything after the cable is tested for real.
What it runs: the code in the editor, roughly. When you press "I've uploaded
             this code" it picks up IR_PINS, SERVO_PIN, LIT and the three
             servo.write(...) angles in pointServo() (left, right, middle,
             in the order the starter writes them) and behaves like that.
The line:    moves on its own under the sensors (every 2.5 s) unless the
             page sets it. Loose wires and dead sensors can be faked too
             (POST /api/fake, only with --fake).
"""
from __future__ import annotations

import os
import random
import re
import threading
import time

SENSOR_GPIO = [25, 33, 32, 35, 34]        # how the kit is really wired: sensor 1..5
WIRE_TESTED = [25, 32, 33]
PATTERNS = [[1, 1, 0, 0, 0], [0, 0, 1, 0, 0], [0, 0, 0, 1, 1], [0, 1, 1, 0, 0],
            [1, 0, 0, 0, 0], [0, 0, 1, 1, 0], [0, 0, 0, 0, 1], [0, 0, 0, 0, 0]]


def code_model(source: str) -> dict:
    """What the fake 'flashes' from the editor's code."""
    m = {"pins": list(SENSOR_GPIO), "servo": 19, "lit": 0, "angles": [180, 0, 90]}
    clean = re.sub(r"//[^\n]*", "", source)
    a = re.search(r"IR_PINS\s*\[\s*\d*\s*\]\s*=\s*\{([^}]*)\}", clean)
    if a:
        try:
            m["pins"] = [int(x) for x in a.group(1).split(",") if x.strip()]
        except ValueError:
            pass
    s = re.search(r"SERVO_PIN\s*=\s*(\d+)", clean)
    if s:
        m["servo"] = int(s.group(1))
    if re.search(r"\battach\s*\(", clean) is None:
        m["servo"] = -1
    lit = re.search(r"\bLIT\s*=\s*(HIGH|LOW|1|0)\b", clean)
    if lit:
        m["lit"] = 1 if lit.group(1) in ("HIGH", "1") else 0
    ps = re.search(r"void\s+pointServo\s*\([^)]*\)\s*\{(.*?)\n\}", clean, re.S)
    if ps:
        w = [int(x) for x in re.findall(r"write\s*\(\s*(\d+)\s*\)", ps.group(1))]
        if len(w) >= 3:
            m["angles"] = w[:3]
    return m


class FakeEsp:
    def __init__(self) -> None:
        self.master, slave = os.openpty()
        self.path = os.ttyname(slave)
        self._slave = slave               # kept open so the pty stays alive
        self.lock = threading.Lock()
        self.auto = True
        self.line = [0, 0, 1, 0, 0]       # 1 = white under that sensor
        self.loose: set[int] = set()      # GPIOs with a loose wire
        self.dead: set[int] = set()       # sensors (1..5) stuck at one level
        self.code = code_model("")
        self.reboot()
        threading.Thread(target=self._run, daemon=True, name="fake-esp").start()

    # ---- what the page can change
    def flash(self, source: str) -> None:
        with self.lock:
            self.code = code_model(source)
            self.reboot()

    def set(self, line=None, auto=None, loose=None, dead=None) -> None:
        with self.lock:
            if line is not None:
                self.line, self.auto = [1 if v else 0 for v in line][:5], False
            if auto is not None:
                self.auto = bool(auto)
            if loose is not None:
                self.loose = set(int(p) for p in loose)
            if dead is not None:
                self.dead = set(int(s) for s in dead)

    def reboot(self) -> None:
        self.t0 = time.monotonic()
        self.angle = -1
        self.set_pins: set[int] = set()
        self.read_pins: set[int] = set()
        self.hello = False

    # ---- the pretend board
    def _ms(self) -> int:
        return int((time.monotonic() - self.t0) * 1000)

    def _say(self, line: str) -> None:
        try:
            os.write(self.master, (line + "\r\n").encode())
        except OSError:
            pass

    def _level(self, gpio: int) -> int:
        """What digitalRead(gpio) gives right now."""
        if gpio in self.loose or gpio not in SENSOR_GPIO:
            return random.randint(0, 1)          # floating
        s = SENSOR_GPIO.index(gpio)
        if s + 1 in self.dead:
            return 1
        return 0 if self.line[s] else 1          # this IR board pulls low on white

    def _run(self) -> None:
        last_ir, last_slow, last_move = "", 0.0, time.monotonic()
        while True:
            time.sleep(0.02)
            with self.lock:
                now = time.monotonic()
                if not self.hello:
                    self._say("ets Jun  8 2016 00:22:57")          # boot noise, like the real one
                    self._say("#RDK1 HELLO fw=0.3 board=esp32 kit=irservo")
                    self.hello = True
                    c = self.code
                    self.set_pins = set(c["pins"])
                    if c["servo"] >= 0:
                        self.angle = 90
                if self.auto and now - last_move > 2.5:
                    self.line = random.choice([p for p in PATTERNS if p != self.line])
                    last_move = now
                # the sketch's loop(): readSensors(); pointServo();
                c = self.code
                seen = []
                for g in c["pins"]:
                    self.read_pins.add(g)
                    seen.append(self._level(g) == c["lit"])
                lit = [i + 1 for i, v in enumerate(seen) if v]
                if c["servo"] >= 0 and 0 < len(lit) < len(seen):
                    mid = sum(lit) / len(lit)
                    a = c["angles"][0] if mid <= 1.5 else c["angles"][1] if mid >= 4.5 else c["angles"][2]
                    if a != self.angle:
                        self.angle = a
                        self._say(f"#RDK1 SERVO t={self._ms()} pin={c['servo']} a={a} fn=pointServo")
                ir = "".join(str(self._level(g)) for g in SENSOR_GPIO)
                if ir != last_ir or now - last_slow > 1.0:
                    self._say(f"#RDK1 IR t={self._ms()} v={ir}")
                    last_ir = ir
                if now - last_slow > 1.0:
                    last_slow = now
                    w = " ".join(f"p{g}={0 if g in self.loose else 1}" for g in WIRE_TESTED)
                    self._say(f"#RDK1 WIRE t={self._ms()} {w}")
                    j = lambda s: ",".join(str(p) for p in sorted(s)) or "-"
                    self._say(f"#RDK1 PINS t={self._ms()} set={j(self.set_pins)} read={j(self.read_pins)} "
                              f"servo={c['servo']} a={self.angle}")
                    self._say(f"#RDK1 FN t={self._ms()} fn=pointServo")
