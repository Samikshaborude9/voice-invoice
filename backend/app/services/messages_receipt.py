"""Udhaar (receipts / payments) replies in English, Hindi and Marathi. Merged into messages.MESSAGES."""

from __future__ import annotations

RECEIPT_MESSAGES: dict[str, dict[str, str]] = {
    "rc_confirm_received": {
        "en": "Received ₹{amount} {mode} from {party}. After this: {balance}. Save?",
        "hi": "{party} से ₹{amount} {mode} मिले। इसके बाद: {balance}। सेव करूँ?",
        "mr": "{party} कडून ₹{amount} {mode} मिळाले. यानंतर: {balance}. सेव करू?",
    },
    "rc_confirm_paid": {
        "en": "Paid ₹{amount} {mode} to {party}. After this: {balance}. Save?",
        "hi": "{party} को ₹{amount} {mode} दिए। इसके बाद: {balance}। सेव करूँ?",
        "mr": "{party} ला ₹{amount} {mode} दिले. यानंतर: {balance}. सेव करू?",
    },
    "rc_advance": {
        "en": "Only ₹{owed} was due with {party}; ₹{extra} will be kept as advance.",
        "hi": "{party} का सिर्फ ₹{owed} बाकी था; ₹{extra} एडवांस रहेगा।",
        "mr": "{party} चे फक्त ₹{owed} बाकी होते; ₹{extra} ॲडव्हान्स राहील.",
    },
    "rc_advance_none": {
        "en": "Nothing was due with {party}; ₹{extra} will be kept as advance.",
        "hi": "{party} का कुछ बाकी नहीं था; ₹{extra} एडवांस रहेगा।",
        "mr": "{party} चे काही बाकी नव्हते; ₹{extra} ॲडव्हान्स राहील.",
    },
    "rc_saved": {
        "en": "Saved {number}. {party}: {balance}.",
        "hi": "{number} सेव हो गई। {party}: {balance}।",
        "mr": "{number} सेव झाली. {party}: {balance}.",
    },
    "rc_declined": {
        "en": "Okay, not saved.",
        "hi": "ठीक है, सेव नहीं किया।",
        "mr": "ठीक आहे, सेव केले नाही.",
    },
    "rc_party_not_found": {
        "en": "I couldn't find a party named {name}.",
        "hi": "{name} नाम की कोई पार्टी नहीं मिली।",
        "mr": "{name} नावाची पार्टी सापडली नाही.",
    },
    "rc_ask_party": {
        "en": "Which party? {options}",
        "hi": "कौन सी पार्टी? {options}",
        "mr": "कोणती पार्टी? {options}",
    },
    "rc_suggest_party": {
        "en": "Did you mean {name}?",
        "hi": "क्या आपका मतलब {name} है?",
        "mr": "तुम्हाला {name} म्हणायचे आहे का?",
    },
    "rc_reverse_received": {
        "en": "Reverse {number}: ₹{amount} received from {party}?",
        "hi": "{number} रद्द करूँ: {party} से मिले ₹{amount}?",
        "mr": "{number} रद्द करू: {party} कडून मिळालेले ₹{amount}?",
    },
    "rc_reverse_paid": {
        "en": "Reverse {number}: ₹{amount} paid to {party}?",
        "hi": "{number} रद्द करूँ: {party} को दिए ₹{amount}?",
        "mr": "{number} रद्द करू: {party} ला दिलेले ₹{amount}?",
    },
    "rc_reversed": {
        "en": "Reversed {number}. {party}: {balance}.",
        "hi": "{number} रद्द कर दी। {party}: {balance}।",
        "mr": "{number} रद्द केली. {party}: {balance}.",
    },
    "rc_reverse_declined": {
        "en": "Okay, it stays as it is.",
        "hi": "ठीक है, जैसा है वैसा रहेगा।",
        "mr": "ठीक आहे, जसे आहे तसे राहील.",
    },
    "rc_nothing_to_reverse": {
        "en": "There is no receipt or payment to reverse.",
        "hi": "रद्द करने के लिए कोई रसीद या पेमेंट नहीं है।",
        "mr": "रद्द करण्यासाठी कोणतीही पावती किंवा पेमेंट नाही.",
    },
    # balance phrases ("After this: ...", "Rahul Patil: ...")
    "rc_bal_customer_due": {"en": "₹{v} still due", "hi": "₹{v} उधार बाकी", "mr": "₹{v} उधार बाकी"},
    "rc_bal_customer_advance": {"en": "₹{v} advance with you", "hi": "₹{v} एडवांस जमा", "mr": "₹{v} ॲडव्हान्स जमा"},
    "rc_bal_supplier_due": {"en": "₹{v} still to pay", "hi": "₹{v} देना बाकी", "mr": "₹{v} देणे बाकी"},
    "rc_bal_supplier_advance": {"en": "₹{v} paid in advance", "hi": "₹{v} एडवांस दिया हुआ", "mr": "₹{v} ॲडव्हान्स दिलेले"},
    "rc_bal_clear": {"en": "nothing due", "hi": "कुछ बाकी नहीं", "mr": "काही बाकी नाही"},
}

MODE_WORDS: dict[str, dict[str, str]] = {
    "CASH": {"en": "cash", "hi": "कैश", "mr": "रोख"},
    "UPI": {"en": "by UPI", "hi": "UPI से", "mr": "UPI ने"},
    "BANK": {"en": "by bank", "hi": "बैंक से", "mr": "बँकेने"},
}
