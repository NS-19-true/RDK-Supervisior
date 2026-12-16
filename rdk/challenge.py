"""═══ REVISION CHALLENGES: "Replace ___ with your code" ═════════════════
What it is:  after a session, a short sketch built from the student's own
             mistake patterns. Most of the code is already written; only
             the parts that test what they got wrong are left as ___.
How the blanks are chosen:
  • every concept they got wrong (from the error log) has spots in a
    template sketch, written ⟦concept|answer⟧ or ⟦concept:2|answer⟧;
  • a spot becomes ___ when its concept is chosen. Spots marked :2 only
    become blanks when the mistake is a PATTERN (it happened more than
    once, or in more than one session) — more practice where it's a habit;
  • the sketch is a new variation of the project (e.g. they got goLeft()
    wrong → the challenge asks for turnRight()), so it can't be copied;
  • hardware mistakes become wiring blanks: "Nano GND → L298N ___".
How it is passed: not by comparing text. The student runs it and the
             robot must DO what the GOALs say (same watchers as a session),
             and every wiring blank must be right.
"""
from __future__ import annotations

import re

from .report import build_report_data
from .sketch import BLANK
from .store import Store
from .watchers import CONCEPTS, concept_title

HEADER = """// ═══ REVISION CHALLENGE ═══════════════════════════
// {title}
// Built from your own mistakes: {topics}.
// Replace every ___ with your code, then press Run.
// You pass when the robot does what every GOAL says.
"""

# ═══ TEMPLATES (one per project) ═══════════════════════════════════════
TEMPLATES = {
    "car": ("Car: square dance", """
#include <RDK.h>

// ═══ SETTINGS ════════════════════════════════════
const int SPEED = 180;          // how fast to drive (0-255)

// ═══ BEHAVIOURS ══════════════════════════════════
// GOAL: drive the car forward
// HOW:  both wheels forward
void goForward() {
  RDK_FN();
  digitalWrite(RDK_IN1, ⟦drive-direction:2|HIGH⟧);  digitalWrite(RDK_IN2, ⟦drive-direction:2|LOW⟧);   // left wheel
  digitalWrite(RDK_IN3, ⟦drive-direction:2|HIGH⟧);  digitalWrite(RDK_IN4, ⟦drive-direction:2|LOW⟧);   // right wheel
  analogWrite(RDK_ENA, ⟦motor-speed|SPEED⟧);  analogWrite(RDK_ENB, ⟦motor-speed|SPEED⟧);
}

// GOAL: drive the car backward
// HOW:  both wheels backward
void goBackward() {
  RDK_FN();
  digitalWrite(RDK_IN1, ⟦drive-direction|LOW⟧);  digitalWrite(RDK_IN2, ⟦drive-direction|HIGH⟧);   // left wheel
  digitalWrite(RDK_IN3, ⟦drive-direction|LOW⟧);  digitalWrite(RDK_IN4, ⟦drive-direction|HIGH⟧);   // right wheel
  analogWrite(RDK_ENA, ⟦motor-speed:2|SPEED⟧);  analogWrite(RDK_ENB, ⟦motor-speed:2|SPEED⟧);
}

// GOAL: turn the car right on the spot
// HOW:  left wheel forward, right wheel backward
void turnRight() {
  RDK_FN();
  digitalWrite(RDK_IN1, ⟦turn-direction|HIGH⟧);  digitalWrite(RDK_IN2, ⟦turn-direction|LOW⟧);   // left wheel
  digitalWrite(RDK_IN3, ⟦turn-direction|LOW⟧);  digitalWrite(RDK_IN4, ⟦turn-direction|HIGH⟧);   // right wheel
  analogWrite(RDK_ENA, SPEED);  analogWrite(RDK_ENB, SPEED);
}

// GOAL: turn the car left on the spot
// HOW:  left wheel backward, right wheel forward
void turnLeft() {
  RDK_FN();
  digitalWrite(RDK_IN1, ⟦turn-direction:2|LOW⟧);  digitalWrite(RDK_IN2, ⟦turn-direction:2|HIGH⟧);   // left wheel
  digitalWrite(RDK_IN3, ⟦turn-direction:2|HIGH⟧);  digitalWrite(RDK_IN4, ⟦turn-direction:2|LOW⟧);   // right wheel
  analogWrite(RDK_ENA, SPEED);  analogWrite(RDK_ENB, SPEED);
}

// GOAL: stop both wheels
void stopCar() {
  RDK_FN();
  analogWrite(RDK_ENA, ⟦stopping|0⟧);  analogWrite(RDK_ENB, ⟦stopping|0⟧);
}

// ═══ SETUP (runs once) ═══════════════════════════
void setup() {
  rdk.begin();                  // connect to the supervisor
}

// ═══ LOOP (runs forever) ═════════════════════════
void loop() {
  goForward();  delay(1500);
  turnRight();  delay(900);
  goForward();  delay(1500);
  turnLeft();   delay(900);
  goBackward(); delay(1200);
  stopCar();    delay(800);
}
"""),
    "lf": ("Line follower: smooth laps", """
#include <RDK.h>

// ═══ SETTINGS ════════════════════════════════════
const int   BASE_SPEED = 140;   // cruising speed (0-255)
const float STEER      = ⟦gain-tuning|50⟧;    // how hard to steer back to the line

// ═══ BEHAVIOURS ══════════════════════════════════
// GOAL: work out where the line is under the sensor bar
// HOW:  negative = line on my left, 0 = centre, positive = on my right
float linePosition() {
  RDK_FN();
  int weight[5] = { ⟦sensor-weights|-2⟧, ⟦sensor-weights:2|-1⟧, 0, ⟦sensor-weights:2|1⟧, ⟦sensor-weights|2⟧ };   // far left ... far right
  float sum = 0;  int seen = 0;
  for (int i = 0; i < 5; i++) {
    if (rdk.lineSensor(i)) { sum += weight[i]; seen++; }
  }
  return seen ? sum / seen : 0;
}

// GOAL: follow the line, steering back towards it
// HOW:  line on my right -> left wheel faster than right
void followLine() {
  RDK_FN();
  float pos = linePosition();
  rdk.drive(BASE_SPEED ⟦steering-sign|+⟧ STEER * pos, BASE_SPEED ⟦steering-sign|-⟧ STEER * pos);
}

// ═══ SETUP (runs once) ═══════════════════════════
void setup() {
  rdk.begin();                  // connect to the supervisor
}

// ═══ LOOP (runs forever) ═════════════════════════
void loop() {
  followLine();
  delay(10);
}
"""),
    "bal": ("Self-balancer: stand tall", """
#include <RDK.h>

// ═══ SETTINGS ════════════════════════════════════
const float KP = ⟦gain-tuning|30⟧;            // push back harder the more I lean
const float KD = 5;             // ...and the faster I'm falling

// ═══ BEHAVIOURS ══════════════════════════════════
// GOAL: read how far I'm leaning forward, in degrees
float readTilt() {
  RDK_FN();
  return rdk.⟦angle-units|pitchDegrees⟧();
}

// GOAL: stay upright
// HOW:  when I lean forward, drive the wheels forward to catch myself
void balance() {
  RDK_FN();
  float angle = readTilt();
  float rate  = rdk.pitchRate();
  float push  = ⟦feedback-sign:2|KP⟧ * angle + ⟦feedback-sign:2|KD⟧ * rate;
  rdk.drive(⟦feedback-sign|push⟧, ⟦feedback-sign|push⟧);
}

// ═══ SETUP (runs once) ═══════════════════════════
void setup() {
  rdk.begin();                  // connect to the supervisor
}

// ═══ LOOP (runs forever) ═════════════════════════
void loop() {
  balance();
  delay(5);
}
"""),
}

