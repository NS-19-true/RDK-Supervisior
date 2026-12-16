"""═══ WATCHING: the robot judges what it actually did ═══════════════════
What it is:  plain rules, no AI. After the robot has done something (a
             car move finished, the line follower lost the line, the
             balancer fell over) it looks back at the samples world.py
             recorded and asks two questions, in this order:
               1. HARDWARE  did my body do what my code told it to?
               2. CODE      did my code tell my body what the GOAL says?
What it returns: findings, each with a stable id ("code:goLeft",
             "hw:battery", ...). The supervisor says new ones once and
             announces old ones as fixed when a later look no longer
             shows them. Each finding also names a CONCEPT, which the
             revision challenges are built from.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

from .sketch import GOAL_WORDS, Sketch, line_weights


@dataclass
class Finding:
    id: str
    kind: str                       # "code" or "hw"
    concept: str
    title: str
    text: str                       # what the robot says (a hint, never the answer)
    answer: str                     # hidden until the student asks
    suspects: list[str] = field(default_factory=list)   # wire groups to pulse
    fn: str | None = None
    line: int | None = None

    def to_dict(self) -> dict:
        return dict(self.__dict__)


# A verdict: what was found, and which open findings this look covers
# (an open finding that is covered but not found again counts as fixed).
Verdict = tuple[list[Finding], Callable[[str, dict], bool]]


def _pct(v: float) -> str:
    return f"{round(abs(v) * 100)}%"


def _describe(v: float) -> str:
    return "stopped" if abs(v) < 0.05 else f"{'forward' if v > 0 else 'backward'} at {_pct(v)}"


def _avg(xs) -> float:
    xs = list(xs)
    return sum(xs) / len(xs) if xs else 0.0


# ═══ HARDWARE: wheels against commands (all three projects) ═════════════
def wheel_checks(samples: list[dict]) -> list[Finding] | None:
    """None means "not enough driving seen to judge"."""
    used = [s for s in samples if abs(s["el"]) > 0.05 or abs(s["er"]) > 0.05]
    if len(used) < 10:
        return None

    def dead(o: str, e: str) -> float:
        asked = [s for s in used if abs(s[e]) > 0.05]
        return sum(1 for s in asked if abs(s[o]) < 0.02) / max(1, len(asked))

    weak = sum(1 for s in used if abs(s["ol"]) + abs(s["or"]) < 0.5 * (abs(s["el"]) + abs(s["er"]))) / len(used)
    vload = _avg(s["vload"] for s in used)
    dl, dr = dead("ol", "el") > 0.75, dead("or", "er") > 0.75
    if dl and dr:
        return [Finding("hw:nowheels", "hw", "motor-power", "Neither wheel moves",
                        "Your code isn't the problem here. You tell my wheels to turn, but neither of them moves. "
                        "Something between my brain and my motors isn't connected.",
                        "Check the common ground (Nano GND → L298N GND) and the battery wires to the "
                        "L298N's 12V and GND.", ["gnd", "bat"])]
    if dl or dr:
        side = "left" if dl else "right"
        return [Finding(f"hw:dead:{side}", "hw", "motor-wiring", f"The {side} wheel doesn't move",
                        f"Your code isn't the problem here. My {side} wheel doesn't move when you tell it to, "
                        f"but the other one does. Check the wires to my {side} motor.",
                        "Check OUT1/OUT2 → left motor, and the ENA, IN1 and IN2 wires from D5, D7 and D8." if dl else
                        "Check OUT3/OUT4 → right motor, and the ENB, IN3 and IN4 wires from D6, D9 and D10.",
                        ["ml" if dl else "mr", "ctrl"])]
    if weak > 0.5 and vload < 6.2:
        return [Finding("hw:battery", "hw", "battery", "Battery too weak for the motors",
                        "Your code isn't the problem here. I know what I want to do, but my body doesn't have "
                        "enough power to follow along. Check my battery.",
                        f"The battery reads {vload:.1f} V while the motors run. They need about 6.5 V or more. "
                        "Charge or replace the pack.", ["bat"])]
    return []


def _is_hw(fid: str, _rec: dict) -> bool:
    return fid.startswith("hw:")


# ═══ CAR ═══════════════════════════════════════════════════════════════
CAR_ANSWERS = {
    "forward": "Both wheels forward: <code>IN1 HIGH, IN2 LOW</code>, <code>IN3 HIGH, IN4 LOW</code>, "
               "and a speed on <code>ENA</code> and <code>ENB</code>.",
    "backward": "Both wheels backward: <code>IN1 LOW, IN2 HIGH</code>, <code>IN3 LOW, IN4 HIGH</code>, "
                "and a speed on <code>ENA</code> and <code>ENB</code>.",
    "left": "Left wheel backward (<code>IN1 LOW, IN2 HIGH</code>) and right wheel forward "
            "(<code>IN3 HIGH, IN4 LOW</code>).",
    "right": "Left wheel forward (<code>IN1 HIGH, IN2 LOW</code>) and right wheel backward "
             "(<code>IN3 LOW, IN4 HIGH</code>).",
    "stop": "Set both speeds to 0: <code>analogWrite(RDK_ENA, 0)</code> and <code>analogWrite(RDK_ENB, 0)</code>.",
}


def watch_car_move(sk: Sketch, fn: str, samples: list[dict]) -> Verdict:
    """A move (one function) has just finished: does it match its GOAL?"""
    f = sk.functions.get(fn)
    ss = [s for s in samples if s["fn"] == fn and s["age"] > 0.35]
    if not f or not f.kind or len(ss) < 3:
        return [], lambda fid, rec: False
    cl, cr = _avg(s["cl"] for s in ss), _avg(s["cr"] for s in ss)
    ok = {"forward": cl > .1 and cr > .1, "backward": cl < -.1 and cr < -.1, "left": cr - cl > .15,
          "right": cl - cr > .15, "stop": abs(cl) < .05 and abs(cr) < .05}[f.kind]
    mine = f"code:{fn}"
    if ok:
        return [], lambda fid, rec: fid == mine
    told = f"you told my left wheel {_describe(cl)} and my right wheel {_describe(cr)}"
    concept = {"left": "turn-direction", "right": "turn-direction", "forward": "drive-direction",
               "backward": "drive-direction", "stop": "stopping"}[f.kind]
    if f.kind == "stop":
        q = "What did you tell each wheel to make it stop?"
    elif f.kind in ("left", "right") and abs(cl - cr) < .05 and (abs(cl) > .05 or abs(cr) > .05):
        q = "How do two wheels make a car turn?"
    elif abs(cl) < .05 and abs(cr) < .05:
        q, concept = "Did you give my wheels a speed as well as a direction?", "motor-speed"
    else:
        q = f"You wrote “{f.how}” — is that what the code says?" if f.how else "Which way should each wheel go?"
    return [Finding(mine, "code", concept, f"{fn}() doesn't match its GOAL",
                    f"My GOAL in {fn}() says {GOAL_WORDS[f.kind]}, but {told}. {q}",
                    CAR_ANSWERS[f.kind], fn=fn, line=f.line)], lambda fid, rec: fid == mine


def watch_car_hardware(samples: list[dict]) -> Verdict:
    found = wheel_checks([s for s in samples if s["age"] > 0.35])
    if found is None:
        return [], lambda fid, rec: False
    return found, _is_hw


# ═══ LINE FOLLOWER ═════════════════════════════════════════════════════
def watch_lf(sk: Sketch, samples: list[dict], lost_line: bool, settled: bool, run_at: float) -> Verdict:
    """Every few seconds, and whenever the robot loses the line."""
    ss = samples
    if len(ss) < 30:
        return [], lambda fid, rec: False
    found: list[Finding] = []
    dead_eyes = [i for i in range(5)
                 if sum(1 for s in ss if s["truly"][i]) > 3 and not any(s["reads"][i] for s in ss)]
    if len(dead_eyes) == 5:
        found.append(Finding("hw:irpower", "hw", "sensor-wiring", "The sensor bar is silent",
                             "Your code isn't the problem here. None of my line sensors ever sees the line, even "
                             "when I'm right on it. Is my sensor bar powered?",
                             "Check the sensor bar's VCC → 5V and GND → GND wires.", ["irp"]))
    else:
        for i in dead_eyes:
            found.append(Finding(f"hw:eye{i}", "hw", "sensor-wiring", f"Sensor {i + 1} never sees the line",
                                 f"Your code isn't the problem here. My sensor number {i + 1} (from the left) never "
                                 "sees the line, even when it's right over it. Check its wire.",
                                 f"The wire from sensor S{i + 1} should go to Nano pin A{i}.", [f"s{i + 1}"]))
    wheels = wheel_checks(ss) or []
    found += wheels
    judged = [s for s in ss if s["true_pos"] is not None and abs(s["true_pos"]) >= 1 and abs(s["cl"] - s["cr"]) > 0.02]
    away = sum(1 for s in judged if (s["cl"] - s["cr"] > 0) != (s["true_pos"] > 0)) / max(1, len(judged))
    lp, fl = sk.functions.get("linePosition"), sk.functions.get("followLine")
    follow_line = fl.line if fl else None
    if len(judged) >= 8 and away > 0.6 and not dead_eyes:
        w = line_weights(sk)
        reversed_ = bool(w and len(w) == 5 and w[0] > w[4])
        found.append(Finding(
            "code:steer-away", "code", "sensor-weights" if reversed_ else "steering-sign", "Steers away from the line",
            "My GOAL says steer back towards the line, but I turn away from it. In linePosition(), which side does "
            "each weight say the line is on?" if reversed_ else
            "My GOAL says steer back towards the line, but I turn away from it. In followLine(), which wheel should "
            "go faster when the line is on my right?",
            "The weights are in reverse order. Use <code>{ -2, -1, 0, 1, 2 }</code> so a line on the right gives a "
            "positive position." if reversed_ else
            "Use <code>rdk.drive(BASE_SPEED + STEER * pos, BASE_SPEED - STEER * pos)</code>: when the line is on "
            "the right, the left wheel speeds up.",
            fn="linePosition" if reversed_ else "followLine",
            line=(lp.line if reversed_ and lp else follow_line)))
    elif lost_line and not found and away < 0.3:
        steer = sk.settings.get("STEER")
        found.append(Finding(
            "code:steer-weak", "code", "gain-tuning", "Steers too gently for the corners",
            "I turn the right way, but not hard enough, so I run wide on the corners. Look at your SETTINGS.",
            (f"<code>STEER</code> is {steer:g}. " if steer is not None else "") +
            "Try something around 45 so I can make the tight corners.", fn="followLine", line=follow_line))

    # Hardware is fixed as soon as a look no longer shows it. A code problem
    # only counts as fixed after a new upload and a long clean stretch (a
    # straight piece of track proves nothing about the corners).
    def covers(fid: str, rec: dict) -> bool:
        return fid.startswith("hw:") or (settled and rec["since"] < run_at)
    return found, covers


# ═══ SELF-BALANCER ═════════════════════════════════════════════════════
def watch_bal(sk: Sketch, samples: list[dict], fell: bool) -> Verdict:
    """When the robot falls over, and once after it has stood for 8 seconds."""
    if not fell:
        return [], lambda fid, rec: True
    ss = samples[-100:]
    if len(ss) <= 20:
        return [], lambda fid, rec: False
    bal, rt = sk.functions.get("balance"), sk.functions.get("readTilt")
    frozen = sum(1 for s in ss if not s["sensor_ok"]) > len(ss) * 0.5
    against = [1 if (s["push"] > 0) == (s["th"] > 0) else -1 for s in ss if abs(s["th"]) > 2 and abs(s["push"]) > 1]
    wrong_way = len(against) > 5 and sum(against) < 0
    vload = _avg(s["vload"] for s in ss)
    radians = bool(rt and "pitchRadians" in rt.body)
    line = bal.line if bal else None
    if frozen:
        f = Finding("hw:mpu", "hw", "i2c-wiring", "Tilt sensor stopped answering",
                    "Your code isn't the problem here. My tilt reading stopped changing, so I couldn't feel myself "
                    "falling. Check the wires to my motion sensor.",
                    "The MPU-6050 needs VCC → 5V, GND → GND, SDA → A4 and SCL → A5.", ["i2c", "mpup"])
    elif wrong_way:
        f = Finding("code:push-sign", "code", "feedback-sign", "Pushes the wrong way",
                    "When I lean forward, my wheels push me even further forward, so I fall flat on my face. "
                    "In balance(), which way should my wheels go when I lean?",
                    "Drive towards the lean: <code>float push = KP * angle + KD * rate;</code> "
                    "(no minus sign in front).", fn="balance", line=line)
    elif vload < 6.2:
        f = Finding("hw:battery", "hw", "battery", "Battery too weak for the motors",
                    "Your code isn't the problem here. I know how to catch myself, but my motors can't push hard "
                    "enough. Check my battery.",
                    f"The battery reads {vload:.1f} V under load. Charge or replace the pack.", ["bat"])
    elif radians and rt and "degree" in rt.goal.lower():
        f = Finding("code:units", "code", "angle-units", "Tilt in the wrong unit",
                    "My GOAL in readTilt() says degrees, but when I lean 10° it gives me about 0.17. So I think "
                    "I'm hardly leaning at all. What unit is that?",
                    "That is radians. Use <code>rdk.pitchDegrees()</code>, as the GOAL says.",
                    fn="readTilt", line=rt.line)
    else:
        kp = sk.settings.get("KP")
        f = Finding("code:weak", "code", "gain-tuning", "Pushes back too gently",
                    "When I lean, I push back the right way, but not hard enough to stand up again. "
                    "Look at your SETTINGS.",
                    (f"<code>KP</code> is {kp:g}. " if kp is not None else "") + "It has to beat gravity: try about 30.",
                    fn="balance", line=line)
    return [f], lambda fid, rec: True


# ═══ CONCEPTS: what each kind of mistake is about ══════════════════════
CONCEPTS = {
    "turn-direction":  {"title": "Turning: which wheel goes which way", "kind": "code", "project": "car"},
    "drive-direction": {"title": "Driving forward and backward (IN pins)", "kind": "code", "project": "car"},
    "motor-speed":     {"title": "Giving the motors a speed (ENA / ENB)", "kind": "code", "project": "car"},
    "stopping":        {"title": "Stopping the motors", "kind": "code", "project": "car"},
    "sensor-weights":  {"title": "Turning sensor readings into a position", "kind": "code", "project": "lf"},
    "steering-sign":   {"title": "Steering towards the line", "kind": "code", "project": "lf"},
    "gain-tuning":     {"title": "Tuning how hard to correct (STEER / KP)", "kind": "code", "project": None},
    "feedback-sign":   {"title": "Correcting in the right direction", "kind": "code", "project": "bal"},
    "angle-units":     {"title": "Angle units (degrees vs radians)", "kind": "code", "project": "bal"},
    "motor-power":     {"title": "Motor driver power and common ground", "kind": "hw", "project": None},
    "motor-wiring":    {"title": "Motor and driver wiring", "kind": "hw", "project": None},
    "battery":         {"title": "Battery voltage under load", "kind": "hw", "project": None},
    "sensor-wiring":   {"title": "Line sensor wiring", "kind": "hw", "project": "lf"},
    "i2c-wiring":      {"title": "Tilt sensor (I2C) wiring", "kind": "hw", "project": "bal"},
}


def concept_title(c: str) -> str:
    return CONCEPTS.get(c, {}).get("title", c)
