# CounterTalk — PRD (prototype scope)

**Problem.** Small Indian businesses lose time and make errors typing bills (customer, product, qty, price, GST, discount).
**Solution.** Create sales/purchase bills by speaking Hindi, Marathi, English or a mix; review live; save only after explicit confirmation.

## Users
Retailers, wholesalers, dealers, distributors, small manufacturers (kirana, hardware, agri-input) and their shop staff.

## Must-haves (all built)
- Mic button, live recognised text ("Listening..."), live invoice preview, Sales/Purchase switch, language: Auto / English / Hindi / Marathi.
- Voice commands: set customer/supplier, add item (qty, rate, GST), discount %, freight, change quantity, remove item, clear discount, undo last, save/confirm, yes/no, pick option by number/ordinal.
- Every command: green confirmation + spoken reply in the selected language; latest changed line highlighted; totals always current (subtotal, discount, GST, freight, grand total).
- Catalog matching with fuzzy/phonetic names; ambiguity ⇒ numbered question; empty/unclear ⇒ "Sorry, I didn't catch that. Please say it again." and no change.
- Typed fallback using the same pipeline. Saved data in English catalog names.
- Purchase bills raise stock; sales bills lower it; bill numbers per type + financial year (SB/26-27/0001).
- Rules for common commands + LLM returning structured JSON actions for complex sentences (multi-action).

## Masters (all by voice or by form)
Customers, suppliers, products, stock locations, categories, units, opening stock. Rules follow SoulAgroNexus (`nest_api/src/master-data`):
- Stock location: max 5, name unique, one default for sales and one for purchase, cannot be deleted while it holds stock or bills use it. Each bill takes stock from one location (default by bill type; "location Godown 2" changes it while the bill is empty). Stock, FEFO batch choice and the save-time stock check are per location.
- Party: (name, type) unique, mobile (10 digits) and GSTIN validated, type locked once bills exist, cannot be deleted once it has saved bills (deactivate instead).
- Product: name unique, category and unit are masters, cannot be deleted while used in saved bills or while stock is left.
- Category / unit: name unique, cannot be deleted while products use them.
- Voice: "new customer Ramesh Patil phone 9876543210 city Pune credit limit 20000", "add supplier Sharma Traders gstin 27ABCDE1234F1Z5", "new product Urea 45kg category fertilizer unit bag gst 5 percent sale price 270 purchase price 250 opening stock 100", "add stock location Godown 2", "new category Seeds", "update customer Ramesh phone 9999999999", "delete customer Ramesh", "deactivate product Urea", "opening stock Urea 45kg 50 bag batch B1 expiry 12/2027 location Godown 2". Hindi / Marathi work the same way (नया ग्राहक … जोड़ो). A master command is read back ("Add customer Ramesh Patil, phone …? Say yes or no.") and nothing is written before the yes. "add urea 2 bag" and "customer rahul" stay billing commands; "add product …" needs the word new/create ("new product …").

## Success metrics (pilot, 50–100 shops)
≥50% less time per bill · ≥90% of common commands understood · fewer entry errors · ≥80% of testers choose voice over manual entry.

## Main risk
Accents/noise cause misheard items ⇒ mitigations: show recognised text, ask on ambiguity, never guess, preview before save, explicit yes to save/delete, undo.

## Data model
`parties`, `products`, `stock_locations`, `categories`, `units`, `invoices`, `invoice_items`, `stock_batches`, `bill_sequences`, `stock_movements`, `command_log` — see `backend/db/schema.sql`.
