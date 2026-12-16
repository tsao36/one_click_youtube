import * as T from "three";
let seed = 4782;
const rnd = () =>
  (seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0) / 4294967296;
const pick = (a) => a[Math.floor(rnd() * a.length)];
export function city(scene) {
  const atlas = document.createElement("canvas");
  atlas.width = atlas.height = 4096;
  let g = atlas.getContext("2d"),
    slot = 0;
  function tile(draw) {
    let i = slot++;
    g.save();
    g.translate((i % 8) * 512, Math.floor(i / 8) * 512);
    g.beginPath();
    g.rect(0, 0, 512, 512);
    g.clip();
    draw(g);
    g.restore();
    return i;
  }
  function rect(c, x = 0, y = 0, w = 512, h = 512) {
    g.fillStyle = c;
    g.fillRect(x, y, w, h);
  }
  function txt(s, x, y, font, c, w = 490) {
    g.font = "900 " + font + 'px "Yu Gothic","Microsoft JhengHei",sans-serif';
    g.fillStyle = c;
    g.textAlign = "center";
    g.textBaseline = "middle";
    g.fillText(s, x, y, w);
  }
  tile(() => rect("white"));
  const neon = [
    ["カラオケ", "#ff2367"],
    ["夜市", "#12edff"],
    ["珈琲店", "#ff7139"],
    ["パチンコ", "#ff3261"],
    ["電脳", "#bc6aff"],
    ["居酒屋", "#fc3437"],
    ["ラーメン", "#ffab34"],
    ["映画館", "#56d4ff"],
    ["ホテル", "#f94aff"],
    ["薬局", "#34ffe4"],
    ["焼肉", "#ff492d"],
    ["楽園", "#ff358b"],
  ];
  const signs = neon.map(([s, c], i) =>
    tile(() => {
      rect("#090b1b");
      rect(c + "35", 16, 10, 480, 490);
      g.shadowColor = c;
      g.shadowBlur = 22;
      for (let n = 0; n < 3; n++) {
        rect(c, 22, 6, 468, 4);
        rect(c, 22, 501, 468, 4);
        rect(c, 18, 6, 12, 499);
        rect(c, 478, 6, 12, 499);
        g.save();
        g.scale(3.2, 1);
        [...s].forEach((t, j) =>
          txt(
            t,
            80,
            264 + (j - (s.length - 1) / 2) * (428 / s.length),
            Math.min(131, 390 / s.length),
            n == 2 ? "#fff3e8" : c,
            121,
          ),
        );
        g.restore();
      }
    }),
  );
  let shops = [
    "ミドリ  MART  +",
    "麺屋   一 番",
    "SOUND  /  24",
    "居 酒 屋    海",
    "新 星 電 器",
    " COFFEE   巷 ",
    "夜 行   HOTEL",
    "ゲーム センター",
    "霞 駅    KASUMI   STATION",
  ];
  const headers = shops.map((s, i) =>
    tile(() => {
      let c = neon[(i + 1) % 12][1];
      rect("#06111a");
      rect(c + "50");
      rect(c, 0, 16, 512, 22);
      rect(c, 0, 474, 512, 22);
      g.scale(1, 5);
      g.shadowBlur = 10;
      g.shadowColor = c;
      txt(s, 256, 54, 65, "#fff6eb", 450);
    }),
  );
  const windows = Array.from({ length: 5 }, (_, i) =>
    tile(() => {
      let c = ["#ffb673", "#b9f5ff", "#f980ab", "#67abc2", "#ffcfa1"][i];
      rect("#1d2437");
      rect(c + "a0", 0, 0, 512, 390);
      rect(c, 0, 10, 512, 16);
      for (let n = 0; n < 18; n++)
        rect("#0b1526a0", rnd() * 512, 40 + rnd() * 94, rnd() * 80, 189);
      for (let j = 0; j < 4; j++) {
        for (let n = 0; n < 36; n++) {
          let h = 14 + rnd() * 47;
          rect(
            pick([c, "#ede2bf", "#061229", "#853647", "#092332", "#375868"]),
            n * 15,
            190 + j * 86 - h,
            6 + rnd() * 8,
            h,
          );
        }
        rect("#0a101f", 0, 190 + j * 86, 512, 13);
        rect(c, 0, 191 + j * 86, 512, 2);
      }
      for (let j = 0; j < 4; j++) rect("#081321", j * 165, 0, 9, 512);
      rect("#9cfaff24", 12, 0, 148, 512);
      rect("#233448", 0, 480, 512, 32);
    }),
  );
  const vend = tile(() => {
    rect("#d9f6fb");
    rect("#648ba3", 18, 12, 476, 295);
    rect("#d6ffff", 25, 17, 462, 280);
    for (let j = 0; j < 3; j++) {
      for (let n = 0; n < 12; n++) {
        let x = 30 + n * 38,
          y = 30 + j * 92;
        rect(
          pick(["#117c9a", "#ff521e", "#132752", "#adcc19", "#e62c41"]),
          x,
          y,
          27,
          50,
        );
        rect("#fff7dc", x + 3, y + 10, 21, 15);
        rect("#435866", x + 5, y - 6, 17, 6);
        rect("#236995", x, y + 54, 27, 9);
      }
      rect("#5991af", 25, 100 + j * 92, 462, 5);
    }
    rect("#164157", 320, 320, 165, 79);
    rect("#151827", 75, 421, 350, 54);
    rect("#69efee", 342, 327, 102, 19);
    txt("SODA", 157, 361, 60, "#237fbe");
  });
  const barrier = tile(() => {
    rect("#172331");
    rect("#9feee0", 0, 28, 512, 18);
    rect("#080e19", 0, 111, 512, 300);
    for (let j = -3; j < 7; j++) {
      g.save();
      g.transform(1, 0, -0.32, 1, 0, 0);
      rect("#93eae0", j * 125, 130, 56, 260);
      g.restore();
    }
    rect("#678a98", 0, 450, 512, 7);
  });
  const shutters = tile(() => {
    rect("#1d2b40");
    for (let i = 0; i < 45; i++) {
      rect("#0c1827", 0, i * 12, 512, 4);
      rect("#476078", 0, i * 12 + 4, 512, 2);
    }
    txt("夜  行", 256, 260, 117, "#0d1b30");
  });
  const texture = new T.CanvasTexture(atlas);
  texture.colorSpace = T.SRGBColorSpace;
  texture.anisotropy = 4;
  let batch = new T.MeshBasicMaterial({
    map: texture,
    side: T.DoubleSide,
    fog: true,
  });
  const glow = tile(() => {
    let v = g.createRadialGradient(256, 256, 0, 256, 256, 250);
    v.addColorStop(0, "white");
    v.addColorStop(0.16, "#777");
    v.addColorStop(0.43, "#292929");
    v.addColorStop(1, "black");
    rect(v);
  });
  const halo = new T.MeshBasicMaterial({
    map: texture,
    blending: T.AdditiveBlending,
    transparent: true,
    depthWrite: false,
    side: T.DoubleSide,
    fog: false,
  });
  let geom,
    blocks = [];
  function begin() {
    geom = [0, 1].map(() => ({ v: [], u: [], c: [], idx: [] }));
  }
  const color = new T.Color();
  function quad(a, b, c, d, col, t = 0, power = 1) {
    let { v, u, c: cs, idx } = geom[+(t === glow)],
      i = v.length / 3,
      x = (t % 8) / 8,
      y = 1 - Math.floor(t / 8) / 8,
      k = 0.001,
      q = 0.125 - k;
    v.push(...a, ...b, ...c, ...d);
    u.push(x + k, y - q, x + q, y - q, x + q, y - k, x + k, y - k);
    idx.push(i, i + 1, i + 2, i, i + 2, i + 3);
    color.set(col).multiplyScalar(power);
    for (let n = 0; n < 4; n++) cs.push(color.r, color.g, color.b);
  }
  function plane(x, y, z, w, h, col, t = 0, side = 0, p = 1) {
    let a = side ? 0 : w / 2,
      b = side ? (w / 2) * side : 0,
      l = y - h / 2,
      r = y + h / 2;
    quad(
      [x - a, l, z - b],
      [x + a, l, z + b],
      [x + a, r, z + b],
      [x - a, r, z - b],
      col,
      t,
      p,
    );
  }
  function box(x, y, z, w, h, d, col, p = 1) {
    let a = x - w / 2,
      b = x + w / 2,
      c = y - h / 2,
      e = y + h / 2,
      f = z - d / 2,
      j = z + d / 2;
    plane(x, y, j, w, h, col, 0, 0, p);
    plane(x, y, f, w, h, col, 0, 0, p * 0.6);
    plane(b, y, z, d, h, col, 0, -1, p * 0.76);
    plane(a, y, z, d, h, col, 0, 1, p * 0.81);
    quad([a, e, f], [b, e, f], [b, e, j], [a, e, j], col, 0, p * 1.65);
    quad([a, c, f], [b, c, f], [b, c, j], [a, c, j], col, 0, p * 0.35);
  }
  function flare(x, y, z, w, h, c, p = 0.5) {
    plane(x, y, z, w, h, c, glow, 0, p);
  }
  function finish(z) {
    let group = new T.Group();
    scene.add(group);
    geom.forEach(({ v, u, c, idx }, i) => {
      if (!v.length) return;
      let b = new T.BufferGeometry();
      for (let [k, a, n] of [
        ["position", v, 3],
        ["color", c, 3],
        ["uv", u, 2],
      ])
        b.setAttribute(k, new T.Float32BufferAttribute(a, n));
      b.setIndex(idx);
      let mat = i ? halo : batch;
      mat.vertexColors = true;
      group.add(new T.Mesh(b, mat));
    });
    blocks.push({ group, z });
  }
  let obstacles = [];
  for (let j = -2; j < 29; j++) {
    begin();
    let z = -j * 6;
    for (let s of [-1, 1]) {
      let i =
          j == 1
            ? s == 1
              ? 0
              : 1
            : j == 2
              ? s == 1
                ? 7
                : 5
              : Math.floor(rnd() * neon.length),
        c = neon[i][1];
      let high = 10 + rnd() * 23,
        facade = pick(["#162138", "#25334b", "#242339", "#23364a"]);
      box(s * 8, high / 2, z, 4.6, high, 5.98, facade);
      for (let k = 0; k < high / 3 - 1; k++) {
        let y = 5.4 + k * 2.8;
        box(s * 5.65, y - 1.14, z, 0.32, 0.17, 6, "#0d1824");
        for (let b = -2; b <= 2; b++) {
          let lit = rnd() > 0.57,
            cl = lit
              ? pick(["#ffbb82", "#497a9b", "#91deea", "#8975c4"])
              : "#071425";
          plane(
            s * 5.68,
            y,
            z + b * 1.12,
            0.94,
            1.56,
            cl,
            0,
            s,
            lit ? 0.24 + rnd() * 0.55 : 1,
          );
          box(s * 5.64, y + 0.4, z + b * 1.12, 0.05, 0.038, 0.95, "#091324");
        }
      }
      let shop = (j * 3 + (s == 1 ? 2 : 5) + 40) % 8;
      plane(
        s * 5.675,
        1.57,
        z,
        5.6,
        2.98,
        "#ffffff",
        rnd() < 0.23 ? shutters : pick(windows),
        s,
        0.62,
      );
      box(s * 5.35, 3.2, z, 1.38, 0.17, 5.95, "#09101e");
      box(s * 4.68, 3.21, z, 0.08, 0.07, 5.92, c);
      plane(s * 4.64, 3.71, z, 5.89, 0.84, "#ffffff", headers[shop], s);
      box(s * 5.57, 1.58, z + 2.87, 0.4, 3.16, 0.22, facade);
      box(s * 5.57, 1.58, z + 2.73, 0.43, 3.1, 0.04, c, 0.6);
      box(s * 5.18, 3.06, z, 0.08, 0.07, 4.5, "#ffeecb");
      plane(s * 4.6, 3.43, z, 9, 4, c, glow, s, 0.32);
      let h = neon[i][0].length * 1.02 + 0.45,
        y = h / 2 + 3.25 + rnd() * 0.6;
      box(s * 4.68, y, z + 1.3, 1.35, h + 0.12, 0.24, "#111527");
      plane(s * 4.68, y, z + 1.43, 1.28, h, "#ffffff", signs[i]);
      box(s * 4.01, y, z + 1.3, 0.04, h, 0.26, c);
      flare(s * 4.68, y, z + 1.51, 5, h * 2, c, 0.65);
      if (j % 2 == 0) {
        box(s * 5.05, 1.07, z + 1, 0.97, 2.14, 1.46, "#24344c");
        plane(s * 4.55, 1.07, z + 1, 1.4, 2.1, "#ffffff", vend, s);
        plane(s * 4.53, 1.28, z + 1, 4, 4, "#3fdbff", glow, s, 0.54);
        box(s * 4.55, 2.11, z + 1, 0.085, 0.055, 1.44, "#baffff");
      } else {
        for (let u = -2; u < 3; u++) {
          box(s * 4.88, 2.72, z + u, 0.29, 0.49, 0.33, "#f22e24");
          box(s * 4.88, 2.44, z + u, 0.24, 0.08, 0.24, "#331c25");
          box(s * 4.88, 2.72, z + u, 0.31, 0.28, 0.34, "#ff8153");
          flare(s * 4.83, 2.7, z + u + 0.2, 1.7, 1.9, "#ff4318", 0.72);
        }
      }
      box(s * 4.48, 0.04, z, 2.6, 0.08, 6, "#223046");
      box(s * 3.22, 0.07, z, 0.14, 0.13, 6, "#556078");
      for (let k = -2; k <= 3; k++)
        box(s * 4.44, 0.083, z + k - 0.1, 2.38, 0.006, 0.02, "#0b1525");
      if ((j + s) % 3 === 0) {
        box(s * 3.65, 4.3, z - 1, 0.14, 8.6, 0.14, "#10172a");
        box(s * 3.12, 4.5, z - 1, 1.15, 0.07, 0.08, "#162139");
        box(s * 2.64, 4.45, z - 1, 0.5, 0.085, 0.2, "#dcffff");
        flare(s * 2.64, 4.42, z - 0.82, 3, 3, "#6edfff", 0.85);
        for (let n = 0; n < 4; n++)
          for (let q = 0; q < 18; q++) {
            let a = q / 18,
              b = (q + 1) / 18,
              Y = (t) =>
                6.45 +
                0.43 * n -
                (n % 2 ? 0.83 : 0.49) * Math.sin(t * Math.PI) +
                t * 0.15;
            let x = (t) => s * 3.65 * (1 - 2 * t),
              Z = (t) => z - 1 + t * 5 + n * 0.18;
            quad(
              [x(a), Y(a), Z(a)],
              [x(b), Y(b), Z(b)],
              [x(b), Y(b) + 0.032, Z(b)],
              [x(a), Y(a) + 0.032, Z(a)],
              "#071222",
            );
          }
      }
    }
    if (j >= 1 && j <= 21) {
      let s = j % 2 === 0 ? -1 : 1,
        x = s * 2.32;
      box(x, 0.575, z, 1.6, 1.15, 0.65, "#26354a");
      box(x, 1.14, z, 1.69, 0.07, 0.72, "#82babf");
      plane(x, 0.6, z + 0.33, 1.53, 0.9, "#ffffff", barrier);
      for (let k of [-1, 1])
        box(x + 0.65 * k, 0.14, z, 0.22, 0.27, 0.92, "#101a23");
      obstacles.push({ x, z });
    }
    if (j == 7 || j == 14 || j == 22) {
      box(0, 5.53, z, 11.7, 1.7, 0.4, "#0a1628");
      plane(
        0,
        5.5,
        z + 0.22,
        8,
        1.46,
        "#ffffff",
        headers[j == 22 ? 8 : j == 7 ? 3 : 7],
      );
      box(0, 4.72, z, 10, 0.04, 0.44, "#ff8757");
      flare(0, 5.1, z + 0.3, 13, 4, "#ff7036", 0.3);
    }
    finish(z);
  }
  begin();
  box(0, 12, -142, 14, 24, 5, "#112338");
  plane(0, 2, -139.4, 10, 4, "#fff", windows[1]);
  finish(-142);
  return {
    obstacles,
    update: (z) => {
      for (let b of blocks) b.group.visible = b.z < z + 10 && b.z > z - 70;
    },
  };
}
export function weather(scene, renderer, camera) {
  let mirror = new T.PerspectiveCamera(),
    rt = new T.WebGLRenderTarget(800, 450);
  rt.texture.colorSpace = T.SRGBColorSpace;
  let clock = { value: 0 };
  let floor = new T.Mesh(
    new T.PlaneGeometry(30, 240),
    new T.ShaderMaterial({
      uniforms: {
        reflection: { value: rt.texture },
        time: clock,
        screen: { value: new T.Vector2() },
      },
      vertexShader: `varying vec3 pos;
void main(){vec4 p=modelMatrix*vec4(position,1.);pos=p.xyz;gl_Position=projectionMatrix*viewMatrix*p;}`,
      fragmentShader: `varying vec3 pos;
uniform sampler2D reflection;uniform vec2 screen;uniform float time;
float hash(vec2 p){vec3 a=fract(vec3(p.xyx)*.1031);a+=dot(a,a.yzx+33.33);return fract((a.x+a.y)*a.z);}
float noise(vec2 p){vec2 i=floor(p),u=fract(p);u=u*u*(3.-2.*u);
return mix(mix(hash(i),hash(i+vec2(1,0)),u.x),mix(hash(i+vec2(0,1)),hash(i+1.),u.x),u.y);}
void main(){
vec2 p=pos.xz;float d=distance(pos,cameraPosition);vec2 uv=gl_FragCoord.xy/screen;uv.y=1.-uv.y;
float stone=noise(p*110.);float puddle=smoothstep(.24,.8,noise(p*1.6)+stone*.16);
float rough=.25+.75*puddle;
float wave=noise(p*vec2(7.,85.)+time*.44)*.6+noise(p*vec2(22.,150.)-time*.4)*.4;
uv+=rough*vec2((stone-.5)*.021,(wave-.5)*.21+(stone-.5)*.048);
vec3 r=texture2D(reflection,uv).rgb*.5;
vec2 off=rough*vec2(.002,.011);
r+=(texture2D(reflection,uv+off).rgb+texture2D(reflection,uv-off).rgb)*.25;
float line=1.-smoothstep(.037,.054,abs(abs(p.x)-2.88));
if(abs(mod(p.y+3.,42.)-1.8)<1.7 && abs(p.x)<2.75 && fract(p.x*1.45)<.54)line=1.;
float shadow=1.-.62*exp(-pow((mod(p.y+3.,6.)-3.)*.83,2.))*smoothstep(1.,2.36,abs(p.x));
vec3 col=(vec3(.009,.018,.034)+r*(.59-.25*puddle)+vec3(.13,.16,.17)*line)*(.57+stone*.65)*shadow;
gl_FragColor=vec4(mix(col,vec3(.025,.064,.12),smoothstep(9.,53.,d)),1.);
#include <colorspace_fragment>
}`,
    }),
  );
  floor.rotation.x = -Math.PI / 2;
  floor.position.z = -85;
  scene.add(floor);
  const rainGeo = new T.BufferGeometry(),
    arr = new Float32Array(2100 * 6);
  for (let i = 0; i < arr.length; i += 6) {
    arr[i] = rnd() * 15 - 7.5;
    arr[i + 1] = rnd() * 11;
    arr[i + 2] = rnd() * 25 - 22;
  }
  rainGeo.setAttribute("position", new T.BufferAttribute(arr, 3));
  const rain = new T.LineSegments(
    rainGeo,
    new T.LineBasicMaterial({
      color: 0x99d4ff,
      opacity: 0.22,
      transparent: true,
      depthWrite: false,
      blending: T.AdditiveBlending,
    }),
  );
  scene.add(rain);
  rain.frustumCulled = false;
  let fwd = new T.Vector3(),
    size = floor.material.uniforms.screen.value;
  return (dt, t) => {
    rain.position.z = camera.position.z;
    for (let i = 0; i < arr.length; i += 6) {
      arr[i + 1] = (arr[i + 1] + 11 - dt * 10) % 11;
      arr[i + 3] = arr[i] + 0.023;
      arr[i + 4] = arr[i + 1] + 0.18;
      arr[i + 5] = arr[i + 2];
    }
    rainGeo.attributes.position.needsUpdate = true;
    clock.value = t;
    renderer.getDrawingBufferSize(size);
    rt.setSize(Math.ceil(size.x * 0.52), Math.ceil(size.y * 0.52));
    mirror.copy(camera);
    mirror.position.y *= -1;
    camera.getWorldDirection(fwd);
    fwd.y *= -1;
    mirror.lookAt(fwd.add(mirror.position));
    rain.visible = floor.visible = false;
    renderer.setRenderTarget(rt);
    renderer.render(scene, mirror);
    renderer.setRenderTarget(null);
    rain.visible = floor.visible = true;
    renderer.render(scene, camera);
  };
}
