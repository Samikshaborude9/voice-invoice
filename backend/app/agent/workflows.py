"""Guided walkthroughs: the steps the on-screen pointer takes the user through.

Each step names a `data-agent-target` from the catalogue in schemas.TARGETS plus the instruction shown
next to the pointer, in English, Hindi and Marathi. Workflows only point and explain: the user does
every click, and the frontend detects when a step is done. Nothing here changes business data.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.agent.schemas import Guidance, GuidanceStep


@dataclass(frozen=True)
class Step:
    target: str
    text: dict[str, str]  # en / hi / mr
    completion: str | None = None
    wait: bool = True


@dataclass(frozen=True)
class Workflow:
    id: str
    route: str
    title: dict[str, str]
    intro: dict[str, str]
    steps: tuple[Step, ...]


def _bill_steps(purchase: bool) -> tuple[Step, ...]:
    party = "supplier-select" if purchase else "customer-select"
    return (
        Step("create-invoice", {
            "en": f"Click here to start a new {'purchase bill' if purchase else 'sales invoice'}.",
            "hi": f"नया {'परचेज़ बिल' if purchase else 'सेल्स इनवॉइस'} शुरू करने के लिए यहाँ क्लिक कीजिए।",
            "mr": f"नवीन {'खरेदी बिल' if purchase else 'विक्री बिल'} सुरू करण्यासाठी इथे क्लिक करा.",
        }),
        Step(party, {
            "en": "Select the supplier who sent this bill." if purchase else "Select the customer for this invoice.",
            "hi": "यह बिल भेजने वाला सप्लायर चुनिए।" if purchase else "इस इनवॉइस के लिए ग्राहक चुनिए।",
            "mr": "हे बिल पाठवणारा पुरवठादार निवडा." if purchase else "या बिलासाठी ग्राहक निवडा.",
        }),
        Step("add-item", {
            "en": "Click Add item to put a product on the bill.",
            "hi": "बिल में सामान जोड़ने के लिए Add item दबाइए।",
            "mr": "बिलात वस्तू जोडण्यासाठी Add item दाबा.",
        }),
        Step("product-select", {
            "en": "Type the product name and pick it from the list.",
            "hi": "प्रोडक्ट का नाम लिखिए और सूची से चुनिए।",
            "mr": "वस्तूचे नाव टाइप करा आणि यादीतून निवडा.",
        }),
        Step("quantity-input", {
            "en": "Enter the quantity.",
            "hi": "मात्रा (क्वांटिटी) लिखिए।",
            "mr": "नग / प्रमाण लिहा.",
        }),
        *((Step("rate-input", {
            "en": "Enter the purchase rate. Leave it empty to use the last purchase price.",
            "hi": "खरीद का रेट लिखिए। खाली छोड़ेंगे तो पिछला खरीद भाव लगेगा।",
            "mr": "खरेदी दर लिहा. रिकामे ठेवल्यास मागील खरेदी दर वापरला जाईल.",
        }, completion="input", wait=False),) if purchase else ()),
        Step("add-to-bill", {
            "en": "Click Add to bill. Repeat Add item for more products.",
            "hi": "Add to bill दबाइए। और सामान के लिए फिर से Add item दबाइए।",
            "mr": "Add to bill दाबा. आणखी वस्तूंसाठी पुन्हा Add item दाबा.",
        }),
        Step("save-invoice", {
            "en": "Review the bill, then save it when you're ready. Nothing is saved until you click here.",
            "hi": "बिल जाँच लीजिए, फिर तैयार हों तो सेव कीजिए। यहाँ क्लिक करने से पहले कुछ सेव नहीं होता।",
            "mr": "बिल तपासा आणि तयार झाल्यावर सेव करा. इथे क्लिक केल्याशिवाय काहीही सेव होत नाही.",
        }),
    )


def _master_steps(kind: str, add_target: str, name_hint: dict[str, str]) -> tuple[Step, ...]:
    return (
        Step(add_target, {
            "en": f"Click here to add a new {kind}.",
            "hi": f"नया {kind} जोड़ने के लिए यहाँ क्लिक कीजिए।",
            "mr": f"नवीन {kind} जोडण्यासाठी इथे क्लिक करा.",
        }),
        Step("master-name", name_hint),
        Step("master-save", {
            "en": "Fill in any other details you have, then click Save.",
            "hi": "बाकी जानकारी भरिए, फिर Save दबाइए।",
            "mr": "बाकी माहिती भरा, मग Save दाबा.",
        }),
    )


WORKFLOWS: dict[str, Workflow] = {
    w.id: w
    for w in (
        Workflow(
            "sales_invoice", "invoices",
            {"en": "Create a sales invoice", "hi": "सेल्स इनवॉइस बनाइए", "mr": "विक्री बिल तयार करा"},
            {
                "en": "Let's create a sales invoice. Follow the pointer: I'll show you each step, and you do the clicking.",
                "hi": "चलिए सेल्स इनवॉइस बनाते हैं। पॉइंटर के साथ चलिए: मैं हर कदम दिखाऊँगा, क्लिक आप कीजिए।",
                "mr": "चला विक्री बिल तयार करूया. पॉइंटरप्रमाणे चला: मी प्रत्येक पायरी दाखवतो, क्लिक तुम्ही करा.",
            },
            _bill_steps(purchase=False),
        ),
        Workflow(
            "purchase_bill", "bills",
            {"en": "Enter a purchase bill", "hi": "परचेज़ बिल दर्ज कीजिए", "mr": "खरेदी बिल नोंदवा"},
            {
                "en": "Let's enter a purchase bill. Follow the pointer: I'll show you each step, and you do the clicking.",
                "hi": "चलिए परचेज़ बिल दर्ज करते हैं। पॉइंटर के साथ चलिए: मैं हर कदम दिखाऊँगा, क्लिक आप कीजिए।",
                "mr": "चला खरेदी बिल नोंदवूया. पॉइंटरप्रमाणे चला: मी प्रत्येक पायरी दाखवतो, क्लिक तुम्ही करा.",
            },
            _bill_steps(purchase=True),
        ),
        Workflow(
            "add_customer", "customers",
            {"en": "Add a customer", "hi": "ग्राहक जोड़िए", "mr": "ग्राहक जोडा"},
            {
                "en": "I'll show you. First, open the Customers section.",
                "hi": "मैं दिखाता हूँ। पहले Customers खोलते हैं।",
                "mr": "मी दाखवतो. आधी Customers उघडूया.",
            },
            _master_steps("customer", "add-customer", {
                "en": "Type the customer's name.", "hi": "ग्राहक का नाम लिखिए।", "mr": "ग्राहकाचे नाव लिहा.",
            }),
        ),
        Workflow(
            "add_supplier", "suppliers",
            {"en": "Add a supplier", "hi": "सप्लायर जोड़िए", "mr": "पुरवठादार जोडा"},
            {
                "en": "I'll show you. First, open the Suppliers section.",
                "hi": "मैं दिखाता हूँ। पहले Suppliers खोलते हैं।",
                "mr": "मी दाखवतो. आधी Suppliers उघडूया.",
            },
            _master_steps("supplier", "add-supplier", {
                "en": "Type the supplier's name.", "hi": "सप्लायर का नाम लिखिए।", "mr": "पुरवठादाराचे नाव लिहा.",
            }),
        ),
        Workflow(
            "add_product", "items",
            {"en": "Add a product", "hi": "प्रोडक्ट जोड़िए", "mr": "वस्तू जोडा"},
            {
                "en": "I'll show you. First, open Items & stock.",
                "hi": "मैं दिखाता हूँ। पहले Items & stock खोलते हैं।",
                "mr": "मी दाखवतो. आधी Items & stock उघडूया.",
            },
            _master_steps("product", "add-product", {
                "en": "Type the product name. Then set its unit, GST and prices.",
                "hi": "प्रोडक्ट का नाम लिखिए। फिर यूनिट, GST और भाव भरिए।",
                "mr": "वस्तूचे नाव लिहा. मग युनिट, GST आणि दर भरा.",
            }),
        ),
        Workflow(
            "record_payment", "receipts",
            {"en": "Record money received or paid", "hi": "मिला या दिया पैसा दर्ज कीजिए", "mr": "मिळालेले किंवा दिलेले पैसे नोंदवा"},
            {
                "en": "Let's record a payment in Udhaar. Follow the pointer.",
                "hi": "चलिए उधार में पेमेंट दर्ज करते हैं। पॉइंटर के साथ चलिए।",
                "mr": "चला उधारीत पेमेंट नोंदवूया. पॉइंटरप्रमाणे चला.",
            },
            (
                Step("receipt-direction", {
                    "en": "Choose Received for money that came in, or Paid for money you gave.",
                    "hi": "पैसा आया है तो Received, दिया है तो Paid चुनिए।",
                    "mr": "पैसे मिळाले असतील तर Received, दिले असतील तर Paid निवडा.",
                }, completion="manual", wait=False),
                Step("receipt-party", {
                    "en": "Select the customer or supplier.", "hi": "ग्राहक या सप्लायर चुनिए।", "mr": "ग्राहक किंवा पुरवठादार निवडा.",
                }),
                Step("receipt-amount", {"en": "Enter the amount.", "hi": "रकम लिखिए।", "mr": "रक्कम लिहा."}),
                Step("receipt-mode", {
                    "en": "Pick how it was paid: cash, UPI or bank.", "hi": "कैसे मिला: कैश, UPI या बैंक चुनिए।",
                    "mr": "कसे दिले: रोख, UPI की बँक ते निवडा.",
                }, completion="manual", wait=False),
                Step("receipt-save", {
                    "en": "Check the details and click Save when you're ready.",
                    "hi": "जानकारी जाँचिए और तैयार हों तो Save दबाइए।",
                    "mr": "माहिती तपासा आणि तयार झाल्यावर Save दाबा.",
                }),
            ),
        ),
        Workflow(
            "view_report", "reports",
            {"en": "View a report", "hi": "रिपोर्ट देखिए", "mr": "अहवाल पाहा"},
            {
                "en": "Here are your reports. I'll show you how to pick one.",
                "hi": "यह रही आपकी रिपोर्ट। मैं दिखाता हूँ कैसे चुनें।",
                "mr": "हे तुमचे अहवाल. कसे निवडायचे ते दाखवतो.",
            },
            (
                Step("report-kind", {
                    "en": "Choose Sales or Purchase.", "hi": "Sales या Purchase चुनिए।", "mr": "Sales की Purchase निवडा.",
                }, completion="manual", wait=False),
                Step("report-period", {
                    "en": "Pick the period: today, this month, last month, this financial year or your own dates.",
                    "hi": "अवधि चुनिए: आज, यह महीना, पिछला महीना, यह वित्त वर्ष या अपनी तारीखें।",
                    "mr": "कालावधी निवडा: आज, हा महिना, मागील महिना, हे आर्थिक वर्ष किंवा तुमच्या तारखा.",
                }),
            ),
        ),
    )
}


def build(workflow_id: str, lang: str = "en") -> Guidance | None:
    """The validated guidance payload for a workflow, with instructions in `lang` (falls back to English)."""
    wf = WORKFLOWS.get(workflow_id)
    if wf is None:
        return None
    steps = [
        GuidanceStep(
            id=f"step-{i}",
            target=s.target,
            instruction=s.text.get(lang, s.text["en"]),
            waitForUserAction=s.wait,
            completion=s.completion,
            route=wf.route,
        )
        for i, s in enumerate(wf.steps, start=1)
    ]
    return Guidance(enabled=True, workflow=wf.id, title=wf.title.get(lang, wf.title["en"]), steps=steps)


def intro(workflow_id: str, lang: str = "en") -> str:
    wf = WORKFLOWS[workflow_id]
    return wf.intro.get(lang, wf.intro["en"])


def route_of(workflow_id: str) -> str:
    return WORKFLOWS[workflow_id].route
