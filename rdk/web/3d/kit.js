// ═══ RDK HARDWARE MODEL ════════════════════════════════════════════════
// What it is:  the snap-together robot kit, built from simple shapes so it
//              can be shown in the dashboard and turned into printable parts.
// The idea:    one CORE holding the RDK board (a custom PCB with two
//              ESP32-DevKitC, an L293D, an MPU-6050, two INMP441 microphones and
//              a speaker amp) and a 2×18650 battery, with magnetic SNAP PORTS:
//                side ports  ← wheel pods (TT motor + 65 mm wheel)  or
//                            ← leg pods   (two 2-joint legs each: the walker)
//                front port  ← caster nose  (car)
//                            ← sensor nose  (line follower: 5-way IR array + caster)
//                            (balancer: nothing, the IMU is on the board)
//                top port    ← sonar turret (ultrasonic on a servo)
//              The face (eyes, speaker mouth, microphone ears) is part of the core.
// Units:       millimetres. +x = front, +y = up, +z = right.
// Sizes:       the real parts are in PART. The shell sizes in SIZE are first
//              guesses that fit them; change them here and everything follows.
import * as THREE from "three";
import { RoundedBoxGeometry } from "three/addons/geometries/RoundedBoxGeometry.js";

// ═══ THE PARTS (datasheet sizes) ═══════════════════════════════════════
export const PART = {
  esp32: { l: 54.4, w: 27.9 },                       // ESP32-DevKitC V4
  wroom: { l: 25.5, w: 18, can: 17 },                // its WROOM module (can + antenna end)
  l293d: { l: 19.3, w: 6.4, h: 3.3 },                // DIP-16 body
  cell: { r: 9.25, l: 65 },                          // 18650
  tt: { l: 70, h: 22.5, t: 18.8, shaft: 11 },        // TT gear motor; shaft 11 mm from the gearbox end
  wheel: { r: 32.5, w: 26 },                         // 65 mm TT wheel
  hcsr04: { l: 45, h: 20, can: 8, canH: 12, gap: 26 },   // ultrasonic sensor, transducer centres 26 mm apart
  sg90: { l: 22.5, w: 12.2, h: 22.7 },               // micro servo body
  oled: { l: 27.3, w: 27.8, al: 21.7, aw: 10.9 },    // 0.96" SSD1306 module and its active area
  spk: { l: 30, w: 20, h: 5 },                       // 2030 enclosed speaker
  irBar: { l: 96, w: 20 },                           // 5-way IR tracking module
};

// ═══ SHELL SIZES ═══════════════════════════════════════════════════════
export const SIZE = {
  core: { l: 140, h: 48, w: 84, r: 9, face: 22 },   // face: the 45° visor cut into the front-top edge
  frontY: -9,               // centre height of the front port (below the face)
  sidePortX: -21,           // centre of the side ports
  axleX: -45,               // wheel axle: towards the back, so the balancer can stand
  axleY: -7,
  pod: { l: 80, h: 28, w: 26, r: 5 },
  nose: { l: 30, h: 20, w: 60 },
  ball: 8,
  topPortX: -48,
  leg: { hipX: 56, thigh: 48, shin: 60, foot: 5 },
};
export const GROUND = SIZE.axleY - PART.wheel.r;   // the floor for wheeled builds

