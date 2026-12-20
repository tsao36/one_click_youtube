// Short mono cues at a fixed sample rate. Motion controls the cue times, while
// vocal pitch and articulation stay independent of the playback multiplier.
const sr = 24000;
const tau = Math.PI * 2;
const noise = () => Math.random() * 2 - 1;
const clamp = (x) => Math.max(0, Math.min(1, x));

function resonator(width) {
  const radius = Math.exp((-Math.PI * width) / sr);
  let y1 = 0,
    y2 = 0,
    coefficient,
    scale;
  return (x, hz) => {
    if (hz !== undefined) {
      const angle = (tau * hz) / sr;
      coefficient = 2 * radius * Math.cos(angle);
      scale = (1 - radius) * Math.sin(angle);
    }
    const y = scale * x + coefficient * y1 - radius * radius * y2;
    y2 = y1;
    y1 = y;
    return y;
  };
}

function synth(context, seconds, sample) {
  const buffer = context.createBuffer(1, Math.ceil(sr * seconds), sr);
  const pcm = buffer.getChannelData(0);
  let peak = 0.001;
  for (let i = 0; i < pcm.length; i++) {
    const u = i / pcm.length;
    pcm[i] =
      sample(i, u, i / sr) * clamp(i / 140) * clamp((pcm.length - 1 - i) / 450);
    peak = Math.max(peak, Math.abs(pcm[i]));
  }
  for (let i = 0; i < pcm.length; i++) pcm[i] /= peak;
  return buffer;
}

// A breathy glottal pulse, aspiration and a changing vocal tract. Vary the
// onset, vowel opening, bend and pitch slightly with every breath.
export function vocal(context, id, duration, energy, tone, inhale) {
  const f0 = (id ? 198 : 119) * (1 + 0.095 * energy + 0.105 * noise());
  const lengthScale = id ? 1.09 : 0.95;
  const [first, second, third, air] = [115, 170, 260, 850].map(resonator);
  const lift = 0.078 + 0.11 * noise(),
    opening = 0.88 + 0.24 * noise();
  const attack = 0.16 + 0.095 * noise(),
    flutter = Math.random() * tau;
  const closing = 0.52 + 0.19 * noise(),
    fall = 0.14 + 0.11 * noise();
  const airy = 0.62 + 0.31 * noise(),
    tilt = noise() * 0.12;
  let clock = 0,
    drift = 0,
    previous = 0,
    jitter = 0,
    aspiration = 0;
  return synth(context, duration, (i, u, t) => {
    const envelope = Math.sin(Math.PI * Math.pow(u, inhale ? 1.32 : 0.72));
    const shape =
      clamp((u - attack * 0.55) * 8) * clamp((closing + 0.23 - u) * 4);
    const open = opening * (0.45 + 0.55 * shape) * (0.6 + 0.4 * energy);
    const update = i % 24 === 0;
    if (update) drift = 0.93 * drift + noise() * 0.006;
    const bend = lift * Math.sin(tau * (0.7 * u + tilt)) - fall * u;
    clock +=
      (f0 *
        (1 +
          bend +
          drift +
          jitter +
          0.012 * Math.sin(tau * 5.1 * t + flutter))) /
      sr;
    if (clock >= 1) {
      clock -= 1;
      jitter = 0.014 * noise();
    }
    const flow =
      clock < 0.51
        ? 0.5 - 0.5 * Math.cos((Math.PI * clock) / 0.51)
        : clock < 0.67
          ? 0.5 + 0.5 * Math.cos((Math.PI * (clock - 0.51)) / 0.16)
          : 0;
    const pulse = ((flow - previous) * sr) / (f0 * 4);
    previous = flow;
    const random = noise();
    aspiration = 0.5 * aspiration + 0.5 * random;
    const breath = aspiration * (0.66 + flow * 0.38);
    const voiced = tone * shape * (1 - 0.61 * airy);
    const source = pulse * voiced + breath * (1.02 + 0.38 * airy);
    const a = first(
      source,
      update ? lengthScale * (365 + 392 * open) : undefined,
    );
    const b = second(
      source,
      update
        ? lengthScale * (1330 + 210 * open + 135 * u + 710 * tilt)
        : undefined,
    );
    const c = third(
      source,
      update ? lengthScale * (2490 + 260 * open) : undefined,
    );
    const hiss = air(random, update ? 3580 + 500 * envelope : undefined);
    return (
      envelope *
      (1 + 0.045 * Math.sin(39 * t + flutter)) *
      (a +
        0.68 * b +
        0.29 * c +
        (inhale ? 0.19 : 0.11) * hiss +
        0.041 * voiced * pulse)
    );
  });
}

export function movement(context, kind, pose, energy) {
  const hit = kind === "contact";
  const low = resonator(hit ? 132 : 420),
    high = resonator(hit ? 590 : 1070);
  const pitch = [238, 187, 105, 87, 146, 115][pose] * (1 + noise() * 0.09);
  const length = (hit ? 0.16 : 0.33) * (1.18 - 0.35 * energy);
  return synth(context, length, (i, u, t) => {
    const x = noise(),
      init = i === 0;
    const body = low(x, init ? (hit ? pitch * 1.9 : 640) : undefined);
    const edge = high(x, init ? (hit ? 1820 : 2270) : undefined);
    if (hit) {
      const thud = Math.sin(
        tau * pitch * (t + 0.003 * (1 - Math.exp(-180 * t))),
      );
      return Math.exp(-6 * u) * (body + 0.22 * edge + 0.059 * thud);
    }
    const nap = 0.7 + 0.16 * Math.sin(47 * u) + 0.09 * Math.sin(72 * u);
    return Math.sin(Math.PI * u) ** 2 * nap * (body + 0.39 * edge);
  });
}

