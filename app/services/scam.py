"""ScamShield: explainable scam checks for messages, links and screenshots."""
from __future__ import annotations

import re

from app.services import ai

# (pattern, points, what it means)
SIGNALS = (
    (r"\b(otp|one[- ]time password|cvv|upi pin|mpin|atm pin|net ?banking password)\b", 25, "Asks about an OTP, PIN or CVV. No bank, police officer or company ever needs these."),
    (r"digital(ly)? arrest|(cbi|ed|customs|narcotics|police|trai|cyber cell).{0,60}(arrest|warrant|case|parcel|video call|skype)|arrest warrant", 60, "Claims to be police or an agency threatening arrest. 'Digital arrest' does not exist in Indian law."),
    (r"\bkyc\b.{0,60}(expire|update|suspend|block|pending|verify)|(account|card|sim|number).{0,40}(block|suspend|deactivat|clos)", 25, "Says your account, card or SIM will be blocked. Pressure like this is the most common bank scam."),
    (r"(lottery|lucky draw|won|winner|prize|kbc).{0,60}(₹|rs|lakh|crore|gift|claim)|claim your (prize|reward|gift)", 35, "Says you won something. You cannot win a contest you did not enter."),
    (r"(registration|processing|joining|training|refundable|security) (fee|deposit|charge)|pay.{0,30}(to (get|receive|release|claim|start|join))", 25, "Asks you to pay first to receive a job, loan, prize or refund."),
    (r"(guaranteed|assured|fixed|double|risk[- ]free).{0,30}(return|profit|income|money)|(daily|weekly) (profit|income|earning)|\d{2,}% (daily|weekly|monthly|return)", 35, "Promises guaranteed or very high returns. SEBI rules do not allow this."),
    (r"work from home|part[- ]?time job|like (and|&) subscribe|(like|rate|review).{0,30}(youtube|videos?|hotels?|products?).{0,40}(earn|pay|₹|rs)|task.{0,20}(telegram|earn)", 25, "Easy money for small tasks. These start with small payments, then ask for deposits."),
    (r"anydesk|team ?viewer|quick ?support|rustdesk|screen ?shar|install.{0,20}(apk|app)|\.apk\b", 40, "Asks you to install an app or share your screen. That gives a stranger control of your phone."),
    (r"(scan|enter).{0,30}(qr|pin).{0,30}(receive|get|refund|credit)|collect request|receive (money|payment).{0,30}(scan|pin)", 60, "Asks you to scan a QR code or enter a PIN to receive money. A PIN is only ever used to pay."),
    (r"\b(urgent(ly)?|immediately|within \d+ ?(hours?|hrs?|minutes?|mins?)|last (chance|warning)|final notice|act now|today only|turant)\b", 12, "Creates urgency so that you act before you think."),
    (r"(do ?n[o']?t|never) (tell|inform|share|disclose).{0,30}(anyone|family|bank|police)|keep (this|it) (secret|confidential)", 30, "Tells you to keep it secret. Real officials never do."),
    (r"(electricity|power|gas).{0,50}(disconnect|cut).{0,60}(call|contact|tonight|update)", 35, "A fake utility disconnection message. Check only in your provider's official app."),
    (r"(pre-?approved|instant).{0,20}loan|loan.{0,30}(without documents|no documents|5 minutes)", 18, "Instant loan offer. Illegal loan apps often lead to blackmail."),
    (r"(new number|lost my phone|phone (is )?broken).{0,80}(send|transfer|need).{0,30}(money|rs|₹|help)", 35, "Someone claiming a new number and asking for money. Call the person on their old number first."),
    (r"ओटीपी|केवाईसी|लॉटरी|गिरफ्तार|खाता.{0,20}(बंद|ब्लॉक)|ওটিপি|কেওয়াইসি|লটারি|গ্রেফতার|অ্যাকাউন্ট.{0,20}(বন্ধ|ব্লক)", 30, "Uses common scam wording: OTP, KYC, lottery, arrest or a blocked account."),
)
BRANDS = {"sbi": ("sbi.co.in", "onlinesbi.sbi", "sbi.bank.in"), "hdfc": ("hdfcbank.com", "hdfc.bank.in"), "icici": ("icicibank.com", "icici.bank.in"), "axis": ("axisbank.com", "axis.bank.in"),
          "paytm": ("paytm.com",), "phonepe": ("phonepe.com",), "amazon": ("amazon.in", "amazon.com"), "flipkart": ("flipkart.com",), "indiapost": ("indiapost.gov.in",), "irctc": ("irctc.co.in",),
          "incometax": ("incometax.gov.in",), "aadhaar": ("uidai.gov.in",), "uidai": ("uidai.gov.in",), "epfo": ("epfindia.gov.in",), "echallan": ("parivahan.gov.in",), "parivahan": ("parivahan.gov.in",), "fastag": ("npci.org.in",)}
