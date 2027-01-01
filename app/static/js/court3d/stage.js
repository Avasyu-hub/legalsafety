// The 3D court: opens outside the building, goes in, then cuts between the speakers like a film.
import { LOOKS } from "./looks.js";
import { T, free, freeAll } from "./kit.js";
import { buildCity } from "./city.js";
import { forgetPeople } from "./people.js";
import { buildRoom } from "./room.js";

const ease = (x) => x * x * (3 - 2 * x), calm = matchMedia("(prefers-reduced-motion: reduce)");
export const canDraw = () => { try { const c = document.createElement("canvas"); return Boolean(c.getContext("webgl2")); } catch { return false; } };

export class Stage {
  constructor() {
    this.el = document.createElement("div");
    this.el.className = "court3d";
    this.fader = Object.assign(document.createElement("div"), { className: "fade on" });
    this.renderer = new T.WebGLRenderer({ antialias: true, powerPreference: "high-performance" });
    Object.assign(this.renderer, { toneMapping: T.ACESFilmicToneMapping, toneMappingExposure: 1.18 });
    this.renderer.shadowMap.enabled = true; this.renderer.shadowMap.type = T.PCFShadowMap; this.renderer.shadowMap.autoUpdate = false;
    this.ratio = Math.min(devicePixelRatio || 1, 1.75);
    this.canvas = this.renderer.domElement;
    this.canvas.setAttribute("role", "img");
    this.el.append(this.canvas, this.fader);
    this.camera = new T.PerspectiveCamera(50, 16 / 9, 0.05, 320);
    this.aim = new T.Vector3(); this.drag = { x: 0, y: 0 }; this.time = 0; this.slow = 0; this.frames = 0; this.run = 0;
    this.seen = true;
    this.sizer = new ResizeObserver(() => this.resize()); this.sizer.observe(this.el);
    this.watcher = new IntersectionObserver(([e]) => { this.seen = e.isIntersecting; }); this.watcher.observe(this.el);
    this.canvas.addEventListener("pointerdown", (e) => { this.held = [e.clientX, e.clientY, this.drag.x, this.drag.y]; this.canvas.setPointerCapture(e.pointerId); });
    this.canvas.addEventListener("pointermove", (e) => { if (this.held) { const [x, y, dx, dy] = this.held; this.drag.x = T.MathUtils.clamp(dx + (e.clientX - x) * 0.0035, -1.1, 1.1); this.drag.y = T.MathUtils.clamp(dy + (e.clientY - y) * 0.0025, -0.4, 0.4); } });
    for (const n of ["pointerup", "pointercancel"]) this.canvas.addEventListener(n, () => { this.held = null; });
    this.canvas.addEventListener("webglcontextlost", (e) => { e.preventDefault(); this.onlost?.(); });
  }

  async load({ place, room, court, accused, seed }) {
    await Promise.race([document.fonts?.load('700 40px "Plus Jakarta Sans"'), new Promise((r) => { setTimeout(r, 1500); })]);
    const look = LOOKS[place.look] || LOOKS.general, spec = { look, room, accused, title: court, city: place.city, seed: `${seed}${place.city}` };
    const pm = new T.PMREMGenerator(this.renderer), sky = new T.Scene(); // soft light from all sides
    sky.add(new T.Mesh(new T.SphereGeometry(10, 16, 12), new T.MeshBasicMaterial({ color: "#8d8474", side: T.BackSide }))); for (const [x, y, z, s, c] of [[0, 8, 0, 5, "#fff6e4"], [-8, 3, 2, 3, "#ffe6bd"], [8, 3, -2, 2, "#bfd6e6"]]) { const m = new T.Mesh(new T.BoxGeometry(s, s, s), new T.MeshBasicMaterial({ color: new T.Color(c).multiplyScalar(5) })); m.position.set(x, y, z); sky.add(m); }
    this.env = pm.fromScene(sky, 0.06).texture; pm.dispose(); free(sky);
    this.inside = new T.Scene(); this.room = buildRoom(spec); this.inside.add(this.room.group); this.inside.environment = this.env; this.inside.environmentIntensity = 0.34; this.inside.background = new T.Color("#1c1611");
    this.spec = spec; this.scene = this.inside;
    this.canvas.setAttribute("aria-label", `3D view: ${court}${place.city ? `, ${place.city}` : ""}. The judge sits at the bench, the lawyer stands, and Nyaya the owl is on the table.`);
    this.cut("wide"); this.resize(); this.start();
    return look;
  }

