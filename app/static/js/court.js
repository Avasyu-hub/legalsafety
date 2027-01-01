import { $, add, api, busy, confirmBox, day, fill, h, icon, me, note, options, plural, ring, segment, LANGS } from "./lib.js";
import { hush, micButton, speak } from "./voice.js";

const app = $("#app"), caseId = new URLSearchParams(location.search).get("case");
const KINDS = [["consumer", "Consumer Commission"], ["tenancy", "Rent or deposit dispute"], ["employment", "Labour or wage dispute"], ["money", "Money recovery or cheque bounce"], ["sensitive", "Harassment or violence (gentle questions)"]];
const NAMES = { judge: "Judge", lawyer: "Other side's lawyer", you: "You" };
let sound = localStorage.getItem("jp-sound") !== "off";

async function home() {
  hush();
  $("#intro").hidden = false;
  const [{ cases }, { sessions }] = await Promise.all([api("/api/cases"), api("/api/court/sessions")]);
  const button = h("button", { class: "btn gold big" }, icon("gavel"), "Enter the courtroom");
  let language = "en";
  const manual = h("div", { hidden: cases.some((c) => c.id === caseId) }, h("div", { class: "field" }, h("label", { for: "kind" }, "Type of dispute"), h("select", { id: "kind", name: "kind" }, options(KINDS))),
    h("div", { class: "field" }, h("label", { for: "summary" }, "What is your case about?"), h("textarea", { id: "summary", name: "summary", rows: 4, maxLength: 3000, placeholder: "Example: I bought a fridge for ₹32,000 in May. It stopped working in 10 days and the shop refuses a refund." })));
  const form = h("form", { class: "card", onsubmit: (e) => { e.preventDefault(); const v = Object.fromEntries(new FormData(form)); busy(button, async () => play(await api("/api/court/sessions", { body: { ...v, case_id: v.case_id || null, language } }), true)); } },
    cases.length > 0 && h("div", { class: "field" }, h("label", { for: "case" }, "Which case?"), h("select", { id: "case", name: "case_id", onchange: (e) => { manual.hidden = Boolean(e.target.value); } }, options([["", "Describe one now"], ...cases.map((c) => [c.id, `${c.label}: ${c.summary.slice(0, 60)}`])], caseId || ""))),
    manual, h("div", { class: "field" }, h("label", { for: "difficulty" }, "How tough?"), h("select", { id: "difficulty", name: "difficulty" }, options([["gentle", "Gentle: clear questions"], ["standard", "Standard: some challenge"], ["tough", "Tough: the lawyer pushes hard"]]))),
    h("div", { class: "field" }, h("span", { class: "label" }, "Language"), segment(LANGS, language, (v) => { language = v; }, "Language")), button);
  fill(app, h("div", { class: "grid side" }, form, h("aside", { class: "stack" },
    sessions.length > 0 && h("section", { class: "card" }, h("h2", {}, "Earlier practice"), h("ul", { class: "list" }, sessions.map((s) => h("li", { class: "row between" }, h("div", {}, h("strong", {}, s.label), h("p", { class: "small muted" }, `${day(s.created_at)} · ${plural(s.answered, "answer")}${s.overall === null ? "" : ` · ${s.overall}/100`}`)), h("div", { class: "row" }, h("button", { class: "btn line sm", onclick: (e) => busy(e.currentTarget, async () => play(await api(`/api/court/sessions/${s.id}`))) }, s.ended ? "Review" : "Continue"),
      h("button", { class: "btn quiet sm icon-only", "aria-label": "Delete this practice", onclick: async () => { if (await confirmBox("Delete this practice?", "Your answers and feedback will be removed.")) { await api(`/api/court/sessions/${s.id}`, { method: "DELETE" }); home(); } } }, icon("trash-2"))))))),
    h("section", { class: "card sunk" }, h("h3", {}, "In a real court"), h("ul", { class: "small" }, ["Stand when you speak. Say “Sir” or “Madam”, or “Your Honour”.", "Answer only what is asked. Say “I do not remember” if that is true.", "Bring originals and three sets of copies.", "You may speak for yourself. You may also ask for a free legal aid advocate."].map((x) => h("li", {}, x)))))));
}

