import * as T from "three";
import { RoundedBoxGeometry } from "three/examples/jsm/geometries/RoundedBoxGeometry.js";
import { poses, MotionPlayer, strengths } from "./motion.js";
import { StudioAudio } from "./studio-audio.js";
import lines from "./dialogue.json";
import { installCues } from "./cue-import.js";

const v = (...a) => new T.Vector3(...a),
  up = v(0, 1, 0);
const matte = (color, metalness = 0.16) =>
  new T.MeshStandardMaterial({ color, roughness: 0.42, metalness });
const flat = (color) => new T.MeshBasicMaterial({ color });
function mesh(parent, shape, material, x = 0, y = 0, z = 0) {
  const m = new T.Mesh(shape, material);
  m.position.set(x, y, z);
  parent.add(m);
  return m;
}
const unitBall = new T.SphereGeometry(1, 24, 18);
function ball(parent, m, x, y, z) {
  const b = mesh(parent, unitBall, m);
  b.scale.set(x, y, z);
  return b;
}
function pointAlong(item, a, b) {
  item.position.lerpVectors(a, b, 0.5);
  const d = b.clone().sub(a);
  item.scale.y = d.length();
  item.quaternion.setFromUnitVectors(up, d.normalize());
}

function surfaceTexture(width, height, paint) {
  const c = document.createElement("canvas");
  c.width = width;
  c.height = height;
  paint(c.getContext("2d"));
  const map = new T.CanvasTexture(c);
  map.colorSpace = T.SRGBColorSpace;
  return map;
}
function platform(scene) {
  const backdrop = surfaceTexture(4096, 768, (g) => {
    let seed = 61;
    const rand = () =>
      (seed = (Math.imul(1664525, seed) + 1013904223) >>> 0) / 4294967296;
    const sky = g.createLinearGradient(0, 0, 0, 768);
    sky.addColorStop(0, "#040b15");
    sky.addColorStop(0.49, "#233e55");
    sky.addColorStop(0.68, "#645473");
    sky.addColorStop(1, "#060e1b");
    g.fillStyle = sky;
    g.fillRect(0, 0, 4096, 768);
    for (let layer = 0; layer < 3; layer++) {
      for (let x = -12; x < 4096;) {
        const w = 32 + Math.floor(96 * rand()),
          h = 180 + 230 * rand() - layer * 72,
          y = 768 - h;
        g.fillStyle = ["#1d3246", "#112338", "#0b1828"][layer];
        g.fillRect(x, y, w, h);
        g.fillRect(x + 5, y - 9, w * 0.4, 9);
        if (rand() < 0.23) {
          g.fillRect(x + 12, y - 53, 3, 53);
          g.fillStyle = "#ff5872";
          g.fillRect(x + 12, y - 57, 3, 4);
        }
        for (let row = y + 9; row < 768; row += 12)
          for (let u = x + 6; u < x + w - 8; u += 10) {
            g.fillStyle = rand() < 0.75 ? "#6398b8" : "#ffb562";
            g.globalAlpha = rand() > 0.66 ? rand() * 0.68 : 0.025;
            g.fillRect(u, row, 6, 4);
          }
        g.globalAlpha = 1;
        if (rand() > 0.7) {
          g.fillStyle = rand() > 0.5 ? "#37d3ff" : "#ff5476";
          g.fillRect(x + 3, y + 3, w - 6, 2);
        }
        x += w + 2;
      }
    }
    for (let k = 0; k < 16; k++) {
      g.fillStyle = "#081525";
      g.fillRect(k * 256, 0, 5, 768);
    }
  });
  const wall = mesh(
    scene,
    new T.CylinderGeometry(11, 11, 13, 96, 1, true),
    new T.MeshBasicMaterial({ map: backdrop, side: T.BackSide }),
    0,
    3,
    0,
  );
  wall.rotation.y = 0.12;
  mesh(
    scene,
    new T.CylinderGeometry(11, 11, 0.1, 96),
    matte(0x0c1524),
    0,
    -0.091,
    0,
  );
  mesh(
    scene,
    new T.CylinderGeometry(2.36, 2.41, 0.08, 128),
    matte(0x203044, 0.32),
    0,
    -0.041,
    0,
  );
  for (let r of [1.73, 2.16, 2.27, 3.56, 7.3]) {
    const line = mesh(
      scene,
      new T.RingGeometry(r, r + (r == 2.16 ? 0.014 : 0.006), 180),
      flat(r == 2.16 ? 0x70e7da : 0x466780),
      0,
      r < 2.35 ? 0.001 : -0.039,
      0,
    );
    line.rotation.x = -Math.PI / 2;
  }
  const mark = flat(0x80a4c0);
  for (let n = 0; n < 60; n++) {
    const theta = (n * Math.PI) / 30;
    const tick = mesh(
      scene,
      new T.BoxGeometry(0.009, 0.003, n % 5 ? 0.04 : 0.108),
      mark,
      2.05 * Math.sin(theta),
      0,
      2.05 * Math.cos(theta),
    );
    tick.rotation.y = theta;
  }
  const shadow = surfaceTexture(128, 128, (g) => {
    let c = g.createRadialGradient(64, 64, 0, 64, 64, 64);
    c.addColorStop(0, "#000e");
    c.addColorStop(0.45, "#0007");
    c.addColorStop(1, "#0000");
    g.fillStyle = c;
    g.fillRect(0, 0, 128, 128);
  });
  const shadowMat = new T.MeshBasicMaterial({
    map: shadow,
    transparent: true,
    depthWrite: false,
  });
  const props = poses.map(({ prop }) => {
    if (!prop) return null;
    let [x, y, z, w, h, d] = prop;
    let base = mesh(
      scene,
      new RoundedBoxGeometry(w, h, d, 4, 0.045),
      matte(0x38475d),
      x,
      y,
      z,
    );
    mesh(
      base,
      new RoundedBoxGeometry(w + 0.002, 0.013, d + 0.002, 2, 0.006),
      flat(0x81b5cc),
      0,
      h * 0.5 - 0.078,
      0,
    );
    return base;
  });
  return { props, shadowMat };
}

