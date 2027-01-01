import { $, add, api, busy, confirmBox, day, fill, h, icon, me, note, options, plural, ring, segment, LANGS } from "./lib.js";
import { hush, micButton, speak } from "./voice.js";

const app = $("#app"), caseId = new URLSearchParams(location.search).get("case");
const KINDS = [["consumer", "Consumer complaint"], ["criminal", "Criminal case: I am the victim or a witness"], ["accused", "Criminal case: the case is against me"], ["tenancy", "Rent, deposit or property"], ["employment", "Salary or job"], ["money", "Money recovery"], ["cheque", "Cheque bounce"], ["sensitive", "Harassment or violence (gentle questions)"]];
const CITIES = ["Agra", "Ahmedabad", "Amritsar", "Bengaluru", "Bhopal", "Bhubaneswar", "Chandigarh", "Chennai", "Coimbatore", "Cuttack", "Dehradun", "Delhi", "Faridabad", "Ghaziabad", "Guwahati", "Gurugram", "Howrah", "Hyderabad", "Indore", "Jaipur", "Jammu", "Jamshedpur", "Jodhpur", "Kanpur", "Kochi", "Kolkata", "Kozhikode", "Lucknow", "Ludhiana", "Madurai", "Mumbai", "Mysuru", "Nagpur", "Nashik", "Noida", "Panaji", "Patna", "Pune", "Raipur", "Rajkot", "Ranchi", "Shillong", "Shimla", "Siliguri", "Srinagar", "Surat", "Thane", "Thiruvananthapuram", "Udaipur", "Vadodara", "Varanasi", "Vijayawada", "Visakhapatnam", "Warangal"];
let sound = localStorage.getItem("jp-sound") !== "off", flat = localStorage.getItem("jp-court") === "2d";
let film = null, filmFor = "", current = null; // the 3D scene stays alive between answers

function endFilm() { film?.end(); film = null; filmFor = ""; if (document.fullscreenElement) document.exitFullscreen().catch(() => {}); }

