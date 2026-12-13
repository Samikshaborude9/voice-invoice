"""Short spoken/printed assistant replies in English, Hindi (Devanagari) and Marathi (Devanagari)."""

from __future__ import annotations

Lang = str  # "en" | "hi" | "mr"

_UNITS = {
    "bag": {"en": "bag", "hi": "बैग", "mr": "गोणी"},
    "packet": {"en": "packet", "hi": "पैकेट", "mr": "पाकीट"},
    "bottle": {"en": "bottle", "hi": "बोतल", "mr": "बाटली"},
    "pcs": {"en": "pcs", "hi": "नग", "mr": "नग"},
    "roll": {"en": "roll", "hi": "रोल", "mr": "रोल"},
}

_JOIN_OR = {"en": " or ", "hi": " या ", "mr": " की "}
_ROLE = {
    "customer": {"en": "customer", "hi": "ग्राहक", "mr": "ग्राहक"},
    "supplier": {"en": "supplier", "hi": "सप्लायर", "mr": "पुरवठादार"},
}

MESSAGES: dict[str, dict[str, str]] = {
    "added": {
        "en": "Added {qty} of {product}.",
        "hi": "{product} के {qty} जोड़ दिए।",
        "mr": "{product} चे {qty} जोडले.",
    },
    "added_more": {
        "en": "Added {qty} more of {product}. Now {total}.",
        "hi": "{product} के {qty} और जोड़ दिए। अब कुल {total}।",
        "mr": "{product} चे आणखी {qty} जोडले. आता एकूण {total}.",
    },
    "qty_set": {
        "en": "{product} quantity is now {qty}.",
        "hi": "{product} की मात्रा अब {qty} है।",
        "mr": "{product} चे प्रमाण आता {qty} आहे.",
    },
    "rate_set": {
        "en": "{product} rate set to ₹{rate}.",
        "hi": "{product} का रेट ₹{rate} कर दिया।",
        "mr": "{product} चा दर ₹{rate} केला.",
    },
    "gst_set": {
        "en": "GST {gst}% set for {product}.",
        "hi": "{product} पर {gst}% जीएसटी लगा दिया।",
        "mr": "{product} वर {gst}% जीएसटी लावला.",
    },
    "discount_set": {
        "en": "{discount}% discount applied on {product}.",
        "hi": "{product} पर {discount}% छूट दे दी।",
        "mr": "{product} वर {discount}% सवलत दिली.",
    },
    "discount_cleared": {"en": "Discount removed.", "hi": "छूट हटा दी।", "mr": "सवलत काढली."},
    "freight_set": {
        "en": "Freight ₹{amount} added.",
        "hi": "फ्रेट ₹{amount} जोड़ दिया।",
        "mr": "फ्रेट ₹{amount} जोडले.",
    },
    "freight_cleared": {"en": "Freight removed.", "hi": "फ्रेट हटा दिया।", "mr": "फ्रेट काढले."},
    "removed": {"en": "Removed {product}.", "hi": "{product} हटा दिया।", "mr": "{product} काढले."},
    "party_customer": {
        "en": "Customer set to {name}.",
        "hi": "ग्राहक {name} चुन लिया।",
        "mr": "ग्राहक {name} निवडला.",
    },
    "party_supplier": {
        "en": "Supplier set to {name}.",
        "hi": "सप्लायर {name} चुन लिया।",
        "mr": "पुरवठादार {name} निवडला.",
    },
    "type_SALES": {"en": "Sales bill started.", "hi": "सेल्स बिल शुरू किया।", "mr": "सेल्स बिल सुरू केले."},
    "type_PURCHASE": {"en": "Purchase bill started.", "hi": "परचेज बिल शुरू किया।", "mr": "परचेस बिल सुरू केले."},
    "undone": {
        "en": "Last change undone.",
        "hi": "पिछला बदलाव वापस ले लिया।",
        "mr": "मागील बदल रद्द केला.",
    },
    "nothing_to_undo": {"en": "There is nothing to undo.", "hi": "वापस लेने के लिए कुछ नहीं है।", "mr": "रद्द करण्यासारखे काही नाही."},
    "confirm_summary": {
        "en": "{party}, {items}, total ₹{total}{pay}. Should I save this bill?",
        "hi": "{party}, {items}, कुल ₹{total}{pay}। क्या मैं यह बिल सेव करूँ?",
        "mr": "{party}, {items}, एकूण ₹{total}{pay}. हे बिल सेव्ह करू का?",
    },
    "saved": {
        "en": "Bill {number} saved. Total ₹{total}.",
        "hi": "बिल {number} सेव हो गया। कुल ₹{total}।",
        "mr": "बिल {number} सेव्ह झाले. एकूण ₹{total}.",
    },
    "declined": {
        "en": "Okay, I have not saved it.",
        "hi": "ठीक है, बिल सेव नहीं किया।",
        "mr": "ठीक आहे, बिल सेव्ह केले नाही.",
    },
    "unclear": {
        "en": "Sorry, I didn't catch that. Please say it again.",
        "hi": "माफ़ कीजिए, मैं समझ नहीं पाया। कृपया फिर से बोलिए।",
        "mr": "माफ करा, मला समजले नाही. कृपया पुन्हा सांगा.",
    },
    "ask_product": {
        "en": "Which product? {options}",
        "hi": "कौन सा प्रोडक्ट? {options}",
        "mr": "कोणते प्रोडक्ट? {options}",
    },
    "suggest_product": {
        "en": "Did you mean {options}?",
        "hi": "क्या आपका मतलब {options} है?",
        "mr": "तुम्हाला {options} म्हणायचे आहे का?",
    },
    "ask_party": {
        "en": "Which {role}? {options}",
        "hi": "कौन सा {role}? {options}",
        "mr": "कोणता {role}? {options}",
    },
    "suggest_party": {
        "en": "Did you mean {options}?",
        "hi": "क्या आपका मतलब {options} है?",
        "mr": "तुम्हाला {options} म्हणायचे आहे का?",
    },
    "product_not_found": {
        "en": "I couldn't find \"{hint}\" in the catalog.",
        "hi": "कैटलॉग में \"{hint}\" नहीं मिला।",
        "mr": "कॅटलॉगमध्ये \"{hint}\" सापडले नाही.",
    },
    "party_not_found": {
        "en": "I couldn't find {role} \"{hint}\".",
        "hi": "{role} \"{hint}\" नहीं मिला।",
        "mr": "{role} \"{hint}\" सापडला नाही.",
    },
    "no_items": {
        "en": "There are no items on the bill yet.",
        "hi": "बिल में अभी कोई आइटम नहीं है।",
        "mr": "बिलामध्ये अजून कोणताही आयटम नाही.",
    },
    "need_party_SALES": {
        "en": "Please tell me the customer name first.",
        "hi": "पहले ग्राहक का नाम बताइए।",
        "mr": "आधी ग्राहकाचे नाव सांगा.",
    },
    "need_party_PURCHASE": {
        "en": "Please tell me the supplier name first.",
        "hi": "पहले सप्लायर का नाम बताइए।",
        "mr": "आधी पुरवठादाराचे नाव सांगा.",
    },
    "insufficient_stock": {
        "en": "Not enough stock for {product}: only {stock} available.",
        "hi": "{product} का स्टॉक कम है: सिर्फ़ {stock} उपलब्ध।",
        "mr": "{product} चा स्टॉक कमी आहे: फक्त {stock} उपलब्ध.",
    },
    "low_stock": {"en": "Only {stock} in stock.", "hi": "स्टॉक में सिर्फ़ {stock} हैं।", "mr": "स्टॉकमध्ये फक्त {stock} आहेत."},
    "already_saved": {
        "en": "This bill is already saved. Start a new bill.",
        "hi": "यह बिल पहले ही सेव हो चुका है। नया बिल शुरू करें।",
        "mr": "हे बिल आधीच सेव्ह झाले आहे. नवीन बिल सुरू करा.",
    },
    "confirm_delete": {
        "en": "Delete this bill? Say yes to delete.",
        "hi": "यह बिल हटाएँ? हटाने के लिए हाँ बोलिए।",
        "mr": "हे बिल हटवू का? हटवण्यासाठी होय म्हणा.",
    },
    "deleted": {"en": "Bill deleted.", "hi": "बिल हटा दिया।", "mr": "बिल हटवले."},
    "delete_declined": {"en": "Okay, the bill is kept.", "hi": "ठीक है, बिल रखा है।", "mr": "ठीक आहे, बिल ठेवले आहे."},
    "item_not_on_bill": {
        "en": "{product} is not on the bill.",
        "hi": "{product} बिल में नहीं है।",
        "mr": "{product} बिलामध्ये नाही.",
    },
    "need_quantity": {
        "en": "How many {product}?",
        "hi": "{product} कितने चाहिए?",
        "mr": "{product} किती हवेत?",
    },
    "choose_option": {
        "en": "Please say the option number or the name.",
        "hi": "कृपया विकल्प का नंबर या नाम बोलिए।",
        "mr": "कृपया पर्यायाचा क्रमांक किंवा नाव सांगा.",
    },
    "need_yes_no": {"en": "Please say yes or no.", "hi": "कृपया हाँ या नहीं बोलिए।", "mr": "कृपया होय किंवा नाही म्हणा."},
    "cancelled_question": {"en": "Okay, cancelled.", "hi": "ठीक है, रद्द किया।", "mr": "ठीक आहे, रद्द केले."},
    "unchanged": {"en": "Nothing changed.", "hi": "कुछ नहीं बदला।", "mr": "काही बदलले नाही."},
    "switch_blocked": {
        "en": "Items are already added. Start a new bill to change the bill type.",
        "hi": "आइटम जुड़ चुके हैं। बिल का प्रकार बदलने के लिए नया बिल शुरू करें।",
        "mr": "आयटम आधीच जोडले आहेत. बिलाचा प्रकार बदलण्यासाठी नवीन बिल सुरू करा.",
    },
    "items_count": {"en": "{n} items", "hi": "{n} आइटम", "mr": "{n} आयटम"},
    "item_count_one": {"en": "1 item", "hi": "1 आइटम", "mr": "1 आयटम"},
    "no_party": {"en": "walk-in customer", "hi": "बिना नाम का ग्राहक", "mr": "नाव नसलेला ग्राहक"},
}


