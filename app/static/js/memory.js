import { $, api, busy, confirmBox, day, daysLeft, dialog, empty, fileDrop, fill, h, icon, me, note, openFile, options, size, toast } from "./lib.js";

const app = $("#app");
const TYPES = [["agreement", "Agreement"], ["warranty", "Warranty or bill"], ["policy", "Insurance or policy"], ["notice", "Notice received"], ["court", "Court paper"], ["id", "ID or licence"], ["other", "Other"]];
let user, data;
const formValues = (f) => Object.fromEntries(new FormData(f));

function dateRow(d) {
  return h("li", { class: "row between" }, h("div", { class: "grow", vars: { "min-width": "200px" } }, h("strong", {}, d.title), " ", d.done ? h("span", { class: "tag green" }, "Done") : h("span", { class: `tag ${d.days_left < 0 ? "red" : d.days_left <= 7 ? "amber" : ""}` }, daysLeft(d.days_left)),
    h("p", { class: "small muted" }, day(d.due_on), d.case_id ? [" · ", h("a", { href: `/case/${d.case_id}#timeline` }, "Open case")] : ""), d.basis && h("p", { class: "small muted" }, d.basis)),
  h("div", { class: "row" }, h("button", { class: "btn line sm", onclick: (e) => busy(e.currentTarget, async () => { data = await api(`/api/dates/${d.id}`, { method: "PATCH", body: { done: !d.done } }); render(); }) }, d.done ? "Undo" : "Done"),
    !d.calculated && h("button", { class: "btn quiet sm icon-only", "aria-label": `Delete ${d.title}`, onclick: (e) => busy(e.currentTarget, async () => { data = await api(`/api/dates/${d.id}`, { method: "DELETE" }); render(); }) }, icon("trash-2"))));
}

function pickDates(r) {
  if (!r.suggested.length) { toast(r.read ? "Saved. We found no future dates, so add one yourself if you need it." : "Saved. We could not read the text, so add any dates yourself."); return; }
  const rows = r.suggested.map((d) => ({ ...d, on: d.title !== "Date mentioned" }));
  const button = h("button", { class: "btn" }, "Watch these dates");
  const form = h("form", { onsubmit: (e) => { e.preventDefault(); busy(button, async () => { for (const d of rows.filter((x) => x.on)) data = await api("/api/dates", { body: { title: d.title, due_on: d.due_on, basis: d.basis.slice(0, 300), memory_id: r.id } }); dlg.close(); render(); toast("Dates saved"); }); } },
    h("p", { class: "muted" }, "Untick anything that is wrong. You can rename a date."), rows.map((d) => h("div", { class: "card flat mb" }, h("div", { class: "row" }, h("input", { type: "checkbox", checked: d.on, "aria-label": `Watch ${d.title}`, vars: { width: "20px", height: "20px" }, onchange: (e) => { d.on = e.target.checked; } }), h("strong", { class: "nowrap" }, day(d.due_on)), h("div", { class: "grow" }, h("input", { value: d.title, "aria-label": "Name", maxLength: 160, oninput: (e) => { d.title = e.target.value || "Date"; } }))), h("p", { class: "small muted mt" }, d.basis))), button);
  const dlg = dialog("Dates we found", form);
}

