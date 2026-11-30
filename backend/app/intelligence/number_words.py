"""Spoken number words for Marathi, Hindi, and English billing quantities."""

import re

# Maps spoken tokens → numeric value (lowercase keys).
SPOKEN_NUMBERS: dict[str, float] = {
    # English
    "zero": 0,
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
    "thirteen": 13,
    "fourteen": 14,
    "fifteen": 15,
    "sixteen": 16,
    "seventeen": 17,
    "eighteen": 18,
    "nineteen": 19,
    "twenty": 20,
    "twentyone": 21,
    "twenty-one": 21,
    "twentyfive": 25,
    "twenty-five": 25,
    "thirty": 30,
    "forty": 40,
    "fifty": 50,
    "hundred": 100,
    # Hindi roman (common en-IN STT)
    "shunya": 0,
    "sunya": 0,
    "ek": 1,
    "ikk": 1,
    "ike": 1,
    "ack": 1,
    "do": 2,
    "dho": 2,
    "teen": 3,
    "tin": 3,
    "tiin": 3,
    "char": 4,
    "chaar": 4,
    "paar": 4,
    "paanch": 5,
    "panch": 5,
    "paach": 5,
    "pach": 5,
    "chhe": 6,
    "chhah": 6,
    "che": 6,
    "chha": 6,
    "saat": 7,
    "sat": 7,
    # "saath" is साठ = 60 (not 7). Use "saat" for seven.
    "aath": 8,
    "ath": 8,
    "aat": 8,
    "aathh": 8,
    "nau": 9,
    "nao": 9,
    "nou": 9,
    "das": 10,
    "dus": 10,
    "dass": 10,
    "gyarah": 11,
    "gyarahh": 11,
    "gyaanah": 11,
    "gyara": 11,
    "barah": 12,
    "bara": 12,
    "baarah": 12,
    "baara": 12,
    "terah": 13,
    "tera": 13,
    "teerah": 13,
    "chaudah": 14,
    "chauda": 14,
    "pandrah": 15,
    "pandra": 15,
    "pandhra": 15,
    "solah": 16,
    "sola": 16,
    "satrah": 17,
    "satra": 17,
    "atharah": 18,
    "athara": 18,
    "athra": 18,
    "aathra": 18,
    "athraa": 18,
    "unnees": 19,
    "unnis": 19,
    "unees": 19,
    "bees": 20,
    "bis": 20,
    "beess": 20,
    "ikkees": 21,
    "ikkis": 21,
    "ikis": 21,
    "baees": 22,
    "baais": 22,
    "bais": 22,
    "teis": 23,
    "teyis": 23,
    "teais": 23,
    "chaubis": 24,
    "chobis": 24,
    "pachchis": 25,
    "pachis": 25,
    "pachees": 25,
    "pachchees": 25,
    "chhabbis": 26,
    "chabbis": 26,
    "chabbis": 26,
    "sattais": 27,
    "sattaais": 27,
    "athais": 28,
    "atthais": 28,
    "unatis": 29,
    "untees": 29,
    "tees": 30,
    "ikattees": 31,
    "iktis": 31,
    "battis": 32,
    "tetis": 33,
    "chautis": 34,
    "paintis": 35,
    "paitis": 35,
    "chhattis": 36,
    "chhattiss": 36,
    "saintees": 37,
    "adtis": 38,
    "untalees": 39,
    "chaalis": 40,
    "chalis": 40,
    "chalees": 40,
    "iktalis": 41,
    "bayalis": 42,
    "tetalis": 43,
    "chawalis": 44,
    "paintalis": 45,
    "chhiyalise": 46,
    "chhiyalis": 46,
    "paintalees": 45,
    "paintalis": 45,
    "saintalis": 47,
    "adtalis": 48,
    "unachas": 49,
    "pachaas": 50,
    "pachas": 50,
    "pannas": 50,
    "ikkyavan": 51,
    "ikyavan": 51,
    "bawan": 52,
    "tirpan": 53,
    "chauwan": 54,
    "pachpan": 55,
    "chhappan": 56,
    "sattavan": 57,
    "athavan": 58,
    "unsath": 59,
    "saath": 60,
    "saasath": 60,
    "saathh": 60,
    "iksath": 61,
    "basath": 62,
    "tirsath": 63,
    "chaunsath": 64,
    "painsath": 65,
    "chhiyasath": 66,
    "sadsath": 67,
    "adsath": 68,
    "unhattar": 69,
    "sattar": 70,
    "sattar": 70,
    "ikhattar": 71,
    "bahattar": 72,
    "tihattar": 73,
    "chauhattar": 74,
    "pachhattar": 75,
    "chhihattar": 76,
    "sathattar": 77,
    "athhattar": 78,
    "unasi": 79,
    "assi": 80,
    "aashi": 80,
    "aishi": 80,
    "ikyasi": 81,
    "bayasi": 82,
    "tirasi": 83,
    "chaurasi": 84,
    "pachasi": 85,
    "chhiyasi": 86,
    "sattasi": 87,
    "athasi": 88,
    "nawasi": 89,
    "nabbe": 90,
    "nawwe": 90,
    "navve": 90,
    "ikyanawe": 91,
    "banave": 92,
    "tiranave": 93,
    "chauranave": 94,
    "pachanave": 95,
    "chhiyanave": 96,
    "sattanave": 97,
    "athanave": 98,
    "ninyanave": 99,
    "sau": 100,
    "so": 100,
    # Fractions (agro shop quantities)
    "dedh": 1.5,
    "deedh": 1.5,
    "deed": 1.5,
    "diad": 1.5,
    "adich": 2.5,
    "adeech": 2.5,
    "adheech": 2.5,
    # Marathi roman (common en-IN STT for mixed speech)
    "don": 2,
    "doon": 2,
    "dhon": 2,
    "paachh": 5,
    "pachh": 5,
    "saha": 6,
    "sahha": 6,
    "saah": 6,
    "sah": 6,
    "daha": 10,
    "dha": 10,
    "dahaa": 10,
    "dhaha": 10,
    "akara": 11,
    "baraa": 12,
    "teraah": 13,
    "chaudaa": 14,
    "pandhara": 15,
    "solaah": 16,
    "satara": 17,
    "atharaa": 18,
    "ekonis": 19,
    "vees": 20,
    "vis": 20,
    "vece": 20,
    "ekvees": 21,
    "ekavis": 21,
    "bavees": 22,
    "bavis": 22,
    "teveis": 23,
    "chovis": 24,
    "panchvees": 25,
    "panchvis": 25,
    "savis": 26,
    "satavis": 27,
    "athavis": 28,
    "ekontees": 29,
    "tis": 30,
    "ekattis": 31,
    "battis": 32,
    "tettis": 33,
    "chauttis": 34,
    "pastis": 35,
    "chhattis": 36,
    "sadtis": 37,
    "adtis": 38,
    "ekonchalis": 39,
    "chalis": 40,
    "ekkechalis": 41,
    "bechalis": 42,
    "techalis": 43,
    "panchechalis": 45,
    "sehchalis": 46,
    "sattealis": 47,
    "athtealis": 48,
    "ekonpannas": 49,
    "pannasa": 50,
    "sath": 60,
    "ainyaashi": 80,
    "ainshi": 80,
    "navvad": 90,
    "nawwad": 90,
    # Glued Marathi hundreds (दोनशे / तीनशे) — STT sometimes concatenates
    "ekshe": 100,
    "donshe": 200,
    "dooshe": 200,
    "teenshe": 300,
    "tinshe": 300,
    "charshe": 400,
    "chaarshe": 400,
    "pachshe": 500,
    "paachshe": 500,
    "paanchshe": 500,
    "sahashe": 600,
    "saatshe": 700,
    "aathshe": 800,
    "naushe": 900,
    # Devanagari (Hindi + Marathi)
    "शून्य": 0,
    "एक": 1,
    "दोन": 2,
    "दो": 2,
    "तीन": 3,
    "तिन": 3,
    "चार": 4,
    "पाच": 5,
    "पांच": 5,
    "सहा": 6,
    "छे": 6,
    "सात": 7,
    "आठ": 8,
    "नऊ": 9,
    "नउ": 9,
    "नौ": 9,
    "दस": 10,
    "दहा": 10,
    "ग्यारह": 11,
    "अकरा": 11,
    "बारह": 12,
    "बारा": 12,
    "तेरह": 13,
    "तेरा": 13,
    "चौदह": 14,
    "चौदा": 14,
    "पंद्रह": 15,
    "पन्ध्रह": 15,
    "पंधरा": 15,
    "सोलह": 16,
    "सोळा": 16,
    "सत्रह": 17,
    "सतरा": 17,
    "अठारह": 18,
    "अठरा": 18,
    "अठ्ठरा": 18,
    "उन्नीस": 19,
    "एकोणीस": 19,
    "बीस": 20,
    "वीस": 20,
    "इक्कीस": 21,
    "एकवीस": 21,
    "बाईस": 22,
    "बावीस": 22,
    "तेईस": 23,
    "तेवीस": 23,
    "चौबीस": 24,
    "चोवीस": 24,
    "पच्चीस": 25,
    "पंचवीस": 25,
    "छब्बीस": 26,
    "सव्वीस": 26,
    "सत्ताईस": 27,
    "अट्ठाईस": 28,
    "अठ्ठावीस": 28,
    "उनतीस": 29,
    "एकोणतीस": 29,
    "तीस": 30,
    "इकतीस": 31,
    "बत्तीस": 32,
    "तैंतीस": 33,
    "चौंतीस": 34,
    "पैंतीस": 35,
    "छत्तीस": 36,
    "सैंतीस": 37,
    "अड़तीस": 38,
    "उनतालीस": 39,
    "चालीस": 40,
    "पचास": 50,
    "पन्नास": 50,
    "इक्यावन": 51,
    "पचपन": 55,
    "साठ": 60,
    "सत्तर": 70,
    "अस्सी": 80,
    "ऐंशी": 80,
    "नब्बे": 90,
    "नव्वद": 90,
    "दीड": 1.5,
    "अडीच": 2.5,
    "सौ": 100,
    "शंभर": 100,
    "शे": 100,
    "दोनशे": 200,
    "तीनशे": 300,
    "चारशे": 400,
    "पाचशे": 500,
    "पांचशे": 500,
    "सहाशे": 600,
    "सातशे": 700,
    "आठशे": 800,
    "नऊशे": 900,
    "दीडशे": 150,
    "अडीचशे": 250,
}

