// Verify the actual little-endian data read by ARelayPawn::LoadDuet.
const fs = require("node:fs");
const path = require("node:path");
const assert = require("node:assert/strict");
const root = path.resolve(process.argv[2] || "Unreal", "Content/Relay");
const read = (name) => fs.readFileSync(path.join(root, name));
const b = read("Duet3D.bin");
assert.equal(b.toString("ascii", 0, 4), "NRD1");
let at = 4;
function number() {
  const n = b.readFloatLE(at);
  at += 4;
  assert(Number.isFinite(n) && Math.abs(n) < 400);
  return n;
}
for (let pose = 0; pose < 7; pose++) {
  const beat = number(),
    impact = number(),
    tone = number(),
    delay = number();
  assert(beat > 0 && beat + delay < 1 && impact > 0 && tone > 0);
  const variants = [];
  for (let layer = 0; layer < 6; layer++) {
    const start = at;
    let movement = [0, 0];
    const prev = [];
    for (let frame = 0; frame < 64; frame++) {
      for (let id = 0; id < 2; id++) {
        for (let joint = 0; joint < 20; joint++) {
          const pos = [number(), number(), number()];
          assert(pos[2] >= 0);
          const key = id * 20 + joint;
          if (frame) {
            const d = Math.hypot(...pos.map((v, i) => v - prev[key][i]));
            movement[id] += d;
            assert(
              d < 12,
              "Check joint discontinuity, pose " + pose + " joint " + joint,
            );
          }
          const lengths = {
            7: 45.5,
            8: 44.6,
            11: 32.6,
            12: 30.5,
            14: 45.5,
            15: 44.6,
            18: 32.6,
            19: 30.5,
          };
          if (lengths[joint]) {
            const length = Math.hypot(
              ...pos.map((v, i) => v - prev[key - 1][i]),
            );
            assert(
              Math.abs(length - lengths[joint]) < 0.001,
              "Limb length mismatch " + pose + " / " + joint,
            );
          }
          if (pose === 2 && joint === (id ? 14 : 7))
            assert(pos[2] < 8.5, "Lower knee above cushion");
          prev[key] = pos;
        }
      }
    }
    assert(movement.every((d) => d > 0));
    variants.push(b.subarray(start, at));
  }
  assert(
    !variants[2].equals(variants[5]),
    "A and B are identical in pose " + pose,
  );
}
for (let i = 0; i < 66; i++) {
  const n = b.readUInt32LE(at);
  at += 4;
  assert(n > 0 && n <= 96000 && n % 2 === 0);
  let peak = 0;
  for (let j = 0; j < n; j += 2)
    peak = Math.max(peak, Math.abs(b.readInt16LE(at + j)));
  assert(peak > 150 && peak < 32767);
  at += n;
}
assert.equal(at, b.length);
const lines = require("./dialogue.json");
assert.equal(lines.length, 6);
for (const [i, id] of [5, 1, 0, 3, 7, 4, 2].entries()) {
  const wav = read("Voice" + id + ".wav");
  assert.equal(wav.readUInt16LE(22), 1);
  assert.equal(wav.readUInt32LE(24), 24000);
  assert.equal(wav.readUInt16LE(34), 16);
  const audio = wav.subarray(wav.indexOf("data") + 8);
  assert(audio.length > 48000 && audio.some((v) => v));
  if (i < 6) assert.equal(audio.equals(Buffer.from(lines[i], "base64")), true);
}
console.log(
  "7 poses, 42 loops, 2,688 frames, 66 cues and 7 dialogue files passed.",
);
