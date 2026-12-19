// ═══ RDK DASHBOARD: THE 3D VIEW ════════════════════════════════════════
// What it does: shows the real robot kit (rdk/web/3d/kit.js) for the project
//              that is open, driven by the same frames and "say" events as
//              the 2D world. Wheels turn, the line sensor's LEDs light, the
//              balancer tilts. The face reacts to what the robot says: the
//              eyes look at the part to check, the speaker grille pulses
//              while it talks, and the part to check glows.
// How app.js uses it (all optional, nothing breaks if WebGL is missing):
//   Robot3D.setProject(p, track)   build the robot for car / lf / bal
//   Robot3D.frame(f)               a live frame from the server
//   Robot3D.say(m)                 a "say" event (kind code / hw / ok)
//   Robot3D.suspects(list)         glow the parts for these wire groups
//   Robot3D.show(on)               the 3D tab was opened or closed
// Units: millimetres, +x = the robot's front, +y = up. The 2D world is in
//        screen pixels; PX turns those into millimetres on the 3D floor.
import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";
import { assemble, MAT } from "./3d/kit.js";

const PX = 2.5;                    // mm per pixel of the 2D world
const WORLD = { w: 900, h: 520 };  // the 2D world's size in pixels
const BAL_M = 100;                 // mm per unit of the balancer's bx

// ═══ 1. WHAT EACH WIRE GROUP MEANS ON THE REAL KIT ═════════════════════
// parts: which pieces glow · look: where the eyes turn (-1 left … 1 right)
const GROUPS = {
  ml: { parts: ["left"], look: -1, say: "Left wheel pod: its motor wires" },
  mr: { parts: ["right"], look: 1, say: "Right wheel pod: its motor wires" },
  ctrl: { parts: ["core"], look: 0, say: "The board: the motor driver's control pins" },
  gnd: { parts: ["core", "left", "right"], look: 0, say: "Ground: every part shares it" },
  bat: { parts: ["core"], look: 0, say: "The battery inside the core" },
  irp: { parts: ["nose"], look: 0, say: "Sensor nose: its power" },
  mpup: { parts: ["core"], look: 0, say: "The MPU-6050 on the board: its power" },
  i2c: { parts: ["core"], look: 0, say: "The MPU-6050 on the board: SDA / SCL" },
  irbar: { parts: ["nose"], look: 0, say: "Sensor nose" },
  mpu: { parts: ["core"], look: 0, say: "The MPU-6050 on the board" },
};
for (let i = 1; i <= 5; i++) GROUPS["s" + i] = { parts: ["nose"], led: i - 1, look: (i - 3) / 2, say: `Sensor nose: IR sensor ${i}` };
// the real ESP32 test kit (rdk hardware): IR bar on GPIO 25 33 32 35 34, servo on 19
const IR_GPIO = [25, 33, 32, 35, 34];
for (let i = 1; i <= 5; i++) GROUPS["ir" + i] = { parts: ["nose"], led: i - 1, look: (i - 3) / 2, say: `IR sensor ${i}: OUT${i} → GPIO ${IR_GPIO[i - 1]}` };
Object.assign(GROUPS, {
  irpwr: { parts: ["nose"], look: 0, say: "IR bar power: VCC → 3V3, GND → the GND beside GPIO 13" },
  servo: { parts: ["sonar"], look: 0, say: "Servo: signal → GPIO 19, red → 5V, brown → the GND beside 19" },
});

// What a click on a part tells the student.
const PIN10 = "Port: 10 pins · GND · VBAT · 5V · 3V3 · ID · IO1–IO5";
const INFO = {
  core: ["Core", "The RDK board: two ESP32s (one reports the kit's state, one runs your code and streams it to the PC over Wi-Fi), an L293D motor driver, an MPU-6050, two INMP441 microphone ears, a speaker mouth and two 18650 cells.",
    "Four snap ports: two sides, front, top"],
  left: ["Left wheel pod", "A black TT gear motor and a 65 mm wheel.", PIN10 + " · driven by L293D OUT1 / OUT2"],
  right: ["Right wheel pod", "A black TT gear motor and a 65 mm wheel.", PIN10 + " · driven by L293D OUT3 / OUT4"],
  "caster-nose": ["Caster nose", "A steel ball caster. It holds only an ID resistor, so the kit knows it is there.", PIN10],
  "sensor-nose": ["Sensor nose", "A 5-way IR line sensor and a ball caster. Each sensor sees black or white under it.", PIN10 + " · IO1–IO5 → S1–S5"],
  sonar: ["Sonar turret", "An HC-SR04 ultrasonic sensor on an SG90 servo, so it can turn and look around.", PIN10 + " · trigger, echo and servo on IO pins"],
};

