import { $, api, busy, copyText, fileDrop, fill, h, hashFile, icon, note, position, size, stamp, toast } from "./lib.js";

const app = $("#app"), made = h("div", { "aria-live": "polite" }), checked = h("div", { "aria-live": "polite" });
const noteBox = h("input", { id: "pn", maxLength: 300, placeholder: "Example: Damage to my car, taken at 6 pm" }), where = h("input", { type: "checkbox" });
const seal = h("textarea", { id: "ps", rows: 3, placeholder: "JP1..." });
let original = null;

async function record(file) {
  fill(made, note("", "fingerprint", "Working out the fingerprint on your device."));
  try {
    const sha256 = await hashFile(file);
    if (!sha256) throw new Error("This needs a secure (https) connection.");
    const at = where.checked ? await position() : null;
    const r = await api("/api/tools/provenance/seal", { body: { filename: file.name.slice(0, 200), sha256, size: file.size, mime: file.type.slice(0, 100), note: noteBox.value, location: at ? `${at.latitude.toFixed(6)}, ${at.longitude.toFixed(6)}` : "" } });
    const save = () => { const bytes = Uint8Array.from(atob(r.pdf), (c) => c.charCodeAt(0)); const url = URL.createObjectURL(new Blob([bytes], { type: "application/pdf" })); h("a", { href: url, download: `provenance-${sha256.slice(0, 8)}.pdf` }).click(); setTimeout(() => URL.revokeObjectURL(url), 10000); };
    fill(made, h("div", { class: "card flat stack-s" }, h("h3", {}, r.filename), h("p", { class: "small muted" }, `${size(r.size)} · recorded ${stamp(`${r.recorded_at.replace(" ", "T")}Z`)}`), h("div", {}, h("span", { class: "label" }, "Fingerprint (SHA-256)"), h("p", { class: "mono" }, r.sha256)), h("div", {}, h("span", { class: "label" }, "Seal"), h("p", { class: "mono" }, r.seal)),
      h("div", { class: "row" }, h("button", { class: "btn gold", onclick: save }, icon("download"), "Download certificate"), h("button", { class: "btn line", onclick: () => copyText(r.seal, "Seal copied") }, icon("copy"), "Copy seal")), note("amber", "triangle-alert", "Download it now. We do not keep a copy.")));
  } catch (e) { fill(made); toast(e.message, true); }
}
const drop2 = fileDrop({ text: "Choose the file to check", onfiles: ([f]) => { original = f; drop2.setText(f.name); } });
fill(app, h("div", { class: "grid two" },
  h("section", { class: "card" }, h("h2", {}, "1. Record a file"), h("p", { class: "muted" }, "Your file stays on your device. We sign its fingerprint, size and the time."), h("div", { class: "field" }, h("label", { for: "pn" }, "Note (optional)"), noteBox), h("label", { class: "check mb" }, where, "Include my current location"), fileDrop({ hint: "Any type, any size your device can read", onfiles: ([f]) => record(f) }), h("div", { class: "mt" }, made)),
  h("section", { class: "card" }, h("h2", {}, "2. Check a file"), h("p", { class: "muted" }, "Compare a file with the seal on its certificate."), drop2, h("div", { class: "field mt" }, h("label", { for: "ps" }, "Paste the seal"), seal),
    h("button", { class: "btn", onclick: (e) => busy(e.currentTarget, async () => { if (!original || !seal.value.trim()) throw new Error("Choose the file and paste its seal first."); const r = await api("/api/tools/provenance/check", { body: { sha256: await hashFile(original), seal: seal.value.replace(/\s/g, "") } }); fill(checked, note(r.valid ? "green" : "red", r.valid ? "badge-check" : "circle-alert", r.message)); }) }, "Check"), h("div", { class: "mt" }, checked))),
  h("div", { class: "card sunk mt" }, h("h3", {}, "What this proves, and what it does not"), h("ul", { class: "small" }, h("li", {}, "It shows that a file is exactly the same as it was at the recorded time."), h("li", {}, "It does not prove who took a photo, or that what it shows is true."), h("li", {}, "For court, keep the original phone and file. You may also need a certificate under section 63(4) of the Bharatiya Sakshya Adhiniyam. Your case's Documents tab can draft it."), h("li", {}, "WhatsApp changes photos when it sends them. Record the original from your gallery."))));