# Multipliers for compound phrases: "don she" = 2×100, "teen hajaar" = 3×1000.
# "she"/"sha" alone are NOT in SPOKEN_NUMBERS — only valid after a unit (avoid English "she").
NUMBER_SCALES: dict[str, float] = {
    "she": 100,
    "shee": 100,
    "shay": 100,
    "shey": 100,
    "sha": 100,
    "share": 100,  # STT for शंभर
    "sheer": 100,
    "shere": 100,
    "shember": 100,
    "shembhar": 100,
    "shambar": 100,
    "shambhar": 100,
    "shamber": 100,
    "shumber": 100,
    "sambar": 100,
    "samber": 100,
    "sau": 100,
    "so": 100,
    "hundred": 100,
    "शंभर": 100,
    "शे": 100,
    "सौ": 100,
    "hajaar": 1000,
    "hajar": 1000,
    "hazar": 1000,
    "hazaar": 1000,
    "hazard": 1000,  # STT mishear of hazaar
    "thousand": 1000,
    "हजार": 1000,
}

# Units that can multiply a scale (1–99). Exclude scale synonyms already at 100+.
_SCALE_UNITS: dict[str, float] = {
    word: value
    for word, value in SPOKEN_NUMBERS.items()
    if 1 <= value < 100 and word.isascii()
}

