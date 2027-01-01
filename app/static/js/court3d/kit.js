// Shared pieces for the 3D court: materials, drawn textures and small shape helpers. No image files are needed.
import * as T from "../../vendor/three.js";

const mats = new Map();
export function mat(color, rough = 0.8, extra = {}) {
  const key = `${color}|${rough}|${JSON.stringify(extra)}`;
  if (!mats.has(key)) mats.set(key, new T.MeshStandardMaterial({ color, roughness: rough, ...extra }));
  return mats.get(key);
}

// A small repeatable random source, so one city always looks the same.
export function dice(seed = 7) {
  let s = [...String(seed)].reduce((a, c) => (a * 31 + c.charCodeAt(0)) >>> 0, 7) || 1;
  return () => { s = (s * 1664525 + 1013904223) >>> 0; return s / 4294967296; };
}

const drawn = new Map();
function texture(key, w, h, draw) {
  if (!drawn.has(key)) {
    const c = document.createElement("canvas");
    c.width = w; c.height = h;
    draw(c.getContext("2d"), w, h, dice(key));
    const t = new T.CanvasTexture(c);
    t.colorSpace = T.SRGBColorSpace; t.wrapS = t.wrapT = T.RepeatWrapping; t.anisotropy = 4;
    drawn.set(key, t);
  }
  return drawn.get(key);
}
const shade = (hex, by) => `#${new T.Color(hex).offsetHSL(0, 0, by).getHexString()}`;

const PAINT = {
  wood(g, w, h, r, base) {
    g.fillStyle = base; g.fillRect(0, 0, w, h);
    for (let i = 0; i < 150; i += 1) {
      const x = r() * w, sway = 3 + r() * 9;
      g.strokeStyle = shade(base, (r() - 0.55) * 0.07); g.globalAlpha = 0.4; g.lineWidth = 0.6 + r() * 2.4;
      g.beginPath(); g.moveTo(x, 0); g.bezierCurveTo(x + sway, h * 0.3, x - sway, h * 0.6, x, h); g.stroke();
    }
    g.globalAlpha = 1;
  },
  plaster(g, w, h, r, base) {
    g.fillStyle = base; g.fillRect(0, 0, w, h);
    for (let i = 0; i < 500; i += 1) { g.fillStyle = shade(base, (r() - 0.5) * 0.05); g.globalAlpha = 0.25; g.beginPath(); g.arc(r() * w, r() * h, 2 + r() * 16, 0, 7); g.fill(); }
    g.globalAlpha = 1;
  },
  blocks(g, w, h, r, base, rows = 8, cols = 4) {
    const bh = h / rows, bw = w / cols;
    g.fillStyle = shade(base, -0.14); g.fillRect(0, 0, w, h);
    for (let y = 0; y < rows; y += 1) for (let x = -1; x < cols; x += 1) { g.fillStyle = shade(base, (r() - 0.5) * 0.07); g.fillRect(x * bw + (y % 2 ? bw / 2 : 0) + 1, y * bh + 1, bw - 2, bh - 2); }
  },
  brick(g, w, h, r, base) { PAINT.blocks(g, w, h, r, base, 28, 9); },
  tiles(g, w, h, r, base) {
    const n = 4, s = w / n;
    for (let y = 0; y < n; y += 1) for (let x = 0; x < n; x += 1) {
      g.fillStyle = shade(base, (r() - 0.5) * 0.04 + ((x + y) % 2 ? -0.035 : 0)); g.fillRect(x * s, y * s, s, s);
      for (let i = 0; i < 70; i += 1) { g.fillStyle = shade(base, (r() - 0.5) * 0.3); g.globalAlpha = 0.35; g.fillRect(x * s + r() * s, y * s + r() * s, 1.6, 1.6); }
      g.globalAlpha = 1; g.strokeStyle = shade(base, -0.16); g.lineWidth = 1.5; g.strokeRect(x * s, y * s, s, s);
    }
  },
  roof(g, w, h, r, base) { for (let y = 0; y < 12; y += 1) for (let x = 0; x < 12; x += 1) { g.fillStyle = shade(base, (r() - 0.5) * 0.12 - (y % 2 ? 0.02 : 0)); g.beginPath(); g.roundRect((x * w) / 12, (y * h) / 12, w / 12 - 1, h / 12 + 4, 8); g.fill(); } },
  grass(g, w, h, r, base) { g.fillStyle = base; g.fillRect(0, 0, w, h); for (let i = 0; i < 2600; i += 1) { g.fillStyle = shade(base, (r() - 0.5) * 0.14); g.fillRect(r() * w, r() * h, 1.5, 4); } },
};
export function surface(kind, color, rough = 0.8, repeat = [1, 1]) {
  const key = `s|${kind}|${color}|${rough}|${repeat}`;
  if (!mats.has(key)) {
    const map = texture(`${kind}${color}`, 512, 512, (g, w, h, r) => PAINT[kind](g, w, h, r, color)).clone();
    map.repeat.set(...repeat); map.needsUpdate = true;
    mats.set(key, new T.MeshStandardMaterial({ map, roughness: rough, bumpMap: kind === "wood" || kind === "plaster" ? null : map, bumpScale: 0.6 }));
  }
  return mats.get(key);
}

