"""Court Simulator: practise answering a judge and the other side's lawyer."""
from __future__ import annotations

import re

from app.services import ai
from app.services.kb import CITY_STATE, STATES
from app.services.textparse import find_amounts, find_dates, inr, nice

ROUNDS = 6
LEVELS = ("gentle", "standard", "tough")
TYPES = {  # key: (label, room, categories)
    "consumer": ("Consumer Commission", "consumer", ("consumer", "online_fraud")),
    "tenancy": ("Rent or deposit dispute", "civil", ("tenancy", "property")),
    "employment": ("Labour or wage dispute", "labour", ("employment",)),
    "money": ("Money recovery", "civil", ("money_recovery", "other")),
    "cheque": ("Cheque bounce", "criminal", ("cheque_bounce",)),
    "criminal": ("Criminal case: I am the victim or a witness", "criminal", ()),
    "accused": ("Criminal case: the case is against me", "criminal", ()),
    "sensitive": ("Harassment or violence (gentle)", "closed", ("domestic_violence", "workplace_harassment", "harassment"))}
COURTS = {"consumer": "District Consumer Commission", "tenancy": "Civil Court", "employment": "Labour Court", "money": "Civil Court", "cheque": "Magistrate's Court",
          "criminal": "Magistrate's Court", "accused": "Magistrate's Court", "sensitive": "Magistrate's Court (closed hearing)"}
LAWYERS = {"criminal": "Defence lawyer", "accused": "Public Prosecutor"}
NOTES = {"criminal": "In a real criminal case, the Public Prosecutor speaks for the State and will guide you. You can also have your own advocate.",
         "accused": "Do not face a real criminal case alone. Talk to an advocate before you answer anything in court. Free legal aid: call 15100. Do not type here anything you have not told your advocate."}

# The 3D scene follows the building style of the region. It is an impression, not a copy of a real court.
LOOKS = {"bombay": ("Maharashtra",), "calcutta": ("West Bengal",), "delhi": ("Delhi", "Chandigarh", "Haryana"), "madras": ("Tamil Nadu", "Puducherry"), "mysore": ("Karnataka",),
         "deccan": ("Telangana", "Andhra Pradesh"), "rajput": ("Rajasthan",), "awadh": ("Uttar Pradesh", "Bihar"), "gujarat": ("Gujarat", "Dadra and Nagar Haveli and Daman and Diu"),
         "coast": ("Kerala", "Goa", "Lakshadweep", "Andaman and Nicobar Islands"),
         "hills": ("Himachal Pradesh", "Uttarakhand", "Jammu and Kashmir", "Ladakh", "Sikkim", "Arunachal Pradesh", "Meghalaya", "Manipur", "Mizoram", "Nagaland")}
_NEAR_DELHI = ("noida", "ghaziabad")


