const { chromium } = require("playwright-core");
const { pathToFileURL } = require("node:url");
const { resolve } = require("node:path");
const assert = require("node:assert/strict");

// Tap the audio graph in Chrome, upstream of the device. This also works
// on headless machines without a speaker or microphone.
(async () => {
  const browser = await chromium.launch({
    channel: "chrome",
    args: ["--enable-unsafe-swiftshader"],
  });
  try {
    const page = await browser.newPage({
      viewport: { width: 1152, height: 720 },
    });
    const errors = [];
    page.on("pageerror", (e) => errors.push(e.message));
    await page.addInitScript(() => {
      window.chunks = [];
      const connect = AudioNode.prototype.connect;
      AudioNode.prototype.connect = function (dest, ...args) {
        if (dest === this.context.destination) {
          (window.outputs ??= []).push(this);
          if (!window.tap) {
            const processor = this.context.createScriptProcessor(1024, 1, 1);
            processor.onaudioprocess = (e) =>
              chunks.push(e.inputBuffer.getChannelData(0).slice());
            connect.call(processor, dest);
            window.tap = processor;
          }
          connect.call(this, tap);
        }
        return connect.call(this, dest, ...args);
      };
    });
    await page.goto(pathToFileURL(resolve("Night Relay.html")).href);
    await page.click("#previewStage");
    await page.click("#stageSound");
    await page.keyboard.press("4");
    await page.click("#levelList button:nth-child(3)");
    const measure = async (seconds) => {
      await page.evaluate(() => (window.chunks = []));
      await page.waitForFunction(
        (t) => window.tap && chunks.length * 1024 >= t * tap.context.sampleRate,
        seconds,
        { timeout: 8000 },
      );
      return page.evaluate(() => {
        let peak = 0,
          square = 0,
          count = 0;
        for (let block of chunks)
          for (let x of block) {
            peak = Math.max(peak, Math.abs(x));
            square += x * x;
            count++;
          }
        return { peak, rms: Math.sqrt(square / count) };
      });
    };
    const active = await measure(process.env.CAPTURE ? 5 : 2.2);
    console.log("Studio output", active);
    assert(active.peak < 0.98 && active.rms > 0.002);
    if (process.env.CAPTURE) {
      const { samples, rate } = await page.evaluate(() => ({
        samples: chunks.flatMap((c) => Array.from(c)),
        rate: tap.context.sampleRate,
      }));
      const buffer = Buffer.alloc(samples.length * 2);
      samples.forEach((s, i) =>
        buffer.writeInt16LE(Math.round(32767 * s), 2 * i),
      );
      require("node:child_process").execFileSync(
        "ffmpeg",
        [
          "-loglevel",
          "error",
          "-y",
          "-f",
          "s16le",
          "-ar",
          String(rate),
          "-i",
          "pipe:0",
          "-ar",
          "16000",
          "studio-test.wav",
        ],
        { input: buffer },
      );
      await page.click("#mixButton");
      await page.screenshot({ path: "audio-studio.jpg", quality: 90 });
      await page.click("#closeMix");
    }
    const silence = async () => {
      const tail = await page.evaluate(() => tap.context.currentTime + 0.23);
      await page.waitForFunction((end) => tap.context.currentTime >= end, tail);
      const quiet = await measure(0.38);
      if (quiet.peak >= 0.0001)
        console.log(
          quiet,
          await page.evaluate(() => [
            outputs.map((b) => b.gain?.value),
            Array.from(
              document.querySelectorAll("#mixPanel input"),
              (el) => el.value,
            ),
          ]),
        );
      assert(quiet.peak < 0.0001, "Expected silence");
    };
    await page.keyboard.press("Space");
    await silence();
    await page.keyboard.press("Space");
    await page.click("#mixButton");
    for (const id of ["voiceTeal", "voiceAmber", "foley", "speechLevel"])
      await page.fill("#" + id, "0");
    await silence();
    for (const id of ["voiceTeal", "voiceAmber", "foley", "speechLevel"]) {
      await page.fill("#" + id, "80");
      const channel = await measure(1.8);
      console.log(id, channel);
      assert(channel.peak > 0.004);
      await page.fill("#" + id, "0");
    }
    // Replay from a muted dialogue slider should restore that channel and
    // restart the line even though the pose hasn't changed.
    await page.click("#repeatLine");
    assert.equal(await page.inputValue("#speechLevel"), "65");
    assert((await measure(1.6)).peak > 0.004, "Replay should be audible");
    await page.fill("#speechLevel", "0");
    await page.fill("#voiceAmber", "80");
    await page.click("#closeMix");
    await page.keyboard.press("v");
    await silence();
    await page.keyboard.press("v");
    await page.click("#settle");
    await page.waitForFunction(
      () => document.querySelector("#phaseName").textContent === "Rest",
    );
    await silence();
    await page.click("#leaveStage");
    assert((await measure(0.42)).rms > 0.002, "Rain should resume");
    assert.deepEqual(errors, []);
    console.log("Pause, mixer, mute, rest and rain transition OK");
  } finally {
    await browser.close();
  }
})();
