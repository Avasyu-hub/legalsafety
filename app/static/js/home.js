import { $, add, api, busy, fill, h, icon, LANGS, me, meta, segment, toast } from "./lib.js";
import { micButton } from "./voice.js";

const TEXT = {
  en: { label: "What happened?", hint: "Example: I moved out of my flat in Pune on 5 June. My landlord has not returned my deposit of ₹50,000 and does not answer my calls.", go: "Show my next step", mic: "Speak", short: "Please write a little more, so we can help.", safe: "Private and encrypted. Delete it any time." },
  hi: { label: "क्या हुआ?", hint: "उदाहरण: मैंने 5 जून को पुणे का फ़्लैट खाली किया। मकान मालिक ने मेरे ₹50,000 की जमा राशि वापस नहीं की और फ़ोन नहीं उठाते।", go: "आगे क्या करें, दिखाएँ", mic: "बोलें", short: "कृपया थोड़ा और लिखें, ताकि हम मदद कर सकें।", safe: "निजी और एन्क्रिप्टेड। जब चाहें मिटाएँ।" },
  bn: { label: "কী হয়েছে?", hint: "যেমন: আমি ৫ জুন কলকাতার ফ্ল্যাট ছেড়েছি। বাড়িওয়ালা আমার ₹৫০,০০০ জামানত ফেরত দেননি, ফোনও ধরেন না।", go: "এরপর কী করব দেখান", mic: "বলুন", short: "আরেকটু লিখুন, যাতে আমরা সাহায্য করতে পারি।", safe: "গোপন ও এনক্রিপ্টেড। যখন খুশি মুছুন।" },
};
const KEY = "jp-draft";

async function mount(box) {
  let lang = localStorage.getItem("jp-lang") || "en";
  if (!TEXT[lang]) lang = "en";
  const label = h("label", { for: "story", class: "label" });
  const area = h("textarea", { id: "story", maxLength: 12000, rows: 6, oninput: () => sessionStorage.setItem(KEY, area.value) });
  area.value = sessionStorage.getItem(KEY) || "";
  const goText = h("span"), micSpot = h("span"), safe = h("span"), error = h("p", { class: "error-text", role: "alert", hidden: true });
  const go = h("button", { class: "btn gold big", type: "submit" }, goText, icon("arrow-right"));
  const form = h("form", { class: "intake", onsubmit: (e) => {
    e.preventDefault();
    error.hidden = area.value.trim().length >= 20;
    if (!error.hidden) { error.textContent = TEXT[lang].short; area.focus(); return; }
    busy(go, async () => {
      const made = await api("/api/cases", { body: { story: area.value.trim(), language: "auto" } });
      sessionStorage.removeItem(KEY);
      location.href = `/case/${made.id}#facts`;
      await new Promise(() => {}); // keep the spinner until the page changes
    });
  } }, label, area, error, h("div", { class: "row between" }, micSpot, go));
  const draw = () => {
    const t = TEXT[lang];
    label.textContent = t.label; area.placeholder = t.hint; goText.textContent = t.go; safe.textContent = t.safe; area.lang = lang;
    if (micSpot.firstChild) micSpot.firstChild.lastChild.textContent = t.mic;
  };
  fill(box, h("div", { class: "row between mb" }, segment(LANGS, lang, (v) => { lang = v; localStorage.setItem("jp-lang", v); draw(); }, "Language you will write in"), h("span", { class: "small muted row" }, icon("lock"), safe)), form);
  draw();

  const [user, info] = await Promise.all([me(), meta()]).catch(() => [null, null]);
  if (!user) return;
  const mic = await micButton({ language: () => lang, ontext: (said) => { area.value = `${area.value} ${said}`.trim(); sessionStorage.setItem(KEY, area.value); } });
  if (mic) { micSpot.append(mic); draw(); }
  if (user.features.ai) add(box, h("p", { class: "small muted mt" }, "An AI helps read your story. Phone numbers, emails, Aadhaar, PAN and card numbers are removed first. ", h("a", { href: "/privacy" }, "Privacy")));
  const about = info.categories.find((c) => c.key === new URLSearchParams(location.search).get("about"));
  if (about) add(box, h("p", { class: "small muted mt" }, `Topic: ${about.label}. ${about.blurb}`));
  if (about?.sensitive) toast("If someone checks your phone, use the private safe space under Tools instead.");
}

mount($("#intake"));

const film = $("#film");
if (film && !matchMedia("(prefers-reduced-motion: reduce)").matches) film.play().catch(() => {}); // plays once and rests on its last frame
