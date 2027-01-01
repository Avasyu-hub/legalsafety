// People made from simple shapes: they breathe, blink, look at each other, and move their mouths when they speak.
import { T, bake, box, lathe, mat, put, tube } from "./kit.js";

export const SKIN = ["#b87d55", "#9c6440", "#c98f66", "#85532f", "#d3a078"];
const bump = (x, w) => Math.exp(-(x * x) / (2 * w * w));

function headGeometry(soft, fine) {
  const g = new T.SphereGeometry(1, fine ? 48 : 22, fine ? 40 : 18), p = g.attributes.position;
  for (let i = 0; i < p.count; i += 1) {
    let x = p.getX(i), y = p.getY(i), z = p.getZ(i);
    const low = Math.max(0, -y), front = Math.max(0, z);
    const narrow = 1 - (soft ? 0.33 : 0.25) * low ** 1.7;
    const nx = x;
    x *= narrow; z *= 1 - 0.2 * low * (z < 0 ? 1.6 : 0.35);
    z += front * (0.17 * bump(nx, 0.105) * bump(y + 0.17, 0.1) + 0.09 * bump(nx, 0.075) * bump(y - 0.02, 0.15)); // nose
    z += front * 0.075 * bump(nx, 0.24) * bump(y + 0.52, 0.13); // lips stand out a little
    z -= front * 0.085 * bump(Math.abs(nx) - 0.36, 0.14) * bump(y - 0.1, 0.12); // eye sockets
    z += front * 0.035 * bump(y - 0.27, 0.08); // brow
    z += front * 0.07 * bump(nx, 0.2) * bump(y + 0.82, 0.16); // chin
    x += Math.sign(nx) * 0.035 * bump(y + 0.15, 0.2) * front; // cheeks
    p.setXYZ(i, x * 0.094, y * 0.128, z * 0.108);
  }
  g.computeVertexNormals();
  return g;
}
// Hair follows a drawn hairline: front, temples, above the ears, and down to the neck.
function hairGeometry(style, woman, fine) {
  const around = fine ? 72 : 30, down = fine ? 22 : 9, position = [], uv = [], index = [], turn = Math.PI;
  const line = (stops, a) => { for (let i = 1; i < stops.length; i += 1) if (a <= stops[i][0]) { const [a0, v0] = stops[i - 1], [a1, v1] = stops[i], k = (a - a0) / (a1 - a0); return v0 + (v1 - v0) * k * k * (3 - 2 * k); } return stops.at(-1)[1]; };
  const low = woman ? [[0, 0.29], [0.35, 0.34], [0.8, 0.47], [1.25, 0.56], [1.6, 0.6], [2.1, 0.68], [turn, 0.72]] : [[0, 0.315], [0.45, 0.325], [0.8, 0.3], [1.05, 0.42], [1.28, 0.58], [1.45, 0.53], [1.75, 0.5], [2.2, 0.63], [turn, 0.69]];
  const high = style === "bald" ? [[0, 0.33], [1, 0.3], [1.2, 0.4], [1.7, 0.36], [turn, 0.36]] : [[0, 0], [turn, 0]];
  for (let j = 0; j <= down; j += 1) for (let i = 0; i <= around; i += 1) {
    const phi = -Math.PI + (i / around) * Math.PI * 2, a = Math.abs(phi), t0 = line(high, a), t1 = Math.max(t0 + 0.001, line(low, a)), u = j / down, theta = (t0 + (t1 - t0) * u) * Math.PI;
    const edge = Math.min(1, (1 - u) * 5) * (style === "bald" ? Math.min(1, u * 5) : 1), parting = woman ? Math.exp(-((phi * 9) ** 2)) * Math.max(0, 1 - theta / 1.5) : Math.exp(-(((phi - 0.55) * 8) ** 2)) * Math.max(0, 1 - theta / 1.3);
    const thick = (style === "bald" ? 0.035 : woman ? 0.085 : 0.1 + 0.05 * Math.max(0, Math.cos(phi)) * Math.max(0, Math.cos(theta))) * edge - parting * 0.05 + edge * 0.008 * Math.sin(phi * 47 + theta * 6) + 0.006, k = style === "bald" && a < 1.02 ? 0.94 : 1 + thick, neckIn = Math.max(0, -Math.cos(theta));
    position.push(Math.sin(theta) * Math.sin(phi) * 0.094 * k * (1 - neckIn * 0.2), Math.cos(theta) * 0.128 * k, Math.sin(theta) * Math.cos(phi) * 0.108 * k * (1 - neckIn * 0.25)); uv.push(i / around, u);
  }
  for (let j = 0; j < down; j += 1) for (let i = 0; i < around; i += 1) { const a = j * (around + 1) + i, b = a + around + 1; index.push(a, b, a + 1, b, b + 1, a + 1); }
  const g = new T.BufferGeometry(); g.setAttribute("position", new T.Float32BufferAttribute(position, 3)); g.setAttribute("uv", new T.Float32BufferAttribute(uv, 2)); g.setIndex(index); g.computeVertexNormals();
  return g;
}
const shared = {};
const once = (key, make) => (shared[key] ??= make());
export const forgetPeople = () => { for (const k of Object.keys(shared)) { shared[k].dispose?.(); delete shared[k]; } };
let fine = true; // only people who speak are seen close up
const ball = () => once(`ball${fine}`, () => new T.SphereGeometry(1, fine ? 24 : 12, fine ? 18 : 8));
const limb = (r, l) => once(`limb${r}|${l}${fine}`, () => new T.CapsuleGeometry(r, l, fine ? 6 : 3, fine ? 14 : 8));
const blob = (parent, material, x, y, z, sx, sy, sz, o) => { const m = put(parent, ball(), material, x, y, z, o); m.scale.set(sx, sy, sz); return m; };

