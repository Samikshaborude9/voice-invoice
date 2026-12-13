# CounterTalk — voice-first billing for Indian businesses

Create **sales and purchase bills by speaking** Hindi, Marathi, English or a mix. The app understands
customers, products, quantity, rate, GST, discount and freight, checks them against your catalog, asks a
short question when something is unclear, and saves only after an explicit **Yes / Haan / Ho**.

```
frontend/   React + Vite + Tailwind v4 + shadcn/ui   (mic, live invoice, saved bills, stock, masters)
backend/    FastAPI + SQLAlchemy                      (voice engine, billing, stock)
            └── db/schema.sql, db/seed.sql            Neon Postgres tables + sample data
docs/       prd.md · product-roadmap.md · design.md
```

## 1. Set up the database (Neon)

1. Create a project at <https://neon.tech> and copy the **connection string**.
2. `cd backend && cp .env.example .env` and paste it as `DATABASE_URL`.
3. Create the tables, columns and sample catalog (18 products, 6 customers, 4 suppliers):

```bash
python -m venv venv && venv\Scripts\activate        # source venv/bin/activate on macOS/Linux
pip install -r requirements.txt
python scripts/init_db.py              # schema.sql + seed.sql — safe to re-run
python scripts/init_db.py --reset      # drop everything and start over (asks first)
```

`db/schema.sql` is the source of truth for the tables: `parties`, `products`, `invoices`, `invoice_items`,
`bill_sequences`, `stock_movements`, `command_log`. Prefer the Neon SQL editor? Paste `schema.sql`, then `seed.sql`.

> No `DATABASE_URL`? The backend falls back to a local SQLite file with the same sample data, so you can try it instantly.

## 2. Run it

```bash
# backend  (http://localhost:8010, docs at /docs)
cd backend && uvicorn app.main:app --reload

# frontend (http://localhost:5180)
cd frontend && cp .env.example .env.local && npm install && npm run dev
```

Use **Chrome or Edge** (they provide the speech-recognition API). No microphone? Type commands in the box under the mic — it uses the same pipeline.

## 3. What you can say

| Say | Result |
|---|---|
| `Rahul ke liye sales bill banao` | Sales bill, customer Rahul Patil |
| `Nexa don nag, 200 rupaye each, 18% GST` | Asks *Nexa 5kg or Nexa 10kg?* → add 2 @ ₹200, GST 18% |
| `Urea ka daha takke discount do` | 10% discount on Urea |
| `Freight pachaas rupaye` | Freight ₹50 |
| `Quantity 12 karo` · `Nexa hata do` · `Discount hata do` | Edit the bill |
| `Undo last` | Reverse the previous command |
| `Save` / `Confirm` → `Yes` / `Haan` / `Ho` | Reads the summary, saves, shows the bill number |
| `Sharma Traders se 50 bag khad kharida, 900 rupaye per bag` | Purchase bill; stock goes **up** on save |

Devanagari works too (`राहुल के लिए सेल्स बिल बनाओ`, `फ्रेट पन्नास रुपये`), and so do numbers like *don = 2, pachchis = 25, don she = 200, dedh = 1.5*.

## 4. How it works

```
mic → browser SpeechRecognition → POST /invoices/{id}/voice
        normalizer  (Devanagari → Latin, number words → digits, spelling variants)
        rule parser (common commands, many actions per sentence)  ──if unclear──▶ LLM → JSON actions
        matching    (fuzzy + phonetic: Vanita/Wanita/Banita → Vanita; ambiguity → question)
        executor    (updates the bill, writes an undo snapshot, replies in your language)
      ◀ invoice + short reply (spoken with speechSynthesis)
```

* **Safety:** unclear speech never edits the bill. Ambiguous products/customers become a numbered question
  ("1. Nexa 5kg or 2. Nexa 10kg" — answer `1`, `pehla` or `batch don`). Saving and deleting need a clear yes.
