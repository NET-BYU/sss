"use strict";
// SSS Control touch page: polls /api/state, mirrors /api/frame, posts commands.

const $ = (id) => document.getElementById(id);
const TAB_GROUPS = ["live", "games", "animations", "tools"];
const LOCK_AFTER_MS = 120_000; // Settings re-lock after two idle minutes

let state = null;
let tab = location.hash.slice(1) || "animations"; // e.g. #live opens that tab
let pin = null;           // PIN typed this session; null = locked
let pinMode = "unlock";   // "unlock" or "new"
let typed = "";
let lastTouch = Date.now();
let builtTab = null;      // Which tab the parts grid was built for

// ---------- server ----------
async function api(path, body) {
  const res = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body || {}),
  });
  if (!res.ok) throw new Error((await res.json().catch(() => ({}))).error || res.statusText);
  return res.json();
}

async function command(path, body, okText) {
  try {
    await api(path, body);
    if (okText) note(okText);
    setTimeout(poll, 150);
    return true;
  } catch (err) {
    note(err.message === "wrong pin" ? "Wrong PIN" : `Couldn't do that: ${err.message}`, true);
    return false;
  }
}

let noteTimer;
function note(text, bad = false) {
  $("note").textContent = text;
  $("note").classList.toggle("bad", bad);
  clearTimeout(noteTimer);
  noteTimer = setTimeout(() => ($("note").textContent = ""), 4000);
}

async function poll() {
  try {
    const res = await fetch("/api/state");
    state = await res.json();
    render();
    if (tab === "settings" && !pin && !state.settings.pin_required && $("settings").hidden && pinMode === "unlock") showTab("settings");
  } catch {
    $("status-text").textContent = "Lost contact with the sign service";
  }
}

// ---------- sign mirror ----------
// Segment bits as the panels use them: DP A B C D E F G (bit 7 to bit 0)
const SEGMENTS = [
  [6, 0.22, 0.08, 0.78, 0.08], [5, 0.82, 0.12, 0.82, 0.46], [4, 0.82, 0.54, 0.82, 0.88],
  [3, 0.22, 0.92, 0.78, 0.92], [2, 0.18, 0.54, 0.18, 0.88], [1, 0.18, 0.12, 0.18, 0.46],
  [0, 0.22, 0.5, 0.78, 0.5],
];
const canvas = $("sign");
const ctx = canvas.getContext("2d");
const dpr = window.devicePixelRatio || 1;
canvas.width = 430 * dpr;
canvas.height = 258 * dpr;
ctx.scale(dpr, dpr);
ctx.lineCap = "round";

function drawSign(bytes) {
  const cw = 430 / 48, ch = 258 / 24;
  const lit = new Path2D(), off = new Path2D();
  for (let row = 0; row < 24; row++) {
    for (let col = 0; col < 48; col++) {
      const v = bytes[row * 48 + col], x = col * cw, y = row * ch;
      for (const [bit, x1, y1, x2, y2] of SEGMENTS) {
        const path = v & (1 << bit) ? lit : off;
        path.moveTo(x + x1 * cw, y + y1 * ch);
        path.lineTo(x + x2 * cw, y + y2 * ch);
      }
    }
  }
  ctx.fillStyle = "#050605";
  ctx.fillRect(0, 0, 430, 258);
  ctx.lineWidth = 1.2;
  ctx.strokeStyle = "#1a0a07"; // Unlit segments: barely there, like the real sign
  ctx.stroke(off);
  ctx.lineWidth = 3.4;
  ctx.strokeStyle = "rgba(255, 59, 31, 0.28)";
  ctx.stroke(lit);
  ctx.lineWidth = 1.5;
  ctx.strokeStyle = "#ff4a2c";
  ctx.stroke(lit);
}

async function mirror() {
  try {
    const res = await fetch("/api/frame");
    drawSign(new Uint8Array(await res.arrayBuffer()));
    $("preview-rate").textContent = "MIRROR · LIVE";
    setTimeout(mirror, 100);
  } catch {
    $("preview-rate").textContent = "MIRROR · OFFLINE";
    setTimeout(mirror, 1000);
  }
}

// ---------- rendering ----------
const mmss = (s) => `${Math.floor(s / 60)}:${String(Math.max(0, s) % 60).padStart(2, "0")}`;

