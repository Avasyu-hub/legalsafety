import { $, api, busy, day, dialog, empty, fill, h, icon, me, meta, note, options, toast } from "./lib.js";

const app = $("#app");
const STATE = { pending: ["amber", "clock", "We are checking your enrolment. You will be listed once it is confirmed."], verified: ["green", "badge-check", "You are listed. Changing your details sends them for checking again."], rejected: ["red", "circle-alert", "We could not confirm your enrolment."] };

async function start() {
  const user = await me();
  if (!user.signed_in) { fill(app, h("div", { class: "card" }, empty("user", "Sign in first", "You need an account to register as an advocate.", h("a", { class: "btn", href: "/login?next=/advocate/desk#new" }, "Create an account or sign in")))); return; }
  const [info, desk] = await Promise.all([meta(), api("/api/advocates/me")]);
  const p = desk.profile;
  const button = h("button", { class: "btn gold" }, p ? "Update and send for checking" : "Send for checking");
  const f = (name, label, attrs = {}) => h("div", { class: "field" }, h("label", { for: name }, label), h("input", { id: name, name, required: true, value: p?.[name] || "", ...attrs }));
  const form = h("form", { onsubmit: (e) => { e.preventDefault(); const d = new FormData(form); busy(button, async () => { await api("/api/advocates/apply", { body: { ...Object.fromEntries(d), areas: d.getAll("areas"), declaration: d.has("declaration") } }); toast("Sent for checking"); await start(); }); } },
    h("div", { class: "grid two" }, f("full_name", "Name as on your enrolment", { maxLength: 120 }), f("enrolment_no", "Enrolment number", { maxLength: 60, placeholder: "D/1234/2015" }), f("bar_council", "State Bar Council", { maxLength: 80, placeholder: "Bar Council of Delhi" }), h("div", { class: "field" }, h("label", { for: "state" }, "State where you practise"), h("select", { id: "state", name: "state", required: true }, options([["", "Choose"], ...info.states.map((s) => [s, s])], p?.state || ""))), f("city", "City", { maxLength: 80 }), f("languages", "Languages", { maxLength: 200, required: false })),
    h("fieldset", { class: "field", vars: { border: "0", padding: "0" } }, h("legend", { class: "label" }, "Areas of practice"), h("div", { class: "grid two" }, info.categories.map((c) => h("label", { class: "check" }, h("input", { type: "checkbox", name: "areas", value: c.key, checked: p?.area_keys.includes(c.key) }), c.label)))),
    h("label", { class: "check mb" }, h("input", { type: "checkbox", name: "declaration", required: true }), "I am enrolled, currently allowed to practise, and responsible for following Bar Council of India rules."), button);
  const act = (r, status, label, css) => h("button", { class: `btn sm ${css}`, onclick: () => {
    const go = h("button", { class: "btn" }, label);
    const box = h("form", { onsubmit: (e) => { e.preventDefault(); busy(go, async () => { await api(`/api/advocates/requests/${r.id}`, { method: "PATCH", body: { status, reply: new FormData(box).get("reply") } }); dlg.close(); await start(); }); } }, h("div", { class: "field" }, h("label", { for: "rp" }, "Message to the person (optional)"), h("textarea", { id: "rp", name: "reply", maxLength: 1000, rows: 3 })), go);
    const dlg = dialog(`${label} this request`, box);
  } }, label);
  const inbox = h("section", { class: "card" }, h("h2", {}, "Requests"), desk.requests.length ? h("ul", { class: "list" }, desk.requests.map((r) => h("li", {}, h("div", { class: "row between" }, h("span", { class: "tag" }, { pending: "New", accepted: "Accepted", declined: "Declined", closed: "Ended" }[r.status]), h("span", { class: "small muted" }, day(r.created_at))), h("p", { class: "mt pre" }, r.message), h("p", { class: "small" }, h("strong", {}, "Contact: "), r.contact), h("div", { class: "row" }, r.status === "pending" && [act(r, "accepted", "Accept", ""), act(r, "declined", "Decline", "line")], r.status === "accepted" && [r.case_id && h("a", { class: "btn sm", href: `/case/${r.case_id}` }, icon("folder-open"), "Open case file"), act(r, "closed", "End", "line")])))) : empty("mail", "No requests yet", "New requests will show up here."));
  fill(app, h("div", { class: "stack" }, p && note(...STATE[p.status], p.review_note ? ` Note: ${p.review_note}` : ""), p?.status === "verified" && inbox, h("section", { class: "card" }, h("h2", {}, p ? "Your details" : "Register"), form), note("", "info", "We show only your name, enrolment, place, areas and languages. No ratings, fees, reviews or paid placement, in line with Rule 36 of the Bar Council of India Rules.")));
}
start().catch((e) => fill(app, note("amber", "info", e.message)));
