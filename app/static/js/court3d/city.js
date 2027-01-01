// The opening shot: a court building in the style of the region, with its street.
import { T, arch, bake, archFrame, box, copies, dice, lathe, mat, put, sign, surface, tube } from "./kit.js";
import { SKIN, person } from "./people.js";

const ball = (r, w = 20, h = 14) => new T.SphereGeometry(r, w, h);

export function buildCity({ look, title, city, seed }) {
  const g = new T.Group(), r = dice(`${seed}street`), people = [], movers = [];
  const wall = surface(look.stone, look.wall, 0.9, look.stone === "brick" ? [7, 7] : [4, 5]), side = surface(look.stone, look.wall, 0.9, look.stone === "brick" ? [11, 7] : [7, 5]), trim = mat(look.trim, 0.85), pane = mat("#33444f", 0.18, { metalness: 0.35 }), stoneTrim = surface("plaster", look.trim, 0.9);
  const fh = 3.7, bays = 5, bay = 2.7, F = look.floors, wing = bays * bay, mw = 7.4, H = F * fh + 0.6, front = -8, deep = 9;

  // --- Ground, road and sky -----------------------------------------------------------------------
  put(g, new T.CircleGeometry(150, 40), surface("grass", look.mountains ? "#7c9a5a" : "#92a266", 1, [40, 40]), 0, -0.02, 0, { rx: -Math.PI / 2, cast: false });
  box(g, 46, 0.06, 15, surface("tiles", look.ground, 0.95, [12, 4]), 0, 0, -0.6, { cast: false }); box(g, 160, 0.05, 8, mat("#4b4c4f", 0.95), 0, 0, 14, { cast: false }); box(g, 160, 0.14, 2, mat("#b6b0a4", 0.95), 0, 0.03, 9, { cast: false });
  copies(g, new T.BoxGeometry(1.8, 0.012, 0.13), mat("#f2efe4", 0.8), Array.from({ length: 30 }, (_, i) => [-60 + i * 4, 0.035, 14]), { cast: false });
  const dome = ball(140, 24, 16), sky = [], lowC = new T.Color(look.sky[1]), highC = new T.Color(look.sky[0]), c = new T.Color();
  for (let i = 0; i < dome.attributes.position.count; i += 1) { c.copy(lowC).lerp(highC, Math.min(1, Math.max(0, dome.attributes.position.getY(i) / 140) ** 0.62)); sky.push(c.r, c.g, c.b); }
  dome.setAttribute("color", new T.Float32BufferAttribute(sky, 3)); g.add(new T.Mesh(dome, new T.MeshBasicMaterial({ vertexColors: true, side: T.BackSide, fog: false, toneMapped: false })));
  for (let i = 0; i < 7; i += 1) { const puff = new T.Group(); puff.userData.live = true; puff.position.set(-80 + i * 27 + r() * 10, 38 + r() * 18, -95); for (let j = 0; j < 5; j += 1) { const b = put(puff, ball(1, 14, 10), new T.MeshBasicMaterial({ color: "#ffffff", transparent: true, opacity: 0.55, fog: false, depthWrite: false }), j * 4 - 8, (r() - 0.5) * 2, 0, { cast: false, receive: false }); b.scale.set(5 + r() * 4, 1.4 + r() * 1.3, 2); } g.add(puff); movers.push((t, dt) => { puff.position.x += dt * 0.35; }); }
  if (look.mountains) for (let i = 0; i < 9; i += 1) { const m = new T.ConeGeometry(20 + r() * 14, 24 + r() * 22, 7, 5), p = m.attributes.position; for (let j = 0; j < p.count; j += 1) p.setX(j, p.getX(j) + (r() - 0.5) * 3); m.computeVertexNormals(); put(g, m, mat(i % 3 ? "#5f7d6b" : "#8ea4ad", 1, { flatShading: true }), -95 + i * 24, 8, -75 - r() * 25, { cast: false }); }
  else copies(g, new T.BoxGeometry(1, 1, 1), mat("#aeb9be", 1), Array.from({ length: 34 }, () => { const h = 6 + r() * 16; return [-75 + r() * 150, h / 2, -48 - r() * 24, 0, [4 + r() * 6, h, 5]]; }), { cast: false });

  // --- The building ----------------------------------------------------------------------------------
  const total = mw / 2 + wing;
  for (const s of [-1, 1]) box(g, wing, H, deep, side, s * (mw / 2 + wing / 2), H / 2 + 0.5, front - deep / 2 - 0.9);
  const mh = H + (look.roof === "flat" ? 1.1 : 1.6); box(g, mw, mh, deep + 1.4, wall, 0, mh / 2 + 0.5, front - deep / 2 - 0.2);
  box(g, total * 2 + 1.2, 0.55, deep + 2.6, stoneTrim, 0, 0.27, front - deep / 2 - 0.1);
  const faceZ = front - 0.9, midZ = front + 0.5, ww = look.columns === "fins" ? 1.75 : 1.25, wh = 2.15, glass = new T.ShapeGeometry(arch(look.arch, ww, wh), 10), frame = archFrame(look.arch, ww, wh, 0.17, 0.16), spots = [], frames = [], sills = [];
  for (let f = 0; f < F; f += 1) {
    const y = 0.5 + f * fh + 0.95;
    for (const s of [-1, 1]) for (let b = 0; b < bays; b += 1) { const x = s * (mw / 2 + bay * (b + 0.5)); spots.push([x, y, faceZ + 0.02]); frames.push([x, y, faceZ]); sills.push([x, y - 0.09, faceZ + 0.14]); }
    if (f) for (const x of [-2.2, 0, 2.2]) { spots.push([x, y, midZ + 0.02]); frames.push([x, y, midZ]); sills.push([x, y - 0.09, midZ + 0.14]); }
    for (const s of [-1, 1]) { box(g, wing + 0.1, 0.2, 0.3, stoneTrim, s * (mw / 2 + wing / 2), 0.5 + (f + 1) * fh, faceZ + 0.1); if (look.arch === "flat") box(g, wing, 0.09, 0.75, stoneTrim, s * (mw / 2 + wing / 2), y + wh + 0.34, faceZ + 0.35); }
    box(g, mw + 0.2, 0.2, 0.3, stoneTrim, 0, 0.5 + (f + 1) * fh, midZ + 0.1);
  }
  copies(g, glass, pane, spots, { cast: false }); copies(g, frame, trim, frames); copies(g, new T.BoxGeometry(ww + 0.45, 0.13, 0.34), trim, sills);
  copies(g, new T.BoxGeometry(0.06, wh * 0.8, 0.06), trim, spots.map(([x, y, z]) => [x, y + wh * 0.4, z + 0.03]), { cast: false });
  if (look.columns === "fins") copies(g, new T.BoxGeometry(0.28, H, 1), stoneTrim, [-1, 1].flatMap((s) => Array.from({ length: bays + 1 }, (_, b) => [s * (mw / 2 + b * bay), H / 2 + 0.5, faceZ + 0.45])));
  for (const s of [-1, 1]) { box(g, wing + 0.3, 0.7, 0.28, wall, s * (mw / 2 + wing / 2), H + 0.85, faceZ + 0.05); box(g, wing + 0.4, 0.14, 0.42, stoneTrim, s * (mw / 2 + wing / 2), H + 1.22, faceZ + 0.05); }

  // --- Entrance: steps, columns, doors and the name board ---------------------------------------------
  const grand = look.columns === "grand", ph = grand ? H - 0.6 : fh + 0.35, pd = 3, pz = midZ + pd / 2, pw = mw - 0.4;
  for (let i = 0; i < 4; i += 1) box(g, pw + 1.6 - i * 0.2, 0.13, pd + 1.8 - i * 0.42, stoneTrim, 0, 0.065 + i * 0.13, pz + 0.55 - i * 0.05);
  const colX = [-1, -0.38, 0.38, 1].map((k) => (k * (pw - 0.8)) / 2), cz = midZ + pd - 0.35, colGeo = look.columns === "round" || grand ? lathe([[0.36, 0], [0.36, 0.14], [0.28, 0.24], [0.25, ph * 0.5], [0.22, ph - 0.34], [0.33, ph - 0.16], [0.35, ph]], 20) : new T.BoxGeometry(0.5, ph, 0.5).translate(0, ph / 2, 0);
  copies(g, colGeo, grand || look.columns === "round" ? trim : stoneTrim, colX.map((x) => [x, 0.52, cz]));
  if (!grand && look.arch !== "flat") { // a wall of arches between the columns
    const gap = colX[2] - colX[1], out = colX[3] - colX[2], base = ph - 1.5, band = new T.Shape([new T.Vector2(-pw / 2, ph), new T.Vector2(-pw / 2, base)]);
    for (const [x, w] of [[-(colX[2] + out / 2), out - 0.4], [0, gap - 0.45], [colX[2] + out / 2, out - 0.4]]) { const p = arch(look.arch, w, Math.min(1.35, w * 0.75 + 0.35)).getPoints(10).filter((q) => q.y >= 0).sort((a, b) => a.x - b.x || (a.x < 0 ? a.y - b.y : b.y - a.y)); for (const q of p) band.lineTo(q.x + x, q.y + base); }
    band.lineTo(pw / 2, base); band.lineTo(pw / 2, ph); put(g, new T.ExtrudeGeometry(band, { depth: 0.4, bevelEnabled: false }), wall, 0, 0.52, cz - 0.2);
  }
  box(g, pw + 0.3, 0.45, pd + 0.5, stoneTrim, 0, 0.52 + ph + 0.2, pz); if (!grand) { box(g, pw + 0.1, 0.5, 0.15, wall, 0, 0.52 + ph + 0.67, midZ + pd + 0.12); }
  if (look.pediment) { const t = new T.Shape([new T.Vector2(-pw / 2 - 0.35, 0), new T.Vector2(pw / 2 + 0.35, 0), new T.Vector2(0, 2)]); put(g, new T.ExtrudeGeometry(t, { depth: pd + 0.6, bevelEnabled: false }), wall, 0, 0.52 + ph + 0.42, midZ - 0.2); put(g, new T.ExtrudeGeometry(new T.Shape([new T.Vector2(-pw / 2 + 0.6, 0.25), new T.Vector2(pw / 2 - 0.6, 0.25), new T.Vector2(0, 1.6)]), { depth: 0.05, bevelEnabled: false }), trim, 0, 0.52 + ph + 0.42, midZ + pd + 0.4); }
  const doorH = Math.min(ph - 0.5, 3), door = new T.ShapeGeometry(arch(look.arch, 1.9, doorH), 12); put(g, door, mat("#20130b", 0.7), 0, 0.52, midZ + 0.03, { cast: false }); put(g, archFrame(look.arch, 1.9, doorH, 0.2, 0.18), trim, 0, 0.52, midZ); for (const s of [-1, 1]) box(g, 0.08, doorH * 0.72, 0.92, surface("wood", "#5e3319", 0.6), s * 0.98, 0.52 + doorH * 0.36, midZ + 0.5, { ry: s * 0.25 });
  for (const x of [-2.45, 2.45]) { put(g, new T.ShapeGeometry(arch(look.arch, 1.15, 2.1), 10), pane, x, 1.15, midZ + 0.03, { cast: false }); put(g, archFrame(look.arch, 1.15, 2.1, 0.15, 0.14), trim, x, 1.15, midZ); }
  const board = sign([title, city].filter(Boolean), { w: grand ? 6 : 6.9, h: grand ? 0.6 : 1.15, bg: "#13283a", ink: "#f2d275", glow: 0.25 }); board.position.set(0, 0.52 + ph + (grand ? 0.12 : 0.68), midZ + pd + (grand ? 0.43 : 0.27)); g.add(board);

  // --- Roof ----------------------------------------------------------------------------------------------
  const top = mh + 0.5, shell = look.dome && mat(look.dome, 0.75), cx = front - deep / 2;
  if (look.roof === "pitched") {
    const tile = surface("roof", look.tile, 0.85, [5, 2]); for (const s of [-1, 1]) gable(g, tile, wing + 0.8, deep + 1.4, 3, s * (mw / 2 + wing / 2), H + 0.5, front - deep / 2 - 0.9);
    const steep = look.towers || look.mountains, t = new T.Shape([new T.Vector2(-mw / 2 - 0.3, 0), new T.Vector2(mw / 2 + 0.3, 0), new T.Vector2(0, steep ? 4.4 : 2.9)]); put(g, new T.ExtrudeGeometry(t, { depth: deep + 1.6, bevelEnabled: false }), wall, 0, top, midZ - deep - 1.5);
    for (const s of [-1, 1]) { const rise = steep ? 4.4 : 2.9, run = mw / 2 + 0.55, len = Math.hypot(run, rise); box(g, len, 0.16, deep + 2.4, tile, (s * run) / 2, top + rise / 2 + 0.05, midZ - deep / 2 - 0.5, { rz: -s * Math.atan2(rise, run) }); }
    put(g, ball(0.01), trim, 0, top, midZ); const rose = put(g, new T.TorusGeometry(0.72, 0.13, 10, 28), trim, 0, top + 1.35, midZ + 0.14); rose.castShadow = false; put(g, new T.CircleGeometry(0.7, 28), pane, 0, top + 1.35, midZ + 0.12, { cast: false });
  } else if (shell) {
    const big = look.roof === "chhatri" ? 1.9 : 2.5; tube(g, big * 0.98, big * 1.04, 1.5, wall, 0, top + 0.75, cx, { sides: 24 }); copies(g, new T.BoxGeometry(0.4, 0.85, 0.1), pane, Array.from({ length: 12 }, (_, i) => { const a = (i * Math.PI) / 6; return [Math.sin(a) * big * 1.02, top + 0.8, cx + Math.cos(a) * big * 1.02, a]; }), { cast: false }); tube(g, big * 1.14, big * 1.14, 0.18, stoneTrim, 0, top + 1.55, cx, { sides: 28 });
    domeOn(g, look.roof, big, shell, 0, top + 1.62, cx);
  } else if (!look.pediment) { box(g, mw + 0.2, 0.8, 0.3, wall, 0, top + 0.4, midZ - 0.1); box(g, mw + 0.5, 0.16, 0.5, stoneTrim, 0, top + 0.85, midZ - 0.1); for (const s of [-1, 1]) tube(g, 0.75, 0.75, 1.3, mat("#2c2f33", 0.6), s * (mw / 2 + 4), H + 1.9, front - 5); }

  // --- Towers -------------------------------------------------------------------------------------------------
  const ends = [-1, 1].map((s) => s * (total - 0.2)), inner = [-1, 1].map((s) => s * (mw / 2 + 0.15));
  if (look.towers === "chhatri") for (const x of [...ends, ...inner]) kiosk(g, trim, shell, look.roof === "ribbed" ? "ribbed" : "round", x, x === ends[0] || x === ends[1] ? H + 1.25 : top, faceZ - 0.9, 0.85);
  if (look.towers === "minaret") for (const x of [...ends, ...inner]) { const tall = Math.abs(x) < mw ? top + 3.4 : H + 2.4; tube(g, 0.62, 0.78, tall, wall, x, tall / 2 + 0.3, faceZ + 0.05, { sides: 16 }); for (let y = fh; y < tall; y += fh) tube(g, 0.82, 0.82, 0.16, stoneTrim, x, y + 0.5, faceZ + 0.05, { sides: 16 }); kiosk(g, trim, shell, "onion", x, tall + 0.25, faceZ + 0.05, 0.62); }
  if (look.towers === "spire") for (const x of [...ends, ...inner]) { const tall = Math.abs(x) < mw ? top + 3 : H + 2.2; tube(g, 0.95, 1.05, tall, wall, x, tall / 2 + 0.3, faceZ - 0.2, { sides: 8 }); tube(g, 1.18, 1.05, 0.3, stoneTrim, x, tall + 0.3, faceZ - 0.2, { sides: 8 }); put(g, new T.ConeGeometry(1.08, 4, 8), surface("roof", look.tile, 0.85, [3, 3]), x, tall + 2.4, faceZ - 0.2); tube(g, 0.02, 0.04, 1, mat("#d3a93c", 0.35, { metalness: 0.7 }), x, tall + 4.8, faceZ - 0.2); }
  if (look.towers === "clock") {
    const tx = -mw / 2 - 1.3, tz = faceZ - 0.3, th = top + 7.5; box(g, 3.1, th, 3.1, wall, tx, th / 2 + 0.3, tz); for (let y = fh; y < th; y += fh) box(g, 3.3, 0.24, 3.3, stoneTrim, tx, y + 0.5, tz); box(g, 3.5, 0.4, 3.5, stoneTrim, tx, th + 0.45, tz);
    tube(g, 0.95, 0.95, 0.1, mat("#fbf7ec", 0.5), tx, th - 1.7, tz + 1.58, { rx: Math.PI / 2, sides: 36 }); put(g, new T.TorusGeometry(0.97, 0.09, 10, 36), trim, tx, th - 1.7, tz + 1.62); box(g, 0.06, 0.55, 0.04, mat("#1b1b1d"), tx + 0.12, th - 1.5, tz + 1.65, { rz: -0.5 }); box(g, 0.05, 0.75, 0.04, mat("#1b1b1d"), tx - 0.2, th - 1.42, tz + 1.65, { rz: 0.6 });
    put(g, new T.ShapeGeometry(arch("pointed", 1.2, 2.6), 10), pane, tx, th - 6, tz + 1.57, { cast: false }); put(g, archFrame("pointed", 1.2, 2.6, 0.16, 0.14), trim, tx, th - 6, tz + 1.55);
    put(g, new T.ConeGeometry(2.1, 3.6, 4), surface("roof", look.tile, 0.85, [3, 3]), tx, th + 2.4, tz, { ry: Math.PI / 4 }); for (const a of [-1, 1]) for (const b of [-1, 1]) put(g, new T.ConeGeometry(0.3, 1.9, 6), trim, tx + a * 1.5, th + 1.55, tz + b * 1.5);
  }

  // --- Gate, wall, trees -------------------------------------------------------------------------------------------
  for (const s of [-1, 1]) { box(g, 17, 1.1, 0.3, wall, s * 12.6, 0.55, 7.2); box(g, 17.1, 0.1, 0.42, stoneTrim, s * 12.6, 1.14, 7.2); box(g, 0.8, 2.7, 0.8, wall, s * 3.7, 1.35, 7.2); box(g, 1, 0.16, 1, stoneTrim, s * 3.7, 2.76, 7.2); put(g, ball(0.27), trim, s * 3.7, 3.08, 7.2); copies(g, new T.CylinderGeometry(0.02, 0.02, 0.8, 6), mat("#2d2f33", 0.5), Array.from({ length: 54 }, (_, i) => [s * (4.4 + i * 0.3), 1.58, 7.2])); }
  for (const [x, z, s] of [[-10.5, 1.6, 1], [10.8, 1.2, 1.1], [-17, 3, 1.15], [17.5, 2.4, 1], [-23, 8, 1.2], [24, 7, 1.2], [-15, -24, 1.4], [16, -25, 1.5], [0, -27, 1.5]]) tree(g, r, look.tree, x, z, s);
  for (const s of [-1, 1]) { box(g, 5, 0.3, 1, trim, s * 7, 0.15, 3.6); for (let i = 0; i < 9; i += 1) { put(g, ball(0.34, 10, 8), mat(["#4f7d42", "#5f8f4b", "#447040"][i % 3], 0.95), s * 7 - 2.1 + i * 0.52, 0.48, 3.6); if (i % 2) put(g, ball(0.09, 8, 6), mat(s > 0 ? "#e8a13a" : "#d9467a", 0.8), s * 7 - 2.1 + i * 0.52, 0.82, 3.72); } }

  // --- Traffic and people ---------------------------------------------------------------------------------------------
  const lane = (make, z, from, speed, gap) => { const o = bake(make()); o.userData.live = true; o.position.set(from, 0, z); o.rotation.y = speed > 0 ? 0 : Math.PI; g.add(o); movers.push((t, dt) => { o.position.x += speed * dt; if (Math.abs(o.position.x) > gap) o.position.x = -Math.sign(speed) * gap; }); };
  lane(() => car(look.taxi || look.cars, Boolean(look.taxi)), 12.6, -9, 3.6, 40); lane(() => car([look.cars[1], look.cars[1]]), 15.4, 13, -4.2, 40); lane(() => (look.auto ? auto(look.auto) : car(look.taxi || look.cars, Boolean(look.taxi))), 12.5, -27, 3.1, 44); lane(() => car([look.cars[0], look.cars[0]]), 15.5, 30, -3.8, 44);
  const walk = (spec, x, z, ry, pace) => { const p = person({ ...spec, face: true }); p.root.position.set(x, z < midZ + 5 && Math.abs(x) < 4 ? 0.52 : 0.03, z); p.root.rotation.y = ry; g.add(p.root); people.push(p); if (pace) movers.push((t, dt) => { p.root.position.x += Math.sin(ry) * pace * dt; p.root.position.z += Math.cos(ry) * pace * dt; }); return p; };
  walk({ outfit: "advocate", hair: "short", moustache: true, skin: SKIN[1] }, 2.3, -2.2, -0.9); walk({ outfit: "sari", woman: true, hair: "bun", color: "#b5485f", skin: SKIN[0] }, 1.35, -1.95, 1.6);
  walk({ outfit: "advocate", woman: true, hair: "long", skin: SKIN[2] }, -2.6, 1.5, 2.9, 0.55); walk({ outfit: "kurta", color: "#e6e1d4", hair: "short", hairColor: "#9a958e", skin: SKIN[0] }, -5.6, 2.4, 1.2); walk({ outfit: "shirt", color: "#7fa3b8", hair: "short", skin: SKIN[3] }, -4.9, 2.9, 2.6); walk({ outfit: "police", hair: "short", moustache: true, skin: SKIN[1] }, 4.6, 6.2, -0.2);

  bake(g);
  const sun = new T.DirectionalLight("#fff0cf", 2.9); sun.position.set(-19, 26, 21); sun.target.position.set(0, 2, -6); sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048); Object.assign(sun.shadow.camera, { left: -26, right: 26, top: 24, bottom: -18, near: 1, far: 85 }); sun.shadow.bias = -0.0007; sun.shadow.normalBias = 0.05; sun.shadow.radius = 3;
  g.add(sun, sun.target, new T.HemisphereLight(look.sky[1], "#8f7f66", 1.15));
  const v = (x, y, z) => new T.Vector3(x, y, z), tallest = look.towers === "clock" ? 8.6 : 6.4;
  return { group: g, people, fog: new T.Fog(look.sky[1], 42, 150), tick(t, dt) { for (const m of movers) m(t, dt); }, shots: {
    street: { from: v(-13, 1.9, 21), to: v(-4.5, 4.4, 15), at: v(-1.2, tallest, -8), atEnd: v(-0.4, tallest - 0.8, -8), fov: look.towers === "clock" ? 66 : 58, time: 5.2 },
    door: { from: v(0.9, 2.1, 5.6), to: v(0, 2.1, -3.6), at: v(0, 3.1, -8), atEnd: v(0, 2, -8), fov: 52, time: 2.3 } } };
}