def place(city: str) -> dict:
    """City, its state and the look of the 3D scene."""
    city = re.sub(r"[^\w\s.'()-]|\d|_", "", city).strip()[:60]
    state = CITY_STATE.get(city.lower()) or next((s for s in STATES if s.lower() == city.lower()), "")
    look = "delhi" if city.lower() in _NEAR_DELHI else next((k for k, states in LOOKS.items() if state in states), "general")
    return {"city": city, "state": state, "look": look}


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
    "cheque": (("lawyer", "That cheque was only security. No money was due when you put it in the bank.", "वह चेक केवल सुरक्षा के लिए था। जब आपने उसे बैंक में डाला, तब कोई पैसा बकाया नहीं था।", "ওই চেক শুধু জামানত হিসেবে দেওয়া হয়েছিল। ব্যাঙ্কে জমা দেওয়ার সময় কোনো টাকা বাকি ছিল না।",
                "Say what the money was for and when it became due. Show the loan paper or bill.", "बताएँ कि पैसा किस बात का था और कब देय हुआ। उधार का काग़ज़ या बिल दिखाएँ।", "টাকা কীসের জন্য ছিল ও কবে দেওয়ার কথা ছিল বলুন। ঋণের কাগজ বা বিল দেখান।"),
               ("judge", "On what date did the bank return the cheque, and when did you send your notice?", "बैंक ने चेक किस तारीख को लौटाया, और आपने नोटिस कब भेजा?", "ব্যাঙ্ক কোন তারিখে চেক ফেরত দিয়েছে, আর আপনি কবে নোটিস পাঠিয়েছেন?",
                "The written demand must go within 30 days of the bank's memo. Keep the memo and postal receipt ready.", "बैंक के मेमो के 30 दिन के भीतर लिखित माँग भेजनी होती है। मेमो और डाक रसीद तैयार रखें।", "ব্যাঙ্কের মেমোর ৩০ দিনের মধ্যে লিখিত দাবি পাঠাতে হয়। মেমো ও ডাকের রসিদ হাতে রাখুন।")),
    "sensitive": (("judge", "Take your time. You may ask for a break or for a closed hearing. Can you tell me what happened that day?", "आराम से बताइए। आप विराम या बंद कमरे में सुनवाई माँग सकते हैं। उस दिन क्या हुआ था?", "সময় নিন। আপনি বিরতি বা রুদ্ধদ্বার শুনানি চাইতে পারেন। সেদিন কী হয়েছিল বলবেন?", "Say only what you saw, heard and felt. You can stop at any time.", "वही कहें जो आपने देखा, सुना और महसूस किया। कभी भी रुक सकते हैं।", "যা দেখেছেন, শুনেছেন ও অনুভব করেছেন শুধু তাই বলুন। যে কোনও সময় থামতে পারেন।"),
                  ("lawyer", "You waited before reporting this. Why?", "आपने शिकायत करने में देर की। क्यों?", "আপনি অভিযোগ করতে দেরি করেছেন। কেন?", "Fear, shock or pressure are honest reasons. Say it plainly. Delay does not mean it did not happen.", "डर, सदमा या दबाव सच्चे कारण हैं। साफ़ कहें। देरी का मतलब यह नहीं कि घटना नहीं हुई।", "ভয়, আঘাত বা চাপ সৎ কারণ। সোজা বলুন। দেরি মানে ঘটনা ঘটেনি তা নয়।")),
}
# Criminal hearings follow their own order: six questions, the last one from the judge.
CRIMINAL = {
    "criminal": (
        ("judge", "You are speaking on oath now. Tell me only what you saw or know yourself. What happened, and on what date?", "अब आप शपथ पर बोल रहे हैं। केवल वही बताइए जो आपने ख़ुद देखा या जानते हैं। क्या हुआ और किस तारीख को?", "আপনি এখন শপথ নিয়ে বলছেন। শুধু যা নিজে দেখেছেন বা জানেন তা-ই বলুন। কী ঘটেছিল, কোন তারিখে?",
         "Say what you saw and heard. Do not guess. If you do not know, say so.", "जो देखा और सुना वही कहें। अंदाज़ा न लगाएँ। पता न हो तो साफ़ कहें।", "যা দেখেছেন ও শুনেছেন তা-ই বলুন। অনুমান করবেন না। না জানলে সেটাই বলুন।"),
        ("lawyer", "You were frightened and it was over quickly. You cannot be sure who it was, can you?", "आप डरे हुए थे और सब जल्दी हो गया। आप पक्का नहीं कह सकते कि वह कौन था, है न?", "আপনি ভয় পেয়েছিলেন, সব খুব তাড়াতাড়ি ঘটেছিল। কে ছিল, আপনি নিশ্চিত নন, তাই তো?",
         "Stay calm. Say how you knew the person: the light, the distance, the voice, or that you knew them before.", "शांत रहें। बताएँ कि कैसे पहचाना: रोशनी, दूरी, आवाज़ या पहले से जान-पहचान।", "শান্ত থাকুন। কীভাবে চিনলেন বলুন: আলো, দূরত্ব, গলার স্বর, বা আগে থেকে চেনা।"),
        ("judge", "When did you tell the police, and do you have a copy of the FIR?", "आपने पुलिस को कब बताया, और क्या आपके पास FIR की कॉपी है?", "আপনি পুলিশকে কবে জানিয়েছেন, আর FIR-এর কপি আছে কি?",
         "Give the date. If there was a delay, say why. The person who reports gets a free copy of the FIR.", "तारीख बताएँ। देरी हुई हो तो कारण बताएँ। रिपोर्ट करने वाले को FIR की मुफ़्त कॉपी मिलती है।", "তারিখ বলুন। দেরি হলে কারণ বলুন। যিনি অভিযোগ করেন তিনি FIR-এর বিনামূল্যে কপি পান।"),
        ("lawyer", "This detail is not in your police statement. You added it later, did you not?", "यह बात आपके पुलिस बयान में नहीं है। आपने इसे बाद में जोड़ा, है न?", "এই কথাটা আপনার পুলিশের বয়ানে নেই। পরে যোগ করেছেন, তাই না?",
         "If you told the police, say so. If you forgot, say so. Do not argue.", "पुलिस को बताया था तो कहें। भूल गए थे तो वह भी कहें। बहस न करें।", "পুলিশকে বলে থাকলে বলুন। ভুলে গেলে সেটাও বলুন। তর্ক করবেন না।"),
        ("judge", "Who else saw this, and what proof is there?", "और किसने यह देखा, और क्या सबूत है?", "আর কে এটা দেখেছেন, আর কী প্রমাণ আছে?",
         "Name the witnesses, photos, medical papers, messages or CCTV.", "गवाह, फ़ोटो, मेडिकल काग़ज़, मैसेज या CCTV का नाम लें।", "সাক্ষী, ছবি, চিকিৎসার কাগজ, মেসেজ বা CCTV-র কথা বলুন।"),
        ("judge", "Do you want to tell this court anything about your safety, or about the loss you suffered?", "क्या आप अपनी सुरक्षा या अपने नुकसान के बारे में अदालत को कुछ बताना चाहते हैं?", "আপনার নিরাপত্তা বা ক্ষতির বিষয়ে আদালতকে কিছু বলতে চান?",
         "You can ask for protection, and for compensation for your loss.", "आप सुरक्षा और नुकसान का मुआवज़ा माँग सकते हैं।", "আপনি সুরক্ষা ও ক্ষতিপূরণ চাইতে পারেন।")),
    "accused": (
        ("judge", "Have you received copies of the FIR, the police report and the witness statements?", "क्या आपको FIR, पुलिस रिपोर्ट और गवाहों के बयानों की कॉपी मिली है?", "আপনি কি FIR, পুলিশ রিপোর্ট ও সাক্ষীদের বয়ানের কপি পেয়েছেন?",
         "Say yes or no. You have a right to free copies before the trial starts.", "हाँ या नहीं कहें। मुक़दमा शुरू होने से पहले मुफ़्त कॉपी पाना आपका अधिकार है।", "হ্যাঁ বা না বলুন। বিচার শুরুর আগে বিনামূল্যে কপি পাওয়া আপনার অধিকার।"),
        ("lawyer", "We say you were near that place on that day. What do you say to that?", "हमारा कहना है कि उस दिन आप उस जगह के पास थे। इस पर आप क्या कहेंगे?", "আমরা বলছি, সেদিন আপনি ওই জায়গার কাছে ছিলেন। এ বিষয়ে কী বলবেন?",
         "You cannot be forced to speak against yourself. You can say: “My advocate will answer this.”", "आपको अपने ख़िलाफ़ बोलने के लिए मजबूर नहीं किया जा सकता। आप कह सकते हैं: “इसका जवाब मेरे वकील देंगे।”", "নিজের বিরুদ্ধে বলতে আপনাকে বাধ্য করা যায় না। বলতে পারেন: “এর উত্তর আমার উকিল দেবেন।”"),
        ("judge", "You are asking for bail. Where do you live and work, and will you come on every date?", "आप ज़मानत माँग रहे हैं। आप कहाँ रहते और काम करते हैं, और क्या हर तारीख पर आएँगे?", "আপনি জামিন চাইছেন। কোথায় থাকেন ও কাজ করেন, আর প্রতিটি তারিখে আসবেন?",
         "Show that you will not run away: home, family, work, and papers that prove them.", "दिखाएँ कि आप भागेंगे नहीं: घर, परिवार, काम और उनके काग़ज़।", "আপনি পালাবেন না তা দেখান: বাড়ি, পরিবার, কাজ ও তার কাগজ।"),
        ("lawyer", "We oppose bail. The accused may contact the witnesses or leave the city.", "हम ज़मानत का विरोध करते हैं। अभियुक्त गवाहों से संपर्क कर सकते हैं या शहर छोड़ सकते हैं।", "আমরা জামিনের বিরোধিতা করছি। অভিযুক্ত সাক্ষীদের সঙ্গে যোগাযোগ করতে বা শহর ছাড়তে পারেন।",
         "Offer to follow conditions: not contact witnesses, report to the police station, not travel without permission.", "शर्तें मानने की बात कहें: गवाहों से संपर्क नहीं, थाने में हाज़िरी, बिना अनुमति यात्रा नहीं।", "শর্ত মানবেন বলুন: সাক্ষীদের সঙ্গে যোগাযোগ নয়, থানায় হাজিরা, অনুমতি ছাড়া বাইরে যাওয়া নয়।"),
        ("judge", "This is the evidence against you. You may explain it. You are not on oath, and you may stay silent. What do you wish to say?", "यह आपके ख़िलाफ़ सबूत है। आप इसे समझा सकते हैं। आप शपथ पर नहीं हैं और चुप भी रह सकते हैं। आप क्या कहना चाहते हैं?", "এটা আপনার বিরুদ্ধে প্রমাণ। আপনি ব্যাখ্যা দিতে পারেন। আপনি শপথে নেই, চুপও থাকতে পারেন। কী বলতে চান?",
         "Talk to your advocate before this stage. What you say can be considered in the case. Silence is allowed.", "इस चरण से पहले अपने वकील से बात करें। आपकी बात मामले में देखी जा सकती है। चुप रहना भी ठीक है।", "এই ধাপের আগে উকিলের সঙ্গে কথা বলুন। আপনার কথা মামলায় বিবেচিত হতে পারে। চুপ থাকাও চলে।"),
        ("judge", "What are you asking this court for today?", "आज आप इस अदालत से क्या माँग रहे हैं?", "আজ আপনি এই আদালতের কাছে কী চাইছেন?",
         "Ask for one clear thing: bail, copies of papers, more time, or a free legal aid advocate.", "एक साफ़ बात माँगें: ज़मानत, काग़ज़ों की कॉपी, समय या मुफ़्त सरकारी वकील।", "একটি স্পষ্ট জিনিস চান: জামিন, কাগজের কপি, সময়, বা বিনামূল্যে সরকারি উকিল।"))}