def lang_or_en(lang: str | None) -> str:
    return lang if lang in ("en", "hi", "mr") else "en"


def t(key: str, lang: str, **kwargs: object) -> str:
    template = MESSAGES[key][lang_or_en(lang)]
    return template.format(**kwargs)


def money(value: float) -> str:
    """Indian digit grouping: 1234567.5 -> 12,34,567.50 ; whole rupees drop the decimals."""
    value = round(float(value), 2)
    whole, frac = divmod(abs(value), 1)
    digits = str(int(whole))
    if len(digits) > 3:
        head, tail = digits[:-3], digits[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        digits = ",".join(parts + [tail])
    sign = "-" if value < 0 else ""
    cents = round(frac * 100)
    return f"{sign}{digits}" + (f".{cents:02d}" if cents else "")


def number(value: float) -> str:
    value = float(value)
    return str(int(value)) if value == int(value) else f"{value:g}"


def qty_text(qty: float, unit: str, lang: str) -> str:
    lang = lang_or_en(lang)
    unit_word = _UNITS.get(unit, {}).get(lang, unit)
    q = number(qty)
    if lang == "en" and unit not in ("pcs",) and float(qty) != 1:
        unit_word += "s"
    return f"{q} {unit_word}"


def options_text(labels: list[str], lang: str) -> str:
    parts = [f"{i}. {label}" for i, label in enumerate(labels, start=1)]
    return _JOIN_OR[lang_or_en(lang)].join(parts)


def role_word(role: str, lang: str) -> str:
    return _ROLE[role][lang_or_en(lang)]


def items_text(n: int, lang: str) -> str:
    return t("item_count_one", lang) if n == 1 else t("items_count", lang, n=n)


from app.services.messages_sales import FIELD_LABEL, RATE_LABEL, SALES_MESSAGES, TAX_LABEL  # noqa: E402

MESSAGES.update(SALES_MESSAGES)
from app.services.messages_master import ENTITY_LABEL, FIELD_NAMES, MASTER_MESSAGES  # noqa: E402

MESSAGES.update(MASTER_MESSAGES)
from app.services.messages_receipt import MODE_WORDS, RECEIPT_MESSAGES  # noqa: E402

MESSAGES.update(RECEIPT_MESSAGES)


def mode_word(mode: str, lang: str) -> str:
    return MODE_WORDS.get(mode, MODE_WORDS["CASH"])[lang_or_en(lang)]


def balance_text(party_type: str, balance: float, lang: str) -> str:
    """'₹1,200 still due' / 'nothing due' / '₹300 advance with you' from the party's balance."""
    who = "customer" if party_type == "CUSTOMER" else "supplier"
    if abs(balance) < 0.005:
        return t("rc_bal_clear", lang)
    kind = "due" if balance > 0 else "advance"
    return t(f"rc_bal_{who}_{kind}", lang, v=money(abs(balance)))


def tax_label(tax_type: str, lang: str) -> str:
    return TAX_LABEL[tax_type][lang_or_en(lang)]


def rate_label(rate_type: str, lang: str) -> str:
    return RATE_LABEL[rate_type][lang_or_en(lang)]


def field_label(field: str, lang: str) -> str:
    return FIELD_LABEL[field][lang_or_en(lang)]


def entity_label(entity: str, lang: str) -> str:
    return ENTITY_LABEL.get(entity, {}).get(lang_or_en(lang)) or entity


def master_field(field: str, lang: str) -> str:
    return FIELD_NAMES.get(field, {}).get(lang_or_en(lang)) or field