// --- Pieces -----------------------------------------------------------------------------------------------------------------
function gable(g, tile, w, d, h, x, y, z) { const len = Math.hypot(d / 2, h); for (const s of [-1, 1]) box(g, w, 0.16, len + 0.3, tile, x, y + h / 2, z + (s * d) / 4, { rx: s * Math.atan2(h, d / 2) }); const end = new T.Shape([new T.Vector2(-d / 2 + 0.3, 0), new T.Vector2(d / 2 - 0.3, 0), new T.Vector2(0, h - 0.2)]); for (const s of [-1, 1]) put(g, new T.ExtrudeGeometry(end, { depth: 0.1, bevelEnabled: false }), mat("#cbbfa6", 0.95), x + (s * (w - 0.9)) / 2, y, z, { ry: Math.PI / 2 }); }
const PROFILE = {
  dome: (r) => [[r, 0], [r * 0.985, r * 0.25], [r * 0.87, r * 0.55], [r * 0.62, r * 0.84], [r * 0.3, r * 0.99], [0.02, r * 1.03]], round: (r) => PROFILE.dome(r), chhatri: (r) => PROFILE.dome(r), ribbed: (r) => [[r * 0.97, 0], [r * 1.06, r * 0.3], [r * 0.98, r * 0.68], [r * 0.62, r * 1.05], [r * 0.2, r * 1.27], [0.02, r * 1.36]],
  onion: (r) => [[r * 0.84, 0], [r * 1.06, r * 0.28], [r * 1.12, r * 0.56], [r * 0.98, r * 0.92], [r * 0.6, r * 1.3], [r * 0.2, r * 1.56], [0.02, r * 1.82]] };
