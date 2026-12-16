// ═══ RDK PRINTABLE PARTS ═══════════════════════════════════════════════
// One file, every part. Pick a part with  part = "...";  or from the command
// line:   openscad -D 'part="core_tub"' -o core_tub.stl rdk_parts.scad
// (export.sh does all of them.)
//
// Axes: x = front, y = left/right, z = up. Millimetres. The core's bottom is
// z = 0 and its centre is x = y = 0. Each part is exported lying the way it
// should be printed.
//
// Bought parts these are drawn around (check yours, then change the numbers):
//   TT gear motor (black) + 65 mm TT wheel       SG90/MG90S micro servo
//   HC-SR04 ultrasonic                            5-way IR tracking module
//   2×18650 holder (≤ 77×41×21 mm)                RDK board 104×72 mm, M3 holes 3.5 mm in
//   2× 0.96" SSD1306 OLED                         2030 enclosed speaker
//   6×3 mm magnets (4 per side/top port, 2 per front port)
//   10-pin 2.54 mm pogo strip (modules) + matching flat target strip (core)
//   16 mm steel ball for the casters              M3 and M2 screws

part = "assembly";   // core_tub core_lid pod_cup pod_cap leg_bar thigh shin
                     // caster_nose sensor_nose caster_socket sonar_base sonar_head assembly
$fn = 40;
SPH = 20;            // facets on the rounding spheres (more = smoother, slower)

// ═══ CORE ══════════════════════════════════════════════════════════════
L = 70; W = 42; H = 48;     // half length, half width, height
C = 22;                     // the face: 45° cut on the front-top edge
R = 6;                      // edge rounding
T = 2.4;                    // wall
SPLIT = 28;                 // tub / lid split height
SPX = -21; SPZ = 17;        // side ports (centre)
AXX = -45;                  // wheel axle (wheel pods), towards the back so the balancer can stand
FPZ = 15;                   // front port centre height
TPX = -48;                  // top port centre
PCB = [104, 72]; PCB_C = [-6, 0]; PCB_Z = 24;   // the RDK board and the height of its underside
PCB_HOLES = [for (sx = [-1, 1], sy = [-1, 1]) [PCB_C[0] + sx * (PCB[0] / 2 - 3.5), sy * (PCB[1] / 2 - 3.5)]];
LID_SCREWS = [[-62, 34], [-62, -34], [52, 34], [52, -34]];
WINDOW = [5, 66, 58];       // lid window: centre x, length, width
EAR = [34, 22];             // microphone holes: x, z
OLED_X = 19;                // eye screens: distance from the middle

// ═══ PORTS ═════════════════════════════════════════════════════════════
P_SIDE = [30, 18]; P_FRONT = [46, 14]; P_TOP = [30, 24];
CLR = 0.25;                 // fit clearance
RECESS = 1.6; BOSS = 1.4;   // female recess depth, male boss height
MAG = [6.3, 3.2];           // magnet pocket (6×3 mm magnets)
PINS = 10; PITCH = 2.54;
SLOT = [PINS * PITCH + 1, 3.2];   // pogo strip slot

// ═══ MODULES ═══════════════════════════════════════════════════════════
POD = [80, 26, 28]; POD_R = 5; CAP_T = 3;
TT = [70.6, 19.4, 23.1];    // cavity for the TT motor (70 × 18.8 × 22.5 + clearance)
TT_SHAFT = -24;             // shaft position along the pod (11 mm from the gearbox end)
SG = [23.1, 12.8];          // SG90 body pocket (22.5 × 12.2 + clearance)
SG_FLANGE = 15.9;           // flange height above the servo's bottom
SG_SCREWS = 13.9;           // flange screws from the body centre
SG_OFF = 5.9;               // shaft offset from the body centre
LEG_HIP = 56; THIGH = 48; SHIN = 60;
HORN = [7.4, 4.4, 15, 2.1]; // single-arm horn: hub Ø, tip Ø, length, thickness
GROUND = SPZ - 32.5;        // floor height under the core with 65 mm wheels
BALL = 16;
IR_HOLES = 86; IR_PITCH = 18;   // 5-way IR module: mounting-hole spacing, sensor pitch (measure yours)
US_GAP = 26;                // HC-SR04 transducer spacing

// ═══ HELPERS ═══════════════════════════════════════════════════════════
module rbox(a, b, r) hull() for (x = [a[0] + r, b[0] - r], y = [a[1] + r, b[1] - r], z = [a[2] + r, b[2] - r]) translate([x, y, z]) sphere(r, $fn = SPH);
module below(z) translate([-300, -300, -100]) cube([600, 600, z + 100]);
module above(z) translate([-300, -300, z]) cube([600, 600, 200]);

