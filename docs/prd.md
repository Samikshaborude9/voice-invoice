# VoiceBill — PRD (prototype scope)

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

## Success metrics (pilot, 50–100 shops)
≥50% less time per bill · ≥90% of common commands understood · fewer entry errors · ≥80% of testers choose voice over manual entry.

## Main risk
Accents/noise cause misheard items ⇒ mitigations: show recognised text, ask on ambiguity, never guess, preview before save, explicit yes to save/delete, undo.

## Data model
`parties`, `products`, `invoices`, `invoice_items`, `bill_sequences`, `stock_movements`, `command_log` — see `backend/db/schema.sql`.
