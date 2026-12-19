# RDK protocol — version 1

The simulated robot sends one line per event. The supervisor reads these lines
(which function is running, which pins the code set) and the simulator's
record of what the robot really did; it never looks at the wiring itself, so it
has to work out what is wrong from symptoms, the same way a teacher would.

## Lines from the RDK library (`#RDK1 ...`)

Sent by `firmware/RDK` running inside the student's sketch. Fields are
`key=value`, separated by single spaces. `t` is `millis()`.

| Type    | Example | Meaning |
|---------|---------|---------|
| `HELLO` | `#RDK1 HELLO fw=0.2` | `rdk.begin()` ran: the board started. |
| `I2C`   | `#RDK1 I2C t=1203 st=0` | The tilt sensor's status **changed**. `st`: 0 OK, 2 address not acknowledged, 4 bus error, 5 short read. |
| `OUT`   | `#RDK1 OUT t=1204 fn=readPitch ch=pitch v=0.0312` | A value the student reported with `RDK_REPORT("pitch", value)`. |
| `FN`    | `#RDK1 FN t=2040 fn=goLeft` | The sketch started a function marked with `RDK_FN();`. A function called again within 100 ms (a fast loop) is not announced again. |

## Lines from the real ESP32 kit (`#RDK1 ...` over USB, 115200 baud)

Sent by `firmware/RDK/src/RDK_ESP32.cpp`. The board resets when the laptop opens
the port, so the supervisor always starts with `HELLO`.

| Type    | Example | Meaning |
|---------|---------|---------|
| `HELLO` | `#RDK1 HELLO fw=0.3 board=esp32 kit=irservo` | `rdk.begin()` ran on the ESP32. |
| `IR`    | `#RDK1 IR t=5120 v=11000` | What the five IR outputs (sensor 1..5 on GPIO 25, 33, 32, 35, 34) read, `1` = HIGH. Sent when it changes, and every second. Which level means "sees the line" is learned by calibration on the laptop. |
| `WIRE`  | `#RDK1 WIRE t=6000 p25=1 p32=1 p33=0` | The wire test, every second: `1` = the pin is driven by a sensor, `0` = it floats (loose wire). Only these three pins have the pull resistors the test needs. |
| `PINS`  | `#RDK1 PINS t=6000 set=25,32,33,34,35 read=25,32,33,34,35 servo=19 a=90` | Pins the sketch set with `pinMode`, pins it has read, the servo pin it attached (`-1`: none) and the last angle (`-1`: never written). Every second. |
| `SERVO` | `#RDK1 SERVO t=6020 pin=19 a=180 fn=pointServo` | The code commanded a new servo angle, from inside function `fn`. |
| `FN`, `OUT` | as above | as above |

## Lines from the simulated kit (`#SIM ...`)

| Type  | Example | Meaning |
|-------|---------|---------|
| `PIN` | `#SIM PIN 7 1` | `digitalWrite(7, HIGH)` — what the code commanded on a pin. |
| `PWM` | `#SIM PWM 5 200` | `analogWrite(5, 200)` — speed (duty 0–255) commanded on a pin. |

## Lines into the simulated board (stdin)

About 200 times a second the simulator sends the sensor readings:

```
S pwr=1 bus=1 p=3.210 r=0 pr=-12.400 rr=0 yr=0      (self-balancer: MPU-6050 pitch and pitch rate)
S pwr=0 bus=0 ir=80,80,900,80,80                    (line follower: A0..A4, 900 = over the line)
```

`pwr`/`bus` are 0 when the tilt sensor's wires are unplugged, so `Wire` transactions fail
exactly as on a real board.

Any other line is the student's own `Serial.print` output and is shown as-is in
the serial monitor.

## Versioning

The number after `#RDK` is the protocol version. The parser rejects unknown
versions instead of guessing, so the library (`RDK_PROTOCOL` in
`firmware/RDK/src/RDK.h`) and the engine (`PROTOCOL_VERSION` in
`rdk/protocol.py`) change together.