// frames: local z = outward normal
module f_front() translate([L, 0, FPZ]) rotate([0, 90, 0]) rotate([0, 0, 90]) children();
module f_side(s) translate([SPX, s * W, SPZ]) rotate([-90 * s, 0, 0]) children();
module f_top() translate([TPX, 0, H]) children();
module f_face() translate([L - C / 2, 0, H - C / 2]) rotate([0, 45, 0]) rotate([0, 0, 90]) children();
module f_back_x() rotate([0, -90, 0]) rotate([0, 0, 90]) children();    // a module's port, facing -x

function mags(p) = p[0] >= 40 ? [[-(p[0] / 2 - 5), 0], [p[0] / 2 - 5, 0]]
                              : [for (sx = [-1, 1], sy = [-1, 1]) [sx * (p[0] / 2 - 5), sy * (p[1] / 2 - 4)]];

module port_female_cut(p) {
  translate([-p[0] / 2 - CLR, -p[1] / 2 - CLR, -RECESS]) cube([p[0] + 2 * CLR, p[1] + 2 * CLR, RECESS + 1]);
  for (m = mags(p)) translate([m[0], m[1], -RECESS - MAG[1]]) cylinder(d = MAG[0], h = MAG[1] + 0.1);
  translate([-SLOT[0] / 2, -SLOT[1] / 2, -20]) cube([SLOT[0], SLOT[1], 21]);
}
module port_back(p, d = 7, m = 6) translate([-p[0] / 2 - m, -p[1] / 2 - 3, -d]) cube([p[0] + 2 * m, p[1] + 6, d]);
module port_male_boss(p) translate([-p[0] / 2 + 0.4, -p[1] / 2 + 0.4, 0]) hull() {
  translate([0, 0, -1.5]) cube([p[0] - 0.8, p[1] - 0.8, BOSS + 1.1]);   // starts 1.5 mm inside the part so it fuses
  translate([0.4, 0.4, 0]) cube([p[0] - 1.6, p[1] - 1.6, BOSS]);   // chamfered so it finds the recess
}
module port_male_cut(p) {
  for (m = mags(p)) translate([m[0], m[1], BOSS - MAG[1]]) cylinder(d = MAG[0], h = MAG[1] + 0.1);
  translate([-SLOT[0] / 2, -SLOT[1] / 2, -20]) cube([SLOT[0], SLOT[1], 21 + BOSS]);
}

// ═══ CORE SHELL ════════════════════════════════════════════════════════
K = L + H - C - R * sqrt(2);
function cpts() = [for (sy = [-1, 1]) each [
  [-(L - R), sy * (W - R), R], [L - R, sy * (W - R), R], [-(L - R), sy * (W - R), H - R],
  [L - R, sy * (W - R), K - (L - R)], [K - (H - R), sy * (W - R), H - R]]];
module cbody(r) hull() for (p = cpts()) translate(p) sphere(r, $fn = SPH);
module shell() difference() { cbody(R); cbody(R - T); }

module tub_adds() {
  for (s = [-1, 1]) f_side(s) port_back(P_SIDE, 5.6);
  f_front() port_back(P_FRONT);
  translate([-14, 0, T - 0.1]) difference() {                                        // battery holder frame
    translate([-41.5, -22.5, 0]) cube([83, 45, 6]);
    translate([-39.5, -20.5, -1]) cube([79, 41, 8]);
  }
  for (p = PCB_HOLES) translate([p[0], p[1], 0]) cylinder(d = 6, h = PCB_Z);         // board standoffs
  for (p = LID_SCREWS) translate([p[0], p[1], 0]) cylinder(d = 7, h = SPLIT);         // lid screw posts
}

module core_tub() difference() {
  union() {
    intersection() { shell(); below(SPLIT); }
    intersection() { cbody(R - 0.5); below(SPLIT); tub_adds(); }
  }
  for (s = [-1, 1]) f_side(s) port_female_cut(P_SIDE);
  f_front() port_female_cut(P_FRONT);
  for (s = [-1, 1]) translate([AXX, s * W, SPZ]) rotate([90, 0, 0]) cylinder(d = 9, h = 12, center = true);  // TT inner shaft stub
  for (s = [-1, 1]) translate([EAR[0], s * W, EAR[1]]) rotate([90, 0, 0]) cylinder(d = 2, h = 12, center = true);   // ears
  for (s = [-1, 1]) translate([EAR[0], s * (W + 0.01), EAR[1]]) rotate([90, 0, 0]) cylinder(d = 9, h = 1.6, center = true); // ear ring recess
  translate([-L, -14, 14]) cube([8, 9.6, 3.8], center = true);                       // USB-C (charging)
  translate([-L, 14, 14]) cube([8, 12.6, 6.6], center = true);                       // power switch
  for (p = LID_SCREWS) translate([p[0], p[1], -1]) { cylinder(d = 3.4, h = SPLIT + 2); cylinder(d = 6.5, h = 4.5); }
  for (p = PCB_HOLES) translate([p[0], p[1], PCB_Z - 8]) cylinder(d = 2.5, h = 9);
}

