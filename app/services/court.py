"""Court Simulator: practise answering a judge and the other side's lawyer."""
from __future__ import annotations

import re

from app.services import ai
from app.services.textparse import find_amounts, find_dates

ROUNDS = 6
LEVELS = ("gentle", "standard", "tough")
TYPES = {  # key: (label, scene, categories)
    "consumer": ("Consumer Commission", "consumer-court", ("consumer", "online_fraud")),
    "tenancy": ("Rent or deposit dispute", "property-court", ("tenancy", "property")),
    "employment": ("Labour or wage dispute", "civil-court", ("employment",)),
    "money": ("Money recovery or cheque bounce", "civil-court", ("money_recovery", "cheque_bounce", "other")),
    "sensitive": ("Harassment or violence (gentle)", "criminal-court", ("domestic_violence", "workplace_harassment", "harassment"))}


def type_for(category: str) -> str:
    return next((k for k, (_, _, cats) in TYPES.items() if category in cats), "money")


OPEN = {"en": "Good morning. Please be comfortable and speak slowly. Tell this court, in your own words, what your complaint is and what you want.",
        "hi": "सुप्रभात। आराम से और धीरे-धीरे बोलिए। अपने शब्दों में बताइए कि आपकी शिकायत क्या है और आप क्या चाहते हैं।",
        "bn": "সুপ্রভাত। শান্ত হয়ে ধীরে ধীরে বলুন। নিজের ভাষায় বলুন আপনার অভিযোগ কী এবং আপনি কী চান।"}

