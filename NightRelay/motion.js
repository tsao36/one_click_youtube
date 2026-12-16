import { Vector3, MathUtils } from "three";

const v = (x, y, z = 0) => new Vector3(x, y, z);
const { sin, cos, sqrt, PI } = Math;
const { clamp, lerp } = MathUtils;
export const poses = [
  { name: "Hand hold", focus: 1, prop: null },
  { name: "Embrace", focus: 0.98, prop: null },
  { name: "Seated", focus: 0.82, prop: [-0.275, 0.204, 0, 0.57, 0.408, 0.54] },
  { name: "Reclined", focus: 0.47, prop: null },
  { name: "Supported", focus: 0.91, prop: [0.92, 0.38, 0, 0.38, 0.76, 0.95] },
  { name: "Kneeling", focus: 0.62, prop: null },
];
export const strengths = [0.06, 0.42, 0.77, 1];
const rates = [0.18, 0.52, 0.87, 1.23];

// Project the bend direction into the plane normal to the endpoint axis.
// Endpoints outside reach are clamped so the limbs retain constant lengths.
function chain(origin, target, pole, a, b) {
  const axis = target.clone().sub(origin);
  const length = axis.length();
  if (length < 1e-7) axis.set(1, 0, 0);
  else axis.divideScalar(length);
  const d = clamp(length, Math.abs(a - b) + 0.00001, a + b - 0.00001);
  const x = (a * a - b * b + d * d) / (2 * d);
  pole.addScaledVector(axis, -pole.dot(axis));
  if (pole.lengthSq() < 1e-7)
    pole.crossVectors(axis, Math.abs(axis.x) < 0.8 ? v(1, 0) : v(0, 1));
  const mid = origin
    .clone()
    .addScaledVector(axis, x)
    .addScaledVector(pole.normalize(), sqrt(Math.max(0, a * a - x * x)));
  return [mid, origin.clone().addScaledVector(axis, d)];
}

function torso(x, y, z, d, lean, nod, sway) {
  const hips = v(x, y, z),
    up = v(d * sin(lean), cos(lean), sway).normalize();
  const forward = v(d * cos(lean), -sin(lean));
  const spine = hips
    .clone()
    .addScaledVector(up, 0.23)
    .addScaledVector(forward, -0.014);
  const chest = hips.clone().addScaledVector(up, 0.53);
  const neck = chest.clone().addScaledVector(up, 0.112);
  const head = neck
    .clone()
    .addScaledVector(up, 0.147 * cos(nod))
    .addScaledVector(forward, 0.147 * sin(nod));
  return {
    d,
    up,
    forward,
    j: {
      hips,
      spine,
      chest,
      neck,
      head,
      nose: head
        .clone()
        .addScaledVector(forward, 0.112 * cos(nod))
        .addScaledVector(up, -0.112 * sin(nod)),
    },
  };
}
function side(p, s, span) {
  return p.clone().add(v(0, 0, s * span));
}
function leg(r, s, target, kneeDir, folded = false) {
  const k = s * r.d === -1 ? "left" : "right",
    j = r.j;
  let hip = (j[k + "Hip"] = side(j.hips, s, 0.106));
  let [knee, ankle] = chain(hip, target, kneeDir, 0.455, 0.446);
  j[k + "Knee"] = knee;
  j[k + "Ankle"] = ankle;
  j[k + "Toe"] = ankle
    .clone()
    .add(v((folded ? -0.16 : 0.16) * r.d, -0.038, 0.03 * s));
}
function arm(r, s, target, pole) {
  const k = s * r.d === -1 ? "left" : "right",
    j = r.j;
  let shoulder = (j[k + "Shoulder"] = side(j.chest, s, 0.19));
  [j[k + "Elbow"], j[k + "Wrist"]] = chain(
    shoulder,
    target,
    pole,
    0.326,
    0.305,
  );
}