module lip() difference() {
  intersection() { difference() { cbody(R - T - 0.25); cbody(R - T - 1.45); } translate([-300, -300, SPLIT - 3]) cube([600, 600, 3.01]); }
  for (s = [-1, 1]) f_side(s) translate([-P_SIDE[0] / 2 - 6.5, -P_SIDE[1] / 2 - 3.5, -6.2]) cube([P_SIDE[0] + 13, P_SIDE[1] + 7, 6.4]);
}

module face_rims() f_face() for (sx = [-1, 1]) translate([sx * OLED_X, 0, -T]) difference() {
  translate([-15.65, -15.65, -1.6]) cube([31.3, 31.3, 1.7]);
  translate([-14.15, -14.15, -2]) cube([28.3, 28.3, 3]);
}

module core_lid() difference() {
  union() {
    intersection() { shell(); above(SPLIT); }
    intersection() {
      cbody(R - 0.5); above(SPLIT);
      union() { f_top() port_back(P_TOP, 6, 4); face_rims(); for (p = LID_SCREWS) translate([p[0], p[1], SPLIT]) cylinder(d = 7, h = H); }
    }
    lip();
  }
  f_top() port_female_cut(P_TOP);
  translate([WINDOW[0] - WINDOW[1] / 2, -WINDOW[2] / 2, H - 6]) cube([WINDOW[1], WINDOW[2], 10]);   // window (glue a clear panel under it)
  f_face() {
    for (sx = [-1, 1]) translate([sx * OLED_X - 5.75, -11.25, -10]) cube([11.5, 22.5, 11]);       // eye windows
    for (i = [-2 : 2], j = [-1.35, 1.35]) translate([i * 2.7, j, -10]) cylinder(d = 1.6, h = 11); // speaker grille
  }
  for (p = [[-58, 30], [-58, 24]]) translate([p[0], p[1], H - 6]) cylinder(d = 3.2, h = 10);       // status LEDs
  for (p = LID_SCREWS) translate([p[0], p[1], SPLIT - 1]) cylinder(d = 2.6, h = 11);
}

// ═══ WHEEL POD (print 2): cup + cap. Local: y = 0 is the core side, +y outwards ═══
module pod_outer() rbox([-POD[0] / 2, 0, -POD[2] / 2], [POD[0] / 2, POD[1], POD[2] / 2], POD_R);
POD_SCREW_X = TT[0] / 2 + 2.35;
module pod_cup() difference() {
  intersection() { pod_outer(); translate([-100, CAP_T, -100]) cube(200); }
  translate([-TT[0] / 2, CAP_T - 1, -TT[2] / 2]) cube([TT[0], TT[1] + 1, TT[2]]);
  translate([TT_SHAFT, POD[1] - 6, 0]) rotate([-90, 0, 0]) cylinder(d = 8, h = 10);           // shaft to the wheel
  for (sx = [-1, 1]) translate([sx * POD_SCREW_X, CAP_T - 0.1, 0]) rotate([-90, 0, 0]) cylinder(d = 1.7, h = 10);
}
module pod_cap() difference() {
  union() {
    intersection() { pod_outer(); translate([-100, -100, -100]) cube([200, 100 + CAP_T, 200]); }
    rotate([90, 0, 0]) port_male_boss(P_SIDE);
  }
  rotate([90, 0, 0]) port_male_cut(P_SIDE);
  translate([TT_SHAFT, -5, 0]) rotate([-90, 0, 0]) cylinder(d = 9, h = 20);                  // inner shaft stub
  for (sx = [-1, 1]) translate([sx * POD_SCREW_X, -1, 0]) rotate([-90, 0, 0]) { cylinder(d = 2.2, h = 10); cylinder(d = 4.2, h = 2.2); }
}