async function home() {
  hush();
  endFilm();
  $("#intro").hidden = false;
  const [{ cases }, { sessions }] = await Promise.all([api("/api/cases"), api("/api/court/sessions")]);
  const button = h("button", { class: "btn gold big" }, icon("gavel"), "Enter the courtroom");
  let language = "en";
  const saved = cases.some((c) => c.id === caseId);
  const kind = h("select", { id: "kind", name: "kind" }), kinds = (own) => fill(kind, options(own ? [["", "Best match for my case"], ...KINDS] : KINDS));
  kinds(saved);
  const city = h("input", { id: "city", name: "city", list: "cities", maxLength: 60, autocomplete: "off", placeholder: "Example: Kolkata", value: cases.find((c) => c.id === caseId)?.city || "" });
  const manual = h("div", { hidden: saved }, h("div", { class: "field" }, h("label", { for: "summary" }, "What is your case about?"), h("textarea", { id: "summary", name: "summary", rows: 4, maxLength: 3000, placeholder: "Example: I bought a fridge for ₹32,000 in May. It stopped working in 10 days and the shop refuses a refund." })));
  const form = h("form", { class: "card", onsubmit: (e) => { e.preventDefault(); const v = Object.fromEntries(new FormData(form)); busy(button, async () => play(await api("/api/court/sessions", { body: { ...v, case_id: v.case_id || null, language } }), true)); } },
    cases.length > 0 && h("div", { class: "field" }, h("label", { for: "case" }, "Which case?"), h("select", { id: "case", name: "case_id", onchange: (e) => { manual.hidden = Boolean(e.target.value); kinds(manual.hidden); city.value = cases.find((c) => c.id === e.target.value)?.city || ""; } }, options([["", "Describe one now"], ...cases.map((c) => [c.id, `${c.label}: ${c.summary.slice(0, 60)}`])], caseId || ""))),
    manual, h("div", { class: "grid two" }, h("div", { class: "field" }, h("label", { for: "kind" }, "Type of court"), kind), h("div", { class: "field" }, h("label", { for: "city" }, "City of the court"), city, h("datalist", { id: "cities" }, CITIES.map((x) => h("option", { value: x }))))),
    h("div", { class: "field" }, h("label", { for: "difficulty" }, "How tough?"), h("select", { id: "difficulty", name: "difficulty" }, options([["gentle", "Gentle: clear questions"], ["standard", "Standard: some challenge"], ["tough", "Tough: the lawyer pushes hard"]]))),
    h("div", { class: "field" }, h("span", { class: "label" }, "Language"), segment(LANGS, language, (v) => { language = v; }, "Language")), button);
  fill(app, h("div", { class: "grid side" }, form, h("aside", { class: "stack" },
    sessions.length > 0 && h("section", { class: "card" }, h("h2", {}, "Earlier practice"), h("ul", { class: "list" }, sessions.map((s) => h("li", { class: "row between" }, h("div", {}, h("strong", {}, s.place.city ? `${s.court}, ${s.place.city}` : s.court), h("p", { class: "small muted" }, `${s.label} · ${day(s.created_at)} · ${plural(s.answered, "answer")}${s.overall === null ? "" : ` · ${s.overall}/100`}`)), h("div", { class: "row" }, h("button", { class: "btn line sm", onclick: (e) => busy(e.currentTarget, async () => play(await api(`/api/court/sessions/${s.id}`))) }, s.ended ? "Review" : "Continue"),
      h("button", { class: "btn quiet sm icon-only", "aria-label": "Delete this practice", onclick: async () => { if (await confirmBox("Delete this practice?", "Your answers and feedback will be removed.")) { await api(`/api/court/sessions/${s.id}`, { method: "DELETE" }); home(); } } }, icon("trash-2"))))))),
    h("section", { class: "card sunk" }, h("h3", {}, "In a real court"), h("ul", { class: "small" }, ["Stand when you speak. Say “Sir” or “Madam”, or “Your Honour”.", "Answer only what is asked. Say “I do not remember” if that is true.", "Bring originals and three sets of copies.", "You may speak for yourself. You may also ask for a free legal aid advocate."].map((x) => h("li", {}, x)))))));
}

// The scene for this hearing: 3D where the phone can draw it, else the simple picture.
async function openFilm(s) {
  const key = `${s.kind}|${s.place.city}|${s.place.look}`;
  if (!flat && film && filmFor === key) return film;
  endFilm();
  if (flat) return null;
  let next = null;
  try {
    const { Stage, canDraw } = await import("./court3d/stage.js");
    if (!canDraw()) return null;
    next = new Stage();
    next.about = (await next.load({ place: s.place, room: s.room, court: s.court, accused: s.kind === "accused", seed: s.kind })).about;
    next.onlost = () => { flat = true; hush(); play(current); };
    film = next; filmFor = key;
  } catch (e) { console.warn("3D view is not available", e); next?.end(); }
  return film;
}
function picture(s) {
  const scene = $("#scene").content.cloneNode(true).firstElementChild;
  return { el: h("div", { class: `court-stage scene-${{ consumer: "consumer", criminal: "criminal", civil: "property" }[s.room] || "civil"}-court` }, scene), speaking: (who) => { for (const x of ["judge", "lawyer", "nyaya"]) $(`#${x}`, scene).classList.toggle("talking", x === who); } };
}