_TENS_WORDS: dict[str, float] = {
    word: value
    for word, value in SPOKEN_NUMBERS.items()
    if value in {20, 30, 40, 50, 60, 70, 80, 90} and word.isascii()
}
_ONES_WORDS: dict[str, float] = {
    word: value
    for word, value in SPOKEN_NUMBERS.items()
    if value == int(value) and 1 <= value <= 9 and word.isascii()
}

# Special fractional hundreds (दीडशे=150, अडीचशे=250).
_SPECIAL_COMPOUNDS: dict[str, float] = {
    "deed she": 150,
    "deedh she": 150,
    "dedh she": 150,
    "diad she": 150,
    "did she": 150,
    "deed shember": 150,
    "dedh shember": 150,
    "दीड शे": 150,
    "दीडशे": 150,
    "adich she": 250,
    "adeech she": 250,
    "adeech shember": 250,
    "adich shember": 250,
    "अडीच शे": 250,
    "अडीचशे": 250,
}

# Ordinals used for batch/product clarification picks (1-based serial).
SPOKEN_ORDINALS: dict[str, int] = {
    "first": 1,
    "1st": 1,
    "pehla": 1,
    "pehli": 1,
    "pahila": 1,
    "pahili": 1,
    "pahilya": 1,
    "pratham": 1,
    "पहिला": 1,
    "पहली": 1,
    "पहिले": 1,
    "पहिली": 1,
    "second": 2,
    "2nd": 2,
    "dusra": 2,
    "dusri": 2,
    "doosra": 2,
    "doosri": 2,
    "dusrya": 2,
    "duja": 2,
    "दुसरा": 2,
    "दूसरा": 2,
    "दुसरी": 2,
    "दूसरी": 2,
    "third": 3,
    "3rd": 3,
    "tisra": 3,
    "tisri": 3,
    "teesra": 3,
    "teesri": 3,
    "tisrya": 3,
    "तिसरा": 3,
    "तीसरा": 3,
    "तिसरी": 3,
    "fourth": 4,
    "4th": 4,
    "chautha": 4,
    "chothi": 4,
    "chauthi": 4,
    "चौथा": 4,
    "चौथी": 4,
    "fifth": 5,
    "5th": 5,
    "panchva": 5,
    "panchvi": 5,
    "paanchva": 5,
    "पाचवा": 5,
    "पांचवा": 5,
}

