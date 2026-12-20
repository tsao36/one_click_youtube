// Keep local recordings out of the distributable game. Only a short,
// faded mono excerpt crosses the loopback bridge to the native player.
const sr = 24000;
const $ = (id) => document.getElementById(id);
const local =
  location.hostname === "127.0.0.1" && location.pathname === "/studio";
const headers = {
  "X-Night-Relay": "studio",
  "Content-Type": "application/octet-stream",
};
function pack(buffer, start, duration) {
  const from = Math.round(start * sr),
    n = Math.min(buffer.length - from, Math.round(duration * sr));
  if (!Number.isFinite(from + n) || from < 0 || n < 1200 || n > 48000)
    throw Error("Select 0.05–2 seconds inside the recording.");
  const samples = new Float32Array(n);
  for (let c = 0; c < buffer.numberOfChannels; c++) {
    const ch = buffer.getChannelData(c);
    for (let i = 0; i < n; i++)
      samples[i] += ch[from + i] / buffer.numberOfChannels;
  }
  let peak = 0;
  for (let i = 0; i < n; i++) {
    samples[i] *= Math.min(1, i / 140, (n - 1 - i) / 420);
    peak = Math.max(peak, Math.abs(samples[i]));
  }
  if (!Number.isFinite(peak) || peak < 0.0005)
    throw Error("This section is silent. Choose a different start time.");
  const bytes = new Uint8Array(4 + 2 * n);
  bytes.set([78, 82, 67, 49]); // NRC1
  const view = new DataView(bytes.buffer);
  for (let i = 0; i < n; i++)
    view.setInt16(4 + i * 2, Math.round((samples[i] / peak) * 28000), true);
  return bytes;
}
function unpack(bytes) {
  if (
    bytes.length < 2404 ||
    bytes.length > 96004 ||
    bytes.length % 2 ||
    String.fromCharCode(...bytes.subarray(0, 4)) !== "NRC1"
  )
    throw Error("Invalid saved audio.");
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  const buffer = new AudioBuffer({
    length: bytes.length / 2 - 2,
    sampleRate: sr,
    numberOfChannels: 1,
  });
  const ch = buffer.getChannelData(0);
  for (let i = 0; i < ch.length; i++)
    ch[i] = view.getInt16(4 + 2 * i, true) / 32768;
  return buffer;
}
export function installCues() {
  const clips = Array(4).fill(null);
  const group = $("cueGroup"),
    input = $("cueFile"),
    status = $("cueStatus");
  let pending = null;
  const index = () => group.selectedIndex;
  let ctx, playing;
  const listen = $("cueListen");
  const trim = () =>
    pack(pending, $("cueStart").valueAsNumber, $("cueLength").valueAsNumber);
  function stopPreview() {
    if (playing) {
      playing.onended = null;
      playing.stop();
      playing = null;
    }
    listen.textContent = "Preview clip";
  }
  listen.onclick = () => {
    if (playing) {
      stopPreview();
      return;
    }
    try {
      const clip = pending ? unpack(trim()) : clips[index()];
      if (!clip) return;
      ctx ??= new AudioContext();
      ctx.resume();
      const gain = ctx.createGain();
      gain.gain.value = 0.26;
      gain.connect(ctx.destination);
      playing = ctx.createBufferSource();
      playing.buffer = clip;
      playing.connect(gain);
      playing.onended = () => {
        playing = null;
        listen.textContent = "Preview clip";
      };
      playing.start();
      listen.textContent = "Stop preview";
    } catch (e) {
      status.textContent = e.message;
    }
  };
  $("cuePanel").ontoggle = () => {
    if (!$("cuePanel").open) stopPreview();
  };
  function update() {
    stopPreview();
    listen.disabled = !clips[index()];
    input.value = "";
    pending = null;
    $("cueTrim").hidden = true;
    const clip = clips[index()];
    status.textContent =
      (clip
        ? "Custom clip · " + clip.duration.toFixed(2) + " s. "
        : "Original sound. ") +
      (local
        ? "Changes also apply to Unreal on next launch."
        : "Session only. Open Unreal Studio.cmd to save for Unreal.");
    $("cueApply").disabled = true;
  }
  function busy(on) {
    if (on) stopPreview();
    listen.disabled = on || (!pending && !clips[index()]);
    group.disabled = input.disabled = $("cueReset").disabled = on;
    $("cueApply").disabled = on || !pending;
  }
  group.onchange = update;
  update();
  if (local) {
    busy(true);
    Promise.allSettled(
      clips.map(async (_, i) => {
        const r = await fetch("/cue/" + i, { headers });
        if (r.status === 204) return;
        if (!r.ok) throw Error();
        clips[i] = unpack(new Uint8Array(await r.arrayBuffer()));
      }),
    ).then((results) => {
      update();
      busy(false);
      if (results.some((r) => r.status === "rejected"))
        status.textContent =
          "Some saved sounds were unavailable. Using defaults for those slots.";
    });
  }
  input.onchange = async () => {
    const file = input.files[0];
    if (!file) return;
    busy(true);
    pending = null;
    $("cueTrim").hidden = true;
    try {
      if (!/\.(mp3|wav)$/i.test(file.name) || file.size > 24 * 1024 * 1024)
        throw Error("Choose a WAV or MP3 under 24 MB.");
      const decoder = new OfflineAudioContext(1, 1, sr);
      const decoded = await decoder.decodeAudioData(await file.arrayBuffer());
      if (decoded.length < 1200)
        throw Error("Choose a clip at least 0.05 s long.");
      pending = decoded;
      $("cueStart").max = (decoded.duration - 0.05).toFixed(2);
      $("cueStart").value = 0;
      $("cueLength").value = Math.min(
        index() < 2 ? 0.65 : 0.35,
        decoded.duration,
      ).toFixed(2);
      $("cueTrim").hidden = false;
      status.textContent =
        decoded.duration.toFixed(2) +
        " s available. Select a short cue, then use the clip.";
    } catch (e) {
      status.textContent =
        e.name === "Error"
          ? e.message
          : "Cannot decode that recording. Try another WAV or MP3.";
      input.value = "";
    } finally {
      busy(false);
    }
  };
  async function apply(reset) {
    busy(true);
    try {
      const i = index(),
        bytes = reset ? new TextEncoder().encode("NONE") : trim();
      const clip = reset ? null : unpack(bytes);
      if (local) {
        const result = await fetch("/cue/" + i, {
          headers,
          method: "POST",
          body: bytes,
        });
        if (!result.ok) throw Error("Save failed. Reopen Unreal Studio.cmd.");
      }
      clips[i] = clip;
      update();
      if (!reset && $("stageSound").getAttribute("aria-pressed") !== "true")
        $("stageSound").click();
    } catch (e) {
      status.textContent = e.message;
    } finally {
      busy(false);
    }
  }
  $("cueApply").onclick = () => apply(false);
  $("cueReset").onclick = () => apply(true);
  return { clips, stopPreview };
}