OPEN_ACCUSED = {"en": "Please stand. Take a moment. Do you understand what the case against you is, and do you have an advocate?", "hi": "कृपया खड़े हो जाइए। आराम से। क्या आप समझते हैं कि आपके ख़िलाफ़ मामला क्या है, और क्या आपके वकील हैं?",
                "bn": "দয়া করে উঠে দাঁড়ান। সময় নিন। আপনার বিরুদ্ধে মামলাটা কী তা বোঝেন, আর আপনার উকিল আছেন?"}
CLOSE = ("judge", "I have heard enough for today. In one or two sentences, what order do you want from this court?", "आज के लिए इतना काफ़ी है। एक-दो वाक्यों में बताइए, आप अदालत से क्या आदेश चाहते हैं?", "আজকের জন্য যথেষ্ট শুনলাম। এক-দুই বাক্যে বলুন, আদালতের কাছে কী আদেশ চান?",
         "Ask for exact things: an amount, a date, or a specific action.", "ठीक-ठीक माँगें: राशि, तारीख या कोई ख़ास आदेश।", "নির্দিষ্ট করে চান: টাকার অঙ্ক, তারিখ বা নির্দিষ্ট নির্দেশ।")
DONE = {"en": "Thank you. The matter is reserved for orders. You may see your feedback now.", "hi": "धन्यवाद। आदेश सुरक्षित रखा जाता है। अब आप अपना फ़ीडबैक देख सकते हैं।", "bn": "ধন্যবাদ। আদেশ সংরক্ষিত রইল। এখন আপনার ফিডব্যাক দেখতে পারেন।"}


