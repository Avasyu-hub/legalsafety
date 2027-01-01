// Words for the tour, the call of the case, and the pause. [who, text] in the language of the hearing.
const T = {
  en: {
    judge: "This is the judge. The judge listens to both sides and then decides. Look here when you answer.",
    bench: "These are the president and two members. They listen to both sides and then decide. Look here when you answer.",
    lawyer: "This lawyer speaks for the other side and may ask hard questions. That is their job. It is not about you as a person.",
    clerk: "This is the court staff. They keep the papers and call the cases.",
    dock: "The accused person stands here. You speak to the judge, not to them.",
    wide: "This is your place. Stand here, speak slowly, and take your time.",
    nyaya: "And I am Nyaya. I help you after each question. Press “I need a moment” any time you want to stop.",
    call: "Next case, please. Both sides may come forward.",
    calm: "Stop here for a moment. Nothing is late. Breathe with the circle. In a real court you may also say: Sir, please give me a moment.",
    inhale: "Breathe in", exhale: "Breathe out", ready: "I am ready" },
  hi: {
    judge: "ये जज हैं। जज दोनों पक्षों को सुनते हैं और फिर फ़ैसला करते हैं। जवाब देते समय इनकी ओर देखिए।",
    bench: "ये अध्यक्ष और दो सदस्य हैं। ये दोनों पक्षों को सुनते हैं और फिर फ़ैसला करते हैं। जवाब देते समय इनकी ओर देखिए।",
    lawyer: "यह वकील दूसरे पक्ष की ओर से बोलता है और मुश्किल सवाल पूछ सकता है। यह उनका काम है। यह आपके बारे में निजी बात नहीं है।",
    clerk: "ये अदालत के कर्मचारी हैं। ये कागज़ रखते हैं और मामलों को पुकारते हैं।",
    dock: "आरोपी यहाँ खड़ा होता है। आपको जज से बात करनी है, उससे नहीं।",
    wide: "यह आपकी जगह है। यहाँ खड़े होइए, धीरे बोलिए और आराम से समय लीजिए।",
    nyaya: "और मैं न्याया हूँ। हर सवाल के बाद मैं आपकी मदद करूँगी। रुकना हो तो कभी भी “मुझे थोड़ा समय चाहिए” दबाइए।",
    call: "अगला मामला। दोनों पक्ष आगे आइए।",
    calm: "थोड़ा रुकिए। कोई जल्दी नहीं है। गोले के साथ साँस लीजिए। असली अदालत में भी आप कह सकते हैं: सर, कृपया मुझे थोड़ा समय दीजिए।",
    inhale: "साँस लीजिए", exhale: "साँस छोड़िए", ready: "मैं तैयार हूँ" },
  bn: {
    judge: "ইনি বিচারক। বিচারক দুই পক্ষের কথা শোনেন, তারপর সিদ্ধান্ত নেন। উত্তর দেওয়ার সময় এঁর দিকে তাকান।",
    bench: "এঁরা সভাপতি ও দুই সদস্য। এঁরা দুই পক্ষের কথা শোনেন, তারপর সিদ্ধান্ত নেন। উত্তর দেওয়ার সময় এঁদের দিকে তাকান।",
    lawyer: "এই উকিল অন্য পক্ষের হয়ে কথা বলেন আর কঠিন প্রশ্ন করতে পারেন। এটা ওঁর কাজ। এটা আপনার প্রতি ব্যক্তিগত কিছু নয়।",
    clerk: "এঁরা আদালতের কর্মী। এঁরা কাগজ রাখেন আর মামলা ডাকেন।",
    dock: "অভিযুক্ত এখানে দাঁড়ান। আপনি বিচারকের সঙ্গে কথা বলবেন, ওঁর সঙ্গে নয়।",
    wide: "এটা আপনার জায়গা। এখানে দাঁড়ান, ধীরে বলুন, সময় নিন।",
    nyaya: "আর আমি ন্যায়া। প্রতিটি প্রশ্নের পরে আমি আপনাকে সাহায্য করব। থামতে চাইলে যেকোনো সময় “আমার একটু সময় চাই” চাপুন।",
    call: "পরের মামলা। দুই পক্ষ সামনে আসুন।",
    calm: "একটু থামুন। কোনো তাড়া নেই। বৃত্তের সঙ্গে শ্বাস নিন। আসল আদালতেও বলতে পারেন: স্যার, দয়া করে আমাকে একটু সময় দিন।",
    inhale: "শ্বাস নিন", exhale: "শ্বাস ছাড়ুন", ready: "আমি তৈরি" } };
export const words = (language) => T[language] || T.en;
export const PAUSE = { en: "I need a moment", hi: "मुझे थोड़ा समय चाहिए", bn: "আমার একটু সময় চাই" };

/** The people in this room, one by one. */
export function tour(s) {
  const t = words(s.language), dock = s.room === "criminal" && s.kind !== "accused";
  return [["judge", s.room === "consumer" ? t.bench : t.judge], ["lawyer", t.lawyer], s.room !== "closed" && ["clerk", t.clerk], dock && ["dock", t.dock], ["wide", t.wide], ["nyaya", t.nyaya]].filter(Boolean);
}

/** A slow breathing circle: four seconds in, six seconds out. */
export function breathing(el, label, language) {
  const t = words(language); let on = true, timer = 0;
  const step = (inhale) => { if (!on) return; el.classList.toggle("in", inhale); label.textContent = inhale ? t.inhale : t.exhale; timer = setTimeout(() => step(!inhale), inhale ? 4000 : 6000); };
  timer = setTimeout(() => step(true), 60);
  return () => { on = false; clearTimeout(timer); };
}
