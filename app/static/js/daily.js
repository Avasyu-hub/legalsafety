import { $, $$, api, busy, confirmBox, copyText, day, dialog, empty, fileDrop, fill, h, icon, link, note, options, plural, size, stamp, toast } from "./lib.js";

const view = $("#view"), today = new Date(), date = (n) => new Date(today.getTime() + n * 864e5);
const month = today.toLocaleDateString("en-IN", { month: "long" });
const warm = [26, 29, 33, 37, 39, 37, 33, 32, 32, 32, 29, 26][today.getMonth()];
const rainy = today.getMonth() >= 5 && today.getMonth() <= 8;

const PAGES = {
  weather: { title: "City Weather & Daily Digest", tag: `${month} averages`, kicker: "Typical for this time of year", head: `${warm}°C`, text: rainy ? "Cloudy with spells of rain. Keep an umbrella near the door." : "Mostly clear and dry. Mornings are cooler than afternoons.",
    stats: [1, 2, 3, 4, 5].map((n) => [date(n).toLocaleDateString("en-IN", { weekday: "short" }), `${warm + [0, 1, -1, 0, 1][n - 1]}°`]), listHead: "Good to know",
    list: [["Drink water before you feel thirsty", "Two glasses in the morning help more than one large bottle at noon."], ["Dry clothes faster indoors", "Leave a hand's width between clothes and open two windows, not one."], ["Protect phones from heat", "Keep them out of parked cars and direct sun while charging."]] },
  recipe: { title: "Home Kitchen Daily", tag: "Vegetarian", kicker: "Recipe of the day", head: "Coconut masoor dal", text: "Ready in 35 minutes. Serves four with rice.", stats: [["Prep", "10 min"], ["Cook", "25 min"], ["Serves", "4"], ["Spice", "Mild"]], listHead: "How to make it",
    list: [["1. Boil", "Rinse one cup of masoor dal. Boil in three cups of water with turmeric and salt for 15 minutes."], ["2. Temper", "Heat two spoons of oil. Add cumin, garlic, green chilli and one chopped onion. Cook until golden."], ["3. Finish", "Add two tomatoes, then the dal and half a cup of coconut milk. Simmer for 8 minutes. Top with coriander."]] },
  sports: { title: "Cricket Corner", tag: "Learn the game", kicker: "Explained", head: "How net run rate works", text: "Runs scored per over, minus runs given away per over, across the whole tournament.", stats: [["Scored", "180 / 20"], ["Rate", "9.00"], ["Given", "160 / 20"], ["Net", "+1.00"]], listHead: "Quick rules",
    list: [["All out early?", "The full 20 overs still count, not the overs you batted."], ["Rained off?", "Matches with no result are left out of the sum."], ["Tied points", "Most leagues use net run rate before head-to-head results."]] },
  shopping: { title: "Smart Basket", tag: "Monthly list", kicker: "Save on groceries", head: "Plan once, shop once", text: "A written list cuts extra buying and saves a second trip.", stats: [["Rice", "5 kg"], ["Atta", "5 kg"], ["Dal", "2 kg"], ["Oil", "2 L"]], listHead: "Tips",
    list: [["Compare the price per kilo", "Bigger packs are not always cheaper. Check the small print on the shelf label."], ["Check the date at the back", "Shops place older stock in front."], ["Buy vegetables in the evening", "Many stalls lower their prices before closing."]] },
};
const names = Object.keys(PAGES);
const chosen = names.includes(location.hash.slice(1)) ? location.hash.slice(1) : names[today.getDate() % names.length];
let token = "", data = null, idle = 0;
const urls = new Set();
const call = (path, opts = {}) => api(`/api/space${path}`, { ...opts, headers: { "X-Vault-Token": token } });

