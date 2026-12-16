// Re-run the native integration check after changing the motion data or rig.
// Build the editor target first. Only the local default cast is requested.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { spawnSync } = require("node:child_process");
const project = path.resolve(process.argv[2] || "Unreal");
const checkOnly = process.argv[3];
const log = checkOnly || path.join(project, "Saved", "DuetInspect.log");
let since = 0;
if (!checkOnly) {
  const engine = process.env.UE56_ROOT || "D:/Epic Games/UE_5.6";
  const exe = path.join(engine, "Engine/Binaries/Win64/UnrealEditor-Cmd.exe");
  assert(fs.existsSync(exe), "Set UE56_ROOT to the engine folder");
  assert(
    fs.existsSync(
      path.join(project, "Binaries/Win64/UnrealEditor-NightRelay.dll"),
    ),
    "Build the NightRelayEditor target first",
  );
  since = Date.now() - 1000;
  const result = spawnSync(
    exe,
    [
      path.join(project, "NightRelay.uproject"),
      "-game",
      "-SimpleCast",
      "-DefaultCast",
      "-DuetPreview",
      "-DuetInspect",
      "-RenderOffscreen",
      "-unattended",
      "-NoSplash",
      "-NoLiveCoding",
      "-NoP4",
      "-NoSteam",
      "-NoMessaging",
      "-NoBackgroundThrottle",
      "-NoStartupMovies",
      "-NoScreenMessages",
      "-NoAutoSave",
      "-NoRestoreOpenAssetTabs",
      "-NoPython",
      "-NoSoundDevice",
      "-windowed",
      "-ResX=1120",
      "-ResY=630",
      "-culture=zh-Hant",
      "-abslog=" + log,
      "-ExecCmds=t.MaxFPS 60,r.Streaming.PoolSize 384",
    ],
    { cwd: project, stdio: "inherit", windowsHide: true },
  );
  if (result.error) throw result.error;
  assert.equal(result.status, 0, "Unreal preview failed");
}
const text = fs.readFileSync(log, "utf8");
assert.match(text, /Duet loaded 7 motion profiles and 66 cues/);
assert.doesNotMatch(
  text,
  /Invalid or missing scene dialogue|Fatal error:|Assertion failed:|Ensure condition failed/,
);
const positions = new Set();
const shots = new Set();
for (const m of text.matchAll(
  /DuetInspect pose=(\d+) actor=(\d+) targets=20 valid=1 phase=([\d.]+)/g,
)) {
  assert(Number(m[3]) >= 0 && Number(m[3]) <= 1);
  positions.add(m[1] + "-" + m[2]);
}
for (let i = 0; i < 7; i++) {
  for (let role of [0, 1])
    assert(positions.has(i + "-" + role), "Missing targets in pose " + i);
  const shot = path.join(project, "Saved", "DuetView" + i + ".png");
  assert(fs.statSync(shot).mtimeMs >= since);
  const data = fs.readFileSync(shot);
  assert.equal(data.toString("ascii", 1, 4), "PNG");
  assert(data.length > 10000);
  shots.add(
    require("node:crypto").createHash("sha256").update(data).digest("hex"),
  );
}
assert.equal(shots.size, 7);
assert.match(
  text,
  /DuetInspect active audio mask=31\b/,
  "Expected all five audio components to start playback",
);
console.log(
  "Verified seven unique screenshots, 14 sets of joint targets and all five playback components.",
);