# Context tokens where a misheard English word is likely a number.
_NUM_CTX = (
    r"nag|tak|daal|add|batch|percent|takka|takke|discount|disc|tax|gst|"
    r"freight|maal|tapal|dak|bhar|rupees?|rs|kharcha|chhoot|savalat|she|shember"
)

# en-IN STT often mishears Marathi/Hindi number words — fix before parsing.
_STT_NUMBER_FIXES: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\bdawn\b", re.I), "don"),
    (re.compile(r"\bdoon\b", re.I), "don"),
    (re.compile(r"\bdonn\b", re.I), "don"),
    (re.compile(r"\bdun\b", re.I), "don"),
    (re.compile(r"\bton\b", re.I), "don"),
    (re.compile(r"\bdough\b", re.I), "do"),
    (re.compile(r"\bdoughnut\b", re.I), "don"),
    (re.compile(r"\btin\b", re.I), "teen"),
    (re.compile(r"\bthin\b", re.I), "teen"),
    (re.compile(r"\btean\b", re.I), "teen"),
    (re.compile(rf"\bteam\b(?=\s+(?:{_NUM_CTX})\b)", re.I), "teen"),
    (re.compile(r"\bchar\b", re.I), "char"),
    (re.compile(r"\bchaar\b", re.I), "char"),
    (re.compile(rf"\bcar\b(?=\s+(?:{_NUM_CTX})\b)", re.I), "char"),
    (re.compile(r"\bpatch\b", re.I), "pach"),
    (re.compile(r"\bparch\b", re.I), "pach"),
    (re.compile(r"\bpaach\b", re.I), "pach"),
    (re.compile(r"\bpaanch\b", re.I), "pach"),
    (re.compile(rf"\bpunch\b(?=\s+(?:{_NUM_CTX})\b)", re.I), "pach"),
    (re.compile(rf"\bpass\b(?=\s+(?:{_NUM_CTX})\b)", re.I), "pach"),
    (re.compile(rf"\bsa\b(?=\s+(?:{_NUM_CTX})\b)", re.I), "saha"),
    (re.compile(rf"\bsat\b(?=\s+(?:{_NUM_CTX})\b)", re.I), "saat"),
    (re.compile(rf"\bart\b(?=\s+(?:{_NUM_CTX})\b)", re.I), "aath"),
    (re.compile(rf"\bath\b(?=\s+(?:{_NUM_CTX})\b)", re.I), "aath"),
    (re.compile(rf"\bnow\b(?=\s+(?:{_NUM_CTX})\b)", re.I), "nau"),
    (re.compile(rf"\bake\b(?=\s+(?:{_NUM_CTX})\b)", re.I), "ek"),
    (re.compile(rf"\begg\b(?=\s+(?:{_NUM_CTX})\b)", re.I), "ek"),
    (re.compile(rf"\back\b(?=\s+(?:{_NUM_CTX})\b)", re.I), "ek"),
    # das / dus (10)
    (re.compile(r"\bthus\b", re.I), "das"),
    (re.compile(r"\bthas\b", re.I), "das"),
    (re.compile(r"\bthuss\b", re.I), "das"),
    (re.compile(r"\bthos\b", re.I), "das"),
    (re.compile(r"\bdass\b", re.I), "das"),
    (re.compile(r"\bdust\b", re.I), "das"),
    (re.compile(r"\bduss\b", re.I), "dus"),
    (re.compile(r"\bdosh\b", re.I), "das"),
    (re.compile(rf"\bdoes\b(?=\s+(?:{_NUM_CTX})\b)", re.I), "das"),
    (re.compile(rf"\bthat's\b(?=\s+(?:{_NUM_CTX})\b)", re.I), "das"),
    (re.compile(rf"\bthats\b(?=\s+(?:{_NUM_CTX})\b)", re.I), "das"),
    # bees (20) / tees (30) / chaalis (40) / saath (60)
    (re.compile(rf"\bbase\b(?=\s+(?:{_NUM_CTX})\b)", re.I), "bees"),
    (re.compile(rf"\bpeace\b(?=\s+(?:{_NUM_CTX})\b)", re.I), "bees"),
    (re.compile(rf"\bbeans\b(?=\s+(?:{_NUM_CTX})\b)", re.I), "bees"),
    (re.compile(rf"\bbeads\b(?=\s+(?:{_NUM_CTX})\b)", re.I), "bees"),
    (re.compile(rf"\btease\b(?=\s+(?:{_NUM_CTX})\b)", re.I), "tees"),
    (re.compile(rf"\btea\s+s\b(?=\s+(?:{_NUM_CTX})\b)", re.I), "tees"),
    (re.compile(rf"\bchalice\b(?=\s+(?:{_NUM_CTX})\b)", re.I), "chaalis"),
    (re.compile(rf"\bsauce\b(?=\s+(?:{_NUM_CTX})\b)", re.I), "saath"),
    (re.compile(rf"\bsour\b(?=\s+(?:{_NUM_CTX})\b)", re.I), "saath"),
    (re.compile(rf"\bsixty\b", re.I), "saath"),
    (re.compile(rf"\bseventy\b", re.I), "sattar"),
    (re.compile(rf"\beighty\b", re.I), "assi"),
    (re.compile(rf"\bninety\b", re.I), "nabbe"),
    # शंभर / she (×100)
    (re.compile(r"\bshember\b", re.I), "she"),
    (re.compile(r"\bshembhar\b", re.I), "she"),
    (re.compile(r"\bshambhar\b", re.I), "she"),
    (re.compile(r"\bshambar\b", re.I), "she"),
    (re.compile(r"\bshamber\b", re.I), "she"),
    (re.compile(r"\bshumber\b", re.I), "she"),
    (re.compile(r"\bsambar\b", re.I), "she"),
    (re.compile(r"\bsamber\b", re.I), "she"),
    (
        re.compile(
            r"\b(ek|don|do|doon|teen|tin|char|chaar|pach|paach|paanch|saha|saat|aath|nau|"
            r"daha|das|dus|bees|vees|tees|chaalis|pannas|saath|one|two|three|four|five|"
            r"six|seven|eight|nine|ten|\d+(?:\.\d+)?)\s+(?:share|sheer|shere|shay|shey|shee|sha)\b",
            re.I,
        ),
        r"\1 she",
    ),
    # batch / nag
    (re.compile(r"\bbatchh\b", re.I), "batch"),
    (re.compile(r"\bbach\b(?=\s+\d)", re.I), "batch"),
    (re.compile(r"\bbatch\b", re.I), "batch"),
    (re.compile(r"\bबैच\b"), "batch"),
    (re.compile(r"\bबॅच\b"), "batch"),
    (re.compile(r"\bनग\b"), "nag"),
    (re.compile(r"\bनगा\b"), "nag"),
    (re.compile(r"\bkg\b", re.I), "kg"),
    (re.compile(r"\bkilo\b", re.I), "kg"),
    (re.compile(r"\bकिलो\b"), "kg"),
]