// --- The page everyone sees -----------------------------------------------------------------------
function cover() {
  const p = PAGES[chosen];
  token = ""; data = null;
  for (const u of urls) URL.revokeObjectURL(u);
  urls.clear();
  $$("dialog").forEach((d) => d.remove());
  $("#toasts")?.remove();
  document.title = p.title;
  document.body.className = `daily ${chosen}`;
  fill(view, h("header", { class: "d-top" }, h("div", { class: "wrap narrow" }, h("button", { class: "d-name", type: "button", onclick: cover }, p.title), h("span", { class: "tag" }, p.tag))),
    h("main", { class: "wrap narrow page" }, h("section", { class: "d-hero" }, h("p", { class: "small" }, p.kicker), h("h1", {}, p.head), h("p", {}, p.text), h("div", { class: "d-stats" }, p.stats.map(([a, b]) => h("div", {}, a, h("b", {}, b))))),
      h("h2", { class: "mt" }, p.listHead), h("div", { class: "stack-s" }, p.list.map(([a, b]) => h("article", { class: "card flat" }, h("h3", {}, a), h("p", { class: "small muted" }, b))))),
    h("footer", { class: "d-foot" }, h("button", { type: "button", onclick: gate }, `Updated ${today.toLocaleDateString("en-IN", { day: "numeric", month: "long" })}. My saved pages`)));
  scrollTo(0, 0);
}

// --- Code and PIN ---------------------------------------------------------------------------------
function gate() {
  const field = (id, label, attrs) => h("div", { class: "field" }, h("label", { for: id }, label), h("input", { id, name: id, autocomplete: "off", ...attrs }));
  const go = h("button", { class: "btn wide" }, "Open"), make = h("button", { class: "btn line wide" }, "Create");
  const open = h("form", { autocomplete: "off", onsubmit: (e) => { e.preventDefault(); const v = Object.fromEntries(new FormData(open)); busy(go, async () => { const r = await api("/api/space/open", { body: v }); token = r.token; dlg.close(); await show(); }); } },
    field("code", "Code", { required: true, minLength: 8, autocapitalize: "characters", spellcheck: false }), field("pin", "PIN (leave empty if you were given a helper code)", { type: "password", autocomplete: "one-time-code" }), go);
  const fresh = h("form", { autocomplete: "off", onsubmit: (e) => { e.preventDefault(); const v = Object.fromEntries(new FormData(fresh)); busy(make, async () => {
    if (v.pin !== v.again) throw new Error("The two PINs are not the same.");
    const r = await api("/api/space/new", { body: { pin: v.pin } });
    token = r.token; dlg.close(); await show();
    dialog("Keep this code safe", [h("p", {}, "You need this code and your PIN every time. Nobody can recover them, not even us."), h("p", { class: "big-num center" }, r.code), h("p", { class: "small" }, "Write it where nobody will look, for example as a bill number or inside a recipe. Do not save it as a photo on a shared phone."), h("button", { class: "btn line", onclick: () => copyText(r.code) }, icon("copy"), "Copy")]);
  }); } }, field("pin", "Choose a PIN or phrase", { type: "password", required: true, minLength: 6, autocomplete: "one-time-code" }), field("again", "Type it again", { type: "password", required: true, minLength: 6, autocomplete: "one-time-code" }), h("p", { class: "hint" }, "At least 6 characters. Longer is safer. Do not use a birthday."), make);
  const dlg = dialog("My saved pages", [open, h("details", { class: "mt" }, h("summary", {}, "First time here"), fresh)]);
}

// --- Inside ---------------------------------------------------------------------------------------
async function show(next) { data = next || (await call("")); touch(); render(); }
const act = (path, opts, message) => call(path, opts).then((r) => { show(r); if (message) toast(message); return r; });

