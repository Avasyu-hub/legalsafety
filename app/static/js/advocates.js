import { $, api, busy, day, dialog, empty, fill, h, icon, me, meta, note, options, toast } from "./lib.js";

const app = $("#app"), list = h("div"), mine = h("div");
const caseId = new URLSearchParams(location.search).get("case");
let cases = [];

function ask(a) {
  const button = h("button", { class: "btn gold" }, icon("send"), "Send request");
  const form = h("form", { onsubmit: (e) => { e.preventDefault(); const v = Object.fromEntries(new FormData(form)); busy(button, async () => { await api(`/api/advocates/${a.id}/requests`, { body: { ...v, case_id: v.case_id || null } }); dlg.close(); toast("Request sent. You will see the answer on this page."); await drawMine(); }); } },
    h("div", { class: "field" }, h("label", { for: "am" }, "What do you need help with?"), h("textarea", { id: "am", name: "message", required: true, minLength: 10, maxLength: 2000, rows: 4 })),
    h("div", { class: "field" }, h("label", { for: "ac" }, "How can they reach you?"), h("input", { id: "ac", name: "contact", required: true, minLength: 5, maxLength: 200, placeholder: "Phone or email" }), h("p", { class: "hint" }, "Shown only if they accept.")),
    cases.length > 0 && h("div", { class: "field" }, h("label", { for: "as" }, "Attach a case (optional)"), h("select", { id: "as", name: "case_id" }, options([["", "No case"], ...cases.map((c) => [c.id, `${c.label}: ${c.summary.slice(0, 50)}`])], caseId || "")), h("p", { class: "hint" }, "If they accept, they can view this case and its evidence until you end it.")), button);
  const dlg = dialog(`Ask ${a.full_name}`, form);
}

async function drawMine() {
  const { requests } = await api("/api/advocates/requests");
  const tone = { pending: ["amber", "Waiting"], accepted: ["green", "Accepted"], declined: ["red", "Declined"], closed: ["", "Ended"] };
  fill(mine, requests.length > 0 && h("section", { class: "card mb" }, h("h2", {}, "Your requests"), h("ul", { class: "list" }, requests.map((r) => h("li", { class: "row between" }, h("div", { class: "grow" }, h("strong", {}, r.advocate), " ", h("span", { class: `tag ${tone[r.status][0]}` }, tone[r.status][1]), h("p", { class: "small muted" }, `Sent ${day(r.created_at)}${r.case_label ? ` · ${r.case_label}` : ""}`), r.reply && h("p", {}, r.reply)),
    ["pending", "accepted"].includes(r.status) && h("button", { class: "btn line sm", onclick: (e) => busy(e.currentTarget, async () => { await api(`/api/advocates/requests/${r.id}`, { method: "PATCH", body: { status: "closed" } }); await drawMine(); toast("Ended. They can no longer see your case."); }) }, r.status === "pending" ? "Cancel" : "End access"))))));
}

async function search(form) {
  const v = new URLSearchParams(new FormData(form));
  const { advocates } = await api(`/api/advocates?${v}`);
  fill(list, advocates.length ? h("div", { class: "grid two" }, advocates.map((a) => h("article", { class: "card" }, h("h3", {}, a.full_name), h("p", { class: "small" }, `${a.city}, ${a.state}`), h("p", { class: "small muted" }, `Enrolment ${a.enrolment_no}, ${a.bar_council}`), a.areas.length > 0 && h("p", { class: "small" }, `Areas: ${a.areas.join(", ")}`), a.languages && h("p", { class: "small" }, `Languages: ${a.languages}`), h("button", { class: "btn line", onclick: () => ask(a) }, "Send a request"))))
    : h("div", { class: "card" }, empty("scale", "No advocates listed here yet", "We list only people whose enrolment we have checked. Free legal aid works everywhere in India.", h("a", { class: "btn gold", href: "tel:15100" }, icon("phone"), "Call 15100"))));
}

async function start() {
  const [info, user] = await Promise.all([meta(), me()]);
  cases = (await api("/api/cases")).cases;
  const aid = h("section", { class: "card navy mb" }, h("h2", {}, "Free legal aid comes first"), h("p", {}, "You can get a government-paid advocate if you are a woman, a child, SC or ST, a worker, a person with disability, in custody, a victim of disaster or trafficking, or have a low income."), h("div", { class: "row" }, h("a", { class: "btn gold", href: "tel:15100" }, icon("phone"), "Call 15100"), h("a", { href: "https://nalsa.gov.in", target: "_blank", rel: "noopener noreferrer" }, "Apply on nalsa.gov.in")));
  if (!user.features.advocates) { fill(app, aid); return; }
  const current = cases.find((c) => c.id === caseId);
  const form = h("form", { class: "card mb", onsubmit: (e) => { e.preventDefault(); busy($("button", form), () => search(form)); } }, h("div", { class: "grid two" }, h("div", { class: "field" }, h("label", { for: "fs" }, "State"), h("select", { id: "fs", name: "state" }, options([["", "All states"], ...info.states.map((s) => [s, s])]))), h("div", { class: "field" }, h("label", { for: "fa" }, "Type of problem"), h("select", { id: "fa", name: "area" }, options([["", "Any"], ...info.categories.map((c) => [c.key, c.label])], current?.category || "")))), h("button", { class: "btn" }, icon("search"), "Search"));
  fill(app, aid, mine, h("h2", {}, "Advocates with checked enrolment"), form, list, h("p", { class: "small muted mt" }, "Listed by city and name. Bar Council of India rules do not allow advocates to advertise, so we show no ratings, rankings or fees, and take no commission. Always agree the fee in writing. ", h("a", { href: "/advocate/desk" }, "Are you an advocate?")));
  await Promise.all([search(form), drawMine()]);
}
start().catch((e) => fill(app, note("red", "circle-alert", e.message)));