const INFO_HW = {
  core: ["ESP32 DevKitC", "In this test the core stands for the ESP32 on your desk, plugged into the laptop by USB.", "Servo: GPIO 19 · IR bar: GPIO 25, 33, 32, 35, 34"],
  "sensor-nose": ["5-way IR sensor bar", "Each sensor lights its LED when it sees the white line. Powered from 3V3.", "OUT1–OUT5 → GPIO 25, 33, 32, 35, 34 · VCC → 3V3 · GND → beside GPIO 13"],
  sonar: ["Servo (SG90)", "It points to the side that sees the line: left 180°, middle 90°, right 0°. The sonar on top is just along for the ride.", "Signal → GPIO 19 · 5V · GND beside 19"],
};

// ═══ 2. SCENE ══════════════════════════════════════════════════════════
const R = {
  ready: false, on: false, p: null, track: [], bot: null, f: null,
  mood: "idle", moodUntil: 0, look: 0, talkUntil: 0, blinkAt: 0, hop: 0,
  glow: [], glowColor: 0xf59e0b, glowUntil: 0, card: null,
};
let host, renderer, scene, camera, controls, sun, floor, clock;
const pivot = new THREE.Group();                 // the balancer tilts about its axle
const mover = new THREE.Group();                 // where the robot is on the floor
mover.add(pivot);
const eyeMat = MAT.eye.clone(), mouthMat = MAT.shellLight.clone(), irOn = MAT.accent, irOff = MAT.ledOff;
eyeMat.emissiveIntensity = 1.0;                  // lower than the stills, so the mood colour shows
mouthMat.emissive = new THREE.Color(0x818cf8); mouthMat.emissiveIntensity = 0;
const glowMat = new THREE.MeshStandardMaterial({ color: 0x3a2a12, emissive: 0xf59e0b, emissiveIntensity: 1, roughness: 0.5 });
const EYE = { idle: 0xa5b4fc, hw: 0xf59e0b, code: 0x60a5fa, ok: 0x4ade80 };

function init() {
  host = document.getElementById("view3d");
  try {
    renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
  } catch (e) {
    host.innerHTML = `<div class="v3-msg">The 3D view needs WebGL, which this browser has turned off.</div>`;
    return;
  }
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 1.05;
  renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  host.prepend(renderer.domElement);
  scene = new THREE.Scene();
  const pm = new THREE.PMREMGenerator(renderer);
  scene.environment = pm.fromScene(new RoomEnvironment(), 0.04).texture;
  scene.environmentIntensity = 0.55;
  camera = new THREE.PerspectiveCamera(32, 1, 5, 20000);
  camera.position.set(330, 260, 420);
  controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true;
  controls.addEventListener("start", () => (R.swing = null));   // the student's own drag wins controls.enablePan = false;
  controls.minDistance = 220; controls.maxDistance = 1600; controls.maxPolarAngle = Math.PI * 0.48;
  controls.target.set(0, 50, 0);
  scene.add(new THREE.HemisphereLight(0xb8c4ff, 0x10131c, 0.5));
  sun = new THREE.DirectionalLight(0xffffff, 2.2);
  sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048); sun.shadow.bias = -0.0004; sun.shadow.radius = 4;
  Object.assign(sun.shadow.camera, { left: -260, right: 260, top: 260, bottom: -260, near: 10, far: 2000 });
  scene.add(sun, sun.target);
  const rim = new THREE.DirectionalLight(0x818cf8, 1.2); rim.position.set(-400, 200, -500); scene.add(rim);
  scene.add(mover);
  clock = new THREE.Clock();
  new ResizeObserver(resize).observe(host);
  clickToName();
  R.ready = true;
  build();
  renderer.setAnimationLoop(tick);
}
function resize() {
  const w = host.clientWidth, h = host.clientHeight;
  if (!w || !h) return;
  renderer.setSize(w, h, false); renderer.domElement.style.width = w + "px"; renderer.domElement.style.height = h + "px";
  camera.aspect = w / h; camera.updateProjectionMatrix();
}

