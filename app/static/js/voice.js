// Speech in and out. Uses the server's Indian-language voices when set up, else the browser's own engine.
import { api, h, icon, me, toast } from "./lib.js";

const CODES = { en: "en-IN", hi: "hi-IN", bn: "bn-IN" };
const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;

export async function canListen() {
  const { features } = await me();
  return Boolean((features.voice && navigator.mediaDevices && window.MediaRecorder) || Recognition);
}

const QUIET = 3200, WAIT = 15000; // hands-free: stop after this much silence, or when nobody speaks

/** A microphone button. button.listen() opens it for one answer and stops by itself when the person stops talking.
 *  onstate(open) follows the microphone. ondone(heard, auto) comes when the words are in. button.drop() throws the recording away. */
export async function micButton({ language, ontext, label = "Speak", onstate = () => {}, ondone = () => {}, onrefused = () => {} }) {
  const { features } = await me();
  const server = features.voice && navigator.mediaDevices && window.MediaRecorder;
  if (!server && !Recognition) return null;
  let stop = null, opening = false, run = 0;
  const text = h("span", {}, label);
  const button = h("button", { type: "button", class: "btn line", onclick: () => (stop ? stop() : start(false)) }, icon("mic"), text);
  const state = (on) => { button.classList.toggle("rec", on); text.textContent = on ? "Stop" : label; button.setAttribute("aria-pressed", String(on)); onstate(on); };
  const refused = () => { toast("Please allow the microphone, or type instead.", true); onrefused(); };

  async function start(auto) {
    if (stop || opening) return;
    const mine = ++run;
    if (server) {
      let stream;
      opening = true;
      try { stream = await navigator.mediaDevices.getUserMedia({ audio: true }); } catch { refused(); return; } finally { opening = false; }
      if (mine !== run) { stream.getTracks().forEach((t) => t.stop()); return; }
      const type = ["audio/webm", "audio/mp4", "audio/ogg"].find((t) => MediaRecorder.isTypeSupported(t)) || "";
      const recorder = new MediaRecorder(stream, type ? { mimeType: type } : {});
      const parts = [];
      const timer = setTimeout(() => stop?.(), 29000); // the speech service takes clips of up to 30 seconds
      let spoke = !auto;
      const unwatch = auto ? watch(stream, () => { spoke = true; }, () => stop?.()) : () => {};
      recorder.ondataavailable = (e) => parts.push(e.data);
      recorder.onstop = async () => {
        clearTimeout(timer); unwatch();
        stream.getTracks().forEach((t) => t.stop());
        stop = null; state(false);
        if (mine !== run) return;
        if (!spoke) { ondone(false, auto); return; }
        button.classList.add("busy");
        const ext = (type || "audio/webm").includes("mp4") ? "m4a" : (type || "webm").includes("ogg") ? "ogg" : "webm";
        const form = new FormData();
        form.append("file", new Blob(parts, { type }), `voice.${ext}`);
        form.append("language", language());
        let said = "";
        try { ({ text: said } = await api("/api/voice/transcribe", { form })); if (mine !== run) return; if (said) ontext(said); else toast("We did not hear anything. Please try again.", true); } catch (e) { toast(e.message, true); } finally { button.classList.remove("busy"); }
        ondone(Boolean(said), auto);
      };
      stop = () => { if (recorder.state !== "inactive") recorder.stop(); };
      recorder.start(); state(true);
      return;
    }
    const r = new Recognition();
    let heard = false, timer = 0;
    const later = (ms) => { if (auto) { clearTimeout(timer); timer = setTimeout(() => r.stop(), ms); } };
    r.lang = CODES[language()] || "en-IN"; r.continuous = true; r.interimResults = auto;
    r.onresult = (e) => { if (mine !== run) return; later(QUIET); for (let i = e.resultIndex; i < e.results.length; i += 1) if (e.results[i].isFinal) { heard = true; ontext(e.results[i][0].transcript.trim()); } };
    r.onerror = (e) => { if (mine !== run) return; if (e.error === "not-allowed") refused(); else if (e.error !== "no-speech" && e.error !== "aborted") toast("Voice typing is not available here. Please type instead.", true); };
    r.onend = () => { clearTimeout(timer); stop = null; state(false); if (mine === run) ondone(heard, auto); };
    stop = () => r.stop();
    later(WAIT); r.start(); state(true);
  }
  button.listen = () => start(true);
  button.drop = () => { run += 1; stop?.(); };
  return button;
}

// Follow how loud the microphone is, to know when the person starts and stops talking.
function watch(stream, onspeech, onquiet) {
  const Ctx = window.AudioContext || window.webkitAudioContext;
  if (!Ctx) return () => {};
  const ctx = new Ctx(), a = ctx.createAnalyser(), data = new Float32Array(1024); a.fftSize = 1024; ctx.createMediaStreamSource(stream).connect(a);
  let floor = 0.01, spoke = false, quiet = performance.now() + WAIT - QUIET;
  const timer = setInterval(() => {
    a.getFloatTimeDomainData(data); let sum = 0; for (const x of data) sum += x * x; const level = Math.sqrt(sum / data.length), now = performance.now();
    if (level > Math.max(0.015, floor * 2.6)) { quiet = now; if (!spoke) { spoke = true; onspeech(); } } else floor = floor * 0.95 + level * 0.05;
    if (now - quiet > QUIET) { clearInterval(timer); onquiet(); }
  }, 100);
  return () => { clearInterval(timer); ctx.close().catch(() => {}); };
}

let playing = null;
let asked = 0;
export function hush() { asked += 1; playing?.pause(); playing = null; window.speechSynthesis?.cancel(); }

export async function speak(text, language = "en", speaker = "mascot") {
  hush();
  const mine = asked; // if someone stops the voice while it is still loading, it must not start late
  const { features } = await me();
  if (mine !== asked) return;
  if (features.voice) {
    try {
      const res = await api("/api/voice/speak", { body: { text: text.slice(0, 1000), language, speaker }, raw: true });
      if (mine !== asked) return;
      const audio = new Audio(URL.createObjectURL(await res.blob()));
      playing = audio;
      await audio.play();
      await new Promise((done) => { audio.onended = done; audio.onpause = done; });
      return;
    } catch { /* use the browser voice */ }
  }
  if (!window.speechSynthesis || mine !== asked) return;
  const u = new SpeechSynthesisUtterance(text);
  u.lang = CODES[language] || "en-IN";
  u.rate = 0.96;
  u.pitch = speaker === "judge" ? 0.8 : speaker === "lawyer" ? 1.05 : 1.2;
  const voice = speechSynthesis.getVoices().find((v) => v.lang.replace("_", "-") === u.lang);
  if (voice) u.voice = voice;
  await new Promise((done) => { u.onend = done; u.onerror = done; speechSynthesis.speak(u); setTimeout(done, 1500 + text.length * 110); });
}

export const speakButton = (getText, language = "en") => {
  let on = false;
  const button = h("button", { type: "button", class: "btn quiet sm", onclick: async () => {
    if (on) { hush(); return; }
    on = true; button.lastChild.textContent = "Stop";
    await speak(getText(), language);
    on = false; button.lastChild.textContent = "Listen";
  } }, icon("volume-2"), h("span", {}, "Listen"));
  return button;
};