SHORTENERS = {"bit.ly", "tinyurl.com", "cutt.ly", "rb.gy", "is.gd", "t.ly", "shorturl.at", "goo.su", "rebrand.ly"}
RISKY_TLDS = (".xyz", ".top", ".click", ".icu", ".buzz", ".live", ".online", ".site", ".shop", ".vip", ".cc", ".tk", ".ml", ".ga", ".cf", ".loan", ".win", ".club")
_URL = re.compile(r"(?:https?://|www\.)[^\s<>\"']+|(?<![@\w.])(?:[a-z0-9-]+\.)+(?:com|in|net|org|xyz|top|click|icu|buzz|live|online|site|shop|vip|cc|tk|ml|ga|cf|loan|win|club|info|app|ly|gd|me)(?:/[^\s<>\"']*)?(?![\w.])", re.I)


def _host(url: str) -> str:
    host = re.sub(r"^https?://", "", url.strip(), flags=re.I).split("/")[0].split("?")[0]
    return host.split("@")[-1].split(":")[0].lower().removeprefix("www.").strip(".")


def check_links(text: str) -> list[dict]:
    """Looks only at the address. The link is never opened."""
    out = []
    for url in dict.fromkeys(m[0].rstrip(".,)!?") for m in _URL.finditer(text)):
        host, points, notes = _host(url), 0, []
        if not host:
            continue
        squashed = re.sub(r"[^a-z]", "", host.translate(str.maketrans("0135", "oies")))
        official = any(host == d or host.endswith("." + d) for domains in BRANDS.values() for d in domains)
        if not official:
            for brand, domains in BRANDS.items():
                hit = re.search(rf"(^|[.-]){brand}", host) if len(brand) <= 5 else brand in squashed
                if hit:
                    points += 45
                    notes.append(f"Uses the name “{brand.upper()}” but the real site is {domains[0]}.")
                    break
            if ".gov.in" in host and not host.endswith(".gov.in"):
                points += 50
                notes.append("Pretends to be a government site. Real ones end in .gov.in.")
            if host in SHORTENERS:
                points += 20
                notes.append("A shortened link that hides where it really goes.")
            if host.endswith(RISKY_TLDS):
                points += 20
                notes.append("Uses a cheap web ending often seen in scams.")
            if re.fullmatch(r"[\d.]+", host):
                points += 40
                notes.append("Uses a bare number instead of a website name.")
            if "xn--" in host:
                points += 40
                notes.append("Uses look-alike letters from another alphabet.")
            if url.lower().startswith("http://"):
                points += 8
                notes.append("Not a secure (https) link.")
            if host.count("-") >= 2:
                points += 10
                notes.append("Has several hyphens, common in fake sites.")
            if "@" in url.split("//")[-1].split("/")[0]:
                points += 40
                notes.append("Hides the real address after an @ sign.")
        out.append({"url": url[:200], "host": host, "points": points, "official": official, "notes": notes or (["Matches a known official address."] if official else ["Nothing suspicious in the address itself. That does not prove it is safe."])})
    return out[:10]


def check(text: str) -> dict:
    found = [{"points": pts, "text": msg} for pattern, pts, msg in SIGNALS if re.search(pattern, text, re.I | re.S)]
    links = check_links(text)
    # A genuine OTP message tells you not to share it.
    if re.search(r"(do not|don't|never) share.{0,30}(otp|pin|code)|(otp|pin|code).{0,60}(do not|don't|never) share", text, re.I) and not any(link["points"] for link in links):
        found = [f for f in found if "OTP" not in f["text"] and "secret" not in f["text"]]
    score = min(100, sum(f["points"] for f in found) + max((link["points"] for link in links), default=0))
    method, note = "rules", ""
    try:
        reply = ai.ask_json("Judge whether this message received by someone in India is a scam. Consider common Indian scams. "
                            'JSON: {"risk": 0-100, "reasons": ["short plain reason"], "scam_type": "short name or empty"}', text[:6000], max_tokens=900)
        risk = reply.get("risk")
        if isinstance(risk, (int, float)) and not isinstance(risk, bool):
            method = "rules+ai"
            score = round(max(score, .5 * score + .5 * min(100, max(0, risk))))  # AI may raise the alarm, never silence a rule
            note = ai.clean(reply.get("scam_type"), 80)
            for reason in (reply.get("reasons") or [])[:4]:
                if reason := ai.clean(reason, 220):
                    found.append({"points": 0, "text": reason})
    except ai.AIUnavailable:
        pass
    level = "high" if score >= 55 else "medium" if score >= 25 else "low"
    return {"score": score, "level": level, "type": note, "signals": found, "links": links, "method": method,
            "title": {"high": "Very likely a scam", "medium": "Be careful: this has warning signs", "low": "No common warning signs found"}[level],
            "advice": {"high": ["Do not reply, click, pay or share any code.", "Block the sender and report it on Chakshu (sancharsaathi.gov.in).", "If you already paid or shared details, call 1930 now and tell your bank."],
                       "medium": ["Do not use any link or number in the message.", "Contact the company through its official app or the number on your card.", "Ask someone you trust before paying."],
                       "low": ["This check cannot prove a message is safe.", "Verify the sender yourself before you pay or share anything."]}[level]}