// ═══ 3. THE FLOOR: the same world the 2D view draws ════════════════════
function makeFloor() {
  if (floor) { scene.remove(floor); floor.geometry.dispose(); floor.material.map?.dispose(); floor.material.dispose(); }
  const c = document.createElement("canvas"), k = 2;
  c.width = WORLD.w * k; c.height = WORLD.h * k;
  const g = c.getContext("2d"); g.scale(k, k);
  if (R.p === "lf") {
    g.fillStyle = "#e9ece1"; roundRect(g, 40, 20, 820, 480, 18); g.fill();
    g.strokeStyle = "#11151f"; g.lineWidth = 16; g.lineJoin = "round"; g.beginPath();
    R.track.forEach(([x, y], i) => (i ? g.lineTo(x, y) : g.moveTo(x, y))); g.closePath(); g.stroke();
  } else {
    g.fillStyle = "#161d2e"; roundRect(g, 40, 20, 820, 480, 18); g.fill();
    g.strokeStyle = "#222c44"; g.lineWidth = 1.2;
    for (let x = 80; x < 860; x += 40) line(g, x, 20, x, 500);
    for (let y = 60; y < 500; y += 40) line(g, 40, y, 860, y);
  }
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace; tex.anisotropy = renderer.capabilities.getMaxAnisotropy();
  const W = WORLD.w * PX, H = WORLD.h * PX;
  floor = new THREE.Mesh(new THREE.PlaneGeometry(W, H), new THREE.MeshStandardMaterial({ map: tex, roughness: 0.9, transparent: true }));
  floor.rotation.x = -Math.PI / 2; floor.position.set(W / 2, 0, H / 2); floor.receiveShadow = true;
  if (R.p === "bal" || R.p === "irservo") floor.position.set(0, 0, 0);   // these stay in the middle
  scene.add(floor);
}
function roundRect(g, x, y, w, h, r) { g.beginPath(); g.roundRect(x, y, w, h, r); }
function line(g, x1, y1, x2, y2) { g.beginPath(); g.moveTo(x1, y1); g.lineTo(x2, y2); g.stroke(); }

// ═══ 4. THE ROBOT ══════════════════════════════════════════════════════
function build() {
  if (!R.ready || !R.p) return;
  if (R.bot) pivot.remove(R.bot.group);
  R.bot = assemble(R.p);
  const b = R.bot;
  b.eyes = []; b.wheels = []; b.leds = []; b.mouth = null; b.sonar = null;
  b.group.traverse((o) => {
    if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; }
    if (o.name === "eye") { o.material = eyeMat; b.eyes.push(o); }
    if (o.name === "mouth") { b.mouth = o; o.children.forEach((d) => (d.material = mouthMat)); }
    if (o.name === "wheel") b.wheels.push(o);
    if (/^ir\d$/.test(o.name)) b.leds[+o.name[2]] = o;
    if (o.name === "sonar-head") b.sonar = o;
  });
  b.wheels.sort((a, c) => a.getWorldPosition(new THREE.Vector3()).z - c.getWorldPosition(new THREE.Vector3()).z);   // [left, right]
  b.spin = [0, 0];
  // the balancer's axle sits at x = 0, y = wheel radius: tilt about it
  if (R.p === "bal") { b.group.position.y = -32.5; pivot.position.y = 32.5; }
  else { b.group.position.y = 0; pivot.position.y = 0; }
  pivot.rotation.set(0, 0, 0);
  pivot.add(b.group);
  makeFloor();
  if (R.p === "irservo") {                         // the white line under the sensor bar, where the sensors see it
    b.line = new THREE.Mesh(new THREE.PlaneGeometry(240, 1), new THREE.MeshStandardMaterial({ color: 0xf4f6f8, roughness: 0.7 }));
    b.line.rotation.x = -Math.PI / 2; b.line.position.set(60, 0.6, 0); b.line.receiveShadow = true; b.line.visible = false;
    pivot.add(b.line);
    b.yaw = 0;
  } else if (pivot.children.length > 1) pivot.children.filter((c) => c !== b.group).forEach((c) => pivot.remove(c));
  R.glow = []; R.card = null; card();
  place(true);
}