// A sign: text painted on a board, sized to fit.
export function sign(lines, { w = 4, h = 0.6, bg = "#10202f", ink = "#e9c349", glow = 0 } = {}) {
  const px = 1024, py = Math.round((px * h) / w);
  const map = texture(`sign${lines}${w}${h}${bg}${ink}`, px, py, (g) => {
    g.fillStyle = bg; g.fillRect(0, 0, px, py); g.strokeStyle = ink; g.lineWidth = 6; g.strokeRect(10, 10, px - 20, py - 20);
    g.fillStyle = ink; g.textAlign = "center"; g.textBaseline = "middle";
    lines.forEach((text, i) => {
      let size = (py / lines.length) * (i ? 0.46 : 0.6);
      do { g.font = `700 ${size}px "Plus Jakarta Sans", sans-serif`; size *= 0.94; } while (g.measureText(text).width > px * 0.9);
      g.fillText(text, px / 2, (py * (i + 0.5)) / lines.length + (lines.length > 1 ? (i ? -6 : 8) : 0));
    });
  });
  return new T.Mesh(new T.PlaneGeometry(w, h), new T.MeshStandardMaterial({ map, roughness: 0.6, emissive: glow ? "#ffffff" : "#000000", emissiveMap: glow ? map : null, emissiveIntensity: glow }));
}

// --- Shapes ------------------------------------------------------------------------------------
export function put(parent, geometry, material, x = 0, y = 0, z = 0, { cast = true, receive = true, rx = 0, ry = 0, rz = 0 } = {}) {
  const m = new T.Mesh(geometry, material);
  m.position.set(x, y, z); m.rotation.set(rx, ry, rz); m.castShadow = cast; m.receiveShadow = receive;
  parent.add(m);
  return m;
}
export const box = (parent, w, h, d, material, x, y, z, o) => put(parent, new T.BoxGeometry(w, h, d), material, x, y, z, o);
export const tube = (parent, r1, r2, h, material, x, y, z, o = {}) => put(parent, new T.CylinderGeometry(r1, r2, h, o.sides || 18), material, x, y, z, o);

// Many copies of one shape in a single draw. places: [x, y, z, ry?, scale?, color?]
export function copies(parent, geometry, material, places, { cast = true } = {}) {
  const m = new T.InstancedMesh(geometry, material, places.length), o = new T.Object3D(), c = new T.Color();
  places.forEach(([x, y, z, ry = 0, s = 1, color], i) => {
    o.position.set(x, y, z); o.rotation.set(0, ry, 0); if (Array.isArray(s)) o.scale.set(...s); else o.scale.setScalar(s);
    o.updateMatrix(); m.setMatrixAt(i, o.matrix); if (color) m.setColorAt(i, c.set(color));
  });
  m.castShadow = cast; m.receiveShadow = true; m.computeBoundingSphere();
  parent.add(m);
  return m;
}