OPEN_TIP = {"en": "I am Nyaya. I will help you after each question. Say what happened first, then what you want.", "hi": "मैं न्याया हूँ। हर सवाल के बाद मैं आपकी मदद करूँगी। पहले बताइए क्या हुआ, फिर बताइए आप क्या चाहते हैं।",
            "bn": "আমি ন্যায়া। প্রতিটি প্রশ্নের পরে আমি আপনাকে সাহায্য করব। আগে বলুন কী হয়েছে, তারপর বলুন আপনি কী চান।"}
OPEN_TIP_ACCUSED = {"en": "I am Nyaya. I will help you after each question. You have the right to a lawyer. If you cannot pay, ask the court for free legal aid.", "hi": "मैं न्याया हूँ। हर सवाल के बाद मैं आपकी मदद करूँगी। वकील पाना आपका अधिकार है। पैसे न हों तो अदालत से मुफ़्त कानूनी सहायता माँगिए।",
                    "bn": "আমি ন্যায়া। প্রতিটি প্রশ্নের পরে আমি আপনাকে সাহায্য করব। উকিল পাওয়া আপনার অধিকার। টাকা না থাকলে আদালতের কাছে বিনা খরচে আইনি সহায়তা চান।"}


def _lang(language: str) -> int:
    return {"hi": 2, "bn": 3}.get(language, 1)