// ═══ LEG POD (print 2) + 4 thighs + 4 shins ═══════════════════════════
module servo_pocket(cx, top, depth) {
  translate([cx - SG[0] / 2, top - depth, -SG[1] / 2]) cube([SG[0], depth + 1, SG[1]]);
  for (fx = [-1, 1]) translate([cx + fx * SG_SCREWS, top - 8, 0]) rotate([-90, 0, 0]) cylinder(d = 1.8, h = 9);
}
module leg_bar() difference() {
  union() {
    rbox([-LEG_HIP - 15, 0, -11], [LEG_HIP + 15, 16, 11], 5);
    for (e = [-1, 1]) rbox([e * LEG_HIP - 17, 0, -13], [e * LEG_HIP + 17, 26, 13], 5);
    translate([SPX, 0, 0]) rotate([90, 0, 0]) port_male_boss(P_SIDE);
  }
  translate([SPX, 0, 0]) rotate([90, 0, 0]) port_male_cut(P_SIDE);
  for (e = [-1, 1]) {
    sc = e * (LEG_HIP - SG_OFF);
    servo_pocket(sc, 26, 18);
    hull() { translate([sc - e * 8, 4, -2.5]) cube([1, 5, 5]); translate([SPX, 4, -2.5]) cube([1, 5, 5]); }   // wire channel
  }
}
module horn_cut() {   // from the bottom face (z = 0): single-arm horn, screw through the hub
  translate([0, 0, -0.01]) hull() { cylinder(d = HORN[0], h = HORN[3]); translate([HORN[2], 0, 0]) cylinder(d = HORN[1], h = HORN[3]); }
  cylinder(d = 2.4, h = 20, center = true);
  translate([0, 0, HORN[3] + 1.2]) cylinder(d = 5.5, h = 10);
  for (k = [8, 12]) translate([k, 0, 0]) cylinder(d = 1.1, h = 10, center = true);
}
module thigh() difference() {
  union() {
    hull() { cylinder(d = 14, h = 5); translate([THIGH, 0, 0]) cylinder(d = 14, h = 5); }
    translate([THIGH - SG_OFF - SG[0] / 2 - 2.6, -SG[1] / 2 - 2.6, 0]) cube([SG[0] + 5.2, SG[1] + 5.2, 10]);   // knee servo cradle
  }
  horn_cut();
  translate([THIGH - SG_OFF - SG[0] / 2, -SG[1] / 2, -1]) cube([SG[0], SG[1], 12]);
  for (fx = [-1, 1]) translate([THIGH - SG_OFF + fx * SG_SCREWS, 0, 2]) cylinder(d = 1.8, h = 9);
}
module shin() difference() {
  union() {
    hull() { cylinder(d = 12, h = 5); translate([SHIN, 0, 0]) cylinder(d = 9, h = 5); }
    intersection() { translate([SHIN, 0, 2.5]) sphere(d = 13); translate([SHIN - 10, -10, 0]) cube(20); }   // foot (a TPU sock helps grip)
  }
  horn_cut();
}

// ═══ FRONT MODULES. Local: x = 0 at the core's front face, z = 0 at the port centre ═══
NOSE_B = -10;                                // underside of both noses
BALL_C = GROUND - FPZ + BALL / 2;            // ball centre, relative to the port centre
module socket_holes(x) for (s = [-1, 1]) translate([x, s * 10, NOSE_B - 1]) cylinder(d = 2.6, h = 9);
module caster_nose() difference() {
  union() { rbox([0, -30, NOSE_B], [30, 30, 10], 6); f_back_x() port_male_boss(P_FRONT); }
  f_back_x() port_male_cut(P_FRONT);
  translate([29, -16.5, 2]) cube([2, 33, 2]);   // headlight groove (LED strip or paint)
  socket_holes(15);
}
module sensor_nose() difference() {
  union() {
    rbox([0, -28, NOSE_B], [26, 28, 10], 6);
    rbox([20, -52, NOSE_B], [46, 52, NOSE_B + 5], 2.4);   // cross-bar: the IR module hangs underneath
    f_back_x() port_male_boss(P_FRONT);
  }
  f_back_x() port_male_cut(P_FRONT);
  for (s = [-1, 1]) translate([33, s * IR_HOLES / 2, -30]) cylinder(d = 3.2, h = 40);
  for (i = [-2 : 2]) translate([33, i * IR_PITCH, -30]) cylinder(d = 3.5, h = 40);     // see the module's LEDs from above
  translate([0.5, -6, -5]) cube([36, 12, 6]);                                           // wires: port to the cross-bar
  translate([33, -6, -30]) cube([4, 12, 30]);
  socket_holes(11);
}
// The ball caster screws under either nose (2× M3). Print 2.
module caster_socket() {
  drop = NOSE_B - BALL_C;                     // nose underside to ball centre
  difference() {
    union() { translate([0, 0, -3]) cylinder(d = 28, h = 3); translate([0, 0, -drop - 5]) cylinder(d = 22, h = drop + 2); }
    translate([0, 0, -drop]) sphere(d = BALL + 0.4);
    for (s = [-1, 1]) translate([0, s * 10, -5]) { cylinder(d = 3.4, h = 10); cylinder(d = 6.2, h = 2.2); }
    for (a = [0, 90, 180, 270]) rotate([0, 0, a]) translate([0, -0.6, -drop - 6]) cube([12, 1.2, 9]);   // flex slits so the ball snaps in
  }
}