* **English storage:** saved bills use the catalog's English names, whatever language was spoken.
* **Stock:** saving a sales bill reduces stock (blocked if there isn't enough); a purchase bill increases it. Every change is in `stock_movements`.
* **LLM (optional):** set `AZURE_OPENAI_*` in `backend/.env`. The LLM only returns JSON actions from a fixed schema; they are validated and run through the same executor. Without a key, rules handle everything they understand.

## 5. Tests

```bash
cd backend && pytest -q      # 63 tests: voice flow, Hindi/Marathi/Devanagari, undo, batches/FEFO, tax split, payments, returns, LLM fallback
```

## Known limits (prototype)

* Browser speech recognition has no true auto-detect: **Auto detect** listens in Hindi+English; pick **Marathi** to speak Marathi.
* Speech needs an internet connection and Chrome/Edge. Marathi voice replies use a Hindi voice if no Marathi voice is installed.
* Email/Google login exists, but all users share one data set (no per-shop separation yet). Set `REQUIRE_LOGIN`, `JWT_SECRET` and `API_KEY` before exposing the API.

## Three ways to enter the same thing

Every master and every bill line can be entered by **voice**, by **typing a command**, or with a **form**. They all run the same rules (stock, FEFO batches, GST, validation) and can be mixed on one bill; Undo works for all of them.

* Masters tab: **Add product / customer / supplier / stock location / category / unit** buttons, plus edit, deactivate and delete on every row.
* Bill screen: **Add item** (product search, qty, rate, discount, GST, free qty; purchase adds batch, expiry, MRP, scheme), edit and remove buttons on each line, a quick **add customer / supplier** button next to the party picker, **New** product from inside the item form, and **Freight, discount & payment** (freight, postage, bill discount, cash / bank / credit split, supplier bill no.).

## Masters by voice (modelled on SoulAgroNexus master-data)

Customers, suppliers, products, stock locations, categories, units and opening stock can be added, changed and removed from the **Masters** tab or by speaking. Every spoken master command is read back and saved only after you say yes.

* `New customer Ramesh Patil phone 9876543210 city Pune credit limit 20000`
* `Add supplier Sharma Traders GSTIN 27ABCDE1234F1Z5`
* `New product Urea 45kg category fertilizer unit bag GST 5 percent sale price 270 purchase price 250 opening stock 100`
* `Add stock location Godown 2` (max 5; the first one is the default for sales and purchase)
* `Opening stock Urea 45kg 50 bag batch B1 expiry 12/2027 location Godown 2`
* `Update customer Ramesh phone 9999999999`, `Delete customer Ramesh`, `Deactivate product Urea`
* Bill header: `Location Godown 2` takes the bill's stock from that location (only while the bill has no items).

Accounts masters (SoulAgroNexus AccGroups / AccLedgers), also by voice:

* `New account group Misc Expenses under indirect expenses nature expenses`
* `New ledger Shop Rent group indirect expenses opening balance 5000 dr`
* `New ledger HDFC group bank accounts account number 123456789012 IFSC HDFC0001234`
* `Update ledger Shop Rent pan ABCDE1234F`, `Delete ledger Shop Rent`, `Delete group Misc Expenses`
* Groups 1-28 are fixed (cannot be edited or deleted) and ledgers 1-30 cannot be deleted. A group cannot be deleted while it has ledgers or child groups, cannot move under its own child, and names are unique. Bank ledgers (groups 7 / 8) need a 9-18 digit account number and a valid IFSC; PAN, GSTIN, mobile and UPI are validated. Groups 5, 6, 7, 8, 11, 25 and 26 keep SoulAgroNexus' ids; the other fixed groups are a standard chart of accounts (see `db/migrations/004_acc_group_ledger.sql`).

Same guards as SoulAgroNexus: duplicate names, GSTIN / mobile format, no delete of a party or product used in saved bills (deactivate instead), no delete of a stock location, category or unit that is still in use. Existing databases: `python scripts/init_db.py` applies `db/migrations/003_masters_locations.sql`.

## Sales & purchase rules (modelled on SoulAgroNexus)

* **Batches:** every purchase line creates (or tops up) a batch — batch no, expiry, MRP, rates. Sales draw from the **earliest-expiry batch first (FEFO)**, split across batches when one runs short (one bill line per batch). Expired batches are never sold. Say `Batch change` to pick another batch.
* **Tax type:** exclusive / inclusive / no tax (`Tax inclusive`, `No tax`). GST is split **CGST + SGST**, or **IGST** when the party's state differs from the firm's (`firm_settings.state_code`).
* **Line extras:** free quantity (`2 free`), scheme % (purchase), MRP, discount %, rate type (cash / credit / outlet / MRP).
* **Bill extras:** freight, postage, bill discount, narration, round off (automatic to the rupee, or `round off 0.45`).
* **Payment:** `Cash 500, bank UPI 300, baki udhaar` splits cash / bank / credit. Credit sales are checked against the customer's credit limit (outstanding + this bill). Cash + bank + credit must equal the total.
* **Returns:** `SB/26-27/0001 return karo` (or *Saved bills → Return items*) creates a return pre-filled from the bill. Sales returns put stock back into the original batch; purchase returns take it out (refused if that batch was already sold). Returns count against the party's balance.
* **Out of scope for now:** editing/cancelling saved bills, challans/quotations, ledger vouchers. Saved bills can be printed to PDF and shared on WhatsApp from the bill screen. Browsers without the Web Speech API record audio and use server-side transcription (`POST /api/v1/transcribe`).

Ports: with `docker compose up`, UI `http://localhost:3000` and API `http://localhost:8000`; dev servers use 5180 and 8010.
Database changes live in `backend/db/migrations/` and are applied by `python scripts/init_db.py` (additive; `--reset` is the only destructive option and asks first).
