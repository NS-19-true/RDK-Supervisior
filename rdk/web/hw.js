// ═══ RDK HARDWARE SUPERVISOR (browser side) ════════════════════════════
// What it does: shows the real ESP32 kit live (3D or wiring), the code the
// student says is on the board, and what the robot says about it. All
// judging happens on the server (rdk/hw/irservo.py).
// Sections:  1 helpers · 2 state · 3 the strip · 4 wiring view
//            5 the robot talking · 6 code editor · 7 calibration
//            8 start and end of a session · 9 live events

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
  clearTimeout(toast.t); toast.t = setTimeout(() => t.classList.add("hidden"), 3500);
}
const mmss = (s) => `${Math.floor(s / 60)}:${String(Math.round(s % 60)).padStart(2, "0")}`;
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
function button(label, fn, cls = "") { const b = document.createElement("button"); b.textContent = label; b.onclick = fn; b.className = cls; return b; }
async function api(path, body) {
  const r = await fetch(path, { method: body === undefined ? "GET" : "POST",
    headers: { "Content-Type": "application/json" }, body: body === undefined ? undefined : JSON.stringify(body) });
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(data.detail || r.statusText);
  return data;
}
function overlay(html) { $("#ov-card").innerHTML = html; $("#ov").classList.remove("hidden"); }
const closeOverlay = () => $("#ov").classList.add("hidden");

// ═══ 2. STATE ══════════════════════════════════════════════════════════
// robot3d.js reads S.p, S.track and S.view when it loads
const S = { p: "irservo", track: [], view: "3d", session: null, frame: null, chat: [], active: {}, suspects: null, suspectKind: "hw", uploaded: false };
const IR_GPIO = [25, 33, 32, 35, 34], SERVO_PIN = 19, TESTED = [25, 32, 33];
const SIDE_NAME = { left: "left", middle: "middle", right: "right" };

// ═══ 3. THE STRIP, STATUS AND BANNER: from each live frame ══════════════
function drawFrame(f) {
  S.frame = f;
  window.Robot3D?.frame(f);
  link(f.link);
  const L = f.link || {};
  const st = $("#status");
  if (f.board_running) { st.textContent = "● Board running"; st.className = "status run"; }
  else if (L.connected) { st.textContent = "Connected — waiting for the board"; st.className = "status stale"; }
  else { st.textContent = "No board"; st.className = "status err"; }
  // the five sensors: white square = sees the line
  const cal = f.calib || {};
  const eyes = [0, 1, 2, 3, 4].map((i) => {
    const r = f.reads ? f.reads[i] : undefined;
    const cls = r === true ? "on" : r === null ? "dead" : r === undefined ? "unk" : "";
    const tip = `Sensor ${i + 1} · GPIO ${IR_GPIO[i]} · reads ${f.raw ? (f.raw[i] === "1" ? "HIGH" : "LOW") : "?"}`;
    return `<span class="${cls}" title="${tip}"></span>`;
  }).join("");
  const lit = f.reads ? f.reads.map((v, i) => (v ? i + 1 : 0)).filter(Boolean) : [];
  const where = !f.reads ? "calibrate first" : !lit.length ? "no line" : lit.length === 5 ? "all white" : `sensor ${lit.join(" + ")}`;
  const ang = f.angle === null || f.angle === undefined ? "—" : f.angle + "°";
  const want = f.want !== null && f.want !== undefined ? ` <span style="color:${Math.abs(f.want - (f.angle ?? -999)) <= 10 ? "#86efac" : "#93c5fd"}">GOAL says ${f.want}°</span>` : "";
  const v = f.verdicts || {};
  const sides = ["left", "middle", "right"].map((s) => `<span class="${v[s] ? (v[s].ok ? "ok" : "bad") : ""}" title="${v[s] ? `went to ${v[s].angle}°` : "not seen yet since the last upload"}">${s} ${v[s] ? (v[s].ok ? "✓" : "✗") : "·"}</span>`).join("");
  $("#strip").innerHTML = [
    `<div class="meter">IR bar <div class="eyes">${eyes}</div><b>${f.raw || "-----"}</b></div>`,
    `<div class="meter">Line <b>${esc(where)}</b></div>`,
    `<div class="meter">Servo <b>${ang}</b>${want}</div>`,
    f.fn ? `<div class="meter">Running <b>${esc(f.fn)}()</b></div>` : "",
    `<div class="meter">Checked <div class="sides">${sides}</div></div>`,
  ].join("");
  // the one thing to do next, if there is one
  let b = "";
  if (!S.session) b = "";
  else if (!L.connected) b = `🔌 ${esc(L.note || "Plug the ESP32 into the laptop.")}`;
  else if (!f.board_running) b = "The board is connected but quiet. Does setup() call <code>rdk.begin()</code>? Press the EN button on the ESP32 to restart it.";
  else if (!f.calibrated) b = "🎯 Not calibrated yet: press <b>Calibrate</b> so I learn what white and black look like to your sensors.";
  else if (!S.uploaded) b = "Paste the code you flashed into the editor and press <b>✅ I've uploaded this code</b>.";
  else if (Object.values(f.wire || {}).some((x) => !x)) b = "I can't check the servo while a sensor wire floats: its reading keeps jumping. Fix the wire first.";
  else if (f.board_differs) b = "The pins the board reads don't match the code in the editor. Did you upload this version?";
  $("#banner").innerHTML = b; $("#banner").classList.toggle("hidden", !b);
  if (S.view === "wiring") drawWiring();
}
function link(L) {
  if (!L) return;
  const c = $("#link");
  c.className = "chip " + (L.connected ? "ok" : "bad");
  c.innerHTML = L.connected ? `🔌 ESP32 on <b>${esc(L.port)}</b>${L.fake ? " (pretend)" : ""}` : `⚠️ ${esc(L.note)}`;
  c.title = L.note || "";
}