// Contact phase, contact gain, vocal intensity, response delay.
export const profiles = [
  [0.245, 0.12, 0.27, 0.43],
  [0.225, 0.27, 0.55, 0.37],
  [0.305, 0.68, 0.86, 0.43],
  [0.23, 0.55, 0.93, 0.46],
  [0.195, 0.86, 0.85, 0.4],
  [0.21, 0.72, 0.95, 0.44],
];

export class StudioAudio {
  constructor(context, controls, clips = []) {
    this.clips = clips;
    this.ctx = context;
    this.live = new Set();
    this.controls = controls;
    this.buses = controls.map((control) => {
      const gain = context.createGain();
      gain.gain.value = Number(control.value) / 100;
      gain.connect(context.destination);
      control.oninput = () => {
        const now = context.currentTime;
        const param = gain.gain;
        param.cancelScheduledValues(now);
        param.setValueAtTime(param.value, now);
        param.linearRampToValueAtTime(Number(control.value) / 100, now + 0.014);
      };
      return gain;
    });
    this.stop();
  }
  stop() {
    const now = this.ctx.currentTime;
    for (const { source, gain } of this.live) {
      gain.gain.setTargetAtTime(0, now, 0.005);
      source.stop(now + 0.03);
    }
    this.live.clear();
    this.last = null;
    this.ready = [0, 0];
    this.count = 0;
  }
  play(buffer, bus, volume, pan) {
    const source = this.ctx.createBufferSource(),
      gain = this.ctx.createGain();
    const stereo = this.ctx.createStereoPanner();
    stereo.pan.value = pan;
    source.buffer = buffer;
    gain.gain.value = volume;
    source.connect(gain).connect(stereo).connect(this.buses[bus]);
    const note = { source, gain };
    this.live.add(note);
    source.onended = () => this.live.delete(note);
    source.start();
  }
  update(p, azimuth, speaking = false) {
    if (p.paused || p.state === "switch" || p.state === "rest") {
      if (this.last) this.stop();
      return;
    }
    const [beat, impact, character, delay] = profiles[p.pose];
    const energy = clamp(p.weight * (0.84 + 0.16 * p.speed));
    const pace = p.speed * p.rate;
    const pan = Math.cos(azimuth) * 0.28;
    const voice = (side, inhale = false, release = false) => {
      if (speaking) return;
      const id = p.swapped ? 1 - side : side;
      if (Number(this.controls[id].value) === 0) return;
      if (this.ctx.currentTime < this.ready[id] && !release) return;
      const duration = release
        ? 0.86
        : Math.max(
            0.24,
            Math.min(
              inhale ? 0.55 : 0.94,
              (inhale ? 0.27 : side ? 0.56 : 0.44) / pace,
            ),
          ) *
          (1 + 0.21 * noise());
      const tone = inhale
        ? 0
        : character *
          (0.32 + energy * 0.79 + p.reach * 0.16) *
          (side ? 1 : 0.68);
      const volume =
        (inhale ? 0.073 : 0.162) *
        (side ? 1 : 0.86) *
        (0.72 + 0.46 * energy) *
        (1 + 0.12 * noise());
      const sound =
        this.clips[id] ?? vocal(this.ctx, id, duration, energy, tone, inhale);
      this.play(sound, id, volume, side ? pan : -pan);
      this.ready[id] = this.ctx.currentTime + sound.duration + 0.045;
    };
    const foley = (kind, gain) => {
      if (Number(this.controls[2].value) === 0) return;
      this.play(
        this.clips[kind === "cloth" ? 2 : 3] ??
          movement(this.ctx, kind, p.pose, energy),
        2,
        gain * (0.4 + 0.66 * energy) * (1 + 0.12 * noise()),
        pan * 0.26 * noise(),
      );
    };
    if (
      this.last &&
      (this.last.pose !== p.pose ||
        this.last.swapped !== p.swapped ||
        p.timer < this.last.timer ||
        (p.state !== this.last.state && p.state === "release"))
    )
      this.stop();
    const prev = this.last;
    this.last = {
      pose: p.pose,
      phase: p.phase,
      timer: p.timer,
      state: p.state,
      swapped: p.swapped,
      variant: p.variant,
      hold: p.hold,
    };
    if (!prev) {
      if (p.state === "release") {
        voice(1, false, true);
        foley("cloth", 0.075);
      } else {
        voice(0, true);
        foley("cloth", 0.071);
      }
      return;
    }
    if (p.state === "release") return;
    const crossed = (mark) =>
      prev.phase <= p.phase
        ? prev.phase < mark && mark <= p.phase
        : mark > prev.phase || mark <= p.phase;
    if (p.phase < prev.phase) this.count++;
    if (crossed(beat)) {
      foley("contact", 0.255 * impact);
      voice(1, this.count % 5 === 3);
    }
    if (crossed(beat + delay)) {
      foley("cloth", 0.058 + 0.029 * p.mix);
      voice(0, this.count % 3 !== 2);
    }
    if (crossed(0.91) && pace < 0.8) voice(1, true);
    if (p.variant !== prev.variant || p.hold !== prev.hold)
      foley("cloth", 0.08);
  }
}
