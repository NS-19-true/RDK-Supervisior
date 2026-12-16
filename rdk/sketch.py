"""═══ READING THE STUDENT'S SKETCH ══════════════════════════════════════
What it is:  finds every function and the GOAL / HOW comment above it.
Why:         the GOAL is what the student says a function should do. The
             robot compares it with what actually happens when the code
             runs. It never decides anything from the code alone.
Comment style the students use:
             // GOAL: turn the car left on the spot      (required)
             // HOW:  left wheel backward, right forward  (optional)
             void goLeft() { ... }
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

_FN = re.compile(r"^[ \t]*(?:void|float|int|bool|long|double)\s+(\w+)\s*\([^)]*\)\s*\{", re.M)


@dataclass
class Function:
    name: str
    line: int                 # line of the function header (1-based)
    goal: str = ""
    how: str = ""
    body: str = ""            # without comments
    kind: str = ""            # for car motion: forward/backward/left/right/stop


@dataclass
class Sketch:
    source: str
    functions: dict[str, Function] = field(default_factory=dict)
    settings: dict[str, float] = field(default_factory=dict)

    @property
    def goals(self) -> list[Function]:
        return [f for f in self.functions.values() if f.goal]

    def line_of(self, name: str) -> int | None:
        f = self.functions.get(name)
        return f.line if f else None


def strip_comments(s: str) -> str:
    return re.sub(r"//[^\n]*", "", re.sub(r"/\*.*?\*/", "", s, flags=re.S))


def goal_kind(goal: str) -> str:
    """The robot's own reading of a car GOAL line."""
    t = goal.lower()
    if re.search(r"\b(stop|halt|brake)\b", t):
        return "stop"
    if re.search(r"\bleft\b", t):
        return "left"
    if re.search(r"\bright\b", t):
        return "right"
    if re.search(r"backward|reverse|\bback\b", t):
        return "backward"
    if re.search(r"forward|ahead|straight", t):
        return "forward"
    return ""


GOAL_WORDS = {"forward": "drive forward", "backward": "drive backward", "left": "turn left",
              "right": "turn right", "stop": "stop"}


def read(source: str) -> Sketch:
    sk = Sketch(source)
    clean = strip_comments(source)
    for m in re.finditer(r"const\s+(?:int|float|long|double)\s+(\w+)\s*=\s*(-?[\d.]+)\s*;", clean):
        try:
            sk.settings[m.group(1)] = float(m.group(2))
        except ValueError:
            pass
    lines = source.split("\n")
    for m in _FN.finditer(source):
        depth, i = 0, m.end() - 1
        while i < len(source):
            if source[i] == "{":
                depth += 1
            elif source[i] == "}":
                depth -= 1
                if depth == 0:
                    break
            i += 1
        line = source.count("\n", 0, m.start()) + 1
        goal = how = ""
        j = line - 2
        while j >= 0 and lines[j].strip().startswith("//"):
            g = re.search(r"GOAL:\s*(.*)", lines[j])
            h = re.search(r"HOW:\s*(.*)", lines[j])
            if g and not goal:
                goal = g.group(1).strip()
            if h and not how:
                how = h.group(1).strip()
            j -= 1
        f = Function(m.group(1), line, goal, how, strip_comments(source[m.end():i]))
        f.kind = goal_kind(goal)
        sk.functions[f.name] = f
    return sk


def line_weights(sk: Sketch) -> list[float] | None:
    """The weight list in linePosition(), if it is written as a list."""
    f = sk.functions.get("linePosition")
    m = f and re.search(r"\[\s*5\s*\]\s*=\s*\{([^}]*)\}", f.body)
    if not m:
        return None
    try:
        return [float(x) for x in m.group(1).split(",")]
    except ValueError:
        return None


BLANK = "___"


def blanks_left(source: str) -> int:
    return strip_comments(source).count(BLANK)