# (speaker, english, hindi, bengali, coach tip in english, hindi, bengali)
COMMON = (
    ("judge", "When exactly did this happen? Give me the dates in order.", "यह ठीक कब हुआ? तारीखें क्रम से बताइए।", "এটা ঠিক কবে ঘটেছিল? তারিখগুলো পরপর বলুন।",
     "Start with the first date and move forward. If you do not remember a date, say so.", "पहली तारीख से शुरू करें। तारीख याद न हो तो साफ़ कहें।", "প্রথম তারিখ থেকে শুরু করুন। মনে না থাকলে সেটাই বলুন।"),
    ("judge", "What document do you have to support that?", "इसके समर्थन में आपके पास कौन-सा दस्तावेज़ है?", "এর সমর্থনে আপনার কাছে কী নথি আছে?",
     "Name the document, its date, and what it shows. Point to it in your file.", "दस्तावेज़ का नाम, तारीख और वह क्या साबित करता है, बताएँ।", "নথির নাম, তারিখ এবং সেটি কী প্রমাণ করে বলুন।"),
    ("lawyer", "You never told my client about this problem before coming here, did you?", "यहाँ आने से पहले आपने मेरे मुवक्किल को कभी बताया ही नहीं, है न?", "এখানে আসার আগে আপনি আমার মক্কেলকে কখনও জানাননি, তাই না?",
     "Stay calm. Say how and when you told them: message, email or notice.", "शांत रहें। बताएँ कि कब और कैसे सूचना दी।", "শান্ত থাকুন। কবে ও কীভাবে জানিয়েছিলেন বলুন।"),
)
SPECIAL = {
    "consumer": (("lawyer", "The product was fine when we sent it. You damaged it yourself.", "सामान भेजते समय ठीक था। आपने ही उसे ख़राब किया।", "পাঠানোর সময় জিনিসটি ঠিক ছিল। আপনিই নষ্ট করেছেন।", "Do not argue. Say when you noticed the defect and point to your photo or service report.", "बहस न करें। बताएँ कि ख़राबी कब दिखी और फ़ोटो या रिपोर्ट दिखाएँ।", "তর্ক করবেন না। ত্রুটি কবে দেখলেন বলুন, ছবি বা রিপোর্ট দেখান।"),
                 ("judge", "How did you arrive at the compensation you are asking for?", "आप जो मुआवज़ा माँग रहे हैं, वह कैसे तय किया?", "আপনি যে ক্ষতিপূরণ চাইছেন তা কীভাবে হিসাব করলেন?", "Separate it: price paid, extra costs, and a modest sum for harassment.", "अलग-अलग बताएँ: चुकाई कीमत, अतिरिक्त ख़र्च और परेशानी के लिए उचित राशि।", "আলাদা করে বলুন: দেওয়া দাম, বাড়তি খরচ, হয়রানির জন্য যুক্তিসঙ্গত টাকা।")),
    "tenancy": (("lawyer", "You left the flat badly damaged. The deposit only covered the repairs.", "आपने फ़्लैट बुरी हालत में छोड़ा। जमा राशि मरम्मत में ही लग गई।", "আপনি ফ্ল্যাট খুব খারাপ অবস্থায় ছেড়েছেন। জামানত মেরামতেই খরচ হয়েছে।", "Point to your move-out photos and ask for the repair bills.", "घर छोड़ते समय की फ़ोटो दिखाएँ और मरम्मत के बिल माँगें।", "বাড়ি ছাড়ার সময়ের ছবি দেখান এবং মেরামতের বিল চান।"),
                ("judge", "What does your agreement say about the deposit and the notice period?", "आपके एग्रीमेंट में जमा राशि और नोटिस अवधि के बारे में क्या लिखा है?", "চুক্তিতে জামানত ও নোটিসের সময় সম্পর্কে কী লেখা আছে?", "Give the clause and the amount. If it was only spoken, say so and point to payment proof.", "धारा और राशि बताएँ। मौखिक था तो कहें और भुगतान का सबूत दिखाएँ।", "ধারা ও টাকার অঙ্ক বলুন। মৌখিক হলে বলুন এবং পেমেন্টের প্রমাণ দেখান।")),
    "employment": (("lawyer", "You left without finishing your notice period. Nothing is due to you.", "आपने नोटिस अवधि पूरी किए बिना नौकरी छोड़ी। आपका कुछ बकाया नहीं है।", "আপনি নোটিস পিরিয়ড শেষ না করেই চলে গেছেন। আপনার কিছু পাওনা নেই।", "Separate the two things: wages for days worked are still due.", "दोनों बातें अलग रखें: काम किए दिनों का वेतन देना ही होगा।", "দুটি বিষয় আলাদা রাখুন: কাজ করা দিনের বেতন তবু পাওনা।"),
                   ("judge", "How much is unpaid, and for which months?", "कितना बकाया है और किन महीनों का?", "কত টাকা বাকি এবং কোন কোন মাসের?", "Give a month-by-month total. Bring it on one page.", "महीनेवार हिसाब दें। एक पन्ने पर लिखकर लाएँ।", "মাস ধরে হিসাব দিন। এক পাতায় লিখে আনুন।")),
    "money": (("lawyer", "This was a gift, not a loan. There is no written agreement.", "यह उपहार था, उधार नहीं। कोई लिखित समझौता नहीं है।", "এটা উপহার ছিল, ধার নয়। কোনও লিখিত চুক্তি নেই।", "Point to a message where they promised to pay back, or a part payment.", "वह संदेश दिखाएँ जिसमें लौटाने की बात हो, या आंशिक भुगतान।", "ফেরত দেওয়ার কথা লেখা মেসেজ বা আংশিক পেমেন্ট দেখান।"),
              ("judge", "On what date did the money become due, and have you demanded it in writing?", "पैसा किस तारीख को देय हुआ, और क्या आपने लिखित माँग की?", "টাকা কোন তারিখে পাওনা হয়েছিল, লিখিতভাবে চেয়েছিলেন?", "Give the due date and the date of your notice.", "देय तारीख और नोटिस की तारीख बताएँ।", "পাওনার তারিখ এবং নোটিসের তারিখ বলুন।")),
    "sensitive": (("judge", "Take your time. You may ask for a break or for a closed hearing. Can you tell me what happened that day?", "आराम से बताइए। आप विराम या बंद कमरे में सुनवाई माँग सकते हैं। उस दिन क्या हुआ था?", "সময় নিন। আপনি বিরতি বা রুদ্ধদ্বার শুনানি চাইতে পারেন। সেদিন কী হয়েছিল বলবেন?", "Say only what you saw, heard and felt. You can stop at any time.", "वही कहें जो आपने देखा, सुना और महसूस किया। कभी भी रुक सकते हैं।", "যা দেখেছেন, শুনেছেন ও অনুভব করেছেন শুধু তাই বলুন। যে কোনও সময় থামতে পারেন।"),
                  ("lawyer", "You waited before reporting this. Why?", "आपने शिकायत करने में देर की। क्यों?", "আপনি অভিযোগ করতে দেরি করেছেন। কেন?", "Fear, shock or pressure are honest reasons. Say it plainly. Delay does not mean it did not happen.", "डर, सदमा या दबाव सच्चे कारण हैं। साफ़ कहें। देरी का मतलब यह नहीं कि घटना नहीं हुई।", "ভয়, আঘাত বা চাপ সৎ কারণ। সোজা বলুন। দেরি মানে ঘটনা ঘটেনি তা নয়।")),
}
CLOSE = ("judge", "I have heard enough for today. In one or two sentences, what order do you want from this court?", "आज के लिए इतना काफ़ी है। एक-दो वाक्यों में बताइए, आप अदालत से क्या आदेश चाहते हैं?", "আজকের জন্য যথেষ্ট শুনলাম। এক-দুই বাক্যে বলুন, আদালতের কাছে কী আদেশ চান?",
         "Ask for exact things: an amount, a date, or a specific action.", "ठीक-ठीक माँगें: राशि, तारीख या कोई ख़ास आदेश।", "নির্দিষ্ট করে চান: টাকার অঙ্ক, তারিখ বা নির্দিষ্ট নির্দেশ।")