function render() {
  const p = state.playing;
  $("code").textContent = p ? p.code : "--";
  $("title").textContent = p ? p.title : "Sign is off";
  $("clock").textContent = p ? mmss(p.remaining ?? p.elapsed) : "0:00";
  let status = "Stopped. Tap a demo or Shuffle.";
  if (p && p.live) {
    status = `${p.live.status === "LIVE" ? "Live" : p.live.status} · ${p.live.url === "camera" ? "Camera" : shortUrl(p.live.url)}`;
    if (state.shuffling) status = `Shuffle · ${status} · ${mmss(p.remaining)} left`;
  }
  else if (p && state.shuffling) status = `Shuffle · ${mmss(p.remaining)} left`;
  else if (p) status = p.group === "games" ? "On the sign · plays with the USB gamepad" : "On the sign";
  $("status-text").textContent = status;
  $("status").classList.toggle("on", !!p);
  $("btn-shuffle").setAttribute("aria-pressed", state.shuffling);
  $("btn-stop").disabled = !p;

  const lane = $("lane");
  lane.style.visibility = state.shuffling ? "visible" : "hidden"; // Upcoming picks only mean something while shuffling
  // Every slot gets at least its whole name; leftover width is shared by time on
  // the sign. Slots that don't fit drop off the end rather than being cut.
  let slots = state.lane.slice(0, 4);
  const layout = () => {
    lane.replaceChildren(text("span", "Next"), ...slots.map((slot) => text("span", slot.title)));
    lane.style.gridTemplateColumns = `auto ${slots.map((s) => `minmax(max-content, ${s.seconds}fr)`).join(" ")}`;
  };
  layout();
  while (slots.length > 1 && lane.scrollWidth > lane.clientWidth) {
    slots = slots.slice(0, -1);
    layout();
  }

  for (const g of TAB_GROUPS) $(`n-${g}`).textContent = state.demos.filter((d) => d.group === g).length + (g === "live" ? state.settings.favorites.length : 0);
  $("settings-icon").setAttribute("href", state.settings.pin_required && !pin ? "#i-lock" : "#i-gear");

  if (TAB_GROUPS.includes(tab) && tab !== "live") renderParts();
  if (tab === "live") renderLive();
  if (tab === "settings" && !$("settings").hidden) renderSettings();
}

function text(tag, value) {
  const el = document.createElement(tag);
  el.textContent = value;
  return el;
}

function shortUrl(url) {
  return url.replace(/^https?:\/\/(www\.)?/, "").slice(0, 48);
}

function makePart(code, name, onTap) {
  const b = document.createElement("button");
  b.className = "part";
  b.innerHTML = `<span class="rd"></span><span class="nm"></span><i class="led"></i>`;
  b.querySelector(".rd").textContent = code;
  b.querySelector(".nm").textContent = name;
  b.addEventListener("click", () => onTap(b));
  return b;
}

function stamp(part, label) {
  let s = part.querySelector(".stamp");
  if (!label) return s && s.remove();
  if (!s) {
    s = text("span", "");
    s.className = "stamp";
    part.append(s);
  }
  s.textContent = label;
}

function renderParts() {
  const grid = $("parts");
  const demos = state.demos.filter((d) => d.group === tab);
  if (builtTab !== tab) {
    grid.replaceChildren(...demos.map((d) => {
      const part = makePart(d.code, d.title, (el) => play(d, el));
      part.dataset.name = d.name;
      return part;
    }));
    builtTab = tab;
  }
  for (const part of grid.children) {
    const d = demos.find((x) => x.name === part.dataset.name);
    if (!d) continue;
    const playing = state.playing && state.playing.name === d.name;
    part.classList.toggle("playing", playing);
    part.setAttribute("aria-disabled", d.needs_setup);
    stamp(part, playing ? "ON SIGN" : d.needs_setup ? "NEEDS SETUP" : tab === "animations" && !d.in_shuffle ? "NOT IN SHUFFLE" : "");
  }
}

function play(demo, el) {
  if (demo.needs_setup) return note(`${demo.title} needs setup on the Pi first (see its README).`, true);
  route(el);
  command("/api/play", { name: demo.name });
}

// ---------- Live ----------
function liveOpts() {
  const live = state.playing && state.playing.live;
  return live ? { rotate: live.rotate, mirror: live.mirror, people: live.people } : {};
}

function playLive(url, el, extra = {}) {
  if (el) route(el);
  command("/api/play", { name: "live", url, ...liveOpts(), ...extra });
}

