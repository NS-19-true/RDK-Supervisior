// ═══ RDK DASHBOARD (browser side) ══════════════════════════════════════
// What it does: draws the robot from the live frames the server sends,
// shows what the robot says, and sends the student's actions (edit, Run,
// unplug a wire) to the server. All judging happens on the server.
// Sections:  1 helpers · 2 state and server calls · 3 worlds · 4 wiring view
//            5 the robot talking · 6 code editor · 7 run, projects, views
//            8 revision challenge · 9 start and end of a session · 10 live events

// ═══ 1. HELPERS ════════════════════════════════════════════════════════
const $ = (s) => document.querySelector(s);
const NS = "http://www.w3.org/2000/svg";
function el(tag, attrs, parent) {
  const e = document.createElementNS(NS, tag);
  for (const k in attrs) e.setAttribute(k, attrs[k]);
  if (parent) parent.appendChild(e);
  return e;
}
function text(parent, x, y, str, attrs = {}) {
  const t = el("text", { x, y, "text-anchor": "middle", ...attrs }, parent); t.textContent = str; return t;
}
function toast(msg) {
  const t = $("#toast"); t.textContent = msg; t.classList.remove("hidden");
  clearTimeout(toast.t); toast.t = setTimeout(() => t.classList.add("hidden"), 3000);
}
const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));
const mmss = (s) => `${Math.floor(s / 60)}:${String(Math.round(s % 60)).padStart(2, "0")}`;
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
function button(label, fn, cls = "") { const b = document.createElement("button"); b.textContent = label; b.onclick = fn; b.className = cls; return b; }

// ═══ 2. STATE AND SERVER CALLS ═════════════════════════════════════════
const S = {
  p: "car", view: "world", running: false, stale: false, ranCode: null, t0: Date.now(),
  session: null, challenge: null, progress: {}, wires: {}, track: [], projects: {},
  chat: { car: [], lf: [], bal: [] }, active: { car: {}, lf: {}, bal: {} },
  bench: {}, typed: {}, frame: null, trail: [], trailN: 0, suspects: null,
};
async function api(path, body) {
  const r = await fetch(path, { method: body === undefined ? "GET" : "POST",
    headers: { "Content-Type": "application/json" }, body: body === undefined ? undefined : JSON.stringify(body) });
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(data.detail || r.statusText);
  return data;
}
function applySession(s) {
  if (!s) return;
  S.session = s; S.p = s.project; S.running = s.running; S.stale = s.stale;
  S.challenge = s.challenge; S.progress = s.challenge_progress || {};
  const b = s.bench; S.bench[S.p] = { unplugged: new Set(b.unplugged), battery_v: b.battery_v };
  const st = s.student;
  $("#who").innerHTML = st ? `<b>${esc(st.name)}</b> · session ${s.session_no} · <span id="clock">${clockText()}</span>` : "";
  document.querySelectorAll("#projects button").forEach((x) => {
    x.classList.toggle("on", x.dataset.p === S.p); x.disabled = !!S.challenge;
  });
  setStatus(); renderChallenge();
}
const bench = () => S.bench[S.p] || (S.bench[S.p] = { unplugged: new Set(), battery_v: 7.6 });