// ═══ 4. WIRING VIEW: the real wires, what was tested, what the code uses ═
const LEFT = ["3V3", "EN", "VP", "VN", "34", "35", "32", "33", "25", "26", "27", "14", "12", "GND", "13", "D2", "D3", "CMD", "5V"];
const RIGHT = ["GND", "23", "22", "TX", "RX", "21", "GND", "19", "18", "5", "17", "16", "4", "0", "2", "15", "D1", "D0", "CLK"];
const PY = (i) => 52 + i * 22;
const LX = 386, RX = 514;
function pinAt(name, side) {                       // a pin by label; GPIOs are unique
  const iL = LEFT.indexOf(name), iR = RIGHT.indexOf(name);
  if (side === "R" || (iL < 0 && iR >= 0)) return [RX, PY(side === "R" && name === "GND" ? 6 : iR)];
  return [LX, PY(name === "GND" ? 13 : iL)];
}
function curve(a, b, out = 70) {
  const da = a[0] < b[0] ? 1 : -1;
  return `M${a[0]},${a[1]} C${a[0] + da * out},${a[1]} ${b[0] - da * out},${b[1]} ${b[0]},${b[1]}`;
}
function drawWiring() {
  const V = $("#wiring"), f = S.frame || {}, wire = f.wire || {}, pins = f.pins || {};
  const sus = S.suspects || [];
  V.innerHTML = ""; V.setAttribute("class", "view" + (S.view === "wiring" ? "" : " hidden") + (S.suspectKind === "hw" ? " hwk" : ""));
  V.style.setProperty("--pc", S.suspectKind === "hw" ? "var(--hw)" : "var(--code)");
  // the ESP32 DevKitC
  el("rect", { x: 368, y: 26, width: 164, height: 452, rx: 10, fill: "#111827", stroke: "#334155" }, V);
  text(V, 450, 44, "ESP32", { class: "partlbl" });
  el("rect", { x: 430, y: 462, width: 40, height: 22, rx: 3, fill: "#9ca3af" }, V);
  text(V, 450, 500, "USB → laptop", { class: "pinlbl", fill: "#9aa7c2" });
  text(V, 450, 270, "DevKitC", { class: "partlbl", fill: "#64748b", transform: "rotate(-90 450 270)" });
  // the IR bar
  const irPart = el("rect", { x: 40, y: 110, width: 150, height: 250, rx: 10, fill: "#0b0f19", stroke: "#334155",
    class: "part" + (sus.some((s) => /^ir/.test(s)) ? " suspect" : "") }, V);
  text(V, 115, 132, "5 × IR SENSOR BAR", { class: "partlbl" });
  const irPins = { VCC: 160, GND: 186, OUT1: 214, OUT2: 240, OUT3: 266, OUT4: 292, OUT5: 318 };
  for (let i = 0; i < 5; i++) {
    const r = f.reads ? f.reads[i] : undefined;
    el("circle", { cx: 70, cy: irPins["OUT" + (i + 1)], r: 9, fill: r ? "#f8fafc" : r === null ? "#b45309" : "#1e293b", stroke: "#38bdf8" }, V);
    text(V, 92, irPins["OUT" + (i + 1)] + 4, "S" + (i + 1), { class: "pinlbl", fill: "#9aa7c2" });
  }
  // the servo
  el("rect", { x: 700, y: 196, width: 160, height: 92, rx: 10, fill: "#1d4ed8", class: "part" + (sus.includes("servo") ? " suspect" : "") }, V);
  el("circle", { cx: 820, cy: 242, r: 16, fill: "#e5e7eb" }, V);
  const a = f.angle ?? 90, rad = ((180 - a) * Math.PI) / 180;
  el("line", { x1: 820, y1: 242, x2: 820 + Math.cos(rad) * 30, y2: 242 - Math.sin(rad) * 30, stroke: "#f8fafc", "stroke-width": 7, "stroke-linecap": "round" }, V);
  text(V, 760, 230, "SERVO", { class: "partlbl" }); text(V, 760, 248, f.angle === null || f.angle === undefined ? "—" : f.angle + "°", { class: "partlbl" });
  const sv = { SIG: 214, "5V": 242, GND: 270 };
  // the wires: [from, to, colour, group, tested gpio]
  const W = [
    [[190, irPins.VCC], pinAt("3V3"), "#ef4444", "irpwr", null],
    [[190, irPins.GND], pinAt("GND", "L"), "#64748b", "irpwr", null],
    ...IR_GPIO.map((g, i) => [[190, irPins["OUT" + (i + 1)]], pinAt(String(g)), "#a78bfa", "ir" + (i + 1), g]),
  ];
  for (const [A, B, col, grp, g] of W) {
    let cls = "wire untested", stroke = col;
    if (g !== null && TESTED.includes(g) && wire[g] !== undefined) {
      cls = "wire " + (wire[g] ? "good" : "float"); stroke = wire[g] ? "#22c55e" : "#f59e0b";
    }
    if (sus.includes(grp)) cls += " suspect";
    const p = el("path", { d: curve(A, B), stroke, class: cls }, V);
    const t = el("title", {}, p); t.textContent = g !== null ? `OUT${IR_GPIO.indexOf(g) + 1} → GPIO ${g}` + (TESTED.includes(g) ? (wire[g] === undefined ? "" : wire[g] ? " · tested: connected" : " · tested: FLOATING") : " · can't be tested (no pull resistors on 34/35)") : grp;
    el("circle", { cx: A[0], cy: A[1], r: 4.5, class: "pin" }, V);
  }
  for (const [k, y] of Object.entries(irPins)) text(V, 182, y + 3, k, { class: "pinlbl", "text-anchor": "end" });
  // servo wires: signal → 19, GND → the GND beside 19, 5V → bottom-left 5V (round the board)
  const sCls = "wire untested" + (sus.includes("servo") ? " suspect" : "");
  el("path", { d: curve([700, sv.SIG], pinAt("19"), 80), stroke: "#fb923c", class: sCls }, V);
  el("path", { d: curve([700, sv.GND], pinAt("GND", "R"), 80), stroke: "#a16207", class: sCls }, V);
  const v5 = pinAt("5V");
  el("path", { d: `M700,${sv["5V"]} C640,${sv["5V"]} 650,505 560,505 L 350,505 C 330,505 330,${v5[1]} ${v5[0]},${v5[1]}`, stroke: "#ef4444", class: sCls }, V);
  for (const [k, y] of Object.entries(sv)) { el("circle", { cx: 700, cy: y, r: 4.5, class: "pin" }, V); text(V, 708, y + 3, k, { class: "pinlbl", "text-anchor": "start" }); }
  // the ESP32's pins and labels
  LEFT.forEach((n, i) => { el("circle", { cx: LX, cy: PY(i), r: 5, class: "pin" + (n === "GND" ? " gnd" : "") }, V); text(V, LX + 10, PY(i) + 3, n, { class: "pinlbl", "text-anchor": "start" }); });
  RIGHT.forEach((n, i) => { el("circle", { cx: RX, cy: PY(i), r: 5, class: "pin" + (n === "GND" ? " gnd" : "") }, V); text(V, RX - 10, PY(i) + 3, n, { class: "pinlbl", "text-anchor": "end" }); });
  // what the code really uses (the board reports it): blue
  const read = pins.read || [];
  for (const g of read) {
    const [x, y] = pinAt(String(g));
    if (LEFT.indexOf(String(g)) < 0 && RIGHT.indexOf(String(g)) < 0) continue;
    el("circle", { cx: x, cy: y, r: 9, class: "pinring" }, V);
    if (!IR_GPIO.includes(g)) {                     // read, but nothing is wired there
      const dx = x === LX ? -1 : 1;
      el("path", { d: `M${x},${y} l${dx * 46},0`, class: "codestub" }, V);
      text(V, x + dx * 52, y + 3, `code reads ${g}: no wire`, { class: "codelbl", "text-anchor": dx < 0 ? "end" : "start" });
    }
  }
  if (read.length) for (const g of IR_GPIO) if (!read.includes(g)) {
    const [x, y] = pinAt(String(g));
    el("path", { d: `M${x - 7},${y - 7} L${x + 7},${y + 7} M${x + 7},${y - 7} L${x - 7},${y + 7}`, class: "pinx" }, V);
    text(V, x + 48, y + 3, "not read", { class: "codelbl", "text-anchor": "start" });
  }
  if (pins.servo !== undefined) {
    if (pins.servo >= 0 && pins.servo !== SERVO_PIN && (LEFT.includes(String(pins.servo)) || RIGHT.includes(String(pins.servo)))) {
      const [x, y] = pinAt(String(pins.servo));
      el("circle", { cx: x, cy: y, r: 9, class: "pinring" }, V);
      el("path", { d: `M${x},${y} l${x === LX ? -46 : 46},0`, class: "codestub" }, V);
      text(V, x + (x === LX ? -52 : 52), y + 3, `servo in code: ${pins.servo}`, { class: "codelbl", "text-anchor": x === LX ? "end" : "start" });
    } else if (pins.servo === SERVO_PIN) el("circle", { cx: RX, cy: PY(7), r: 9, class: "pinring" }, V);
    if (pins.servo < 0) text(V, 780, 310, "servo not attached in code", { class: "codelbl" });
  }
  // legend
  const lg = el("g", { transform: "translate(44 398)" }, V);
  [["#22c55e", "", "tested: connected"], ["#f59e0b", "8 6", "tested: floating (loose)"], ["#a78bfa", "", "not testable: 34, 35, power, servo"]]
    .forEach(([c, d, t], i) => { el("line", { x1: 0, y1: i * 18, x2: 26, y2: i * 18, stroke: c, "stroke-width": 4, "stroke-dasharray": d, opacity: d || i < 2 ? 1 : .6 }, lg); text(lg, 34, i * 18 + 4, t, { class: "wlegend", "text-anchor": "start" }); });
  el("circle", { cx: 13, cy: 54, r: 7, class: "pinring" }, lg); text(lg, 34, 58, "pins your code uses (the board says so)", { class: "wlegend", "text-anchor": "start" });
}

