"""Reading dates, rupee amounts, places and people out of everyday text, without AI."""
from __future__ import annotations

import re
from datetime import date, timedelta

from app.services.kb import CATEGORIES, CITY_STATE, STATES

MONTHS = {m: i for i, names in enumerate((
    ("january", "jan", "जनवरी", "জানুয়ারি"), ("february", "feb", "फरवरी", "ফেব্রুয়ারি"), ("march", "mar", "मार्च", "মার্চ"),
    ("april", "apr", "अप्रैल", "এপ্রিল"), ("may", "मई", "মে"), ("june", "jun", "जून", "জুন"), ("july", "jul", "जुलाई", "জুলাই"),
    ("august", "aug", "अगस्त", "আগস্ট"), ("september", "sept", "sep", "सितंबर", "সেপ্টেম্বর"), ("october", "oct", "अक्टूबर", "অক্টোবর"),
    ("november", "nov", "नवंबर", "নভেম্বর"), ("december", "dec", "दिसंबर", "ডিসেম্বর")), start=1) for m in names}
_MONTH = "(" + "|".join(sorted(MONTHS, key=len, reverse=True)) + ")"
_B, _E = r"(?<![\w])", r"(?![\w])"

_DIGITS = str.maketrans("०१२३४५६७८९০১২৩৪৫৬৭৮৯", "01234567890123456789")
_UNITS = {"k": 1e3, "thousand": 1e3, "hazar": 1e3, "hazaar": 1e3, "हजार": 1e3, "हज़ार": 1e3, "হাজার": 1e3,
          "lakh": 1e5, "lakhs": 1e5, "lac": 1e5, "lacs": 1e5, "लाख": 1e5, "লাখ": 1e5,
          "crore": 1e7, "crores": 1e7, "cr": 1e7, "करोड़": 1e7, "কোটি": 1e7}
_UNIT = "(" + "|".join(sorted(_UNITS, key=len, reverse=True)) + ")"
_NUM = r"(\d[\d,]*(?:\.\d+)?)"


def normalise(text: str) -> str:
    return (text or "").translate(_DIGITS)


def find_amounts(text: str) -> list[float]:
    """Rupee amounts in reading order. A bare number only counts with ₹/Rs, 'rupees' or a unit word."""
    text = normalise(text)
    found: list[tuple[int, float]] = []
    patterns = (
        rf"(?:₹|(?<![a-z])rs\.?|(?<![a-z])inr)\s*{_NUM}\s*(?:{_UNIT}{_E})?",
        rf"{_B}{_NUM}\s*{_UNIT}{_E}",
        rf"{_B}{_NUM}\s*()(?:/-|rupees|rupaye|rupay|रुपये|रुपए|টাকা)")
    taken: list[tuple[int, int]] = []
    for pattern in patterns:
        for m in re.finditer(pattern, text, re.IGNORECASE):
            if any(a < m.end() and m.start() < b for a, b in taken):
                continue
            try:
                value = float(m.group(1).replace(",", "")) * _UNITS.get((m.group(2) or "").lower(), 1)
            except ValueError:
                continue
            if 1 <= value <= 1e11:
                found.append((m.start(), round(value, 2)))
                taken.append(m.span())
    return [value for _, value in sorted(found)]


def _safe(y: int, m: int, d: int) -> date | None:
    if y < 100:
        y += 2000
    try:
        day = date(y, m, d)
    except ValueError:
        return None
    return day if 1950 <= y <= 2100 else None


def find_dates(text: str, today: date | None = None) -> list[tuple[int, date, str]]:
    """(position, date, matched text). Indian day-first order is assumed."""
    today = today or date.today()
    text = normalise(text)
    out: list[tuple[int, date, str]] = []
    taken: list[tuple[int, int]] = []

    def add(m: re.Match, day: date | None) -> None:
        if day and not any(a < m.end() and m.start() < b for a, b in taken):
            out.append((m.start(), day, m.group(0).strip()))
            taken.append(m.span())

    def guess_year(month: int, d: int) -> date | None:
        day = _safe(today.year, month, d)
        return _safe(today.year - 1, month, d) if day and day > today + timedelta(days=60) else day

    for m in re.finditer(rf"{_B}(20\d\d)-(\d\d?)-(\d\d?){_E}", text):
        add(m, _safe(int(m[1]), int(m[2]), int(m[3])))
    for m in re.finditer(rf"{_B}(\d\d?)[/.\-](\d\d?)[/.\-](\d{{4}}|\d\d){_E}", text):
        add(m, _safe(int(m[3]), int(m[2]), int(m[1])))
    for m in re.finditer(rf"{_B}(\d\d?)(?:st|nd|rd|th)?\s+(?:of\s+)?{_MONTH}\.?,?\s+(\d{{4}}){_E}", text, re.I):
        add(m, _safe(int(m[3]), MONTHS[m[2].lower()], int(m[1])))
    for m in re.finditer(rf"{_B}{_MONTH}\.?\s+(\d\d?)(?:st|nd|rd|th)?,?\s+(\d{{4}}){_E}", text, re.I):
        add(m, _safe(int(m[3]), MONTHS[m[1].lower()], int(m[2])))
    for m in re.finditer(rf"{_B}{_MONTH}\.?,?\s+(20\d\d){_E}", text, re.I):
        add(m, _safe(int(m[2]), MONTHS[m[1].lower()], 1))
    for m in re.finditer(rf"{_B}(\d\d?)(?:st|nd|rd|th)?\s+(?:of\s+)?{_MONTH}{_E}", text, re.I):
        add(m, guess_year(MONTHS[m[2].lower()], int(m[1])))
    for m in re.finditer(rf"(?:in|since|from|last|by)\s+{_MONTH}{_E}", text, re.I):
        add(m, guess_year(MONTHS[m[1].lower()], 1))
    for m in re.finditer(rf"{_B}(\d\d?|one|two|three|four|five|six|a)\s+(day|week|month|year)s?\s+(?:ago|back|pehle)", text, re.I):
        n = {"a": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6}.get(m[1].lower()) or int(m[1])
        add(m, today - timedelta(days=n * {"day": 1, "week": 7, "month": 30, "year": 365}[m[2].lower()]))
    for m in re.finditer(rf"{_B}(yesterday|today|last week|last month|last year){_E}", text, re.I):
        add(m, today - timedelta(days={"yesterday": 1, "today": 0, "last week": 7, "last month": 30, "last year": 365}[m[1].lower()]))
    return sorted(out)


