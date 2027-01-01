import { $, add, api, bar, busy, confirmBox, copyText, day, daysLeft, dialog, empty, fileDrop, fill, h, hashFile, icon, inr, link, loading, me, meta, note, openFile, options, plural, position, ring, segment, setShareToken, size, stamp, toast, translator } from "./lib.js";
import { saathPanel, stopSaath } from "./saath.js";
import { speakButton } from "./voice.js";

const app = $("#app");
const shared = location.pathname === "/shared" && location.hash.length > 10 ? location.hash.slice(1).split(".") : null;
const id = shared ? shared[0] : location.pathname.split("/")[2];
if (shared) setShareToken(shared.slice(1).join("."));
const base = `/api/cases/${id}`;

let c, info, user, tab = "overview", preference = "balanced";
const owner = () => c.role === "owner";
const canHelp = () => c.role !== "view";

const TABS = [["overview", "Overview"], ["facts", "Facts"], ["rights", "Rights"], ["route", "Route and steps"], ["evidence", "Evidence"], ["timeline", "Dates and history"], ["documents", "Documents"], ["saath", "Saath"], ["share", "Share"]];

function go(name) {
  tab = name;
  if (!shared) history.replaceState(null, "", `#${name}`);
  render();
  $(".tabs")?.scrollIntoView({ block: "nearest" });
}
const save = async (path, opts, message) => { const r = await api(base + path, opts); c = r.case || r; render(); if (message) toast(message); return r; };
const formValues = (form) => Object.fromEntries(new FormData(form));

// --- Shell --------------------------------------------------------------------------------------
function render() {
  const visible = TABS.filter(([key]) => (key !== "share" || owner()) && (key !== "saath" || (owner() && c.saath_ok)));
  if (!visible.some(([key]) => key === tab)) tab = "overview";
  stopSaath();
  const tabBar = h("div", { class: "tabs", role: "tablist", "aria-label": "Case sections" }, visible.map(([key, label]) =>
    h("button", { role: "tab", id: `tab-${key}`, "aria-selected": String(key === tab), "aria-controls": "panel", tabIndex: key === tab ? 0 : -1, onclick: () => go(key),
      onkeydown: (e) => { const move = { ArrowRight: 1, ArrowLeft: -1 }[e.key]; if (!move) return; const next = visible[(visible.findIndex(([k]) => k === key) + move + visible.length) % visible.length][0]; go(next); $(`#tab-${next}`).focus(); } }, label, key === "saath" && c.saath?.others > 0 && h("span", { class: "count" }, String(c.saath.others)))));
  const [tone, label] = { active: ["gold", "Active"], waiting: ["amber", "Waiting"], resolved: ["green", "Resolved"] }[c.status];
  document.title = `${c.label} | JurisPath`;
  fill(app,
    !shared && h("a", { class: "small", href: c.actor === "you" ? "/cases" : "/advocate/desk" }, "Back to all cases"),
    !owner() && h("div", { class: "mb" }, note("teal", "users", c.role === "help" ? `Shared with you as ${c.actor}. You can add evidence, notes and tick steps.` : "Shared with you to view. You cannot change anything.")),
    h("div", { class: "row between mt" }, h("h1", {}, c.facts.respondent ? `${c.label}: ${c.facts.respondent}` : c.label), h("span", { class: `tag ${tone}` }, label)),
    tabBar, h("div", { id: "panel", role: "tabpanel", "aria-labelledby": `tab-${tab}` }, PANELS[tab]()));
  $(`#tab-${tab}`)?.scrollIntoView({ block: "nearest", inline: "center" });
}

// --- Overview -----------------------------------------------------------------------------------
function actionButton(a, small = false) {
  const css = `btn ${small ? "sm line" : "gold"}`;
  if (a.action?.startsWith("document:")) return owner() && h("button", { class: css, onclick: () => newDocument(a.action.split(":")[1]) }, icon("file-text"), "Create the draft");
  if (a.action === "casefile") return h("button", { class: css, onclick: (e) => busy(e.currentTarget, () => openFile(`${base}/casefile.pdf`, { download: "case-file.pdf" })) }, icon("download"), "Download case file");
  if (a.link) return h("a", { class: css, href: a.link, ...(a.link.startsWith("http") ? { target: "_blank", rel: "noopener noreferrer" } : {}) }, icon(a.link.startsWith("tel:") ? "phone" : a.link.startsWith("/") ? "arrow-right" : "external-link"), a.link.startsWith("tel:") ? `Call ${a.link.slice(4)}` : a.link.startsWith("/") ? "Open" : "Open the official site");
  return null;
}