def opening(language: str, kind: str = "money", city: str = "", nervous: int | None = None) -> dict:
    """The first line. The city and the nervous level are kept with it, because the session has no fields of its own for them."""
    lines, tips = (OPEN_ACCUSED, OPEN_TIP_ACCUSED) if kind == "accused" else (OPEN, OPEN_TIP)
    return {"who": "judge", "text": lines.get(language, lines["en"]), "tip": tips.get(language, tips["en"]), "city": city, "nervous": nervous}


def _script(kind: str) -> list[tuple] | tuple[tuple, ...]:
    if kind in CRIMINAL:
        return CRIMINAL[kind]
    special = SPECIAL[kind]
    return [COMMON[0], special[0], COMMON[1], special[1], COMMON[2], CLOSE]


# What the judge or the lawyer says about the last answer, before the next question. Works without AI.
# key: (judge, lawyer) in english, hindi, bengali. {} is the date or the amount that the person gave.
REACTIONS = {
    "heat": (("Please speak with respect in this court.", "कृपया अदालत में सम्मान से बोलिए।", "দয়া করে আদালতে সম্মান রেখে কথা বলুন।"), ("Please answer without anger.", "कृपया बिना गुस्से के जवाब दीजिए।", "দয়া করে রাগ না করে উত্তর দিন।")),
    "silent": (("You may stay silent. That is your right.", "आप चुप रह सकते हैं। यह आपका अधिकार है।", "আপনি চুপ থাকতে পারেন। এটা আপনার অধিকার।"), ("You may stay silent. That is your right.", "आप चुप रह सकते हैं। यह आपका अधिकार है।", "আপনি চুপ থাকতে পারেন। এটা আপনার অধিকার।")),
    "forgot": (("That is all right. It is honest to say you do not remember.", "ठीक है। याद न हो तो यह कह देना ईमानदारी है।", "ঠিক আছে। মনে না থাকলে সেটা বলাই সৎ উত্তর।"), ("So you do not remember.", "तो आपको याद नहीं है।", "তাহলে আপনার মনে নেই।")),
    "repeat": (("You have said that already. Please listen to this question.", "यह आप पहले कह चुके हैं। कृपया यह सवाल सुनिए।", "এটা আপনি আগেই বলেছেন। দয়া করে এই প্রশ্নটা শুনুন।"), ("You have said that already.", "यह आप पहले कह चुके हैं।", "এটা আপনি আগেই বলেছেন।")),
    "long": (("Please keep your answers short.", "कृपया जवाब छोटा रखिए।", "দয়া করে উত্তর ছোট রাখুন।"), ("That was a long answer.", "यह बहुत लंबा जवाब था।", "এটা অনেক লম্বা উত্তর হল।")),
    "date": (("I have noted the date, {}.", "मैंने तारीख नोट कर ली है, {}।", "আমি তারিখটা লিখে নিয়েছি, {}।"), ("You say the date is {}.", "आप कहते हैं कि तारीख {} है।", "আপনি বলছেন তারিখটা {}।")),
    "amount": (("I have noted the amount, {}.", "मैंने राशि नोट कर ली है, {}।", "আমি টাকার অঙ্কটা লিখে নিয়েছি, {}।"), ("You say the amount is {}.", "आप कहते हैं कि राशि {} है।", "আপনি বলছেন টাকার অঙ্কটা {}।")),
    "proof": (("Keep that proof ready for the court.", "वह सबूत अदालत के लिए तैयार रखिए।", "ওই প্রমাণটা আদালতের জন্য তৈরি রাখুন।"), ("You say you have proof.", "आप कहते हैं कि आपके पास सबूत है।", "আপনি বলছেন আপনার কাছে প্রমাণ আছে।")),
    "short": (("Please answer in a full sentence.", "कृपया पूरे वाक्य में जवाब दीजिए।", "দয়া করে পুরো বাক্যে উত্তর দিন।"), ("That is a very short answer.", "यह बहुत छोटा जवाब है।", "এটা খুব ছোট উত্তর।")),
    "plain": (("All right.", "ठीक है।", "ঠিক আছে।"), ("I have heard your answer.", "मैंने आपका जवाब सुन लिया।", "আমি আপনার উত্তর শুনলাম।"))}
