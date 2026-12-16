const { chromium } = require("playwright-core"),
  { pathToFileURL } = require("url");
(async () => {
  const browser = await chromium.launch({
    channel: "chrome",
    args: ["--enable-unsafe-swiftshader"],
  });
  try {
    const p = await browser.newPage({ viewport: { width: 1200, height: 700 } });
    p.on("console", (m) => console.log(m.text().slice(0, 800)));
    p.on("pageerror", console.error);
    await p.goto(
      pathToFileURL(require("path").resolve("Night Relay.html")).href,
    );
    async function shot(n) {
      await p.waitForTimeout(550);
      await p.screenshot({ path: n + ".jpg", quality: 93 });
    }
    await shot("menu");
    await p.click("#edit");
    await shot("studio");
    await p.click("#done");
    await p.click("#play");
    await shot("game");
  } finally {
    await browser.close();
  }
})();
