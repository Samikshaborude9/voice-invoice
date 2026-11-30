"""Sales & purchase (batch / tax / payment / returns) messages. Merged into messages.MESSAGES."""

TAX_LABEL = {
    "E": {"en": "tax exclusive", "hi": "टैक्स अलग", "mr": "टॅक्स वेगळा"},
    "I": {"en": "tax inclusive", "hi": "टैक्स शामिल", "mr": "टॅक्स समाविष्ट"},
    "N": {"en": "no tax", "hi": "बिना टैक्स", "mr": "टॅक्स नाही"},
}
RATE_LABEL = {
    "CASH": {"en": "cash rate", "hi": "कैश रेट", "mr": "कॅश रेट"},
    "CREDIT": {"en": "credit rate", "hi": "क्रेडिट रेट", "mr": "क्रेडिट रेट"},
    "OUTLET": {"en": "outlet rate", "hi": "आउटलेट रेट", "mr": "आउटलेट रेट"},
    "MRP": {"en": "MRP", "hi": "MRP", "mr": "MRP"},
}
FIELD_LABEL = {
    "free_qty": {"en": "free quantity", "hi": "फ्री मात्रा", "mr": "फ्री प्रमाण"},
    "scheme": {"en": "scheme", "hi": "स्कीम", "mr": "स्कीम"},
    "mrp": {"en": "MRP", "hi": "MRP", "mr": "MRP"},
    "batch_no": {"en": "batch", "hi": "बैच", "mr": "बॅच"},
    "expiry": {"en": "expiry", "hi": "एक्सपायरी", "mr": "एक्सपायरी"},
}

