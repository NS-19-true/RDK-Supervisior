// ═══ PROJECT ═════════════════════════════════════
// Self-balancing robot: stay upright on two wheels.

#include <RDK.h>

// ═══ SETTINGS ════════════════════════════════════
const float KP = 30;            // push back harder the more I lean
const float KD = 6;             // ...and the faster I'm falling

// ═══ BEHAVIOURS ══════════════════════════════════
// GOAL: read how far I'm leaning forward, in degrees
float readTilt() {
  RDK_FN();
  return rdk.pitchDegrees();
}

// GOAL: stay upright
// HOW:  when I lean forward, drive the wheels forward to catch myself
void balance() {
  RDK_FN();
  float angle = readTilt();
  float rate  = rdk.pitchRate();
  float push  = KP * angle + KD * rate;
  rdk.drive(push, push);
}

// ═══ SETUP (runs once) ═══════════════════════════
void setup() {
  rdk.begin();                  // connect to the supervisor
}

// ═══ LOOP (runs forever) ═════════════════════════
void loop() {
  balance();
  delay(5);
}