// ═══ 5. THE ROBOT TALKING ══════════════════════════════════════════════
const FACES = { code: "🤔", hw: "😵", ok: "🎉" };
const TAGS = { code: "Problem in your code", hw: "Problem in the hardware", ok: "Fixed" };
function heard(m, quiet = false) {
  if (m.kind === "ok" && m.fixed_id) delete S.active[m.fixed_id];
  else if (m.id) S.active[m.id] = { line: m.line, kind: m.kind };
  S.chat.push({ ...m, time: m.took_s !== undefined ? "fixed in " + mmss(m.took_s) : "" });
  renderChat(); renderGutter();
  if (quiet) return;
  window.Robot3D?.say(m);
  $("#face").textContent = FACES[m.kind];
  $("#says").className = "says " + m.kind;
  $("#says-tag").textContent = TAGS[m.kind];
  $("#says-text").innerHTML = esc(m.text);
  const acts = $("#says-acts"); acts.innerHTML = "";
  if (m.suspects?.length || m.line) acts.appendChild(button("🔍 Show me", () => showMe(m)));
  $("#bubble").classList.remove("gone");
}
function renderChat() {
  const chat = $("#chat"); chat.innerHTML = "";
  if (!S.chat.length) {
    chat.innerHTML = `<div class="empty">I'm watching the real board. Move the white line under the sensors: I'll only speak up if the servo doesn't do what the GOAL says, or a wire isn't right.</div>`;
    return;
  }
  for (const m of S.chat) {
    const d = document.createElement("div"); d.className = "msg " + m.kind;
    d.innerHTML = `<div class="av">${FACES[m.kind]}</div><div class="body"><div class="meta">${TAGS[m.kind]}${m.time ? " · " + m.time : ""}</div>${m.title && m.kind !== "ok" ? `<b>${esc(m.title)}</b><br>` : ""}${esc(m.text)}
      <div class="acts"></div>${m.answer ? `<div class="answer">${esc(m.answer)}</div>` : ""}</div>`;
    const a = d.querySelector(".acts");
    if (m.suspects?.length || m.line) a.appendChild(button("🔍 Show me", () => showMe(m)));
    if (m.has_answer && !m.answer) a.appendChild(button("Show the answer", async () => {
      m.answer = (await api(`/api/answer/${m.mistake_id}`)).answer; renderChat();
    }));
    chat.appendChild(d);
  }
  chat.scrollTop = chat.scrollHeight;
}
function showMe(m) {
  if (m.line) {
    const code = $("#code"), lines = code.value.split("\n"), line = Math.min(m.line, lines.length);
    const start = lines.slice(0, line - 1).join("\n").length + (line > 1 ? 1 : 0);
    code.focus(); code.setSelectionRange(start, start + lines[line - 1].length);
    code.scrollTop = Math.max(0, (line - 4) * 19.4);
  }
  if (!m.suspects?.length) return;
  S.suspectKind = m.kind === "code" ? "code" : "hw";
  if (S.view === "3d") window.Robot3D?.suspects(m.suspects);
  else { S.suspects = m.suspects; drawWiring(); clearTimeout(showMe.t); showMe.t = setTimeout(() => { S.suspects = null; drawWiring(); }, 6000); }
}
$("#says-x").onclick = () => $("#bubble").classList.add("gone");
document.querySelectorAll(".stage-views button").forEach((b) => b.onclick = () => setView(b.dataset.v));
function setView(v) {
  S.view = v;
  document.querySelectorAll(".stage-views button").forEach((x) => x.classList.toggle("on", x.dataset.v === v));
  $("#view3d").classList.toggle("hidden", v !== "3d");
  document.body.classList.toggle("wiring", v === "wiring");
  window.Robot3D?.show(v === "3d");
  drawWiring();
}

