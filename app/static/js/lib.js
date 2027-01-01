// Shared helpers. All text goes through DOM nodes, never innerHTML, so user content cannot run as code.
export const $ = (sel, root = document) => root.querySelector(sel);
export const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];

const SVG = "http://www.w3.org/2000/svg";
export function icon(name, css = "") {
  const svg = document.createElementNS(SVG, "svg");
  svg.setAttribute("class", `icon ${css}`);
  svg.setAttribute("aria-hidden", "true");
  const use = document.createElementNS(SVG, "use");
  use.setAttribute("href", `/static/icons.svg#${name}`);
  svg.append(use);
  return svg;
}

export function h(tag, props = {}, ...children) {
  const el = document.createElement(tag);
  for (const [key, value] of Object.entries(props || {})) {
    if (value === null || value === undefined || value === false) continue;
    if (key === "class") el.className = value;
    else if (key.startsWith("on")) el.addEventListener(key.slice(2), value);
    else if (key === "vars") for (const [k, v] of Object.entries(value)) el.style.setProperty(k, v);
    else if (key in el && !["list", "form", "type", "role"].includes(key)) el[key] = value;
    else el.setAttribute(key, value === true ? "" : value);
  }
  add(el, children);
  return el;
}
export function add(el, ...children) {
  for (const child of children.flat(Infinity)) if (child !== null && child !== undefined && child !== false) el.append(child);
  return el;
}
export const fill = (el, ...children) => { el.replaceChildren(); return add(el, children); };

// --- Server -------------------------------------------------------------------------------------
export class ApiError extends Error { constructor(message, status) { super(message); this.status = status; } }
let shareToken = "";
export const setShareToken = (t) => { shareToken = t; };

export async function api(path, { method, body, form, headers = {}, raw = false } = {}) {
  const init = { method: method || (body || form ? "POST" : "GET"), headers: { ...headers }, credentials: "same-origin" };
  if (shareToken) init.headers["X-Share-Token"] = shareToken;
  if (body) { init.headers["Content-Type"] = "application/json"; init.body = JSON.stringify(body); }
  if (form) init.body = form;
  let res;
  try { res = await fetch(path, init); } catch { throw new ApiError("No connection. Check your internet and try again.", 0); }
  if (raw && res.ok) return res;
  let data = null;
  try { data = await res.json(); } catch { /* not JSON */ }
  if (!res.ok) throw new ApiError((typeof data?.detail === "string" && data.detail) || "Something went wrong. Please try again.", res.status);
  return data;
}

let metaPromise, mePromise;
export const meta = () => (metaPromise ??= api("/api/meta"));
export const me = (fresh = false) => { if (fresh) mePromise = null; return (mePromise ??= api("/api/auth/me").catch((e) => { mePromise = null; throw e; })); };

export async function openFile(path, { download = "", headers = {} } = {}) {
  const tab = download ? null : window.open("", "_blank");
  try {
    const res = await api(path, { raw: true, headers });
    const url = URL.createObjectURL(await res.blob());
    if (tab) tab.location = url;
    else h("a", { href: url, download: download || "file" }).click();
    setTimeout(() => URL.revokeObjectURL(url), 60000);
  } catch (e) { tab?.close(); toast(e.message, true); }
}

// --- Feedback -----------------------------------------------------------------------------------
export function toast(message, bad = false) {
  let box = $("#toasts");
  if (!box) { box = h("div", { id: "toasts", role: "status", "aria-live": "polite" }); }
  const host = $$("dialog[open]").at(-1) || document.body; // keep it above an open dialog
  if (box.parentNode !== host) host.append(box);
  const item = h("div", { class: `toast${bad ? " bad" : ""}` }, icon(bad ? "circle-alert" : "circle-check"), h("span", {}, message));
  while (box.children.length > (bad ? 1 : 0)) box.firstChild.remove(); // only the newest message matters
  box.append(item);
  setTimeout(() => item.remove(), bad ? 7000 : 4000);
}

export async function busy(button, work) {
  if (button?.classList.contains("busy")) return undefined;
  button?.classList.add("busy");
  button?.setAttribute("aria-busy", "true");
  try { return await work(); } catch (e) { toast(e.message || "Something went wrong.", true); return undefined; }
  finally { button?.classList.remove("busy"); button?.removeAttribute("aria-busy"); }
}

export function dialog(title, body, { large = false, onclose } = {}) {
  const dlg = h("dialog", { class: large ? "large" : "", "aria-label": title });
  const close = () => dlg.close();
  add(dlg, h("div", { class: "dlg-head" }, h("h2", {}, title), h("button", { class: "btn quiet icon-only", "aria-label": "Close", onclick: close }, icon("x"))), h("div", { class: "dlg-body" }, body));
  dlg.addEventListener("close", () => { const t = $("#toasts"); if (dlg.contains(t)) document.body.append(t); dlg.remove(); onclose?.(); });
  dlg.addEventListener("mousedown", (e) => { if (e.target === dlg) close(); });
  document.body.append(dlg);
  dlg.showModal();
  return dlg;
}

export function confirmBox(title, text, action = "Delete", danger = true) {
  return new Promise((resolve) => {
    let answer = false;
    const dlg = dialog(title, [h("p", {}, text), h("div", { class: "row mt" },
      h("button", { class: `btn ${danger ? "red" : ""}`, onclick: () => { answer = true; dlg.close(); } }, action),
      h("button", { class: "btn line", onclick: () => dlg.close() }, "Cancel"))], { onclose: () => resolve(answer) });
  });
}

