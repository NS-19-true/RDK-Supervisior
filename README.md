# RDK — Robotics Learning Supervisor

A robotics kit on the screen that **talks to the student about their own code**.
The student writes real Arduino C++ for one of three robots. The robot runs that code,
watches what it actually does, and speaks up only when something doesn't match what the
student said it should do. After the session, the student gets a **revision challenge**
built from their own mistakes: a sketch where only the parts they got wrong are left as
`___` to fill in.

No hardware is needed: the Arduino Nano, L298N motor driver, motors, battery and sensors
are simulated. The student's sketch is compiled with `g++` and runs as a virtual Nano in
real time.

![The car project: the robot explains a mistake in goLeft()](docs/screen-car.png)

---

## Contents
1. [The three projects](#the-three-projects)
2. [Quick start](#quick-start)
3. [The screen](#the-screen)
4. [How students write code: GOAL comments](#how-students-write-code-goal-comments)
5. [How the robot judges](#how-the-robot-judges)
6. [What the robot can find](#what-the-robot-can-find)
7. [Revision challenges: "Replace ___ with your code"](#revision-challenges-replace-___-with-your-code)
8. [The simulated kit](#the-simulated-kit)
9. [AI models and email (optional)](#ai-models-and-email-optional)
10. [Command line](#command-line)
11. [Architecture and files](#architecture-and-files)
12. [Tests](#tests)
13. [Limits](#limits)

---

## The three projects

Each project starts with **working code**. Nothing is planted: every message the robot
gives comes from a change the student made (to the code, the wiring or the battery).

| Project | What it does | Its sensor |
|---|---|---|
| 🚗 **Car** | drives forward, turns left, forward, turns right, stops | none (wheels only) |
| 〰️ **Line follower** | follows a black track | a bar of 5 IR line sensors on A0–A4 |
| 🤸 **Self-balancer** | stands upright on two wheels | MPU-6050 tilt sensor on I2C (A4/A5) |

All three use the same drive kit: Arduino Nano → L298N → two DC motors, powered by a
2-cell battery pack.

---

## Quick start

On Ubuntu (a step-by-step version with explanations is in [STEPS.md](STEPS.md)):

```bash
sudo apt install python3 python3-venv python3-pip g++
```

```bash
cd ~/rdk && python3 -m venv .venv && source .venv/bin/activate
```

```bash
pip install -e .
```

```bash
rdk dashboard
```

Open **http://127.0.0.1:8000**, type a name and click **Start**.

### A 5-minute demo
1. **Car → ▶ Run.** The car drives its pattern. The robot says nothing: the code matches
   every GOAL.
2. In `goLeft()`, change the left wheel to `HIGH, LOW`. While you type, the status chip
   says *"You changed the code — press Run to upload it"* and the robot stays quiet
   (it keeps running the old program).
3. **▶ Run.** After the car tries to turn, the robot says: *"My GOAL in goLeft() says
   turn left, but you told my left wheel forward at 78% and my right wheel forward at
   78%. How do two wheels make a car turn?"* **🔍 Show me** selects the function in the
   editor. **Show the answer** reveals the fix (and this is logged).
4. Fix it and **▶ Run**: *"That did it — goLeft() now does what its GOAL says."*
5. **Wiring** view: click the wire from Nano GND to L298N GND. The robot: *"Your code
   isn't the problem here. You tell my wheels to turn, but neither of them moves…"*
   **🔍 Show me** makes the ground and battery wires pulse.
6. **Line follower:** reverse the weights to `{ 2, 1, 0, -1, -2 }`, or set `STEER = 2`.
   **Self-balancer:** put a minus in front of `KP`, or use `rdk.pitchRadians()`.
7. **End session.** The report lists what happened and how long each fix took, and shows
   the revision challenge (also emailed). **Do the challenge now** opens it.

---

## The screen

![The wiring view: an unplugged motor wire, the suspects pulse](docs/screen-wiring.png)

One screen, no tabs to hunt through:

- **Top bar:** the three projects, the student and session clock, **Present** (bigger
  text, code panel hidden, for showing to an audience), **▶ Run / ■ Stop**, **End
  session**.
- **Stage (left):** the robot, big.
  - **World:** the car arena, the line track, or the balancer seen from the side.
  - **Wiring:** the robot's kit. Click any wire to unplug it (it hangs loose) and click
    again to plug it back in. The 🔋 slider sets the battery voltage. **Reset wiring**
    puts everything back.
  - The **status chip** (top right): *Stopped*, *● Running your code*, *You changed the
    code — press Run*, *Upload failed: line 23: …*, or how many `___` are left.
  - The **speech bubble**: the robot's latest message, with **🔍 Show me**.
  - The **strip** (bottom): battery under load, wheel speeds, sensor bar, tilt, the
    function running now.
- **Side (right):** `main.cpp` (with a **Serial** tab), and **Your robot**: every message
  of this session, each with **Show the answer** behind a button. **GOALs I read** shows
  the GOAL comments the robot found in the code.

Colours mean one thing everywhere: **blue = code**, **amber = hardware**, **green =
fixed**.

---

## How students write code: GOAL comments

Every sketch uses the same structure, so it reads top to bottom:

```cpp
// ═══ PROJECT ═════════════════════════════════════
// Car: drive forward, turn left, turn right, stop.

#include <RDK.h>

// ═══ SETTINGS ════════════════════════════════════
const int SPEED = 200;          // how fast to drive (0-255)

// ═══ BEHAVIOURS ══════════════════════════════════
// GOAL: turn the car left on the spot
// HOW:  left wheel backward, right wheel forward
void goLeft() {
  RDK_FN();
  digitalWrite(RDK_IN1, LOW);   digitalWrite(RDK_IN2, HIGH);  // left wheel
  digitalWrite(RDK_IN3, HIGH);  digitalWrite(RDK_IN4, LOW);   // right wheel
  analogWrite(RDK_ENA, SPEED);  analogWrite(RDK_ENB, SPEED);
}

// ═══ SETUP (runs once) ═══════════════════════════
void setup() { rdk.begin(); }

// ═══ LOOP (runs forever) ═════════════════════════
void loop() { goLeft(); delay(1000); }
```

- `// GOAL:` (required) says **what** the function should achieve, in plain English.
  This is what the robot holds the code to.
- `// HOW:` (optional) says how. The robot quotes it back when the code does something
  else ("You wrote *left wheel backward* — is that what the code says?").
- `RDK_FN();` as the first line tells the robot which GOAL it is working on.

The RDK library gives beginners a few simple commands. Underneath they are ordinary pin
writes and sensor reads, so a broken wire breaks them the same way:

| Command | Does |
|---|---|
| `rdk.begin()` | connect to the supervisor (and wake the tilt sensor) |
| `rdk.drive(left, right)` | both wheels, −255 (backward) … 255 (forward) |
| `rdk.lineSensor(i)` | true if line sensor `i` (0 = far left … 4 = far right) sees the line |
| `rdk.pitchDegrees()`, `rdk.pitchRadians()` | how far the robot leans forward |
| `rdk.pitchRate()` | how fast it is tipping, degrees per second |
| `RDK_ENA, RDK_IN1 … RDK_IN4, RDK_ENB` | the kit's motor-driver pins (D5, D7, D8, D9, D10, D6) |

The starters are in [`projects/`](projects).

---

## How the robot judges

Plain rules, no AI ([`rdk/watchers.py`](rdk/watchers.py)). The principle: **the robot
only talks about what it actually did.**

1. **Nothing is judged while the student edits.** Once the code on screen differs from
   the code running, the robot goes quiet until **▶ Run**.
2. **It waits until it has seen enough.** The car is judged after each move finishes; the
   line follower every few seconds and whenever it loses the line; the balancer when it
   falls over, and once after it has stood for 8 seconds.
3. **Hardware first, then code.** First: *did my wheels do what my code told them?*
   (the commanded pins vs. what the wheels really did). Only then: *did my code tell
   them what the GOAL says?*
4. **Hints, not answers.** The message asks a question that points at the cause. The
   answer is behind **Show the answer**, and opening it is recorded.
5. **Fixed means seen working.** Each finding has a stable id. When a later look no
   longer shows it, the robot says *"That did it"* and the error log stores the time to
   fix. A line-follower code fix only counts after a new upload and 12 seconds on the
   line (a straight piece of track proves nothing about corners).

The robot never reads the wiring. It works out a hardware fault from symptoms (a wheel
that doesn't turn when told to, a sensor that never sees the line), like a teacher would.

---

## What the robot can find

| Project | Code (blue) | Hardware (amber) |
|---|---|---|
| Car | a move that doesn't match its GOAL (turns, forward/backward, stopping, no speed given) | neither wheel moves (ground / battery), one wheel dead (its motor wires), battery too weak |
| Line follower | steers away from the line (weights reversed in `linePosition()`, or the signs in `followLine()`), steers too gently for the corners (`STEER`) | one sensor never sees the line (its wire), the whole bar silent (its power), wheels/battery as above |
| Self-balancer | pushes the wrong way (sign), tilt in radians when the GOAL says degrees, pushes back too gently (`KP`) | tilt sensor stopped answering (I2C wires), battery too weak |

Each finding belongs to a **concept** (e.g. *Turning: which wheel goes which way*). The
report ranks concepts and the revision challenge practises them.

---

## Revision challenges: "Replace ___ with your code"

![A challenge passed: blanks filled, wiring blanks answered](docs/screen-challenge.png)

When a session ends ([`rdk/challenge.py`](rdk/challenge.py)):

1. **Rank** the student's concepts from the error log: how often, how long the fix took,
   whether they opened the answer, whether it happened in more than one session
   ([`rdk/report.py`](rdk/report.py)).
2. **Pick** up to three code concepts from one project, plus up to two hardware concepts.
3. **Write the sketch with blanks.** Each project has a challenge template, a *new
   variation* of the project (the car does a "square dance" with `turnRight()`,
   `turnLeft()`, `goBackward()`…), so it can't be solved by copying the session's code.
   Every spot that tests a chosen concept becomes `___`, with a clue above it:

   ```cpp
   // GOAL: turn the car right on the spot
   // HOW:  left wheel forward, right wheel backward
   void turnRight() {
     RDK_FN();
     // ↓ fill in: HIGH or LOW?
     digitalWrite(RDK_IN1, ___);  digitalWrite(RDK_IN2, ___);   // left wheel
     digitalWrite(RDK_IN3, ___);  digitalWrite(RDK_IN4, ___);   // right wheel
     analogWrite(RDK_ENA, SPEED);  analogWrite(RDK_ENB, SPEED);
   }
   ```

   Everything else is already written.
4. **More blanks for a pattern.** A mistake made once gets the blanks of one new
   instance (a wrong `goLeft()` → fill in `turnRight()`). A mistake made more than once,
   or in more than one session, is a habit: both turns become blanks.
5. **Hardware mistakes become wiring blanks**, e.g. *"Nano GND → L298N ___"*,
   *"MPU-6050 SDA → Nano pin ___"*.

| Concept | Blanks in the challenge |
|---|---|
| Turning | `HIGH`/`LOW` of the IN pins in `turnRight()` (and `turnLeft()` for a pattern) |
| Forward/backward | IN pins of `goBackward()` (and `goForward()`) |
| Motor speed | `analogWrite(RDK_ENA, ___)` |
| Stopping | the two speeds in `stopCar()` |
| Sensor weights | `{ ___, -1, 0, 1, ___ }` (all four for a pattern) |
| Steering sign | `rdk.drive(BASE_SPEED ___ STEER * pos, BASE_SPEED ___ STEER * pos)` |
| Gain tuning | `const float STEER = ___;` or `const float KP = ___;` |
| Feedback sign | `rdk.drive(___, ___);` (and `float push = ___ * angle + ___ * rate;`) |
| Angle units | `return rdk.___();` |

**Passing is not text matching.** The student presses **▶ Run** and the robot must *do*
what every GOAL says, judged by the same watchers as a session: for the car, one full
loop where every move matches its GOAL; for the line follower, 20 seconds on the line;
for the balancer, standing for 8 seconds. The wiring blanks are checked as they are
typed. Any correct code passes, not only the one in the answer key.

The challenge is **emailed** with the report (the sketch is in the email with every
`___` highlighted, and attached as a `.cpp`) and **offered at the start of the next
session**. The scheduler (`rdk scheduler`) sends it ahead of each student's next session.

---

## The simulated kit

[`rdk/wiring.py`](rdk/wiring.py), [`rdk/world.py`](rdk/world.py),
[`rdk/simboard.py`](rdk/simboard.py), [`sim/hostcore`](sim/hostcore).

- **Compile:** the sketch is compiled with `g++` together with the RDK library and a
  stand-in Arduino core. Builds are cached.
- **Run:** the program runs as a separate process. Its `digitalWrite`/`analogWrite`
  calls come out as `#SIM PIN` / `#SIM PWM` lines. About 200 times a second the
  simulator sends back the sensor readings (line sensors on `analogRead(A0..A4)`, the
  MPU-6050 over a virtual I2C bus). See [`protocol/SPEC.md`](protocol/SPEC.md).
- **Electrics:** a pin only reaches the L298N if its wire is plugged in. The driver
  needs a common ground with the Nano and the battery on 12V/GND, and loses about 2 V.
  A motor needs about 1.5 V to start. The battery sags 0.35 V per running motor.
- **Physics:** the car and line follower are two-wheel drives seen from above. The
  balancer is an inverted pendulum with a small bump every 3 seconds. If the line
  follower loses the line for 1.5 s it is put back at the start; a fallen balancer is
  stood back up after 2.5 s.

| Wire | Group (what the robot calls it) |
|---|---|
| Nano D5/D7/D8/D9/D10/D6 → L298N ENA/IN1/IN2/IN3/IN4/ENB | control wires |
| Nano GND → L298N GND | common ground |
| Battery + / − → L298N 12V / GND | battery |
| L298N OUT1/OUT2 → left motor, OUT3/OUT4 → right motor | motor wires |
| Nano 5V / GND → line bar VCC / GND; A0…A4 → S1…S5 | line sensor power, sensors |
| Nano 5V / GND → MPU VCC / GND; A4 → SDA; A5 → SCL | tilt sensor power, I2C |

---

## AI models and email (optional)

Everything works without AI: the robot's messages are written rules. When a model is
configured, it only writes the friendly summary paragraph in the emailed report.
Providers are OpenAI-compatible and tried in order. Answers are cached in
`data/llm_cache.json`.

| Variable | Provider |
|---|---|
| `ZHIPUAI_API_KEY` (+ `RDK_GLM_MODEL`, default `glm-4.7-flash`) | Zhipu GLM |
| `SILICONFLOW_API_KEY` (+ `RDK_SILICONFLOW_MODEL`) | SiliconFlow |
| `MODELSCOPE_API_KEY` (+ `RDK_MODELSCOPE_MODEL`) | ModelScope |
| `RDK_OLLAMA_MODEL` (+ `RDK_OLLAMA_URL`) | local Ollama (offline) |

`rdk --no-ai …` or `RDK_LLM_DISABLE=1` turns AI off.

**Email:** set `RDK_SMTP_HOST` (e.g. `smtp.qq.com`), `RDK_SMTP_USER` and `RDK_SMTP_PASS`
(the SMTP authorisation code). `RDK_SMTP_PORT` (465) and `RDK_SMTP_FROM` are optional.
Without them every email is saved as an `.eml` file in `data/outbox/`.

---

## Command line

```bash
rdk dashboard [--port 8000]          # the web app
rdk check car [my_car.cpp]           # run a sketch (default: the starter) and print what the robot said
rdk report STUDENT [--send]          # build the report + challenge, print the challenge sketch
rdk scheduler [--lead-hours 12]      # email each student's challenge before their next session
rdk students                         # list students
```

To start again from nothing, stop the app and delete the `data/` folder.

---

## Architecture and files

```
 browser (rdk/web)  ── Run / edits / wire clicks ──►  server.py (FastAPI)
        ▲                                                  │
        │ live events (frames, messages, serial)           ▼
        └──────────────────────────────────────────  session.py  (the supervisor)
                                                      │        │          │
                         simboard.py ◄── compile ─────┘        │          └─► store.py (SQLite error log)
             g++ sketch process ◄─► world.py physics           │
                    │ pins, FN lines         │ samples          ▼
                    └────────────────────────┴──────────►  watchers.py  (judge: hardware, then code)

 End session ─► revision.py: report.py (rank) ─► challenge.py (blanks) ─► mailer.py (SMTP or outbox)
```

| Path | What it is |
|---|---|
| `projects/*.cpp` | the three starter sketches |
| `firmware/RDK/src` | the RDK library students include |
| `sim/hostcore` | the stand-in Arduino core (timing, pins, `analogRead`, virtual MPU-6050) |
| `rdk/wiring.py` | the kit: wires per project, motor driver, battery, sensors |
| `rdk/world.py` | physics for the three robots, the line track, samples |
| `rdk/simboard.py` | compile, run the sketch process, real-time loop |
| `rdk/sketch.py` | reads GOAL / HOW comments and settings, counts `___` |
| `rdk/watchers.py` | the robot's judgement, its messages, the concepts |
| `rdk/session.py` | sessions, silence while editing, new/fixed findings, challenge grading |
| `rdk/report.py`, `challenge.py`, `revision.py`, `mailer.py` | after the session |
| `rdk/server.py`, `rdk/web/` | the dashboard |
| `docs/mockup/index.html` | the clickable design mockup the dashboard was built from |

Every file starts with a plain-English header saying what it is and how it fits in.

---

## Tests

```bash
pip install -e ".[dev]" && python -m pytest
```

22 tests, about a minute:
- the kit model, the sketch reader and the watchers on made-up data;
- **real compiled sketches on the simulated robots**: a working car says nothing; a
  wrong `goLeft()` is found; an unplugged ground is hardware; reversed line weights are
  found; the balancer stands, and a wrong sign is found; the robot stays quiet after an
  edit;
- the revision chain: ranking, blanks for one mistake vs. a pattern, a filled challenge
  compiles, the email contains the blank sketch.

---

## Limits

- The physics is simple and tuned for teaching, not engineering accuracy.
- The robot's judgement covers the mistakes in the table above. A sketch can be wrong in
  ways it doesn't recognise; then it stays quiet rather than guess.
- The GOAL reader understands plain words for the car's moves (forward, backward, left,
  right, stop). Other GOALs are listed but not checked one by one; the project's overall
  behaviour (staying on the line, staying upright) is checked instead.