// ═══ SONAR TURRET: base on the top port, head on the servo horn ════════
module sonar_base() difference() {
  union() {
    rbox([-21, -15, 0], [21, 15, 6], 3);
    rbox([-SG_OFF - SG[0] / 2 - 3, -SG[1] / 2 - 3, 0], [-SG_OFF + SG[0] / 2 + 3, SG[1] / 2 + 3, 3 + SG_FLANGE], 3);
    rotate([180, 0, 0]) port_male_boss(P_TOP);
  }
  rotate([180, 0, 0]) port_male_cut(P_TOP);
  translate([-SG_OFF - SG[0] / 2, -SG[1] / 2, 3]) cube([SG[0], SG[1], 30]);       // servo stands in here, shaft up over the port centre
  for (fx = [-1, 1]) translate([-SG_OFF + fx * SG_SCREWS, 0, 3 + SG_FLANGE - 8]) cylinder(d = 1.8, h = 9);
}
module sonar_head() difference() {
  union() {
    rbox([-12, -10, 0], [12, 10, 4], 1.5);                   // tab on the horn
    rbox([-25, 6, 0], [25, 10, 32], 1.5);                    // front plate
  }
  horn_cut();
  for (s = [-1, 1]) translate([s * US_GAP / 2, 0, 19]) rotate([-90, 0, 0]) cylinder(d = 16.4, h = 20);   // transducers poke through
  for (sx = [-1, 1], sz = [-1, 1]) translate([sx * 21, 0, 19 + sz * 8.5]) rotate([-90, 0, 0]) cylinder(d = 1.8, h = 20);
}

// ═══ PREVIEW: every component in its place on the car (asm_*) ════════
module place(what) {
  if (what == "asm_tub") core_tub();
  if (what == "asm_lid") core_lid();
  for (s = [-1, 1]) translate([SPX, s * W, SPZ]) mirror([0, s > 0 ? 0 : 1, 0]) {
    if (what == "asm_pod_cup") pod_cup();
    if (what == "asm_pod_cap") pod_cap();
  }
  translate([L, 0, FPZ]) {
    if (what == "asm_nose") caster_nose();
    if (what == "asm_socket") translate([15, 0, NOSE_B]) caster_socket();
  }
  translate([TPX, 0, H]) {
    if (what == "asm_sonar_base") sonar_base();
    if (what == "asm_sonar_head") translate([0, 0, 3 + SG_FLANGE + 8]) rotate([0, 0, -90]) sonar_head();   // transducers forward
  }
}
module assembly() for (w = ["asm_tub", "asm_lid", "asm_pod_cup", "asm_pod_cap", "asm_nose", "asm_socket", "asm_sonar_base", "asm_sonar_head"]) place(w);

// ═══ PRINT LAYOUT: each part lying the way it prints ═══════════════════
if (part == "core_tub") core_tub();
if (part == "core_lid") translate([0, 0, H]) rotate([180, 0, 0]) core_lid();
if (part == "pod_cup") translate([0, 0, POD[1]]) rotate([-90, 0, 0]) pod_cup();
if (part == "pod_cap") translate([0, 0, CAP_T]) rotate([-90, 0, 0]) pod_cap();
if (part == "leg_bar") translate([0, 0, 26]) rotate([-90, 0, 0]) leg_bar();
if (part == "thigh") thigh();
if (part == "shin") shin();
if (part == "caster_nose") translate([0, 0, -NOSE_B]) caster_nose();
if (part == "sensor_nose") translate([0, 0, -NOSE_B]) sensor_nose();
if (part == "caster_socket") rotate([180, 0, 0]) caster_socket();
if (part == "sonar_base") translate([0, 0, BOSS]) sonar_base();
if (part == "sonar_head") sonar_head();
if (part == "assembly") assembly();
if (search("asm_", part) == [0, 1, 2, 3]) place(part);
