const { chromium } = require("playwright-core");
const fs = require("node:fs"),
  os = require("node:os"),
  path = require("node:path");
const { spawn } = require("node:child_process"),
  { once } = require("node:events");
const assert = require("node:assert/strict");
(async () => {
  const root = path.resolve(process.argv[2] || ".");
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "nr-test-"));
  const server = spawn(
    process.execPath,
    [path.join(root, "launch.cjs"), "--serve"],
    {
      cwd: root,
      windowsHide: true,
      env: { ...process.env, LOCALAPPDATA: tmp, NIGHT_RELAY_STUDIO: __dirname },
    },
  );
  let b;
  try {
    const [line] = await once(server.stdout, "data"),
      url = line.toString().trim().split(/\s+/).pop();
    b = await chromium.launch({
      channel: "chrome",
      args: ["--enable-unsafe-swiftshader"],
    });
    const p = await b.newPage({ viewport: { width: 1400, height: 855 } });
    const errors = [];
    p.on("pageerror", (e) => {
      errors.push(e.message);
      console.log(e.message);
    });
    await p.addInitScript(() => {
      const start = AudioBufferSourceNode.prototype.start;
      window.played = [];
      AudioBufferSourceNode.prototype.start = function (...args) {
        const b = this.buffer;
        if (b?.sampleRate === 24000)
          window.played.push([b.length, b.getChannelData(0)[1000]]);
        return start.apply(this, args);
      };
    });
    await p.goto(url + "studio", { waitUntil: "domcontentloaded" });
    await p.click("#edit");
    const newPage = p.context().waitForEvent("page");
    await p.click("#unrealCreator");
    const editor = await newPage;
    await editor.waitForSelector("#nrPhoto", { state: "attached" });
    assert.equal(editor.url(), url + "#creator");
    if (process.env.CAPTURE)
      await editor.screenshot({ path: "creator.jpg", quality: 88 });
    await editor.close();
    await p.click("#done");
    await p.click("#previewStage");
    await p.click("#mixButton");
    await p.click("#cuePanel summary");
    const source = fs.readFileSync(
      path.join(root, "Unreal/Content/Relay/Voice0.wav"),
    );
    await p.setInputFiles("#cueFile", {
      name: "example.wav",
      mimeType: "audio/wav",
      buffer: source,
    });
    await p.waitForSelector("#cueTrim", { state: "visible" });
    await p.fill("#cueStart", "0.6");
    await p.fill("#cueLength", "0.7");
    await p.click("#cueListen");
    assert.equal(await p.textContent("#cueListen"), "Stop preview");
    await p.waitForFunction(
      () => document.getElementById("cueListen").textContent === "Preview clip",
    );
    await p.evaluate(() => (window.played = []));
    const saved = path.join(tmp, "NightRelay", "Cue0.bin");
    await p.click("#cueApply");
    await p.waitForFunction(() =>
      document.getElementById("cueStatus").textContent.includes("Custom clip"),
    );
    const cue = fs.readFileSync(saved);
    assert.equal(cue.length, 33604);
    assert.equal(cue.toString("ascii", 0, 4), "NRC1");
    await p.fill("#speechLevel", "0");
    await p.waitForFunction(
      (sample) =>
        window.played.some(([len, val]) => len === 16800 && val === sample),
      cue.readInt16LE(2004) / 32768,
    );
    if (process.env.CAPTURE)
      await p.screenshot({ path: "clip-mixer.jpg", quality: 88 });
    assert.equal((await fetch(url + "cue/0")).status, 403);
    assert.equal(
      (
        await fetch(url + "cue/0", {
          method: "POST",
          headers: {
            "X-Night-Relay": "studio",
            Origin: url.slice(0, -1),
            "Content-Type": "application/octet-stream",
          },
          body: "bad clip",
        })
      ).status,
      400,
    );
    assert.deepEqual(fs.readFileSync(saved), cue);
    await p.reload();
    await p.click("#previewStage");
    await p.click("#mixButton");
    await p.click("#cuePanel summary");
    await p.waitForFunction(() =>
      document.getElementById("cueStatus").textContent.includes("0.70"),
    );
    await p.click("#cueReset");
    await p.waitForFunction(() =>
      document
        .getElementById("cueStatus")
        .textContent.includes("Original sound"),
    );
    assert(!fs.existsSync(saved));
    if (process.env.TEST_MP3) {
      const mp3 = require("node:child_process").execFileSync(
        "ffmpeg",
        ["-loglevel", "error", "-i", "pipe:0", "-f", "mp3", "pipe:1"],
        { input: source },
      );
      await p.setInputFiles("#cueFile", {
        name: "example.mp3",
        mimeType: "audio/mpeg",
        buffer: mp3,
      });
      await p.waitForSelector("#cueTrim", { state: "visible" });
      await p.fill("#cueStart", "0.62");
      await p.click("#cueApply");
      await p.waitForFunction(() =>
        document
          .getElementById("cueStatus")
          .textContent.includes("Custom clip"),
      );
      assert(fs.existsSync(saved));
      console.log("MP3 import passed.");
    }
    console.log(
      "Audio import, save, invalid file protection, reload and reset passed.",
    );
    await p.goto(url + "#creator", { waitUntil: "domcontentloaded" });
    const upload = async (id, file) => {
      await p.setInputFiles("#nr" + id, file);
      await p.waitForFunction(
        () => !document.getElementById("nrHumanOne").disabled,
        null,
        { timeout: 65000 },
      );
      console.log(
        await p.textContent("#nrFit"),
        await p.textContent("#nrError"),
      );
    };
    const save = async () => {
      await p.click("#nrHumanOne");
      await p.waitForFunction(
        () => !document.getElementById("nrHumanOne").disabled,
      );
      console.log(await p.textContent("#nrError"));
      return fs.readFileSync(path.join(tmp, "NightRelay", "Profiles.bin"));
    };
    if (process.argv[3]) {
      await upload("Body", process.argv[3]);
      const data = await save();
      assert.equal(data.length, 228);
      assert.equal(data.readFloatLE(4), 1);
      assert.notEqual(data.readFloatLE(12), 1);
      assert.equal(data.readFloatLE(116), 0);
      await p.selectOption("#nrRole", { index: 1 });
    }
    const face =
      process.argv[4] || path.join(root, "Unreal/Previews/RelayPreview.png");
    await upload("Photo", face);
    const next = await save();
    const at = process.argv[3] ? 116 : 4;
    assert.equal(next.readFloatLE(at), 1);
    assert.equal(next.readFloatLE(at + 4), 1);
    assert.equal(next.readFloatLE(at + 8), 1);
    assert.equal(next.readFloatLE(4), 1);
    await upload("Photo", {
      name: "invalid.png",
      mimeType: "image/png",
      buffer: Buffer.from("broken"),
    });
    assert.deepEqual(await save(), next);
    await p.click("#nrClear");
    assert.equal((await save()).readFloatLE(at), 0);
    assert.deepEqual(errors, []);
    console.log("Unreal profile save and independent role updates passed.");
  } finally {
    await b?.close();
    server.kill();
    for (const f of [
      "Profiles.bin",
      "Profiles.tmp",
      "Cue0.bin",
      "Cue0.bin.tmp",
    ]) {
      const test = path.join(tmp, "NightRelay", f);
      if (fs.existsSync(test)) fs.unlinkSync(test);
    }
    if (fs.existsSync(path.join(tmp, "NightRelay")))
      fs.rmdirSync(path.join(tmp, "NightRelay"));
    fs.rmdirSync(tmp);
  }
})();