function overview() {
  const a = c.next_action, conf = c.confidence;
  const tone = { self: "green", check: "amber", advocate: "amber", urgent: "red" }[conf.level];
  return h("div", { class: "grid side" },
    h("div", { class: "stack" },
      h("section", { class: `next${a.urgent ? " urgent" : ""}` }, h("div", { class: "kicker" }, c.status === "resolved" ? "Finished" : "Your next step"), h("h2", {}, a.title), h("p", {}, a.detail),
        h("div", { class: "row" }, actionButton(a), c.status !== "resolved" && a.tab !== "overview" && h("button", { class: "btn line", vars: { color: "#fff", "border-color": "#5b6f88" }, onclick: () => go(a.tab) }, `Go to ${TABS.find(([k]) => k === a.tab)[1].toLowerCase()}`))),
      h("section", { class: "card" }, h("div", { class: "row between" }, h("h2", {}, "Summary"), speakButton(() => `${c.summary} ${a.title}. ${a.detail}`, c.language === "hinglish" ? "hi" : c.language)), h("p", {}, c.summary),
        h("p", { class: "small muted" }, [c.facts.amount && inr(c.facts.amount), [c.facts.city, c.facts.state].filter(Boolean).join(", "), c.route_name && `Route: ${c.route_name}`].filter(Boolean).join(" · ")),
        h("details", {}, h("summary", {}, "Read your full account"), h("p", { class: "pre" }, c.story))),
      owner() && c.saath_ok && c.status !== "resolved" && saathCard(),
      owner() && askBox(),
      owner() && h("section", { class: "card" }, h("h2", {}, "Where things stand"), h("div", { class: "row" },
        c.status !== "waiting" && c.status !== "resolved" && h("button", { class: "btn line", onclick: (e) => busy(e.currentTarget, () => save("/status", { method: "PATCH", body: { status: "waiting" } }, "Marked as waiting")) }, icon("clock"), "Waiting for a reply"),
        c.status === "waiting" && h("button", { class: "btn line", onclick: (e) => busy(e.currentTarget, () => save("/status", { method: "PATCH", body: { status: "active" } })) }, "They replied"),
        c.status !== "resolved" ? h("button", { class: "btn", onclick: resolveBox }, icon("circle-check"), "Mark as resolved") : h("button", { class: "btn line", onclick: (e) => busy(e.currentTarget, () => save("/status", { method: "PATCH", body: { status: "active" } }, "Case reopened")) }, "Reopen"),
        h("button", { class: "btn red-line", onclick: removeCase }, icon("trash-2"), "Delete case")))),
    h("aside", { class: "stack" },
      h("section", { class: "card" }, h("div", { class: "row" }, ring(c.ready.percent, c.ready.percent >= 80 ? "green" : ""), h("div", { class: "grow" }, h("h3", {}, c.ready.label), h("p", { class: "small muted" }, "How ready your case is to act on. This is not a chance of winning."))),
        h("div", { class: "stack-s mt" }, c.ready.parts.map((p) => h("div", {}, h("div", { class: "row between small" }, h("button", { class: "btn quiet sm", onclick: () => go(p.tab) }, p.label), h("span", {}, `${p.value}%`)), bar(p.value, p.value >= 80 ? "green" : ""))))),
      h("section", { class: "card" }, h("h3", {}, conf.title), h("ul", { class: "small" }, conf.reasons.map((r) => h("li", {}, r))), h("span", { class: `tag ${tone}` }, { self: "Self-help is fine", check: "Check first", advocate: "Advocate suggested", urgent: "Urgent" }[conf.level]), conf.level !== "self" && owner() && h("p", { class: "mt" }, h("a", { href: `/advocates?case=${id}` }, "Get a human"))),
      c.sensitive && h("section", { class: "card sunk" }, h("h3", {}, "Does someone check your phone?"), h("p", { class: "small" }, "Keep photos and notes in the private safe space instead. It looks like a weather page and has its own PIN."), h("a", { class: "btn sm line", href: "/daily" }, "Open it")),
      owner() && h("section", { class: "card sunk" }, h("h3", {}, "Going to a hearing?"), h("p", { class: "small" }, "Practise with the facts of this case."), h("a", { class: "btn sm line", href: `/court?case=${id}` }, icon("gavel"), "Practise in court"))));
}

function saathCard() {
  const s = c.saath;
  const [title, text, label] = !s ? ["Are you the only one?", "The same person or company may have done this to others. Saath checks quietly, without showing your name.", "Look for others"]
    : !s.others ? ["Looking for others", "Nobody else has reported the same details yet. We keep checking.", "Open Saath"]
      : ["You are not alone", s.asking ? `${s.asking === 1 ? "1 person wants" : `${s.asking} people want`} to share names with you.` : s.unread ? `You have ${plural(s.unread, "new message")}.` : `${s.others === 1 ? "1 other person" : `${s.others} other people`} reported the same person or company.`, "Open Saath"];
  return h("section", { class: `card row saath-card${s?.others ? " found" : ""}` }, h("span", { class: "ico teal" }, icon("users")), h("div", { class: "grow", vars: { "min-width": "210px" } }, h("h3", {}, title), h("p", { class: "small" }, text)), h("button", { class: "btn line sm", onclick: () => go("saath") }, label));
}

function askBox() {
  const chat = h("div", { class: "chat", "aria-live": "polite" });
  const input = h("input", { name: "q", "aria-label": "Your question", placeholder: "Example: What if they ignore my notice?", maxLength: 1000, autocomplete: "off" });
  const send = h("button", { class: "btn", type: "submit" }, icon("send"), "Ask");
  return h("section", { class: "card" }, h("h2", {}, "Ask about this case"), chat, h("form", { class: "row mt", onsubmit: (e) => {
    e.preventDefault();
    const question = input.value.trim();
    if (question.length < 3) return;
    busy(send, async () => {
      const r = await api(`${base}/ask`, { body: { question } });
      input.value = "";
      add(chat, h("div", { class: "bubble me" }, question), h("div", { class: "bubble" }, r.answer, r.rights.map((x) => h("p", { class: "small" }, h("strong", {}, `${x.title}. `), x.text)), h("p", { class: "tiny muted" }, r.source === "ai" ? "Written by AI from our legal guide. Check before you rely on it." : "From our legal guide.")));
    });
  } }, h("div", { class: "grow" }, input), send));
}