// Where the robot is: from the last frame, or a starting spot.
function place(jump, dt = 0) {
  const f = R.f && R.f.p === R.p ? R.f : null;
  let pos;
  if (R.p === "irservo") {
    pos = new THREE.Vector3(0, 0, 0); mover.rotation.y = 0;
  } else if (R.p === "bal") {
    pos = new THREE.Vector3((f ? f.bx : 0) * BAL_M, 0, 0);
    mover.rotation.y = 0;
    pivot.rotation.z = -THREE.MathUtils.degToRad(f ? f.th : 1.7);
  } else {
    const x = f ? f.x : R.p === "lf" ? 300 : 450, y = f ? f.y : R.p === "lf" ? 110 : 300, h = f ? f.h : R.p === "lf" ? 0 : -Math.PI / 2;
    pos = new THREE.Vector3(x * PX, 0, y * PX);
    mover.rotation.y = -h;
  }
  const d = pos.clone().sub(mover.position);
  mover.position.copy(pos);
  // the camera follows the robot; on a jump (new project) it is put back in front of it
  const lift = R.p === "bal" ? 95 : 45;
  if (jump) {
    controls.target.set(pos.x, lift, pos.z);
    // front-left of the robot, so the face is the first thing the student sees
    const side = R.p === "bal" ? new THREE.Vector3(-300, 150, 500) : new THREE.Vector3(430, 260, -300);
    camera.position.copy(pos).add(side.applyAxisAngle(new THREE.Vector3(0, 1, 0), mover.rotation.y));
  } else {
    controls.target.add(d); camera.position.add(d);
    controls.target.y += (lift - controls.target.y) * 0.1;
  }
  if (R.swing) {                                   // turning to face a part that needs checking
    // go round the robot, not through it: ease the angles and the distance
    const want = new THREE.Spherical().setFromVector3(R.swing.clone().applyAxisAngle(new THREE.Vector3(0, 1, 0), mover.rotation.y));
    const now = new THREE.Spherical().setFromVector3(camera.position.clone().sub(controls.target));
    let dTheta = want.theta - now.theta;
    dTheta = Math.atan2(Math.sin(dTheta), Math.cos(dTheta));               // the short way round
    const k = 1 - Math.exp(-dt * 4);                                       // the same speed at any frame rate
    now.theta += dTheta * k; now.phi += (want.phi - now.phi) * k; now.radius += (want.radius - now.radius) * k;
    camera.position.copy(controls.target).add(new THREE.Vector3().setFromSpherical(now));
    if (Math.abs(dTheta) < 0.01 && Math.abs(want.radius - now.radius) < 3) R.swing = null;
  }
  sun.position.copy(pos).add(new THREE.Vector3(260, 520, 180)); sun.target.position.copy(pos);
}

// ═══ 5. EVERY FRAME ════════════════════════════════════════════════════
function tick() {
  const dt = Math.min(clock.getDelta(), 0.1), now = performance.now();
  if (!R.on || !R.bot) return;
  const b = R.bot, f = R.f && R.f.p === R.p ? R.f : null;
  place(false, dt);
  // wheels: car and line follower from the wheel commands, balancer from its roll
  if (R.p === "bal") {
    const s = f ? f.spin : 0;
    for (const w of b.wheels) w.rotation.z = -s;
  } else if (f) {
    [f.wl, f.wr].forEach((v, i) => { b.spin[i] -= (v || 0) * 14 * dt; if (b.wheels[i]) b.wheels[i].rotation.z = b.spin[i]; });
  }
  if ((R.p === "lf" || R.p === "irservo") && f?.reads) f.reads.forEach((on, i) => b.leds[i] && !R.glow.some(([o]) => o === b.leds[i]) && (b.leds[i].material = on ? irOn : irOff));
  if (R.p === "irservo") irservo(f, dt);
  face(now, dt, f);
  // glowing parts pulse until the time is up
  if (R.glow.length) {
    if (now > R.glowUntil) unglow();
    else glowMat.emissiveIntensity = 0.35 + 0.9 * (0.5 + 0.5 * Math.sin(now / 160));
  }
  controls.update();
  renderer.render(scene, camera);
}