def score_categories(text: str) -> list[tuple[str, int]]:
    low = normalise(text).lower()
    scores = []
    for key, cat in CATEGORIES.items():
        total = 0
        for word, weight in cat.keywords.items():
            pattern = rf"(?<![a-z]){re.escape(word)}" if word.isascii() else re.escape(word)
            if len(word) <= 3 and word.isascii():
                pattern += r"(?![a-z])"
            if re.search(pattern, low):
                total += weight
        if total:
            scores.append((key, total))
    return sorted(scores, key=lambda kv: -kv[1])


def find_place(text: str) -> tuple[str, str]:
    low = normalise(text).lower()
    for city, state in CITY_STATE.items():
        if re.search(rf"(?<!\w){re.escape(city)}(?!\w)", low):
            return ("" if city in ("delhi", "new delhi", "दिल्ली") else city.title()), state
    for state in STATES:
        if state.lower() in low:
            return "", state
    return "", ""


_NAME = r"([A-Z][a-zA-Z.&'-]+(?:\s+[A-Z][a-zA-Z.&'-]+){0,3})"
_NOT_NAMES = {"I", "My", "The", "He", "She", "They", "We", "It", "On", "In", "But", "And", "Landlord", "Seller", "Employer", "This", "That", "Not", "Very"}
_STOP_WORDS = {"in", "on", "from"}


def find_claimant(text: str) -> str:
    for pattern in (rf"(?i:my name is|i am|i'm|myself|mera naam)\s+{_NAME}",):
        if (m := re.search(pattern, text)) and m[1].split()[0] not in _NOT_NAMES:
            return m[1].strip(" .")
    return ""


def find_respondent(text: str) -> str:
    roles = r"(?:landlord|landlady|owner|seller|employer|company|builder|client|boss|manager|bank|shop|dealer|broker|husband|neighbour|friend|vendor|platform)"
    for pattern in (rf"(?i:{roles}),?\s+(?i:named|called|is|mr\.?|mrs\.?|ms\.?|shri|smt\.?)?\s*{_NAME}",
                    rf"(?i:mr\.?|mrs\.?|ms\.?|shri|smt\.?)\s+{_NAME}",
                    rf"(?i:bought (?:it |this )?from|purchased from|ordered from|work(?:ed|ing)? (?:at|for|with)|against)\s+(?i:a |an |the )?{_NAME}"):
        if (m := re.search(pattern, text)) and m[1].split()[0] not in _NOT_NAMES:
            return m[1].strip(" .")
    if m := re.search(r"(?<!\w)@([A-Za-z0-9_.]{3,30})", text):
        return "@" + m[1].strip(".")
    if m := re.search(rf"\b(?:my|the)\s+({roles})\b", text, re.I):
        return "The " + m[1].lower()
    return ""


def split_sentences(text: str) -> list[str]:
    protected = re.sub(r"\b(Rs|Mr|Mrs|Ms|Dr|No|vs|Ltd|Pvt|Smt|Adv)\.", r"\1<dot>", text)
    parts = re.split(r"(?<=[.!?।])\s+|\n+", protected)
    return [p.replace("<dot>", ".").strip() for p in parts if p.strip()]


def add_months(day: date, months: int) -> date:
    index = day.month - 1 + months
    year, month = day.year + index // 12, index % 12 + 1
    for d in (day.day, 30, 29, 28):
        try:
            return date(year, month, d)
        except ValueError:
            continue
    raise ValueError("unreachable")


def inr(value: float | None) -> str:
    """Indian digit grouping: 1234567 -> ₹12,34,567."""
    if value is None:
        return "Not stated"
    whole = f"{abs(value):.2f}".split(".")
    digits, paise = whole[0], whole[1]
    if len(digits) > 3:
        head, tail = digits[:-3], digits[-3:]
        head = re.sub(r"(?<=\d)(?=(\d\d)+$)", ",", head)
        digits = f"{head},{tail}"
    sign = "-" if value < 0 else ""
    return f"{sign}₹{digits}" + (f".{paise}" if paise != "00" else "")


def nice(day: date) -> str:
    return f"{day.day} {day.strftime('%B %Y')}"