function resolveBox() {
  const form = h("form", { onsubmit: (e) => { e.preventDefault(); busy($("button", form), async () => { await save("/status", { method: "PATCH", body: { status: "resolved", outcome: formValues(form).outcome } }, "Case resolved"); dlg.close(); }); } },
    h("div", { class: "field" }, h("label", { for: "outcome" }, "What was the result? (optional)"), h("input", { id: "outcome", name: "outcome", maxLength: 300, placeholder: "Example: Got ₹45,000 back after the notice" })), h("button", { class: "btn" }, "Mark as resolved"));
  const dlg = dialog("Case resolved", form);
}
async function removeCase() {
  if (!(await confirmBox("Delete this case?", "The story, evidence, drafts and dates will be gone for good. Download your case file first if you may need it.", "Delete case"))) return;
  try { await api(base, { method: "DELETE" }); location.href = "/cases"; } catch (e) { toast(e.message, true); }
}

// --- Facts --------------------------------------------------------------------------------------
function factsPanel() {
  const f = c.facts, done = c.completeness, ro = !owner();
  const from = { ai: "Found by AI", text: "Found in your story", you: "Checked by you" };
  const field = (name, label, control, hint) => h("div", { class: "field" }, h("label", { for: `f-${name}` }, label), control, h("p", { class: "hint" }, hint || from[f.sources?.[name]] || done.missing.find((m) => m.field === name)?.why || ""));
  const input = (name, attrs = {}) => h("input", { id: `f-${name}`, name, value: f[name] ?? "", disabled: ro, ...attrs });
  const events = (f.events || []).map((e) => ({ ...e }));
  const eventBox = h("div", { class: "stack-s" });
  const drawEvents = () => fill(eventBox, events.map((e, i) => h("div", { class: "row" },
    h("input", { type: "date", value: e.date, "aria-label": "Date", disabled: ro, vars: { width: "165px" }, onchange: (x) => { e.date = x.target.value; } }),
    h("div", { class: "grow", vars: { "min-width": "200px" } }, h("input", { value: e.text, "aria-label": "What happened", maxLength: 400, disabled: ro, oninput: (x) => { e.text = x.target.value; } })),
    !ro && h("button", { type: "button", class: "btn quiet icon-only", "aria-label": "Remove event", onclick: () => { events.splice(i, 1); drawEvents(); } }, icon("x")))),
    !ro && h("button", { type: "button", class: "btn line sm", onclick: () => { events.push({ date: "", text: "" }); drawEvents(); } }, icon("plus"), "Add an event"));
  drawEvents();
  const answers = { ...(f.answers || {}) };
  const questions = done.questions.map((q) => {
    let control;
    if (q.type === "choice") {
      control = h("div", { class: "choices", role: "group", "aria-label": q.text });
      const draw = () => fill(control, q.options.map((o) => h("button", { type: "button", "aria-pressed": String(answers[q.id] === o), disabled: ro, onclick: () => { answers[q.id] = answers[q.id] === o ? "" : o; draw(); } }, o)));
      draw();
    } else control = h("input", { id: `q-${q.id}`, type: q.type === "date" ? "date" : "text", value: answers[q.id] || "", maxLength: 500, "aria-label": q.text, disabled: ro, onchange: (e) => { answers[q.id] = e.target.value; } });
    return h("div", { class: "field" }, h("span", { class: "label" }, q.text), control, h("p", { class: "hint" }, q.why));
  });
  const button = h("button", { class: "btn gold big" }, "Save and update my plan");
  const form = h("form", { class: "grid side", onsubmit: (e) => {
    e.preventDefault();
    const v = formValues(form);
    busy(button, () => save("/facts", { method: "PATCH", body: { ...v, amount: v.amount === "" ? null : Number(v.amount), events: events.filter((x) => x.text.trim()), answers } }, "Saved. Your rights, routes and dates are up to date."));
  } },
    h("div", { class: "stack" },
      h("section", { class: "card" }, h("h2", {}, "Check what we understood"), h("p", { class: "muted" }, "Correct anything that is wrong. Everything else is built on these facts."),
        field("category", "Type of problem", h("select", { id: "f-category", name: "category", disabled: ro }, options(info.categories.map((x) => [x.key, x.label]), c.category)), "Changing this resets your route."),
        field("summary", "Short summary", h("textarea", { id: "f-summary", name: "summary", rows: 3, maxLength: 1000, disabled: ro, value: f.summary || "" })),
        h("div", { class: "grid two" }, field("claimant", "Your full name", input("claimant", { maxLength: 120, autocomplete: "name" })), field("respondent", "Who the problem is with", input("respondent", { maxLength: 160 })),
          field("amount", "Amount involved (₹)", input("amount", { type: "number", min: 0, step: "any", inputMode: "decimal" })), field("incident_date", "When the problem happened", input("incident_date", { type: "date", max: new Date().toISOString().slice(0, 10) })),
          field("state", "State", h("select", { id: "f-state", name: "state", disabled: ro }, options([["", "Choose"], ...info.states.map((s) => [s, s])], f.state || ""))), field("city", "City or town", input("city", { maxLength: 80 })))),
      h("section", { class: "card" }, h("h2", {}, "What happened, in order"), eventBox)),
    h("aside", { class: "stack" }, h("section", { class: "card" }, h("h2", {}, "A few questions"), h("p", { class: "small muted" }, "Your answers change which rights and routes fit."), questions),
      !ro && h("div", { class: "card sunk" }, h("p", { class: "small" }, `${done.percent}% complete`), bar(done.percent, done.percent >= 80 ? "green" : ""), h("div", { class: "mt" }, button))));
  return form;
}