export async function copyText(text, message = "Copied") {
  try { await navigator.clipboard.writeText(text); toast(message); } catch {
    dialog("Copy this text", h("textarea", { rows: 8, readOnly: true, value: text, onfocus: (e) => e.target.select() }));
  }
}

// --- Formats ------------------------------------------------------------------------------------
export const inr = (v) => (v === null || v === undefined || v === "" ? "Not stated" : new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", maximumFractionDigits: v % 1 ? 2 : 0 }).format(v));
export const day = (iso) => new Date(iso.length === 10 ? `${iso}T00:00:00` : iso).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });
export const stamp = (iso) => new Date(iso).toLocaleString("en-IN", { day: "numeric", month: "short", year: "numeric", hour: "numeric", minute: "2-digit" });
export const size = (n) => (n < 1024 ? `${n} B` : n < 1048576 ? `${Math.round(n / 1024)} KB` : `${(n / 1048576).toFixed(1)} MB`);
export const daysLeft = (n) => (n < 0 ? `${-n} day${n === -1 ? "" : "s"} ago` : n === 0 ? "Today" : n === 1 ? "Tomorrow" : `In ${n} days`);
export const plural = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;

// --- Building blocks ----------------------------------------------------------------------------
export const note = (kind, iconName, ...content) => h("div", { class: `note ${kind}` }, icon(iconName), h("div", {}, content));
export const bar = (percent, css = "") => { const i = h("i"); requestAnimationFrame(() => { i.style.width = `${percent}%`; }); return h("div", { class: `bar ${css}`, role: "img", "aria-label": `${percent}%` }, i); };
export const ring = (value, css = "", label = `${value}%`) => h("div", { class: `ring ${css}`, vars: { "--v": value }, role: "img", "aria-label": label }, label);
export const empty = (iconName, title, text, action) => h("div", { class: "empty" }, icon(iconName), h("h3", {}, title), h("p", {}, text), action);
export const loading = (text = "Loading") => h("div", { class: "loading", role: "status" }, h("span", { class: "visually-hidden" }, text));
export const link = (href, ...content) => h("a", { href, ...(/^https?:/.test(href) ? { target: "_blank", rel: "noopener noreferrer" } : {}) }, content);

export function segment(options, value, onchange, label) {
  const box = h("div", { class: "seg", role: "group", "aria-label": label });
  const draw = () => fill(box, options.map(([key, text]) => h("button", { type: "button", "aria-pressed": String(key === value), onclick: () => { value = key; draw(); onchange(key); } }, text)));
  draw();
  return box;
}

export function options(pairs, selected = "") { return pairs.map(([value, text]) => h("option", { value, selected: value === selected }, text)); }

export function fileDrop({ accept, multiple = false, text = "Choose a file or drop it here", hint = "", onfiles }) {
  const input = h("input", { type: "file", accept, multiple, class: "visually-hidden", onchange: () => { if (input.files.length) onfiles([...input.files]); input.value = ""; } });
  const title = h("span", { class: "strong" }, text);
  const box = h("label", { class: "drop" }, input, icon("upload"), h("p", {}, title), hint && h("p", { class: "small muted" }, hint));
  for (const type of ["dragenter", "dragover"]) box.addEventListener(type, (e) => { e.preventDefault(); box.classList.add("over"); });
  for (const type of ["dragleave", "drop"]) box.addEventListener(type, () => box.classList.remove("over"));
  box.addEventListener("drop", (e) => { e.preventDefault(); const files = [...e.dataTransfer.files]; if (files.length) onfiles(multiple ? files : files.slice(0, 1)); });
  box.setText = (value) => { title.textContent = value; };
  return box;
}

export async function hashFile(file) {
  if (!crypto.subtle) return ""; // only available on secure pages
  const digest = await crypto.subtle.digest("SHA-256", await file.arrayBuffer());
  return [...new Uint8Array(digest)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

export const position = (timeout = 8000) => new Promise((resolve) => {
  if (!navigator.geolocation) return resolve(null);
  return navigator.geolocation.getCurrentPosition((p) => resolve(p.coords), () => resolve(null), { enableHighAccuracy: true, timeout, maximumAge: 30000 });
});

export const LANGS = [["en", "English"], ["hi", "हिन्दी"], ["bn", "বাংলা"]];

/** "Show in Hindi / Bengali" for a block of guide text. Hidden when no AI key is set. */
export async function translator(getNodes) {
  if (!(await me()).features.ai) return null;
  const original = new Map();
  return segment(LANGS, "en", async (lang) => {
    const nodes = getNodes();
    for (const n of nodes) if (!original.has(n)) original.set(n, n.textContent);
    if (lang === "en") { for (const n of nodes) n.textContent = original.get(n); return; }
    for (const n of nodes) n.style.opacity = ".45";
    try {
      const { items } = await api("/api/tools/translate", { body: { items: nodes.map((n) => original.get(n)), language: lang } });
      nodes.forEach((n, i) => { n.textContent = items[i]; n.lang = lang; });
    } catch (e) { toast(e.message, true); } finally { for (const n of nodes) n.style.opacity = ""; }
  }, "Language");
}