/** look: {skin, hair: "short"|"bald"|"bun"|"long"|"scarf", hairColor, outfit: "advocate"|"judge"|"suit"|"sari"|"kurta"|"police"|"shirt", color, glasses, moustache, woman, seated} */
export function person(look = {}) {
  const { skin = SKIN[0], hair = "short", hairColor = "#17110e", outfit = "shirt", color = "#dfe5ea", glasses = false, moustache = false, woman = false, seated = false, face = true, speaks = false } = look;
  const root = new T.Group(), body = new T.Group();
  fine = speaks;
  root.add(body);
  const skinMat = mat(skin, 0.62), robed = outfit === "advocate" || outfit === "judge";
  const cloth = mat({ advocate: "#15151a", judge: "#131317", suit: color, police: "#b59a63", sari: color, kurta: color, shirt: color }[outfit], outfit === "sari" ? 0.55 : 0.86);
  const lower = mat({ police: "#a98f5a", kurta: "#e9e3d5", shirt: "#30363f", suit: color }[outfit] || "#17171b", 0.9);
  const hip = seated ? 0.47 : 0.88;
  body.position.y = hip;

  // Legs
  if (outfit === "sari") put(root, lathe(seated ? [[0.24, 0], [0.25, 0.3], [0.2, 0.5]] : [[0.25, 0], [0.22, 0.4], [0.17, 0.92]], 24), cloth, 0, 0.01, seated ? 0.12 : 0);
  else for (const s of [-1, 1]) {
    if (seated) { put(root, limb(0.075, 0.34), lower, s * 0.1, hip + 0.02, 0.22, { rx: Math.PI / 2 }); put(root, limb(0.058, 0.34), lower, s * 0.1, 0.24, 0.43); } else put(root, limb(0.078, 0.72), lower, s * 0.095, 0.46, 0);
    blob(root, mat("#1b1512", 0.4), s * 0.1, 0.04, seated ? 0.5 : 0.05, 0.05, 0.045, 0.125);
  }

  // Trunk
  const w = woman ? 0.92 : 1;
  const trunk = put(body, lathe([[0.01, 0], [0.165, 0.005], [0.158, 0.12], [0.16, 0.24], [0.184, 0.36], [0.19, 0.43], [0.172, 0.49], [0.12, 0.535], [0.06, 0.56], [0.05, 0.57]], 32), cloth);
  trunk.scale.set(w, 1, 0.68);
  put(body, limb(0.049, 0.06), skinMat, 0, 0.585, 0.004, { rx: 0.1 });
  const white = mat("#f6f4ee", 0.75, { side: T.DoubleSide });
  if (robed || outfit === "suit") { const front = put(body, lathe([[0.168, 0.1], [0.166, 0.24], [0.19, 0.36], [0.195, 0.43], [0.177, 0.49], [0.125, 0.54], [0.066, 0.57]], 12, -0.34, 0.68), white, 0, 0, 0, { cast: false }); front.scale.set(w, 1, 0.7); }
  if (robed) { // white bands at the neck
    put(body, lathe([[0.056, 0.548], [0.058, 0.585]], 20), white, 0, 0, 0.003, { cast: false });
    for (const s of [-1, 1]) box(body, 0.032, 0.135, 0.007, white, s * 0.021, 0.49, 0.122, { rz: s * 0.16, rx: -0.3, cast: false });
  }
  if (outfit === "suit" && !woman) { box(body, 0.036, 0.3, 0.008, mat("#7b2430", 0.6), 0, 0.36, 0.137, { rx: -0.02, cast: false }); }
  if (robed) { // open gown with lapels
    const gown = mat(outfit === "judge" ? "#0f0f13" : "#121216", 0.92, { side: T.DoubleSide });
    const hem = seated ? -0.05 : -0.5;
    const g = put(body, lathe([[0.27, hem], [0.225, 0.05], [0.205, 0.25], [0.216, 0.36], [0.222, 0.43], [0.2, 0.5], [0.14, 0.55], [0.076, 0.585]], 36, 0.5, Math.PI * 2 - 1), gown);
    g.scale.set(w, 1, 0.74);
  }
  if (outfit === "sari") { // the cloth over the left shoulder
    const fold = put(body, new T.TorusGeometry(0.2, 0.05, 10, 30, Math.PI * 1.25), cloth, 0, 0.28, 0, { rz: -0.72, rx: 0.1 }); fold.scale.set(1.02, 1.12, 1.5);
    put(body, lathe([[0.168, 0.2], [0.187, 0.38], [0.182, 0.46]], 24), mat(look.trim || "#c79a3a", 0.5)).scale.set(w * 1.01, 1, 0.69);
  }
  if (outfit === "kurta" && !seated) put(body, lathe([[0.24, -0.38], [0.19, 0], [0.16, 0.14]], 28), cloth).scale.set(1, 1, 0.8);
  if (outfit === "police") { const belt = put(body, lathe([[0.167, 0.05], [0.168, 0.1]], 28), mat("#3a2415", 0.5)); belt.scale.set(1, 1, 0.7); box(body, 0.05, 0.045, 0.01, mat("#d9b64c", 0.3, { metalness: 0.8 }), 0, 0.075, 0.118); }

  // Arms: shoulder and elbow can bend
  const arms = [-1, 1].map((s) => {
    const shoulder = new T.Group(), elbow = new T.Group(), bare = outfit === "sari" || outfit === "police";
    shoulder.position.set(s * (robed ? 0.18 : 0.163) * w, 0.447, 0); body.add(shoulder);
    blob(shoulder, cloth, s * -0.014, 0.0, 0, 0.056, 0.06, robed ? 0.07 : 0.058);
    put(shoulder, limb(0.05, 0.2), cloth, 0, -0.13, 0);
    elbow.position.y = -0.27; shoulder.add(elbow);
    put(elbow, limb(bare ? 0.036 : 0.043, 0.18), bare ? skinMat : cloth, 0, -0.11, 0);
    if (robed) put(elbow, lathe([[0.066, -0.19], [0.054, 0.02]], 16), mat("#121216", 0.92, { side: T.DoubleSide }));
    if (robed || outfit === "suit") tube(elbow, 0.036, 0.036, 0.03, white, 0, -0.215, 0);
    blob(elbow, skinMat, 0, -0.27, 0.005, 0.03, 0.05, 0.02);
    if (speaks) for (let i = 0; i < 4; i += 1) put(elbow, limb(0.0085, 0.04), skinMat, (i - 1.5) * 0.015, -0.325, 0.006, { cast: false });
    put(elbow, limb(0.0095, 0.03), skinMat, s * -0.032, -0.275, 0.014, { rz: s * -0.55, cast: false });
    shoulder.rotation.z = s * 0.1; shoulder.rotation.x = seated ? -0.75 : -0.06; elbow.rotation.x = seated ? -0.95 : -0.16;
    return { shoulder, elbow, rest: [shoulder.rotation.x, elbow.rotation.x] };
  });

  // Head
  const neck = new T.Group(), parts = {};
  neck.position.y = 0.606; body.add(neck);
  const head = new T.Group(); head.position.y = 0.115; neck.add(head);
  put(head, once(`head${woman}${speaks}`, () => headGeometry(woman, speaks)), skinMat);
  const hairMat = mat(hairColor, 0.72);
  for (const s of [-1, 1]) blob(head, skinMat, s * 0.092, -0.002, -0.006, 0.012, 0.03, 0.019);
  if (hair !== "scarf") put(head, once(`hair${hair}${woman}${speaks}`, () => hairGeometry(hair, woman, speaks)), hair === "bald" ? mat("#a39f99", 0.95) : hairMat, 0, 0.002, -0.002);
  if (hair === "bun") blob(head, hairMat, 0, -0.012, -0.13, 0.044, 0.044, 0.038);
  if (hair === "long") { blob(head, hairMat, 0, -0.12, -0.068, 0.088, 0.15, 0.04); for (const s of [-1, 1]) blob(head, hairMat, s * 0.082, -0.06, -0.03, 0.018, 0.1, 0.034); }
  if (hair === "scarf") { const c = put(head, new T.SphereGeometry(1, 32, 24, 0, Math.PI * 2, 0, Math.PI * 0.6), cloth, 0, 0.006, -0.012, { rx: -0.62 }); c.scale.set(0.112, 0.14, 0.128); blob(head, cloth, 0, -0.1, -0.05, 0.1, 0.1, 0.06); }
  if (outfit === "police") { const cap = mat("#8d7442", 0.85); tube(head, 0.128, 0.104, 0.055, cap, 0, 0.115, -0.005); tube(head, 0.1, 0.1, 0.035, mat("#2a1a10", 0.5), 0, 0.083, -0.003); blob(head, mat("#1a1310", 0.25), 0, 0.075, 0.1, 0.075, 0.006, 0.05); }
  if (face) {
    const grey = ["#cfccc6", "#9a958e"].includes(hairColor), brow = mat(grey ? "#a8a39b" : "#1a1310", 0.9);
    for (const s of [-1, 1]) {
      const eye = new T.Group(); eye.position.set(s * 0.0345, 0.0125, 0.0875); head.add(eye);
      blob(eye, mat("#ebe5dc", 0.3), 0, 0, 0, 0.0148, 0.0092, 0.0105, { cast: false }); blob(eye, mat("#2b1a10", 0.15), 0, -0.0003, 0.0066, 0.0084, 0.0086, 0.0052, { cast: false });
      const lid = blob(eye, skinMat, 0, 0.0074, 0.0006, 0.0176, 0.0078, 0.0122, { cast: false });
      (parts.lids ??= []).push(lid);
      put(eye, once("lash", () => new T.TorusGeometry(0.0158, 0.0013, 6, 18, Math.PI * 0.72)), mat("#1a100c", 0.9), 0, -0.0075, 0.0068, { rz: Math.PI * 0.14, cast: false });
      const b = put(head, limb(0.0038, 0.026), brow, s * 0.0365, 0.033, 0.0985, { rz: Math.PI / 2 - s * 0.03, ry: s * 0.25, cast: false }); (parts.brows ??= []).push(b);
      if (glasses) { const rim = mat("#2a2a2e", 0.35, { metalness: 0.5 }); put(head, once("rim", () => new T.TorusGeometry(0.0235, 0.0019, 8, 28)), rim, s * 0.035, 0.011, 0.107, { cast: false }); box(head, 0.003, 0.003, 0.1, rim, s * 0.0835, 0.016, 0.057, { ry: s * -0.28, cast: false }); if (s > 0) box(head, 0.014, 0.003, 0.003, rim, 0, 0.014, 0.111, { cast: false }); }
    }
    const lip = mat(new T.Color(skin).lerp(new T.Color(woman ? "#8e2f33" : "#7a3b30"), woman ? 0.6 : 0.42).getStyle(), 0.5);
    parts.hole = blob(head, mat("#33100f", 0.9), 0, -0.0655, 0.0975, 0.021, 0.0016, 0.006, { cast: false });
    blob(head, lip, 0, -0.0612, 0.0982, 0.0255, 0.0042, 0.006, { cast: false });
    parts.lip = blob(head, lip, 0, -0.0695, 0.0975, 0.021, 0.0056, 0.0066, { cast: false });
    if (moustache) for (const s of [-1, 1]) put(head, limb(0.0052, 0.019), mat(grey ? "#8f8a83" : "#17110e", 0.95), s * 0.0135, -0.0515, 0.1045, { rz: Math.PI / 2 + s * 0.3, ry: s * 0.3, cast: false });
  }

  // --- Movement ----------------------------------------------------------------------------------
  const phase = Math.random() * 9, aim = new T.Vector3(), here = new T.Vector3(), turn = new T.Quaternion();
  let talk = 0, blink = 1 + Math.random() * 3, yaw = 0, pitch = 0;
  const self = { root, head, target: null, talking: false, tick(t, dt) {
    const k = 1 - Math.exp(-dt * 7);
    body.scale.y = 1 + Math.sin(t * 1.5 + phase) * 0.004;
    talk += ((self.talking ? 1 : 0) - talk) * k;
    let wantYaw = Math.sin(t * 0.33 + phase) * 0.07, wantPitch = Math.sin(t * 0.47 + phase) * 0.02;
    if (self.target) {
      head.getWorldPosition(here); aim.copy(self.target).sub(here).applyQuaternion(root.getWorldQuaternion(turn).invert());
      wantYaw += T.MathUtils.clamp(Math.atan2(aim.x, aim.z), -1.05, 1.05); wantPitch += T.MathUtils.clamp(-Math.atan2(aim.y, Math.hypot(aim.x, aim.z)), -0.4, 0.45);
    }
    wantPitch += talk * Math.sin(t * 3.1 + phase) * 0.045; wantYaw += talk * Math.sin(t * 1.3) * 0.06;
    yaw += (wantYaw - yaw) * k * 0.6; pitch += (wantPitch - pitch) * k * 0.6;
    neck.rotation.set(pitch, yaw, talk * Math.sin(t * 1.9) * 0.03);
    if (parts.hole) {
      const open = talk * Math.max(0, 0.45 + 0.4 * Math.sin(t * 13.1) + 0.3 * Math.sin(t * 7.7 + 1) + 0.2 * Math.sin(t * 21.3));
      parts.hole.scale.y = 0.0016 + open * 0.0062; parts.hole.position.y = -0.0655 - open * 0.003; parts.lip.position.y = -0.0695 - open * 0.007;
      blink -= dt; const shut = blink < 0.13 && blink > 0 ? 1 : 0; if (blink <= 0) blink = 2 + Math.random() * 4;
      for (const l of parts.lids) { l.scale.y = shut ? 0.0125 : 0.0078; l.position.y = shut ? 0 : 0.0074; }
      for (const b of parts.brows) b.position.y = 0.033 + talk * Math.max(0, Math.sin(t * 2.3)) * 0.005;
    }
    arms.forEach((a, i) => {
      const wave = talk * (0.5 + 0.5 * Math.sin(t * (i ? 1.7 : 1.25) + phase + i * 2));
      a.shoulder.rotation.x = a.rest[0] - wave * (seated ? 0.16 : 0.42); a.elbow.rotation.x = a.rest[1] - wave * (seated ? 0.3 : 1.0);
    });
  } };
  // Keep only what moves. People who never speak do not move their arms.
  root.userData.live = body.userData.live = neck.userData.live = true;
  for (const p of [parts.hole, parts.lip, ...(parts.lids || []), ...(parts.brows || [])]) if (p && speaks) p.userData.live = true;
  for (const a of arms) a.shoulder.userData.live = a.elbow.userData.live = speaks;
  for (const o of [root, body, neck, ...(speaks ? arms.flatMap((a) => [a.shoulder, a.elbow]) : [])]) bake(o);
  if (!speaks) { parts.hole = null; arms.length = 0; }
  return self;
}