// --- Rights -------------------------------------------------------------------------------------
function rightsPanel() {
  const names = { applies: ["green", "circle-check", "Applies to you"], depends: ["gold", "circle-help", "Depends on more facts"], limit: ["red", "triangle-alert", "Watch out"] };
  const items = c.rights.map((r) => { const [tone, ico, label] = names[r.status]; return h("article", { class: `card right-item ${r.status}` }, h("div", { class: "row between" }, h("h3", { class: "tr grow" }, r.title), h("span", { class: `tag ${tone}` }, icon(ico), label)), h("p", { class: "law" }, r.law), h("p", { class: "tr" }, r.text)); });
  const spot = h("div");
  translator(() => [...document.querySelectorAll("#panel .tr")]).then((t) => t && spot.append(t));
  return h("div", { class: "stack" }, h("div", { class: "row between" }, h("div", {}, h("h2", {}, "Your rights"), h("p", { class: "muted" }, "Based on the facts you confirmed. Answer more questions in the Facts tab to turn yellow into green.")), spot), items,
    note("", "info", "General information, last reviewed December 2026. State rules can differ. An advocate can confirm how the law applies to you."));
}

// --- Route --------------------------------------------------------------------------------------
const dots = (label, n) => h("div", {}, h("span", {}, label), h("div", { class: "dots", role: "img", "aria-label": `${n} out of 5` }, [1, 2, 3, 4, 5].map((i) => h("i", { class: i <= n ? "on" : "" }))));

function stepList() {
  const now = c.steps.find((s) => !s.done);
  return h("ol", { class: "steps" }, c.steps.map((s) => h("li", { class: s.done ? "done" : s === now ? "now" : "" },
    h("button", { class: "tick", disabled: !canHelp(), "aria-label": `${s.done ? "Mark as not done" : "Mark as done"}: ${s.title}`, "aria-pressed": String(s.done), onclick: (e) => busy(e.currentTarget, () => save(`/steps/${s.id}`, { method: "PATCH", body: { done: !s.done } }, s.done ? "" : "Step done")) }, icon("check")),
    h("div", { class: "grow" }, h("h3", {}, s.title), (!s.done || s === now) && h("p", { class: "muted" }, s.detail), h("div", { class: "row" }, s.duration && h("span", { class: "tag" }, icon("clock"), s.duration), s.done && h("span", { class: "small muted" }, `Done ${day(s.done_at)}`), !s.done && actionButton(s, true))))));
}

function routePanel() {
  const routes = c.routes.map((r) => h("article", { class: `card route${r.recommended ? " best" : ""}` },
    h("div", { class: "row between" }, h("h3", { class: "grow" }, r.name), r.id === c.route_id ? h("span", { class: "tag green" }, icon("check"), "Your route") : r.recommended && h("span", { class: "tag gold" }, "Suggested")),
    h("p", {}, r.about), r.reason && h("p", { class: "small strong" }, r.reason),
    h("div", { class: "meters" }, dots("Low cost", r.scores.cost), dots("Speed", r.scores.speed), dots("Easy to do", r.scores.ease), dots("Power", r.scores.power)),
    h("p", { class: "small muted" }, `Cost: ${r.cost_note}. Time: ${r.time_note}.`),
    h("details", {}, h("summary", {}, `See the ${r.steps.length} steps`), h("ol", { class: "small" }, r.steps.map((s) => h("li", {}, h("strong", {}, s.title), s.duration ? ` (${s.duration})` : "")))),
    owner() && r.id !== c.route_id && h("button", { class: `btn ${r.recommended && !c.route_id ? "gold" : "line"} mt`, onclick: (e) => busy(e.currentTarget, async () => {
      if (c.route_id && c.steps_done && !(await confirmBox("Change route?", "You will get a new list of steps. Steps shared by both routes stay ticked.", "Change route", false))) return;
      await save("/route", { body: { route_id: r.id } }, "Route chosen. Start with the first step.");
      scrollTo({ top: 0 });
    }) }, c.route_id ? "Switch to this route" : "Choose this route")));
  return h("div", { class: "stack" },
    c.route_id && h("section", { class: "card" }, h("div", { class: "row between mb" }, h("h2", {}, c.route_name), h("span", { class: "tag" }, `${c.steps_done} of ${c.steps_total} done`)), stepList()),
    h("div", { class: "row between" }, h("h2", {}, c.route_id ? "Other options" : "Choose your route"), h("div", {}, segment([["balanced", "Balanced"], ["cheapest", "Cheapest"], ["fastest", "Fastest"], ["easiest", "Easiest"], ["strongest", "Strongest"]], preference, async (v) => { preference = v; c = await api(`${base}?preference=${v}`); render(); }, "What matters most to you"))),
    h("div", { class: "grid two" }, routes), h("p", { class: "small" }, link(`/roi?category=${c.category}&amount=${c.facts.amount || ""}&state=${encodeURIComponent(c.facts.state || "")}`, "Work out the cost and likely recovery of each route")));
}