DONE = {"en": "Thank you. The matter is reserved for orders. You may see your feedback now.", "hi": "धन्यवाद। आदेश सुरक्षित रखा जाता है। अब आप अपना फ़ीडबैक देख सकते हैं।", "bn": "ধন্যবাদ। আদেশ সংরক্ষিত রইল। এখন আপনার ফিডব্যাক দেখতে পারেন।"}


def _lang(language: str) -> int:
    return {"hi": 2, "bn": 3}.get(language, 1)


def opening(language: str) -> dict:
    return {"who": "judge", "text": OPEN.get(language, OPEN["en"]), "tip": ""}


def _script(kind: str) -> list[tuple]:
    special = SPECIAL[kind]
    return [COMMON[0], special[0], COMMON[1], special[1], COMMON[2], CLOSE]


def next_turn(kind: str, level: str, language: str, summary: str, turns: list[dict]) -> dict:
    """The next line in court. AI when available, a written script otherwise."""
    answered = sum(t["who"] == "you" for t in turns)
    if answered > ROUNDS:
        return {"who": "judge", "text": DONE.get(language, DONE["en"]), "tip": "", "end": True}
    row = _script(kind)[answered - 1]
    scripted = {"who": row[0], "text": row[_lang(language)], "tip": row[_lang(language) + 3]}
    if answered == ROUNDS:
        return scripted  # always end on "what order do you want"
    mood = {"gentle": "Be patient and kind; ask simple questions.", "standard": "Be fair and businesslike.",
            "tough": "The lawyer presses hard on gaps and contradictions. The judge is brisk."}["gentle" if kind == "sensitive" else level]
    transcript = "\n".join(f"{t['who'].upper()}: {t['text']}" for t in turns[-10:])
    try:
        reply = ai.ask_json(
            f"You run a practice hearing in an Indian {TYPES[kind][0]} setting so an ordinary person can rehearse. {mood} "
            f"The next speaker is the {scripted['who'].upper()} ({'the judge' if scripted['who'] == 'judge' else 'the lawyer for the other side'}). "
            f"React to what the person just said, then ask ONE short question (under 45 words) in {ai.LANGUAGES.get(language, 'English')}. Never insult, shame or ask about sexual history. "
            'JSON: {"text": "the line spoken", "tip": "one short coaching tip for the person in the same language"}',
            f"CASE: {summary[:2500]}\n\nHEARING SO FAR:\n{transcript}", max_tokens=700)
        text = ai.clean(reply.get("text"), 600)
        if text:
            return {"who": scripted["who"], "text": text, "tip": ai.clean(reply.get("tip"), 300) or scripted["tip"]}
    except ai.AIUnavailable:
        pass
    return scripted


