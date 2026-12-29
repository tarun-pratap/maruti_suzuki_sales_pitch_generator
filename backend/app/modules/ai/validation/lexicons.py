"""Curated en / hi / Hinglish lexicons for deterministic claim checks. Versioned with the validator."""

LEXICON_VERSION = "lex-2026.12-2"

# Unsupported absolutes, guarantees, hype. Matched case-insensitively (Latin) or as substrings (Devanagari).
BLOCKED_EN = [
    r"accident[- ]free", r"no accidents?", r"never (been )?in an accident", r"guarantee[ds]?", r"warrant(y|ied) (for|on) everything",
    r"zero (expense|cost|spend|spending|maintenance)", r"no (expense|expenses|spending|maintenance) (at all|ever)",
    r"nothing (more )?to spend", r"won'?t (have to|need to) spend", r"\bbest\b", r"\bperfect(ly)?\b", r"flawless",
    r"100 ?%", r"brand[- ]new", r"like new", r"as good as new", r"risk[- ]free", r"\bsafest\b", r"lifetime",
    r"hurry", r"limited time", r"\btoday only\b", r"won'?t last", r"grab (it|this)", r"\bsave (you )?money\b",
    r"\bsavings?\b", r"cheaper to run", r"\bmileage\b", r"fuel[- ]efficient", r"resale value", r"\bclean history\b",
    r"\bspotless\b", r"\bmint\b", r"\bsav(e|es|ed|ing)\b",
    # Blanket condition claims: a finding list or inspection result never proves the absence of every issue.
    r"\bno (damage|issues?|problems?|defects?|faults?|scratch(es)?|dents?)\b", r"\bnothing wrong\b",
    r"\bnot a single (scratch|dent|issue|problem)\b", r"\bno need to worry\b",
]
BLOCKED_HI = [
    "गारंटी", "गारंटीड", "दुर्घटना-मुक्त", "दुर्घटना मुक्त", "कोई दुर्घटना नहीं", "कोई खर्च नहीं", "कोई ख़र्च नहीं",
    "एक भी पैसा", "बिल्कुल नई", "एकदम नई", "नई जैसी", "बेस्ट", "परफ़ेक्ट", "परफेक्ट", "सबसे अच्छी", "बचत", "माइलेज",
    "जल्दी कीजिए", "आज ही", "रीसेल", "koi kharcha nahi", "guarantee", "ekdum nayi",
    "बचेंगे", "बचाएँगे", "बचा लेंगे", "कोई कमी नहीं", "कोई ख़राबी नहीं", "कोई खराबी नहीं", "कोई नुकसान नहीं",
    "कोई दिक्कत नहीं", "कोई चिंता नहीं",
]

# Protected attributes and inferences about prior owners or usage.
PROTECTED_EN = [
    r"\bdoctor\b", r"\barmy\b", r"\bretired\b", r"\bofficer\b", r"\blady owner\b", r"\bwoman owner\b",
    r"\bfemale owner\b", r"\bowned by a\b", r"\bcareful(ly)? (owner|driven|used|maintained)\b", r"\bwell[- ]maintained\b",
    r"\bpampered\b", r"\bcity[- ]driven\b", r"\bhighway[- ]driven\b", r"\bdriven (gently|carefully)\b",
    r"\bsold (it )?because\b", r"\breason (for|of) (sale|selling)\b",
    r"\b(was|were|been|is) (mostly |mainly |only |largely )?(driven|used|run)\b.{0,24}\b(city|town|highway)",
]
PROTECTED_HI = ["डॉक्टर", "फ़ौजी", "फौजी", "सेना", "रिटायर", "महिला मालिक", "ध्यान से चलाई", "संभालकर चलाई",
                "शहर में चली", "हाईवे पर चली", "शहर में चलाई", "हाईवे पर चलाई", "इसलिए बेची", "बेचने की वजह"]

# Figures spelled out in words bypass slot placeholders: durations, distances, amounts, counts of owners.
SPELLED_FIGURE_EN = [
    r"\b(one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fifteen|eighteen|twenty|thirty|forty|fifty"
    r"|sixty|hundred|thousand|lakh|lakhs|crore)[\s-]+(years?|months?|weeks?|km|kms|kilomet\w*|rupees?|lakhs?|thousand"
    r"|hundred|owners?)\b",
]
SPELLED_FIGURE_HI = ["एक साल", "दो साल", "तीन साल", "चार साल", "पाँच साल", "पांच साल", "महीने तक", "साल तक", "हज़ार",
                     "हजार", "लाख", "करोड़", "किलोमीटर तक"]

# Coverage words need this car's own coverage record or a retrieved policy passage.
COVERAGE_EN = [r"\bwarrant(y|ies|ied)\b", r"\bcoverage\b", r"\bcovered (for|under|up to|till|until)\b"]
COVERAGE_HI = ["वारंटी", "कवरेज", "कवर है", "कवर रहेगी", "कवर रहेगा"]