function renderLive() {
  const live = state.playing && state.playing.live;
  const sources = [{ title: "Camera", url: "camera" }, ...state.settings.favorites];
  const box = $("sources");
  if (builtTab !== "live" || box.children.length !== sources.length) {
    box.replaceChildren(...sources.map((s, i) => {
      const part = makePart(`L${i + 1}`, s.title, (el) => playLive(s.url, el));
      part.dataset.url = s.url;
      return part;
    }));
    builtTab = "live";
  }
  for (const part of box.children) part.classList.toggle("playing", !!live && live.url === part.dataset.url);

  $("controls").classList.toggle("idle", !live);
  if (!live) return;
  const modes = $("modes");
  if (modes.children.length !== live.modes.length) {
    modes.replaceChildren(...live.modes.map((m) => {
      const b = text("button", m.toLowerCase());
      b.setAttribute("role", "radio");
      b.addEventListener("click", () => setMode(m));
      return b;
    }));
  }
  [...modes.children].forEach((b, i) => b.setAttribute("aria-checked", live.modes[i] === live.mode));
  $("zoom").textContent = live.zoom;
  $("t-people").setAttribute("aria-pressed", live.people);
  $("t-people").disabled = !live.people_available;
  $("t-freeze").setAttribute("aria-pressed", live.frozen);
  $("t-mirror").setAttribute("aria-pressed", live.mirror);
  $("rotate").textContent = `${live.rotate}°`;
}

async function setMode(mode) {
  const live = state.playing.live;
  const steps = (live.modes.indexOf(mode) - live.modes.indexOf(live.mode) + live.modes.length) % live.modes.length;
  for (let i = 0; i < steps; i++) await api("/api/key", { key: "UP_P" });
  setTimeout(poll, 150);
}