async function play(s, fresh = false) {
  $("#intro").hidden = true;
  const last = s.turns.at(-1);
  const scene = $("#scene").content.cloneNode(true).firstElementChild;
  const talking = (who, on) => $(`#${who}`, scene)?.classList.toggle("talking", on);
  const say = async () => { if (last.who === "you") return; hush(); talking(last.who, true); if (sound) await speak(last.text, s.language, last.who); else await new Promise((r) => { setTimeout(r, 1800); }); talking(last.who, false); };
  const area = h("textarea", { rows: 3, maxLength: 2000, "aria-label": "Your answer", lang: s.language, placeholder: "Type or speak your answer" });
  const send = h("button", { class: "btn gold", type: "submit" }, icon("send"), "Answer");
  const tools = h("div", { class: "row" });
  const finish = h("button", { type: "button", class: "btn line", onclick: (e) => busy(e.currentTarget, async () => play(await api(`/api/court/sessions/${s.id}/feedback`, { method: "POST" }))) }, "End and get feedback");
  const form = h("form", { class: "card", onsubmit: (e) => { e.preventDefault(); if (!area.value.trim()) return; hush(); busy(send, async () => play(await api(`/api/court/sessions/${s.id}/answer`, { body: { text: area.value } }), true)); } }, area, h("div", { class: "row between mt" }, tools, h("div", { class: "row" }, s.answered > 0 && finish, send)));
  const f = s.feedback;
  fill(app, h("div", { class: "row between mb" }, h("div", {}, h("h1", {}, s.label), h("p", { class: "small muted" }, s.ended ? "Hearing over" : `Question ${s.answered + 1} of ${s.rounds}`)), h("div", { class: "row" }, h("button", { class: "btn line sm", "aria-pressed": String(sound), onclick: (e) => { sound = !sound; localStorage.setItem("jp-sound", sound ? "on" : "off"); if (!sound) hush(); e.currentTarget.lastChild.textContent = sound ? "Voice on" : "Voice off"; } }, icon("volume-2"), h("span", {}, sound ? "Voice on" : "Voice off")), h("button", { class: "btn line sm", onclick: () => home() }, "Leave"))),
    h("div", { class: "grid side" }, h("div", { class: "stack" },
      f && feedback(f, s),
      !f && h("div", {}, h("div", { class: `court-stage ${`scene-${s.scene}`}` }, scene), h("div", { class: "speech", "aria-live": "polite", lang: s.language }, h("b", {}, NAMES[last.who]), last.text, h("div", {}, h("button", { type: "button", class: "btn quiet sm", onclick: say }, icon("volume-2"), "Hear it again")))),
      !f && last.tip && note("teal", "lightbulb", h("strong", {}, "Nyaya: "), h("span", { lang: s.language }, last.tip)),
      !f && (s.ended ? h("div", { class: "card" }, h("p", {}, "The hearing is over. See how you did."), finish) : form)),
    h("aside", { class: "card" }, h("h2", {}, "What was said"), h("div", { class: "chat", lang: s.language, vars: { "max-height": f ? "none" : "60vh", overflow: "auto" } }, s.turns.map((t) => h("div", { class: `bubble${t.who === "you" ? " me" : ""}` }, h("div", { class: "tiny" }, NAMES[t.who]), t.text))))));
  const log = $(".chat", app); log.scrollTop = log.scrollHeight;
  if (f) { scrollTo({ top: 0 }); return; }
  if (!s.ended) { const mic = await micButton({ language: () => s.language, ontext: (t) => { area.value = `${area.value} ${t}`.trim(); } }); if (mic) add(tools, mic); if (matchMedia("(pointer: fine)").matches) area.focus({ preventScroll: true }); }
  if (fresh) say();
}

function feedback(f, s) {
  return h("section", { class: "card stack" }, h("div", { class: "row" }, ring(f.overall, f.overall >= 70 ? "green" : "", String(f.overall)), h("div", { class: "grow" }, h("h2", {}, "Your practice score"), h("p", { class: "small muted" }, "How clear and complete your answers were. It does not predict your real case."))),
    h("div", { class: "stack-s" }, f.marks.map((m) => { const i = h("i"); requestAnimationFrame(() => { i.style.width = `${m.score * 10}%`; }); return h("div", {}, h("div", { class: "row between small" }, h("strong", {}, m.label), `${m.score}/10`), h("div", { class: `bar ${m.score >= 7 ? "green" : ""}` }, i)); })),
    f.strengths.length > 0 && h("div", {}, h("h3", {}, "What went well"), h("ul", {}, f.strengths.map((x) => h("li", {}, x)))), f.improve.length > 0 && h("div", {}, h("h3", {}, "Work on this"), h("ul", {}, f.improve.map((x) => h("li", {}, x)))),
    f.opening && h("div", {}, h("h3", {}, "An opening statement to practise"), h("p", { class: "card sunk pre", lang: s.language }, f.opening)), h("div", { class: "row" }, h("button", { class: "btn gold", onclick: () => home() }, "Practise again"), h("a", { class: "btn line", href: "/cases" }, "My cases")));
}

Promise.all([me(), home()]).catch((e) => fill(app, note("red", "circle-alert", e.message)));
addEventListener("pagehide", hush);
