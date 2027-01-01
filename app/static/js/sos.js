import { $, api, busy, fill, h, icon, me, note, toast } from "./lib.js";
import { countdown } from "./sos-core.js";

const app = $("#app"), alertBox = h("div"), people = h("div");

const ready = () => fill(alertBox, h("button", { class: "btn red big wide", vars: { "min-height": "76px", "font-size": "1.25rem" }, onclick: () => countdown(alertBox, { ondone: (cancelled) => { if (cancelled) ready(); } }) }, icon("siren"), "Alert my contacts"), h("p", { class: "small muted center mt" }, "You get 5 seconds to cancel. Your location is added if you allow it."));

function draw(data) {
  const button = h("button", { class: "btn" }, icon("plus"), "Add contact");
  const form = h("form", { class: "mt", onsubmit: (e) => { e.preventDefault(); const v = Object.fromEntries(new FormData(form)); busy(button, async () => { draw(await api("/api/sos/contacts", { body: { ...v, email: v.email || null } })); toast("Contact saved"); }); } },
    h("div", { class: "grid three" }, h("div", { class: "field" }, h("label", { for: "cn" }, "Name"), h("input", { id: "cn", name: "name", required: true, maxLength: 80 })), h("div", { class: "field" }, h("label", { for: "cp" }, "Mobile number"), h("input", { id: "cp", name: "phone", type: "tel", required: true, placeholder: "98765 43210", pattern: "\\+?[0-9 \\-]{8,16}" })), h("div", { class: "field" }, h("label", { for: "ce" }, "Email"), h("input", { id: "ce", name: "email", type: "email" }))), button);
  fill(people, h("h2", {}, "People to alert"), data.contacts.length ? h("ul", { class: "list" }, data.contacts.map((c) => h("li", { class: "row between" }, h("div", {}, h("strong", {}, c.name), h("p", { class: "small muted" }, [c.phone, c.email].filter(Boolean).join(" · "))), h("div", { class: "row" }, h("a", { class: "btn line sm", href: `tel:${c.phone}` }, icon("phone"), "Call"), h("button", { class: "btn quiet sm icon-only", "aria-label": `Remove ${c.name}`, onclick: (e) => busy(e.currentTarget, async () => draw(await api(`/api/sos/contacts/${c.id}`, { method: "DELETE" }))) }, icon("trash-2")))))) : h("p", { class: "muted" }, "Add up to five people you trust. Tell them you have done this."),
    data.contacts.length < 5 && form, h("div", { class: "mt" }, data.email_ready ? note("green", "mail", "Contacts with an email address are alerted automatically. For SMS and WhatsApp, your phone opens with the message ready and you press send.") : note("amber", "info", "Automatic email alerts are not switched on for this site. When you press the button, your phone opens an SMS or WhatsApp message ready to send.")));
}

async function start() {
  ready();
  fill(app, h("div", { class: "grid side" }, h("div", { class: "stack" }, h("section", { class: "card" }, alertBox), h("section", { class: "card" }, people)),
    h("aside", { class: "stack" }, h("section", { class: "card navy stack-s" }, h("h2", {}, "Call now"), [["112", "Police, ambulance, fire"], ["181", "Women's helpline"], ["1098", "Child helpline"], ["14567", "Senior citizens"], ["1930", "Money lost online"]].map(([n, t], i) => h("a", { class: `btn wide ${i ? "gold" : "red"}`, href: `tel:${n}` }, icon("phone"), `${n}: ${t}`))),
      h("section", { class: "card" }, h("h3", {}, "Be ready"), h("ul", { class: "small" }, h("li", {}, "Add this page to your home screen from your browser's menu."), h("li", {}, "On a computer, hold Esc for 3 seconds on any JurisPath page to alert contacts quietly."), h("li", {}, "Try it once with your contacts, so everyone knows what the message looks like."), h("li", {}, "This page needs internet to send alerts. Calls to 112 work without it."))))));
  await me();
  draw(await api("/api/sos/contacts"));
}
start().catch((e) => { fill(people, note("red", "circle-alert", e.message, " You can still call 112.")); });