// ═══ 6. CODE EDITOR ════════════════════════════════════════════════════
function renderGutter() {
  const lines = $("#code").value.split("\n");
  const bad = new Set(Object.values(S.active).filter((f) => f.line && f.kind === "code").map((f) => f.line));
  $("#gutter").innerHTML = lines.map((l, i) => (bad.has(i + 1) ? `<span class="bad">${i + 1}</span>` : i + 1)).join("\n");
  $("#gutter").scrollTop = $("#code").scrollTop;
}
function showGoals(goals) {
  $("#goals-sum").textContent = `GOALs I read (${goals.length})`;
  $("#goals-list").innerHTML = goals.map((g) => `<li><code>${esc(g.fn)}()</code> — ${esc(g.goal)}</li>`).join("") || "<li>No GOAL comments yet.</li>";
}
function markUploaded(on) {
  S.uploaded = on;
  $("#upload").textContent = on ? "✅ Uploaded" : "✅ I've uploaded this code";
  $("#upload").style.opacity = on ? 0.7 : 1;
}
$("#code").oninput = () => { renderGutter(); if (S.uploaded) markUploaded(false); };
$("#code").onscroll = () => { $("#gutter").scrollTop = $("#code").scrollTop; };
$("#code").onkeydown = (e) => {
  if (e.key !== "Tab") return;
  e.preventDefault(); const c = e.target, s = c.selectionStart;
  c.setRangeText("  ", s, c.selectionEnd, "end"); c.oninput();
};
$("#upload").onclick = async () => {
  try {
    const r = await api("/api/code", { source: $("#code").value });
    showGoals(r.goals); markUploaded(true);
    toast("Got it: I'll judge the board against this code. Move the line under the sensors.");
  } catch (e) { toast(e.message); }
};
$("#code-reset").onclick = async () => {
  if (!confirm("Put the starter code back in the editor?")) return;
  $("#code").value = (await api("/api/code/reset", {})).source; $("#code").oninput();
};
document.querySelectorAll(".pane-h .tabs button").forEach((b) => b.onclick = () => {
  document.querySelectorAll(".pane-h .tabs button").forEach((x) => x.classList.toggle("on", x === b));
  $("#editor-wrap").classList.toggle("hidden", b.dataset.t !== "code"); $("#serial").classList.toggle("hidden", b.dataset.t !== "serial");
});
function serial(lines) {
  const s = $("#serial"); s.textContent += lines.join("\n") + "\n";
  if (s.textContent.length > 40000) s.textContent = s.textContent.slice(-30000);
  s.scrollTop = s.scrollHeight;
}

