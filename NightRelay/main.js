import * as T from "three";
import { city, weather } from "./city.js";
import { actor } from "./actor.js";
import { createStage } from "./stage.js";
const $ = (id) => document.getElementById(id),
  show = (id, v) => ($(id).hidden = !v);
const scene = new T.Scene(),
  camera = new T.PerspectiveCamera(51, 1, 0.035, 85),
  renderer = new T.WebGLRenderer({
    canvas: $("world"),
    antialias: true,
    powerPreference: "high-performance",
  });
scene.fog = new T.FogExp2(0x274666, 0.039);
scene.background = new T.Color(0x1c3456);
const street = city(scene),
  draw = weather(scene, renderer, camera);
let agents = [actor(scene, 0), actor(scene, 1)],
  [me, them] = agents,
  P = me.root,
  C = them.root;
scene.add(new T.HemisphereLight(0xe0f5ff, 0x797084, 1.55));
function light(c, i, x, y, z) {
  let l = new T.DirectionalLight(c, i);
  l.position.set(x, y, z);
  scene.add(l);
  return l;
}
light(0xff3261, 3.4, 4, 2, -3);
light(0x38dcff, 3.5, -4, 2, -3);
light(0xffead8, 1.28, 0, 4, 4);
const pi = Math.PI,
  clamp = T.MathUtils.clamp,
  damp = T.MathUtils.damp;
let closeTime = 0,
  concealed = new Set();
let mode = "menu",
  target = 0,
  angle = 0,
  drag = null,
  t = 0,
  last = performance.now(),
  held = {},
  elapsed = 0,
  suspicion = 0,
  lost = 0,
  stop = 0,
  check = 0,
  warning = false,
  look = false,
  hiding = false,
  available = null,
  bestRisk = 0,
  nowSpeed = 0;
const stops = [16, 34, 52, 70, 88, 106, 121],
  end = 132;
function resize() {
  renderer.setPixelRatio(
    Math.min(
      devicePixelRatio,
      1.6,
      Math.sqrt(2073600 / (innerWidth * innerHeight)),
    ),
  );
  renderer.setSize(innerWidth, innerHeight, false);
  camera.aspect = innerWidth / innerHeight;
  camera.updateProjectionMatrix();
}
addEventListener("resize", resize);
resize();
let stage;
function openStage(preview = false) {
  stage ??= createStage(renderer, (previewMode) =>
    previewMode ? screen("menu") : finish(true, "Last train"),
  );
  screen("stage");
  stage.open(preview);
}
$("previewStage").onclick = () => openStage(true);
$("unrealCreator").onclick = () => {
  if (location.hostname === "127.0.0.1" && location.pathname === "/studio")
    window.open("/#creator", "_blank", "noopener");
  else $("unrealInfo").hidden = !$("unrealInfo").hidden;
};
function screen(m) {
  mode = m;
  routeAudio();
  $("mixPanel").hidden = true;
  held = {};
  drag = null;
  for (let [id, on] of Object.entries({
    home: m == "menu",
    brand: m == "menu",
    foot: m == "menu",
    studio: m == "studio",
    rotate: m == "studio",
    help: m == "help" || m == "pause",
    pauseActions: m == "pause",
    shade: m != "play" && m != "stage",
    motionStage: m === "stage",
    hud: m == "play",
    end: m == "end",
    tools: m != "studio" && m !== "stage",
  }))
    show(id, on);
  $("helpTitle").textContent = m == "pause" ? "Paused" : "How to play";
  $("back").textContent = m == "pause" ? "Resume" : "Got it";
  if (m == "menu" || m == "help") {
    P.visible = C.visible = true;
    P.position.set(1.38, 0, 0);
    P.rotation.y = pi + 0.37;
    C.position.set(camera.aspect < 0.8 ? 0.08 : -0.43, 0, -7.6);
    C.rotation.y = pi;
  }
}
function start() {
  show("idcard", !!me.image);
  show("badge", !!them.image);
  $("agentName").textContent = me.name;
  agents.forEach((a, i) => {
    let c = $(i ? "badge" : "portrait"),
      ctx = c.getContext("2d");
    ctx.clearRect(0, 0, c.width, c.height);
    if (a.image) ctx.drawImage(a.photo.canvas, 0, 0, c.width, c.height);
  });
  available = null;
  closeTime = 0;
  concealed.clear();
  elapsed = suspicion = lost = stop = check = bestRisk = nowSpeed = 0;
  look = warning = hiding = false;
  P.visible = C.visible = true;
  P.position.set(0, 0, 0);
  C.position.set(0, 0, -9);
  P.rotation.y = C.rotation.y = pi;
  screen("play");
  beep(560);
}
function finish(win, why) {
  screen("end");
  $("result").textContent = win ? "Mission complete" : "Mission failed";
  $("reason").textContent = why;
  $("report").textContent =
    (win
      ? "You followed " + them.name + " to the last train."
      : why == "Lost contact"
        ? "Close the gap before the five-second countdown ends."
        : "Use the striped barriers when the courier turns.") +
    "  " +
    Math.floor((-C.position.z / end) * 100) +
    "% of route · " +
    Math.floor(elapsed) +
    " s · " +
    Math.ceil(bestRisk) +
    "% peak suspicion.";
  if (win)
    $("report").textContent +=
      " Close tail (6–13 m) for " +
      Math.round((closeTime / elapsed) * 100) +
      "% of the route time. Hid on " +
      concealed.size +
      " of 7 turns.";
  beep(win ? 880 : 140);
}
$("play").onclick = $("again").onclick = $("restart").onclick = start;
$("menu").onclick =
  $("quit").onclick =
  $("done").onclick =
    () => screen("menu");