_FORGOT = r"(do not|don'?t|cannot|can'?t) (remember|recall)|not sure|याद नहीं|মনে নেই|মনে পড়ছে না"
_SILENT = r"\b(silent|silence|no answer|not (want to )?answer)\b|चुप|जवाब नहीं|চুপ|উত্তর দেব না|উত্তর দিতে চাই না"


def reaction(kind: str, who: str, language: str, answers: list[str]) -> str:
    """One short sentence that shows the person they were heard."""
    said, found = answers[-1], ""
    words, plain = len(said.split()), [" ".join(re.findall(r"\w+", a.lower())) for a in answers]
    if re.search(_HEAT, said, re.I):
        key = "heat"
    elif kind == "accused" and re.search(_SILENT, said, re.I):
        key = "silent"
    elif re.search(_FORGOT, said, re.I):
        key = "forgot"
    elif plain[-1] in plain[:-1]:
        key = "repeat"
    elif words > 90:
        key = "long"
    elif dates := find_dates(said):
        key, found = "date", nice(dates[0][1])
    elif amounts := find_amounts(said):
        key, found = "amount", inr(amounts[0])
    elif re.search(_EVIDENCE, said, re.I):
        key = "proof"
    else:
        key = "short" if words < 4 else "plain"
    if kind == "sensitive" and key not in ("date", "amount", "forgot", "proof"):
        key, who = "plain", "judge"  # never press a person who was hurt
    return REACTIONS[key][0 if who == "judge" else 1][_lang(language) - 1].format(found)


def next_turn(kind: str, level: str, language: str, summary: str, turns: list[dict]) -> dict:
    """The next line in court. AI when available, a written script otherwise."""
    answered = sum(t["who"] == "you" for t in turns)
    if answered > ROUNDS:
        return {"who": "judge", "text": DONE.get(language, DONE["en"]), "tip": "", "end": True}
    row = _script(kind)[answered - 1]
    scripted = {"who": row[0], "text": row[_lang(language)], "tip": row[_lang(language) + 3]}
    heard = {**scripted, "text": f"{reaction(kind, row[0], language, [t['text'] for t in turns if t['who'] == 'you'])} {scripted['text']}"}
    if answered == ROUNDS:
        return heard  # always end on "what order do you want"
    mood = {"gentle": "Be patient and kind; ask simple questions.", "standard": "Be fair and businesslike.",
            "tough": "The lawyer presses hard on gaps and contradictions. The judge is brisk."}["gentle" if kind == "sensitive" else level]
    if kind == "accused":
        mood += " The person is the accused. Never push them to confess. Respect the right to stay silent and to have an advocate."
    transcript = "\n".join(f"{t['who'].upper()}: {t['text']}" for t in turns[-10:])
    try:
        reply = ai.ask_json(
            f"You run a practice hearing in an Indian {TYPES[kind][0]} setting so an ordinary person can rehearse. {mood} "
            f"The next speaker is the {scripted['who'].upper()} ({'the judge' if scripted['who'] == 'judge' else LAWYERS.get(kind, 'the lawyer for the other side')}). "
            f"React to what the person just said, then ask ONE short question (under 45 words) in {ai.LANGUAGES.get(language, 'English')}. Never insult, shame or ask about sexual history. "
            'JSON: {"text": "the line spoken", "tip": "one short coaching tip for the person in the same language"}',
            f"CASE: {summary[:2500]}\n\nHEARING SO FAR:\n{transcript}", max_tokens=700)
        text = ai.clean(reply.get("text"), 600)
        if text:
            return {"who": scripted["who"], "text": text, "tip": ai.clean(reply.get("tip"), 300) or scripted["tip"]}
    except ai.AIUnavailable:
        pass
    return heard