// Adult, anonymous two-person poses. Positive X runs across the stage.
// All targets are world-space metres. Both performers use a single phase.
export function samplePair(index, cycle, weight, variant = 0, contact = 0) {
  const p = cycle * 2 * PI,
    q = sin(p + 0.16 * sin(p)),
    h = sin(p - 0.38);
  const drive = weight * q,
    back = weight * h;
  const drift = weight * cos(p) * 0.038 * (variant ? 1.7 : 1);
  const lift = 0.009 * sin(p + 0.72);
  let a, b;
  switch (index) {
    case 0:
      a = torso(
        -0.475 + 0.033 * drive,
        0.92 + 0.014 * back,
        drift,
        1,
        0.055 + 0.037 * back,
        0.08,
        drift,
      );
      b = torso(
        0.475 - 0.033 * back,
        0.905 - 0.014 * drive,
        drift,
        -1,
        0.052 + 0.04 * drive,
        0.07,
        -drift,
      );
      break;
    case 1: {
      let gap = 0.315 - 0.067 * drive;
      const lean = (gap - 0.308) * 0.65 + contact * 0.028;
      a = torso(
        -gap * 0.52,
        0.902 + 0.036 * back,
        drift,
        1,
        lean,
        0.055 + 0.12 * contact,
        0.032,
      );
      b = torso(
        gap * 0.48,
        0.881 + 0.033 * drive,
        drift,
        -1,
        lean,
        0.06 + 0.12 * contact,
        -0.032,
      );
      break;
    }
    case 2:
      a = torso(
        -0.13,
        0.523 + 0.012 * drive,
        0,
        1,
        -0.222 + 0.058 * back + 0.062 * contact,
        0.16,
        drift,
      );
      b = torso(
        0.081 - 0.038 * drive,
        0.737 - 0.074 * back,
        drift,
        -1,
        0.064 + 0.04 * drive + 0.05 * contact,
        0.09,
        -drift * 0.4,
      );
      break;
    case 3:
      a = torso(
        -0.098 + 0.021 * back,
        0.13 + 0.021 * drive,
        0,
        1,
        -1.55 + 0.043 * contact,
        0.14,
        drift * 0.3,
      );
      b = torso(
        0.038 - 0.065 * drive,
        0.512 + 0.008 * back,
        drift * 0.34,
        -1,
        1.36 + 0.085 * back + 0.11 * contact,
        0.24,
        drift * 0.6,
      );
      break;
    case 4:
      a = torso(
        -0.196 + 0.089 * drive,
        0.89 + 0.036 * back,
        drift,
        1,
        0.285 + 0.12 * back + 0.11 * contact,
        0.033,
        -drift * 0.7,
      );
      b = torso(
        0.102 + 0.035 * back,
        0.872 + 0.021 * drive,
        drift * 0.6,
        1,
        1.02 - 0.08 * drive,
        0.06,
        drift,
      );
      break;
    case 5:
      a = torso(
        -0.217 + 0.082 * drive,
        0.517 + 0.007 * back,
        drift * 0.6,
        1,
        0.345 + 0.14 * back + 0.18 * contact,
        0.16,
        drift,
      );
      b = torso(
        0.115 + 0.034 * back,
        0.516 + 0.007 * drive,
        0,
        1,
        1.47 - 0.103 * back - 0.08 * contact,
        -0.34,
        drift,
      );
      break;
  }
  // Keep helmet clearance when the upper-body contact blend is high.
  const delta = b.j.head.clone().sub(a.j.head);
  const separation = delta.length();
  if (separation < 0.264) {
    delta.normalize().multiplyScalar((0.264 - separation) * 0.5);
    for (const name of ["head", "nose", "neck"]) {
      a.j[name].sub(delta);
      b.j[name].add(delta);
    }
  }
  for (const s of [-1, 1]) {
    let down = v(-0.22, -1, s * 0.5),
      downB = v(0.22, -1, s * 0.55);
    const across = (who, amount, width) =>
      side(who.j.hips, s, width).lerp(side(who.j.chest, s, width), amount);
    const stand = (r, x, width) =>
      leg(r, s, v(x, 0.081, s * width), v(r.d, 0, s * 0.31));
    const fold = (r, x, width) =>
      leg(r, s, v(x, 0.079, s * width), v(0, -1, s * 0.24), true);
    switch (index) {
      case 0: {
        stand(a, -0.487 + s * 0.065, 0.18);
        stand(b, 0.487 + s * 0.065, 0.18);
        let target = v(
          0,
          1.16 +
            0.09 * drive +
            s * 0.08 * back +
            variant * 0.26 +
            contact * 0.095,
          0.247 * s + drift,
        );
        arm(a, s, target.clone().add(v(-0.052, 0)), down);
        arm(b, s, target.clone().add(v(0.052, 0)), downB);
        break;
      }
      case 1:
        leg(a, s, v(-0.27 + s * 0.045, 0.081, s * 0.304), v(0.72, 0, s * 1.32));
        leg(b, s, v(0.24 + s * 0.045, 0.081, s * 0.122), v(-1, 0, -s * 0.08));
        arm(
          a,
          s,
          across(b, 0.34 + variant * 0.22 + 0.045 * drive, 0.163).add(
            v(0.077, 0),
          ),
          v(-0.4, -1, s * 1.3),
        );
        arm(
          b,
          s,
          across(a, 0.89 + 0.13 * contact, 0.183).add(v(-0.065, lift)),
          v(0.25, -0.7, s * 1.05),
        );
        break;
      case 2:
        stand(a, 0.381, 0.175);
        stand(b, -0.079, 0.396);
        arm(a, s, across(b, 0.17 + 0.24 * variant, 0.167), v(-1, -0.5, s));
        arm(
          b,
          s,
          across(a, 0.95 - 0.17 * variant, 0.214).add(v(-0.043, lift)),
          v(0.2, -1, s * 0.63),
        );
        break;
      case 3:
        leg(a, s, v(0.459, 0.082, s * 0.393), v(0, 1, s * 0.56));
        fold(b, 0.425, 0.207);
        arm(a, s, across(b, 0.36 + variant * 0.27, 0.186), v(0, 0.08, s * 1.4));
        arm(
          b,
          s,
          v(-0.628 + 0.1 * variant, 0.074, s * 0.278),
          v(1, 0, s * 0.84),
        );
        break;
      case 4:
        stand(a, -0.271 + s * 0.094, 0.291);
        stand(b, 0.12 + s * 0.074, 0.138);
        arm(a, s, across(b, 0.08 + 0.31 * variant, 0.16), down);
        arm(
          b,
          s,
          v(0.896 + s * 0.04, 0.82, s * (0.257 + 0.096 * variant)),
          v(-0.55, -0.24, s),
        );
        break;
      case 5:
        fold(a, -0.609, 0.322);
        fold(b, -0.285, 0.135);
        arm(a, s, across(b, 0.1 + 0.29 * variant, 0.17), down);
        arm(
          b,
          s,
          v(0.737 + s * 0.034, 0.071, s * (0.237 + 0.109 * variant)),
          v(-0.64, -0.22, s),
        );
        break;
    }
  }
  return [a.j, b.j];
}