$("manual").onclick = () => screen("help");
$("pause").onclick = () => screen("pause");
$("back").onclick = () => screen(mode == "pause" ? "play" : "menu");
$("full").onclick = async () => {
  try {
    if (document.fullscreenElement) await document.exitFullscreen();
    else await document.documentElement.requestFullscreen();
  } catch {
    $("full").title = "Use F11 for fullscreen";
  }
};
let audio,
  vol,
  soundEnabled = false;
function routeAudio() {
  if (vol)
    vol.gain.setTargetAtTime(
      soundEnabled && mode !== "stage" ? 1 : 0,
      audio.currentTime,
      0.012,
    );
  stage?.setSound(soundEnabled && mode === "stage" ? audio : null);
}
function beep(hz) {
  if (!audio) return;
  let osc = audio.createOscillator(),
    gain = audio.createGain();
  osc.frequency.value = hz;
  osc.connect(gain);
  gain.connect(vol);
  gain.gain.setValueAtTime(0.09, audio.currentTime);
  gain.gain.exponentialRampToValueAtTime(0.001, audio.currentTime + 0.5);
  osc.start();
  osc.stop(audio.currentTime + 0.52);
}
$("sound").onclick = $("stageSound").onclick = () => {
  if (!audio) {
    audio = new AudioContext();
    vol = audio.createGain();
    vol.gain.value = 0;
    vol.connect(audio.destination);
    let buffer = audio.createBuffer(1, 3 * audio.sampleRate, audio.sampleRate),
      v = buffer.getChannelData(0),
      a = 0;
    for (let i = 0; i < v.length; i++) {
      a = 0.89 * a + 0.038 * (Math.random() - 0.5);
      v[i] = a;
    }
    let src = audio.createBufferSource();
    src.buffer = buffer;
    src.loop = true;
    src.connect(vol);
    src.start();
  }
  audio.resume();
  const on = (soundEnabled = !soundEnabled);
  routeAudio();
  $("stageSound").setAttribute("aria-pressed", String(on));
  $("stageSoundText").textContent = on ? "Mute" : "Enable sound";
  $("sound").title = on ? "Sound on" : "Sound off";
  $("wave").setAttribute(
    "d",
    on ? "M17 8Q21 12 17 16M20 5Q26 12 20 19" : "M17 10L22 15M22 10L17 15",
  );
  if (mode !== "stage" && on) beep(630);
};
let colors = ["#203147", "#ffad13", "#cb2544", "#168581", "#9353bc", "#ccccdc"];
for (let c of colors) {
  let b = document.createElement("button");
  b.style.background = c;
  b.title = c;
  b.onclick = () => {
    agents[target].jacket.color.set(c);
    paint();
  };
  $("swatches").appendChild(b);
}
function paint() {
  [...$("swatches").children].forEach((b, i) =>
    b.setAttribute(
      "aria-pressed",
      agents[target].jacket.color.getHexString() == colors[i].slice(1),
    ),
  );
}
function setup(i) {
  target = i;
  angle = 0;
  let a = agents[i];
  $("alias").value = a.name;
  $("hair").selectedIndex = a.hair;
  P.visible = i === 0;
  C.visible = i === 1;
  a.root.position.set(0.42, 0, 0);
  a.root.rotation.y = 0;
  $("agent").setAttribute("aria-pressed", !i);
  $("courier").setAttribute("aria-pressed", !!i);
  paint();
  for (let k of ["zoom", "panX", "panY"]) $(k).value = a[k];
  show("fit", a.image);
  $("tip").textContent = a.image
    ? "Align the eyes and chin with the preview. Reloading clears both photos."
    : "Use a front-facing photo you have permission to use. Photos stay on this device until you reload.";
}
$("edit").onclick = () => {
  screen("studio");
  setup(0);
};
$("agent").onclick = () => setup(0);
$("courier").onclick = () => setup(1);
$("alias").oninput = (e) =>
  (agents[target].name = e.target.value.trim() || (target ? "Echo" : "Kite"));
