// ═══ RDK library ═══════════════════════════════════════════════════════
// What it is:  the small library every RDK sketch includes. It gives the
//              student simple robot commands (drive, line sensors, tilt)
//              and quietly tells the supervisor what the robot is doing,
//              so the robot on screen can explain what it saw.
// Where it runs: compiled together with the student's sketch into the
//              simulated Arduino Nano (see sim/hostcore). On an ESP32 board
//              the sketch gets RDK_ESP32.h instead (the real kit).
// Protocol:    the "#RDK1 ..." lines are described in protocol/SPEC.md.
#ifndef RDK_H
#define RDK_H

#if defined(ARDUINO_ARCH_ESP32)   // the ESP32 kit has its own version
#include "RDK_ESP32.h"
#else

#include <Arduino.h>
#include <Wire.h>

#define RDK_PROTOCOL 1
#define RDK_FW_VERSION "0.2"

// ═══ KIT PINS ══════════════════════════════════════════════════════════
// Nano -> L298N motor driver. ENA/ENB set the speed, IN1..IN4 the direction.
#define RDK_ENA 5    // left wheel speed (0-255)
#define RDK_IN1 7    // left wheel:  IN1 HIGH + IN2 LOW = forward
#define RDK_IN2 8
#define RDK_IN3 9    // right wheel: IN3 HIGH + IN4 LOW = forward
#define RDK_IN4 10
#define RDK_ENB 6    // right wheel speed (0-255)
// Line sensor bar: sensor 0 (far left) .. 4 (far right) on A0..A4.
#define RDK_LINE_FIRST A0

// Raw register values from one MPU-6050 read.
struct RdkImu {
  int16_t ax, ay, az;  // accelerometer, counts (16384 per g at +-2g)
  int16_t gx, gy, gz;  // gyroscope, counts (131 per deg/s at +-250 dps)
};

class RDK {
 public:
  // Connect to the supervisor (and wake the tilt sensor if there is one).
  bool begin(uint8_t address = 0x68);

  // Drive both wheels: -255 (full backward) .. 0 (stop) .. 255 (full forward).
  void drive(int left, int right);

  // True when line sensor i (0 = far left .. 4 = far right) sees the dark line.
  bool lineSensor(uint8_t i);

  // How far the robot leans forward (positive) or backward (negative).
  float pitchDegrees();
  float pitchRadians();
  // How fast it is tipping forward, in degrees per second.
  float pitchRate();

  // Lower level: raw MPU-6050 registers. Returns false if the sensor
  // does not answer (the values then keep their last good reading).
  bool readImu(RdkImu &out);

  // Use RDK_REPORT / RDK_FN instead of calling these directly.
  void report(const char *fn, const char *channel, float value);
  void enter(const char *fn);

 private:
  uint8_t addr_ = 0x68;
  int lastStatus_ = -1;
  unsigned long lastRead_ = 0;
  bool haveRead_ = false;
  RdkImu imu_ = {0, 0, 16384, 0, 0, 0};
  bool writeReg_(uint8_t reg, uint8_t value);
  void fresh_();
};

extern RDK rdk;

// Report a value your function computed, e.g. RDK_REPORT("pitch", pitch);
#define RDK_REPORT(channel, value) rdk.report(__func__, (channel), (float)(value))

// Put RDK_FN(); as the first line of a function with a GOAL comment, so
// the robot knows which GOAL it is working on.
#define RDK_FN() rdk.enter(__func__)

#endif  // ARDUINO_ARCH_ESP32
#endif
