import { $, api, busy, fileDrop, fill, h, icon, me, note, ring } from "./lib.js";

const app = $("#app"), result = h("section", { "aria-live": "polite" });
let picture = null;

function show(r) {
  const tone = { high: "red", medium: "", low: "green" }[r.level], box = { high: "red", medium: "amber", low: "green" }[r.level];
  const story = `I received a message that looks like a scam${r.type ? ` (${r.type})` : ""}. The message said: "${($("#text").value || r.read_text).slice(0, 1500)}"`;
  fill(result, h("div", { class: "card stack" },
    h("div", { class: "row" }, ring(r.score, tone, String(r.score)), h("div", { class: "grow" }, h("h2", {}, r.title), h("p", { class: "muted" }, `Risk ${r.score} out of 100${r.type ? `. Looks like: ${r.type}` : ""}`))),
    note(box, { high: "shield-alert", medium: "triangle-alert", low: "shield-check" }[r.level], h("strong", {}, "What to do"), h("ul", {}, r.advice.map((x) => h("li", {}, x)))),
    r.signals.length > 0 && h("div", {}, h("h3", {}, "Why we say this"), h("ul", {}, r.signals.map((s) => h("li", {}, s.text)))),
    r.links.length > 0 && h("div", {}, h("h3", {}, "Links in the message"), r.links.map((l) => h("div", { class: "card flat mb" }, h("p", { class: "mono" }, l.url), h("ul", { class: "small" }, l.notes.map((n) => h("li", {}, n)))))),
    r.read_text && h("details", {}, h("summary", {}, "Text we read from the picture"), h("p", { class: "pre small" }, r.read_text)),
    r.level !== "low" && h("div", { class: "row" }, h("a", { class: "btn red", href: "tel:1930" }, icon("phone"), "I already paid: call 1930"), h("button", { class: "btn line", onclick: () => { sessionStorage.setItem("jp-draft", story); location.href = "/start?about=online_fraud"; } }, "Start a case from this"), h("a", { class: "btn line", href: "https://sancharsaathi.gov.in", target: "_blank", rel: "noopener noreferrer" }, icon("external-link"), "Report on Chakshu")),
    h("p", { class: "tiny muted" }, "A low score is not a promise that a message is safe. We check the wording and the address of links. We do not open them.")));
  result.scrollIntoView({ block: "start" });
}

async function start() {
  const user = await me().catch(() => ({ features: {} }));
  const text = h("textarea", { id: "text", rows: 6, maxLength: 8000, placeholder: "Example: Dear customer, your KYC has expired. Click the link to update it today..." });
  const ai = h("input", { type: "checkbox" });
  const chosen = h("div");
  const drop = fileDrop({ accept: ".png,.jpg,.jpeg,.webp", text: "Or add a screenshot", hint: "PNG or JPG", onfiles: ([f]) => { picture = f; fill(chosen, h("p", { class: "row small" }, icon("image"), f.name, h("button", { type: "button", class: "btn quiet sm", onclick: () => { picture = null; fill(chosen); } }, "Remove"))); } });
  const button = h("button", { class: "btn gold big" }, icon("shield-check"), "Check it");
  const form = h("form", { class: "card", onsubmit: (e) => { e.preventDefault(); busy(button, async () => {
    const data = new FormData(); data.append("text", text.value); data.append("allow_ai", ai.checked); if (picture) data.append("file", picture);
    show(await api("/api/tools/scam", { form: data }));
  }); } }, h("div", { class: "field" }, h("label", { for: "text" }, "Paste the message or link"), text, h("p", { class: "hint" }, "Leave out your own OTP, PIN or card number.")), drop, chosen, user.features.ai && h("label", { class: "check mt" }, ai, "Let AI read the picture if the text is not clear"), h("div", { class: "mt" }, button));
  fill(app, h("div", { class: "grid side" }, h("div", { class: "stack" }, form, result), h("aside", { class: "stack" },
    h("div", { class: "card navy" }, h("h3", {}, "Already lost money?"), h("p", {}, "Call 1930 now, then tell your bank. The sooner you report, the better the chance of stopping the money."), h("a", { class: "btn gold wide", href: "tel:1930" }, icon("phone"), "Call 1930")),
    h("div", { class: "card" }, h("h3", {}, "Five rules that stop most scams"), h("ol", { class: "small" }, ["You never enter a PIN to receive money.", "Police never arrest anyone on a video call.", "Your bank never asks for an OTP.", "Never install an app because a caller told you to.", "If they rush you, hang up and call the official number."].map((x) => h("li", {}, x)))))));
}
start();