// ═══ MATERIALS: one meaning per colour, like the app ═══════════════════
export const MAT = {
  shell: new THREE.MeshPhysicalMaterial({ color: 0x252b3b, roughness: 0.55, metalness: 0.05, clearcoat: 0.25, clearcoatRoughness: 0.6 }),
  shellLight: new THREE.MeshPhysicalMaterial({ color: 0x323a50, roughness: 0.5, metalness: 0.05, clearcoat: 0.2 }),
  ghost: new THREE.MeshPhysicalMaterial({ color: 0x8090c0, roughness: 0.3, transparent: true, opacity: 0.1, depthWrite: false, side: THREE.DoubleSide }),
  inset: new THREE.MeshStandardMaterial({ color: 0x12151e, roughness: 0.8 }),
  glass: new THREE.MeshPhysicalMaterial({ color: 0x0a0d16, roughness: 0.08, metalness: 0, transparent: true, opacity: 0.4, clearcoat: 1 }),
  accent: new THREE.MeshStandardMaterial({ color: 0x6366f1, emissive: 0x6366f1, emissiveIntensity: 2.2, roughness: 0.4 }),
  accentDim: new THREE.MeshStandardMaterial({ color: 0x3b3e8f, emissive: 0x4f46e5, emissiveIntensity: 0.6, roughness: 0.4 }),
  gold: new THREE.MeshStandardMaterial({ color: 0xd8b061, metalness: 1, roughness: 0.28 }),
  rubber: new THREE.MeshStandardMaterial({ color: 0x0c0e13, roughness: 0.92 }),
  steel: new THREE.MeshStandardMaterial({ color: 0xc9ced8, metalness: 1, roughness: 0.18 }),
  can: new THREE.MeshStandardMaterial({ color: 0xb8bec9, metalness: 1, roughness: 0.38 }),
  pcb: new THREE.MeshStandardMaterial({ color: 0x2a2670, roughness: 0.55 }),          // the RDK board
  devkit: new THREE.MeshStandardMaterial({ color: 0x15171c, roughness: 0.6 }),       // ESP32 DevKitC (black)
  antenna: new THREE.MeshStandardMaterial({ color: 0x1c3a2a, roughness: 0.6 }),
  chip: new THREE.MeshStandardMaterial({ color: 0x0b0b0e, roughness: 0.5 }),
  cell: new THREE.MeshStandardMaterial({ color: 0x0f5f59, roughness: 0.45 }),
  servo: new THREE.MeshStandardMaterial({ color: 0x2a3550, roughness: 0.55 }),
  sonarPcb: new THREE.MeshStandardMaterial({ color: 0x1d3d7a, roughness: 0.6 }),
  mesh: new THREE.MeshStandardMaterial({ color: 0x1a1d24, roughness: 0.95 }),
  lens: new THREE.MeshPhysicalMaterial({ color: 0x1a1030, roughness: 0.05, clearcoat: 1 }),
  ledOff: new THREE.MeshStandardMaterial({ color: 0x1c2030, roughness: 0.4 }),
  eye: new THREE.MeshStandardMaterial({ color: 0xc7d2fe, emissive: 0xa5b4fc, emissiveIntensity: 2.4, roughness: 0.3 }),
  screen: new THREE.MeshPhysicalMaterial({ color: 0x05070c, roughness: 0.12, clearcoat: 1, clearcoatRoughness: 0.05 }),
  amber: new THREE.MeshStandardMaterial({ color: 0xf59e0b, emissive: 0xf59e0b, emissiveIntensity: 2.5 }),
  green: new THREE.MeshStandardMaterial({ color: 0x22c55e, emissive: 0x22c55e, emissiveIntensity: 2 }),
};

// ═══ BUILDING BLOCKS ═══════════════════════════════════════════════════
function rbox(l, h, w, r, mat, seg = 5) {
  const m = new THREE.Mesh(new RoundedBoxGeometry(l, h, w, seg, Math.min(r, l / 2 - 0.01, h / 2 - 0.01, w / 2 - 0.01)), mat);
  m.castShadow = m.receiveShadow = true;
  return m;
}
function cyl(r, h, mat, seg = 48) {
  const m = new THREE.Mesh(new THREE.CylinderGeometry(r, r, h, seg), mat);
  m.castShadow = m.receiveShadow = true;
  return m;
}
const at = (obj, x, y, z) => { obj.position.set(x, y, z); return obj; };
const axisZ = (m) => { m.rotation.x = Math.PI / 2; return m; };   // cylinder along z
const axisX = (m) => { m.rotation.z = Math.PI / 2; return m; };   // cylinder along x