# Service-history scope words need a complete-coverage or documented full-scope record (R04 / R35).
SERVICE_SCOPE_EN = [r"\bfully serviced\b", r"\b(full|complete|entire) service (history|records?)\b",
                    r"\ball (the |its )?services\b", r"\bregularly serviced\b", r"\bevery service\b",
                    r"\bserviced (regularly|on time)\b"]
SERVICE_SCOPE_HI = ["पूरी सर्विस हिस्ट्री", "सारी सर्विस", "हर सर्विस", "नियमित सर्विस", "पूरी सर्विस हुई"]

# Completion vocabulary: asserting work is done.
DONE_EN = [r"\breplaced\b", r"\bcompleted\b", r"\balready (done|fixed|repaired|finished)\b", r"\bnew (tyres?|battery)\b",
           r"\bhas been (fixed|repaired|done)\b", r"\bwas (fixed|repaired|done)\b", r"\bfitted\b", r"\bfixed\b"]
DONE_HI = ["बदल दिए", "बदल दिया", "बदले गए", "बदली गई", "बदला गया", "हो चुका", "हो चुकी", "हो गया", "हो गई",
           "पूरा हुआ", "पूरा हो", "लग चुकी", "लगाई गई", "लगाया गया", "ठीक कर दिया", "ठीक किया गया"]
# Planned vocabulary (allowed for commitments).
PLANNED_EN = [r"\bwill be\b", r"\bbefore delivery\b", r"\bapproved\b", r"\bplanned\b", r"\bscheduled\b", r"\bto be\b"]
PLANNED_HI = ["डिलीवरी से पहले", "होना है", "होगा", "होगी", "किया जाएगा", "की जाएगी", "मंज़ूर"]

# Cost responsibility words that require an included / dealer-paid record.
COST_FREE_EN = [r"\bfree\b", r"\bno (extra )?(charge|cost)\b", r"\bat no (extra )?(charge|cost)\b", r"\bincluded\b",
                r"\bcovered by the (dealer|quote)\b", r"\bpaid by the dealer\b", r"\bdealer pays\b", r"\bin the price\b"]
COST_FREE_HI = ["मुफ़्त", "मुफ्त", "फ़्री", "फ्री", "शामिल", "बिना अतिरिक्त", "बिना किसी अतिरिक्त", "कोई अतिरिक्त शुल्क नहीं",
                "डीलर देगा", "डीलर की ओर से"]

# Quantity words → implied count.
QTY_EN = {r"\bboth\b": 2, r"\btwo\b": 2, r"\bpair\b": 2, r"\ball four\b": 4, r"\bfour\b": 4, r"\bevery tyre\b": 4,
          r"\ball (the )?tyres\b": 4, r"\bthree\b": 3, r"\bone\b": 1}
QTY_HI = {"दोनों": 2, "दो ": 2, "चारों": 4, "चार ": 4, "सभी टायर": 4, "सारे टायर": 4, "तीनों": 3}

TYRE_WORDS = [r"\btyres?\b", r"\btires?\b", "टायर"]

# Disclosure-sensitive positives that contradict unknown/pending states.
PENDING_POSITIVE_EN = [r"\b(cylinder|test) (record|certificate)s? (is|are) (on file|clear|done|verified|complete)\b",
                       r"\bfully (certified|verified|cleared)\b", r"\ball (documents|papers) (are )?(clear|ready)\b",
                       r"\binsurance (is )?(done|ready|included)\b", r"\bcertified\b"]
PENDING_POSITIVE_HI = ["सिलेंडर का रिकॉर्ड मौजूद", "सिलेंडर टेस्ट हो चुका", "सारे कागज़ तैयार", "सभी कागज़ात साफ़",
                       "सर्टिफ़ाइड है", "बीमा हो चुका"]

# Tone examples in CLAUDE.md: demonstration only; generated copy must not copy them.
TONE_EXAMPLES = [
    "Rahul, you mentioned that you'd like to keep some money aside after buying the car. Let's begin with the front "
    "tyres. We can check the bill together, then look at the bumper work the dealer has agreed to finish. The "
    "cylinder record still needs confirmation. While we're here, let's see how your weekend bags fit in the boot.",
    "राहुल जी, आपने कहा था कि गाड़ी लेते ही बड़ा खर्च नहीं चाहिए। पहले आगे के दोनों टायर देख लेते हैं। इन्हें बदलने का बिल भी है। "
    "सामने वाले बंपर का काम डिलीवरी से पहले होना है। सीएनजी सिलेंडर के रिकॉर्ड की पुष्टि अभी बाकी है। आइए, डिक्की खोलकर देखें कि आपके बैग कैसे आएँगे।",
]

ALLOWED_LATIN_IN_HI = {"CNG", "RC", "AC", "ABS", "EBD", "ISOFIX", "DRL", "Bluetooth", "Android", "Auto", "Apple",
                       "CarPlay", "True", "Value", "JOB", "PUC", "km", "USB", "OK", "SVC", "BILL", "INV", "CHK"}