// ═══ 7. CALIBRATION: learn what white and black look like ══════════════
function calRow(raw, ref) {
  return `<div class="cal">${[0, 1, 2, 3, 4].map((i) => `<div class="${ref && ref[i] === raw[i] ? "bad" : ""}">${raw[i] === "1" ? "HIGH" : "LOW"}<small>sensor ${i + 1} · GPIO ${IR_GPIO[i]}</small></div>`).join("")}</div>`;
}
function calibrate(step = "white") {
  const what = step === "white" ? "<b>white</b> (the line, or white paper)" : "<b>black</b> (the floor, or black tape)";
  overlay(`<h2>🎯 Calibrate the sensors · step ${step === "white" ? 1 : 2} of 2</h2>
    <div class="sub">So I know which reading means “sees the line”. Hold the bar 5–10 mm above the surface.</div>
    <ol class="steps"><li>Put <b>all five</b> sensors over ${what}.</li><li>Press the button.</li></ol>
    <div id="cal-live" class="small" style="margin-top:12px">Now reading: <b id="cal-raw">${S.frame?.raw || "nothing yet"}</b></div>
    <div class="row"><button id="cal-x">Cancel</button><button class="primary" id="cal-go">Read ${step}</button></div>`);
  calibrate.live = setInterval(() => { const r = $("#cal-raw"); if (r) r.textContent = S.frame?.raw || "nothing yet"; else clearInterval(calibrate.live); }, 200);
  $("#cal-x").onclick = () => { clearInterval(calibrate.live); closeOverlay(); };
  $("#cal-go").onclick = async () => {
    try {
      const r = await api(`/api/calibrate/${step}`, {});
      clearInterval(calibrate.live);
      if (step === "white") return calibrate("black");
      const c = S.frame?.calib || {}, w = c.white || "", bad = [0, 1, 2, 3, 4].filter((i) => w[i] === r.raw[i]);
      overlay(`<h2>${bad.length ? "⚠️ Calibrated, with a problem" : "✅ Calibrated"}</h2>
        <div class="sub">${r.white_level === null ? "No sensor changed between white and black." :
          `Your sensors read <b>${r.white_level ? "HIGH" : "LOW"}</b> when they see white.`}</div>
        <div class="small">On white</div>${calRow(w, r.raw)}<div class="small">On black</div>${calRow(r.raw, w)}
        ${bad.length ? `<p class="small">Sensor ${bad.map((i) => i + 1).join(", ")} read the same on both. I'll tell you more in the chat.</p>` : ""}
        <div class="row"><button id="cal-again">Again</button><button class="primary" id="cal-ok">Done</button></div>`);
      $("#cal-ok").onclick = closeOverlay; $("#cal-again").onclick = () => calibrate("white");
    } catch (e) { toast(e.message); }
  };
}
$("#calib").onclick = () => calibrate("white");

// ═══ 8. START AND END OF A SESSION ═════════════════════════════════════
function startScreen() {
  overlay(`<div class="start"><h2>Hardware test: IR sensors → servo</h2>
    <div class="sub">Your ESP32 is plugged into this laptop. I watch what the real board does and tell you when something doesn't match a GOAL, or a wire isn't right.</div>
    <label>Your name</label><input id="st-name" value="${esc(localStorage.rdkName || "")}" autofocus>
    <ol class="steps small"><li>Flash your code to the ESP32 with the Arduino IDE (it needs <code>#include &lt;RDK.h&gt;</code> and <code>rdk.begin()</code>).</li>
      <li>Close the Arduino serial monitor: only one program can use the port.</li>
      <li>Paste the same code here and press <b>✅ I've uploaded this code</b>.</li></ol>
    <div class="row"><button class="primary" id="st-go">Start</button></div></div>`);
  const go = async () => {
    const name = $("#st-name").value.trim();
    if (!name) return toast("Type your name first.");
    localStorage.rdkName = name;
    applyState(await api("/api/session", { name })); closeOverlay();
  };
  $("#st-go").onclick = go; $("#st-name").onkeydown = (e) => e.key === "Enter" && go();
}
function applyState(s) {
  S.session = s.student ? s : null;
  $("#who").innerHTML = s.student ? `<b>${esc(s.student)}</b>` : "";
  $("#code").value = s.code; renderGutter(); showGoals(s.goals || []); markUploaded(!!s.uploaded);
  S.chat = []; S.active = {};
  for (const f of s.open || []) heard({ ...f, has_answer: !!f.answer, mistake_id: f.mistake_id }, true);
  renderChat(); link(s.link);
}
$("#end").onclick = async () => {
  if (!S.session) return startScreen();
  if (!confirm("End this session?")) return;
  try {
    const r = await api("/api/session/end", {});
    const rows = r.mistakes.map((m) => `<tr><td><span class="pill ${m.kind}">${m.kind === "hw" ? "hardware" : "code"}</span></td><td>${esc(m.evidence)}</td>
      <td>${m.fixed_at ? "✅ fixed in " + mmss(m.time_to_fix_s) : "not fixed"}</td><td>${m.answer_opened ? "looked at the answer" : "on your own"}</td></tr>`).join("");
    overlay(`<h2>Session report</h2><div class="sub">${esc(r.student)} · hardware test: IR sensors → servo</div>
      ${rows ? `<table><tr><th></th><th>What happened</th><th>Fixed?</th><th>How</th></tr>${rows}</table>` : "<p>No mistakes this time. 🎉</p>"}
      <p class="small">These are saved in the hardware log (data-hw/). Revision challenges aren't made from hardware sessions yet.</p>
      <div class="row"><button class="primary" id="rp-new">New session</button></div>`);
    S.session = null; $("#who").innerHTML = "";
    $("#rp-new").onclick = startScreen;
  } catch (e) { toast(e.message); }
};

// ═══ 9. LIVE EVENTS ════════════════════════════════════════════════════
function listen() {
  const es = new EventSource("/api/events");
  es.onmessage = (e) => {
    const m = JSON.parse(e.data);
    if (m.type === "frame") drawFrame(m);
    else if (m.type === "say") heard(m);
    else if (m.type === "serial") serial([m.line]);
    else if (m.type === "link") link(m);
  };
}
(async function boot() {
  setView("3d");
  const s = await api("/api/state");
  applyState(s); serial(s.serial || []);
  if (!s.student) startScreen();
  listen();
})();