// A snap port, built facing +z: glowing ring, dark recess, four gold pogo pads,
// two magnets. `male` ports (on modules) have raised pads.
export function port(w, h, { male = false, lit = true } = {}) {
  const g = new THREE.Group();
  g.add(at(rbox(w + 2, h + 2, 0.8, 3, lit ? MAT.accent : MAT.accentDim), 0, 0, 0.1));
  g.add(at(rbox(w, h, 1.2, 2.5, MAT.inset), 0, 0, 0.3));
  for (let i = 0; i < 10; i++) g.add(at(axisZ(cyl(0.7, male ? 2.2 : 1, MAT.gold, 14)), (i - 4.5) * 2.54, 0, male ? 1.5 : 0.9));   // 10 pogo pins
  const mags = w >= 40 ? [[-(w / 2 - 5), 0], [w / 2 - 5, 0]] : [[-1, -1], [-1, 1], [1, -1], [1, 1]].map(([a, b]) => [a * (w / 2 - 5), b * (h / 2 - 4)]);
  for (const [x, y] of mags) g.add(at(axisZ(cyl(3, 1, MAT.steel, 24)), x, y, 0.9));
  return g;
}
function face(obj, dir) {   // turn something built facing +z to face dir
  const r = { "+z": [0, 0, 0], "-z": [0, Math.PI, 0], "+x": [0, Math.PI / 2, 0], "-x": [0, -Math.PI / 2, 0],
              "+y": [-Math.PI / 2, 0, 0], "-y": [Math.PI / 2, 0, 0] }[dir];
  obj.rotation.set(...r);
  return obj;
}

// ═══ THE BOARDS ════════════════════════════════════════════════════════
// ESP32-DevKitC lying flat, antenna end towards +x.
function esp32() {
  const { l, w } = PART.esp32, m = PART.wroom;
  const g = new THREE.Group();
  g.add(rbox(l, 1.6, w, 0.6, MAT.devkit));
  g.add(at(rbox(m.l, 0.9, m.w, 0.4, MAT.antenna), l / 2 - m.l / 2, 1.2, 0));             // WROOM module
  g.add(at(rbox(m.can, 2.4, m.w - 2, 0.4, MAT.can), l / 2 - m.l + m.can / 2 + 0.5, 2.1, 0)); // its metal can
  g.add(at(rbox(6, 3, 8, 0.6, MAT.steel), -l / 2 + 2.5, 2.2, 0));                        // micro-USB
  for (const s of [-1, 1]) {                                                               // header rows
    g.add(at(rbox(l - 4, 2.5, 2.5, 0.3, MAT.chip), -1, -1.6, s * (w / 2 - 1.3)));
    for (let i = 0; i < 19; i++) g.add(at(rbox(0.7, 8, 0.7, 0.1, MAT.gold), -l / 2 + 4 + i * 2.54, -5.5, s * (w / 2 - 1.3)));
  }
  for (const z of [-6, 6]) g.add(at(rbox(3, 1.4, 4, 0.3, MAT.chip), -l / 2 + 9, 1.4, z)); // EN / BOOT buttons
  return g;
}
const chipBox = (l, w, h) => rbox(l, h, w, 0.4, MAT.chip);

