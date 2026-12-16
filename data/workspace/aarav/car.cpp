// ═══ PROJECT ═════════════════════════════════════
// Car: drive forward, turn left, turn right, stop.

#include <RDK.h>

// ═══ SETTINGS ════════════════════════════════════
const int SPEED = 200;          // how fast to drive (0-255)

// ═══ BEHAVIOURS ══════════════════════════════════
// GOAL: drive the car forward
// HOW:  both wheels forward
void goForward() {
  RDK_FN();
  digitalWrite(RDK_IN1, HIGH);  digitalWrite(RDK_IN2, LOW);   // left wheel
  digitalWrite(RDK_IN3, HIGH);  digitalWrite(RDK_IN4, LOW);   // right wheel
  analogWrite(RDK_ENA, SPEED);  analogWrite(RDK_ENB, SPEED);
}

// GOAL: turn the car left on the spot
// HOW:  left wheel backward, right wheel forward
void goLeft() {
  RDK_FN();
  digitalWrite(RDK_IN1, LOW);   digitalWrite(RDK_IN2, HIGH);  // left wheel
  digitalWrite(RDK_IN3, HIGH);  digitalWrite(RDK_IN4, LOW);   // right wheel
  analogWrite(RDK_ENA, SPEED);  analogWrite(RDK_ENB, SPEED);
}

// GOAL: turn the car right on the spot
// HOW:  left wheel forward, right wheel backward
void goRight() {
  RDK_FN();
  digitalWrite(RDK_IN1, HIGH);  digitalWrite(RDK_IN2, LOW);   // left wheel
  digitalWrite(RDK_IN3, LOW);   digitalWrite(RDK_IN4, HIGH);  // right wheel
  analogWrite(RDK_ENA, SPEED);  analogWrite(RDK_ENB, SPEED);
}

// GOAL: stop both wheels
void stopCar() {
  RDK_FN();
  analogWrite(RDK_ENA, 0);  analogWrite(RDK_ENB, 0);
}

// ═══ SETUP (runs once) ═══════════════════════════
void setup() {
  rdk.begin();                  // connect to the supervisor
}

// ═══ LOOP (runs forever) ═════════════════════════
void loop() {
  goForward(); delay(2000);
  goLeft();    delay(1000);
  goForward(); delay(1500);
  goRight();   delay(1000);
  stopCar();   delay(1000);
}