// Nyaya the owl, your coach.
export function owl() {
  fine = true;
  const g = new T.Group(), teal = mat("#0b6f66", 0.7), pale = mat("#dcf1ee", 0.8), gold = mat("#e9c349", 0.35, { metalness: 0.4 }), dark = mat("#0f1c2c", 0.4);
  blob(g, teal, 0, 0.15, 0, 0.105, 0.145, 0.095); blob(g, pale, 0, 0.12, 0.035, 0.072, 0.095, 0.07); blob(g, teal, 0, 0.3, 0, 0.1, 0.088, 0.088);
  for (const s of [-1, 1]) {
    blob(g, mat("#ffffff", 0.3), s * 0.042, 0.305, 0.062, 0.04, 0.04, 0.03); blob(g, dark, s * 0.038, 0.305, 0.087, 0.018, 0.019, 0.009); blob(g, mat("#ffffff", 0.2), s * 0.032, 0.313, 0.095, 0.005, 0.005, 0.004);
    put(g, new T.ConeGeometry(0.025, 0.06, 10), teal, s * 0.065, 0.385, 0, { rz: s * -0.35 }); blob(g, mat("#085049", 0.7), s * 0.1, 0.16, 0, 0.022, 0.09, 0.06); blob(g, gold, s * 0.035, 0.01, 0.06, 0.026, 0.012, 0.035);
  }
  put(g, new T.ConeGeometry(0.014, 0.035, 10), gold, 0, 0.285, 0.1, { rx: 2.5 });
  const beak = put(g, new T.ConeGeometry(0.01, 0.026, 8), mat("#c99a2a", 0.5), 0, 0.272, 0.093, { rx: 2.7 }); beak.userData.live = true;
  tube(g, 0.062, 0.068, 0.045, dark, 0, 0.39, -0.005); box(g, 0.19, 0.01, 0.19, dark, 0, 0.416, -0.005, { ry: Math.PI / 4 }); box(g, 0.004, 0.07, 0.004, gold, 0.11, 0.385, 0.0);
  bake(g); g.userData.live = true; g.talking = false;
  let lively = 0, turn = null; // she bobs and opens her beak while she gives a tip
  g.tick = (t, dt) => { turn ??= g.rotation.y; lively += ((g.talking ? 1 : 0) - lively) * Math.min(1, dt * 6); g.rotation.y = turn + Math.sin(t * 1.7) * 0.09 * lively; g.rotation.z = Math.sin(t * 2.3) * 0.045 * lively; beak.position.y = 0.272 - Math.abs(Math.sin(t * 9) * Math.sin(t * 3.7)) * 0.014 * lively; };
  return g;
}
