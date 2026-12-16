// ═══ PROJECT ═════════════════════════════════════
// Line follower: follow a black line using a bar of 5 IR sensors.

#include <RDK.h>

// ═══ SETTINGS ════════════════════════════════════
const int   BASE_SPEED = 150;   // cruising speed (0-255)
const float STEER      = 45;    // how hard to steer back to the line

// ═══ BEHAVIOURS ══════════════════════════════════
// GOAL: work out where the line is under the sensor bar
// HOW:  negative = line on my left, 0 = centre, positive = on my right
float linePosition() {
  RDK_FN();
  int weight[5] = { -2, -1, 0, 1, 2 };   // far left ... far right
  float sum = 0;  int seen = 0;
  for (int i = 0; i < 5; i++) {
    if (rdk.lineSensor(i)) { sum += weight[i]; seen++; }
  }
  return seen ? sum / seen : 0;
}

// GOAL: follow the line, steering back towards it
// HOW:  line on my right -> left wheel faster than right
void followLine() {
  RDK_FN();
  float pos = linePosition();
  rdk.drive(BASE_SPEED + STEER * pos, BASE_SPEED - STEER * pos);
}

// ═══ SETUP (runs once) ═══════════════════════════
void setup() {
  rdk.begin();                  // connect to the supervisor
}

// ═══ LOOP (runs forever) ═════════════════════════
void loop() {
  followLine();
  delay(10);
}