// Window and door outlines. The bottom middle is at 0,0.
export function arch(type, w, h, Kind = T.Shape) {
  const s = new Kind(), a = w / 2;
  s.moveTo(-a, 0); s.lineTo(a, 0);
  if (type === "round") { s.lineTo(a, h - a); s.absarc(0, h - a, a, 0, Math.PI, false); }
  else if (type === "pointed") { const y = h - w * 0.95; s.lineTo(a, y); s.quadraticCurveTo(a * 0.95, y + w * 0.58, 0, h); s.quadraticCurveTo(-a * 0.95, y + w * 0.58, -a, y); }
  else if (type === "ogee") { const y = h - w * 0.85; s.lineTo(a, y); s.bezierCurveTo(a, y + w * 0.45, a * 0.28, y + w * 0.5, 0, h); s.bezierCurveTo(-a * 0.28, y + w * 0.5, -a, y + w * 0.45, -a, y); }
  else if (type === "cusped") {
    const y = h - w * 0.72; s.lineTo(a, y);
    const p = [[a, y], [a * 0.82, y + w * 0.27], [a * 0.46, y + w * 0.5], [0, h], [-a * 0.46, y + w * 0.5], [-a * 0.82, y + w * 0.27], [-a, y]];
    for (let i = 1; i < p.length; i += 1) { const [x0, y0] = p[i - 1], [x1, y1] = p[i]; s.quadraticCurveTo((x0 + x1) / 2 + Math.sign(x0 + x1) * w * 0.1, (y0 + y1) / 2 + w * 0.09, x1, y1); }
  } else { s.lineTo(a, h); s.lineTo(-a, h); }
  s.lineTo(-a, 0);
  return s;
}
export function archFrame(type, w, h, t, depth) {
  const outer = arch(type, w + t * 2, h + t * (type === "flat" ? 1 : 1.5));
  outer.holes.push(arch(type, w, h, T.Path));
  return new T.ExtrudeGeometry(outer, { depth, bevelEnabled: false, curveSegments: 10 });
}
export const lathe = (points, sides = 32, from = 0, sweep = Math.PI * 2) => new T.LatheGeometry(points.map(([x, y]) => new T.Vector2(x, y)), sides, from, sweep);

// Join everything that does not move into one mesh per material: far fewer draw calls, so phones stay smooth.
// Anything marked userData.live (and what is inside it) is left alone.
export function bake(root) {
  root.updateMatrixWorld(true);
  const sets = new Map(), back = root.matrixWorld.clone().invert(), gone = [];
  const visit = (o) => {
    for (const c of o.children) {
      if (c.userData.live) continue;
      if (c.isMesh && !c.isInstancedMesh && !Array.isArray(c.material) && !c.material.transparent && c.geometry.attributes.normal && c.geometry.attributes.uv && !c.geometry.attributes.color) {
        const key = `${c.material.uuid}${c.castShadow}${c.receiveShadow}`;
        if (!sets.has(key)) sets.set(key, []);
        sets.get(key).push(c); gone.push(c);
      }
      visit(c);
    }
  };
  visit(root);
  const m = new T.Matrix4(), n = new T.Matrix3(), v = new T.Vector3();
  for (const list of sets.values()) {
    const position = [], normal = [], uv = [], index = [];
    for (const mesh of list) {
      const g = mesh.geometry, start = position.length / 3, { position: p, normal: q, uv: t } = g.attributes;
      m.multiplyMatrices(back, mesh.matrixWorld); n.getNormalMatrix(m);
      for (let i = 0; i < p.count; i += 1) { v.fromBufferAttribute(p, i).applyMatrix4(m); position.push(v.x, v.y, v.z); v.fromBufferAttribute(q, i).applyMatrix3(n).normalize(); normal.push(v.x, v.y, v.z); uv.push(t.getX(i), t.getY(i)); }
      if (g.index) for (let i = 0; i < g.index.count; i += 1) index.push(start + g.index.getX(i)); else for (let i = 0; i < p.count; i += 1) index.push(start + i);
    }
    const g = new T.BufferGeometry();
    g.setAttribute("position", new T.Float32BufferAttribute(position, 3)); g.setAttribute("normal", new T.Float32BufferAttribute(normal, 3)); g.setAttribute("uv", new T.Float32BufferAttribute(uv, 2)); g.setIndex(index);
    const one = new T.Mesh(g, list[0].material); one.castShadow = list[0].castShadow; one.receiveShadow = list[0].receiveShadow;
    root.add(one);
  }
  for (const c of gone) c.removeFromParent();
  return root;
}

export function free(root) {
  root.traverse((o) => { o.geometry?.dispose(); if (o.isInstancedMesh) o.dispose(); });
}
export function freeAll() {
  for (const m of mats.values()) { m.map?.dispose(); m.dispose(); }
  for (const t of drawn.values()) t.dispose();
  mats.clear(); drawn.clear();
}
export { T };