_EVIDENCE = r"receipt|bill|invoice|agreement|contract|photo|video|screenshot|message|whatsapp|email|statement|letter|notice|report|witness|document|रसीद|बिल|एग्रीमेंट|फ़ोटो|फोटो|मैसेज|नोटिस|गवाह|दस्तावेज़|সাক্ষী|রসিদ|বিল|চুক্তি|ছবি|মেসেজ|নোটিস|নথি"
_HEAT = r"\b(liar|lying|cheat(er)?|idiot|stupid|shut up|fool|thief|bastard)\b|झूठा|चोर|মিথ্যাবাদী|চোর"
_ORDER = r"\b(refund|pay|return|compensation|order|direct|restore|protect|interest|costs)\b|वापस|मुआवज़ा|आदेश|ফেরত|ক্ষতিপূরণ|নির্দেশ"


def feedback(kind: str, language: str, summary: str, turns: list[dict]) -> dict:
    answers = [t["text"] for t in turns if t["who"] == "you"]
    text = " ".join(answers)
    words = [len(a.split()) for a in answers] or [0]
    average = sum(words) / len(words)
    repeats = len(answers) - len({" ".join(re.findall(r"\w+", a.lower())) for a in answers})
    evidence_hits = len(set(m.group(0).lower() for m in re.finditer(_EVIDENCE, text, re.I)))
    marks = [
        {"label": "Clear dates", "score": min(10, 3 + 3 * len(find_dates(text))), "note": "You gave dates the court can note." if find_dates(text) else "Add exact dates. Judges write them down first."},
        {"label": "Evidence", "score": min(10, 2 + 3 * evidence_hits), "note": "You pointed to several documents." if evidence_hits > 1 else "You named one document. Add more, with their dates." if evidence_hits else "Name a document for each important point."},
        {"label": "Exact request", "score": min(10, (6 if re.search(_ORDER, text, re.I) else 2) + (3 if find_amounts(text) else 0)), "note": "You said what you want." if re.search(_ORDER, text, re.I) else "Ask for one exact order: an amount, a date or an action."},
        {"label": "Short answers", "score": 9 if 8 <= average <= 60 else 6 if average <= 100 else 3, "note": f"About {average:.0f} words per answer." + (" Try to keep it under 60." if average > 60 else " Add a little more detail." if average < 8 else " That is a good length.")},
        {"label": "Calm tone", "score": 3 if re.search(_HEAT, text, re.I) else 9, "note": "Avoid insults. Let the facts speak." if re.search(_HEAT, text, re.I) else "You stayed respectful."}]
    if repeats:
        # The same words again do not answer a new question, so they cannot earn a good score.
        marks.insert(0, {"label": "Answered each question", "score": max(1, 9 - 8 * repeats // max(1, len(answers) - 1)), "note": f"You gave the same answer {repeats + 1} times. Listen to each question and answer that one."})
    result = {"marks": marks, "overall": round(sum(m["score"] for m in marks) * 10 / len(marks) * (1 - 0.5 * repeats / len(answers)) if answers else 0), "strengths": [m["note"] for m in marks if m["score"] >= 7], "improve": [m["note"] for m in marks if m["score"] < 7], "opening": "", "method": "rules"}
    try:
        reply = ai.ask_json(f"Coach a person after a practice court hearing in India. Be kind, specific and honest. Write in {ai.LANGUAGES.get(language, 'English')}. "
                            'JSON: {"strengths": ["max 3"], "improve": ["max 4, each quoting or naming the answer to fix"], "opening": "a 60-90 word opening statement they can practise, using only facts given"}',
                            f"CASE: {summary[:2500]}\n\nHEARING:\n" + "\n".join(f"{t['who'].upper()}: {t['text']}" for t in turns), max_tokens=1400)
        for key, cap in (("strengths", 3), ("improve", 4)):
            items = [c for i in reply.get(key) or [] if (c := ai.clean(i, 300))][:cap] if isinstance(reply.get(key), list) else []
            if items:
                result[key] = items
        result.update(opening=ai.clean(reply.get("opening"), 900), method="rules+ai")
    except ai.AIUnavailable:
        pass
    return result
