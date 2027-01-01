import { $, api, busy, dialog, empty, fill, h, icon, me, note, openFile, toast } from "./lib.js";

const app = $("#app");
const field = (id, label, attrs) => h("div", { class: "field" }, h("label", { for: id }, label), h("input", { id, name: id, ...attrs }));

function erase(user) {
  const button = h("button", { class: "btn red" }, "Delete everything");
  const form = h("form", { onsubmit: (e) => { e.preventDefault(); busy(button, async () => { await api("/api/auth/delete", { body: { password: $("#delpass")?.value || "" } }); localStorage.clear(); sessionStorage.clear(); location.href = "/"; }); } },
    h("p", {}, "All cases, evidence, drafts, documents, dates and contacts will be removed for good. Download your data first if you may need it."), !user.guest && field("delpass", "Your password", { type: "password", required: true, autocomplete: "current-password" }), button);
  dialog("Delete all my data?", form);
}

async function start() {
  const user = await me(true);
  if (!user.signed_in && !user.guest) { fill(app, h("div", { class: "card" }, empty("user", "You are not signed in", "Sign in to see your account, or start a case as a guest.", h("a", { class: "btn", href: "/login" }, "Sign in")))); return; }
  const save = h("button", { class: "btn" }, "Save"), change = h("button", { class: "btn" }, "Change password"), reminders = h("input", { type: "checkbox", checked: user.email_reminders });
  const profile = h("form", { onsubmit: (e) => { e.preventDefault(); busy(save, async () => { await api("/api/auth/profile", { method: "PATCH", body: { name: $("#name").value, email_reminders: reminders.checked } }); toast("Saved"); }); } }, field("name", "Name", { value: user.name, maxLength: 120, autocomplete: "name" }), user.signed_in && h("label", { class: "check mb" }, reminders, "Email me before important dates"), save);
  const password = h("form", { onsubmit: (e) => { e.preventDefault(); busy(change, async () => { await api("/api/auth/password", { body: { current: $("#current").value, new: $("#fresh").value } }); password.reset(); toast("Password changed. Other devices are signed out."); }); } }, field("current", "Current password", { type: "password", required: true, autocomplete: "current-password" }), field("fresh", "New password", { type: "password", required: true, minLength: 10, autocomplete: "new-password" }), change);
  fill(app, h("div", { class: "grid two" },
    user.guest ? h("section", { class: "card" }, h("h2", {}, "You are a guest"), h("p", {}, "Your work is saved, but only this browser can open it. If you clear your cookies, it is lost."), h("a", { class: "btn gold", href: "/login#new" }, "Create a free account")) : h("section", { class: "card" }, h("h2", {}, "Your details"), h("p", { class: "muted" }, user.email), profile),
    user.signed_in && h("section", { class: "card" }, h("h2", {}, "Password"), password),
    h("section", { class: "card" }, h("h2", {}, "Your data"), h("p", {}, "Download everything we hold about you, including your files."), h("button", { class: "btn line", onclick: (e) => busy(e.currentTarget, () => openFile("/api/auth/export", { download: "jurispath-my-data.zip" })) }, icon("download"), "Download my data")),
    h("section", { class: "card" }, h("h2", {}, "Leave"), h("div", { class: "row" }, user.signed_in && h("button", { class: "btn line", onclick: (e) => busy(e.currentTarget, async () => { await api("/api/auth/logout", { method: "POST" }); location.href = "/"; }) }, icon("log-out"), "Sign out"), h("button", { class: "btn red-line", onclick: () => erase(user) }, icon("trash-2"), "Delete all my data")))));
}
const link = location.hash.startsWith("#confirm=") ? location.hash.slice(9) : "";
if (link) {
  history.replaceState(null, "", "/account");
  api("/api/auth/confirm", { body: { token: link } }).then(() => toast("Your email is confirmed. You can go back to your case.")).catch((e) => toast(e.message, true));
}
start().catch((e) => fill(app, note("red", "circle-alert", e.message)));