// ═══ 3. WORLDS: drawn from the server's frames ═════════════════════════
const W = $("#world");
function eyesAt(g, x, dy) {
  for (const y of [-dy, dy]) { el("circle", { cx: x, cy: y, r: 6, fill: "#fff" }, g); el("circle", { cx: x + 2, cy: y, r: 3, fill: "#0b0f19" }, g); }
}
const SETUP = {
  car() {
    el("rect", { x: 40, y: 20, width: 820, height: 480, rx: 18, fill: "#1b2438", stroke: "#2c3a58" }, W);
    for (let x = 80; x < 860; x += 40) el("line", { x1: x, y1: 20, x2: x, y2: 500, stroke: "#22304a" }, W);
    for (let y = 60; y < 500; y += 40) el("line", { x1: 40, y1: y, x2: 860, y2: y, stroke: "#22304a" }, W);
    el("polyline", { id: "trail", fill: "none", stroke: "#6366f1", "stroke-opacity": .5, "stroke-width": 3 }, W);
    const g = el("g", { id: "bot", transform: "translate(450 300) rotate(-90)" }, W);
    el("rect", { x: -34, y: -26, width: 68, height: 52, rx: 10, fill: "#6366f1" }, g);
    el("rect", { x: -24, y: -34, width: 26, height: 9, rx: 3, fill: "#0b0f19" }, g);
    el("rect", { x: -24, y: 25, width: 26, height: 9, rx: 3, fill: "#0b0f19" }, g);
    eyesAt(g, 22, 10);
  },
  lf() {
    el("rect", { x: 40, y: 20, width: 820, height: 480, rx: 18, fill: "#eef1e6" }, W);
    el("polygon", { points: S.track.map((p) => p.join(",")).join(" "), fill: "none", stroke: "#141a26",
      "stroke-width": 16, "stroke-linejoin": "round" }, W);
    el("polyline", { id: "trail", fill: "none", stroke: "#6366f1", "stroke-opacity": .55, "stroke-width": 3 }, W);
    const g = el("g", { id: "bot", transform: "translate(300 110)" }, W);
    el("rect", { x: -30, y: -24, width: 52, height: 48, rx: 10, fill: "#6366f1" }, g);
    el("rect", { x: -22, y: -31, width: 22, height: 8, rx: 3, fill: "#0b0f19" }, g);
    el("rect", { x: -22, y: 23, width: 22, height: 8, rx: 3, fill: "#0b0f19" }, g);
    el("rect", { x: 24, y: -32, width: 12, height: 64, rx: 3, fill: "#0b0f19" }, g);
    for (let i = 0; i < 5; i++) el("circle", { id: "eye" + i, cx: 30, cy: -26 + i * 13, r: 4.5, fill: "#3a4769" }, g);
    eyesAt(g, 6, 9);
  },
  bal() {
    el("rect", { x: 40, y: 430, width: 820, height: 70, fill: "#1b2438" }, W);
    el("line", { x1: 40, y1: 430, x2: 860, y2: 430, stroke: "#3a4769", "stroke-width": 3 }, W);
    for (let x = 60; x < 860; x += 40) el("line", { x1: x, y1: 432, x2: x - 14, y2: 450, stroke: "#2c3a58", "stroke-width": 2 }, W);
    const g = el("g", { id: "bot", transform: "translate(450 392)" }, W);
    const body = el("g", { id: "body", transform: "rotate(1.7)" }, g);
    el("rect", { x: -26, y: -190, width: 52, height: 190, rx: 10, fill: "#6366f1" }, body);
    el("rect", { x: -18, y: -120, width: 36, height: 50, rx: 4, fill: "#0b5394" }, body);
    el("rect", { x: -14, y: -60, width: 28, height: 18, rx: 3, fill: "#1565c0" }, body);
    el("rect", { x: -20, y: -36, width: 40, height: 26, rx: 4, fill: "#43a047" }, body);
    el("circle", { cx: -9, cy: -160, r: 8, fill: "#fff" }, body); el("circle", { cx: 9, cy: -160, r: 8, fill: "#fff" }, body);
    el("circle", { cx: -7, cy: -160, r: 4, fill: "#0b0f19" }, body); el("circle", { cx: 11, cy: -160, r: 4, fill: "#0b0f19" }, body);
    el("path", { d: "M -10 -142 Q 0 -134 10 -142", stroke: "#fff", "stroke-width": 3, fill: "none", id: "mouth" }, body);
    const wh = el("g", { id: "wheel" }, g);
    el("circle", { cx: 0, cy: 0, r: 38, fill: "#0b0f19", stroke: "#3a4769", "stroke-width": 4 }, wh);
    el("line", { x1: -30, y1: 0, x2: 30, y2: 0, stroke: "#556", "stroke-width": 4 }, wh);
    el("line", { x1: 0, y1: -30, x2: 0, y2: 30, stroke: "#556", "stroke-width": 4 }, wh);
  },
};
function setupWorld() {
  W.innerHTML = ""; S.trail = []; S.trailN = 0; S.frame = null;
  SETUP[S.p]();
  strip([battery(bench().battery_v)]);
  window.Robot3D?.setProject(S.p, S.track);
}
function drawFrame(f) {
  if (f.p !== S.p) return;
  S.frame = f;
  window.Robot3D?.frame(f);
  if (f.toast) toast(f.toast);
  if (f.p === "bal") {
    $("#bot").setAttribute("transform", `translate(${450 + f.bx * 110} 392)`);
    $("#body").setAttribute("transform", `rotate(${f.th})`);
    $("#wheel").setAttribute("transform", `rotate(${f.spin * 57.3})`);
    $("#mouth").setAttribute("d", f.fallen ? "M -10 -136 Q 0 -146 10 -136" : "M -10 -142 Q 0 -134 10 -142");
    strip([battery(f.vload), `<div class="meter">Tilt <b>${f.th.toFixed(1)}°</b></div>`,
      wheel("Wheel push", f.push / 255), `<div class="meter">Upright for <b>${f.fallen ? "fallen" : f.upright.toFixed(1) + " s"}</b></div>`,
      running(f.fn)]);
    return;
  }
  $("#bot").setAttribute("transform", `translate(${f.x} ${f.y}) rotate(${f.h * 57.3})`);
  if (f.trail_n < S.trailN) S.trail = [];                 // the robot was put back: start a new trail
  S.trailN = f.trail_n;
  const last = S.trail.at(-1);
  if (!last || Math.hypot(last[0] - f.x, last[1] - f.y) > 3) S.trail.push([f.x, f.y]);
  if (S.trail.length > 400) S.trail.shift();
  $("#trail").setAttribute("points", S.trail.map((p) => p.join(",")).join(" "));
  if (f.p === "lf") {
    f.reads.forEach((on, i) => $("#eye" + i).setAttribute("fill", on ? "#fde047" : "#3a4769"));
    const eyes = `<div class="meter">Sensor bar <div class="eyes">${f.reads.map((e) => `<span class="${e ? "on" : ""}"></span>`).join("")}</div></div>`;
    strip([battery(f.vload), eyes, `<div class="meter">Line position <b>${f.pos === null ? "none" : (f.pos > 0 ? "+" : "") + f.pos.toFixed(1)}</b></div>`,
      wheel("Left wheel", f.wl), wheel("Right wheel", f.wr)]);
  } else {
    strip([battery(f.vload), wheel("Left wheel", f.wl), wheel("Right wheel", f.wr), running(f.fn)]);
  }
}
function battery(v) {
  return `<div class="meter">🔋 <div class="bar"><i class="${v < 6 ? "low" : ""}" style="width:${clamp((v - 4.5) / 3.9, 0, 1) * 100}%"></i></div><b>${v.toFixed(1)} V</b></div>`;
}
function wheel(name, v) {
  v = clamp(v || 0, -1, 1);
  const w = Math.abs(v) * 50, left = v >= 0 ? 50 : 50 - w;
  return `<div class="meter">${name} <div class="bar center"><i class="${v < 0 ? "rev" : ""}" style="left:${left}%;width:${w}%"></i></div></div>`;
}
const running = (fn) => fn ? `<div class="meter">Running <b>${esc(fn)}()</b></div>` : "";
function strip(parts) { $("#strip").innerHTML = parts.join(""); }

