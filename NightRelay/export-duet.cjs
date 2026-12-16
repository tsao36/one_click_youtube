// Bake only Night Relay's original trajectories and synthesized mono sounds.
const fs = require("node:fs"),
  path = require("node:path"),
  assert = require("node:assert/strict");
const { buildSync } = require("esbuild");
const target = path.resolve(process.argv[2] || "D:/NightRelaySetup/NightRelay");
assert(
  fs.existsSync(path.join(target, "NightRelay.uproject")),
  "Pass the NightRelay Unreal project folder",
);
const { outputFiles } = buildSync({
  stdin: {
    contents:
      'export {samplePair} from "./motion.js";export {vocal,movement,profiles} from "./studio-audio.js"',
    resolveDir: __dirname,
  },
  platform: "node",
  bundle: true,
  write: false,
});
const mod = {};
new Function("module", outputFiles[0].text)(mod);
const { samplePair, vocal, movement, profiles } = mod.exports;
const joints = [
  "hips",
  "spine",
  "chest",
  "neck",
  "head",
  "nose",
  ...["left", "right"].flatMap((s) =>
    ["Hip", "Knee", "Ankle", "Toe", "Shoulder", "Elbow", "Wrist"].map(
      (k) => s + k,
    ),
  ),
];
const order = [2, 1, 1, 3, 5, 4, 0],
  steps = 64;
// In the side-lying variant the lower hip, shoulder and elbow rest on the
// stage. Solve the limbs in the stage plane so standing foot spacing does
// not become vertical separation after the torso is rolled onto its side.
function sideLying(pair, cycle, amplitude, alt) {
  const wave = amplitude * Math.sin(2 * Math.PI * cycle);
  const V = require("three").Vector3;
  for (const [i, j] of pair.entries()) {
    const d = i ? -1 : 1;
    const point = (x, y, z) => new V(d * x, y, z);
    for (const key of ["hips", "spine", "chest", "neck", "head", "nose"]) {
      const p = j[key];
      const h = {
        hips: 0.18,
        spine: 0.196,
        chest: 0.242,
        neck: 0.24,
        head: 0.231,
        nose: 0.224,
      }[key];
      j[key] = new V(
        p.x - d * (key === "hips" ? 0.056 : 0.018),
        0.91 - p.y,
        h + 0.004 * wave,
      );
    }
    for (const upper of [false, true]) {
      const s = upper ? 1 : -1;
      const k = s * d === -1 ? "left" : "right";
      const hip = (j[k + "Hip"] = j.hips.clone().add(new V(0, 0, s * 0.106)));
      // Rest the upper leg against the lower one. Stagger the knees.
      const bend =
        (upper ? 0.235 : 0.128) + (i ? -0.055 : 0.016) + wave * 0.017;
      const knee = (j[k + "Knee"] = hip
        .clone()
        .add(
          point(Math.sin(bend), Math.cos(bend), upper ? -0.17 : 0).setLength(
            0.455,
          ),
        ));
      const ankle = (j[k + "Ankle"] = knee
        .clone()
        .add(
          point(upper ? -0.45 : -0.18, 1, upper ? -0.072 : 0).setLength(0.446),
        ));
      j[k + "Toe"] = ankle.clone().add(point(0.144, 0.074, -0.018));
      const shoulder = (j[k + "Shoulder"] = j.chest
        .clone()
        .add(new V(0, 0, s * 0.183)));
      if (!upper) {
        const elbow = (j[k + "Elbow"] = shoulder
          .clone()
          .add(point(0.34, 1, 0).setLength(0.326)));
        j[k + "Wrist"] = elbow
          .clone()
          .add(point(0.14, 1, 0.04).setLength(0.305));
      } else {
        const target = point(
          0.205,
          i ? -0.047 - alt * 0.067 : -0.38 + alt * 0.1,
          0.36 + 0.013 * wave,
        );
        // Two-link triangle. The elbow bends away from the other body.
        const axis = target.clone().sub(shoulder),
          len = axis.length();
        const x = (len * len + 0.326 ** 2 - 0.305 ** 2) / (2 * len);
        axis.normalize();
        const pole = point(0, i ? -0.6 : 1, 1);
        pole.addScaledVector(axis, -pole.dot(axis)).normalize();
        j[k + "Elbow"] = shoulder
          .clone()
          .addScaledVector(axis, x)
          .addScaledVector(pole, Math.sqrt(0.326 ** 2 - x * x));
        j[k + "Wrist"] = target;
      }
    }
  }
}
const data = [];
for (const [pose, k] of order.entries()) {
  data.push(...profiles[k]);
  for (const alt of [0, 1])
    for (const amplitude of [0.06, 0.55, 1])
      for (let i = 0; i < steps; i++) {
        const pair = samplePair(
          k,
          i / steps,
          amplitude,
          alt,
          pose === 1 ? 1 : alt,
        );
        if (pose === 2) sideLying(pair, i / steps, amplitude, alt);
        for (const body of pair)
          for (const name of joints) {
            const { x, y, z } = body[name];
            const xyz = pose === 2 ? [x, y, z] : [-z, x, y];
            assert(
              xyz.every((n) => Number.isFinite(n) && Math.abs(n) < 3) &&
                xyz[2] > -0.001,
            );
            data.push(...xyz.map((n) => 100 * n));
          }
      }
}
const files = [Buffer.from("NRD1"), Buffer.from(new Float32Array(data).buffer)];
let seed = 49057;
Math.random = () =>
  (seed = (Math.imul(1664525, seed) + 1013904223) >>> 0) / 4294967296;
const ctx = {
  createBuffer: (_, len) => {
    const pcm = new Float32Array(len);
    return { getChannelData: () => pcm };
  },
};
function cue(b) {
  const pcm = Int16Array.from(b.getChannelData(0), (x) =>
    Math.round(28000 * x),
  );
  files.push(
    Buffer.from(new Uint32Array([pcm.byteLength]).buffer),
    Buffer.from(pcm.buffer),
  );
}
for (let id = 0; id < 2; id++)
  for (let level = 0; level < 4; level++)
    for (let variation = 0; variation < 3; variation++) {
      const energy = [0.14, 0.34, 0.66, 0.95][level];
      cue(
        vocal(
          ctx,
          id,
          [0.39, 0.72, 0.48, 0.31][level] * (0.92 + variation * 0.08),
          energy,
          energy,
          level === 0,
        ),
      );
    }
for (let pose of order)
  for (let type of ["cloth", "contact"])
    for (let variation = 0; variation < 3; variation++)
      cue(movement(ctx, type, pose, 0.32 + variation * 0.3));
const bytes = Buffer.concat(files);
fs.writeFileSync(path.join(target, "Content/Relay/Duet3D.bin"), bytes);
console.log(
  "Night Relay duet data",
  order.length,
  "poses,",
  joints.length,
  "joints per actor,",
  bytes.length,
  "bytes",
);
