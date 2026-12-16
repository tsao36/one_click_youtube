const { chromium } = require("playwright-core"),
  { pathToFileURL } = require("url"),
  assert = require("node:assert/strict");
(async () => {
  const browser = await chromium.launch({
    channel: "chrome",
    args: ["--enable-unsafe-swiftshader"],
  });
  try {
    const p = await browser.newPage({ viewport: { width: 1120, height: 700 } });
    let errors = [];
    p.on("console", (m) => {
      if (m.type() == "error") errors.push(m.text());
    });
    p.on("pageerror", (e) => errors.push(e.message));
    await p.goto(
      pathToFileURL(require("path").resolve("Night Relay.html")).href,
    );
    await p.click("#edit");
    let png = await p.evaluate(() => {
      let c = document.createElement("canvas");
      c.width = 384;
      c.height = 512;
      let g = c.getContext("2d");
      g.fillStyle = "#e3aa85";
      g.fillRect(0, 0, 384, 512);
      for (let x of [120, 264]) {
        g.fillStyle = "#29191a";
        g.beginPath();
        g.ellipse(x, 230, 20, 25, 0, 0, 7);
        g.fill();
        g.fillStyle = "white";
        g.beginPath();
        g.arc(x - 7, 220, 5, 0, 7);
        g.fill();
        g.fillStyle = "#512e27";
        g.fillRect(x - 22, 181, 47, 8);
      }
      g.strokeStyle = "#942c44";
      g.lineWidth = 8;
      g.beginPath();
      g.arc(192, 321, 54, 0.49, Math.PI - 0.49);
      g.stroke();
      return c.toDataURL().split(",")[1];
    });
    const upload = async () => {
      await p.setInputFiles("#file", {
        name: "test.png",
        mimeType: "image/png",
        buffer: Buffer.from(png, "base64"),
      });
      await p.waitForSelector("#fit");
    };
    await upload();
    await p.waitForTimeout(230);
    await p.screenshot({ path: "fit.jpg" });
    await p.fill("#alias", "River");
    await p.selectOption("#hair", { index: 1 });
    await p.click("#courier");
    assert(await p.isHidden("#fit"));
    await upload();
    await p.fill("#alias", "Nova");
    await p.click("#reset");
    assert(await p.isHidden("#fit"));
    await p.click("#agent");
    assert.equal(await p.inputValue("#alias"), "River");
    assert(await p.isVisible("#fit"));
    await p.click("#done");
    await p.click("#play");
    await p.waitForTimeout(280);
    await p.screenshot({ path: "ingame.jpg" });
    assert.equal(await p.textContent("#label"), "Nova");
    await p.keyboard.press("Escape");
    await p.waitForSelector("#help");
    await p.click("#back");
    await p.waitForSelector("#hud");
    await p.keyboard.press("Escape");
    await p.click("#quit");
    await p.waitForSelector("#home");
    assert.deepEqual(errors, []);
    console.log("Portrait, roles, pause, resume, exit OK");
  } finally {
    await browser.close();
  }
})();