// The real test kit: the turret follows the servo, the white line sits where the sensors see it.
function irservo(f, dt) {
  const b = R.bot;
  if (b.sonar && f && f.angle !== null && f.angle !== undefined) {
    const want = THREE.MathUtils.degToRad(f.angle - 90);       // 180° = left, 90° = ahead, 0° = right
    b.yaw += (want - b.yaw) * (1 - Math.exp(-dt * 10));         // an SG90 takes about 0.2 s
    b.sonar.rotation.y = b.yaw;
  }
  const on = (f?.reads || []).map((v, i) => (v ? (i - 2) * 18 : null)).filter((z) => z !== null);
  b.line.visible = on.length > 0;
  if (on.length) {
    const z0 = Math.min(...on) - 9, z1 = Math.max(...on) + 9;
    b.line.scale.y = z1 - z0; b.line.position.z = (z0 + z1) / 2;
  }
}

// The face: blink, look, mood colour, and the mouth while it talks.
function face(now, dt, f) {
  const b = R.bot;
  if (R.mood !== "idle" && now > R.moodUntil) { R.mood = "idle"; R.look = 0; }
  const fallen = R.p === "bal" && f?.fallen;
  const mood = fallen && R.mood === "idle" ? "hw" : R.mood;
  eyeMat.emissive.lerp(new THREE.Color(EYE[mood]), 0.25); eyeMat.color.copy(eyeMat.emissive);
  if (now > R.blinkAt + 140) R.blinkAt = now + 2200 + Math.random() * 3000;
  const blink = now > R.blinkAt ? 0.12 : 1;
  const open = mood === "ok" ? 0.5 : fallen ? 0.35 : mood === "code" ? 0.8 : 1;
  for (const e of b.eyes) {
    const [u0, z0] = e.userData.home, up = e.userData.up;
    const lookU = mood === "code" ? up * 1.6 : mood === "ok" ? up * 1.1 : 0;
    e.position.x += (u0 + lookU - e.position.x) * 0.15;
    e.position.z += (z0 + R.look * 3.2 - e.position.z) * 0.15;
    e.scale.x += (1.05 * open * blink - e.scale.x) * (blink < 1 ? 0.6 : 0.2);
  }
  const talk = now < R.talkUntil ? 0.5 + 0.5 * Math.abs(Math.sin(now / 70) * Math.sin(now / 190 + 1)) : 0;
  mouthMat.emissiveIntensity += (talk * 2.4 - mouthMat.emissiveIntensity) * 0.35;
  // a small happy hop
  if (R.hop > 0) { R.hop = Math.max(0, R.hop - dt); R.bot.group.position.y = (R.p === "bal" ? -32.5 : 0) + Math.sin((1 - R.hop / 0.6) * Math.PI) * 14; }
}

// ═══ 6. GLOWING PARTS ══════════════════════════════════════════════════
function partGroup(key) {
  const P = R.bot?.parts || {};
  return P[key] || null;
}
function glow(groups, color, ms) {
  unglow();
  if (!R.bot) return;
  const want = new Set(), leds = [];
  for (const g of groups || []) { const G = GROUPS[g]; if (!G) continue; G.parts.forEach((p) => want.add(p)); if (G.led !== undefined) leds.push(G.led); }
  glowMat.emissive.setHex(color); R.glowColor = color;
  for (const k of want) {
    // a module glows all over; the core (where the board and battery are) only along its light seam
    const mats = k === "core" ? [MAT.accent, MAT.accentDim] : [MAT.shell, MAT.shellLight];
    partGroup(k)?.traverse((o) => {
      if (o.isMesh && mats.includes(o.material)) { R.glow.push([o, o.material]); o.material = glowMat; }
    });
  }
  for (const i of leds) { const o = R.bot.leds[i]; if (o) { R.glow.push([o, o.material]); o.material = glowMat; } }
  R.glowUntil = performance.now() + ms;
}
function unglow() { for (const [o, m] of R.glow) o.material = m; R.glow = []; }
function lookAt(groups) {
  const l = (groups || []).map((g) => GROUPS[g]?.look).filter((v) => v !== undefined);
  return l.length ? Math.max(-1, Math.min(1, l.reduce((a, c) => a + c, 0) / l.length)) : 0;
}