function render() {
  const open = data.dates.filter((d) => !d.done), done = data.dates.filter((d) => d.done);
  const type = h("select", { id: "mt" }, options(TYPES)), title = h("input", { id: "mn", maxLength: 160, placeholder: "Example: Flat rent agreement" }), ai = h("input", { type: "checkbox" });
  const status = h("div", { role: "status" });
  const dateForm = h("form", { onsubmit: (e) => { e.preventDefault(); const v = formValues(dateForm); busy($("button", dateForm), async () => { data = await api("/api/dates", { body: { ...v, lead_days: Number(v.lead_days) } }); render(); toast("Date added"); }); } },
    h("div", { class: "field" }, h("label", { for: "dt" }, "What is due?"), h("input", { id: "dt", name: "title", required: true, minLength: 2, maxLength: 160 })), h("div", { class: "grid two" }, h("div", { class: "field" }, h("label", { for: "dd" }, "Date"), h("input", { id: "dd", name: "due_on", type: "date", required: true })), h("div", { class: "field" }, h("label", { for: "dl" }, "First reminder"), h("select", { id: "dl", name: "lead_days" }, options([["3", "3 days before"], ["7", "7 days before"], ["30", "30 days before"], ["60", "60 days before"]], "7")))), h("button", { class: "btn line" }, icon("plus"), "Add date"));
  fill(app, h("div", { class: "grid side" },
    h("div", { class: "stack" },
      h("section", { class: "card" }, h("div", { class: "row between mb" }, h("h2", {}, "Coming up"), open.length > 0 && h("button", { class: "btn line sm", onclick: () => openFile("/api/dates/calendar.ics", { download: "jurispath-dates.ics" }) }, icon("calendar-plus"), "Add to my calendar")),
        open.length ? h("ul", { class: "list" }, open.map(dateRow)) : empty("calendar", "No dates yet", "Dates from your cases and documents show up here."), done.length > 0 && h("details", { class: "mt" }, h("summary", {}, `Done (${done.length})`), h("ul", { class: "list" }, done.map(dateRow)))),
      h("section", { class: "card" }, h("h2", {}, "Your documents"), data.items.length ? h("ul", { class: "list" }, data.items.map((m) => h("li", { class: "row between" }, h("div", { class: "row grow tight" }, h("span", { class: "ico" }, icon("file-text")), h("div", {}, h("strong", {}, m.title), h("p", { class: "small muted" }, `${TYPES.find(([k]) => k === m.doc_type)?.[1]} · ${size(m.size)} · ${m.dates.length} date${m.dates.length === 1 ? "" : "s"}`))),
        h("div", { class: "row" }, h("button", { class: "btn line sm", onclick: () => openFile(`/api/memory/${m.id}/file`, /\.docx$|\.txt$/i.test(m.filename) ? { download: m.filename } : {}) }, icon("eye"), "Open"), h("button", { class: "btn quiet sm icon-only", "aria-label": `Delete ${m.title}`, onclick: async () => { if (await confirmBox("Delete this document?", "The file and its dates will be removed.")) { data = await api(`/api/memory/${m.id}`, { method: "DELETE" }); render(); } } }, icon("trash-2")))))) : empty("library", "Nothing saved yet", "Add your rent agreement or a warranty card to begin."))),
    h("aside", { class: "stack" },
      h("section", { class: "card" }, h("h2", {}, "Add a document"), h("div", { class: "field" }, h("label", { for: "mn" }, "Name (optional)"), title), h("div", { class: "field" }, h("label", { for: "mt" }, "Type"), type),
        fileDrop({ accept: ".pdf,.docx,.txt,.png,.jpg,.jpeg,.webp", hint: "PDF, Word, photo or text", onfiles: async ([f]) => {
          fill(status, note("", "upload", `Saving and reading ${f.name}.`));
          try { const form = new FormData(); form.append("file", f); form.append("title", title.value); form.append("doc_type", type.value); form.append("allow_ai", ai.checked); const r = await api("/api/memory", { form }); data = r; render(); pickDates(r); } catch (e) { fill(status); toast(e.message, true); }
        } }), user.features.ai && h("label", { class: "check mt" }, ai, "Let AI read scans if the text is not clear"), status),
      h("section", { class: "card" }, h("h2", {}, "Add a date"), dateForm),
      h("div", { class: "card sunk small" }, user.signed_in ? (user.features.email ? (user.email_reminders ? "We email you before each date." : ["Email reminders are off. ", h("a", { href: "/account" }, "Turn them on")]) : "Email reminders are not switched on for this site. Use “Add to my calendar”.") : [h("a", { href: "/login#new" }, "Create a free account"), " to open this on other devices and get reminders by email."]))));
}
Promise.all([me(), api("/api/memory")]).then(([u, d]) => { user = u; data = d; render(); }).catch((e) => fill(app, note("red", "circle-alert", e.message)));
