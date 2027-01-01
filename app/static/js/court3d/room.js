// The courtroom. Its size, furniture and people depend on the type of case; its walls, windows and floor on the region.
import { T, arch, bake, archFrame, box, copies, dice, lathe, mat, put, sign, surface, tube } from "./kit.js";
import { SKIN, owl, person } from "./people.js";

const PLAN = { // width, depth, height, height of the judge's platform, wood
  consumer: { W: 10.5, D: 12, H: 3.7, rise: 0.36, wood: "#a9794c", panel: false },
  civil: { W: 11.5, D: 13.5, H: 4.7, rise: 0.6, wood: "#70431f", panel: true },
  labour: { W: 11, D: 12, H: 3.9, rise: 0.45, wood: "#8a5f38", panel: false },
  criminal: { W: 12.5, D: 15, H: 5.2, rise: 0.85, wood: "#5b331a", panel: true },
  closed: { W: 7.6, D: 9, H: 3.3, rise: 0.22, wood: "#8d6440", panel: false },
};
const BACK = -6;

export function buildRoom({ look, room: kind, accused, title, city, seed }) {
  const plan = PLAN[kind] || PLAN.civil, { W, D, H, rise } = plan, r = dice(`${seed}${kind}`), g = new T.Group(), people = [], fans = [];
  const coach = owl(); let desk3 = null, cage = null; // the court staff's desk and the dock, where there are any
  const wood = surface("wood", plan.wood, 0.5), dark = surface("wood", kind === "consumer" ? "#7d5430" : "#3f2211", 0.5), gold = mat("#d3a93c", 0.32, { metalness: 0.75 }), front = BACK + D, mid = BACK + D / 2;
  const closed = kind === "closed", inside = look.inside;
  const wall = surface("plaster", closed ? "#eadfd2" : inside.wall, 0.95, [3, 2]), dado = plan.panel ? wood : mat(kind === "labour" ? "#7f9a86" : closed ? "#b7a08e" : inside.dado, 0.85);

  // --- Shell --------------------------------------------------------------------------------------
  put(g, new T.PlaneGeometry(W, D), closed ? surface("plaster", "#8d6f5f", 1, [4, 5]) : surface("tiles", inside.floor, 0.42, [W / 2.4, D / 2.4]), 0, 0, mid, { rx: -Math.PI / 2, cast: false });
  put(g, new T.PlaneGeometry(W, D), mat("#f2ede1", 1), 0, H, mid, { rx: Math.PI / 2, cast: false });
  put(g, new T.PlaneGeometry(W, H), wall, 0, H / 2, BACK, { cast: false });
  put(g, new T.PlaneGeometry(W, H), wall, 0, H / 2, front, { ry: Math.PI, cast: false });
  for (const s of [-1, 1]) put(g, new T.PlaneGeometry(D, H), wall, (s * W) / 2, H / 2, mid, { ry: -s * (Math.PI / 2), cast: false });
  const dadoH = plan.panel ? 1.25 : 1;
  for (const s of [-1, 1]) { box(g, 0.05, dadoH, D, dado, s * (W / 2 - 0.025), dadoH / 2, mid, { cast: false }); box(g, 0.09, 0.07, D, dark, s * (W / 2 - 0.045), dadoH, mid, { cast: false }); box(g, 0.12, 0.13, D, mat("#f6f1e4", 0.9), s * (W / 2 - 0.06), H - 0.065, mid, { cast: false }); }
  box(g, W, dadoH, 0.05, dado, 0, dadoH / 2, front - 0.03, { cast: false });
  const pitched = look.roof === "pitched" && !closed && kind !== "consumer";
  if (pitched) for (let i = 1; i < 6; i += 1) box(g, W, 0.24, 0.17, dark, 0, H - 0.12, BACK + (D * i) / 6, { cast: false }); // timber beams
  else if (!closed) for (let i = 1; i < 4; i += 1) box(g, W, 0.16, 0.26, mat("#eee8da", 0.95), 0, H - 0.08, BACK + (D * i) / 4, { cast: false });

  // --- Windows: light comes in from the left ----------------------------------------------------
  const winW = closed ? 1 : kind === "consumer" ? 1.5 : 1.25, winH = closed ? 1.4 : H * 0.55, sill = closed ? 1.05 : dadoH + 0.12, type = kind === "consumer" ? "flat" : look.arch;
  const count = closed ? 2 : kind === "criminal" ? 4 : 3, glass = new T.ShapeGeometry(arch(type, winW, winH), 12), frame = archFrame(type, winW, winH, 0.1, 0.09), frameMat = mat(plan.panel ? "#4a2a15" : "#f4efe3", 0.6);
  const day = new T.MeshBasicMaterial({ color: "#fff8e6", toneMapped: false }), outside = new T.MeshBasicMaterial({ color: "#d3e6ef", toneMapped: false });
  const shaft = new T.MeshBasicMaterial({ color: "#ffe9bd", transparent: true, opacity: 0.055, blending: T.AdditiveBlending, depthWrite: false, side: T.DoubleSide }), patch = new T.MeshBasicMaterial({ color: "#ffdf9e", transparent: true, opacity: 0.2, blending: T.AdditiveBlending, depthWrite: false });
  for (let i = 0; i < count; i += 1) {
    const z = BACK + 1.9 + ((D - 3) * (i + 0.35)) / count;
    for (const s of [-1, 1]) {
      const w = new T.Group(); w.position.set(s * (W / 2 - 0.012), sill, z); w.rotation.y = -s * (Math.PI / 2); g.add(w);
      put(w, glass, s < 0 ? day : outside, 0, 0, 0.012, { cast: false, receive: false }); put(w, frame, frameMat, 0, 0, 0, { cast: false });
      const bars = type === "flat" ? winH : winH - winW * 0.5;
      for (const x of [-0.5, 0, 0.5]) box(w, 0.03, x ? bars : winH - 0.05, 0.035, frameMat, x * winW * 0.55, (x ? bars : winH - 0.05) / 2, 0.035, { cast: false });
      for (let y = 1; y < 4; y += 1) box(w, winW, 0.03, 0.035, frameMat, 0, (bars * y) / 3.4, 0.035, { cast: false });
      box(w, winW + 0.35, 0.07, 0.2, frameMat, 0, -0.03, 0.08, { cast: false });
      if (closed) for (const c of [-1, 1]) put(w, folds(0.46, winH + 0.5), surface("plaster", "#a5686a", 0.95), c * (winW / 2 + 0.06), winH / 2, 0.13, { cast: false });
    }
    if (!closed) {
      const p = put(g, glass, patch, -W / 2 + 2.9, 0.012, z + 1.3, { cast: false, receive: false, rx: -Math.PI / 2, rz: -0.55 }); p.scale.set(0.95, 1.05, 1);
      const a = [-W / 2 + 0.05, sill, z - winW / 2], b = [-W / 2 + 0.05, sill + winH * 0.92, z + winW / 2], light = new T.BufferGeometry();
      const q = (x, y, zz) => [x, y, zz], far = [[-W / 2 + 2.4, 0.02, z + 0.9], [-W / 2 + 4.3, 0.02, z + 2.2]];
      light.setAttribute("position", new T.Float32BufferAttribute([...q(...a), ...q(b[0], b[1], a[2]), ...far[1], ...q(...a), ...far[1], ...far[0], ...q(a[0], a[1], b[2]), ...q(...b), ...far[1], ...q(a[0], a[1], b[2]), ...far[1], ...far[0]], 3));
      g.add(new T.Mesh(light, shaft));
    }
  }

  // --- The judge's platform ----------------------------------------------------------------------
  const dw = closed ? 3.6 : kind === "consumer" ? 6.2 : 5.6, bench = -4;
  box(g, dw + 1, rise, 2.5, dark, 0, rise / 2, BACK + 1.25); box(g, dw + 1, 0.02, 2.5, mat("#6f1f25", 0.95), 0, rise + 0.01, BACK + 1.25, { cast: false });
  if (rise > 0.3) box(g, 0.9, rise / 2, 0.5, dark, dw / 2 + 0.95, rise / 4, BACK + 1.9);
  box(g, dw, rise + 0.7, 0.09, wood, 0, (rise + 0.7) / 2, bench + 0.3); box(g, dw + 0.24, 0.07, 0.86, dark, 0, rise + 0.73, bench);
  for (const s of [-1, 1]) box(g, 0.09, rise + 0.7, 0.72, wood, s * (dw / 2 - 0.045), (rise + 0.7) / 2, bench);
  const panels = Math.round(dw / 1.1);
  for (let i = 0; i < panels; i += 1) { const x = -dw / 2 + (dw * (i + 0.5)) / panels, ph = rise + 0.34; for (const [w, h, dx, dy] of [[dw / panels - 0.2, 0.035, 0, ph / 2], [dw / panels - 0.2, 0.035, 0, -ph / 2], [0.035, ph, -(dw / panels - 0.2) / 2, 0], [0.035, ph, (dw / panels - 0.2) / 2, 0]]) box(g, w, h, 0.03, dark, x + dx, (rise + 0.7) / 2 + dy, bench + 0.355, { cast: false }); }

  // Wall behind the judge
  const pw = closed ? 2.6 : dw * 0.86, ph = H - (closed ? 0.9 : 0.75);
  box(g, pw, ph, 0.06, wood, 0, ph / 2, BACK + 0.03, { cast: false }); box(g, pw + 0.16, 0.12, 0.14, dark, 0, ph, BACK + 0.06, { cast: false });
  if (!closed) for (let i = 0; i <= 4; i += 1) box(g, 0.09, ph, 0.1, dark, -pw / 2 + (pw * i) / 4, ph / 2, BACK + 0.06, { cast: false });
  const plate = sign([title, city].filter(Boolean), { w: Math.min(pw * 0.94, 4.4), h: closed ? 0.36 : 0.52 }); plate.position.set(0, ph - (closed ? 0.3 : 0.42), BACK + 0.13); g.add(plate);
  if (!closed) scales(g, gold, 0, ph - 1.5, BACK + 0.13, Math.min(1, (ph - rise - 1.5) / 1.9));
  if (!closed) { const clock = new T.Group(); clock.position.set(pw / 2 + 0.6, ph - 0.45, BACK + 0.05); g.add(clock); tube(clock, 0.24, 0.24, 0.05, dark, 0, 0, 0, { rx: Math.PI / 2, sides: 32 }); tube(clock, 0.21, 0.21, 0.055, mat("#fbf7ec", 0.5), 0, 0, 0.002, { rx: Math.PI / 2, sides: 32 }); box(clock, 0.014, 0.12, 0.01, dark, 0.03, 0.045, 0.035, { rz: -0.6 }); box(clock, 0.01, 0.16, 0.01, dark, -0.04, 0.06, 0.035, { rz: 0.6 }); }

  // --- People at the bench -------------------------------------------------------------------------
  const add = (spec, x, y, z, ry = 0) => { const p = person(spec); p.root.position.set(x, y, z); p.root.rotation.y = ry; g.add(p.root); people.push(p); return p; };
  const chair = (x, y, z, ry = 0, tall = 1.35, cover = "#7a2328") => { const c = new T.Group(); c.position.set(x, y, z); c.rotation.y = ry; g.add(c); box(c, 0.62, 0.09, 0.55, mat(cover, 0.7), 0, 0.44, 0); box(c, 0.62, tall - 0.4, 0.09, mat(cover, 0.7), 0, 0.44 + (tall - 0.4) / 2, -0.28, { rx: -0.06 }); box(c, 0.7, tall - 0.3, 0.05, dark, 0, 0.44 + (tall - 0.4) / 2, -0.335, { rx: -0.06 }); for (const s of [-1, 1]) { box(c, 0.07, 0.06, 0.5, dark, s * 0.33, 0.68, 0); box(c, 0.06, 0.66, 0.06, dark, s * 0.31, 0.33, 0.2); } return c; };
  const seat = BACK + 1.38, pick = () => SKIN[Math.floor(r() * SKIN.length)];
  chair(0, rise, seat, 0, closed ? 1.15 : 1.5);
  const judge = closed ? add({ outfit: "judge", speaks: true, woman: true, hair: "bun", hairColor: "#3a2b25", glasses: true, skin: SKIN[2], seated: true }, 0, rise + 0.06, seat)
    : add({ speaks: true, outfit: kind === "consumer" ? "suit" : "judge", color: "#2b3442", hair: kind === "labour" ? "short" : r() > 0.5 ? "bald" : "short", hairColor: "#cfccc6", glasses: true, moustache: kind !== "consumer", skin: pick(), seated: true }, 0, rise + 0.06, seat);
  if (kind === "consumer") { // a commission has members beside its president
    chair(-1.75, rise, seat, 0.1); chair(1.75, rise, seat, -0.1);
    add({ outfit: "sari", woman: true, hair: "bun", color: "#2f6d73", trim: "#d9b451", glasses: true, skin: pick(), seated: true }, -1.75, rise + 0.06, seat, 0.1);
    add({ outfit: "suit", color: "#4a4038", hair: "short", hairColor: "#2a2320", skin: pick(), seated: true }, 1.75, rise + 0.06, seat, -0.1);
  }
  const top = rise + 0.765;
  files(g, r, -0.95, top, bench - 0.05); files(g, r, kind === "consumer" ? -2.5 : 0.95, top, bench + 0.05); screen(g, kind === "consumer" ? 0.95 : 1.55, top, bench - 0.1, Math.PI + 0.7); box(g, 0.32, 0.014, 0.22, mat("#fbf8ef", 0.9), -0.12, top + 0.01, bench - 0.08, { ry: 0.1 });
  const nameplate = sign([kind === "consumer" ? "President" : kind === "labour" ? "Presiding Officer" : "Magistrate".replace("Magistrate", kind === "civil" ? "Civil Judge" : "Magistrate")], { w: 0.5, h: 0.11, bg: "#3a2011" }); nameplate.position.set(0, top + 0.07, bench + 0.36); g.add(nameplate); box(g, 0.53, 0.13, 0.02, dark, 0, top + 0.065, bench + 0.345);

  // --- Court staff below the bench ------------------------------------------------------------------
  if (!closed) {
    const side = accused ? 1 : -1;
    desk3 = { x: side * 1.5, s: side };
    desk(g, wood, dark, side * 1.5, -2.95, 1.7, 0.7); chair(side * 1.5, 0, -3.42, 0, 1, "#3e4650"); add({ outfit: "shirt", color: "#e7ecef", hair: "short", glasses: true, moustache: true, skin: pick(), seated: true }, side * 1.5, 0.02, -3.38);
    screen(g, side * 1.25, 0.78, -2.95, Math.PI + 0.4); files(g, r, side * 2, 0.78, -2.95);
  }

  // --- Where you stand, and where the other side stands ----------------------------------------------
  const you = accused ? new T.Vector3(-W / 2 + 2.1, 0.16, -0.7) : new T.Vector3(closed ? 1.1 : 1.95, closed ? 0 : 0.16, closed ? -1.5 : -1);
  const foe = accused ? new T.Vector3(1.5, 0, -1.2) : new T.Vector3(closed ? -1.75 : -1.55, 0, closed ? -1.9 : -1.15);
  if (closed) { // softer: a chair, a friend beside you, and a screen between you and the other side
    chair(you.x, 0, you.z, Math.PI, 1, "#56707a"); add({ outfit: "sari", woman: true, hair: "long", color: "#7a4f74", skin: pick(), seated: true }, you.x + 0.95, 0.02, you.z + 0.1, Math.PI - 0.5); chair(you.x + 0.95, 0, you.z + 0.1, Math.PI - 0.5, 1, "#56707a");
    for (let i = 0; i < 3; i += 1) { const x = -0.35 + (i % 2 ? 0.06 : -0.06), z = -2.35 + i * 0.66; box(g, 0.04, 1.75, 0.68, mat("#d8c7ae", 0.95), x, 0.9, z, { ry: i % 2 ? 0.2 : -0.2 }); }
    tube(g, 0.16, 0.12, 0.34, mat("#b8694a", 0.9), W / 2 - 0.5, 0.17, 1.6); for (let i = 0; i < 9; i += 1) { const leaf = put(g, new T.SphereGeometry(1, 10, 8), mat("#4d7a4b", 0.8), W / 2 - 0.5 + Math.sin(i * 2.4) * 0.2, 0.6 + (i % 4) * 0.14, 1.6 + Math.cos(i * 2.4) * 0.2); leaf.scale.set(0.07, 0.16, 0.03); leaf.rotation.set(0.4, i * 2.4, 0.5); }
  } else {
    stand(g, wood, dark, you, accused);
    if (kind === "criminal" && !accused) { // the accused in the dock, with a constable
      const dock = new T.Vector3(-W / 2 + 1.5, 0.16, 0.1); cage = dock; stand(g, wood, dark, dock, true); add({ outfit: "shirt", color: "#8b9aa3", hair: "short", skin: pick() }, dock.x, 0.16, dock.z, 2.3);
      add({ outfit: "police", hair: "short", moustache: true, skin: pick() }, -W / 2 + 0.75, 0, 1.1, 2.2);
    }
    if (kind === "criminal" && accused) { add({ outfit: "police", hair: "short", moustache: true, skin: pick() }, you.x - 1.15, 0, you.z + 0.75, 2.5); stand(g, wood, dark, new T.Vector3(W / 2 - 2.1, 0.16, -1.6), false); }
  }
  const avatar = add({ outfit: "kurta", color: accused ? "#8a97a0" : "#3c6e8f", hair: "short", skin: SKIN[0], seated: closed }, you.x, you.y, you.z, Math.PI + (accused ? -0.5 : 0.15));
  const lawyer = add(closed ? { speaks: true, outfit: "advocate", hair: "short", skin: SKIN[1], moustache: true } : { speaks: true, outfit: "advocate", woman: true, hair: "bun", hairColor: "#1b120e", skin: SKIN[2] }, foe.x, 0, foe.z, accused ? -1.9 : 1.9);

  // Advocates' table, railing, and people waiting
  if (!closed) {
    const tz = 0.55; desk(g, wood, dark, 0, tz, 3.4, 0.85); files(g, r, -1.2, 0.78, tz); files(g, r, 0.9, 0.78, tz + 0.1); files(g, r, 0.2, 0.78, tz - 0.1);
    for (const [x, woman] of [[-0.8, false], [0.55, true]]) { chair(x, 0, tz + 0.72, Math.PI, 1, "#3e4650"); add({ outfit: "advocate", woman, hair: woman ? "long" : "short", skin: pick(), seated: true }, x, 0.02, tz + 0.68, Math.PI); }
    const rail = 2.05; for (const s of [-1, 1]) { const len = W / 2 - 0.9; box(g, len, 0.07, 0.1, dark, s * (0.8 + len / 2), 0.92, rail); copies(g, new T.CylinderGeometry(0.025, 0.03, 0.88, 8), wood, Array.from({ length: Math.floor(len / 0.19) }, (_, i) => [s * (0.9 + i * 0.19), 0.44, rail])); }
    const rows = Math.max(1, Math.floor((front - rail - 1) / 1.15)), cloths = ["#b04a3c", "#386a82", "#d9c089", "#5d7a54", "#8b5b83", "#e6e1d4", "#c9772e", "#46566a"];
    for (let row = 0; row < rows; row += 1) for (const s of [-1, 1]) {
      const z = rail + 1 + row * 1.15, x = s * (W / 4 + 0.35), bw = W / 2 - 1.3; box(g, bw, 0.05, 0.42, wood, x, 0.45, z); box(g, bw, 0.42, 0.05, wood, x, 0.78, z + 0.24, { rx: 0.1 }); for (const e of [-1, 1]) box(g, 0.06, 0.95, 0.5, dark, x + (e * bw) / 2, 0.47, z + 0.05);
      const seats = Math.floor(bw / 0.75); for (let i = 0; i < seats; i += 1) if (r() > 0.45 && people.length < 24) { const woman = r() > 0.55; add({ outfit: woman ? (r() > 0.6 ? "kurta" : "sari") : r() > 0.5 ? "shirt" : "kurta", woman, color: cloths[Math.floor(r() * cloths.length)], hair: woman ? ["bun", "long", "scarf"][Math.floor(r() * 3)] : r() > 0.85 ? "bald" : "short", hairColor: r() > 0.7 ? "#9a958e" : "#17110e", skin: pick(), seated: true }, x - bw / 2 + 0.45 + i * 0.75, 0.02, z - 0.02, Math.PI + (r() - 0.5) * 0.3); }
    }
    if (kind !== "consumer") shelves(g, r, dark, W / 2 - 0.22, BACK + 1.1, Math.min(2.6, H - 1.2));
    coach.position.set(accused ? 1.25 : -0.25, 0.78, tz - 0.12); coach.rotation.y = accused ? -2.1 : 2.2; coach.scale.setScalar(0.85); g.add(coach);
  } else { desk(g, wood, dark, you.x + 0.1, you.z - 1.05, 1.2, 0.5); coach.position.set(you.x + 0.45, 0.78, you.z - 1.05); coach.rotation.y = -0.1; coach.scale.setScalar(0.8); g.add(coach); tube(g, 0.032, 0.026, 0.1, new T.MeshStandardMaterial({ color: "#e8f4f8", roughness: 0.1, transparent: true, opacity: 0.55 }), you.x - 0.25, 0.83, you.z - 1); }

  if (!closed) for (const [x, z] of kind === "criminal" ? [[-2.6, -1.4], [2.6, -1.4], [0, 3.6]] : [[-2.2, -0.9], [2.2, 2.6]]) { // ceiling fans
    const drop = H > 4.4 ? 1.1 : 0.5, fan = new T.Group(); fan.position.set(x, H - drop, z); g.add(fan); tube(g, 0.015, 0.015, drop, mat("#6c6a64", 0.5), x, H - drop / 2, z, { cast: false }); fan.userData.live = true; tube(fan, 0.1, 0.12, 0.13, mat("#e8e2d2", 0.5), 0, 0, 0, { cast: false });
    for (let i = 0; i < 3; i += 1) { const blade = new T.Group(); blade.rotation.y = (i * Math.PI * 2) / 3; fan.add(blade); box(blade, 0.6, 0.01, 0.13, mat("#cfc6b0", 0.6), 0.42, 0, 0, { rx: 0.14, cast: false }); } fans.push(fan);
  }

  // --- Light -------------------------------------------------------------------------------------------
  const sun = new T.DirectionalLight("#ffe2ad", closed ? 1.1 : 2.1); sun.position.set(-W / 2 - 3.5, H + 2.6, mid - 4.5); sun.target.position.set(0.8, 0, -1.6); sun.castShadow = true;
  sun.shadow.mapSize.set(1536, 1536); Object.assign(sun.shadow.camera, { left: -9, right: 9, top: 9, bottom: -9, near: 0.5, far: 30 }); sun.shadow.bias = -0.0006; sun.shadow.normalBias = 0.03; sun.shadow.radius = 5;
  // The left wall and the ceiling do not cast shadows, so the sun reaches the room as it would through tall windows.
  const key = new T.SpotLight("#fff0d2", closed ? 16 : 34, 12, 0.72, 0.9, 1.6); key.position.set(1.6, H - 0.25, -1.2); key.target.position.set(0, rise + 1.1, seat);
  const fill = new T.PointLight("#ffe6c4", closed ? 7 : 11, 12, 1.7); fill.position.set(you.x * 0.2, Math.min(H - 0.5, 3.4), 0.2);
  g.add(new T.HemisphereLight("#fdf3e0", "#8a6f55", closed ? 1.5 : 1.35), sun, sun.target, key, key.target, fill);

  let dust = null;
  if (!closed) { const n = 90, at = new Float32Array(n * 3); for (let i = 0; i < n; i += 1) { at[i * 3] = -W / 2 + r() * 5; at[i * 3 + 1] = 0.3 + r() * (H - 0.8); at[i * 3 + 2] = BACK + 2 + r() * (D - 4); } const dg = new T.BufferGeometry(); dg.setAttribute("position", new T.BufferAttribute(at, 3)); dust = new T.Points(dg, new T.PointsMaterial({ color: "#ffe9c0", size: 0.016, transparent: true, opacity: 0.5, depthWrite: false })); g.add(dust); }

  // --- Camera positions, like the shots of a film ---------------------------------------------------------
  const v = (x, y, z) => new T.Vector3(x, y, z), face = { judge: v(0, rise + 0.06 + 1.19, seat + 0.05), lawyer: v(foe.x, 1.6, foe.z), you: v(you.x, you.y + (closed ? 1.2 : 1.6), you.z) };
  const toward = (from, to, d) => from.clone().add(to.clone().sub(from).setY(0).normalize().multiplyScalar(d));
  const eyes = face.you.clone().add(v(0, 0.02, closed ? 0.1 : 0.72)), near = toward(face.lawyer, face.you, closed ? 1.5 : 1.75);
  const perch = (far, up) => coach.position.clone().add(v(Math.sin(coach.rotation.y) * far, up, Math.cos(coach.rotation.y) * far)); // in front of Nyaya
  const shots = {
    wide: { from: v(W * 0.27, H * 0.56, Math.min(front - 0.6, closed ? 2.2 : 5.6)), to: v(W * 0.19, H * 0.5, closed ? 1.5 : 3.4), at: v(-0.2, rise + 0.85, -3.4), fov: closed ? 64 : 56, you: true, time: 7 },
    judge: { from: v(accused ? -0.8 : 0.8, rise + 1.3, -2.1), to: v(accused ? -0.55 : 0.55, rise + 1.28, -2.45), at: face.judge.clone().add(v(accused ? 0.1 : -0.1, -0.16, 0)), fov: 30, time: 16 },
    lawyer: { from: near.clone().add(v(0.1, 0.02, 0.2)), to: near.clone().add(v(-0.05, 0, 0.1)), at: face.lawyer.clone().add(v(0, -0.16, 0)), fov: 32, time: 16 },
    you: { from: eyes, to: eyes.clone().add(v(0, 0, -0.12)), at: face.judge.clone().lerp(face.lawyer, 0.34).add(v(0, -0.2, 0)), fov: 56, time: 9, hand: true },
    clerk: desk3 && { from: v(desk3.x + desk3.s * -0.75, 1.75, -1.75), to: v(desk3.x + desk3.s * -0.55, 1.7, -1.95), at: v(desk3.x, 1.02, -3.35), fov: 36, time: 10 },
    dock: cage && { from: v(cage.x + 2.3, 1.95, cage.z - 1.9), to: v(cage.x + 2.1, 1.9, cage.z - 1.75), at: v(cage.x - 0.2, 1.25, cage.z + 0.15), fov: 40, time: 10 },
    nyaya: { from: perch(0.95, 0.42), to: perch(0.85, 0.38), at: perch(0, 0.2), fov: 34, time: 10 },
  };
  bake(g);
  judge.target = face.you; lawyer.target = face.judge;
  return { group: g, people, judge, lawyer, coach, avatar, face, shots, tick(t, dt) { coach.tick(t, dt); for (const f of fans) f.rotation.y += dt * 3.2; if (dust) { dust.rotation.y = Math.sin(t * 0.05) * 0.02; dust.position.y = Math.sin(t * 0.2) * 0.08; } } };
}

