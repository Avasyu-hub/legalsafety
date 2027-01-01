// Emergency actions shared by the floating SOS button and the /sos page.
import { api, dialog, fill, h, icon, link, note, position, toast } from "./lib.js";

let running = false;

export async function sendAlert() {
  const where = await position(5000);
  return api("/api/sos/trigger", { body: where ? { latitude: where.latitude, longitude: where.longitude, accuracy: where.accuracy } : {} });
}

const STATES = { sent: ["green", "Email sent"], failed: ["red", "Email failed"], off: ["amber", "Not emailed"], no_email: ["amber", "No email saved"] };

export function alertResult(result) {
  const text = encodeURIComponent(result.message);
  const numbers = result.results.map((r) => r.phone);
  const ios = /iPhone|iPad|iPod/.test(navigator.userAgent);
  return h("div", { class: "stack-s" },
    result.sent ? note("green", "circle-check", h("strong", {}, `Alert emailed to ${result.sent} of ${result.results.length}.`), " Now send an SMS too: it is faster.")
      : note("amber", "triangle-alert", h("strong", {}, "Nobody has been alerted yet."), result.results.length ? " Tap below to send the message yourself." : " You have no emergency contacts saved. Call 112 now, or share the message below."),
    numbers.length > 0 && h("a", { class: "btn red big wide", href: ios ? `sms:/open?addresses=${numbers.join(",")}&body=${text}` : `sms:${numbers.join(",")}?body=${text}` }, icon("message-circle"), "Send SMS to all contacts"),
    result.results.map((r) => h("div", { class: "row between card flat" }, h("div", {}, h("strong", {}, r.name), " ", h("span", { class: `tag ${STATES[r.email][0]}` }, STATES[r.email][1])),
      h("div", { class: "row" }, h("a", { class: "btn line sm", href: `tel:${r.phone}` }, icon("phone"), "Call"), link(`https://wa.me/${r.phone.replace(/\D/g, "")}?text=${text}`, "WhatsApp")))),
    !numbers.length && link(`https://wa.me/?text=${text}`, "Share on WhatsApp"));
}

export function countdown(box, { seconds = 5, ondone } = {}) {
  if (running) return;
  running = true;
  let left = seconds;
  const number = h("div", { class: "sos-count", role: "timer", "aria-live": "assertive" }, String(left));
  const stop = () => { clearInterval(timer); running = false; };
  const timer = setInterval(async () => {
    left -= 1;
    number.textContent = String(left);
    if (left > 0) return;
    stop();
    fill(box, h("div", { class: "loading" }), h("p", { class: "center" }, "Finding your location and sending..."));
    try { fill(box, alertResult(await sendAlert())); } catch (e) {
      fill(box, note("red", "circle-alert", h("strong", {}, "The alert was not sent. "), e.message, " Call 112 now."), h("a", { class: "btn red big wide mt", href: "tel:112" }, icon("phone"), "Call 112"));
    }
    ondone?.();
  }, 1000);
  fill(box, h("p", { class: "center" }, "Alerting your contacts in"), number, h("button", { class: "btn line big wide", onclick: () => { stop(); ondone?.(true); } }, "Cancel"));
  return stop;
}

export function openSos() {
  const box = h("div", { class: "stack-s" });
  let stop;
  const start = () => fill(box,
    h("a", { class: "btn red big wide", href: "tel:112" }, icon("phone"), "Call 112 (police, ambulance, fire)"),
    h("a", { class: "btn line big wide", href: "tel:181" }, icon("phone"), "Call 181 (women's helpline)"),
    h("button", { class: "btn big wide", onclick: () => { stop = countdown(box, { ondone: (cancelled) => { if (cancelled) start(); } }); } }, icon("siren"), "Alert my contacts"),
    h("p", { class: "small muted center" }, "Sends your location. You get 5 seconds to cancel. ", h("a", { href: "/sos" }, "Set up contacts")));
  start();
  dialog("Emergency help", box, { onclose: () => stop?.() });
}

/** Hold Esc for 3 seconds on any page to alert contacts without anything obvious on screen. */
export function silentTrigger() {
  let timer = null;
  addEventListener("keydown", (e) => {
    if (e.key !== "Escape" || timer) return;
    timer = setTimeout(async () => {
      const dot = h("div", { class: "sos-dot" });
      try { const r = await sendAlert(); if (r.sent) { document.body.append(dot); setTimeout(() => dot.remove(), 4000); } else toast("Not sent. Open SOS."); } catch { toast("Not sent. Open SOS.", true); }
    }, 3000);
  });
  addEventListener("keyup", (e) => { if (e.key === "Escape") { clearTimeout(timer); timer = null; } });
}
