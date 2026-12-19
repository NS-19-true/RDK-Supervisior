// ═══ RDK library, ESP32 kit ════════════════════════════════════════════
// What it is:  the ESP32 version of the RDK library. A sketch includes
//              <RDK.h> as usual; on an ESP32 board it gets this file.
// What it does: tells the supervisor on the laptop, over the USB cable,
//              what the real robot is doing:
//                - which pins the sketch uses (pinMode, digitalRead, servo)
//                - whether the IR sensor wires on 25, 32 and 33 are connected
//                - what the five IR sensors really read, as they change
//                - every servo angle the code commands
//              The student's own Serial.print lines still go through.
// Protocol:    the "#RDK1 ..." lines are described in protocol/SPEC.md.
// The kit:     ESP32-DevKitC. 5-way IR sensor: OUT1..OUT5 on 25, 33, 32, 35, 34,
//              powered from 3V3. Servo: signal on 19, powered from 5V.
#ifndef RDK_ESP32_H
#define RDK_ESP32_H

#include <Arduino.h>

#define RDK_PROTOCOL 1
#define RDK_FW_VERSION "0.3"

// ═══ KIT PINS ══════════════════════════════════════════════════════════
#define RDK_IR1 25   // sensor 1: far left
#define RDK_IR2 33
#define RDK_IR3 32   // sensor 3: middle
#define RDK_IR4 35
#define RDK_IR5 34   // sensor 5: far right
#define RDK_SERVO_PIN 19

class RDK {
 public:
  // Start talking to the supervisor. Call it first in setup().
  // (It also starts Serial at 115200 if the sketch hasn't.)
  void begin();

  // Use RDK_FN / RDK_REPORT instead of calling these directly.
  void enter(const char *fn);
  void report(const char *fn, const char *channel, float value);

  // Used by the pinMode / digitalRead / analogRead wrappers and the servo.
  void notePinMode(uint8_t pin, uint8_t mode);
  void noteRead(uint8_t pin);
  void noteServo(uint8_t pin, int angle, bool attach);
  const char *currentFn() const { return fn_; }

 private:
  const char *fn_ = "";
  unsigned long fnAt_ = 0;
};

extern RDK rdk;

// A hobby servo (SG90) on any pin, with the same commands as Arduino's Servo:
//   RdkServo servo;   servo.attach(19);   servo.write(90);
class RdkServo {
 public:
  bool attach(int pin);
  void write(int angle);          // 0..180 degrees
  int read() const { return angle_; }
  bool attached() const { return pin_ >= 0; }

 private:
  int pin_ = -1;
  int angle_ = -1;
};

// Report a value your function computed, e.g. RDK_REPORT("left", count);
#define RDK_REPORT(channel, value) rdk.report(__func__, (channel), (float)(value))

// Put RDK_FN(); as the first line of a function with a GOAL comment, so
// the robot knows which GOAL it is working on.
#define RDK_FN() rdk.enter(__func__)

// ═══ PIN WRAPPERS ══════════════════════════════════════════════════════
// The sketch's pinMode / digitalRead / analogRead go through the library, so
// the supervisor knows which pins the code really uses. They behave exactly
// like the normal Arduino functions.
void rdk_pinMode(uint8_t pin, uint8_t mode);
int rdk_digitalRead(uint8_t pin);
uint16_t rdk_analogRead(uint8_t pin);
#ifndef RDK_INTERNAL
#define pinMode(p, m) rdk_pinMode((p), (m))
#define digitalRead(p) rdk_digitalRead(p)
#define analogRead(p) rdk_analogRead(p)
#endif

#endif