const folds = (w, h) => { const g = new T.PlaneGeometry(w, h, 30, 1), p = g.attributes.position; for (let i = 0; i < p.count; i += 1) p.setZ(i, Math.sin((p.getX(i) / w) * 32) * 0.028); g.computeVertexNormals(); return g; };

// --- Furniture ----------------------------------------------------------------------------------------------
function desk(g, wood, dark, x, z, w, d) { box(g, w, 0.045, d, dark, x, 0.755, z); box(g, w - 0.12, 0.6, 0.04, wood, x, 0.43, z + d / 2 - 0.08); for (const s of [-1, 1]) box(g, 0.05, 0.73, d - 0.08, wood, x + s * (w / 2 - 0.05), 0.365, z); }
function files(g, r, x, y, z) { let h = y; for (let i = 0; i < 3 + Math.floor(r() * 3); i += 1) { const t = 0.03 + r() * 0.035; box(g, 0.25, t, 0.34, mat(["#b9382f", "#d9c08a", "#f2ead6", "#3f6a86", "#c98d4a"][Math.floor(r() * 5)], 0.9), x + (r() - 0.5) * 0.03, h + t / 2, z, { ry: (r() - 0.5) * 0.35 }); h += t; } box(g, 0.256, h - y + 0.004, 0.018, mat("#9c2f28", 0.85), x, y + (h - y) / 2, z); }
function screen(g, x, y, z, ry) { const s = new T.Group(); s.position.set(x, y, z); s.rotation.y = ry; g.add(s); box(s, 0.42, 0.26, 0.02, mat("#1c1f24", 0.4), 0, 0.24, 0); box(s, 0.395, 0.235, 0.004, mat("#9fc2d6", 0.3, { emissive: "#6a93ab", emissiveIntensity: 0.55 }), 0, 0.24, 0.012, { cast: false }); box(s, 0.05, 0.12, 0.03, mat("#1c1f24", 0.4), 0, 0.06, -0.01); box(s, 0.2, 0.012, 0.14, mat("#1c1f24", 0.4), 0, 0.006, 0); }
function stand(g, wood, dark, at, bars) { // witness box, or the dock for an accused person
  const s = bars ? 0.62 : 0.52, h = 1.02; box(g, s * 2 + 0.1, 0.16, s * 2 + 0.1, dark, at.x, 0.08, at.z);
  const spots = []; const n = bars ? 7 : 8;
  for (let i = 0; i <= n; i += 1) { const o = -s + (2 * s * i) / n; spots.push([at.x + o, 0.16 + h / 2, at.z - s], [at.x - s, 0.16 + h / 2, at.z + o], [at.x + s, 0.16 + h / 2, at.z + o]); }
  copies(g, bars ? new T.CylinderGeometry(0.014, 0.014, h, 8) : new T.CylinderGeometry(0.02, 0.028, h, 10), bars ? mat("#3b3a38", 0.4, { metalness: 0.7 }) : wood, spots);
  box(g, s * 2 + 0.12, 0.06, 0.13, dark, at.x, 0.16 + h, at.z - s); for (const e of [-1, 1]) box(g, 0.13, 0.06, s * 2 + 0.12, dark, at.x + e * s, 0.16 + h, at.z);
  for (const a of [-1, 1]) for (const b of [-1, 1]) box(g, 0.085, h + 0.12, 0.085, dark, at.x + a * s, 0.16 + h / 2, at.z + b * s);
}
function shelves(g, r, dark, x, z, h) {
  const n = 5; box(g, 0.34, h, 0.05, dark, x, h / 2, z - 0.9); box(g, 0.34, h, 0.05, dark, x, h / 2, z + 0.9); const books = [];
  for (let i = 0; i <= n; i += 1) { const y = (h * i) / n; box(g, 0.34, 0.035, 1.85, dark, x, y || 0.02, z); if (i < n) for (let p = -0.82; p < 0.82;) { const t = 0.04 + r() * 0.045, bh = (h / n) * (0.62 + r() * 0.22); books.push([x + 0.01, y + 0.02 + bh / 2, z + p + t / 2, 0, [0.24, bh, t * 0.92], ["#7b2d26", "#2f4a5e", "#8a6a34", "#39543c", "#a8392f", "#5b4636"][Math.floor(r() * 6)]]); p += t; } }
  copies(g, new T.BoxGeometry(1, 1, 1), new T.MeshStandardMaterial({ roughness: 0.8 }), books);
}
export function scales(g, gold, x, y, z, s = 1) {
  const a = new T.Group(); a.position.set(x, y, z); a.scale.setScalar(s); g.add(a);
  tube(a, 0.022, 0.03, 0.95, gold, 0, 0, 0); tube(a, 0.17, 0.2, 0.04, gold, 0, -0.48, 0); put(a, new T.SphereGeometry(0.045, 16, 12), gold, 0, 0.5, 0); box(a, 0.95, 0.03, 0.03, gold, 0, 0.38, 0);
  for (const e of [-1, 1]) { put(a, lathe([[0.005, -0.05], [0.1, -0.035], [0.155, 0.012], [0.16, 0.012]], 24), gold, e * 0.46, -0.04, 0.02); for (const q of [-1, 1]) tube(a, 0.005, 0.005, 0.44, gold, e * 0.46 + q * 0.072, 0.175, 0.02, { rz: q * 0.335, sides: 6, cast: false }); }
}