// --- Evidence -----------------------------------------------------------------------------------
function evidencePanel() {
  const check = c.claimcheck, tone = { strong: ["green", "Backed up"], partial: ["amber", "Partly"], missing: ["red", "No proof yet"] };
  const kindOptions = Object.entries(info.evidence_kinds);
  const where = h("input", { type: "checkbox" }), aiBox = h("input", { type: "checkbox" }), noteInput = h("input", { id: "ev-note", maxLength: 500, placeholder: "Example: Deposit paid on 1 May" });
  const status = h("div", { role: "status" });
  const upload = async (files) => {
    const coords = where.checked ? await position() : null;
    if (where.checked && !coords) toast("Location was not available, so it was not attached.", true);
    let added = 0;
    for (const file of files) {
      fill(status, note("", "upload", `Adding ${file.name}. Reading the text can take a few seconds.`));
      try {
        const form = new FormData();
        form.append("file", file); form.append("note", noteInput.value); form.append("device_sha256", await hashFile(file)); form.append("allow_ai", aiBox.checked);
        if (coords) { form.append("latitude", coords.latitude); form.append("longitude", coords.longitude); }
        c = (await api(`${base}/evidence`, { form })).case; added += 1;
      } catch (e) { toast(`${file.name}: ${e.message}`, true); }
    }
    fill(status);
    if (added) { render(); toast(`${plural(added, "file")} added`); }
  };
  const thumb = (e) => {
    const box = h("div", { class: "thumb" }, icon(e.mime.startsWith("image/") ? "image" : e.mime.startsWith("audio/") ? "volume-2" : e.mime.startsWith("video/") ? "play" : "file-text"));
    if (e.mime.startsWith("image/") && e.size < 6e6) api(`${base}/evidence/${e.id}/file`, { raw: true }).then((r) => r.blob()).then((b) => box.replaceWith(h("img", { class: "thumb", alt: "", src: URL.createObjectURL(b) }))).catch(() => {});
    return box;
  };
  return h("div", { class: "grid side" },
    h("div", { class: "stack" },
      check.conflicts.map((x) => note("red", "triangle-alert", x)),
      canHelp() && h("section", { class: "card" }, h("h2", {}, "Add evidence"),
        h("div", { class: "field" }, h("label", { for: "ev-note" }, "What does it show? (optional)"), noteInput),
        fileDrop({ accept: ".pdf,.png,.jpg,.jpeg,.webp,.txt,.docx,.mp4,.mov,.webm,.mp3,.m4a,.wav,.ogg,.opus", multiple: true, text: "Choose files, take a photo, or drop them here", hint: "Photos, PDFs, chats, recordings. Up to 15 MB each.", onfiles: upload }),
        h("div", { class: "stack-s mt" }, h("label", { class: "check" }, where, "Attach my current location"), user.features.ai && h("label", { class: "check" }, aiBox, "Let AI read this picture if the text is not clear (the picture leaves our server)")), status),
      h("section", { class: "card" }, h("div", { class: "row between mb" }, h("h2", {}, `Your evidence (${c.evidence.length})`), c.evidence.length > 0 && h("button", { class: "btn line sm", onclick: (e) => busy(e.currentTarget, () => openFile(`${base}/casefile.pdf`, { download: "case-file.pdf" })) }, icon("download"), "Case file PDF")),
        c.evidence.length ? h("ul", { class: "list" }, c.evidence.map((e) => h("li", { class: "row", vars: { "align-items": "flex-start" } }, thumb(e),
          h("div", { class: "grow", vars: { "min-width": "190px" } }, h("div", { class: "strong" }, e.filename), h("p", { class: "small muted" }, [e.kind_label, size(e.size), stamp(e.created_at), e.added_by !== "you" && `by ${e.added_by}`].filter(Boolean).join(" · ")), e.note && h("p", { class: "small" }, e.note),
            e.findings.amounts?.length > 0 && h("p", { class: "small" }, `Amounts seen: ${e.findings.amounts.slice(0, 4).map(inr).join(", ")}`),
            e.matches_device === false && note("red", "triangle-alert", "This file changed on the way to us. Delete it and add it again."),
            h("details", {}, h("summary", { class: "small" }, "Fingerprint and text"), h("p", { class: "mono" }, `SHA-256 ${e.sha256}`), e.excerpt ? h("p", { class: "small muted" }, e.excerpt) : h("p", { class: "small muted" }, "No text could be read from this file."))),
          h("div", { class: "row" }, h("button", { class: "btn line sm", onclick: () => openFile(`${base}/evidence/${e.id}/file`, /^(image|audio|video)\/|pdf$/.test(e.mime) ? {} : { download: e.filename }) }, icon("eye"), "Open"),
            h("button", { class: "btn quiet sm icon-only", title: "Provenance certificate", "aria-label": `Provenance PDF for ${e.filename}`, onclick: () => openFile(`${base}/evidence/${e.id}/manifest.pdf`, { download: `provenance-${e.sha256.slice(0, 8)}.pdf` }) }, icon("fingerprint")),
            owner() && h("button", { class: "btn quiet sm icon-only", "aria-label": `Edit ${e.filename}`, onclick: () => editEvidence(e, kindOptions) }, icon("pencil")),
            owner() && h("button", { class: "btn quiet sm icon-only", "aria-label": `Delete ${e.filename}`, onclick: async () => { if (await confirmBox("Delete this file?", `${e.filename} will be removed from this case for good.`)) save(`/evidence/${e.id}`, { method: "DELETE" }, "File deleted").catch((x) => toast(x.message, true)); } }, icon("trash-2"))))))
          : empty("folder", "Nothing here yet", "Start with the item at the top of the list on this page."))),
    h("aside", { class: "stack" },
      check.missing.length > 0 && h("section", { class: "card sunk" }, h("h3", {}, "Most useful to add next"), h("ol", { class: "small" }, check.missing.slice(0, 4).map((m) => h("li", {}, h("strong", {}, m.label), ` (${m.for.charAt(0).toLowerCase()}${m.for.slice(1)})`)))),
      h("section", { class: "card" }, h("h2", {}, "ClaimCheck"), h("p", { class: "small muted" }, "What you must prove, and what backs it up."), h("ul", { class: "list" }, check.points.map((p) => h("li", {}, h("div", { class: "row between" }, h("strong", { class: "grow" }, p.text), h("span", { class: `tag ${tone[p.level][0]}` }, tone[p.level][1])), h("ul", { class: "small muted" }, p.proofs.map((x) => h("li", {}, x.label, x.files.length ? ` (${x.files.join(", ")})` : "")))))))));
}