// ═══ 7. CLICK A PART TO SEE WHAT IT IS ═════════════════════════════════
function clickToName() {
  const ray = new THREE.Raycaster(), at = new THREE.Vector2();
  let down = null;
  renderer.domElement.addEventListener("pointerdown", (e) => (down = [e.clientX, e.clientY]));
  renderer.domElement.addEventListener("pointerup", (e) => {
    if (!down || Math.hypot(e.clientX - down[0], e.clientY - down[1]) > 4 || !R.bot) return;
    const r = renderer.domElement.getBoundingClientRect();
    at.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
    ray.setFromCamera(at, camera);
    const hit = ray.intersectObject(R.bot.group, true)[0];
    let key = null;
    for (let o = hit?.object; o && !key; o = o.parent) {
      for (const [k, g] of Object.entries(R.bot.parts)) if (g === o) key = k === "nose" ? g.name : k;
    }
    R.card = key && key !== R.card ? key : null;
    card();
  });
}
function card(text) {
  const el = document.getElementById("v3-card");
  if (!el) return;
  if (text) { el.innerHTML = text; el.className = "v3-card hw"; return; }
  const i = R.card && ((R.p === "irservo" && INFO_HW[R.card]) || INFO[R.card]);
  el.className = "v3-card" + (i ? "" : " gone");
  if (i) el.innerHTML = `<b>${i[0]}</b><p>${i[1]}</p><small>${i[2]}</small>`;
}

// ═══ 8. WHAT app.js CALLS ══════════════════════════════════════════════
window.Robot3D = {
  setProject(p, track) {
    if (track) R.track = track;
    if (p === R.p && R.bot) return;
    R.p = p; R.f = null; build();
  },
  frame(f) { R.f = f; if (f.p !== R.p) this.setProject(f.p); },
  say(m) {
    if (m.project && m.project !== R.p) return;
    const ms = 6000, now = performance.now();
    R.talkUntil = now + Math.min(5000, Math.max(1200, (m.text || "").length * 45));
    R.mood = m.kind in EYE ? m.kind : "idle"; R.moodUntil = now + ms;
    if (m.kind === "hw" && m.suspects?.length) this.suspects(m.suspects);
    else if (m.kind === "ok") {
      R.look = 0; R.hop = 0.6;
      if (R.glow.length) { glowMat.emissive.setHex(0x22c55e); R.glowUntil = now + 1500; }
      card();
    } else R.look = 0;
  },
  suspects(list) {
    if (!list?.length) return;
    R.look = lookAt(list); R.mood = "hw"; R.moodUntil = performance.now() + 6000;
    // swing the camera round to the side that needs checking, a little in front so the face shows
    const side = Math.sign(R.look);
    if (R.p !== "bal" && side) R.swing = new THREE.Vector3(260, 230, side * 360);
    glow(list, 0xf59e0b, 6000);
    const names = [...new Set(list.map((g) => GROUPS[g]?.say).filter(Boolean))];
    if (names.length) { R.card = null; card(`<b>Check here</b><p>${names.join("<br>")}</p><small>${R.p === "irservo" ? "Open Wiring to see which pin." : "Open Wiring to unplug or fix the wire."}</small>`); clearTimeout(R.cardT); R.cardT = setTimeout(() => !R.card && card(), 6000); }
  },
  show(on) {
    R.on = on;
    if (on && !host) init();
    if (on && R.ready) { resize(); place(true); }
  },
};
// app.js may have picked the project before this module loaded
if (typeof S !== "undefined") window.Robot3D.setProject(S.p, S.track);   // eslint-disable-line no-undef
if (typeof S !== "undefined" && S.view === "3d") window.Robot3D.show(true);   // eslint-disable-line no-undef
