import * as T from "three";
import { RoundedBoxGeometry } from "three/examples/jsm/geometries/RoundedBoxGeometry.js";
const pi = Math.PI,
  sin = Math.sin,
  cos = Math.cos;
const mat = (color, shine = 12) =>
  new T.MeshPhongMaterial({
    color,
    shininess: shine,
    specular: 0x292939,
    side: T.DoubleSide,
  });
const black = mat(0x101421),
  rubber = mat(0x080911),
  metal = mat(0x8492a3, 50),
  skin = mat(0xc58a69),
  hairMat = mat(0x17111a, 35);
function add(parent, mesh, x = 0, y = 0, z = 0) {
  parent.add(mesh);
  mesh.position.set(x, y, z);
  return mesh;
}
function mesh(p, g, m, ...pos) {
  return add(p, new T.Mesh(g, m), ...pos);
}
function oval(p, m, x, y, z, w, h, d) {
  let a = mesh(p, new T.SphereGeometry(1, 24, 16), m, x, y, z);
  a.scale.set(w, h, d);
  return a;
}
function box(p, m, x, y, z, w, h, d, r = 0.01) {
  return mesh(p, new RoundedBoxGeometry(w, h, d, 2, r), m, x, y, z);
}
function grid(p, m, nu, nv, point) {
  let v = [],
    u = [],
    idx = [],
    g = new T.BufferGeometry();
  for (let j = 0; j <= nv; j++)
    for (let i = 0; i <= nu; i++) {
      let a = i / nu,
        b = j / nv,
        k = v.length / 3;
      v.push(...point(a, b));
      u.push(a, b);
      if (i * j) idx.push(k - nu - 2, k - nu - 1, k, k - nu - 2, k, k - 1);
    }
  g.setIndex(idx);
  g.setAttribute("position", new T.Float32BufferAttribute(v, 3));
  g.setAttribute("uv", new T.Float32BufferAttribute(u, 2));
  g.computeVertexNormals();
  return mesh(p, g, m);
}
function shape(p, m, rings) {
  return grid(p, m, 36, rings.length - 1, (u, v) => {
    let [y, w, d, z = 0, x = 0] = rings[Math.round(v * (rings.length - 1))];
    return [x + sin(u * pi * 2) * w, y, z + cos(u * pi * 2) * d];
  });
}
function pipe(p, m, r, ...pts) {
  let curve = new T.CatmullRomCurve3(pts.map((v) => new T.Vector3(...v)));
  return mesh(p, new T.TubeGeometry(curve, 14, r, 6, false), m);
}
function canvas(w = 512, h = 512) {
  let a = document.createElement("canvas");
  a.width = w;
  a.height = h;
  let tex = new T.CanvasTexture(a);
  tex.colorSpace = T.SRGBColorSpace;
  return [a.getContext("2d"), tex];
}
let [ctx, shadowMap] = canvas(128, 128),
  grad = ctx.createRadialGradient(64, 64, 0, 64, 64, 64);