// Everything inside the core, at its real place, in the core's coordinates.
// Returns the group and the points the labels in the "inside" still point at.
export function internals({ explode = 0 } = {}) {
  const { l, h } = SIZE.core;
  const g = new THREE.Group(); g.name = "internals";
  const pts = {};
  const floor = -h / 2 + 2.5;
  const cellX = -14;                                                       // 2×18650 at the bottom
  for (const z of [-10.5, 10.5]) {
    g.add(at(axisX(cyl(PART.cell.r, PART.cell.l, MAT.cell, 40)), cellX, floor + PART.cell.r, z));
    g.add(at(axisX(cyl(PART.cell.r * 0.55, 1.5, MAT.steel, 24)), cellX + PART.cell.l / 2 + 0.6, floor + PART.cell.r, z));
  }
  pts.battery = [cellX - 20, floor + PART.cell.r, 20];
  const B = new THREE.Group(); B.name = "board"; B.position.y = explode; g.add(B);   // the board, lifted in exploded views
  const pcbY = floor + 2 * PART.cell.r + 3, pcb = { l: 104, w: 72 };     // the RDK board
  B.add(at(rbox(pcb.l, 1.6, pcb.w, 2, MAT.pcb), -6, pcbY, 0));
  pts.pcb = [-50, pcbY + explode, -30];
  const top = pcbY + 0.8, espY = top + 9;
  B.add(at(esp32(), -12, espY, -16.5)); pts.espState = [-20, espY + 2 + explode, -16.5];
  B.add(at(esp32(), -12, espY, 16.5));  pts.espRun = [-20, espY + 2 + explode, 16.5];
  B.add(at(chipBox(PART.l293d.l, PART.l293d.w, PART.l293d.h), 30, top + 1.7, 14)); pts.l293d = [30, top + 3 + explode, 14];
  for (let i = 0; i < 8; i++) for (const s of [-1, 1]) B.add(at(rbox(0.6, 2, 1.2, 0.1, MAT.steel), 30 - 8.9 + i * 2.54, top + 0.6, 14 + s * 3.8));
  B.add(at(chipBox(4, 4, 0.9), 30, top + 0.5, -2));  pts.mpu = [30, top + 1 + explode, -2];
  B.add(at(chipBox(3, 3, 0.8), 30, top + 0.5, -14)); pts.amp = [30, top + 1 + explode, -14];
  for (const s of [-1, 1]) B.add(at(chipBox(4, 3, 1), 26, top + 0.5, s * (pcb.w / 2 - 2.5)));
  pts.mic = [26, top + 1 + explode, pcb.w / 2 - 2.5];
  for (const z of [-24, 0, 24]) B.add(at(rbox(6, 6, 10, 0.5, MAT.servo), -48, top + 3, z));
  pts.headers = [-48, top + 6 + explode, 24];
  const { face: c } = SIZE.core;                                            // behind the face
  const visor = new THREE.Group(); visor.position.set(l / 2 - c / 2 - 6, h / 2 - c / 2 - 6, 0); visor.rotation.z = -Math.PI / 4; g.add(visor);
  for (const s of [-1, 1]) {
    visor.add(at(rbox(PART.oled.l, 1.2, PART.oled.w, 0.5, MAT.sonarPcb), 0, 0, s * 19));
    visor.add(at(rbox(PART.oled.al + 3, 1.4, PART.oled.aw + 4, 0.5, MAT.chip), 0, 0.4, s * 19));
  }
  visor.add(at(rbox(PART.spk.w, PART.spk.h, PART.spk.l * 0.6, 1.5, MAT.chip), 0, -3, 0));
  pts.oled = [l / 2 - c / 2 - 4, h / 2 - c / 2 - 4, -19];
  pts.speaker = [l / 2 - c / 2 - 8, h / 2 - c / 2 - 8, 0];
  g.userData.pts = pts;
  return g;
}

// ═══ THE CORE SHELL ════════════════════════════════════════════════════
// A side profile (rounded corners, the front-top edge cut at 45° for the face)
// pushed out sideways, with rounded edges all round.
function coreShell(mat = MAT.shell) {
  const { l, h, w, r, face: c } = SIZE.core, b = 5;
  const L = l / 2 - b, H = h / 2 - b, C = c - b * 0.586;
  const pts = [[-L, -H, r - b], [L, -H, r - b], [L, H - C, 3], [L - C, H, 3], [-L, H, r - b]];
  const sh = new THREE.Shape();
  pts.forEach(([x, y, rr], i) => {
    const [px, py] = pts[(i + pts.length - 1) % pts.length], [nx, ny] = pts[(i + 1) % pts.length];
    const toward = (ax, ay) => { const d = Math.hypot(ax - x, ay - y); return [x + (ax - x) / d * rr, y + (ay - y) / d * rr]; };
    const [ax, ay] = toward(px, py), [bx, by] = toward(nx, ny);
    if (i === 0) sh.moveTo(ax, ay); else sh.lineTo(ax, ay);
    sh.quadraticCurveTo(x, y, bx, by);
  });
  sh.closePath();
  const geo = new THREE.ExtrudeGeometry(sh, { depth: w - 2 * b, bevelEnabled: true, bevelThickness: b, bevelSize: b, bevelSegments: 6, curveSegments: 14 });
  geo.translate(0, 0, -(w - 2 * b) / 2);
  geo.computeVertexNormals();
  const m = new THREE.Mesh(geo, mat);
  m.castShadow = m.receiveShadow = mat !== MAT.ghost;
  m.name = "shell";
  return m;
}