async function openItem(item) {
  const blob = await (await call(`/items/${item.id}`, { raw: true })).blob();
  if (!token) return;
  const url = URL.createObjectURL(blob); urls.add(url);
  const kind = item.mime.split("/")[0];
  const body = kind === "image" ? h("img", { src: url, alt: item.note || item.name }) : kind === "video" ? h("video", { src: url, controls: true }) : kind === "audio" ? h("audio", { src: url, controls: true }) : item.mime === "text/plain" ? h("p", { class: "pre" }, await blob.text()) : h("p", {}, "This file type opens in another app. Download it to read it.");
  dialog(item.name, [h("div", { class: "d-view" }, body), item.note && h("p", { class: "mt" }, item.note), h("p", { class: "small muted mt" }, `Saved ${stamp(item.created_at)}`), h("details", {}, h("summary", { class: "small" }, "Fingerprint"), h("p", { class: "mono" }, `SHA-256 ${item.sha256}`)),
    h("button", { class: "btn line sm mt", onclick: () => h("a", { href: url, download: item.name }).click() }, icon("download"), "Download"), h("p", { class: "tiny muted" }, "A download stays on this device until you delete it.")], { large: true });
}

function helpers() {
  const button = h("button", { class: "btn line" }, "Create helper code");
  const form = h("form", { onsubmit: (e) => { e.preventDefault(); const v = Object.fromEntries(new FormData(form)); busy(button, async () => { const r = await act("/grants", { body: { label: v.label, days: Number(v.days) } }); dialog("Give this code to your helper", [h("p", { class: "big-num center" }, r.code), h("p", {}, "They open this same page, choose “My saved pages” and type the code without a PIN. They can read, not change. Say it by voice if messages are not safe."), h("button", { class: "btn line", onclick: () => copyText(r.code) }, icon("copy"), "Copy")]); }); } },
    h("div", { class: "grid two" }, h("div", { class: "field" }, h("label", { for: "gl" }, "Who is it for?"), h("input", { id: "gl", name: "label", required: true, maxLength: 80, placeholder: "Lawyer, NGO, friend" })), h("div", { class: "field" }, h("label", { for: "gd" }, "For how long?"), h("select", { id: "gd", name: "days" }, options([["1", "1 day"], ["7", "7 days"], ["30", "30 days"], ["60", "60 days"]], "7")))), button);
  return h("section", { class: "card" }, h("h2", {}, "Let someone help"), h("p", { class: "small muted" }, "A lawyer, protection officer or NGO can read what you saved. They never see who you are unless your files show it."),
    data.grants.length > 0 && h("ul", { class: "list mb" }, data.grants.map((g) => h("li", { class: "row between" }, h("div", {}, h("strong", {}, g.label), h("p", { class: "small muted" }, `Until ${day(g.expires_at)}. ${g.last_used_at ? `Last opened ${stamp(g.last_used_at)}` : "Not opened yet"}`)), h("button", { class: "btn red-line sm", onclick: (e) => busy(e.currentTarget, () => act(`/grants/${g.id}`, { method: "DELETE" }, "Access ended")) }, "End")))), form);
}

function health() {
  const result = h("div", { "aria-live": "polite" }), button = h("button", { class: "btn line" }, "Show what to record");
  const form = h("form", { onsubmit: (e) => { e.preventDefault(); const signs = new FormData(form).getAll("sign"); busy(button, async () => {
    if (!signs.length) throw new Error("Choose at least one.");
    const r = await call("/health", { body: { signs } });
    const text = [...r.items.map((i) => `${i.label}\n${i.record}\nLaw: ${i.law}`), `With the doctor:\n${r.doctor.join("\n")}`].join("\n\n");
    fill(result, h("div", { class: "stack-s mt" }, r.urgent && note("red", "circle-alert", h("strong", {}, "Please see a doctor today. "), "Call 112 for an ambulance."), r.items.map((i) => h("div", { class: `card flat right-item ${i.urgent ? "limit" : "depends"}` }, h("h3", {}, i.label), h("p", {}, i.record), h("p", { class: "law" }, i.law))), h("div", { class: "card sunk" }, h("h3", {}, "With the doctor"), h("ul", {}, r.doctor.map((d) => h("li", {}, d)))), h("p", { class: "small muted" }, r.note),
      data.role === "owner" && h("button", { type: "button", class: "btn line sm", onclick: (x) => busy(x.currentTarget, () => act("/notes", { body: { title: `Health notes ${today.toISOString().slice(0, 10)}`, text } }, "Saved")) }, "Save this as a note")));
  }); } }, h("div", { class: "grid two" }, data.signs.map((s) => h("label", { class: "check" }, h("input", { type: "checkbox", name: "sign", value: s.id }), s.label))), h("div", { class: "mt" }, button));
  return h("section", { class: "card" }, h("h2", {}, "Health and proof"), h("p", { class: "small muted" }, "Tick what has happened. We show what to record and which law it may relate to. Your ticks are not saved."), form, result);
}

