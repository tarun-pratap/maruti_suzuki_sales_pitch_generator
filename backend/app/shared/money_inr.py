"""Locale-aware rendering of typed values: INR (Indian grouping), km, dates, counts, and spoken forms.

All numbers shown on any surface (screen, speech, PDF, Hindi, English) come from here.
"""

from __future__ import annotations

from datetime import date

HI_MONTHS = ["जनवरी", "फ़रवरी", "मार्च", "अप्रैल", "मई", "जून", "जुलाई", "अगस्त", "सितंबर", "अक्टूबर", "नवंबर", "दिसंबर"]
EN_MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
EN_MONTHS_LONG = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
                  "November", "December"]


def group_indian(n: int) -> str:
    neg = n < 0
    s = str(abs(n))
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        s = ",".join(parts + [tail])
    return ("-" if neg else "") + s


def inr(n: int) -> str:
    return "₹" + group_indian(n)


def km(n: int) -> str:
    return f"{group_indian(n)} km"


def fmt_date(d: date | str, locale: str) -> str:
    if isinstance(d, str):
        d = date.fromisoformat(d)
    if locale.startswith("hi"):
        return f"{d.day} {HI_MONTHS[d.month - 1]} {d.year}"
    return f"{d.day} {EN_MONTHS[d.month - 1]} {d.year}"


# ---------------- Spoken forms ----------------

_EN_ONES = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve",
            "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"]
_EN_TENS = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]

# Hindi numerals 0–99 are irregular; full table.
_HI_0_99 = ["शून्य", "एक", "दो", "तीन", "चार", "पाँच", "छह", "सात", "आठ", "नौ", "दस", "ग्यारह", "बारह", "तेरह", "चौदह", "पंद्रह", "सोलह", "सत्रह", "अठारह", "उन्नीस", "बीस", "इक्कीस", "बाईस", "तेईस", "चौबीस", "पच्चीस", "छब्बीस", "सत्ताईस", "अट्ठाईस", "उनतीस", "तीस", "इकतीस", "बत्तीस", "तैंतीस", "चौंतीस", "पैंतीस", "छत्तीस", "सैंतीस", "अड़तीस", "उनतालीस", "चालीस", "इकतालीस", "बयालीस", "तैंतालीस", "चवालीस", "पैंतालीस", "छियालीस", "सैंतालीस", "अड़तालीस", "उनचास", "पचास", "इक्यावन", "बावन", "तिरेपन", "चौवन", "पचपन", "छप्पन", "सत्तावन", "अट्ठावन", "उनसठ", "साठ", "इकसठ", "बासठ", "तिरेसठ", "चौंसठ", "पैंसठ", "छियासठ", "सड़सठ", "अड़सठ", "उनहत्तर", "सत्तर", "इकहत्तर", "बहत्तर", "तिहत्तर", "चौहत्तर", "पचहत्तर", "छिहत्तर", "सतहत्तर", "अठहत्तर", "उनासी", "अस्सी", "इक्यासी", "बयासी", "तिरासी", "चौरासी", "पचासी", "छियासी", "सत्तासी", "अट्ठासी", "नवासी", "नब्बे", "इक्यानबे", "बानबे", "तिरानबे", "चौरानबे", "पंचानबे", "छियानबे", "सत्तानबे", "अट्ठानबे", "निन्यानवे"]
assert len(_HI_0_99) == 100


def _en_below_100(n: int) -> str:
    if n < 20:
        return _EN_ONES[n]
    t, o = divmod(n, 10)
    return _EN_TENS[t] + ("-" + _EN_ONES[o] if o else "")


def _en_below_1000(n: int) -> str:
    h, r = divmod(n, 100)
    parts = []
    if h:
        parts.append(_EN_ONES[h] + " hundred")
    if r:
        parts.append(_en_below_100(r))
    return " ".join(parts)


def words_en(n: int) -> str:
    """Indian system: crore, lakh, thousand."""
    if n == 0:
        return "zero"
    parts = []
    crore, n = divmod(n, 10_000_000)
    lakh, n = divmod(n, 100_000)
    thousand, n = divmod(n, 1000)
    if crore:
        parts.append(words_en(crore) + " crore")
    if lakh:
        parts.append(_en_below_100(lakh) + " lakh")
    if thousand:
        parts.append(_en_below_100(thousand) + " thousand")
    if n:
        parts.append(_en_below_1000(n))
    return " ".join(parts)


def words_hi(n: int) -> str:
    if n == 0:
        return "शून्य"
    parts = []
    crore, n = divmod(n, 10_000_000)
    lakh, n = divmod(n, 100_000)
    thousand, n = divmod(n, 1000)
    hundred, n = divmod(n, 100)
    if crore:
        parts.append(words_hi(crore) + " करोड़")
    if lakh:
        parts.append(_HI_0_99[lakh] + " लाख")
    if thousand:
        parts.append(_HI_0_99[thousand] + " हज़ार")
    if hundred:
        parts.append(_HI_0_99[hundred] + " सौ")
    if n:
        parts.append(_HI_0_99[n])
    return " ".join(parts)


def spoken_inr(n: int, locale: str) -> str:
    return f"{words_hi(n)} रुपये" if locale.startswith("hi") else f"{words_en(n)} rupees"


def spoken_km(n: int, locale: str) -> str:
    return f"{words_hi(n)} किलोमीटर" if locale.startswith("hi") else f"{words_en(n)} kilometres"


def spoken_date(d: date | str, locale: str) -> str:
    if isinstance(d, str):
        d = date.fromisoformat(d)
    if locale.startswith("hi"):
        return f"{words_hi(d.day)} {HI_MONTHS[d.month - 1]}"
    return f"{_en_ordinal(d.day)} {EN_MONTHS_LONG[d.month - 1]}"


def _en_ordinal(n: int) -> str:
    irregular = {1: "first", 2: "second", 3: "third", 5: "fifth", 8: "eighth", 9: "ninth", 12: "twelfth"}
    if n in irregular:
        return irregular[n]
    if n < 20:
        return _EN_ONES[n] + "th"
    t, o = divmod(n, 10)
    if o == 0:
        return _EN_TENS[t][:-1] + "ieth"
    return _EN_TENS[t] + "-" + _en_ordinal(o)