// The face on the 45° visor. Two 0.96" OLEDs sit side by side behind smoked
// glass, one per eye, with the speaker grille between them. Each eye is DRAWN
// at the top of its screen: the balancer stands on its back, which turns the
// visor over, so it simply draws the eyes at the other end.
// Group: +y is the visor's outward normal, +x runs down the slope.
function faceParts(upsideDown = false) {
  const { l, h, face: c } = SIZE.core;
  const g = new THREE.Group(); g.name = "face";
  g.position.set(l / 2 - c / 2, h / 2 - c / 2, 0);
  g.rotation.z = -Math.PI / 4;
  const slope = c * Math.SQRT2;
  g.add(at(rbox(slope - 5, 0.8, 66, 3, MAT.screen), 0, 0.2, 0));
  const eyeU = (upsideDown ? 1 : -1) * slope * 0.16;
  for (const z of [-19, 19]) {
    const eye = cyl(3.8, 0.5, MAT.eye, 40); eye.scale.set(1.05, 1, 1.25); eye.castShadow = false;
    eye.name = "eye"; eye.userData.home = [eyeU, z]; eye.userData.up = upsideDown ? 1 : -1;   // the dashboard moves these
    g.add(at(eye, eyeU, 0.7, z));
  }
  const mouth = new THREE.Group(); mouth.name = "mouth"; g.add(mouth);                      // the speaker grille
  for (const u of [-1.6, 1.6]) for (let i = -2; i <= 2; i++) mouth.add(at(cyl(0.85, 0.9, MAT.shellLight, 16), u, 0.3, i * 2.7));
  return g;
}

// A microphone "ear": a pad with a pinhole over an INMP441 on the board.
function ear(side) {
  const { l, w, face: c } = SIZE.core;
  const g = new THREE.Group(); g.name = "ear";
  g.add(axisZ(cyl(5.5, 1.2, MAT.shellLight, 40)));
  const ring = new THREE.Mesh(new THREE.TorusGeometry(5.5, 0.55, 10, 48), MAT.accent); ring.position.z = side * 0.4; g.add(ring);
  g.add(axisZ(cyl(0.9, 1.4, MAT.inset, 16)));
  return at(g, l / 2 - c - 14, 4, side * (w / 2 + 0.3));
}

export function core({ upsideDown = false, ghost = false, explode = 0 } = {}) {
  const { l, h, w, r } = SIZE.core;
  const g = new THREE.Group();
  g.name = "core";
  g.add(coreShell(ghost ? MAT.ghost : MAT.shell));
  g.add(faceParts(upsideDown), ear(-1), ear(1));
  if (!ghost) g.add(at(rbox(l + 0.6, 1.1, w + 0.6, r, MAT.accent), 0, -h / 2 + 7, 0));   // light seam
  if (!ghost) {   // smoked window on the lid: the two ESP32 boards and the L293D show through
    const wx = 2, wl = 76, ww = 64;
    g.add(at(rbox(wl + 3, 0.8, ww + 3, 5, MAT.inset), wx, h / 2 + 0.1, 0));
    for (const z of [-16.5, 16.5]) { const e = esp32(); e.scale.set(1, 0.35, 1); g.add(at(e, wx - 6, h / 2 + 0.9, z)); }
    g.add(at(chipBox(PART.l293d.l, PART.l293d.w, 1.2), wx + 30, h / 2 + 0.9, 14));
    g.add(at(rbox(wl, 0.8, ww, 4, MAT.glass), wx, h / 2 + 2.4, 0));
  }
  // status LEDs (one per ESP32) and the mark, at the back of the lid
  g.add(at(cyl(1.6, 0.8, MAT.green, 16), -l / 2 + 12, h / 2 + 0.2, w / 2 - 12));
  g.add(at(cyl(1.6, 0.8, MAT.accent, 16), -l / 2 + 12, h / 2 + 0.2, w / 2 - 18));
  g.add(at(rbox(12, 0.4, 3, 1, MAT.accent), -l / 2 + 12, h / 2 + 0.1, -w / 2 + 12));
  // back: USB-C charging and power switch
  g.add(at(rbox(1.4, 3.4, 9, 1.5, MAT.inset), -l / 2 - 0.3, 6, -14));
  g.add(at(axisX(cyl(4, 1.6, MAT.shellLight, 32)), -l / 2 - 0.4, 6, 14));
  g.add(at(axisX(cyl(4.6, 0.4, MAT.accentDim, 32)), -l / 2 - 0.1, 6, 14));
  // snap ports
  g.add(at(face(port(30, 18), "-z"), SIZE.sidePortX, SIZE.axleY, -w / 2));
  g.add(at(face(port(30, 18), "+z"), SIZE.sidePortX, SIZE.axleY, w / 2));
  g.add(at(face(port(46, 14), "+x"), l / 2, SIZE.frontY, 0));
  g.add(at(face(port(30, 24), "+y"), SIZE.topPortX, h / 2, 0));
  if (ghost) g.add(internals({ explode }));
  return g;
}

