// ═══ PROJECT ═══════════════════════════════════════════════════════════
// IR → servo: the servo turns towards the side where the sensors see the
// white line. Real ESP32 kit, connected by USB.

#include <RDK.h>

// ═══ SETTINGS ══════════════════════════════════════════════════════════
const int IR_PINS[5] = {25, 33, 32, 35, 34};  // sensor 1 (far left) .. 5 (far right)
const int SERVO_PIN  = 19;
const int LIT = LOW;                           // what a sensor reads when it sees the white line

RdkServo servo;
bool seen[5];                                  // true = this sensor sees the line

// ═══ BEHAVIOURS ════════════════════════════════════════════════════════
// GOAL: find out which sensors see the white line
// HOW:  a sensor sees the line when it reads LIT
void readSensors() {
  RDK_FN();
  for (int i = 0; i < 5; i++) {
    seen[i] = digitalRead(IR_PINS[i]) == LIT;
  }
}

// GOAL: turn the servo to the side that sees the line
// HOW:  sensors 1 and 2 → 180°, sensors 4 and 5 → 0°, the middle → 90°
void pointServo() {
  RDK_FN();
  int count = 0;
  float sum = 0;                               // add up the numbers (1..5) of the sensors that see it
  for (int i = 0; i < 5; i++) {
    if (seen[i]) { count++; sum += i + 1; }
  }
  if (count == 0 || count == 5) return;        // no line, or all of them: keep the angle
  float middle = sum / count;                  // where the line is: 1 = far left .. 5 = far right
  if (middle <= 1.5)      servo.write(180);
  else if (middle >= 4.5) servo.write(0);
  else                    servo.write(90);
}

// ═══ SETUP (runs once) ═════════════════════════════════════════════════
void setup() {
  rdk.begin();                                 // talk to the supervisor over USB
  for (int i = 0; i < 5; i++) pinMode(IR_PINS[i], INPUT);
  servo.attach(SERVO_PIN);
  servo.write(90);
}

// ═══ LOOP (runs forever) ═══════════════════════════════════════════════
void loop() {
  readSensors();
  pointServo();
  delay(20);
}