// ═══ 4. WIRING VIEW: click a wire to unplug it; suspects pulse ═════════
const NANO_TOP = ["D12","D11","D10","D9","D8","D7","D6","D5","D4","D3","D2","GND","RST","RX0","TX1"];
const NANO_BOT = ["D13","3V3","REF","A0","A1","A2","A3","A4","A5","A6","A7","5V","RST","GND","VIN"];
function pinPlaces() {
  const p = {};
  NANO_TOP.forEach((n, i) => p["nano." + n + (n === "GND" || n === "RST" ? "1" : "")] = [92 + i * 25, 206, "up"]);
  NANO_BOT.forEach((n, i) => p["nano." + n + (n === "GND" || n === "RST" ? "2" : "")] = [92 + i * 25, 286, "down"]);
  Object.assign(p, {
    "drv.OUT1": [632, 190, "up"], "drv.OUT2": [664, 190, "up"], "drv.OUT3": [756, 190, "up"], "drv.OUT4": [788, 190, "up"],
    "drv.ENA": [624, 236, "left"], "drv.IN1": [624, 258, "left"], "drv.IN2": [624, 280, "left"],
    "drv.IN3": [624, 302, "left"], "drv.IN4": [624, 324, "left"], "drv.ENB": [624, 346, "left"],
    "drv.12V": [680, 374, "down"], "drv.GND": [710, 374, "down"], "drv.5V": [740, 374, "down"],
    "ml.M+": [338, 98, "down"], "ml.M-": [398, 98, "down"], "mr.M+": [668, 98, "down"], "mr.M-": [728, 98, "down"],
    "bat.+": [680, 432, "up"], "bat.-": [712, 432, "up"],
  });
  if (S.p === "lf") Object.assign(p, { "ir.VCC": [96, 414, "up"], "ir.GND": [122, 414, "up"], "ir.S1": [160, 414, "up"], "ir.S2": [190, 414, "up"],
    "ir.S3": [220, 414, "up"], "ir.S4": [250, 414, "up"], "ir.S5": [280, 414, "up"] });
  if (S.p === "bal") Object.assign(p, { "mpu.VCC": [96, 414, "up"], "mpu.GND": [122, 414, "up"], "mpu.SCL": [148, 414, "up"], "mpu.SDA": [174, 414, "up"] });
  return p;
}
function drawWiring() {
  const V = $("#wiring"), pp = pinPlaces(), b = bench(), sus = S.suspects;
  V.innerHTML = ""; V.setAttribute("class", "view" + (S.view === "wiring" ? "" : " hidden") + (sus ? " hwk" : ""));
  const part = (attrs, group) => el("rect", { ...attrs, class: "part" + (sus && sus.includes(group) ? " suspect" : "") }, V);
  for (const [k, x, wx] of [["ml", 300, 266], ["mr", 630, 800]]) {
    el("circle", { cx: wx, cy: 55, r: 30, fill: "#0b0f19", stroke: "#3a4769", "stroke-width": 3 }, V);
    part({ x, y: 25, width: 135, height: 58, rx: 10, fill: "#f59e0b" }, k);
    text(V, x + 67, 59, k === "ml" ? "LEFT MOTOR" : "RIGHT MOTOR", { class: "partlbl", fill: "#3b2300" });
  }
  el("rect", { x: 60, y: 190, width: 400, height: 112, rx: 10, fill: "#0b5394" }, V);
  el("rect", { x: 42, y: 228, width: 34, height: 36, rx: 4, fill: "#94a3b8" }, V);
  text(V, 300, 251, "ARDUINO NANO", { class: "partlbl" });
  el("rect", { x: 610, y: 172, width: 200, height: 214, rx: 10, fill: "#b91c1c" }, V);
  for (let i = 0; i < 7; i++) el("rect", { x: 670 + i * 12, y: 222, width: 7, height: 70, fill: "#0b0f19" }, V);
  text(V, 712, 320, "L298N", { class: "partlbl" }); text(V, 712, 336, "motor driver", { class: "pinlbl" });
  part({ x: 610, y: 420, width: 200, height: 76, rx: 10, fill: b.battery_v < 6.6 ? "#7f1d1d" : "#334155" }, "bat");
  text(V, 760, 462, `${b.battery_v.toFixed(1)} V`, { class: "partlbl" });
  if (S.p === "lf") {
    part({ x: 60, y: 400, width: 260, height: 82, rx: 10, fill: "#0b0f19" }, "irbar");
    for (let i = 0; i < 5; i++) el("circle", { cx: 160 + i * 30, cy: 458, r: 9, fill: "#1e3a5f", stroke: "#38bdf8" }, V);
    text(V, 270, 494, "5 × IR line sensor bar", { class: "pinlbl" });
  }
  if (S.p === "bal") {
    part({ x: 60, y: 400, width: 200, height: 82, rx: 10, fill: "#1565c0" }, "mpu");
    el("rect", { x: 130, y: 432, width: 36, height: 36, rx: 3, fill: "#0b0f19" }, V);
    text(V, 210, 470, "MPU-6050", { class: "partlbl" });
  }
  const dir = { up: [0, -1], down: [0, 1], left: [-1, 0], right: [1, 0] };
  for (const w of S.wires[S.p] || []) {
    const A = pp[w.a], B = pp[w.b]; if (!A || !B) continue;
    const off = b.unplugged.has(w.key), k = 30 + Math.hypot(B[0] - A[0], B[1] - A[1]) * 0.25, da = dir[A[2]], db = dir[B[2]];
    const end = off ? [B[0] + db[0] * 40 + 18, B[1] + db[1] * 40] : B;      // unplugged: the end hangs loose
    const d = `M${A[0]},${A[1]} C${A[0] + da[0] * k},${A[1] + da[1] * k} ${end[0] + db[0] * k * .6},${end[1] + db[1] * k * .6} ${end[0]},${end[1]}`;
    const hit = el("path", { d, class: "wire-hit", "data-key": w.key }, V);
    el("path", { d, stroke: w.color, class: "wire" + (off ? " off" : "") + (sus && sus.includes(w.group) ? " suspect" : "") }, V);
    const tt = el("title", {}, hit); tt.textContent = `${w.a} → ${w.b} (click to ${off ? "plug in" : "unplug"})`;
    hit.onclick = () => { off ? b.unplugged.delete(w.key) : b.unplugged.add(w.key); sendBench(); drawWiring(); };
  }
  for (const [id, [x, y, side]] of Object.entries(pp)) {
    el("circle", { cx: x, cy: y, r: 5.5, class: "pin" }, V);
    const raw = id.split(".")[1], name = /^(GND|RST)[12]$/.test(raw) ? raw.slice(0, -1) : raw;
    const off = { up: [0, 16], down: [0, -10], left: [10, 3], right: [-10, 3] }[side];
    const lbl = id.startsWith("ml.") || id.startsWith("mr.") ? [0, -8] : id.startsWith("drv.OUT") ? [0, 16] : off;
    text(V, x + lbl[0], y + lbl[1], name, { class: "pinlbl", "text-anchor": side === "left" ? "start" : "middle",
      fill: id.startsWith("ml") || id.startsWith("mr") ? "#3b2300" : "#fff" });
  }
}
function sendBench() {
  const b = bench();
  api("/api/bench", { unplugged: [...b.unplugged], battery_v: b.battery_v }).catch((e) => toast(e.message));
}
function syncBattery() { $("#bat").value = bench().battery_v; $("#bat-v").textContent = bench().battery_v.toFixed(1) + " V"; }
$("#bat").oninput = () => { bench().battery_v = +$("#bat").value; syncBattery(); drawWiring(); clearTimeout(sendBench.t); sendBench.t = setTimeout(sendBench, 150); };
$("#wires-reset").onclick = () => { bench().unplugged.clear(); bench().battery_v = 7.6; syncBattery(); sendBench(); drawWiring(); };