# "done" sounds like "don" only near quantity context (nag, tak, daal, add, batch).
_DONE_AS_DON = re.compile(
    r"\bdone\b(?=\s+(?:nag|tak|daal|add|karo|kara|batch|she|kg)\b)|"
    r"\bnag\s+done\b|"
    r"\bdone\s+nag\b|"
    r"\bbatch\s+done\b|"
    r"\bdone\s+batch\b",
    re.I,
)


def fix_stt_number_words(text: str) -> str:
    if not text:
        return text
    normalized = _DONE_AS_DON.sub("don", text)
    for pattern, replacement in _STT_NUMBER_FIXES:
        normalized = pattern.sub(replacement, normalized)
    return normalized


def _format_number(value: float) -> str:
    return str(int(value) if value == int(value) else value)


def _unit_value(token: str) -> float | None:
    """Parse a single unit token (digit or 1–99 word)."""
    if token in _SCALE_UNITS:
        return float(_SCALE_UNITS[token])
    if token in SPOKEN_NUMBERS and SPOKEN_NUMBERS[token] < 100:
        return float(SPOKEN_NUMBERS[token])
    try:
        return float(token)
    except ValueError:
        return None


def _parse_compound_number_phrase(phrase: str) -> float | None:
    """Parse 'don she', 'teen sau', '2 shember', 'दीडशे', etc."""
    cleaned = " ".join(phrase.strip().lower().split())
    if not cleaned:
        return None
    if cleaned in _SPECIAL_COMPOUNDS:
        return float(_SPECIAL_COMPOUNDS[cleaned])
    if cleaned in SPOKEN_NUMBERS:
        return float(SPOKEN_NUMBERS[cleaned])
    if cleaned in NUMBER_SCALES:
        return float(NUMBER_SCALES[cleaned])

    compact = re.sub(r"[\s\-]+", "", cleaned)
    if compact in SPOKEN_NUMBERS:
        return float(SPOKEN_NUMBERS[compact])
    if compact in _SPECIAL_COMPOUNDS:
        return float(_SPECIAL_COMPOUNDS[compact])

    words = cleaned.split()
    if len(words) == 1:
        return None

    total = 0.0
    current = 0.0
    saw_any = False
    for word in words:
        if word in NUMBER_SCALES:
            scale = NUMBER_SCALES[word]
            if current == 0:
                current = 1.0
            current *= scale
            total += current
            current = 0.0
            saw_any = True
            continue
        unit = _unit_value(word)
        if unit is not None:
            current += unit
            saw_any = True
            continue
        return None
    if not saw_any:
        return None
    return total + current


