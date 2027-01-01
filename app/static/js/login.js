import { $, api, busy, fill, h, me, note, toast } from "./lib.js";

const app = $("#app");
const wanted = new URLSearchParams(location.search).get("next") || "";
const next = /^\/(?![/\\])/.test(wanted) ? wanted : "/cases"; // only paths on this site
const field = (id, label, attrs, hint) => h("div", { class: "field" }, h("label", { for: id }, label), h("input", { id, name: id, required: true, ...attrs }), hint && h("p", { class: "hint" }, hint));
const password = (fresh) => field("password", fresh ? "Choose a password" : "Password", { type: "password", autocomplete: fresh ? "new-password" : "current-password", minLength: fresh ? 10 : 1, maxLength: 200 }, fresh && "At least 10 characters. A short sentence works well.");

function view(mode, token = "") {
  const text = { in: ["Sign in", "Sign in"], new: ["Create a free account", "Create account"], forgot: ["Reset your password", "Email me a link"], reset: ["Choose a new password", "Save password"] }[mode];
  const button = h("button", { class: "btn gold big wide" }, text[1]), error = h("p", { class: "error-text", role: "alert" });
  const form = h("form", { onsubmit: (e) => { e.preventDefault(); error.textContent = ""; const v = Object.fromEntries(new FormData(form)); busy(button, async () => {
    try {
      if (mode === "forgot") { const r = await api("/api/auth/forgot", { body: v }); fill(form, note("green", "mail", r.message)); return; }
      if (mode === "reset") await api("/api/auth/reset", { body: { token, password: v.password } });
      else await api(mode === "new" ? "/api/auth/register" : "/api/auth/login", { body: v });
      location.href = next;
    } catch (x) { error.textContent = x.message; }
  }); } },
    mode === "new" && field("name", "Your name (optional)", { autocomplete: "name", maxLength: 120, required: false }), mode !== "reset" && field("email", "Email", { type: "email", autocomplete: "email" }), mode !== "forgot" && password(mode !== "in"), error, button,
    mode === "new" && h("p", { class: "small muted mt" }, "By creating an account you agree to the ", h("a", { href: "/terms" }, "terms"), " and ", h("a", { href: "/privacy" }, "privacy notice"), ". Work you did as a guest moves into your account."));
  const swap = (label, to) => h("button", { class: "btn quiet sm", onclick: () => view(to) }, label);
  fill(app, h("div", { class: "card" }, h("h1", {}, text[0]), form, h("div", { class: "row mt" }, mode === "in" ? [swap("Create an account", "new"), swap("Forgot password?", "forgot")] : swap("I have an account", "in"))), mode === "in" && h("p", { class: "center small muted mt" }, "You can also ", h("a", { href: "/start" }, "start as a guest"), "."));
}
const token = location.hash.startsWith("#reset=") ? location.hash.slice(7) : "";
if (token) history.replaceState(null, "", "/login");
const open = () => view(token ? "reset" : location.hash === "#new" ? "new" : "in", token);
addEventListener("hashchange", open);
me().then((u) => { if (u.signed_in && !token) location.replace(next === "/cases" ? "/account" : next); else open(); }).catch((e) => { open(); toast(e.message, true); });