// ═══ 5. THE ROBOT TALKING ══════════════════════════════════════════════
const FACES = { code: "🤔", hw: "😵", ok: "🎉" };
const TAGS = { code: "Problem in your code", hw: "Problem in the hardware", ok: "Fixed" };
function heard(m) {                                   // a "say" event from the server
  const p = m.project || S.p;
  if (m.kind === "ok" && m.fixed_id) delete S.active[p][m.fixed_id];
  else if (m.id) S.active[p][m.id] = { line: m.line, kind: m.kind };
  const entry = { ...m, time: m.took_s !== undefined ? "fixed in " + mmss(m.took_s) : "" };
  S.chat[p].push(entry);
  if (p !== S.p) return;
  window.Robot3D?.say(m);
  $("#face").textContent = FACES[m.kind];
  $("#says").className = "says " + m.kind;
  $("#says-tag").textContent = TAGS[m.kind];
  $("#says-text").innerHTML = esc(m.text);
  const acts = $("#says-acts"); acts.innerHTML = "";
  if (m.suspects?.length || m.line) acts.appendChild(button("🔍 Show me", () => showMe(m.suspects, m.line)));
  $("#bubble").classList.remove("gone");
  renderChat(); renderGutter();
}
function renderChat() {
  const chat = $("#chat"); chat.innerHTML = "";
  const list = S.chat[S.p];
  if (!list.length) {
    chat.innerHTML = `<div class="empty">${S.running ? "I'm watching what I do. I'll only speak up if something doesn't match a GOAL."
      : "Press <b>▶ Run</b>. I'll watch what I do and only speak up if something doesn't match a GOAL."}</div>`;
    return;
  }
  for (const m of list) {
    const d = document.createElement("div"); d.className = "msg " + m.kind;
    d.innerHTML = `<div class="av">${FACES[m.kind]}</div><div class="body"><div class="meta">${TAGS[m.kind]}${m.time ? " · " + m.time : ""}</div>${esc(m.text)}
      <div class="acts"></div>${m.answer ? `<div class="answer">${m.answer}</div>` : ""}</div>`;
    const a = d.querySelector(".acts");
    if (m.suspects?.length || m.line) a.appendChild(button("🔍 Show me", () => showMe(m.suspects, m.line)));
    if (m.has_answer && !m.answer) a.appendChild(button("Show the answer", async () => {
      m.answer = (await api(`/api/answer/${m.mistake_id}`, {})).answer; renderChat();
    }));
    chat.appendChild(d);
  }
  chat.scrollTop = chat.scrollHeight;
}
function showMe(suspects, line) {
  if (line) {                                         // code: jump to the function
    const code = $("#code"), lines = code.value.split("\n");
    const start = lines.slice(0, line - 1).join("\n").length + (line > 1 ? 1 : 0);
    code.focus(); code.setSelectionRange(start, start + lines[line - 1].length);
    code.scrollTop = Math.max(0, (line - 4) * 19.4);
  }
  if (suspects?.length && S.view === "3d") {          // in 3D: the parts to check glow
    window.Robot3D?.suspects(suspects);
  } else if (suspects?.length) {                      // hardware: pulse the wires to check
    setView("wiring");
    S.suspects = suspects; drawWiring();
    clearTimeout(showMe.t); showMe.t = setTimeout(() => { S.suspects = null; drawWiring(); }, 6000);
  }
}
$("#says-x").onclick = () => $("#bubble").classList.add("gone");