function render() {
  const owner = data.role === "owner", open = data.requests.filter((r) => !r.done);
  const about = h("input", { id: "fn", maxLength: 1000, placeholder: "Example: Bruise on left arm, night of 4 March" }), status = h("div", { role: "status" });
  const noteBtn = h("button", { class: "btn line" }, "Save note"), askBtn = h("button", { class: "btn" }, "Ask");
  const noteForm = h("form", { onsubmit: (e) => { e.preventDefault(); busy(noteBtn, () => act("/notes", { body: Object.fromEntries(new FormData(noteForm)) }, "Saved")); } }, h("div", { class: "field" }, h("label", { for: "nh" }, "Title"), h("input", { id: "nh", name: "title", maxLength: 120, value: day(new Date().toISOString()) })), h("div", { class: "field" }, h("label", { for: "nx" }, "What happened? Add the time, place and who saw it."), h("textarea", { id: "nx", name: "text", rows: 5, required: true, maxLength: 20000 })), noteBtn);
  const askForm = h("form", { class: "row mt", onsubmit: (e) => { e.preventDefault(); busy(askBtn, () => act("/requests", { body: Object.fromEntries(new FormData(askForm)) }, "Asked")); } }, h("div", { class: "grow" }, h("input", { name: "text", required: true, minLength: 3, maxLength: 500, "aria-label": "What do you need?", placeholder: "Example: Photo of the medical report" })), askBtn);
  document.body.className = "daily";
  fill(view, h("main", { class: "wrap page", vars: { "padding-bottom": "6rem" } },
    h("div", { class: "row between mb" }, h("div", {}, h("h1", {}, owner ? "Your safe space" : "Shared with you"), h("p", { class: "muted" }, owner ? "Locked with your PIN. Press Esc or “Hide now” to go back to the ordinary page." : "You can read these and ask for more. You cannot change anything."))),
    h("div", { class: "card navy mb row between" }, h("div", {}, h("strong", {}, "You are not to blame, and you are not alone."), h("p", { class: "small" }, "All of these are free, day and night.")), h("div", { class: "row" }, [["112", "Emergency"], ["181", "Women"], ["7827170170", "NCW"]].map(([n, t]) => h("a", { class: "btn gold sm", href: `tel:${n}` }, icon("phone"), `${n} ${t}`)))),
    owner && open.length > 0 && h("section", { class: "card mb" }, h("h2", {}, "Your helper asked for"), h("ul", { class: "list" }, open.map((r) => h("li", { class: "row between" }, h("div", { class: "grow" }, r.text, h("p", { class: "small muted" }, `${r.from || "Helper"}, ${day(r.created_at)}`)), h("button", { class: "btn line sm", onclick: (e) => busy(e.currentTarget, () => act(`/requests/${r.id}`, { method: "PATCH" })) }, "Done"))))),
    h("div", { class: "grid side" }, h("div", { class: "stack" },
      h("section", { class: "card" }, h("div", { class: "row between mb" }, h("h2", {}, plural(data.items.length, "item")), data.items.length > 0 && h("button", { class: "btn line sm", onclick: (e) => busy(e.currentTarget, async () => { if (!(await confirmBox("Download everything?", "The file is not locked. Anyone using this device can open it until you delete it.", "Download", false))) return; const blob = await (await call("/export", { raw: true })).blob(); const u = URL.createObjectURL(blob); urls.add(u); h("a", { href: u, download: "files.zip" }).click(); }) }, icon("download"), "Download all")),
        data.items.length ? h("ul", { class: "list" }, data.items.map((i) => h("li", { class: "row between" }, h("div", { class: "row grow tight" }, h("span", { class: "ico" }, icon(i.mime.startsWith("image/") ? "image" : "file-text")), h("div", { class: "grow" }, h("strong", {}, i.name), h("p", { class: "small muted" }, `${stamp(i.created_at)} · ${size(i.size)}`), i.note && h("p", { class: "small" }, i.note))), h("div", { class: "row" }, h("button", { class: "btn line sm", onclick: (e) => busy(e.currentTarget, () => openItem(i)) }, "Open"), owner && h("button", { class: "btn quiet sm icon-only", "aria-label": `Delete ${i.name}`, onclick: async () => { if (await confirmBox("Delete this item?", "It cannot be brought back.")) act(`/items/${i.id}`, { method: "DELETE" }, "Deleted").catch((x) => toast(x.message, true)); } }, icon("trash-2")))))) : empty("lock", "Nothing saved yet", "Photos, recordings, messages and notes are saved with the date and time.")),
      owner && h("section", { class: "card" }, h("h2", {}, "Save a photo, recording or file"), h("div", { class: "field" }, h("label", { for: "fn" }, "What does it show? (optional)"), about), fileDrop({ accept: ".pdf,.png,.jpg,.jpeg,.webp,.txt,.docx,.mp4,.mov,.webm,.mp3,.m4a,.wav,.ogg,.opus", multiple: true, onfiles: async (files) => { const text = about.value; for (const f of files) { fill(status, note("", "upload", `Saving ${f.name}.`)); try { const form = new FormData(); form.append("file", f); form.append("note", text); await act("/items", { form }, "Saved"); } catch (x) { fill(status); toast(x.message, true); } } } }), status, h("p", { class: "small muted mt" }, "The original also stays in your phone's gallery. Keep it if that is safe. Delete it if someone checks your phone.")),
      health()), h("aside", { class: "stack" },
      owner && h("section", { class: "card" }, h("h2", {}, "Write a note"), noteForm),
      owner ? helpers() : h("section", { class: "card" }, h("h2", {}, "Ask for something"), data.requests.length > 0 && h("ul", { class: "small" }, data.requests.map((r) => h("li", {}, r.text, r.done ? " (done)" : ""))), askForm),
      owner && h("section", { class: "card sunk" }, h("h3", {}, "Your rights, in short"), h("ul", { class: "small" }, h("li", {}, "You can stay in the shared home. A court can order the other person to leave (Domestic Violence Act, s.17 and s.19)."), h("li", {}, "A Protection Officer helps you file, free. Call 181 to find yours."), h("li", {}, "Any police station must take a Zero FIR (BNSS s.173)."), h("li", {}, "Free legal aid is your right as a woman or child. Call 15100.")), link("https://nalsa.gov.in", "nalsa.gov.in")),
      owner && h("section", { class: "card" }, h("h3", {}, "Erase everything"), h("p", { class: "small" }, "Removes all items and codes. It cannot be undone."), h("button", { class: "btn red-line sm", onclick: async () => { if (await confirmBox("Erase everything?", "Every photo, note and code will be gone for good.", "Erase")) call("", { method: "DELETE" }).then(cover).catch((x) => toast(x.message, true)); } }, "Erase"))))),
  h("button", { class: "btn big d-hide", onclick: cover }, icon("eye-off"), "Hide now"));
}

// --- Leaving fast ---------------------------------------------------------------------------------
function touch() { clearTimeout(idle); idle = setTimeout(() => { if (token) cover(); }, 10 * 60000); }
addEventListener("keydown", (e) => { if (e.key === "Escape" && (token || $("dialog"))) { e.preventDefault(); cover(); } else touch(); }, true);
addEventListener("pointerdown", touch);
addEventListener("pageshow", (e) => { if (e.persisted) cover(); });
addEventListener("pagehide", () => { if (token) cover(); });
cover();