_SCALE_ALT = "|".join(
    re.escape(word) for word in sorted(NUMBER_SCALES.keys(), key=len, reverse=True) if word.isascii()
)
_UNIT_ALT = "|".join(
    re.escape(word) for word in sorted(_SCALE_UNITS.keys(), key=len, reverse=True)
)
_TENS_ALT = "|".join(re.escape(word) for word in sorted(_TENS_WORDS.keys(), key=len, reverse=True))
_ONES_ALT = "|".join(re.escape(word) for word in sorted(_ONES_WORDS.keys(), key=len, reverse=True))
# "don she" / "2 shember" / "teen hajaar"
_COMPOUND_NUMBER_RE = re.compile(
    rf"\b(?:{_UNIT_ALT}|\d+(?:\.\d+)?)\s+(?:{_SCALE_ALT})\b",
    re.I,
)
# "tees pach" / "chaalis don" / "30 5" → 35 / 42 / 35
_TENS_ONES_RE = re.compile(
    rf"\b(?:{_TENS_ALT}|[2-9]0)\s+(?:{_ONES_ALT}|[1-9])\b",
    re.I,
)
_SPECIAL_COMPOUND_RE = re.compile(
    "|".join(re.escape(phrase) for phrase in sorted(_SPECIAL_COMPOUNDS.keys(), key=len, reverse=True)),
    re.I,
)


def _replace_compound_numbers(text: str) -> str:
    """Turn 'don she nag' → '200 nag' and 'tees pach' → '35' before digitization."""
    if not text:
        return text

    def _special_sub(match: re.Match[str]) -> str:
        key = match.group(0).lower()
        # Normalize whitespace in key lookup
        key = " ".join(key.split())
        value = _SPECIAL_COMPOUNDS.get(key)
        if value is None:
            value = _SPECIAL_COMPOUNDS.get(key.replace(" ", ""))
        if value is None:
            return match.group(0)
        return _format_number(value)

    normalized = _SPECIAL_COMPOUND_RE.sub(_special_sub, text)

    def _compound_sub(match: re.Match[str]) -> str:
        parsed = _parse_compound_number_phrase(match.group(0))
        if parsed is None:
            return match.group(0)
        return _format_number(parsed)

    # Apply repeatedly for rare "teen hajaar don she" style phrases.
    for _ in range(3):
        updated = _COMPOUND_NUMBER_RE.sub(_compound_sub, normalized)
        if updated == normalized:
            break
        normalized = updated

    def _tens_ones_sub(match: re.Match[str]) -> str:
        parsed = _parse_compound_number_phrase(match.group(0))
        if parsed is None:
            return match.group(0)
        return _format_number(parsed)

    for _ in range(2):
        updated = _TENS_ONES_RE.sub(_tens_ones_sub, normalized)
        if updated == normalized:
            break
        normalized = updated
    return normalized