$("hair").onchange = (e) => {
  agents[target].hair = e.target.selectedIndex;
  agents[target].refresh();
};
for (let k of ["zoom", "panX", "panY"])
  $(k).oninput = () => {
    agents[target][k] = +$(k).value;
    agents[target].refresh();
  };
function setImage(i, img) {
  let a = agents[i];
  a.image?.close();
  a.image = img;
  a.panX = a.panY = 0;
  a.zoom = 1;
  a.refresh();
  if (mode == "studio" && i == target) setup(i);
}
$("reset").onclick = () => setImage(target, null);
document.querySelector(".upload").onkeydown = (e) => {
  if (e.key == "Enter") $("file").click();
};
$("file").onchange = async (e) => {
  let file = e.target.files[0],
    i = target;
  e.target.value = "";
  if (!file) return;
  try {
    if (!/^image\/(jpeg|png|webp)$/.test(file.type)) throw Error();
    let image = await createImageBitmap(file);
    setImage(i, image);
  } catch {
    $("tip").textContent = "Choose a readable JPG, PNG or WebP portrait.";
  }
};
$("world").onpointerdown = (e) => {
  if (mode == "studio") {
    drag = e.clientX;
    e.target.setPointerCapture(e.pointerId);
  }
};
$("world").onpointermove = (e) => {
  if (drag !== null) {
    angle += (e.clientX - drag) * 0.014;
    drag = e.clientX;
  }
};
$("world").onlostpointercapture = () => (drag = null);
addEventListener("keydown", (e) => {
  if (mode === "stage") return stage.key(e);
  if (e.key == "Escape") {
    if (mode == "play") screen("pause");
    else if (mode == "pause") screen("play");
    else screen("menu");
    return;
  }
  if (mode == "menu" && e.key == "?") screen("help");
  if (mode === "menu" && e.code === "KeyM") openStage(true);
  if (mode != "play") return;
  if (e.code == "Space" || e.code.startsWith("Arrow")) e.preventDefault();
  held[e.code] = 1;
});
addEventListener("keyup", (e) => delete held[e.code]);
addEventListener("blur", () => {
  if (mode === "stage") stage.pause();
  if (mode == "play") screen("pause");
  held = {};
});
for (let b of document.querySelectorAll("[data-key]")) {
  b.onpointerdown = (e) => {
    e.preventDefault();
    b.setPointerCapture(e.pointerId);
    held[b.dataset.key] = 1;
  };
  b.onlostpointercapture =
    b.onpointerup =
    b.onpointercancel =
      () => delete held[b.dataset.key];
}
let track = new T.Vector3();
function game(dt) {
  elapsed += dt;
  let p = P.position,
    c = C.position,
    dist = -c.z;
  let cs = 1.68 + 0.26 * Math.sin(elapsed * 0.51);
  if (dist >= stops[stop]) {
    check += dt;
    if (check > 2.85) {
      check = 0;
      stop++;
    }
  }
  warning = check > 0 && check < 1.25;
  look = check >= 1.25;
  if (check && check <= dt) beep(780);
  if (check || dist >= end) cs = 0;
  c.z = Math.max(-end, c.z - cs * dt);
  c.x = 0.81 * Math.sin((dist - 9) * 0.21);
  C.rotation.y = damp(
    C.rotation.y,
    look ? 2 * pi : pi - 0.13 * Math.cos((dist - 9) * 0.21),
    10,
    dt,
  );
  them.pose(t, dt, cs);
  let near = null,
    best = 3.05;
  for (let o of street.obstacles) {
    let d = Math.hypot(p.x - o.x, p.z - o.z - 0.69);
    if (d < best && p.z > o.z - 0.24) {
      best = d;
      near = o;
    }
  }
  hiding = !!(held.Space && near);
  let dx = +!!(held.KeyD || held.ArrowRight) - +!!(held.KeyA || held.ArrowLeft),
    dz = +!!(held.KeyS || held.ArrowDown) - +!!(held.KeyW || held.ArrowUp);
  let speed = held.ShiftLeft || held.ShiftRight ? 4.65 : 2.36,
    step = (speed * dt) / Math.max(1, Math.hypot(dx, dz));
  if (hiding) {
    p.x = damp(p.x, near.x, 18, dt);
    p.z = damp(p.z, near.z + 0.73, 18, dt);
  } else {
    let hit = (x, z) =>
      street.obstacles.some(
        (o) => Math.abs(o.x - x) < 1.08 && Math.abs(o.z - z) < 0.62,
      );
    if (!hit(p.x + dx * step, p.z)) p.x = clamp(p.x + dx * step, -2.84, 2.84);
    if (!hit(p.x, p.z + dz * step)) p.z = Math.min(5, p.z + dz * step);
  }
  nowSpeed = damp(nowSpeed, hiding || (!dx && !dz) ? 0 : speed, 14, dt);
  P.rotation.y = damp(P.rotation.y, pi - dx * 0.64, 11, dt);
  me.pose(t, dt, nowSpeed, hiding);
  let gap = p.z - c.z;
  if (look && hiding) concealed.add(stop);
  if (gap >= 6 && gap <= 13) closeTime += dt;
  let danger = (!hiding && look && gap < 16) || gap < 4.5;
  suspicion = clamp(
    suspicion + dt * (gap < 2 ? 125 : danger ? (look ? 69 : 36) : -9),
    0,
    100,
  );
  bestRisk = Math.max(bestRisk, suspicion);
  lost = gap > 21 ? lost + dt : 0;
  if (suspicion >= 100 || gap < 0) return finish(false, "Spotted");
  if (lost >= 5) return finish(false, "Lost contact");
  if (-c.z >= end && gap <= 16 && !look) return openStage();
  $("gap").textContent = gap.toFixed(1) + " m";
  $("risk").value = suspicion;
  $("percent").textContent = Math.ceil(suspicion) + "%";
  $("progress").value = -c.z / end;
  $("area").textContent =
    (dist < 42 ? "01 / Market" : dist < 84 ? "02 / Arcades" : "03 / Station") +
    "   •   " +
    Math.ceil(end + c.z) +
    " m";
  $("label").textContent = them.name;
  available = near;
  if ((look || warning) && !hiding && !near) {
    let closest = 6.2;
    for (let o of street.obstacles) {
      let d = Math.hypot(p.x - o.x, p.z - o.z - 0.69);
      if (d < closest && p.z >= o.z - 0.2) {
        available = o;
        closest = d;
      }
    }
  }
  let msg = lost
    ? "Signal fading · " + Math.ceil(5 - lost) + " s"
    : gap < 4.5
      ? "Too close · Fall back"
      : hiding
        ? check
          ? "Hidden · Stay low"
          : "Clear · Release and step sideways"
        : warning || look
          ? gap >= 16
            ? "Safe distance · Wait"
            : near
              ? "Hold SPACE to hide"
              : look
                ? "Exposed · Fall back!"
                : "Turning around · Find cover"
          : gap > 16
            ? "Close the gap · Shift to run"
            : near
              ? Math.abs(p.x - near.x) < 1.04 && p.z - near.z < 1
                ? "Step sideways to leave cover"
                : "Space · Hide"
              : elapsed < 5
                ? "Follow " + them.name + "   /   Keep 6–16 m"
                : "";
  if (matchMedia("(pointer:coarse)").matches)
    msg = msg
      .replace("Hold SPACE", "Hold Hide")
      .replace("Space · Hide", "Hold Hide")
      .replace("Shift to run", "Hold Run");
  $("message").textContent = msg;
  $("message").style.color = danger || lost ? "#ff8d78" : "";
  show("message", msg);
}
function frame(ms) {
  let dt = Math.min(0.06, (ms - last) / 1000);
  last = ms;
  t += dt;
  let portrait = camera.aspect < 0.8;
  camera.fov = portrait ? 65 : 51;
  if (mode == "play") game(dt);
  if (mode === "stage") {
    stage.render(dt);
    requestAnimationFrame(frame);
    return;
  }
  if (mode == "menu" || mode == "help") {
    me.pose(t, dt, 0);
    them.pose(t, dt, 0);
    camera.position.set(
      0.66 + Math.sin(t * 0.23) * 0.047,
      1.49,
      portrait ? 1.85 : 1.52,
    );
    camera.lookAt(portrait ? 0.94 : 0.48, portrait ? 1.24 : 1.29, -1);
  } else if (mode == "studio") {
    let a = agents[target];
    a.pose(t, dt, 0);
    a.root.rotation.y = angle;
    let y = a.image ? 1.66 : 1.44,
      d = a.image ? 0.72 : 1.16;
    if (!portrait) d *= Math.max(1, 1.24 / camera.aspect);
    else {
      y = a.image ? 1.65 : 1.56;
      d = a.image ? 0.91 : 1.35;
      d *= Math.max(1, 0.45 / camera.aspect);
    }
    camera.position.set(0.42, y, d);
    camera.rotation.set(0, 0, 0);
  } else {
    let p = P.position;
    camera.position.set(p.x * 0.84 + 0.44, 2.05, p.z + 3.35);
    camera.lookAt(p.x * 0.6, 1.15, p.z - 4.45);
  }
  camera.updateProjectionMatrix();
  if (mode == "studio") {
    camera.projectionMatrix.elements[8] = portrait ? 0 : -0.43;
    camera.projectionMatrix.elements[9] = portrait ? -0.46 : 0;
    camera.projectionMatrixInverse.copy(camera.projectionMatrix).invert();
  }
  camera.updateMatrixWorld();
  if (mode == "play") {
    show("cover", !!available && !hiding && !!check);
    if (available) {
      track.set(available.x, 1.38, available.z).project(camera);
      $("cover").style.left = clamp(50 + 50 * track.x, 7, 93) + "%";
      $("cover").style.top = clamp(50 - 50 * track.y, 27, 82) + "%";
    }
    track.copy(C.position);
    track.y = 2.1;
    track.project(camera);
    $("marker").style.left = clamp(50 + 50 * track.x, 6, 94) + "%";
    $("marker").style.top = clamp(50 - 50 * track.y, 24, 83) + "%";
  }
  street.update(camera.position.z);
  draw(dt, t);
  requestAnimationFrame(frame);
}
screen("menu");
requestAnimationFrame(frame);