SALES_MESSAGES = {
    "tax_type_set": {"en": "Bill set to {label}.", "hi": "बिल {label} कर दिया।", "mr": "बिल {label} केले."},
    "rate_type_set": {
        "en": "Using {label} for new items.",
        "hi": "नए आइटम के लिए {label} लगेगा।",
        "mr": "नवीन आयटमसाठी {label} लागेल.",
    },
    "payment_set": {"en": "Payment: {text}.", "hi": "भुगतान: {text}।", "mr": "पेमेंट: {text}."},
    "pay_cash": {"en": "cash ₹{v}", "hi": "कैश ₹{v}", "mr": "कॅश ₹{v}"},
    "pay_bank": {"en": "bank ₹{v}", "hi": "बैंक ₹{v}", "mr": "बँक ₹{v}"},
    "pay_credit": {"en": "credit ₹{v}", "hi": "उधार ₹{v}", "mr": "उधार ₹{v}"},
    "postage_set": {"en": "Postage ₹{amount} added.", "hi": "पोस्टेज ₹{amount} जोड़ा।", "mr": "पोस्टेज ₹{amount} जोडले."},
    "bill_discount_set": {
        "en": "Bill discount ₹{amount} applied.",
        "hi": "बिल पर ₹{amount} छूट दी।",
        "mr": "बिलावर ₹{amount} सवलत दिली.",
    },
    "narration_set": {"en": "Narration saved.", "hi": "नोट सेव किया।", "mr": "नोंद सेव्ह केली."},
    "round_off_set": {"en": "Round off set to ₹{amount}.", "hi": "राउंड ऑफ ₹{amount} किया।", "mr": "राउंड ऑफ ₹{amount} केला."},
    "round_off_auto": {"en": "Round off is automatic.", "hi": "राउंड ऑफ ऑटोमैटिक है।", "mr": "राउंड ऑफ आपोआप आहे."},
    "field_set": {"en": "{product}: {field} {value}.", "hi": "{product}: {field} {value}।", "mr": "{product}: {field} {value}."},
    "batch_set": {
        "en": "{product} now from batch {batch}.",
        "hi": "{product} अब बैच {batch} से।",
        "mr": "{product} आता बॅच {batch} मधून.",
    },
    "ask_batch": {"en": "Which batch? {options}", "hi": "कौन सा बैच? {options}", "mr": "कोणता बॅच? {options}"},
    "batch_label": {
        "en": "{batch} (exp {exp}, stock {stock})",
        "hi": "{batch} (एक्स {exp}, स्टॉक {stock})",
        "mr": "{batch} (एक्स {exp}, स्टॉक {stock})",
    },
    "no_batch": {
        "en": "No batch of {product} is available.",
        "hi": "{product} का कोई बैच उपलब्ध नहीं।",
        "mr": "{product} चा कोणताही बॅच उपलब्ध नाही.",
    },
    "all_expired": {
        "en": "All batches of {product} are expired.",
        "hi": "{product} के सभी बैच एक्सपायर हो चुके हैं।",
        "mr": "{product} चे सर्व बॅच एक्सपायर झाले आहेत.",
    },
    "expired_batch": {
        "en": "{product} batch {batch} is expired.",
        "hi": "{product} का बैच {batch} एक्सपायर है।",
        "mr": "{product} चा बॅच {batch} एक्सपायर आहे.",
    },
    "batch_missing": {
        "en": "{product} has no batch. Remove it and add again.",
        "hi": "{product} का बैच नहीं है। हटाकर फिर जोड़ें।",
        "mr": "{product} चा बॅच नाही. काढून पुन्हा जोडा.",
    },
    "below_cost": {
        "en": "Warning: {product} is being sold below its purchase rate.",
        "hi": "ध्यान दें: {product} खरीद रेट से कम पर बिक रहा है।",
        "mr": "लक्ष द्या: {product} खरेदी दरापेक्षा कमी दराने विकला जात आहे.",
    },
    "credit_limit": {
        "en": "{party}'s credit limit is ₹{limit} and ₹{outstanding} is already due. Reduce the credit or take payment.",
        "hi": "{party} की क्रेडिट लिमिट ₹{limit} है; पहले से ₹{outstanding} बाकी है। उधार कम करें या भुगतान लें।",
        "mr": "{party} ची क्रेडिट मर्यादा ₹{limit} आहे; आधीच ₹{outstanding} बाकी आहे. उधार कमी करा किंवा पेमेंट घ्या.",
    },
    "payment_mismatch": {
        "en": "Cash + bank + credit (₹{paid}) must equal the total (₹{total}).",
        "hi": "कैश + बैंक + उधार (₹{paid}) कुल (₹{total}) के बराबर होना चाहिए।",
        "mr": "कॅश + बँक + उधार (₹{paid}) एकूण (₹{total}) इतके असावे.",
    },
    "credit_needs_party": {
        "en": "Credit needs a customer or supplier. Please pick one first.",
        "hi": "उधार के लिए पहले पार्टी चुनें।",
        "mr": "उधारासाठी आधी पार्टी निवडा.",
    },
    "batch_conflict": {
        "en": "Batch {batch} of {product} already exists with a different rate or expiry.",
        "hi": "{product} का बैच {batch} अलग रेट या एक्सपायरी के साथ पहले से है।",
        "mr": "{product} चा बॅच {batch} वेगळ्या दर/एक्सपायरीसह आधीच आहे.",
    },
    "return_exceeds": {
        "en": "Only {max} of {product} can still be returned.",
        "hi": "{product} में सिर्फ़ {max} वापस हो सकते हैं।",
        "mr": "{product} मध्ये फक्त {max} परत करता येतात.",
    },
    "stock_sold": {
        "en": "Cannot return {product}: only {stock} left in that batch.",
        "hi": "{product} वापस नहीं हो सकता: उस बैच में सिर्फ़ {stock} बचे हैं।",
        "mr": "{product} परत करता येत नाही: त्या बॅचमध्ये फक्त {stock} उरले आहेत.",
    },
    "return_started": {
        "en": "Return started against {number}. Say which item and how many to return.",
        "hi": "{number} के खिलाफ रिटर्न शुरू किया। कौन सा आइटम और कितना वापस करना है बताइए।",
        "mr": "{number} विरुद्ध रिटर्न सुरू केला. कोणता आयटम आणि किती परत करायचा ते सांगा.",
    },
    "return_bill_not_found": {
        "en": "I couldn't find a saved bill {hint}.",
        "hi": "सेव किया हुआ बिल {hint} नहीं मिला।",
        "mr": "सेव्ह केलेले बिल {hint} सापडले नाही.",
    },
    "return_no_line": {
        "en": "{product} is not on the original bill.",
        "hi": "{product} मूल बिल में नहीं है।",
        "mr": "{product} मूळ बिलात नाही.",
    },
    "return_only": {
        "en": "That works only on a return bill.",
        "hi": "यह सिर्फ़ रिटर्न बिल में होता है।",
        "mr": "हे फक्त रिटर्न बिलात चालते.",
    },
    "no_return_items": {
        "en": "Items cannot be added to a return. Use the original bill's items.",
        "hi": "रिटर्न में नया आइटम नहीं जुड़ सकता। मूल बिल के आइटम इस्तेमाल करें।",
        "mr": "रिटर्नमध्ये नवीन आयटम जोडता येत नाही. मूळ बिलाचे आयटम वापरा.",
    },
    "type_SALES_RETURN": {"en": "Sales return started.", "hi": "सेल्स रिटर्न शुरू किया।", "mr": "सेल्स रिटर्न सुरू केला."},
    "type_PURCHASE_RETURN": {"en": "Purchase return started.", "hi": "परचेज रिटर्न शुरू किया।", "mr": "परचेस रिटर्न सुरू केला."},
    "pay_suffix": {"en": " ({text})", "hi": " ({text})", "mr": " ({text})"},
}

SALES_MESSAGES["return_which_bill"] = {
    "en": "Which bill? Say the bill number or the customer or supplier name.",
    "hi": "कौन सा बिल? बिल नंबर या पार्टी का नाम बताइए।",
    "mr": "कोणते बिल? बिल क्रमांक किंवा पार्टीचे नाव सांगा.",
}
SALES_MESSAGES["return_nothing_left"] = {
    "en": "Everything on {number} has already been returned.",
    "hi": "{number} का सब कुछ पहले ही वापस हो चुका है।",
    "mr": "{number} मधील सर्व काही आधीच परत केले आहे.",
}
