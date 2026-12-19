# RDK: the robot that teaches you to build it

![The RDK kit: one core, snap-on modules](hardware/stills/hw-kit.jpg)

**RDK is a robotics kit for beginners that watches its own behaviour and coaches the
student.** You snap the robot together and write its code. When the robot doesn't do
what you said it should, it tells you why: in your code or in your wiring. Every
mistake is logged. Before your next session you get a revision challenge built from
your own mistakes.

---

## The problem

A beginner's robot fails silently. The wheels don't turn, or the car spins when it
should go straight, and the student can't tell if it's the code, a loose wire or a flat
battery. A teacher can't stand next to every student, and by next week the lesson
is forgotten.

RDK puts a patient teacher inside the robot.

---

## How it works

### 1. Snap it together, and its twin appears on screen

The kit is one **core** with magnetic snap ports. Wheels or legs click onto the sides,
a caster or a line-sensor nose onto the front, a sonar turret onto the top. The same
core becomes a different robot for each lesson.

| Car | Line follower | Self-balancer | Walker |
|---|---|---|---|
| ![Car](hardware/stills/hw-car.jpg) | ![Line follower](hardware/stills/hw-lf.jpg) | ![Self-balancer](hardware/stills/hw-bal.jpg) | ![Walker](hardware/stills/hw-legs.jpg) |

Every module carries an ID, so the kit knows what is attached. The dashboard shows a
**live 3D replica** of the robot you built. Its wheels turn when yours do, its line
sensors light up when they see the line, and the balancer leans as it balances. Drag to
turn it, click any part to see what it is.

![The dashboard's 3D view: the robot looks at the left wheel pod, which glows](docs/screen-3d.jpg)

### 2. Write the code, and say what it should do

The code editor sits next to the robot. Students write real Arduino C++. Above each
function they write one plain-English comment saying what it should do:

```cpp
// GOAL: turn the car left on the spot
// HOW:  left wheel backward, right wheel forward
void goLeft() {
  RDK_FN();
  digitalWrite(RDK_IN1, LOW);   digitalWrite(RDK_IN2, HIGH);  // left wheel
  digitalWrite(RDK_IN3, HIGH);  digitalWrite(RDK_IN4, LOW);   // right wheel
  analogWrite(RDK_ENA, SPEED);  analogWrite(RDK_ENB, SPEED);
}
```

That `GOAL` is the promise the robot holds the code to.

### 3. Press Run, and the robot watches itself

While you type, the robot stays quiet. Press **▶ Run** and it runs your code and
watches what it *actually* does. If everything matches your GOALs, it says nothing.

### 4. When something is wrong, it guides you to the fix

It first asks: *did my wheels do what my code told them?* If not, the problem is the
**hardware**. Only then does it ask: *did my code tell them what the GOAL says?* If not,
the problem is the **code**.

**A code problem** (blue): it names the function and asks a question that points at
the cause. **🔍 Show me** selects the function in the editor.

![A code problem: goLeft() drives both wheels forward](docs/screen-code.jpg)

**A hardware problem** (amber): it works it out from what happened, like a teacher
would. *"My left wheel doesn't move when you tell it to, but the other one does."*
**🔍 Show me** makes the part glow on the 3D robot and the wires to check pulse
in the wiring view.

![The wiring view: the wires to check pulse](docs/screen-wiring.png)

Hints come first. The answer is behind a **Show the answer** button, and opening it is
noted. When the robot sees the fix working, it says *"That did it"* (green).

### 5. Every mistake is logged

**End session** gives a report: every mistake, code or hardware, and how long each
took to fix. It is emailed to the student.

![The session report](docs/screen-report.jpg)

### 6. Before the next session: revision made from your own mistakes

The log is turned into a **revision challenge**, a new robot program where only the
parts you got wrong are left blank: *"Replace `___` with your code."* A mistake made once
gets one blank. A mistake you keep repeating gets more. Wiring mistakes become wiring
questions.

The challenge is emailed before the next session and offered when it starts:

![The challenge is waiting at the start of the next session](docs/screen-offer.jpg)

You pass when the **robot does what every GOAL says**, not by matching an answer key. Any
correct code passes.

![Challenge passed](docs/screen-passed.jpg)

---

## Everything it does, in plain words

- **Real code, real robot.** Students write the same Arduino C++ they would use
  anywhere.
- **Plain-English goals.** One comment per function says what it should do; the robot
  checks against it.
- **Quiet while you think.** No messages while you type, only after you run.
- **Code or hardware?** It tells the two apart, the hardest thing for a beginner.
- **Hints before answers.** It asks a guiding question first and keeps the answer
  behind a button.
- **Show me.** Jumps to the function, pulses the wires to check, or lights up the part
  on the 3D robot.
- **A face that reacts.** The robot's screen eyes turn amber, blue or green and look at
  the problem; its speaker mouth moves when it talks.
- **Break it on purpose.** Unplug any wire or drain the battery and see what the robot
  says.
- **Knows when you've fixed it,** and records how long it took.
- **A report after every session,** emailed to the student.
- **Revision made for you:** a challenge built from your own mistakes, harder for
  repeated ones, waiting before the next session.
- **Present mode** for showing it to a class.
- **Works offline.** No AI needed. An AI model (GLM, SiliconFlow, ModelScope or a local
  Ollama) can optionally write the friendly summary in the report.

---

## The hardware

![The face: screen eyes, a speaker mouth, microphone ears](hardware/stills/hw-face.jpg)

The robot has a face: two small screens for **eyes**, a **speaker** for a mouth and two
**microphones** for ears.

![Inside the core](hardware/stills/hw-inside.jpg)

Inside the core is one custom board:

- **two ESP32s.** One keeps track of the robot's state (what is attached, battery,
  faults). The other runs the student's code and streams what happens to the PC over
  Wi-Fi.