GOALS = {"car": "Every move does what its GOAL says, in one full loop.",
         "lf": "Follow the line for 20 seconds without losing it.",
         "bal": "Stand up on your own for 8 seconds."}

# A short clue after each line with blanks: what kind of thing goes there.
CLUES = {"drive-direction": "HIGH or LOW?", "turn-direction": "HIGH or LOW?", "motor-speed": "how fast?",
         "stopping": "what speed is stopped?", "sensor-weights": "a number: - is left, + is right",
         "steering-sign": "+ or - ?", "gain-tuning": "a number", "angle-units": "which rdk function?",
         "feedback-sign": "what goes to the wheels?"}

# ═══ WIRING BLANKS (hardware concepts) ═════════════════════════════════
WIRING = {
    "motor-power": [("power-gnd", "Nano GND → L298N ___", ["GND"]),
                    ("power-bat", "Battery + → L298N ___", ["12V", "+12V", "VS", "VCC"])],
    "motor-wiring": [("motor-left", "Left motor → L298N ___ and OUT2", ["OUT1"]),
                     ("motor-enb", "Right wheel speed: Nano D6 → L298N ___", ["ENB"])],
    "battery": [("battery-v", "While the motors run, the battery must stay above about ___ V", "range:6:7")],
    "sensor-wiring": [("ir-s1", "Line sensor S1 (far left) → Nano pin ___", ["A0"]),
                      ("ir-vcc", "Line sensor bar VCC → Nano ___", ["5V", "+5V"])],
    "i2c-wiring": [("i2c-sda", "MPU-6050 SDA → Nano pin ___", ["A4"]),
                   ("i2c-scl", "MPU-6050 SCL → Nano pin ___", ["A5"])],
}

