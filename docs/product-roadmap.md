# Roadmap

Legend: `[x]` done · `[ ]` to do. Items marked *(gap)* were not in the original roadmap; they were found by reviewing the code.

## Phase 1 — Prototype (done)
- [x] Neon schema + seed script (`backend/db/*.sql`, `scripts/init_db.py`)
- [x] Backend: normalizer (Hindi/Marathi/English, Devanagari), rule parser, fuzzy/phonetic matching, executor, undo, save + stock
- [x] LLM fallback returning validated JSON actions
- [x] React + Tailwind + shadcn UI: mic, live invoice, clarification card, saved bills, catalog
- [x] 22 automated tests covering the flow in the brief

## Phase 2 — Pilot hardening

### 2.1 Accounts and security
- [ ] Per-shop accounts (login) and data separation: add `shop_id` to every table and filter every query by it
- [ ] Replace the shared `API_KEY` header with per-user auth (JWT or session)
- [ ] Roles: owner vs staff (staff cannot edit the catalog or see all bills)
- [ ] Rate-limit the `/voice` endpoint (it can call the paid LLM)
- [ ] *(gap)* Tighten CORS and `allow_credentials` for production origins

### 2.2 Catalog management
- [x] Add / edit / deactivate / delete products in the UI (Masters tab)
- [x] Add / edit / deactivate / delete customers and suppliers in the UI
- [x] Stock locations (godowns): max 5, default for sales / purchase, per-location stock, chosen on every bill (rules from SoulAgroNexus)
- [x] Categories and units as masters; a new category / unit spoken while adding a product is created on the way
- [x] Add / update / delete / deactivate every master by voice, always read back and saved only after "yes"
- [x] Opening-stock entry (voice + `POST /stock/opening`) and manual adjustment (`POST /stock/adjust`, writes `stock_movements`)
- [x] Account groups (28 fixed + custom, parent / nature / gross-profit flag) and ledgers (bank, PAN, GSTIN, opening balance Dr/Cr) in Masters, UI + voice
- [ ] Post sales / purchase / payments to ledgers (vouchers): ledgers are masters only for now
- [ ] Manual stock-adjustment screen in the UI (the API exists)
- [ ] CSV import for the product and party lists (SoulAgroNexus has `*-bulk-upload`)

### 2.3 Billing features
- [ ] Payments and credit (udhaar) per customer: amount received, balance due, ledger
- [ ] Printable PDF invoice
- [ ] WhatsApp share of the invoice
- [ ] Shop details on the invoice (name, address, GSTIN, logo)
- [ ] *(gap)* Cancel or reverse a saved bill (stock is restored, credit note). Saved bills can't be deleted today.
- [ ] *(gap)* Sales / purchase returns
- [ ] *(gap)* Edit a draft after a reload: resume the open draft instead of starting a new one
- [ ] *(gap)* Search, date filter and pagination on saved bills (the list is capped at 200)

### 2.4 Voice quality
- [ ] Server-side speech-to-text (Azure or Google) for better accent and Marathi accuracy and true language auto-detect
- [ ] Speech fallback for browsers without SpeechRecognition (Safari, Firefox)
- [ ] *(gap)* Review the number-word, tax-phrase and lexicon tables with real shopkeeper speech samples
- [ ] *(gap)* Use `command_log` to find the phrases that were misunderstood and add them to the test set

### 2.5 Analytics for the pilot
- [ ] Track time per bill
- [ ] Track the % of commands understood (rule-parsed vs LLM vs failed)
- [ ] Track voice vs typed usage
- [ ] Simple dashboard or export for the pilot metrics (≥50% faster, ≥90% understood, ≥80% prefer voice)

### 2.6 Engineering and release
- [ ] *(gap)* API tests for the REST endpoints (products, parties, PATCH, DELETE, undo, auth); the current 22 tests cover the voice flow and LLM fallback only
- [ ] *(gap)* Frontend tests (hooks, the voice panel, invoice preview)
- [ ] *(gap)* Database migrations (Alembic). Today the schema is `schema.sql` plus `create_all` on SQLite, so the two can drift apart.
- [ ] *(gap)* Tests against Postgres, not only SQLite
- [ ] *(gap)* CI pipeline: pytest, oxlint, type-check and build on every push
- [ ] *(gap)* Dockerfiles and a deploy setup for the backend and frontend (Neon database already assumed)
- [ ] *(gap)* Structured logging and error tracking; the logged raw speech may be personal data, so decide a retention period
- [ ] *(gap)* Remove `venv/`, `.pytest_cache/`, the dev SQLite file and `pip.log` from the project folder and add a root `.gitignore`. There is no git repo yet.
- [ ] *(gap)* Refresh the README: it says the Catalog tab and shared key are prototype limits, so update it as Phase 2 lands

## Phase 3 — After the pilot (ideas, not committed)
- [ ] GST reports (GSTR-1 style summaries) and e-invoice / e-way bill integration
- [ ] Barcode scanning
- [ ] Multi-branch and multi-warehouse stock
- [ ] Mobile app or PWA with offline drafts
- [ ] More languages (Gujarati, Tamil, Telugu, Kannada)