// ═══ WHEEL POD: a black TT motor inside, the 65 mm wheel outside ═══════
export function wheelPod(side = 1) {
  const { l, h, w, r } = SIZE.pod, cw = SIZE.core.w / 2, wh = PART.wheel, tt = PART.tt;
  const g = new THREE.Group();
  g.name = side > 0 ? "pod-right" : "pod-left";
  const zPod = side * (cw + w / 2), podX = SIZE.sidePortX;   // the shaft is 24 mm behind the pod's centre
  g.add(at(rbox(l, h, w, r, MAT.shell), podX, SIZE.axleY, zPod));
  g.add(at(rbox(l + 0.5, 1, w - 6, 1, MAT.accentDim), podX, SIZE.axleY + h / 2 - 5, zPod));
  g.add(at(face(port(30, 18, { male: true }), side > 0 ? "-z" : "+z"), SIZE.sidePortX, SIZE.axleY, side * (cw + 0.2)));
  const wheel = new THREE.Group(); wheel.name = "wheel";
  wheel.add(axisZ(cyl(wh.r, wh.w, MAT.rubber, 72)));
  for (const dz of [-wh.w / 2 + 1.5, wh.w / 2 - 1.5]) { const t = new THREE.Mesh(new THREE.TorusGeometry(wh.r - 1.5, 1.6, 12, 72), MAT.rubber); t.position.z = dz; t.castShadow = true; wheel.add(t); }
  for (let k = -2; k <= 2; k++) { const t = new THREE.Mesh(new THREE.TorusGeometry(wh.r + 0.05, 0.45, 6, 72), MAT.inset); t.position.z = k * 4; wheel.add(t); }
  wheel.add(axisZ(cyl(wh.r - 9, wh.w + 1.2, MAT.shellLight, 64)));
  const ring = new THREE.Mesh(new THREE.TorusGeometry(wh.r - 9, 0.7, 10, 72), MAT.accent); ring.position.z = side * (wh.w / 2 + 0.7); wheel.add(ring);
  for (let k = 0; k < 5; k++) { const a = (k / 5) * Math.PI * 2; wheel.add(at(axisZ(cyl(3.4, 0.6, MAT.inset, 20)), Math.cos(a) * 13.5, Math.sin(a) * 13.5, side * (wh.w / 2 + 0.4))); }
  wheel.add(at(axisZ(cyl(5, 1.5, MAT.shell, 32)), 0, 0, side * (wh.w / 2 + 0.8)));
  g.add(at(wheel, SIZE.axleX, SIZE.axleY, side * (cw + w + 2 + wh.w / 2)));
  g.add(at(axisZ(cyl(2.7, 5, MAT.steel, 20)), SIZE.axleX, SIZE.axleY, side * (cw + w + 1)));
  return g;
}