- an **L293D** motor driver and an **MPU-6050** motion sensor
- two **INMP441** microphones and a small speaker amplifier
- two **18650** batteries

Modules: black TT gear motors and wheels, a 5-sensor IR line array, an ultrasonic
sensor on a servo, and servo legs for teaching inverse kinematics.

Every shell part is designed to be 3D-printed. They were checked against the real
parts' sizes and for fit:

| The parts, ready to print | How they go together |
|---|---|
| ![Printable parts](hardware/stills/parts-plate.jpg) | ![Assembled car, lid lifted](hardware/stills/parts-car.jpg) |

Print files, parts list and the snap-port pinout: [`hardware/README.md`](hardware/README.md).

---

## Try it

On Ubuntu with Python 3 and `g++` (every step explained in [STEPS.md](STEPS.md)):

```bash
cd ~/rdk && python3 -m venv .venv && source .venv/bin/activate
```

```bash
pip install -e .
```

```bash
rdk dashboard
```

Open **http://127.0.0.1:8000**, type a name and click **Start**. Press **▶ Run**, then
break something: change a wheel in `goLeft()`, or click **Wiring** and unplug a wire.
Click **3D** to see the robot.

---

## Where it stands

- **Working now:** the full dashboard (code editor, live robot, 3D replica, wiring,
  coaching, reports, revision challenges, email) for the car, line follower and
  self-balancer. The robot is **simulated**: the student's code is compiled and runs
  against a virtual robot, so no hardware is needed, and the 3D replica follows the
  project you pick.
- **Designed:** the physical kit, as a 3D model with printable parts.
- **Started:** the first real-hardware test, an ESP32 with an IR sensor bar and a servo,
  supervised live over USB (`rdk hardware`, port 8001). See
  [docs/HARDWARE_TEST.md](docs/HARDWARE_TEST.md).
- **Next:** build the board, connect the rest of the real kit, and add the walker
  lessons.

---

## More

- [STEPS.md](STEPS.md): install and run it, step by step
- [docs/TECHNICAL.md](docs/TECHNICAL.md): how the robot judges, how challenges are
  built, the simulator, settings, code layout and tests
- [docs/HARDWARE_TEST.md](docs/HARDWARE_TEST.md): the first real-hardware test (ESP32,
  IR sensors → servo)
- [hardware/README.md](hardware/README.md): printing and building the kit