function editEvidence(e, kinds) {
  const form = h("form", { onsubmit: (x) => { x.preventDefault(); busy($("button", form), async () => { await save(`/evidence/${e.id}`, { method: "PATCH", body: formValues(form) }, "Saved"); dlg.close(); }); } },
    h("div", { class: "field" }, h("label", { for: "ek" }, "What kind of proof is it?"), h("select", { id: "ek", name: "kind" }, options(kinds, e.kind)), h("p", { class: "hint" }, "ClaimCheck uses this to match your evidence.")),
    h("div", { class: "field" }, h("label", { for: "en" }, "Note"), h("textarea", { id: "en", name: "note", maxLength: 500, rows: 3, value: e.note })), h("button", { class: "btn" }, "Save"));
  const dlg = dialog(e.filename, form);
}

// --- Dates and history --------------------------------------------------------------------------
function timelinePanel() {
  const refresh = async (message) => { c = await api(base); render(); toast(message); };
  const row = (d) => { const [, mm, dd] = d.due_on.split("-"); return h("li", { class: "row", vars: { "align-items": "flex-start" } }, h("div", { class: `day${!d.done && d.days_left <= 7 ? " soon" : ""}` }, h("b", {}, Number(dd)), new Date(2000, mm - 1).toLocaleString("en-IN", { month: "short" }), h("br"), d.due_on.slice(0, 4)),
    h("div", { class: "grow", vars: { "min-width": "180px" } }, h("strong", {}, d.title), " ", d.done ? h("span", { class: "tag green" }, "Done") : h("span", { class: `tag ${d.days_left < 0 ? "red" : d.days_left <= 7 ? "amber" : ""}` }, daysLeft(d.days_left)), h("p", { class: "small muted" }, d.basis), d.calculated && h("p", { class: "tiny muted" }, "Worked out from your facts. Confirm before you rely on it.")),
    owner() && h("div", { class: "row" }, h("button", { class: "btn line sm", onclick: (e) => busy(e.currentTarget, async () => { await api(`/api/dates/${d.id}`, { method: "PATCH", body: { done: !d.done } }); await refresh(d.done ? "Reopened" : "Marked as done"); }) }, d.done ? "Undo" : "Done"),
      !d.calculated && h("button", { class: "btn quiet sm icon-only", "aria-label": `Delete ${d.title}`, onclick: (e) => busy(e.currentTarget, async () => { await api(`/api/dates/${d.id}`, { method: "DELETE" }); await refresh("Date deleted"); }) }, icon("trash-2")))); };
  const dateForm = h("form", { class: "mt", onsubmit: (e) => { e.preventDefault(); busy($("button", dateForm), () => save("/deadlines", { body: formValues(dateForm) }, "Date added")); } }, h("div", { class: "grid two" }, h("div", { class: "field" }, h("label", { for: "dt" }, "What is due?"), h("input", { id: "dt", name: "title", required: true, minLength: 2, maxLength: 160, placeholder: "Example: Hearing at the Commission" })), h("div", { class: "field" }, h("label", { for: "dd" }, "Date"), h("input", { id: "dd", name: "due_on", type: "date", required: true }))), h("button", { class: "btn line" }, icon("plus"), "Add date"));
  const noteForm = h("form", { class: "mb", onsubmit: (e) => { e.preventDefault(); busy($("button", noteForm), () => save("/notes", { body: formValues(noteForm) }, "Note added")); } }, h("div", { class: "field" }, h("label", { for: "nt" }, "Add a note"), h("textarea", { id: "nt", name: "text", required: true, maxLength: 2000, rows: 2, placeholder: "Example: Spoke to him at 4 pm. He promised to pay on Friday." })), h("button", { class: "btn line" }, "Save note"));
  return h("div", { class: "grid side" },
    h("section", { class: "card" }, h("div", { class: "row between mb" }, h("h2", {}, "Dates to watch"), c.deadlines.some((d) => !d.done) && h("button", { class: "btn line sm", onclick: () => openFile(`${base}/calendar.ics`, { download: "jurispath-dates.ics" }) }, icon("calendar-plus"), "Add to my calendar")),
      c.deadlines.length ? h("ul", { class: "list" }, c.deadlines.map(row)) : empty("calendar", "No dates yet", "Add when the problem happened in Facts, and we will work out your time limits."), owner() && dateForm,
      owner() && !user.signed_in && h("p", { class: "small muted mt" }, h("a", { href: "/login#new" }, "Create an account"), " to get reminders by email.")),
    h("section", { class: "card" }, h("h2", {}, "History"), canHelp() && noteForm, h("ul", { class: "timeline" }, c.events.map((e) => h("li", {}, h("div", { class: e.kind === "note" ? "pre" : "" }, e.text), h("div", { class: "tiny muted" }, stamp(e.created_at)))))));
}