async function play(s, fresh = false) {
  $("#intro").hidden = true; current = s;
  const last = s.turns.at(-1), f = s.feedback, names = { judge: "Judge", lawyer: s.lawyer, you: "You", nyaya: "Nyaya, your helper" }, woman = s.room === "closed";
  if (f) endFilm(); else if (!flat && !film) fill(app, h("div", { class: "court3d waiting" }, h("p", {}, "Opening the courtroom")));
  const moving = f ? null : await openFilm(s), view = f ? null : moving || picture(s);
  // The judge or the lawyer speaks, then Nyaya gives a tip, then it is your turn. Typing or the microphone stops them.
  let round = 0, busyTalking = false;
  const caption = (who, text) => fill(line, h("b", {}, names[who]), h("span", {}, text));
  const say = async () => {
    if (last.who === "you") return;
    const mine = ++round, live = () => mine === round && turnId === now && film === moving;
    busyTalking = true;
    for (const [who, text] of [[last.who, last.text], ...(last.tip && !s.ended ? [["nyaya", last.tip]] : [])]) {
      hush(); caption(who, text); view.speaking(who);
      const voice = who === "nyaya" ? "mascot" : woman ? { judge: "lawyer", lawyer: "judge" }[who] : who, began = Date.now(); // the voice fits the one on screen
      if (sound) await speak(text, s.language, voice);
      if (live() && Date.now() - began < 900) await new Promise((r) => { setTimeout(r, Math.min(7000, 1200 + text.length * 45)); }); // no voice: time to read
      if (!live()) return;
    }
    yourTurn();
  };
  const yourTurn = () => { round += 1; busyTalking = false; caption(last.who, last.text); view.speaking(""); };
  const interrupt = () => { if (busyTalking) { hush(); yourTurn(); } };
  const now = ++turnId;
  const area = h("textarea", { oninput: interrupt, rows: 2, maxLength: 2000, "aria-label": "Your answer", lang: s.language, placeholder: "Type or speak your answer" });
  const send = h("button", { class: "btn gold", type: "submit" }, icon("send"), "Answer"), tools = h("div", { class: "row" });
  const finish = h("button", { type: "button", class: "btn line", onclick: (e) => busy(e.currentTarget, async () => play(await api(`/api/court/sessions/${s.id}/feedback`, { method: "POST" }))) }, "End and get feedback");
  const form = h("form", { class: "card answer", onsubmit: (e) => { e.preventDefault(); if (!area.value.trim()) return; hush(); busy(send, async () => play(await api(`/api/court/sessions/${s.id}/answer`, { body: { text: area.value } }), true)); } }, area, h("div", { class: "row between mt" }, tools, h("div", { class: "row" }, s.answered > 0 && finish, send)));
  const voice = h("button", { type: "button", class: "btn line sm", "aria-pressed": String(sound), onclick: () => { sound = !sound; localStorage.setItem("jp-sound", sound ? "on" : "off"); if (!sound) hush(); voice.setAttribute("aria-pressed", String(sound)); voice.lastChild.textContent = sound ? "Voice on" : "Voice off"; } }, icon("volume-2"), h("span", {}, sound ? "Voice on" : "Voice off"));
  const swap = !f && h("button", { type: "button", class: "btn line sm", onclick: (e) => busy(e.currentTarget, async () => { flat = Boolean(moving); localStorage.setItem("jp-court", flat ? "2d" : "3d"); hush(); await play(s, !flat); }) }, moving ? "Simple view" : "3D view");
  const line = h("div", { class: "subtitle", "aria-live": "polite", lang: s.language }, h("b", {}, names[last.who]), h("span", {}, last.text));
  const old = moving && $(".theatre", app), keep = old && old.contains(moving.el); // keep the same screen, so full screen and the film go on
  const theatre = !f && !keep && h("section", { class: `theatre${moving ? "" : " flat"}`, "aria-label": "Courtroom" }, h("div", { class: "screen" }, view.el, line), !s.ended && form);
  const full = moving && document.fullscreenEnabled && h("button", { type: "button", class: "btn line sm", onclick: () => (document.fullscreenElement ? document.exitFullscreen() : $(".theatre").requestFullscreen()).catch(() => {}) }, "Full screen");
  const wasFull = Boolean(document.fullscreenElement);
  const head = h("div", { class: "row between mb" }, h("div", {}, h("h1", {}, s.place.city ? `${s.court}, ${s.place.city}` : s.court), h("p", { class: "small muted" }, `${s.label} · ${s.ended ? "Hearing over" : `Question ${s.answered + 1} of ${s.rounds + 1}`}`)), h("div", { class: "row" }, !f && voice, !f && last.who !== "you" && h("button", { type: "button", class: "btn line sm", onclick: say }, "Hear it again"), swap, full, h("button", { class: "btn line sm", onclick: () => home() }, "Leave")));
  const chat = h("div", { class: "card" }, h("h2", {}, "What was said"), h("div", { class: "chat", lang: s.language, vars: { "max-height": f ? "none" : "46vh", overflow: "auto" } }, s.turns.map((t) => h("div", { class: `bubble${t.who === "you" ? " me" : ""}` }, h("div", { class: "tiny" }, names[t.who]), t.text))));
  const side = h("div", { class: "stack" }, last.tip && note("teal", "lightbulb", h("strong", {}, "Nyaya: "), h("span", { lang: s.language }, last.tip)), s.ended && h("div", { class: "card" }, h("p", {}, "The hearing is over. See how you did."), finish), s.note && note("amber", "triangle-alert", s.note),
    moving && h("p", { class: "small muted" }, `Drawn from ${moving.about}. It is not a copy of the real court. Drag the picture to look around.`));
  if (keep) {
    $(".subtitle", old).replaceWith(line); $(".answer", old)?.remove(); if (!s.ended) old.append(form);
    fill($(".court-head", app), head); fill($(".court-more", app), side, chat);
  } else fill(app, h("div", { class: "court-head" }, head), f ? h("div", { class: "grid side" }, feedback(f, s), chat) : theatre, !f && h("div", { class: "grid side mt court-more" }, side, chat));
  const log = $(".chat", app); if (!f) log.scrollTop = log.scrollHeight;
  if (f) { scrollTo({ top: 0 }); return; }
  if (!s.ended) { const mic = await micButton({ language: () => s.language, ontext: (t) => { area.value = `${area.value} ${t}`.trim(); } }); if (mic) { mic.addEventListener("click", interrupt, true); add(tools, mic); } if (!wasFull && matchMedia("(pointer: fine)").matches) area.focus({ preventScroll: true }); }
  if (moving && !moving.opened) {
    moving.opened = true;
    if (fresh) {
      const title = h("div", { class: "title" }, h("strong", {}, s.place.city || "India"), h("span", {}, s.court)), skip = h("button", { type: "button", class: "btn line sm skip-film", onclick: () => moving.skip?.() }, "Skip");
      add($(".screen", app), title, skip); line.hidden = true;
      await moving.opening((where) => { title.classList.toggle("on", where === "outside"); });
      title.remove(); skip.remove(); line.hidden = false;
      if (film !== moving) return; // left during the opening
    } else await moving.enter();
  }
  if (fresh) await say(); else view.speaking("");
}
let turnId = 0;

