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
        for (const body of pair)
          for (const name of joints) {
            const { x, y, z } = body[name];
            // Set the lower arms on the cushion for the side-lying pose.
            const xyz =
              pose === 2
                ? [x, 0.91 - y, 0.385 + Math.max(z, -0.334)]
                : [-z, x, y];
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
