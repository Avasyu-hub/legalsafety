import { $, api, busy, copyText, day, fileDrop, fill, h, icon, inr, LANGS, me, meta, note, options, ring, toast } from "./lib.js";

const app = $("#app"), result = h("section", { "aria-live": "polite" });
let file = null;

function show(r) {
  const label = { 3: ["red", "Serious"], 2: ["amber", "Question it"], 1: ["", "Minor"] };
  fill(result, h("div", { class: "stack mt" },
    h("div", { class: "card" }, h("div", { class: "row" }, ring(r.risk, { high: "red", medium: "", low: "green" }[r.level], String(r.risk)), h("div", { class: "grow", vars: { "min-width": "220px" } }, h("h2", {}, { high: "Do not sign this yet", medium: "Ask for changes first", low: "No major problems found" }[r.level]), h("p", {}, r.summary))), r.amounts.length > 0 && h("p", { class: "small muted mt" }, `Amounts mentioned: ${r.amounts.map(inr).join(", ")}`)),
    r.findings.map((f) => h("article", { class: `card right-item ${f.severity === 3 ? "limit" : "depends"}` }, h("div", { class: "row between" }, h("h3", { class: "grow" }, f.title), h("span", { class: `tag ${label[f.severity][0]}` }, label[f.severity][1])),
      h("blockquote", { class: "card sunk small", vars: { margin: "0 0 .8rem", padding: ".7rem .9rem" } }, `“${f.quote}”`), h("p", {}, f.why), f.ask && h("p", {}, h("strong", {}, "Ask for: "), f.ask), f.law && h("p", { class: "law" }, f.law), f.source === "ai" && h("p", { class: "tiny muted" }, "Found by AI. Check it against the document."))),
    r.missing.length > 0 && h("div", { class: "card" }, h("h3", {}, "Usually included, but we could not find"), h("ul", {}, r.missing.map((m) => h("li", {}, m)))),
    r.dates.length > 0 && h("div", { class: "card" }, h("h3", {}, "Dates in this document"), h("ul", { class: "list" }, r.dates.map((d) => h("li", {}, h("strong", {}, `${day(d.due_on)}: ${d.title}`), h("p", { class: "small muted" }, d.basis)))), h("p", { class: "small mt" }, file ? h("button", { class: "btn line sm", onclick: (e) => busy(e.currentTarget, async () => {
      const form = new FormData(); form.append("file", file); form.append("doc_type", "agreement");
      const saved = await api("/api/memory", { form });
      for (const d of r.dates) await api("/api/dates", { body: { title: d.title, due_on: d.due_on, basis: d.basis.slice(0, 300), memory_id: saved.id } });
      toast("Saved in Documents and dates"); fill($("#keep"), h("a", { href: "/memory" }, "See it in Documents and dates"));
    }) }, icon("calendar-plus"), "Keep this file and watch these dates") : h("a", { href: "/memory" }, "Add the file to Documents and dates to get reminders")), h("p", { id: "keep", class: "small" })),
    r.message && h("div", { class: "card" }, h("h3", {}, "A polite reply you can send"), h("p", { class: "pre small card sunk" }, r.message), h("button", { class: "btn line mt", onclick: () => copyText(r.message) }, icon("copy"), "Copy")),
    note("", "info", "This is a first check, not a full legal review. For a large amount, a home, or a company agreement, have an advocate read it before you sign.")));
  result.scrollIntoView({ block: "start" });
}

async function start() {
  const [user, info] = await Promise.all([me(), meta()]);
  const text = h("textarea", { id: "text", rows: 7, maxLength: 100000, placeholder: "Paste the agreement here, or add a file above" });
  const chosen = h("div"), ai = h("input", { type: "checkbox" });
  const type = h("select", { id: "type" }, options([["auto", "Work it out for me"], ...Object.entries(info.contract_types)]));
  const lang = h("select", { id: "lang" }, options(LANGS, "en"));
  const button = h("button", { class: "btn gold big" }, icon("file-search"), "Check the document");
  fill(app, h("form", { class: "card", onsubmit: (e) => { e.preventDefault(); busy(button, async () => {
    const form = new FormData(); form.append("text", text.value); form.append("doc_type", type.value); form.append("language", lang.value); form.append("allow_ai", ai.checked); if (file) form.append("file", file);
    show(await api("/api/tools/lens", { form }));
  }); } },
    fileDrop({ accept: ".pdf,.docx,.txt,.png,.jpg,.jpeg,.webp", text: "Choose the agreement or drop it here", hint: "PDF, Word, photo or text, up to 15 MB", onfiles: ([f]) => { file = f; fill(chosen, h("p", { class: "row" }, icon("file-text"), f.name, h("button", { type: "button", class: "btn quiet sm", onclick: () => { file = null; fill(chosen); } }, "Remove"))); } }), chosen,
    h("div", { class: "field mt" }, h("label", { for: "text" }, "Or paste the text"), text),
    h("div", { class: "grid two" }, h("div", { class: "field" }, h("label", { for: "type" }, "What kind of document?"), type), user.features.ai && h("div", { class: "field" }, h("label", { for: "lang" }, "Explain in"), lang)),
    user.features.ai && h("label", { class: "check mb" }, ai, "Let AI read scanned pages if the text is not clear (the pictures leave our server)"), button, h("p", { class: "small muted mt" }, "We do not keep this file unless you save it.")), result);
}
start().catch((e) => fill(app, note("red", "circle-alert", e.message)));
