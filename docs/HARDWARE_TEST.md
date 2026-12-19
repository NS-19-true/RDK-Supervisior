# Hardware test 1: IR sensors → servo (real ESP32)

The first test on real hardware. It runs as a **separate app on port 8001**
(`rdk hardware`), so the simulator dashboard on port 8000 stays as it is.

**What the kit does:** whichever side of the 5-sensor IR bar sees the white line, the
servo turns to that side.

| The line is under… | Servo |
|---|---|
| sensors 1 and 2, or only 1 | 180° |
| only 2, 3 or 4 (or 2+3, 3+4) | 90° |
| sensors 4 and 5, or only 5 | 0° |
| none, or all five | keeps its last angle |

(The rule: take the middle of the sensors that see the line. At 1.5 or less it's left,
at 4.5 or more it's right, anything else is the middle.)

## Wiring

| From | To (ESP32 DevKitC) |
|---|---|
| Servo red (5 V) | **5V** (bottom left pin) |
| Servo brown (GND) | **GND** beside GPIO 19 |
| Servo orange (signal) | **GPIO 19** |
| IR bar VCC | **3V3** |
| IR bar GND | **GND** beside GPIO 13 |
| IR OUT1 … OUT5 | **GPIO 25, 33, 32, 35, 34**, in that order |

## What the supervisor checks

**From the board (the ESP32 reports it every second):**
- **Loose sensor wires on GPIO 25, 32 and 33.** The board pulls each pin up, then down.
  A wired sensor holds its level; a loose wire follows the pull. These three are the
  only pins tested this way: 34 and 35 have no pull resistors. A loose wire shows
  **amber** in the wiring view. If all three float, it's reported as "the IR bar has no
  power" rather than three loose wires.
- **The pins your code really uses:** which pins it reads, and which pin it attached
  the servo to. A sensor pin it never reads, or a pin it reads with nothing on it,
  shows **blue** in the wiring view. A servo on the wrong pin does too.
- **Where the servo went.** Once the line has stayed still for 0.6 s, the servo's angle
  is compared with the rule above, for the left, middle and right cases separately.
- **Sensors that don't change,** found by calibration.

**From the code in the editor:**
- `IR_PINS` with the right pins in the wrong order.
- `LIT` set to the opposite of what your sensors read on white (found from calibration).

Every mistake is logged, as in the simulator. It is announced once, and "That did it"
appears when the next check shows it's gone. At the end of the session you get a
report. Revision challenges aren't made from hardware sessions yet.

## One-time setup (Ubuntu)

1. **Install the Arduino IDE** (2.x) and the ESP32 boards: *Tools → Board → Boards
   Manager*, search **esp32**, install **esp32 by Espressif Systems**. If the download is
   slow from China, Espressif publishes a China mirror of the board index
   (`package_esp32_index_cn.json`). Add it under *File → Preferences → Additional
   boards manager URLs*.
2. **Install the RDK library** into the IDE (run from the project folder):
   ```bash
   mkdir -p ~/Arduino/libraries && cp -r firmware/RDK ~/Arduino/libraries/
   ```
3. **Let your user open the USB port** (one time; then log out and back in):
   ```bash
   sudo usermod -aG dialout $USER
   ```
4. **Install the new Python package** (`pyserial`) into the project's venv:
   ```bash
   pip install -e .
   ```

## Each test

1. Make the sketch the IDE can open:
   ```bash
   mkdir -p ~/Arduino/ir_servo && cp projects/ir_servo.cpp ~/Arduino/ir_servo/ir_servo.ino
   ```
   Open it, pick the board **ESP32 Dev Module** and the port (`/dev/ttyUSB0` or
   `/dev/ttyACM0`), and press **Upload**.
2. **Close the IDE's Serial Monitor**: only one program can use the port.
3. Start the supervisor:
   ```bash
   rdk hardware
   ```
   Open **http://127.0.0.1:8001**. It finds the ESP32 by itself. If it picks the wrong
   port, use `rdk hardware --serial /dev/ttyUSB0`.
4. Type your name, then **🎯 Calibrate**: the whole bar over white, press; over black,
   press.
5. Paste the code you uploaded into the editor and press **✅ I've uploaded this code**.
6. Move the white line under the sensors: left, middle, right. The strip at the bottom
   shows **left ✓ middle ✓ right ✓** when each case has been checked.

Every time you change the code: upload it with the IDE, close the Serial Monitor,
paste it into the editor and press the button again. Opening the port restarts the
ESP32, and that is expected.

## Try it without the board

```bash
rdk hardware --fake
```
This runs a pretend ESP32 that sends the same lines as the real one, through a
pseudo-terminal, so the serial path is the real one. When you press "I've uploaded
this code", it copies `IR_PINS`, `SERVO_PIN`, `LIT` and the three angles in
`pointServo()` from the editor, then behaves like that code. The line moves under the
sensors by itself. To loosen a wire, for a demo:
```bash
curl -X POST localhost:8001/api/fake -H 'content-type: application/json' -d '{"loose":[32]}'
```

## If something's wrong

| What you see | What to do |
|---|---|
| ⚠️ *no permission for /dev/ttyUSB0* | Step 3 of the setup, then log out and back in. |
| ⚠️ *… is busy* | Close the Arduino IDE's Serial Monitor (or the IDE). |
| *no ESP32 found* | Try another USB cable: some only carry power. Check `ls /dev/ttyUSB* /dev/ttyACM*`. |
| *Connected — waiting for the board* | The sketch needs `#include <RDK.h>` and `rdk.begin()` in `setup()`. Press the ESP32's EN button. |
| Servo jitters, never "checked" | A sensor wire floats (see the amber wire), or the line is between two sensors. |
| A sensor never lights | Turn its little potentiometer on the IR bar; hold the bar 5–10 mm above the surface. |

## Files

- `firmware/RDK/src/RDK_ESP32.h`, `RDK_ESP32.cpp`: the library on the ESP32. A
  background task reports the IR levels, the wire test and the pins the sketch uses.
  `RdkServo` is a small servo driver for ESP32 core 2.x and 3.x.
- `projects/ir_servo.cpp`: the starter sketch.
- `rdk/hw/`: the app. `link.py` (USB, finds and reconnects), `irservo.py` (the checks),
  `session.py` (logging), `server.py` (port 8001), `fake_esp.py` (the pretend board).
- `rdk/web/hw.html`, `hw.js`: the page. It uses the same `robot3d.js` and 3D parts: the
  sensor nose lights up as the real sensors do, and the turret turns with the servo.
- `protocol/SPEC.md`: the lines the ESP32 sends (`HELLO`, `IR`, `WIRE`, `PINS`, `SERVO`).
- `tests/test_hw.py`: the checks against the pretend board.

**Tested so far:** the firmware and starter sketch compile for ESP32 (Arduino core
3.0.7, checked as C++). The app is tested end to end with the pretend board. It has not
run on a real board yet: this test is the first time.