_SPOT = re.compile(r"⟦([\w-]+)(?::(\d))?\|([^⟧]*)⟧")


def render(project: str, picked: dict[str, int]) -> tuple[str, list[dict]]:
    """The challenge sketch with ___ for every picked concept's spots, and the
    list of blanks (line, concept, answer)."""
    title, body = TEMPLATES[project]
    out_lines, blanks = [], []
    for line in body.strip("\n").split("\n"):
        concepts_here = []

        def sub(m: re.Match) -> str:
            c, need, answer = m.group(1), int(m.group(2) or 1), m.group(3)
            if c in picked and picked[c] >= need:
                concepts_here.append((c, answer))
                return BLANK
            return answer
        line = _SPOT.sub(sub, line)
        if concepts_here:
            first = concepts_here[0]
            clue = "which SETTING?" if first[1] in ("KP", "KD") else CLUES.get(first[0], "")
            indent = line[:len(line) - len(line.lstrip())]
            note = f"{indent}// ↓ fill in: {clue}"
            if clue and note not in out_lines[-2:]:
                out_lines.append(note)
        out_lines.append(line)
        for c, answer in concepts_here:
            blanks.append({"concept": c, "answer": answer})
    sketch = "\n".join(out_lines)
    # line numbers of the blanks, counted in the final sketch
    return sketch, blanks


def check_wiring_answer(challenge: dict, qid: str, answer: str) -> bool:
    q = next((q for q in challenge["spec"].get("wiring", []) if q["id"] == qid), None)
    if not q:
        return False
    a = answer.strip().upper().replace(" ", "")
    if isinstance(q["accept"], str) and q["accept"].startswith("range:"):
        _, lo, hi = q["accept"].split(":")
        try:
            return float(lo) <= float(a.rstrip("V")) <= float(hi)
        except ValueError:
            return False
    return a in {x.upper() for x in q["accept"]}


def plan(store: Store, student_id: int) -> dict | None:
    """Which concepts to practise, where, and how hard — from the error log."""
    data = build_report_data(store, student_id)
    todo = [c for c in data["concepts"] if not c["revised"]]
    if not todo:
        return None

    def project_of(c: dict) -> str:
        fixed = CONCEPTS.get(c["concept"], {}).get("project")
        if fixed:
            return fixed
        seen = [e["channel"] for e in c["examples"] if e.get("channel") in TEMPLATES]
        return seen[-1] if seen else "car"

    code = [c for c in todo if CONCEPTS.get(c["concept"], {}).get("kind") == "code"]
    project = project_of(code[0] if code else todo[0])
    level = {c["concept"]: 2 if (c["occurrences"] > 1 or c["sessions"] > 1) else 1 for c in todo}
    picked = {c["concept"]: level[c["concept"]] for c in code if project_of(c) == project}
    picked = dict(list(picked.items())[:3])
    hw = [c["concept"] for c in todo if c["concept"] in WIRING][:2]
    return {"project": project, "picked": picked, "hardware": hw, "data": data}


def build(project: str, picked: dict[str, int], hardware: list[str]) -> dict:
    """The challenge spec stored in the database and emailed."""
    title, _ = TEMPLATES[project]
    topics = [concept_title(c).lower() for c in list(picked) + hardware]
    body, blanks = render(project, picked)
    sketch = HEADER.format(title=title, topics=", ".join(topics) or "a fresh run") + "\n" + body + "\n"
    lines = sketch.split("\n")
    i = 0
    for n, line in enumerate(lines, 1):
        for _ in range(line.count(BLANK) if not line.lstrip().startswith("//") else 0):
            if i < len(blanks):
                blanks[i]["line"] = n
                i += 1
    wiring = [{"id": qid, "q": q, "accept": accept, "concept": c}
              for c in hardware for qid, q, accept in WIRING[c]]
    return {"title": title, "project": project, "concepts": list(picked) + hardware, "levels": picked,
            "sketch": sketch, "blanks": blanks, "wiring": wiring, "goal": GOALS[project],
            "intro": f"Replace every ___ with your code ({len(blanks)} in the sketch"
                     + (f", {len(wiring)} in the wiring" if wiring else "") + "). " + GOALS[project]}


def create_challenge(store: Store, student_id: int) -> dict | None:
    p = plan(store, student_id)
    if not p or not (p["picked"] or p["hardware"]):
        return None
    spec = build(p["project"], p["picked"], p["hardware"])
    cid = store.create_challenge(student_id, spec["concepts"], spec)
    return store.challenge(cid)