$("link-form").addEventListener("submit", (e) => {
  e.preventDefault();
  const url = $("link").value.trim();
  if (!/^(https?|rtsp|rtmp):\/\//i.test(url)) return note("That doesn't look like a link. It should start with https://", true);
  $("link").blur(); // Hides the on-screen keyboard
  $("link").value = "";
  playLive(url);
});
for (const b of document.querySelectorAll("[data-key]")) b.addEventListener("click", () => command("/api/key", { key: b.dataset.key }));
$("b-rotate").addEventListener("click", () => {
  const live = state.playing.live;
  playLive(live.url, null, { rotate: (live.rotate + 90) % 360 });
});
$("t-mirror").addEventListener("click", () => {
  const live = state.playing.live;
  playLive(live.url, null, { mirror: !live.mirror });
});

// ---------- Now playing buttons ----------
$("btn-shuffle").addEventListener("click", () => command("/api/shuffle", {}, "Shuffling"));
$("btn-stop").addEventListener("click", () => command("/api/stop", {}, "Sign stopped"));

// ---------- Tabs ----------
function showTab(name) {
  tab = name;
  builtTab = null;
  for (const t of document.querySelectorAll(".tab")) t.setAttribute("aria-selected", t.dataset.tab === name);
  // Locked until the server says no PIN is needed (state is null on first load)
  const wantsPin = name === "settings" && !pin && (!state || state.settings.pin_required);
  $("parts").hidden = !["games", "animations", "tools"].includes(name);
  $("live").hidden = name !== "live";
  $("pinpad").hidden = !(wantsPin || (name === "settings" && pinMode === "new"));
  $("settings").hidden = !(name === "settings" && $("pinpad").hidden);
  if (!$("pinpad").hidden) resetPad();
  $("panel").scrollTop = 0;
  if (state) render();
}
for (const t of document.querySelectorAll(".tab")) t.addEventListener("click", () => { pinMode = "unlock"; showTab(t.dataset.tab); });

// ---------- PIN pad ----------
const KEYS = ["1", "2", "3", "4", "5", "6", "7", "8", "9", "0", "Del", "OK"];
$("keys").replaceChildren(...KEYS.map((k) => {
  const b = text("button", k);
  b.className = `btn${/\d/.test(k) ? "" : " word"}`;
  b.addEventListener("click", () => padKey(k));
  return b;
}));

function resetPad(message) {
  typed = "";
  $("pin-label").textContent = message || (pinMode === "new" ? "Type a new PIN (4 to 8 digits), then OK" : "Enter the PIN to open Settings");
  $("pin-label").classList.toggle("err", !!message);
  drawDots();
}

function drawDots() {
  const n = Math.max(4, typed.length);
  $("dots").replaceChildren(...Array.from({ length: n }, (_, i) => {
    const d = document.createElement("i");
    d.classList.toggle("on", i < typed.length);
    return d;
  }));
}

async function padKey(k) {
  if (k === "Del") typed = typed.slice(0, -1);
  else if (k !== "OK" && typed.length < 8) typed += k;
  drawDots();
  const ready = k === "OK" || (pinMode === "unlock" && typed.length === 4);
  if (!ready || typed.length < 4) return;
  if (pinMode === "new") {
    if (await command("/api/settings", { pin, changes: { new_pin: typed } }, "PIN changed")) pin = typed;
    pinMode = "unlock";
    return showTab("settings");
  }
  try {
    await api("/api/unlock", { pin: typed });
    pin = typed;
    showTab("settings");
  } catch {
    resetPad("Wrong PIN. Try again.");
  }
}

// ---------- Settings ----------
function renderSettings() {
  const s = state.settings;
  const slider = $("brightness");
  if (document.activeElement !== slider) slider.value = s.brightness;
  showBrightness();
  $("idle").textContent = s.idle_minutes;
  $("t-pin").setAttribute("aria-pressed", s.pin_required);
  const list = $("shuffle-list");
  const choices = state.demos.filter((d) => !d.needs_setup && d.group !== "tools");
  if (list.children.length !== choices.length) {
    list.replaceChildren(...choices.map((d) => {
      const c = document.createElement("button");
      c.className = "chip";
      c.dataset.name = d.name;
      c.innerHTML = `<i class="led"></i>`;
      c.append(d.title);
      c.addEventListener("click", () => toggleShuffle(d.name));
      return c;
    }));
  }
  for (const c of list.children) c.setAttribute("aria-pressed", s.shuffle.includes(c.dataset.name));
  $("shuffle-count").textContent = `${choices.filter((d) => s.shuffle.includes(d.name)).length}/${choices.length}`;
}

const saveSettings = (changes, okText) => command("/api/settings", { pin, changes }, okText);

function showBrightness() {
  const v = Number($("brightness").value);
  $("brightness-val").textContent = v;
  $("brightness").style.setProperty("--fill", `${(v / 15) * 100}%`);
}
let brightTimer;
$("brightness").addEventListener("input", () => {
  showBrightness();
  clearTimeout(brightTimer);
  brightTimer = setTimeout(() => saveSettings({ brightness: Number($("brightness").value) }), 150);
});
const stepIdle = (d) => saveSettings({ idle_minutes: Math.min(120, Math.max(1, state.settings.idle_minutes + d)) });
$("idle-down").addEventListener("click", () => stepIdle(-1));
$("idle-up").addEventListener("click", () => stepIdle(1));
$("t-pin").addEventListener("click", () => {
  const on = !state.settings.pin_required;
  saveSettings({ pin_required: on }, on ? "PIN is on" : "PIN is off until you turn it back on");
});
$("b-newpin").addEventListener("click", () => { pinMode = "new"; showTab("settings"); });

function toggleShuffle(name) {
  const list = state.settings.shuffle.includes(name) ? state.settings.shuffle.filter((n) => n !== name) : [...state.settings.shuffle, name];
  saveSettings({ shuffle: list });
}

$("b-exit").addEventListener("click", () => command("/api/system", { pin, action: "exit" }));
for (const b of document.querySelectorAll("[data-system]")) {
  const label = b.lastChild.textContent;
  b.addEventListener("click", () => {
    if ("confirm" in b.dataset && !b.classList.contains("armed")) {
      b.classList.add("armed");
      b.lastChild.textContent = "Tap again";
      setTimeout(() => { b.classList.remove("armed"); b.lastChild.textContent = label; }, 4000);
      return;
    }
    command("/api/system", { pin, action: b.dataset.system }, b.dataset.system === "refresh" ? "Panels reset" : "Going down now…");
  });
}

// ---------- Signature: gold trace from U1 to the tapped part ----------
function route(el) {
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  const u = document.querySelector(".u1").getBoundingClientRect();
  const t = document.querySelector(".tabs").getBoundingClientRect();
  const p = el.getBoundingClientRect();
  const x0 = u.left + u.width / 2, y0 = u.bottom, xm = p.left + p.width / 2, ym = t.top - 9;
  const path = $("trace-path");
  path.setAttribute("d", `M${x0},${y0} V${ym} H${xm} V${p.top}`);
  path.style.setProperty("--len", path.getTotalLength());
  path.classList.remove("run");
  void path.getBoundingClientRect(); // Restart the animation
  path.classList.add("run");
}

// ---------- housekeeping ----------
document.addEventListener("pointerdown", () => (lastTouch = Date.now()), true);
document.addEventListener("contextmenu", (e) => e.preventDefault()); // No long-press menus on the touchscreen
setInterval(() => {
  if (pin && Date.now() - lastTouch > LOCK_AFTER_MS) {
    pin = null;
    if (tab === "settings") showTab("animations");
  }
}, 5000);

showTab(tab);
poll();
setInterval(poll, 1000);
mirror();