// --- Documents ----------------------------------------------------------------------------------
function documentsPanel() {
  return h("div", { class: "stack" },
    owner() && h("section", {}, h("h2", {}, "Create a draft"), h("p", { class: "muted" }, "Filled in from your facts. You read, correct and sign it."),
      h("div", { class: "grid three" }, c.document_types.map((t) => h("article", { class: "card" }, h("h3", {}, t.title), h("p", { class: "small muted" }, t.about), h("button", { class: "btn line sm", onclick: () => newDocument(t.kind) }, icon("plus"), "Create"))),
        h("article", { class: "card" }, h("h3", {}, "Case file"), h("p", { class: "small muted" }, "Your account, timeline, evidence index and copies in one PDF."), h("button", { class: "btn line sm", onclick: (e) => busy(e.currentTarget, () => openFile(`${base}/casefile.pdf`, { download: "case-file.pdf" })) }, icon("download"), "Download")))),
    h("section", { class: "card" }, h("h2", {}, "Your drafts"), c.documents.length ? h("ul", { class: "list" }, c.documents.map((d) => h("li", { class: "row" }, h("div", { class: "grow", vars: { "min-width": "200px" } }, h("strong", {}, d.title), h("p", { class: "small muted" }, `Updated ${stamp(d.updated_at)}`), d.gaps.length > 0 && h("span", { class: "tag amber" }, `${plural(d.gaps.length, "blank")} to fill`)),
      h("button", { class: "btn sm", onclick: () => editDocument(d) }, icon(owner() ? "pencil" : "eye"), owner() ? "Open and edit" : "Read"), h("button", { class: "btn line sm", onclick: (e) => busy(e.currentTarget, () => pdfFor(d)) }, icon("download"), "PDF"),
      owner() && h("button", { class: "btn quiet sm icon-only", "aria-label": `Delete ${d.title}`, onclick: async () => { if (await confirmBox("Delete this draft?", "You can create a new one at any time.")) save(`/documents/${d.id}`, { method: "DELETE" }, "Draft deleted").catch((x) => toast(x.message, true)); } }, icon("trash-2"))))) : empty("file-text", "No drafts yet", "Most cases start with a demand notice.")));
}
const pdfFor = async (d) => {
  if (d.gaps.length && !(await confirmBox("This draft still has blanks", `Fill these in before you send it: ${d.gaps.slice(0, 5).map((g) => g.replace(/^\[|\]$/g, "")).join("; ")}${d.gaps.length > 5 ? "; and more" : ""}.`, "Download anyway", false))) return;
  await openFile(`${base}/documents/${d.id}/pdf`, { download: `${d.title.toLowerCase().replace(/\W+/g, "-")}.pdf` });
};

function newDocument(kind) {
  const type = c.document_types.find((t) => t.kind === kind);
  if (!type) { toast("That draft does not fit this type of case.", true); return; }
  const s = c.facts.sender || {}, them = kind !== "evidence_certificate";
  const f = (name, label, attrs = {}, hint = "") => h("div", { class: "field" }, h("label", { for: `d-${name}` }, label), h(attrs.rows ? "textarea" : "input", { id: `d-${name}`, name, ...attrs }), hint && h("p", { class: "hint" }, hint));
  const button = h("button", { class: "btn gold" }, "Create draft");
  const form = h("form", { onsubmit: (e) => { e.preventDefault(); busy(button, async () => { const r = await api(`${base}/documents`, { body: { kind, ...formValues(form) } }); c = r.case; dlg.close(); go("documents"); editDocument(r.added); }); } },
    h("p", { class: "muted" }, type.about, " Anything you leave empty is marked in the draft."),
    h("div", { class: "grid two" }, f("sender_name", "Your full name", { value: s.sender_name || c.facts.claimant || "", maxLength: 120, autocomplete: "name" }), f("sender_contact", "Your phone and email", { value: s.sender_contact || "", maxLength: 200 })),
    f("sender_address", "Your address", { rows: 2, value: s.sender_address || "", maxLength: 400, autocomplete: "street-address" }),
    them && [f("recipient_name", kind === "bank_letter" ? "Bank or payment app" : type.to_role, { value: ["bank_letter", "rti_application"].includes(kind) ? "" : c.facts.respondent || "", maxLength: 160 }), f("recipient_address", kind === "police_complaint" ? "What you know about them" : "Their address", { rows: 2, maxLength: 400 })],
    kind === "legal_notice" && c.category !== "cheque_bounce" && f("days", "Days to reply", { type: "number", min: 7, max: 60, value: 15 }, "15 days is usual."), button);
  const dlg = dialog(type.title, form);
}