grad.addColorStop(0, "#000f");
grad.addColorStop(0.5, "#0007");
grad.addColorStop(1, "#0000");
ctx.fillStyle = grad;
ctx.fillRect(0, 0, 128, 128);
export function actor(scene, role) {
  const courier = role === 1,
    root = add(scene, new T.Group()),
    body = add(root, new T.Group()),
    head = add(body, new T.Group(), 0, 1.674, 0.017);
  let jacket = mat(courier ? "#ffad13" : "#203147", 18),
    trim = new T.MeshBasicMaterial({ color: courier ? 0xffedb4 : 0x86ffda });
  let shadow = mesh(
    root,
    new T.PlaneGeometry(1.3, 1),
    new T.MeshBasicMaterial({
      map: shadowMap,
      transparent: true,
      depthWrite: false,
    }),
    0,
    0.008,
    0,
  );
  shadow.rotation.x = -pi / 2;
  let arms = [],
    legs = [],
    calves = [];
  shape(body, black, [
    [0.79, 0.11, 0.08],
    [0.84, 0.185, 0.11],
    [0.98, 0.18, 0.127],
    [1, 0.1, 0.08],
  ]);
  shape(body, jacket, [
    [0.86, 0.16, 0.13],
    [0.88, 0.215, 0.151],
    [0.91, 0.22, 0.15],
    [0.93, 0.202, 0.135],
    [0.96, 0.219, 0.154],
    [1.01, 0.208, 0.145],
    [1.04, 0.219, 0.154],
    [1.18, 0.2, 0.144],
    [1.36, 0.235, 0.155],
    [1.424, 0.245, 0.144],
    [1.46, 0.205, 0.121],
    [1.512, 0.11, 0.095],
    [1.52, 0.045, 0.04],
  ]);
  pipe(
    body,
    rubber,
    0.009,
    [0, 0.89, 0.153],
    [0, 1.05, 0.156],
    [0, 1.22, 0.15],
    [0, 1.42, 0.15],
    [0, 1.52, 0.11],
  );
  oval(body, skin, 0, 1.539, 0, 0.081, 0.134, 0.08);
  shape(body, black, [
    [1.423, 0.152, 0.124],
    [1.49, 0.16, 0.138],
    [1.55, 0.142, 0.12],
    [1.56, 0.1, 0.085],
  ]);
  // Folded hood and piping
  shape(body, jacket, [
    [1.211, 0.032, 0.025, -0.158],
    [1.24, 0.106, 0.05, -0.155],
    [1.345, 0.19, 0.086, -0.143],
    [1.38, 0.198, 0.083, -0.14],
    [1.401, 0.192, 0.068, -0.14],
    [1.456, 0.202, 0.084, -0.116],
    [1.5, 0.164, 0.105, -0.071],
    [1.547, 0.14, 0.078, -0.05],
    [1.544, 0.109, 0.044, -0.06],
  ]);
  pipe(
    body,
    black,
    0.006,
    [-0.17, 1.455, -0.151],
    [-0.106, 1.389, -0.21],
    [0, 1.346, -0.231],
    [0.106, 1.389, -0.21],
    [0.17, 1.455, -0.151],
  );
  for (let s of [-1, 1]) {
    let leg = add(root, new T.Group(), s * 0.1, 0.864, 0);
    legs.push(leg);
    shape(leg, black, [
      [-0.435, 0.067, 0.071],
      [-0.404, 0.083, 0.084],
      [-0.366, 0.075, 0.085],
      [-0.18, 0.091, 0.104],
      [-0.07, 0.101, 0.111],
      [0.014, 0.084, 0.086],
      [0.061, 0.013, 0.01],
    ]);
    box(leg, rubber, s * 0.085, -0.207, 0, 0.039, 0.149, 0.12);
    box(leg, black, s * 0.1, -0.16, 0.002, 0.032, 0.052, 0.128);
    let calf = add(leg, new T.Group(), 0, -0.404, 0);
    calves.push(calf);
    shape(calf, black, [
      [-0.343, 0.057, 0.062],
      [-0.324, 0.074, 0.079],
      [-0.28, 0.064, 0.067],
      [-0.15, 0.078, 0.092, -0.013],
      [-0.051, 0.082, 0.081],
      [0.009, 0.072, 0.074],
    ]);
    box(calf, rubber, 0, -0.375, 0.036, 0.147, 0.129, 0.246, 0.045);
    box(calf, black, 0, -0.411, 0.042, 0.155, 0.05, 0.26, 0.019);
    box(calf, metal, 0, -0.37, -0.088, 0.069, 0.013, 0.005);
    let arm = add(body, new T.Group(), s * 0.235, 1.396, 0);
    arms.push(arm);
    arm.rotation.z = s * 0.111;
    shape(arm, jacket, [
      [-0.55, 0.062, 0.064, 0.099],
      [-0.516, 0.075, 0.075, 0.092],
      [-0.502, 0.066, 0.07, 0.08],
      [-0.46, 0.079, 0.089, 0.065],
      [-0.36, 0.084, 0.091, 0.016],
      [-0.323, 0.077, 0.077],
      [-0.302, 0.091, 0.088],
      [-0.261, 0.085, 0.087],
      [-0.11, 0.093, 0.105],
      [0.001, 0.094, 0.099],
      [0.048, 0.072, 0.079],
      [0.069, 0.04, 0.047],
      [0.076, 0, 0],
    ]);
    shape(arm, black, [
      [-0.561, 0.053, 0.06, 0.107],
      [-0.523, 0.066, 0.069, 0.096],
    ]);
    oval(arm, rubber, 0, -0.616, 0.12, 0.052, 0.09, 0.06);
    oval(arm, black, -s * 0.034, -0.595, 0.152, 0.03, 0.05, 0.04);
    shape(arm, black, [
      [-0.215, 0.093, 0.103],
      [-0.124, 0.097, 0.109],
    ]);
    shape(arm, trim, [
      [-0.155, 0.097, 0.11],
      [-0.14, 0.098, 0.111],
    ]);
    pipe(
      body,
      rubber,
      0.012,
      [s * 0.13, 1.495, -0.08],
      [s * 0.185, 1.459, 0.039],
      [s * 0.16, 1.39, 0.132],
      [s * 0.156, 1.29, 0.135],
    );
    box(body, metal, s * 0.155, 1.29, 0.134, 0.026, 0.032, 0.014);
  }
  let [b, patch] = canvas(512, 256);
  b.fillStyle = courier ? "#f8cb3e" : "#131f2c";
  b.fillRect(0, 0, 512, 256);
  b.fillStyle = courier ? "#161929" : "#b6f3e2";
  b.font = "bold 38px Arial";
  b.textAlign = "center";
  b.fillText(courier ? "EXPRESS  07" : "NIGHT  RELAY", 256, 211);
  b.transform(1, 0, -0.5, 1, 106, 0);
  for (let x of [110, 177, 244]) b.fillRect(x, 37, 47, 113);
  b.fillRect(244, 37, 89, 40);
  let pack = courier ? black : jacket;
  box(body, pack, 0, 1.085, -0.158, 0.352, 0.258, 0.099, 0.035);
  mesh(
    body,
    new T.PlaneGeometry(0.265, 0.132),
    new T.MeshBasicMaterial({ map: patch }),
    0,
    1.1,
    -0.209,
  ).rotation.y = pi;
  box(body, trim, 0, 0.994, -0.209, 0.261, 0.007, 0.005);
  oval(head, hairMat, 0, 0.022, -0.007, 0.137, 0.167, 0.137);
  let visor = add(head, new T.Group());
  oval(visor, black, 0, -0.024, 0.051, 0.127, 0.141, 0.101);
  box(visor, rubber, 0, 0.012, 0.108, 0.254, 0.087, 0.112, 0.039);
  box(visor, trim, 0, 0.003, 0.165, 0.193, 0.008, 0.006);
  for (let s of [-1, 1]) {
    oval(head, black, s * 0.131, -0.001, 0.002, 0.023, 0.058, 0.049);
    oval(head, metal, s * 0.15, 0, 0.002, 0.007, 0.033, 0.032);
  }
  let [photo, map] = canvas(384, 512),
    face = grid(
      head,
      new T.MeshLambertMaterial({
        map,
        side: T.DoubleSide,
        emissiveMap: map,
        emissive: 0xaaaaaa,
      }),
      42,
      42,
      (u, v) => {
        let a = (u - 0.5) * 2.91,
          y = (v - 0.5) * 2,
          w = Math.sqrt(1 - Math.pow(y, 2)) * (0.96 + 0.11 * y);
        let nose = Math.exp(-a * a * 29 - (y + 0.1) ** 2 * 18) * 0.023;
        return [
          sin(a) * w * 0.14,
          y * 0.166 - 0.009,
          0.043 + cos(a) * w * 0.133 + nose,
        ];
      },
    );
  // Preserve horizontal proportions across the front of the head.
  const uv = face.geometry.attributes.uv;
  for (let i = 0; i < uv.count; i++) {
    let x = uv.getX(i) - 0.5;
    uv.setX(i, 0.5 + x * 0.23 + Math.sin(2.91 * x) * 0.385);
  }
  let styles = [];
  for (let h = 0; h < 3; h++) {
    let group = add(head, new T.Group());
    styles.push(group);
    grid(group, hairMat, 88, 21, (u, v) => {
      let a = u * 2 * pi,
        back = (1 - cos(a)) * 0.5,
        edge =
          0.97 +
          Math.min(1, back * 2.5) * (h == 1 ? 0.72 : 1.39) +
          0.052 * sin(21 * a) +
          0.04 * cos(11 * a);
      let t = (1 - v) * edge,
        r = sin(t) * (0.151 + 0.003 * sin(37 * a + 2 * v));
      return [
        r * sin(a),
        0.022 +
          0.182 * cos(t) -
          (h == 1 ? 0.26 * Math.min(1, back * 2.2) * Math.pow(1 - v, 4) : 0),
        0.005 + r * cos(a) * 1.09,
      ];
    });
    if (h == 2) {
      oval(group, hairMat, 0, 0.102, -0.147, 0.077, 0.081, 0.085);
      shape(group, hairMat, [
        [-0.37, 0.006, 0.01, -0.27],
        [-0.23, 0.056, 0.045, -0.265],
        [-0.06, 0.077, 0.06, -0.24],
        [0.09, 0.065, 0.064, -0.202],
        [0.14, 0.032, 0.03, -0.173],
      ]);
    }
    for (let n = 0; n < 20; n++) {
      let a = 1.09 + n * 0.215,
        back = (1 - cos(a)) * 0.5;
      pipe(
        group,
        hairMat,
        0.006,
        [0.04 * sin(a), 0.193, 0.04 * cos(a)],
        [0.132 * sin(a + 0.2), 0.117, 0.136 * cos(a + 0.2)],
        [0.152 * sin(a + 0.09), 0.02, 0.163 * cos(a + 0.09)],
        [
          (h == 1 ? 0.15 : 0.107) * sin(a),
          h == 1 ? -0.18 * back - 0.06 * sin(n * 3) : -0.071,
          0.13 * cos(a),
        ],
      );
    }
  }
  let profile = {
    root,
    head,
    body,
    jacket,
    styles,
    face,
    visor,
    name: courier ? "Echo" : "Kite",
    hair: courier ? 2 : 0,
    image: null,
    photo,
    zoom: 1,
    panX: 0,
    panY: 0,
    phase: 0,
    refresh() {
      styles.forEach((g, i) => (g.visible = i === this.hair));
      face.visible = !!this.image;
      visor.visible = !this.image;
      if (!this.image) {
        photo.clearRect(0, 0, 384, 512);
        map.needsUpdate = true;
        return;
      }
      let im = this.image,
        k = Math.max(384 / im.width, 512 / im.height) * this.zoom,
        w = im.width * k,
        h = im.height * k;
      photo.fillStyle = "#835747";
      photo.fillRect(0, 0, 384, 512);
      photo.drawImage(
        im,
        (384 - w) / 2 + this.panX * w * 0.65,
        (512 - h) / 2 + this.panY * h * 0.65,
        w,
        h,
      );
      map.needsUpdate = true;
    },
    pose(t, dt, speed, hide = false) {
      this.phase += speed * dt * 4.7;
      let a = sin(this.phase) * Math.min(1, speed * 0.56),
        c = +hide;
      body.position.y = 0.017 * Math.abs(a) + sin(t * 2) * 0.004 - 0.36 * c;
      body.rotation.x = 0.042 + speed * 0.02 + 0.66 * c;
      body.position.z = -0.034 - speed * 0.016 - 0.51 * c;
      body.rotation.y = a * 0.075;
      head.rotation.y = sin(t * 1.04) * 0.07;
      for (let i = 0; i < 2; i++) {
        let k = i ? 1 : -1;
        arms[i].rotation.x = k * a * 0.44 - 0.072 - 0.53 * c;
        legs[i].position.y = 0.864 - 0.36 * c;
        legs[i].rotation.x = -k * a * 0.53 - 1.13 * c;
        calves[i].rotation.x =
          Math.max(0, -k * cos(this.phase)) * 0.62 * Math.min(1, speed) +
          1.95 * c;
      }
    },
  };
  profile.refresh();
  return profile;
}
