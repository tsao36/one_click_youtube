const { chromium } = require("playwright-core"),
  { pathToFileURL } = require("url"),
  assert = require("node:assert/strict");
const js = require("esbuild").buildSync({
  entryPoints: ["motion.js"],
  bundle: true,
  write: false,
  platform: "node",
}).outputFiles[0].text;
const target = {};
new Function("module", js)(target);
const { samplePair, MotionPlayer, poses } = target.exports;
for (let pose = 0; pose < poses.length; pose++) {
  for (let frame = 0; frame < 64; frame++) {
    for (let variant of [0, 1]) {
      let [a, b] = samplePair(pose, frame / 64, 1, variant, 1);
      assert(a.head.distanceTo(b.head) > 0.26);
      for (let k of ["leftKnee", "rightKnee"])
        for (let l of ["leftKnee", "rightKnee"])
          assert(a[k].distanceTo(b[l]) > 0.128, "Knee collision " + pose);
      for (let j of [a, b])
        for (let s of ["left", "right"])
          assert(j[s + "Knee"].y > 0.06, "Knee below ground " + pose);
      for (let j of [a, b]) {
        for (let [k, p] of Object.entries(j)) {
          assert(p.toArray().every(Number.isFinite));
          assert(p.y >= 0, k + " below floor");
        }
        for (let s of ["left", "right"])
          for (let [p, q, L] of [
            ["Shoulder", "Elbow", 0.326],
            ["Elbow", "Wrist", 0.305],
            ["Hip", "Knee", 0.455],
            ["Knee", "Ankle", 0.446],
          ]) {
            assert(Math.abs(j[s + p].distanceTo(j[s + q]) - L) < 1e-6);
          }
      }
    }
  }
}
let player = new MotionPlayer();
player.auto = true;
for (let i = 0; i < 1500; i++) player.tick(1 / 60);
assert.equal(player.state, "rest");
player.again();
assert.equal(player.phase, 0);
console.log("Pose and playback checks passed");
(async () => {
  let b = await chromium.launch({
    channel: "chrome",
    args: ["--enable-unsafe-swiftshader"],
  });
  try {
    let p = await b.newPage({ viewport: { width: 1152, height: 720 } });
    let errors = [];
    p.on("pageerror", (e) => errors.push(e.message));
    p.on("console", (m) => {
      if (m.type() === "error") errors.push(m.text());
    });
    await p.goto(
      pathToFileURL(require("path").resolve("Night Relay.html")).href,
    );
    await p.click("#previewStage");
    await p.waitForSelector("#motionStage");
    for (let [i, pose] of poses.entries()) {
      await p.keyboard.press(String(i + 1));
      await p.waitForFunction(
        (name) =>
          document.querySelector("#poseTitle").textContent === name &&
          document.querySelector("#phaseName").textContent.endsWith("loop"),
        pose.name,
        { timeout: 8000 },
      );
      if (process.env.CAPTURE)
        await p.screenshot({ path: "pose" + i + ".jpg", quality: 86 });
    }
    await p.click("#variant");
    await p.click("#contact");
    await p.click("#swap");
    await p.keyboard.press("Space");
    await p.waitForFunction(
      () => document.querySelector("#runMotion").textContent === "Play",
    );
    await p.locator("#seek").fill("0.63");
    await p.waitForTimeout(130);
    assert.equal(await p.inputValue("#seek"), "0.63");
    await p.keyboard.press("Space");
    await p.click("#automatic");
    await p.keyboard.press("Equal");
    await p.waitForFunction(
      () => document.querySelector("#tempoVal").textContent === "1.10×",
    );
    await p.click("#settle");
    await p.waitForFunction(
      () => document.querySelector("#phaseName").textContent === "Rest",
    );
    await p.click("#settle");
    await p.keyboard.press("Escape");
    await p.waitForSelector("#home");
    await p.setViewportSize({ width: 390, height: 844 });
    await p.keyboard.press("m");
    await p.waitForSelector("#motionStage");
    await p.waitForTimeout(750);
    if (process.env.CAPTURE) await p.screenshot({ path: "mobile-stage.jpg" });
    await p.click("#leaveStage");
    await p.waitForSelector("#home");
    assert.deepEqual(errors, []);
    console.log("Studio controls, six poses, pause, scrub, replay, exit OK");
  } finally {
    await b.close();
  }
})();
