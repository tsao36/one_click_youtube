const { chromium } = require("playwright-core"),
  fs = require("node:fs"),
  assert = require("node:assert/strict");
async function run() {
  const extra = `
window.simulate=(step)=>{
function runMission(strategy){
start();
let covered=new Set(),barriers=[6,24,42,60,78,96,108];
for(let i=0;mode==='play'&&i<150/step;i++){
held={};
if(strategy==='rush')held={KeyW:1,ShiftLeft:1};
if(strategy==='stealth'){
let dest=barriers[stop]??123;
if(Math.abs(P.position.x)>.15&&!hiding)held[P.position.x>0?'KeyA':'KeyD']=1;
else if(-P.position.z<dest-.93)held.KeyW=1;
else if(check>0)held.Space=1;
if(hiding&&check===0){held={};}
if(look&&hiding)covered.add(stop);
}
game(step);
}
if(strategy==='stealth'){
  if(mode!=='stage'||$('motionStage').hidden||$('leaveStage').textContent!=='Mission report')throw Error('Expected mission interaction');
  $('leaveStage').click();
}
return [$('reason').textContent,mode,covered.size,Math.round(bestRisk),elapsed.toFixed(1)];
}
return ['rush','stay','stealth'].map(runMission);
};`;
  const js = require("esbuild").buildSync({
    stdin: {
      contents: fs.readFileSync("main.js", "utf8") + extra,
      resolveDir: process.cwd(),
    },
    bundle: true,
    write: false,
  }).outputFiles[0].text;
  const b = await chromium.launch({
    channel: "chrome",
    args: ["--enable-unsafe-swiftshader"],
  });
  try {
    let p = await b.newPage({ viewport: { width: 820, height: 480 } });
    await p.setContent(fs.readFileSync("shell.html", "utf8"));
    await p.addScriptTag({ content: js });
    for (let dt of [0.06, 1 / 60]) {
      let results = await p.evaluate((step) => window.simulate(step), dt);
      console.log(results);
      assert.deepEqual(
        results.map((r) => r.slice(0, 3)),
        [
          ["Spotted", "end", 0],
          ["Lost contact", "end", 0],
          ["Last train", "end", 7],
        ],
      );
    }
  } finally {
    await b.close();
  }
}
run();