function domeOn(g, type, r, material, x, y, z) {
  const curve = new T.CatmullRomCurve3(PROFILE[type](r).map(([a, b]) => new T.Vector3(a, b, 0))).getPoints(28), geo = new T.LatheGeometry(curve.map((p) => new T.Vector2(Math.max(0.01, p.x), p.y)), 40);
  if (type === "ribbed") { const p = geo.attributes.position; for (let i = 0; i < p.count; i += 1) { const a = Math.atan2(p.getX(i), p.getZ(i)), k = 1 + Math.cos(a * 20) * 0.022; p.setX(i, p.getX(i) * k); p.setZ(i, p.getZ(i) * k); } geo.computeVertexNormals(); }
  put(g, geo, material, x, y, z); const h = curve.at(-1).y, gold = mat("#d3a93c", 0.35, { metalness: 0.7 }); put(g, ball(r * 0.09, 12, 10), gold, x, y + h + r * 0.05, z); tube(g, r * 0.012, r * 0.03, r * 0.5, gold, x, y + h + r * 0.3, z, { sides: 8 });
}
function kiosk(g, trim, shell, type, x, y, z, r) { tube(g, r * 1.15, r * 1.15, 0.14, trim, x, y, z, { sides: 16 }); copies(g, new T.CylinderGeometry(r * 0.09, r * 0.11, r * 1.5, 8), trim, Array.from({ length: 8 }, (_, i) => [x + Math.sin((i * Math.PI) / 4) * r * 0.88, y + r * 0.78, z + Math.cos((i * Math.PI) / 4) * r * 0.88])); tube(g, r * 1.34, r * 1.2, 0.12, trim, x, y + r * 1.56, z, { sides: 16 }); domeOn(g, type, r * 0.95, shell, x, y + r * 1.6, z); }
function tree(g, r, type, x, z, s) {
  const t = new T.Group(); t.position.set(x, 0, z); t.scale.setScalar(s); g.add(t); const bark = mat("#6b5340", 1);
  if (type === "palm") {
    const curve = new T.CatmullRomCurve3([new T.Vector3(0, 0, 0), new T.Vector3(0.25, 2.6, 0), new T.Vector3(0.75, 5.2, 0.1), new T.Vector3(1.1, 7.2, 0.1)]); put(t, new T.TubeGeometry(curve, 14, 0.14, 8), mat("#8d7860", 1)); const leaf = new T.PlaneGeometry(0.62, 3.1, 4, 8), p = leaf.attributes.position;
    for (let i = 0; i < p.count; i += 1) { const u = (p.getY(i) + 1.55) / 3.1, px = p.getX(i); p.setXYZ(i, px * Math.sin(Math.PI * Math.min(1, u * 0.9 + 0.08)), 0.75 * Math.sin(u * 2.5) - u * u * 1.35 - Math.abs(px) * 0.55, u * 2.9); } leaf.computeVertexNormals();
    for (let i = 0; i < 13; i += 1) { const l = put(t, leaf, mat(i % 2 ? "#4b7f3f" : "#639a4c", 0.8, { side: T.DoubleSide }), 1.1, 7.2, 0.1, { ry: i * 2.4 }); l.scale.setScalar(0.85 + r() * 0.3); } for (let i = 0; i < 5; i += 1) put(t, ball(0.15, 10, 8), mat("#7c6a35", 0.8), 1.1 + Math.sin(i * 1.3) * 0.2, 6.98, 0.1 + Math.cos(i * 1.3) * 0.2); return;
  }
  if (type === "pine") { tube(t, 0.12, 0.24, 2.2, bark, 0, 1.1, 0); for (let i = 0; i < 5; i += 1) put(t, new T.ConeGeometry(1.75 - i * 0.3, 2.1, 10), mat(i % 2 ? "#345a41" : "#3f694a", 0.95, { flatShading: true }), 0, 2.2 + i * 1.15, 0, { ry: i }); return; }
  const wide = type === "rain" ? 1.5 : 1; tube(t, 0.15, 0.27, 3, bark, 0, 1.5, 0); for (const e of [-1, 1]) tube(t, 0.07, 0.12, 1.7, bark, e * 0.5, 3, 0, { rz: -e * 0.7 });
  for (let i = 0; i < 16; i += 1) { const geo = new T.SphereGeometry(1, 14, 10), p = geo.attributes.position; for (let j = 0; j < p.count; j += 1) { const k = 1 + Math.sin(p.getX(j) * 9 + i) * Math.cos(p.getY(j) * 8 + p.getZ(j) * 7) * 0.09; p.setXYZ(j, p.getX(j) * k, p.getY(j) * k, p.getZ(j) * k); } geo.computeVertexNormals(); const b = put(t, geo, mat(["#4f7f3f", "#5f9149", "#436f38"][i % 3], 0.95), Math.sin(i * 2.4) * (0.5 + (i % 3) * 0.5) * wide, 3.7 + (i % 5) * 0.46, Math.cos(i * 2.4) * (0.5 + (i % 3) * 0.45)); b.scale.set((0.6 + r() * 0.4) * wide, 0.5 + r() * 0.28, 0.65 + r() * 0.3); }
}
function wheels(o, xs, z, r) { for (const x of xs) for (const s of z) { tube(o, r, r, 0.17, mat("#1b1b1d", 0.9), x, r, s, { rx: Math.PI / 2, sides: 20 }); tube(o, r * 0.55, r * 0.55, 0.18, mat("#b9bcc0", 0.35, { metalness: 0.7 }), x, r, s, { rx: Math.PI / 2, sides: 16 }); } }
function car([body, roof], taxi = false) { // rounded like the cars still seen as taxis
  const o = new T.Group(), paint = mat(body, 0.3, { metalness: 0.15 }), glass = mat("#26343d", 0.12, { metalness: 0.4 }), low = new T.Shape(); low.moveTo(-2, 0.32); low.lineTo(2, 0.32); low.quadraticCurveTo(2.12, 0.75, 1.85, 0.88); low.lineTo(-1.85, 0.92); low.quadraticCurveTo(-2.1, 0.8, -2, 0.32);
  const cab = new T.Shape(); cab.moveTo(-1.42, 0.86); cab.quadraticCurveTo(-1.1, 1.5, -0.7, 1.54); cab.lineTo(0.35, 1.54); cab.quadraticCurveTo(0.72, 1.5, 1.05, 0.86); const ex = (s, w, b = 0.07) => new T.ExtrudeGeometry(s, { depth: w, bevelEnabled: true, bevelSize: b, bevelThickness: b, bevelSegments: 3 });
  put(o, ex(low, 1.5), paint, 0, 0, -0.75); put(o, ex(cab, 1.3, 0.04), glass, 0, 0, -0.65); box(o, 1.15, 0.06, 1.36, mat(roof, 0.3), -0.17, 1.57, 0); for (const x of [-0.25]) box(o, 0.07, 0.66, 1.42, paint, x, 1.2, 0); wheels(o, [-1.25, 1.25], [-0.78, 0.78], 0.33); box(o, 0.1, 0.13, 1.7, mat("#c3c6c9", 0.3, { metalness: 0.7 }), 2.06, 0.42, 0); for (const s of [-1, 1]) put(o, ball(0.11, 12, 10), mat("#fff8dc", 0.2), 2, 0.68, s * 0.58);
  if (taxi) { const s = sign(["TAXI"], { w: 0.5, h: 0.17, bg: "#f7f3e6", ink: "#1b1b1d" }); s.position.set(-0.1, 1.69, 0.06); o.add(s); box(o, 0.52, 0.18, 0.1, mat("#f7f3e6"), -0.1, 1.69, 0); } return o;
}
function auto([low, top]) { const o = new T.Group(), a = mat(low, 0.4), b = mat(top, 0.6), s = new T.Shape(); s.moveTo(-1.2, 0.32); s.lineTo(1, 0.32); s.quadraticCurveTo(1.3, 0.5, 1.12, 0.98); s.lineTo(-1.2, 0.98); const c = new T.Shape(); c.moveTo(-1.24, 0.98); c.lineTo(-1.24, 1.5); c.quadraticCurveTo(-1.1, 1.82, -0.6, 1.84); c.lineTo(0.5, 1.8); c.lineTo(1.1, 0.98); c.lineTo(0.95, 0.98); c.lineTo(0.42, 1.68); c.lineTo(-0.5, 1.7); c.lineTo(-0.5, 0.98); const ex = (q, w) => new T.ExtrudeGeometry(q, { depth: w, bevelEnabled: true, bevelSize: 0.03, bevelThickness: 0.03, bevelSegments: 2 }); put(o, ex(s, 1.15), a, 0, 0, -0.575); put(o, ex(c, 1.2), b, 0, 0, -0.6); box(o, 0.9, 0.66, 1.1, mat("#1f2428", 0.5), 0.05, 1.3, 0); wheels(o, [-0.8], [-0.58, 0.58], 0.24); wheels(o, [0.95], [0], 0.24); put(o, ball(0.1, 10, 8), mat("#fff8dc", 0.2), 1.2, 0.8, 0); return o; }