_EVIDENCE = r"receipt|bill|invoice|agreement|contract|photo|video|screenshot|message|whatsapp|email|statement|letter|notice|report|witness|document|रसीद|बिल|एग्रीमेंट|फ़ोटो|फोटो|मैसेज|नोटिस|गवाह|दस्तावेज़|সাক্ষী|রসিদ|বিল|চুক্তি|ছবি|মেসেজ|নোটিস|নথি"
_HEAT = r"\b(liar|lying|cheat(er)?|idiot|stupid|shut up|fool|thief|bastard)\b|झूठा|चोर|মিথ্যাবাদী|চোর"
_ORDER = r"\b(refund|pay|return|compensation|order|direct|restore|protect(ion)?|interest|costs|bail|legal aid)\b|ज़मानत|सुरक्षा|জামিন|সুরক্ষা|वापस|मुआवज़ा|आदेश|ফেরত|ক্ষতিপূরণ|নির্দেশ"


def feedback(kind: str, language: str, summary: str, turns: list[dict]) -> dict:
    answers = [t["text"] for t in turns if t["who"] == "you"]
    text = " ".join(answers)
    words = [len(a.split()) for a in answers] or [0]
    average = sum(words) / len(words)
    repeats = len(answers) - len({" ".join(re.findall(r"\w+", a.lower())) for a in answers})
    evidence_hits = len(set(m.group(0).lower() for m in re.finditer(_EVIDENCE, text, re.I)))
    marks = [
        {"label": "Clear dates", "score": min(10, 3 + 3 * len(find_dates(text))), "note": "You gave dates the court can note." if len(find_dates(text)) > 1 else "You gave one date. Add the date of each step." if find_dates(text) else "Add exact dates. Judges write them down first."},
        {"label": "Evidence", "score": min(10, 2 + 3 * evidence_hits), "note": "You pointed to several documents." if evidence_hits > 1 else "You named one document. Add more, with their dates." if evidence_hits else "Name a document for each important point."},
        {"label": "Exact request", "score": min(10, (6 if re.search(_ORDER, text, re.I) else 2) + (3 if find_amounts(text) else 0)), "note": ("You said what you want." if find_amounts(text) else "You said what you want. If money is due, say the exact amount too.") if re.search(_ORDER, text, re.I) else "Ask for one exact order: an amount, a date or an action."},
        {"label": "Short answers", "score": 9 if 8 <= average <= 60 else 6 if average <= 100 else 3, "note": f"About {average:.0f} words per answer." + (" Try to keep it under 60." if average > 60 else " Add a little more detail." if average < 8 else " That is a good length.")},
        {"label": "Calm tone", "score": 3 if re.search(_HEAT, text, re.I) else 9, "note": "Avoid insults. Let the facts speak." if re.search(_HEAT, text, re.I) else "You stayed respectful."}]
    if kind == "accused":  # never teach an accused person that they must give dates and proof
        rights = bool(re.search(_SILENT + r"|lawyer|advocate|legal aid|वकील|कानूनी सहायता|উকিল|আইনি সহায়তা", text, re.I))
        marks = [{"label": "Your rights", "score": 9 if rights else 5, "note": "You used your right to stay silent or to have an advocate." if rights else "You may stay silent, and you may ask for your advocate before you answer."},
                 *[m for m in marks if m["label"] in ("Calm tone", "Short answers") and (m["label"] != "Short answers" or average > 60)]]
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