// ═══ LEG POD: two 2-joint legs (hip + knee servo) for the walker ═══════
// Each leg moves in the side plane, so a foot position is two angles: the
// inverse-kinematics lesson in its simplest form.
export function legPod(side = 1, pose = { hip: -0.45, knee: 1.35 }) {
  const cw = SIZE.core.w / 2, L = SIZE.leg, s = PART.sg90;
  const g = new THREE.Group(); g.name = side > 0 ? "legs-right" : "legs-left";
  const barW = 16, zBar = side * (cw + barW / 2), y0 = SIZE.axleY;
  g.add(at(rbox(2 * L.hipX + 30, 22, barW, 6, MAT.shell), 0, y0, zBar));
  g.add(at(rbox(2 * L.hipX + 30.5, 1, barW - 6, 1, MAT.accentDim), 0, y0 + 6, zBar));
  g.add(at(face(port(30, 18, { male: true }), side > 0 ? "-z" : "+z"), SIZE.sidePortX, y0, side * (cw + 0.2)));
  for (const end of [-1, 1]) {
    const hipX = end * L.hipX, zHip = side * (cw + barW + s.w / 2 + 1);
    g.add(at(rbox(s.l + 6, s.h + 6, s.w + 2, 4, MAT.servo), hipX, y0, zHip));             // hip servo
    g.add(at(axisZ(cyl(4.5, 2, MAT.accent, 32)), hipX, y0, zHip + side * (s.w / 2 + 2)));  // lit horn
    const leg = new THREE.Group(); leg.position.set(hipX, y0, zHip + side * (s.w / 2 + 5)); g.add(leg);
    // front legs reach forward, back legs backward; knees bend outwards
    const a1 = end > 0 ? pose.hip : Math.PI - pose.hip, k = end > 0 ? pose.knee : -pose.knee;
    const knee = [Math.cos(a1) * L.thigh, Math.sin(a1) * L.thigh];
    const a2 = a1 - k;
    const foot = [knee[0] + Math.cos(a2) * L.shin, knee[1] + Math.sin(a2) * L.shin];
    const thigh = rbox(L.thigh + 10, 12, 6, 3, MAT.shellLight); thigh.rotation.z = a1;
    leg.add(at(thigh, knee[0] / 2, knee[1] / 2, 0));
    leg.add(at(rbox(s.h + 4, s.l + 4, s.w + 2, 4, MAT.servo), knee[0], knee[1], side * 6));   // knee servo
    leg.add(at(axisZ(cyl(3.5, 2, MAT.accent, 28)), knee[0], knee[1], side * (6 + s.w / 2 + 2)));
    const shin = rbox(L.shin, 8, 6, 3, MAT.shell); shin.rotation.z = a2;
    leg.add(at(shin, (knee[0] + foot[0]) / 2, (knee[1] + foot[1]) / 2, side * 13));
    const toe = new THREE.Mesh(new THREE.SphereGeometry(L.foot + 1, 28, 18), MAT.rubber); toe.castShadow = true;
    leg.add(at(toe, foot[0], foot[1], side * 13));
    g.userData.footY = y0 + foot[1] - L.foot - 1;
  }
  return g;
}

// ═══ FRONT MODULES ═════════════════════════════════════════════════════
function caster(x, topY) {
  const g = new THREE.Group(), b = SIZE.ball;
  const housingH = topY - (GROUND + b * 1.2);
  g.add(at(cyl(b + 1.8, housingH, MAT.shellLight, 40), x, topY - housingH / 2, 0));
  const ball = new THREE.Mesh(new THREE.SphereGeometry(b, 32, 24), MAT.steel); ball.castShadow = true;
  g.add(at(ball, x, GROUND + b, 0));
  return g;
}

export function casterNose() {
  const { l, h, w } = SIZE.nose, x0 = SIZE.core.l / 2, y = SIZE.frontY;
  const g = new THREE.Group(); g.name = "caster-nose";
  g.add(at(rbox(l, h, w, 9, MAT.shell), x0 + l / 2, y, 0));
  g.add(at(face(port(46, 14, { male: true }), "-x"), x0 + 0.2, y, 0));
  g.add(at(rbox(3, 2, w * 0.55, 1, MAT.accent), x0 + l - 0.2, y + 3, 0));
  g.add(caster(x0 + l / 2, y - h / 2 + 1));
  return g;
}

