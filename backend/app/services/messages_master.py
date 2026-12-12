"""Master-data (products, customers, suppliers, stock locations, categories, units) messages.

Merged into messages.MESSAGES. Errors raised by MasterService use the same keys, so the REST API
(English) and the voice reply (en / hi / mr) say the same thing.
"""

ENTITY_LABEL = {
    "customer": {"en": "customer", "hi": "ग्राहक", "mr": "ग्राहक"},
    "supplier": {"en": "supplier", "hi": "सप्लायर", "mr": "पुरवठादार"},
    "product": {"en": "product", "hi": "प्रोडक्ट", "mr": "प्रोडक्ट"},
    "location": {"en": "stock location", "hi": "स्टॉक लोकेशन", "mr": "स्टॉक लोकेशन"},
    "category": {"en": "category", "hi": "कैटेगरी", "mr": "कॅटेगरी"},
    "unit": {"en": "unit", "hi": "यूनिट", "mr": "युनिट"},
    "group": {"en": "account group", "hi": "अकाउंट ग्रुप", "mr": "अकाउंट ग्रुप"},
    "ledger": {"en": "ledger", "hi": "लेजर", "mr": "लेजर"},
}

FIELD_NAMES = {
    "phone": {"en": "phone", "hi": "फोन", "mr": "फोन"},
    "city": {"en": "city", "hi": "शहर", "mr": "शहर"},
    "address": {"en": "address", "hi": "पता", "mr": "पत्ता"},
    "gstin": {"en": "GSTIN", "hi": "GSTIN", "mr": "GSTIN"},
    "credit_limit": {"en": "credit limit", "hi": "क्रेडिट लिमिट", "mr": "क्रेडिट लिमिट"},
    "opening_balance": {"en": "opening balance", "hi": "ओपनिंग बैलेंस", "mr": "ओपनिंग बॅलन्स"},
    "category": {"en": "category", "hi": "कैटेगरी", "mr": "कॅटेगरी"},
    "unit": {"en": "unit", "hi": "यूनिट", "mr": "युनिट"},
    "hsn_code": {"en": "HSN", "hi": "HSN", "mr": "HSN"},
    "gst_rate": {"en": "GST", "hi": "GST", "mr": "GST"},
    "sale_price": {"en": "sale price", "hi": "बिक्री रेट", "mr": "विक्री दर"},
    "purchase_price": {"en": "purchase price", "hi": "खरीद रेट", "mr": "खरेदी दर"},
    "reorder_level": {"en": "reorder level", "hi": "रीऑर्डर लेवल", "mr": "रीऑर्डर लेव्हल"},
    "default_purchase": {"en": "default for purchase", "hi": "खरीद का डिफ़ॉल्ट", "mr": "खरेदीचे डिफॉल्ट"},
    "default_sales": {"en": "default for sales", "hi": "बिक्री का डिफ़ॉल्ट", "mr": "विक्रीचे डिफॉल्ट"},
    "opening_qty": {"en": "opening stock", "hi": "ओपनिंग स्टॉक", "mr": "ओपनिंग स्टॉक"},
    "under_group": {"en": "under group", "hi": "ग्रुप के अंतर्गत", "mr": "ग्रुपच्या अंतर्गत"},
    "nature": {"en": "nature", "hi": "प्रकार", "mr": "प्रकार"},
    "affect_gross_profit": {"en": "affects gross profit", "hi": "ग्रॉस प्रॉफिट पर असर", "mr": "ग्रॉस प्रॉफिटवर परिणाम"},
    "group": {"en": "group", "hi": "ग्रुप", "mr": "ग्रुप"},
    "contact": {"en": "contact", "hi": "संपर्क", "mr": "संपर्क"},
    "pan": {"en": "PAN", "hi": "PAN", "mr": "PAN"},
    "dr_cr_type": {"en": "balance type", "hi": "बैलेंस प्रकार", "mr": "बॅलन्स प्रकार"},
    "description": {"en": "description", "hi": "विवरण", "mr": "वर्णन"},
    "bank_name": {"en": "bank", "hi": "बैंक", "mr": "बँक"},
    "account_no": {"en": "account number", "hi": "खाता नंबर", "mr": "खाते क्रमांक"},
    "ifsc_code": {"en": "IFSC", "hi": "IFSC", "mr": "IFSC"},
    "upi_id": {"en": "UPI", "hi": "UPI", "mr": "UPI"},
    "name": {"en": "name", "hi": "नाम", "mr": "नाव"},
}

