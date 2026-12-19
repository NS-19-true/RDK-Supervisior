// ═══ RDK library (implementation) ══════════════════════════════════════
// Every helper below does the same thing a student could do by hand
// (digitalWrite, analogRead, Wire), so the simulated kit treats it exactly
// like hand-written code: an unplugged wire breaks it the same way.
#include "RDK.h"
#if !defined(ARDUINO_ARCH_ESP32)   // the ESP32 kit: see RDK_ESP32.cpp

RDK rdk;

static const uint8_t REG_PWR_MGMT_1 = 0x6B;
static const uint8_t REG_GYRO_CONFIG = 0x1B;
static const uint8_t REG_ACCEL_CONFIG = 0x1C;
static const uint8_t REG_ACCEL_XOUT_H = 0x3B;

bool RDK::writeReg_(uint8_t reg, uint8_t value) {
  Wire.beginTransmission(addr_);
  Wire.write(reg);
  Wire.write(value);
  return Wire.endTransmission() == 0;
}

// ═══ SETUP ═════════════════════════════════════════════════════════════
bool RDK::begin(uint8_t address) {
  addr_ = address;
  pinMode(RDK_ENA, OUTPUT); pinMode(RDK_ENB, OUTPUT);
  pinMode(RDK_IN1, OUTPUT); pinMode(RDK_IN2, OUTPUT);
  pinMode(RDK_IN3, OUTPUT); pinMode(RDK_IN4, OUTPUT);
  Wire.begin();
  bool ok = writeReg_(REG_PWR_MGMT_1, 0x00);   // wake the tilt sensor, if fitted
  writeReg_(REG_GYRO_CONFIG, 0x00);            // +-250 deg/s
  writeReg_(REG_ACCEL_CONFIG, 0x00);           // +-2 g
  Serial.println(F("#RDK1 HELLO fw=" RDK_FW_VERSION));
  return ok;
}

// ═══ WHEELS ════════════════════════════════════════════════════════════
static void wheel(int speed, uint8_t en, uint8_t a, uint8_t b) {
  speed = constrain(speed, -255, 255);
  digitalWrite(a, speed > 0 ? HIGH : LOW);
  digitalWrite(b, speed < 0 ? HIGH : LOW);
  analogWrite(en, abs(speed));
}

void RDK::drive(int left, int right) {
  wheel(left, RDK_ENA, RDK_IN1, RDK_IN2);
  wheel(right, RDK_ENB, RDK_IN3, RDK_IN4);
}

// ═══ LINE SENSORS ══════════════════════════════════════════════════════
bool RDK::lineSensor(uint8_t i) {
  if (i > 4) return false;
  return analogRead(RDK_LINE_FIRST + i) > 500;   // dark line reflects little IR
}

// ═══ TILT SENSOR (MPU-6050) ════════════════════════════════════════════
bool RDK::readImu(RdkImu &out) {
  Wire.beginTransmission(addr_);
  Wire.write(REG_ACCEL_XOUT_H);
  uint8_t st = Wire.endTransmission(false);
  uint8_t buf[14];
  if (st == 0) {
    uint8_t n = Wire.requestFrom(addr_, (uint8_t)14);
    if (n < 14) st = 5;
    for (uint8_t i = 0; i < 14; i++) buf[i] = Wire.available() ? Wire.read() : 0;
  }
  if (st != lastStatus_) {          // only report changes: "it answers" / "it stopped"
    lastStatus_ = st;
    Serial.print(F("#RDK1 I2C t="));
    Serial.print(millis());
    Serial.print(F(" st="));
    Serial.println(st);
  }
  if (st == 0) {
    imu_.ax = (int16_t)((buf[0] << 8) | buf[1]);
    imu_.ay = (int16_t)((buf[2] << 8) | buf[3]);
    imu_.az = (int16_t)((buf[4] << 8) | buf[5]);
    imu_.gx = (int16_t)((buf[8] << 8) | buf[9]);
    imu_.gy = (int16_t)((buf[10] << 8) | buf[11]);
    imu_.gz = (int16_t)((buf[12] << 8) | buf[13]);
  }
  out = imu_;
  return st == 0;
}

void RDK::fresh_() {                // one sensor read serves calls made close together
  unsigned long now = millis();
  if (haveRead_ && now - lastRead_ < 2) return;
  haveRead_ = true;
  lastRead_ = now;
  RdkImu tmp;
  readImu(tmp);
}

float RDK::pitchRadians() {
  fresh_();
  return atan2(-(float)imu_.ax, sqrt((float)imu_.ay * imu_.ay + (float)imu_.az * imu_.az));
}
float RDK::pitchDegrees() { return pitchRadians() * RAD_TO_DEG; }
float RDK::pitchRate() {
  fresh_();
  return imu_.gy / 131.0;
}

// ═══ TALKING TO THE SUPERVISOR ═════════════════════════════════════════
void RDK::report(const char *fn, const char *channel, float value) {
  Serial.print(F("#RDK1 OUT t="));
  Serial.print(millis());
  Serial.print(F(" fn="));
  Serial.print(fn);
  Serial.print(F(" ch="));
  Serial.print(channel);
  Serial.print(F(" v="));
  Serial.println(value, 4);
}

// Say which function started, but only when it starts a new action: a
// function called over and over in a fast loop is announced once.
void RDK::enter(const char *fn) {
  static const char *names[8];
  static unsigned long last[8];
  unsigned long now = millis();
  int slot = -1;
  for (int i = 0; i < 8; i++)
    if (names[i] == fn) { slot = i; break; }
  if (slot < 0) {
    slot = 0;
    for (int i = 1; i < 8; i++)
      if (last[i] < last[slot]) slot = i;
    names[slot] = fn;
    last[slot] = 0;
  } else if (now - last[slot] < 100 && last[slot] != 0) {
    last[slot] = now;
    return;
  }
  last[slot] = now ? now : 1;
  Serial.print(F("#RDK1 FN t="));
  Serial.print(millis());
  Serial.print(F(" fn="));
  Serial.println(fn);
}

#endif
