import { $, api, busy, fill, h, icon, inr, meta, note, options } from "./lib.js";

const app = $("#app"), result = h("section", { "aria-live": "polite" });
const VERDICT = { good: ["green", "Worth it"], maybe: ["amber", "Close call"], poor: ["red", "Costs more than it returns"] };

function show(r, amount) {
  const top = Math.max(amount, ...r.routes.map((x) => x.cost[1]));
  const line = (label, value, css) => { const i = h("i"); requestAnimationFrame(() => { i.style.width = `${Math.max(1, (100 * value) / top)}%`; }); return h("div", {}, h("div", { class: "row between small" }, h("span", {}, label), h("strong", {}, inr(value))), h("div", { class: `bar ${css}` }, i)); };
  fill(result, h("div", { class: "stack" },
    h("div", { class: `next${r.worth_it ? "" : " urgent"}` }, h("div", { class: "kicker" }, r.worth_it ? "Best value for your numbers" : "Think twice"), h("h2", {}, r.headline), h("p", {}, r.worth_it ? r.routes.find((x) => x.id === r.best).note : "A demand notice, a free helpline or free legal aid may still be worth trying.")),
    r.routes.map((x) => h("article", { class: `card route${x.id === r.best && r.worth_it ? " best" : ""}` }, h("div", { class: "row between" }, h("h3", { class: "grow" }, x.name), h("span", { class: `tag ${VERDICT[x.verdict][0]}` }, VERDICT[x.verdict][1])), h("p", { class: "small muted" }, x.note),
      h("div", { class: "stack-s" }, line("What you may recover", x.likely_recovery, "green"), line("What it may cost, up to", x.cost[1], "red")),
      h("p", { class: "small mt" }, `Cost ${inr(x.cost[0])} to ${inr(x.cost[1])}. About ${x.months[0]} to ${x.months[1]} months. ${x.visits ? `About ${x.visits} visits.` : "No visits."} `, h("strong", {}, `${x.net >= 0 ? "Net gain" : "Net loss"} about ${inr(Math.abs(x.net))}`)))),
    h("div", { class: "card sunk" }, h("h3", {}, "How we worked this out"), h("ul", { class: "small" }, r.assumptions.map((a) => h("li", {}, a)))), h("a", { class: "btn gold", href: "/start" }, "Start a case")));
}

async function start() {
  const info = await meta(), q = new URLSearchParams(location.search);
  const allowed = ["consumer", "tenancy", "employment", "money_recovery", "cheque_bounce", "property", "other"];
  const f = (name, label, control, hint) => h("div", { class: "field" }, h("label", { for: name }, label), control, hint && h("p", { class: "hint" }, hint));
  const button = h("button", { class: "btn gold big wide" }, icon("calculator"), "Compare routes");
  const fee = f("hearing_fee", "Advocate's fee per hearing (₹)", h("input", { id: "hearing_fee", name: "hearing_fee", type: "number", min: 0, max: 1000000, value: 5000 }), "Ask one or two advocates and change this.");
  const form = h("form", { class: "card", onsubmit: (e) => { e.preventDefault(); const v = Object.fromEntries(new FormData(form)); busy(button, async () => {
    const body = { ...v, amount: Number(v.amount), hearing_fee: Number(v.hearing_fee || 0), daily_income: Number(v.daily_income || 0), use_advocate: v.use_advocate === "yes" };
    show(await api("/api/tools/roi", { body }), body.amount); if (innerWidth < 900) result.scrollIntoView();
  }); } },
    f("category", "What is it about?", h("select", { id: "category", name: "category" }, options(info.categories.filter((c) => allowed.includes(c.key)).map((c) => [c.key, c.label]), allowed.includes(q.get("category")) ? q.get("category") : "consumer"))),
    f("amount", "How much do you want back? (₹)", h("input", { id: "amount", name: "amount", type: "number", min: 1, step: "any", required: true, value: q.get("amount") || "", placeholder: "50000" })),
    f("state", "State", h("select", { id: "state", name: "state" }, options([["", "Any state"], ...info.states.map((s) => [s, s])], q.get("state") || ""))),
    f("evidence", "How strong is your proof?", h("select", { id: "evidence", name: "evidence" }, options([["strong", "Strong: payment proof and written terms"], ["some", "Some: messages or part of the papers"], ["little", "Little: mostly my word"]], "some"))),
    f("complexity", "How complicated is it?", h("select", { id: "complexity", name: "complexity" }, options([["simple", "Simple: one person, one issue"], ["moderate", "Some dispute about facts"], ["complex", "Several people or many papers"]]))),
    f("use_advocate", "Will you pay an advocate?", h("select", { id: "use_advocate", name: "use_advocate", onchange: (e) => { fee.hidden = e.target.value === "no"; } }, options([["yes", "Yes"], ["no", "No, or free legal aid"]]))), fee,
    f("daily_income", "What you lose for a day off work (₹)", h("input", { id: "daily_income", name: "daily_income", type: "number", min: 0, max: 1000000, value: 800 })), button);
  fill(result, h("div", { class: "card sunk" }, h("h3", {}, "Winning is not the only question"), h("p", {}, "A ₹5,000 dispute can cost ₹50,000 in court. The same dispute may be settled free at Lok Adalat or by the consumer helpline. Fill in the form to compare.")));
  fill(app, h("div", { class: "grid side", vars: { "grid-auto-flow": "dense" } }, result, form));
  if (innerWidth < 700) app.firstChild.prepend(form);
  if (q.get("amount")) form.requestSubmit();
}
start().catch((e) => fill(app, note("red", "circle-alert", e.message)));
