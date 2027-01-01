// Runs on every branded page: menu, account link, SOS button.
import { $, h, me } from "./lib.js";
import { openSos, silentTrigger } from "./sos-core.js";

const menu = $("#menu"), nav = $("#nav");
menu.addEventListener("click", () => menu.setAttribute("aria-expanded", String(nav.classList.toggle("open"))));

if (document.body.dataset.page !== "sos") document.body.append(h("button", { class: "sos-fab", type: "button", "aria-label": "SOS: emergency help", onclick: openSos }, "SOS"));
silentTrigger();

me().then((user) => {
  const account = $("#account-link");
  if (user.signed_in) { account.textContent = user.name?.split(" ")[0] || "Account"; account.href = "/account"; }
  if (user.role === "admin") account.before(h("a", { href: "/admin" }, "Admin"));
  if (user.role === "advocate") account.before(h("a", { href: "/advocate/desk" }, "Advocate desk"));
}).catch(() => {});