function feedback(f, s) {
  return h("section", { class: "card stack" }, h("div", { class: "row" }, ring(f.overall, f.overall >= 70 ? "green" : "", String(f.overall)), h("div", { class: "grow" }, h("h2", {}, "Your practice score"), h("p", { class: "small muted" }, "How clear and complete your answers were. It does not predict your real case."))),
    h("div", { class: "stack-s" }, f.marks.map((m) => { const i = h("i"); requestAnimationFrame(() => { i.style.width = `${m.score * 10}%`; }); return h("div", {}, h("div", { class: "row between small" }, h("strong", {}, m.label), `${m.score}/10`), h("div", { class: `bar ${m.score >= 7 ? "green" : ""}` }, i)); })),
    f.strengths.length > 0 && h("div", {}, h("h3", {}, "What went well"), h("ul", {}, f.strengths.map((x) => h("li", {}, x)))), f.improve.length > 0 && h("div", {}, h("h3", {}, "Work on this"), h("ul", {}, f.improve.map((x) => h("li", {}, x)))),
    f.opening && h("div", {}, h("h3", {}, "An opening statement to practise"), h("p", { class: "card sunk pre", lang: s.language }, f.opening)), h("div", { class: "row" }, h("button", { class: "btn gold", onclick: () => home() }, "Practise again"), h("a", { class: "btn line", href: "/cases" }, "My cases")));
}

Promise.all([me(), home()]).catch((e) => fill(app, note("red", "circle-alert", e.message)));
addEventListener("pagehide", () => { hush(); endFilm(); });
