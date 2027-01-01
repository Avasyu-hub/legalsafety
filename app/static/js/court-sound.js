// Soft sounds of a courtroom, made on the phone: a fan, people talking low, paper, a chair. No sound files.
const LOUD = { gentle: 0.55, standard: 0.85, tough: 1.15 };

export function build(ctx, out, level, closed) {
  const size = ctx.sampleRate * 4, noise = ctx.createBuffer(1, size, ctx.sampleRate), data = noise.getChannelData(0);
  let last = 0; for (let i = 0; i < size; i += 1) { last = (last + 0.02 * (Math.random() * 2 - 1)) / 1.02; data[i] = last * 3.2; }
  for (let i = 0; i < 4000; i += 1) { const k = i / 4000; data[i] = data[i] * k + data[size - 4000 + i] * (1 - k); } // no click where it repeats
  const source = (type, frequency, q, gain) => {
    const s = ctx.createBufferSource(), f = ctx.createBiquadFilter(), g = ctx.createGain();
    s.buffer = noise; s.loop = true; s.loopEnd = (size - 4000) / ctx.sampleRate; Object.assign(f, { type }); f.frequency.value = frequency; f.Q.value = q; g.gain.value = gain;
    s.connect(f).connect(g).connect(out); s.start(0, Math.random() * 3); return g;
  };
  const wave = (target, hertz, depth) => { const o = ctx.createOscillator(), g = ctx.createGain(); o.frequency.value = hertz; g.gain.value = depth; o.connect(g).connect(target); o.start(); };
  const fan = source("lowpass", 180, 0.4, 0.16); wave(fan.gain, 2.1, 0.03);
  if (!closed) for (const [f, a, b] of [[260, 0.9, 0.23], [420, 1.3, 0.31], [640, 1.7, 0.19], [900, 2.3, 0.27]]) { const v = source("bandpass", f, 3.2, 0.62 * level); wave(v.gain, a * 2.6, 0.24 * level); wave(v.gain, b, 0.3 * level); } // voices far away
  return { noise };
}
function small(ctx, out, noise, level) { // now and then: paper, or a chair
  const t = ctx.currentTime, g = ctx.createGain(); g.connect(out);
  if (Math.random() > 0.35) {
    const s = ctx.createBufferSource(), f = ctx.createBiquadFilter(); s.buffer = noise; f.type = "highpass"; f.frequency.value = 2400; s.connect(f).connect(g);
    g.gain.setValueAtTime(0, t); for (let i = 1; i < 6; i += 1) g.gain.linearRampToValueAtTime(i % 2 ? 0.5 * level : 0.08, t + i * 0.09); g.gain.linearRampToValueAtTime(0, t + 0.6); s.start(t, Math.random() * 2, 0.7);
  } else { const o = ctx.createOscillator(); o.frequency.setValueAtTime(120, t); o.frequency.exponentialRampToValueAtTime(55, t + 0.16); o.connect(g); g.gain.setValueAtTime(0.16 * level, t); g.gain.exponentialRampToValueAtTime(0.001, t + 0.22); o.start(t); o.stop(t + 0.24); }
}

let room = null;
export function startRoom(difficulty, closed) {
  const Ctx = window.AudioContext || window.webkitAudioContext;
  if (room || !Ctx) return;
  try {
    const ctx = new Ctx(), out = ctx.createGain(), level = LOUD[difficulty] || LOUD.gentle; out.gain.value = 0; out.connect(ctx.destination);
    const { noise } = build(ctx, out, level, closed);
    room = { ctx, out, volume: 0.5, timer: 0 };
    const next = () => { room.timer = setTimeout(() => { if (!room) return; if (ctx.state === "running" && !closed) small(ctx, out, noise, level); next(); }, 5000 + Math.random() * 9000); };
    next(); loud(1);
  } catch { room = null; }
}
/** 1: normal. Low while someone speaks. 0 while the microphone is open. */
export function loud(k) { if (room) { room.out.gain.cancelScheduledValues(room.ctx.currentTime); room.out.gain.setTargetAtTime(room.volume * k, room.ctx.currentTime, 0.35); } }
export function stopRoom() { if (!room) return; clearTimeout(room.timer); room.ctx.close().catch(() => {}); room = null; }
document.addEventListener("visibilitychange", () => { if (room) (document.hidden ? room.ctx.suspend() : room.ctx.resume()).catch(() => {}); });