function editDocument(d) {
  const area = h("textarea", { class: "paper", value: d.body, maxLength: 60000, "aria-label": d.title, readOnly: !owner(), spellcheck: true });
  const gapBox = h("div", { class: "mb" });
  let saved = d.body;
  const showGaps = (gaps) => fill(gapBox, gaps.length ? note("amber", "pencil", h("strong", {}, `${plural(gaps.length, "blank")} to fill: `), gaps.slice(0, 6).map((g, i) => [i ? ", " : "", h("a", { href: "#", onclick: (e) => { e.preventDefault(); const at = area.value.indexOf(g); if (at < 0) return; area.focus(); area.setSelectionRange(at, at + g.length); area.scrollTop = area.scrollHeight * (at / area.value.length) - 120; } }, g.replace(/^\[(Fill in: )?|\]$/g, ""))])) : note("green", "circle-check", "No blanks left. Read it once more, then sign and send."));
  showGaps(d.gaps);
  const store = async () => { if (area.value !== saved) { const r = await api(`${base}/documents/${d.id}`, { method: "PATCH", body: { body: area.value } }); saved = area.value; Object.assign(d, r); c.documents = c.documents.map((x) => (x.id === r.id ? r : x)); showGaps(r.gaps); } };
  const buttons = h("div", { class: "row mt" }, owner() && h("button", { class: "btn", onclick: (e) => busy(e.currentTarget, async () => { await store(); toast("Saved"); }) }, "Save"),
    h("button", { class: "btn line", onclick: (e) => busy(e.currentTarget, async () => { if (owner()) await store(); await pdfFor(d); }) }, icon("download"), "PDF"), h("button", { class: "btn line", onclick: () => copyText(area.value) }, icon("copy"), "Copy text"));
  dialog(d.title, [gapBox, area, buttons, h("p", { class: "small muted mt" }, "This is a draft from your own facts, not legal advice. Have an advocate read it if the stakes are high.")], { large: true, onclose: async () => { if (owner()) await store().catch((e) => toast(e.message, true)); if (tab === "documents") render(); } });
}

// --- Share --------------------------------------------------------------------------------------
function sharePanel() {
  const list = h("div", {}, loading());
  const draw = async () => { const { shares } = await api(`${base}/shares`); fill(list, shares.length ? h("ul", { class: "list" }, shares.map((s) => h("li", { class: "row between" }, h("div", {}, h("strong", {}, s.label), h("p", { class: "small muted" }, `${s.role === "help" ? "Can view and add evidence" : "Can view"} until ${day(s.expires_at)}. ${s.last_used_at ? `Last opened ${stamp(s.last_used_at)}` : "Not opened yet"}`)), h("button", { class: "btn red-line sm", onclick: (e) => busy(e.currentTarget, async () => { await api(`${base}/shares/${s.id}`, { method: "DELETE" }); await draw(); toast("Access ended"); }) }, "End access")))) : h("p", { class: "muted" }, "Nobody else can see this case.")); };
  draw().catch((e) => fill(list, note("red", "circle-alert", e.message)));
  const button = h("button", { class: "btn" }, icon("link"), "Create link");
  const form = h("form", { onsubmit: (e) => { e.preventDefault(); busy(button, async () => {
    const v = formValues(form);
    const { path } = await api(`${base}/shares`, { body: { ...v, days: Number(v.days) } });
    const url = location.origin + path;
    form.reset(); await draw();
    dialog("Send this link", [h("p", {}, `Only ${v.label} should have it. Anyone with the link can open the case. We cannot show it again.`), h("p", { class: "mono card sunk" }, url), h("div", { class: "row mt" }, h("button", { class: "btn", onclick: () => copyText(url, "Link copied") }, icon("copy"), "Copy link"), link(`https://wa.me/?text=${encodeURIComponent(`Please look at my case: ${url}`)}`, "Send on WhatsApp"))]);
  }); } },
    h("div", { class: "field" }, h("label", { for: "sl" }, "Who is it for?"), h("input", { id: "sl", name: "label", required: true, maxLength: 80, placeholder: "Example: My sister Riya" })),
    h("div", { class: "grid two" }, h("div", { class: "field" }, h("label", { for: "sr" }, "They can"), h("select", { id: "sr", name: "role" }, options([["view", "Only view"], ["help", "View, add evidence and notes"]]))), h("div", { class: "field" }, h("label", { for: "sd" }, "For"), h("select", { id: "sd", name: "days" }, options([["1", "1 day"], ["7", "7 days"], ["30", "30 days"], ["90", "90 days"]], "7")))), button);
  return h("div", { class: "grid side" }, h("section", { class: "card" }, h("h2", {}, "Share with someone you trust"), h("p", { class: "muted" }, "A family member, friend, NGO worker or your advocate. They do not need an account, and can never delete your case or see your other cases."), form), h("section", { class: "card" }, h("h2", {}, "Who has access"), list));
}

const saathTab = () => saathPanel({ id, c, user, onjoined: (counts) => { c.saath = counts; }, ondraft: (r) => { c = r.case; go("documents"); editDocument(r.added); }, onchange: async () => { c = await api(base); render(); } });

const PANELS = { overview, facts: factsPanel, rights: rightsPanel, route: routePanel, evidence: evidencePanel, timeline: timelinePanel, documents: documentsPanel, saath: saathTab, share: sharePanel };

async function start() {
  if (location.pathname === "/shared" && !shared) { fill(app, note("amber", "link", "This link is not complete. Ask the person to send it again.")); return; }
  try {
    [c, info, user] = await Promise.all([api(base), meta(), me()]);
    const wanted = location.hash.slice(1);
    if (!shared && TABS.some(([k]) => k === wanted)) tab = wanted;
    render();
  } catch (e) {
    fill(app, h("div", { class: "card" }, empty("folder", e.status === 404 ? "We could not open this case" : "Something went wrong", e.status === 404 && shared ? "The link may have ended. Ask the person to share it again." : e.message, h("a", { class: "btn", href: "/cases" }, "Go to my cases"))));
  }
}
start();