export class MotionPlayer {
  constructor() {
    this.reset();
  }
  reset() {
    this.pose = 0;
    this.phase = 0;
    this.level = 1;
    this.speed = 1;
    this.paused = false;
    this.rate = rates[1];
    this.auto = false;
    this.autoCycles = 0;
    this.weight = strengths[1];
    this.variant = 0;
    this.hold = 0;
    this.mix = 0;
    this.reach = 0;
    this.state = "enter";
    this.timer = 0;
    this.pending = null;
    this.swapped = false;
  }
  change(index) {
    if (!Number.isInteger(index) || !poses[index]) return;
    if (index === this.pose && this.pending === null) return;
    this.pending = index;
    this.state = "switch";
    this.timer = 0;
    this.paused = false;
  }
  setLevel(i) {
    this.auto = false;
    this.level = clamp(i, 0, 3);
    this.autoCycles = 0;
    if (this.state === "rest" || this.state === "release") this.again();
    if (this.paused) this.weight = strengths[this.level];
  }
  finish() {
    this.state = "release";
    this.timer = 0;
    this.auto = false;
    this.hold = 0;
    this.paused = false;
    this.pending = null;
  }
  again() {
    this.state = "enter";
    this.phase = 0;
    this.timer = 0;
    this.autoCycles = 0;
    this.paused = false;
    this.pending = null;
  }
  get shade() {
    if (this.state === "switch") return clamp(this.timer / 0.18, 0, 1);
    if (this.state === "enter") return 1 - clamp(this.timer / 0.3, 0, 1);
    return 0;
  }
  tick(dt) {
    if (this.paused) {
      this.mix = this.variant;
      this.reach = this.hold;
      return;
    }
    this.timer += dt;
    if (this.state === "switch" && this.timer >= 0.18) {
      this.pose = this.pending;
      this.again();
    }
    if (this.state === "enter" && this.timer > 0.35) this.state = "loop";
    if (this.state === "release" && this.timer > 0.95) this.state = "rest";
    const ending = this.state === "release" || this.state === "rest";
    const smooth = (a, b, rate) => MathUtils.damp(a, b, rate, dt);
    this.mix = smooth(this.mix, this.variant, 7);
    this.reach = smooth(this.reach, this.hold, 6);
    this.weight = smooth(this.weight, ending ? 0 : strengths[this.level], 5.5);
    if (this.state === "rest") {
      this.weight = 0;
      return;
    }
    const prev = this.phase;
    this.rate = smooth(
      this.rate,
      ending ? lerp(0.04, 0.52, this.weight) : rates[this.level],
      6,
    );
    this.phase = (this.phase + dt * this.speed * this.rate) % 1;
    if (
      this.auto &&
      this.state === "loop" &&
      this.phase < prev &&
      ++this.autoCycles >= 3
    ) {
      this.autoCycles = 0;
      if (this.level === 3) this.finish();
      else this.level++;
    }
  }
  sample() {
    const result = samplePair(
      this.pose,
      this.phase,
      this.weight,
      this.mix,
      this.reach,
    );
    return this.swapped ? result.reverse() : result;
  }
}