  // --- Shots --------------------------------------------------------------------------------------
  cut(name, shots = this.room.shots) {
    const s = shots[name];
    Object.assign(this, { shot: s, shotAt: 0 }); this.drag.x = this.drag.y = 0; this.el.dataset.shot = name;
    if (this.room && shots === this.room.shots) this.room.avatar.root.visible = Boolean(s.you);
    this.renderer.shadowMap.needsUpdate = true;
  }
  look() {
    const s = this.shot, k = calm.matches ? 1 : ease(Math.min(1, this.shotAt / s.time)), t = this.time, still = calm.matches ? 0 : s.hand ? 1 : 0.5;
    this.camera.position.lerpVectors(s.from, s.to, k); this.camera.position.x += Math.sin(t * 0.7) * 0.006 * still; this.camera.position.y += Math.sin(t * 0.93) * 0.006 * still;
    this.aim.copy(s.at); if (s.atEnd) this.aim.lerp(s.atEnd, k);
    this.camera.lookAt(this.aim); if (!this.held) { this.drag.x *= 0.985; this.drag.y *= 0.985; }
    this.camera.rotateOnWorldAxis(UP, this.drag.x); this.camera.rotateX(this.drag.y);
    const a = this.camera.aspect, wide = 1.6, fov = a < wide ? T.MathUtils.radToDeg(2 * Math.atan(Math.tan(T.MathUtils.degToRad(s.fov / 2)) * Math.min(1.45, wide / a))) : s.fov; // keep both sides in view on a phone
    if (Math.abs(this.camera.fov - fov) > 0.01) { this.camera.fov = fov; this.camera.updateProjectionMatrix(); }
  }
  fade(on) { this.fader.classList.toggle("on", on); return new Promise((r) => { setTimeout(r, calm.matches ? 0 : 420); }); }

  // Opening: street, door, then the whole courtroom. Returns when it is over or skipped.
  async opening(onstep) {
    const run = ++this.run, wait = (s) => new Promise((done) => { const end = setTimeout(done, s * 1000); this.skip = () => { clearTimeout(end); this.skipped = true; done(); }; });
    this.skipped = false;
    if (!calm.matches) {
      try {
        const outside = new T.Scene(), city = buildCity(this.spec); outside.add(city.group); outside.fog = city.fog; outside.environment = this.env; outside.environmentIntensity = 0.5;
        this.scene = outside; this.city = city; this.cut("street", city.shots); onstep?.("outside"); await this.fade(false);
        if (!this.skipped) await wait(4.9);
        if (!this.skipped && run === this.run) { await this.fade(true); this.cut("door", city.shots); await this.fade(false); if (!this.skipped) await wait(1.7); }
        if (run !== this.run) return;
        await this.fade(true); this.scene = this.inside; this.city = null; free(outside);
      } catch { this.scene = this.inside; this.city = null; }
    }
    if (run !== this.run) return;
    this.cut("wide"); onstep?.("inside"); await this.fade(false);
    if (!this.skipped && !calm.matches) await wait(3.2);
    this.skip = null;
  }
  async enter() { this.cut("wide"); await this.fade(false); }

  // --- Who is speaking -------------------------------------------------------------------------------
  speaking(who) {
    if (!this.room) return;
    const { judge, lawyer, coach, face } = this.room;
    coach.talking = who === "nyaya"; judge.talking = who === "judge"; lawyer.talking = who === "lawyer";
    judge.target = who === "lawyer" ? face.lawyer : face.you; lawyer.target = who === "lawyer" ? face.you : face.judge;
    this.cut(["judge", "lawyer", "nyaya"].includes(who) ? who : "you");
  }

  // --- Drawing -------------------------------------------------------------------------------------------
  resize() {
    const w = this.el.clientWidth, h = this.el.clientHeight; if (!w || !h) return;
    this.renderer.setPixelRatio(this.ratio); this.renderer.setSize(w, h, false); this.camera.aspect = w / h; this.camera.updateProjectionMatrix();
    if (this.scene && this.shot) this.renderer.render(this.scene, this.camera); // a new size clears the picture, so draw at once
  }
  frame(dt) {
    this.time += dt; this.shotAt += dt;
    const where = this.scene === this.inside ? this.room : this.city;
    where?.tick(this.time, dt); for (const p of where?.people || []) p.tick(this.time, dt);
    this.look(); this.renderer.render(this.scene, this.camera);
  }
  start() {
    let last = performance.now();
    this.renderer.setAnimationLoop((now) => {
      const gap = (now - last) / 1000; last = now;
      if (document.hidden || !this.seen || !this.el.isConnected) return;
      this.frame(Math.min(gap, 0.1)); this.frames += 1;
      if (gap < 0.5) { this.slow = this.slow * 0.95 + gap * 0.05; if (this.frames > 45 && this.slow > 0.034 && this.ratio > 0.6) { this.ratio = Math.max(0.6, this.ratio * 0.8); this.frames = 0; this.slow = 0; this.resize(); } } // slow phone: draw fewer pixels
    });
  }
  still(name, outside = false) { // one finished frame, used to check the scenes
    if (!outside && ["judge", "lawyer", "nyaya"].includes(name)) this.speaking(name); this.cut(name, outside ? this.city.shots : this.room.shots); this.shotAt = this.shot.time * 0.8; for (const p of [this.room, this.city]) for (let i = 0; i < 30; i += 1) for (const q of p?.people || []) q.tick(this.time + i * 0.05, 0.05); this.frame(0.02); return this.canvas.toDataURL("image/jpeg", 0.86);
  }
  preview() { this.city = buildCity(this.spec); this.scene = new T.Scene(); this.scene.add(this.city.group); this.scene.fog = this.city.fog; this.scene.environment = this.env; this.scene.environmentIntensity = 0.5; }
  end() {
    this.onlost = null;
    this.run += 1; this.skip?.(); this.renderer.setAnimationLoop(null); this.sizer.disconnect(); this.watcher.disconnect();
    if (this.inside) free(this.inside); freeAll(); forgetPeople(); this.env?.dispose(); this.renderer.dispose(); this.renderer.forceContextLoss(); this.el.remove();
  }
}
const UP = new T.Vector3(0, 1, 0);