// ═══ 6. CODE EDITOR ════════════════════════════════════════════════════
function renderGutter() {
  const lines = $("#code").value.split("\n");
  const bad = new Set(S.stale ? [] : Object.values(S.active[S.p]).filter((f) => f.line && f.kind === "code").map((f) => f.line));
  $("#gutter").innerHTML = lines.map((l, i) => bad.has(i + 1) ? `<span class="bad">${i + 1}</span>`
    : /___/.test(l.replace(/\/\/.*$/, "")) ? `<span class="blank">${i + 1}</span>` : i + 1).join("\n");
  $("#gutter").scrollTop = $("#code").scrollTop;
}
function readGoals() {                                // the same GOAL comments the robot reads
  const lines = $("#code").value.split("\n"), goals = [];
  lines.forEach((l, i) => {
    const m = l.match(/^\s*(?:void|float|int|bool|long|double)\s+(\w+)\s*\(/);
    if (!m) return;
    for (let j = i - 1; j >= 0 && lines[j].trim().startsWith("//"); j--) {
      const g = lines[j].match(/GOAL:\s*(.*)/); if (g) { goals.push([m[1], g[1]]); break; }
    }
  });
  $("#goals-sum").textContent = `GOALs I read (${goals.length})`;
  $("#goals-list").innerHTML = goals.map(([f, g]) => `<li><code>${esc(f)}()</code> — ${esc(g)}</li>`).join("") || "<li>No GOAL comments yet.</li>";
}
$("#code").oninput = () => {
  if (S.running && $("#code").value !== S.ranCode && !S.stale) { S.stale = true; setStatus(); }
  renderGutter(); readGoals(); renderChallenge();
  clearTimeout(saveCode.t); saveCode.t = setTimeout(saveCode, 400);
};
function saveCode() { if (S.session?.session_id) api("/api/code", { code: $("#code").value }).catch(() => {}); }
$("#code").onscroll = () => { $("#gutter").scrollTop = $("#code").scrollTop; };
$("#code").onkeydown = (e) => {                       // Tab inserts two spaces
  if (e.key !== "Tab") return;
  e.preventDefault(); const c = e.target, s = c.selectionStart;
  c.setRangeText("  ", s, c.selectionEnd, "end"); c.oninput();
};
$("#code-reset").onclick = async () => {
  if (!confirm(S.challenge ? "Put the challenge's blanks back?" : "Put the starter code back?")) return;
  setCode((await api("/api/code/reset", {})).code); $("#code").oninput();
};
function setCode(code) { $("#code").value = code; renderGutter(); readGoals(); renderChallenge(); }
document.querySelectorAll(".pane-h .tabs button").forEach((b) => b.onclick = () => {
  document.querySelectorAll(".pane-h .tabs button").forEach((x) => x.classList.toggle("on", x === b));
  $("#editor-wrap").classList.toggle("hidden", b.dataset.t !== "code"); $("#serial").classList.toggle("hidden", b.dataset.t !== "serial");
});
function serial(lines) {
  const s = $("#serial"); s.textContent += lines.join("\n") + "\n";
  if (s.textContent.length > 8000) s.textContent = s.textContent.slice(-6000);
  s.scrollTop = s.scrollHeight;
}

// ═══ 7. RUN, PROJECTS, VIEWS ═══════════════════════════════════════════
function setStatus(err) {
  const s = $("#status");
  if (err) { s.className = "status err"; s.textContent = err; return; }
  s.className = "status" + (S.running ? (S.stale ? " stale" : " run") : "");
  s.textContent = !S.running ? "Stopped" : S.stale ? "You changed the code — press Run to upload it" : "● Running your code";
  $("#run").textContent = S.running && !S.stale ? "■ Stop" : "▶ Run";
  $("#run").classList.toggle("stop", S.running && !S.stale);
}
async function run() {
  const code = $("#code").value;
  $("#status").className = "status"; $("#status").textContent = "Compiling…";
  serial(["", "Compiling main.cpp …"]);
  const r = await api("/api/run", { code });
  if (!r.ok) {
    serial([r.log || r.error]);
    S.running = false; setStatus();
    if (r.error.startsWith("Replace")) { $("#status").className = "status stale"; $("#status").textContent = r.error; }
    else setStatus("Upload failed: " + r.error);
    return;
  }
  serial(["Uploading … ok"]);
  S.ranCode = code; setupWorld(); applySession(r.session); renderChat(); renderGutter();
}
async function stop() { applySession((await api("/api/stop", {})).session); renderChat(); }
$("#run").onclick = () => (S.running && !S.stale ? stop() : run()).catch((e) => setStatus(e.message));

async function selectProject(p) {
  const r = await api(`/api/project/${p}`, {});
  applySession(r.session); setCode(r.code); syncBattery();
  setupWorld(); setView(S.view === "3d" ? "3d" : "world"); S.suspects = null;
  $("#bubble").classList.add("gone"); renderChat();
}
document.querySelectorAll("#projects button").forEach((b) => b.onclick = () => selectProject(b.dataset.p).catch((e) => toast(e.message)));

function setView(v) {
  S.view = v;
  document.querySelectorAll(".stage-views button").forEach((b) => b.classList.toggle("on", b.dataset.v === v));
  $("#world").classList.toggle("hidden", v !== "world");
  $("#benchbar").classList.toggle("hidden", v !== "wiring");
  $("#view3d").classList.toggle("hidden", v !== "3d");
  window.Robot3D?.show(v === "3d");
  drawWiring();
}
document.querySelectorAll(".stage-views button").forEach((b) => b.onclick = () => setView(b.dataset.v));
function toggle(id, cb) { $(id).onclick = () => { const on = !$(id).classList.contains("on"); $(id).classList.toggle("on", on); cb(on); }; }
toggle("#sw-zoom", (on) => { document.body.classList.toggle("present", on); document.documentElement.style.setProperty("--zoom", on ? 1.25 : 1); });

// ═══ 8. REVISION CHALLENGE ═════════════════════════════════════════════
function renderChallenge() {
  const box = $("#chal"), ch = S.challenge;
  box.classList.toggle("hidden", !ch);
  if (!ch) return;
  const spec = ch.spec, left = ($("#code").value.replace(/\/\/.*$/gm, "").match(/___/g) || []).length;
  const wiring = S.progress.wiring || {}, passed = ch.status === "passed";
  box.innerHTML = `<h4>🧩 Revision challenge — ${esc(spec.title)}</h4>
    <div class="goal">${left ? `Replace every <code>___</code> with your code: <b>${left} left</b> in main.cpp.` : "All blanks filled — press ▶ Run."}
      Goal: ${esc(spec.goal)}</div>
    ${spec.wiring.length ? `<div style="margin-top:6px">Wiring — fill in the blanks:</div><ul id="wq"></ul>` : ""}
    <div class="prog ${passed ? "ok" : ""}">${passed ? "✅ Challenge passed!" : esc(S.progress.detail || "Not run yet.")}</div>`;
  for (const q of spec.wiring) {
    const li = document.createElement("li"), [pre, post] = q.q.split("___");
    li.innerHTML = `<span class="mark">${wiring[q.id] === true ? "✅" : wiring[q.id] === false ? "❌" : "▫️"}</span>
      <span>${esc(pre)}<input data-q="${q.id}" placeholder="___" value="${esc(S.typed[q.id] || "")}">${esc(post || "")}</span>`;
    const inp = li.querySelector("input");
    inp.onchange = async () => {
      S.typed[q.id] = inp.value;
      const r = await api("/api/challenge/wiring", { id: q.id, answer: inp.value });
      (S.progress.wiring ||= {})[q.id] = r.ok; renderChallenge();
    };
    box.querySelector("#wq").appendChild(li);
  }
}

// ═══ 9. START AND END OF A SESSION ═════════════════════════════════════
function overlay(html) { $("#ov-card").innerHTML = html; $("#ov").classList.remove("hidden"); }
const closeOverlay = () => $("#ov").classList.add("hidden");

function startScreen(pending) {
  overlay(`<div class="start"><h2>Start a session</h2><div class="sub">Your robot watches what your code really does and tells you when something doesn't match a GOAL.</div>
    <label>Your name</label><input id="st-name" autocomplete="name">
    <label>Email (optional)</label><input id="st-email" type="email">
    <div class="hint">Your revision challenge is emailed here before your next session.</div>
    <label>Next session (optional)</label><input id="st-next" type="datetime-local">
    <div class="row"><button class="primary" id="st-go">Start</button></div></div>`);
  $("#st-name").focus();
  $("#st-go").onclick = async () => {
    const name = $("#st-name").value.trim(); if (!name) return $("#st-name").focus();
    const next = $("#st-next").value ? new Date($("#st-next").value).getTime() / 1000 : null;
    const r = await api("/api/session", { name, email: $("#st-email").value, next_session_at: next });
    begin(r);
    if (r.pending_challenge) offerChallenge(r.pending_challenge);
  };
  $("#st-name").onkeydown = (e) => { if (e.key === "Enter") $("#st-go").click(); };
}
function begin(r) {
  closeOverlay(); S.t0 = Date.now();
  S.chat = { car: [], lf: [], bal: [] }; S.active = { car: {}, lf: {}, bal: {} };
  applySession(r.session); setCode(r.code); syncBattery(); setupWorld(); setView("world"); renderChat();
  $("#bubble").classList.add("gone");
}
function blanksPreview(spec) {
  return esc(spec.sketch).replace(/___/g, "<b>___</b>");
}
function scrollToBlank() {                          // show the first blank, not the header
  const pre = $("pre.chal-code"), b = pre?.querySelectorAll("b")[1];
  if (b) pre.scrollTop = b.offsetTop - pre.offsetTop - 60;
}
function offerChallenge(ch) {
  const spec = ch.spec;
  overlay(`<h2>🧩 Your revision challenge is waiting</h2>
    <div class="sub">${esc(spec.title)} — built from your own mistakes. ${esc(spec.intro)}</div>
    <pre class="chal-code">${blanksPreview(spec)}</pre>
    <div class="row"><button id="ch-later">Later</button><button class="primary" id="ch-go">Start challenge</button></div>`);
  $("#ch-later").onclick = closeOverlay;
  scrollToBlank();
  $("#ch-go").onclick = async () => begin(await api(`/api/challenge/${ch.id}/start`, {}));
}
$("#end").onclick = async () => {
  if (!S.session?.session_id) return startScreen();
  overlay(`<h2>Ending the session…</h2><div class="sub">Building your report and revision challenge.</div>`);
  const r = await api("/api/session/end", {});
  S.running = false; setStatus();
  const rows = r.mistakes;
  overlay(`<h2>Session report</h2><div class="sub">${esc(S.session.student.name)} · session ${S.session.session_no} · ${$("#clock")?.textContent || ""} long</div>` +
    (rows.length ? `<table><tr><th>Type</th><th>What happened</th><th>Project</th><th>Time to fix</th></tr>
      ${rows.map((m) => `<tr><td><span class="pill ${m.kind}">${m.kind === "code" ? "CODE" : "HARDWARE"}</span></td><td>${esc(m.evidence)}</td>
      <td>${esc(S.projects[m.channel] || m.channel)}</td><td>${m.fixed_at ? mmss(m.time_to_fix_s) : "not fixed"}</td></tr>`).join("")}</table>`
    : `<p>No mistakes this session — nothing new to revise.</p>`) +
    (r.challenge ? `<h3>🧩 Next time: ${esc(r.challenge.spec.title)}</h3><p class="small">${esc(r.challenge.spec.intro)}</p>
      <pre class="chal-code">${blanksPreview(r.challenge.spec)}</pre>` : "") +
    `<p class="small">${esc(r.summary)}</p><p class="small">Email: ${esc(r.email_status)} · <a href="/api/report/${r.report_id}" target="_blank">open the full report</a></p>
    <div class="row">${r.challenge ? `<button id="ov-ch">Do the challenge now</button>` : ""}<button class="primary" id="ov-new">New session</button></div>`);
  $("#ov-new").onclick = () => startScreen();
  scrollToBlank();
  if (r.challenge) $("#ov-ch").onclick = async () => begin(await api(`/api/challenge/${r.challenge.id}/start`, {}));
};

// ═══ 10. LIVE EVENTS FROM THE SERVER ═══════════════════════════════════
function connect() {
  const es = new EventSource("/api/events");
  es.onmessage = (e) => {
    const m = JSON.parse(e.data);
    if (m.type === "frame") drawFrame(m);
    else if (m.type === "say") heard(m);
    else if (m.type === "serial") serial(m.lines);
    else if (m.type === "status" || m.type === "session") { applySession(m); renderChat(); }
    else if (m.type === "challenge") {
      if (S.challenge) S.challenge.status = m.status;
      S.progress = { ...S.progress, ...m.progress }; renderChallenge();
    }
  };
}
function clockText() {
  const s = Math.floor((Date.now() - S.t0) / 1000);
  return `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`;
}
setInterval(() => { const c = $("#clock"); if (c) c.textContent = clockText(); }, 1000);

(async function init() {
  const st = await api("/api/state");
  S.wires = st.wires; S.track = st.track; S.projects = st.projects;
  connect();
  if (st.session.session_id) begin({ session: st.session, code: st.code });
  else { applySession(st.session); setupWorld(); renderChat(); startScreen(); }
})();