MASTER_MESSAGES: dict[str, dict[str, str]] = {
    # ---- results ------------------------------------------------------------------
    "m_added": {"en": "Added {entity} {name}.", "hi": "{entity} {name} जोड़ दिया।", "mr": "{entity} {name} जोडले."},
    "m_updated": {"en": "Updated {entity} {name}: {changes}.", "hi": "{entity} {name} अपडेट किया: {changes}।", "mr": "{entity} {name} अपडेट केले: {changes}."},
    "m_deleted": {"en": "Deleted {entity} {name}.", "hi": "{entity} {name} हटा दिया।", "mr": "{entity} {name} काढले."},
    "m_deactivated": {"en": "Deactivated {entity} {name}.", "hi": "{entity} {name} बंद कर दिया।", "mr": "{entity} {name} बंद केले."},
    "m_opening_stock": {
        "en": "Stock added: {qty} {unit} of {product} at {location} (batch {batch}). Now {total} there.",
        "hi": "{product} के {qty} {unit} {location} में जोड़ दिए (बैच {batch})। अब वहाँ {total}।",
        "mr": "{product} चे {qty} {unit} {location} मध्ये जोडले (बॅच {batch}). आता तिथे {total}.",
    },
    "m_location_set": {"en": "Stock location set to {name}.", "hi": "स्टॉक लोकेशन {name} कर दिया।", "mr": "स्टॉक लोकेशन {name} केले."},
    "m_created_side": {"en": "Also created {what}.", "hi": "साथ में {what} भी बनाया।", "mr": "सोबत {what} पण बनवले."},
    # ---- confirmation questions -------------------------------------------------------
    "m_confirm_add": {"en": "Add {entity} {summary}? Say yes or no.", "hi": "{entity} {summary} जोड़ूँ? हाँ या नहीं बोलें।", "mr": "{entity} {summary} जोडू? हो किंवा नाही म्हणा."},
    "m_confirm_update": {"en": "Change {entity} {name}: {summary}? Say yes or no.", "hi": "{entity} {name} में बदलूँ: {summary}? हाँ या नहीं बोलें।", "mr": "{entity} {name} मध्ये बदलू: {summary}? हो किंवा नाही म्हणा."},
    "m_confirm_delete": {"en": "Delete {entity} {name}? Say yes or no.", "hi": "{entity} {name} हटाऊँ? हाँ या नहीं बोलें।", "mr": "{entity} {name} काढू? हो किंवा नाही म्हणा."},
    "m_confirm_deactivate": {"en": "Deactivate {entity} {name}? Say yes or no.", "hi": "{entity} {name} बंद करूँ? हाँ या नहीं बोलें।", "mr": "{entity} {name} बंद करू? हो किंवा नाही म्हणा."},
    "m_confirm_stock": {"en": "Add {summary}? Say yes or no.", "hi": "{summary} जोड़ूँ? हाँ या नहीं बोलें।", "mr": "{summary} जोडू? हो किंवा नाही म्हणा."},
    "m_declined": {"en": "Okay, nothing was changed.", "hi": "ठीक है, कुछ नहीं बदला।", "mr": "ठीक आहे, काही बदलले नाही."},
    "m_need_name": {"en": "Which {entity}? Please say the name.", "hi": "कौन सा {entity}? नाम बोलें।", "mr": "कोणते {entity}? नाव सांगा."},
    "m_pick": {"en": "Which {entity}? {options}", "hi": "कौन सा {entity}? {options}", "mr": "कोणते {entity}? {options}"},
    "m_not_found": {"en": "I could not find {entity} {name}.", "hi": "{entity} {name} नहीं मिला।", "mr": "{entity} {name} सापडले नाही."},
    "m_nothing_to_change": {"en": "Tell me what to change, for example phone, city or price.", "hi": "क्या बदलना है बताइए, जैसे फोन, शहर या रेट।", "mr": "काय बदलायचे ते सांगा, उदा. फोन, शहर किंवा दर."},
    # ---- errors (also raised by the REST API) ---------------------------------------------
    "party_exists": {"en": "A {entity} named {name} already exists.", "hi": "{name} नाम का {entity} पहले से है।", "mr": "{name} नावाचे {entity} आधीच आहे."},
    "product_exists": {"en": "A product named {name} already exists.", "hi": "{name} नाम का प्रोडक्ट पहले से है।", "mr": "{name} नावाचे प्रोडक्ट आधीच आहे."},
    "sku_exists": {"en": "Product code {name} is already used.", "hi": "प्रोडक्ट कोड {name} पहले से है।", "mr": "प्रोडक्ट कोड {name} आधीच वापरला आहे."},
    "location_exists": {"en": "A stock location named {name} already exists.", "hi": "{name} नाम का स्टॉक लोकेशन पहले से है।", "mr": "{name} नावाचे स्टॉक लोकेशन आधीच आहे."},
    "category_exists": {"en": "Category {name} already exists.", "hi": "कैटेगरी {name} पहले से है।", "mr": "कॅटेगरी {name} आधीच आहे."},
    "unit_exists": {"en": "Unit {name} already exists.", "hi": "यूनिट {name} पहले से है।", "mr": "युनिट {name} आधीच आहे."},
    "location_limit": {
        "en": "Maximum {max} stock locations are allowed.",
        "hi": "ज़्यादा से ज़्यादा {max} स्टॉक लोकेशन रख सकते हैं।",
        "mr": "जास्तीत जास्त {max} स्टॉक लोकेशन ठेवता येतात.",
    },
    "location_has_stock": {
        "en": "Stock location {name} still has {qty} in stock, so it cannot be deleted.",
        "hi": "स्टॉक लोकेशन {name} में अभी {qty} स्टॉक है, इसलिए हटा नहीं सकते।",
        "mr": "स्टॉक लोकेशन {name} मध्ये अजून {qty} स्टॉक आहे, म्हणून काढता येत नाही.",
    },
    "location_in_use": {
        "en": "Stock location {name} is used in {count} bill(s), so it cannot be deleted. Deactivate it instead.",
        "hi": "स्टॉक लोकेशन {name} {count} बिल में इस्तेमाल हुआ है, हटा नहीं सकते। इसे बंद कर दें।",
        "mr": "स्टॉक लोकेशन {name} {count} बिलांत वापरले आहे, काढता येत नाही. त्याऐवजी बंद करा.",
    },
    "location_last": {"en": "At least one stock location must remain.", "hi": "कम से कम एक स्टॉक लोकेशन रहना ज़रूरी है।", "mr": "किमान एक स्टॉक लोकेशन असणे आवश्यक आहे."},
    "party_in_use": {
        "en": "{name} has {count} saved bill(s), so it cannot be deleted. Deactivate it instead.",
        "hi": "{name} के {count} सेव बिल हैं, हटा नहीं सकते। इसे बंद कर दें।",
        "mr": "{name} चे {count} सेव्ह बिल आहेत, काढता येत नाही. त्याऐवजी बंद करा.",
    },
    "party_type_locked": {
        "en": "Customer / supplier type cannot be changed because bills exist for {name}.",
        "hi": "{name} के बिल मौजूद हैं, इसलिए ग्राहक / सप्लायर का प्रकार नहीं बदल सकते।",
        "mr": "{name} चे बिल असल्याने ग्राहक / पुरवठादार प्रकार बदलता येत नाही.",
    },
    "product_in_use": {
        "en": "{name} is used in {count} saved bill(s), so it cannot be deleted. Deactivate it instead.",
        "hi": "{name} {count} सेव बिल में है, हटा नहीं सकते। इसे बंद कर दें।",
        "mr": "{name} {count} सेव्ह बिलांत आहे, काढता येत नाही. त्याऐवजी बंद करा.",
    },
    "product_has_stock": {
        "en": "{name} still has {qty} in stock, so it cannot be deleted. Deactivate it instead.",
        "hi": "{name} का {qty} स्टॉक बाकी है, हटा नहीं सकते। इसे बंद कर दें।",
        "mr": "{name} चा {qty} स्टॉक शिल्लक आहे, काढता येत नाही. त्याऐवजी बंद करा.",
    },
    "category_in_use": {
        "en": "Category {name} is assigned to {count} product(s) and cannot be deleted.",
        "hi": "कैटेगरी {name} {count} प्रोडक्ट में लगी है, हटा नहीं सकते।",
        "mr": "कॅटेगरी {name} {count} प्रोडक्टला लावली आहे, काढता येत नाही.",
    },
    "unit_in_use": {
        "en": "Unit {name} is assigned to {count} product(s) and cannot be deleted.",
        "hi": "यूनिट {name} {count} प्रोडक्ट में लगी है, हटा नहीं सकते।",
        "mr": "युनिट {name} {count} प्रोडक्टला लावले आहे, काढता येत नाही.",
    },
    "bad_gstin": {"en": "GSTIN {value} is not valid (15 characters, like 27ABCDE1234F1Z5).", "hi": "GSTIN {value} सही नहीं है (15 अक्षर, जैसे 27ABCDE1234F1Z5)।", "mr": "GSTIN {value} बरोबर नाही (15 अक्षरे, उदा. 27ABCDE1234F1Z5)."},
    "bad_phone": {"en": "Phone number {value} is not valid. Use a 10 digit mobile number.", "hi": "फोन नंबर {value} सही नहीं है। 10 अंकों का मोबाइल नंबर दें।", "mr": "फोन नंबर {value} बरोबर नाही. 10 अंकी मोबाइल नंबर द्या."},
    "bad_value": {"en": "{field}: {value} is not valid.", "hi": "{field}: {value} सही नहीं है।", "mr": "{field}: {value} बरोबर नाही."},
    "adjust_negative": {
        "en": "That would take batch {batch} below zero (only {stock} there).",
        "hi": "इससे बैच {batch} शून्य से नीचे चला जाएगा (वहाँ सिर्फ {stock} है)।",
        "mr": "यामुळे बॅच {batch} शून्याच्या खाली जाईल (तिथे फक्त {stock} आहे).",
    },
    "no_location": {"en": "Add a stock location first.", "hi": "पहले स्टॉक लोकेशन जोड़ें।", "mr": "आधी स्टॉक लोकेशन जोडा."},
    "location_switch_blocked": {
        "en": "Remove the items before changing the stock location.",
        "hi": "स्टॉक लोकेशन बदलने से पहले आइटम हटाएँ।",
        "mr": "स्टॉक लोकेशन बदलण्यापूर्वी आयटम काढा.",
    },
    "group_exists": {"en": "Account group {name} already exists.", "hi": "अकाउंट ग्रुप {name} पहले से है।", "mr": "अकाउंट ग्रुप {name} आधीच आहे."},
    "group_fixed_edit": {"en": "Fixed groups cannot be changed.", "hi": "फिक्स्ड ग्रुप बदले नहीं जा सकते।", "mr": "फिक्स्ड ग्रुप बदलता येत नाहीत."},
    "group_fixed_delete": {"en": "Fixed groups cannot be deleted.", "hi": "फिक्स्ड ग्रुप हटाए नहीं जा सकते।", "mr": "फिक्स्ड ग्रुप काढता येत नाहीत."},
    "group_has_ledgers": {
        "en": "Group {name} has {count} ledger(s) and cannot be deleted.",
        "hi": "ग्रुप {name} में {count} लेजर हैं, हटा नहीं सकते।",
        "mr": "ग्रुप {name} मध्ये {count} लेजर आहेत, काढता येत नाही.",
    },
    "group_has_children": {
        "en": "Group {name} has {count} child group(s) under it and cannot be deleted.",
        "hi": "ग्रुप {name} के नीचे {count} ग्रुप हैं, हटा नहीं सकते।",
        "mr": "ग्रुप {name} खाली {count} ग्रुप आहेत, काढता येत नाही.",
    },
    "group_loop": {"en": "A group cannot sit under itself or one of its own child groups.", "hi": "ग्रुप अपने ही नीचे नहीं रखा जा सकता।", "mr": "ग्रुप स्वतःच्याच खाली ठेवता येत नाही."},
    "group_not_found": {"en": "Account group {name} not found.", "hi": "अकाउंट ग्रुप {name} नहीं मिला।", "mr": "अकाउंट ग्रुप {name} सापडला नाही."},
    "bad_nature": {"en": "Nature must be one of: Assets, Liabilities, Income, Expenses.", "hi": "प्रकार इनमें से एक हो: Assets, Liabilities, Income, Expenses।", "mr": "प्रकार यापैकी एक असावा: Assets, Liabilities, Income, Expenses."},
    "ledger_exists": {"en": "Ledger {name} already exists.", "hi": "लेजर {name} पहले से है।", "mr": "लेजर {name} आधीच आहे."},
    "ledger_fixed_delete": {"en": "Ledger can't be deleted.", "hi": "यह लेजर हटाया नहीं जा सकता।", "mr": "हा लेजर काढता येत नाही."},
    "ledger_needs_group": {"en": "Group name is required for a ledger.", "hi": "लेजर के लिए ग्रुप ज़रूरी है।", "mr": "लेजरसाठी ग्रुप आवश्यक आहे."},
    "bad_pan": {"en": "PAN {value} is not valid (like ABCDE1234F).", "hi": "PAN {value} सही नहीं है (जैसे ABCDE1234F)।", "mr": "PAN {value} बरोबर नाही (उदा. ABCDE1234F)."},
    "bad_ifsc": {"en": "Invalid IFSC code {value} (like SBIN0001234).", "hi": "IFSC कोड {value} सही नहीं है (जैसे SBIN0001234)।", "mr": "IFSC कोड {value} बरोबर नाही (उदा. SBIN0001234)."},
    "bad_account_no": {"en": "Account number must be 9–18 digits.", "hi": "खाता नंबर 9–18 अंकों का होना चाहिए।", "mr": "खाते क्रमांक 9–18 अंकी असावा."},
    "bad_upi": {"en": "Invalid UPI ID {value} (like name@bank).", "hi": "UPI ID {value} सही नहीं है (जैसे name@bank)।", "mr": "UPI ID {value} बरोबर नाही (उदा. name@bank)."},
    "bad_dr_cr": {"en": "Balance type must be DR or CR.", "hi": "बैलेंस प्रकार DR या CR होना चाहिए।", "mr": "बॅलन्स प्रकार DR किंवा CR असावा."},
    "location_not_found": {"en": "Stock location {name} not found.", "hi": "स्टॉक लोकेशन {name} नहीं मिला।", "mr": "स्टॉक लोकेशन {name} सापडले नाही."},
}


class MasterError(Exception):
    """A master-data rule failure: `key` is a MASTER_MESSAGES key, `status` the HTTP code for the REST API."""

    def __init__(self, key: str, status: int = 409, **params: object) -> None:
        super().__init__(key)
        self.key = key
        self.status = status
        self.params = params

    def message(self, lang: str = "en") -> str:
        template = MASTER_MESSAGES.get(self.key, {}).get(lang) or MASTER_MESSAGES.get(self.key, {}).get("en") or self.key
        return template.format(**{k: _fmt(v) for k, v in self.params.items()})


def _fmt(value: object) -> object:
    if isinstance(value, float):
        return int(value) if value == int(value) else round(value, 3)
    return value