// Renderer boundary. A replacement rig consumes the same world-space joint map.
function mannequin(scene, color, shadowMat) {
  const root = new T.Group();
  scene.add(root);
  const shell = matte(color, 0.27),
    joint = matte(0x192633, 0.43),
    light = flat(color),
    mask = matte(0x09101b, 0.55);
  const updates = [];
  function dot(key, r, m = joint) {
    let b = ball(root, m, r, r, r);
    updates.push((j) => b.position.copy(j[key]));
  }
  function link(start, end, a, b, m = shell) {
    let cylinder = mesh(root, new T.CylinderGeometry(b, a, 1, 20), m);
    updates.push((j) => pointAlong(cylinder, j[start], j[end]));
  }
  const head = ball(root, shell, 0.114, 0.14, 0.111);
  const face = ball(root, mask, 0.101, 0.048, 0.064);
  const stripe = ball(root, light, 0.072, 0.009, 0.021);
  const hips = ball(root, shell, 0.166, 0.113, 0.112),
    chest = ball(root, shell, 0.213, 0.123, 0.106);
  let basis = new T.Matrix4();
  updates.push((j) => {
    const forward = j.nose.clone().sub(j.head).normalize(),
      lateral = j.rightShoulder.clone().sub(j.leftShoulder).normalize();
    const vertical = j.head.clone().sub(j.neck).normalize();
    const axis = v().crossVectors(vertical, forward).normalize();
    basis.makeBasis(axis, v().crossVectors(forward, axis).normalize(), forward);
    head.position.copy(j.head);
    head.quaternion.setFromRotationMatrix(basis);
    for (let [b, z] of [
      [face, 0.062],
      [stripe, 0.116],
    ]) {
      b.quaternion.copy(head.quaternion);
      b.position.copy(j.head).addScaledVector(forward, z);
    }
    const back = j.chest.clone().sub(j.hips).normalize();
    const across = v().crossVectors(lateral, back).normalize();
    basis.makeBasis(lateral, v().crossVectors(across, lateral), across);
    hips.position.copy(j.hips);
    hips.quaternion.setFromRotationMatrix(basis);
    chest.position.copy(j.chest);
    chest.quaternion.copy(hips.quaternion);
  });
  link("hips", "spine", 0.088, 0.073, joint);
  link("spine", "chest", 0.088, 0.133);
  dot("spine", 0.088);
  link("chest", "neck", 0.065, 0.057, joint);
  link("neck", "head", 0.054, 0.047);
  for (let s of ["left", "right"]) {
    for (let [name, r, m] of [
      ["Hip", 0.076, joint],
      ["Shoulder", 0.075, joint],
      ["Elbow", 0.052, joint],
      ["Knee", 0.064, joint],
      ["Ankle", 0.05, joint],
      ["Toe", 0.039, shell],
      ["Wrist", 0.055, shell],
    ])
      dot(s + name, r, m);
    for (let [a, b, r, t] of [
      ["Shoulder", "Elbow", 0.058, 0.041],
      ["Elbow", "Wrist", 0.045, 0.033],
      ["Hip", "Knee", 0.079, 0.053],
      ["Knee", "Ankle", 0.057, 0.038],
      ["Ankle", "Toe", 0.054, 0.039],
    ])
      link(s + a, s + b, r, t);
  }
  for (const key of [
    "hips",
    "chest",
    "leftAnkle",
    "rightAnkle",
    "leftKnee",
    "rightKnee",
    "leftWrist",
    "rightWrist",
  ]) {
    const shadow = mesh(root, new T.PlaneGeometry(1, 1), shadowMat.clone());
    shadow.rotation.x = -Math.PI / 2;
    updates.push((j) => {
      const p = j[key],
        large = key === "hips" || key === "chest";
      shadow.position.set(p.x, 0.003, p.z);
      shadow.visible = large || p.y < 0.4;
      shadow.scale.setScalar(large ? 1.25 : 0.36);
      shadow.material.opacity = large ? 0.31 : 0.7 * (1 - p.y / 0.45);
    });
  }
  return (joints) => {
    for (const update of updates) update(joints);
  };
}
export function createStage(renderer, leave, createRig = mannequin) {
  const $ = (id) => document.getElementById(id);
  const player = new MotionPlayer(),
    scene = new T.Scene(),
    camera = new T.PerspectiveCamera(36, 1, 0.04, 50);
  const { clips, stopPreview } = installCues();
  let mixer,
    audible = false;
  // Spoken lines own the vocal channels until completion. Preserve the
  // sample offset across pauses while the movement track follows the rig.
  let line,
    linePose = -1,
    offset = 0,
    voiceStart = 0;
  const decoded = [];
  function stopLine(reset = true) {
    if (line) {
      offset += mixer.ctx.currentTime - voiceStart;
      line.onended = null;
      line.stop();
      line = null;
    }
    if (reset) {
      offset = 0;
      linePose = -1;
    }
  }
  function speech() {
    if (
      !audible ||
      !+$("speechLevel").value ||
      ["switch", "release", "rest"].includes(player.state)
    ) {
      stopLine();
      return;
    }
    if (player.pose !== linePose) {
      stopLine();
      linePose = player.pose;
    }
    if (player.paused) {
      stopLine(false);
      return;
    }
    if (line || offset === Infinity) return;
    const ctx = mixer.ctx;
    if (!decoded[linePose]) {
      const data = Uint8Array.from(atob(lines[linePose]), (c) =>
        c.charCodeAt(0),
      );
      const pcm = new Int16Array(data.buffer);
      const buffer = ctx.createBuffer(1, pcm.length, 24000);
      buffer.copyToChannel(
        Float32Array.from(pcm, (x) => x / 32768),
        0,
      );
      decoded[linePose] = buffer;
    }
    if (offset >= decoded[linePose].duration) {
      offset = Infinity;
      return;
    }
    mixer.stop();
    line = ctx.createBufferSource();
    line.buffer = decoded[linePose];
    line.connect(mixer.buses[3]);
    line.onended = () => {
      line = null;
      offset = Infinity;
    };
    voiceStart = ctx.currentTime;
    line.start(0, offset);
  }
  $("repeatLine").onclick = () => {
    if (!audible) $("stageSound").click();
    if (!+$("speechLevel").value) {
      $("speechLevel").value = 65;
      $("speechLevel").dispatchEvent(new Event("input"));
    }
    if (player.state === "rest" || player.state === "release") player.again();
    stopLine();
  };
  function setMixer(open) {
    if (!open) stopPreview();
    $("mixPanel").hidden = !open;
    $("mixButton").setAttribute("aria-expanded", String(open));
  }
  $("mixButton").onclick = () => setMixer($("mixPanel").hidden);
  $("closeMix").onclick = () => setMixer(false);
  scene.background = new T.Color(0x0a1728);
  scene.fog = new T.FogExp2(0x0a1929, 0.069);
  const { props, shadowMat } = platform(scene);
  const rigs = [
    createRig(scene, 0x49d6cf, shadowMat),
    createRig(scene, 0xff9956, shadowMat),
  ];
  scene.add(new T.HemisphereLight(0xd3ebff, 0x7887a2, 1.7));
  for (const [color, k, x, y, z] of [
    [0xfff4e7, 2.18, 2, 5, 3],
    [0x92dcff, 3.5, -3, 3, -3],
    [0xff9a75, 1.14, 4, 2, -1],
  ]) {
    let sun = new T.DirectionalLight(color, k);
    sun.position.set(x, y, z);
    scene.add(sun);
  }
  let orbit,
    elevation,
    scale,
    drag = null,
    active = false,
    preview = false,
    view = 0;
  const views = [
    [0.42, 0.19, 1],
    [0, 0.085, 1.02],
    [-0.94, 0.37, 0.96],
    [0.17, 1.08, 1.15],
  ];
  function selectView(i) {
    view = i;
    [orbit, elevation, scale] = views[i];
  }
  const poseButtons = poses.map((p, i) => {
    const b = document.createElement("button");
    b.textContent = p.name;
    b.onclick = () => player.change(i);
    b.title = i + 1 + " · " + p.name;
    $("poseList").appendChild(b);
    return b;
  });
  const levels = [...$("levelList").children],
    angles = [...$("viewList").children];
  levels.forEach((b, i) => (b.onclick = () => player.setLevel(i)));
  angles.forEach((b, i) => (b.onclick = () => selectView(i)));
  function speed(x) {
    player.speed = T.MathUtils.clamp(Math.round(x * 20) / 20, 0.25, 2);
    $("tempo").value = player.speed;
  }
  $("tempo").oninput = (e) => speed(+e.target.value);
  $("zoomStage").oninput = (e) => {
    scale = +e.target.value;
    view = -1;
  };
  $("seek").oninput = (e) => {
    if (player.pending !== null) player.pose = player.pending;
    if (player.state !== "loop") {
      player.again();
      player.state = "loop";
      player.weight = strengths[player.level];
    }
    player.paused = true;
    player.phase = +e.target.value;
  };
  $("runMotion").onclick = () => {
    if (player.state === "rest") {
      player.again();
      return;
    }
    if (player.state === "switch" || player.state === "enter") {
      if (player.pending !== null) player.pose = player.pending;
      player.again();
      player.state = "loop";
    }
    player.paused = !player.paused;
  };
  $("automatic").onclick = () => {
    if (player.state === "rest" || player.state === "release") player.again();
    player.auto = !player.auto;
    player.autoCycles = 0;
    if (player.auto && player.level === 0) player.level = 1;
  };
  $("variant").onclick = () => (player.variant = 1 - player.variant);
  $("contact").onclick = () => (player.hold = 1 - player.hold);
  $("swap").onclick = () => (player.swapped = !player.swapped);
  $("settle").onclick = () =>
    player.state === "rest" ? player.again() : player.finish();
  $("leaveStage").onclick = () => {
    if (active) {
      active = false;
      setMixer(false);
      drag = null;
      leave(preview);
    }
  };
  const canvas = renderer.domElement;
  canvas.addEventListener("pointerdown", (e) => {
    if (!active) return;
    setMixer(false);
    canvas.setPointerCapture(e.pointerId);
    drag = { x: e.clientX, y: e.clientY, id: e.pointerId };
  });
  canvas.addEventListener("pointermove", (e) => {
    if (!active || drag?.id !== e.pointerId) return;
    orbit -= (e.clientX - drag.x) * 0.009;
    elevation = T.MathUtils.clamp(
      elevation + (e.clientY - drag.y) * 0.007,
      0.035,
      1.42,
    );
    view = -1;
    drag.x = e.clientX;
    drag.y = e.clientY;
  });
  canvas.addEventListener("lostpointercapture", () => (drag = null));
  canvas.addEventListener(
    "wheel",
    (e) => {
      if (!active) return;
      e.preventDefault();
      speed(player.speed - Math.sign(e.deltaY) * 0.1);
    },
    { passive: false },
  );
  function key(e) {
    if (e.key !== "Escape" && $("cuePanel").contains(e.target)) return;
    if (e.key === "Escape" && !$("mixPanel").hidden) setMixer(false);
    else if (e.key === "Escape") $("leaveStage").click();
    else if (e.code === "KeyV" && !e.repeat) $("stageSound").click();
    else if (e.code === "Space") {
      e.preventDefault();
      if (!e.repeat) $("runMotion").click();
    } else if (/^[1-6]$/.test(e.key)) player.change(+e.key - 1);
    else if (e.key === "a" || e.key === "A") $("automatic").click();
    else if (e.key === "r" || e.key === "R") player.again();
    else if (e.key === "+" || e.key === "=") speed(player.speed + 0.1);
    else if (e.key === "-") speed(player.speed - 0.1);
  }
  function pressed(b, x) {
    const value = String(!!x);
    if (b.getAttribute("aria-pressed") !== value)
      b.setAttribute("aria-pressed", value);
  }
  function label(id, value) {
    if ($(id).textContent !== value) $(id).textContent = value;
  }
  function sync() {
    poseButtons.forEach((b, i) =>
      pressed(b, i === (player.pending ?? player.pose)),
    );
    levels.forEach((b, i) => pressed(b, i === player.level));
    angles.forEach((b, i) => pressed(b, i === view));
    for (let [key, val] of [
      ["automatic", player.auto],
      ["variant", player.variant],
      ["contact", player.hold],
      ["swap", player.swapped],
    ])
      pressed($(key), val);
    label(
      "runMotion",
      player.state === "rest" ? "Replay" : player.paused ? "Play" : "Pause",
    );
    label("settle", player.state === "rest" ? "Again" : "Finish");
    label("variant", player.variant ? "Motion B" : "Motion A");
    label("tempoVal", player.speed.toFixed(2) + "×");
    label("poseTitle", poses[player.pose].name);
    label(
      "phaseName",
      player.paused
        ? "Paused"
        : {
            enter: "Entry",
            switch: "Transition",
            loop: player.auto
              ? "Auto loop"
              : levels[player.level].textContent + " loop",
            release: "Release",
            rest: "Rest",
          }[player.state],
    );
    $("seek").value = player.phase;
    $("zoomStage").value = scale;
    $("cut").style.opacity = player.shade;
  }
  function render(dt) {
    player.tick(dt);
    if (audible) {
      speech();
      mixer.update(player, orbit, !!line);
    }
    sync();
    const pair = player.sample();
    rigs.forEach((paint, i) => paint(pair[i]));
    props.forEach((prop, i) => {
      if (prop) prop.visible = i === player.pose;
    });
    let w = innerWidth,
      h = innerHeight,
      rect = $("motionControls").getBoundingClientRect();
    let stack = matchMedia("(max-aspect-ratio: 1/1)").matches;
    const width = stack ? w : rect.left,
      height = stack ? rect.top : h;
    const focus = poses[player.pose].focus;
    const extent =
      player.pose === 3 || player.pose === 5
        ? 2.42
        : player.pose === 4
          ? 2.64
          : 1.98;
    const distance =
      (Math.max(
        ((player.pose === 3 ? 2.3 : 2.85) * h) / height,
        (extent * h) / width,
      ) *
        1.57) /
      scale;
    camera.aspect = w / h;
    camera.position.set(
      Math.sin(orbit) * Math.cos(elevation) * distance,
      focus + Math.sin(elevation) * distance,
      Math.cos(orbit) * Math.cos(elevation) * distance,
    );
    camera.lookAt(0, focus, 0);
    camera.updateProjectionMatrix();
    camera.projectionMatrix.elements[8] = 1 - width / w;
    camera.projectionMatrix.elements[9] =
      height / h - 1 - (stack ? 0.055 : 0.073);
    camera.projectionMatrixInverse.copy(camera.projectionMatrix).invert();
    renderer.render(scene, camera);
  }
  return {
    render,
    key,
    setSound(context) {
      if (!context) stopPreview();
      audible = !!context;
      if (audible)
        mixer ??= new StudioAudio(
          context,
          [$("voiceTeal"), $("voiceAmber"), $("foley"), $("speechLevel")],
          clips,
        );
      else {
        stopLine();
        mixer?.stop();
      }
    },
    open(isPreview) {
      preview = isPreview;
      active = true;
      player.reset();
      selectView(0);
      speed(1);
      $("leaveStage").textContent = preview ? "Back to menu" : "Mission report";
      $("motionControls").scrollTop = 0;
      sync();
    },
    pause() {
      stopPreview();
      stopLine(false);
      mixer?.stop();
      if (!player.paused && player.state !== "rest") $("runMotion").click();
    },
  };
}