export function sensorNose() {
  const x0 = SIZE.core.l / 2, y = SIZE.frontY, ir = PART.irBar;
  const g = new THREE.Group(); g.name = "sensor-nose";
  g.add(at(rbox(24, 20, 56, 8, MAT.shell), x0 + 12, y, 0));
  g.add(at(face(port(46, 14, { male: true }), "-x"), x0 + 0.2, y, 0));
  const barY = GROUND + 11, barX = x0 + 40;
  const arm = rbox(36, 7, 30, 3.4, MAT.shell); arm.rotation.z = -0.62;
  g.add(at(arm, x0 + 28, (barY + y - 3) / 2, 0));
  g.add(at(rbox(ir.w, 10, ir.l + 6, 5, MAT.shell), barX, barY, 0));
  g.add(at(rbox(ir.w + 0.6, 0.9, ir.l, 1, MAT.accentDim), barX, barY + 1, 0));
  const lit = [0, 0, 1, 0, 0];
  for (let i = 0; i < 5; i++) {
    const z = (i - 2) * 18;
    const led = at(cyl(2, 0.8, lit[i] ? MAT.accent : MAT.ledOff, 20), barX - 3, barY + 5.2, z); led.name = "ir" + i; g.add(led);
    for (const dz of [-3, 3]) {
      const lens = new THREE.Mesh(new THREE.SphereGeometry(2.3, 20, 12, 0, Math.PI * 2, 0, Math.PI / 2), MAT.lens);
      lens.rotation.x = Math.PI; g.add(at(lens, barX, barY - 5, z + dz));
    }
  }
  g.add(caster(x0 + 12, y - 9));
  return g;
}

// ═══ TOP MODULE: sonar turret (HC-SR04 on a servo) ════════════════════
export function sonarTurret(yaw = 0) {
  const { h } = SIZE.core, s = PART.sg90, u = PART.hcsr04, x = SIZE.topPortX;
  const g = new THREE.Group(); g.name = "sonar";
  g.add(at(face(port(30, 24, { male: true }), "-y"), x, h / 2 + 0.2, 0));
  g.add(at(rbox(30, 6, 30, 5, MAT.shell), x, h / 2 + 3, 0));                            // base
  g.add(at(rbox(s.w + 8, s.h + 2, s.l + 8, 5, MAT.shell), x, h / 2 + 6 + s.h / 2, 0));    // servo housing
  g.add(at(cyl(5, 2, MAT.accent, 32), x, h / 2 + 8 + s.h, 0));                            // horn ring
  const head = new THREE.Group(); head.position.set(x, h / 2 + 11 + s.h + u.h / 2, 0); head.rotation.y = yaw; head.name = "sonar-head"; g.add(head);
  head.add(at(rbox(14, u.h + 6, u.l + 10, 6, MAT.shell), -3, 0, 0));                     // head shell
  head.add(at(rbox(1.6, u.h, u.l, 1, MAT.sonarPcb), 4.5, 0, 0));                         // HC-SR04 board
  for (const z of [-u.gap / 2, u.gap / 2]) {
    head.add(at(axisX(cyl(u.can, u.canH, MAT.can, 40)), 4.5 + u.canH / 2, 0, z));
    head.add(at(axisX(cyl(u.can - 1.2, 0.6, MAT.mesh, 40)), 4.6 + u.canH, 0, z));
  }
  head.add(at(axisX(cyl(1.2, 1.2, MAT.amber, 16)), 5.6, u.h / 2 - 3, 0));
  return g;
}

// ═══ CONFIGURATIONS: each stands on the floor at y = 0 ═════════════════
export function assemble(project, { ghost = false } = {}) {
  const g = new THREE.Group();
  const parts = { core: core({ upsideDown: project === "bal", ghost }) };
  if (project === "legs") Object.assign(parts, { left: legPod(-1), right: legPod(1), sonar: sonarTurret(-0.3) });
  else Object.assign(parts, { left: wheelPod(-1), right: wheelPod(1) });
  if (project === "car") Object.assign(parts, { nose: casterNose(), sonar: sonarTurret(0.35) });
  if (project === "lf") parts.nose = sensorNose();
  if (project === "irservo") Object.assign(parts, { nose: sensorNose(), sonar: sonarTurret(0) });   // the real-hardware test: IR bar → servo
  for (const p of Object.values(parts)) g.add(p);
  const holder = new THREE.Group(); holder.add(g);
  if (project === "bal") {
    g.rotation.z = Math.PI / 2;                                   // stand on the back face
    g.position.y = -SIZE.axleX + PART.wheel.r;                    // wheel bottoms on the floor
    g.position.x = SIZE.axleY;
  } else if (project === "legs") {
    g.position.y = -parts.left.userData.footY;
  } else {
    g.position.y = -GROUND;
  }
  return { group: holder, parts, inner: g };
}