def normalize_spoken_numbers(text: str) -> str:
    """Replace spoken number words with digits for reliable quantity parsing."""
    if not text:
        return text

    normalized = fix_stt_number_words(text)
    normalized = _replace_compound_numbers(normalized)
    for word, value in sorted(SPOKEN_NUMBERS.items(), key=lambda item: -len(item[0])):
        if word.isascii():
            normalized = re.sub(
                rf"\b{re.escape(word)}\b",
                _format_number(value),
                normalized,
                flags=re.I,
            )
        else:
            normalized = normalized.replace(word, _format_number(value))

    # Collapse leftover "30 5" → "35" after word→digit replacement.
    normalized = re.sub(
        r"\b([2-9]0)\s+([1-9])\b",
        lambda match: str(int(match.group(1)) + int(match.group(2))),
        normalized,
    )

    return re.sub(r"\s+", " ", normalized).strip()


def parse_spoken_quantity(token: str | None) -> float:
    """Parse a spoken/digit quantity. Unknown tokens default to 1 (add-product default)."""
    parsed = try_parse_spoken_quantity(token)
    return 1.0 if parsed is None else parsed


def try_parse_spoken_quantity(token: str | None) -> float | None:
    """Parse a spoken/digit quantity, or None when the token is not a number."""
    if not token:
        return None
    cleaned = token.strip().lower()
    cleaned = fix_stt_number_words(cleaned)
    cleaned = " ".join(cleaned.split())

    compound = _parse_compound_number_phrase(cleaned)
    if compound is not None:
        return compound

    if cleaned in SPOKEN_NUMBERS:
        return float(SPOKEN_NUMBERS[cleaned])
    if cleaned in SPOKEN_ORDINALS:
        return float(SPOKEN_ORDINALS[cleaned])
    if cleaned in NUMBER_SCALES:
        return float(NUMBER_SCALES[cleaned])
    compact = re.sub(r"[\s\-]+", "", cleaned)
    if compact in SPOKEN_NUMBERS:
        return float(SPOKEN_NUMBERS[compact])
    if compact in SPOKEN_ORDINALS:
        return float(SPOKEN_ORDINALS[compact])
    if compact in NUMBER_SCALES:
        return float(NUMBER_SCALES[compact])
    # Devanagari digit characters → ASCII
    cleaned = cleaned.translate(str.maketrans("०१२३४५६७८९", "0123456789"))
    try:
        return float(cleaned)
    except ValueError:
        return None


def try_parse_spoken_ordinal(token: str | None) -> int | None:
    """Parse a spoken ordinal/serial (pehla=1, dusra=2, …) or None."""
    if not token:
        return None
    cleaned = token.strip().lower()
    cleaned = fix_stt_number_words(cleaned)
    if cleaned in SPOKEN_ORDINALS:
        return SPOKEN_ORDINALS[cleaned]
    compact = re.sub(r"[\s\-]+", "", cleaned)
    if compact in SPOKEN_ORDINALS:
        return SPOKEN_ORDINALS[compact]
    parsed = try_parse_spoken_quantity(cleaned)
    if parsed is None or parsed != int(parsed):
        return None
    return int(parsed)


def quantity_mentioned_in_text(text: str, quantity: float) -> bool:
    if not text.strip():
        return False

    normalized = normalize_spoken_numbers(text.lower())
    target = quantity
    target_int = int(target) if target == int(target) else None

    for token in re.findall(r"\d+(?:\.\d+)?", normalized):
        try:
            if float(token) == target:
                return True
        except ValueError:
            continue

    if target_int is not None and re.search(rf"\b{target_int}\b", normalized):
        return True

    for word, value in SPOKEN_NUMBERS.items():
        if value == target and re.search(rf"\b{re.escape(word)}\b", text, re.I):
            return True

    return False
