# VoiceBill — voice-first billing for Indian businesses

Create **sales and purchase bills by speaking** Hindi, Marathi, English or a mix. The app understands
customers, products, quantity, rate, GST, discount and freight, checks them against your catalog, asks a
short question when something is unclear, and saves only after an explicit **Yes / Haan / Ho**.

```
frontend/   React + Vite + Tailwind v4 + shadcn/ui   (mic, live invoice, saved bills, catalog)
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
cd backend && pytest -q      # 36 tests: voice flow, Hindi/Marathi/Devanagari, undo, batches/FEFO, tax split, payments, returns, LLM fallback
```

## Known limits (prototype)

* Browser speech recognition has no true auto-detect: **Auto detect** listens in Hindi+English; pick **Marathi** to speak Marathi.
* Speech needs an internet connection and Chrome/Edge. Marathi voice replies use a Hindi voice if no Marathi voice is installed.
* One shared API key (`API_KEY`), no user accounts or multi-shop separation yet.

## Sales & purchase rules (modelled on SoulAgroNexus)

* **Batches:** every purchase line creates (or tops up) a batch — batch no, expiry, MRP, rates. Sales draw from the **earliest-expiry batch first (FEFO)**, split across batches when one runs short (one bill line per batch). Expired batches are never sold. Say `Batch change` to pick another batch.
* **Tax type:** exclusive / inclusive / no tax (`Tax inclusive`, `No tax`). GST is split **CGST + SGST**, or **IGST** when the party's state differs from the firm's (`firm_settings.state_code`).
* **Line extras:** free quantity (`2 free`), scheme % (purchase), MRP, discount %, rate type (cash / credit / outlet / MRP).
* **Bill extras:** freight, postage, bill discount, narration, round off (automatic to the rupee, or `round off 0.45`).
* **Payment:** `Cash 500, bank UPI 300, baki udhaar` splits cash / bank / credit. Credit sales are checked against the customer's credit limit (outstanding + this bill). Cash + bank + credit must equal the total.
* **Returns:** `SB/26-27/0001 return karo` (or *Saved bills → Return items*) creates a return pre-filled from the bill. Sales returns put stock back into the original batch; purchase returns take it out (refused if that batch was already sold). Returns count against the party's balance.
* **Out of scope for now:** editing/cancelling saved bills, challans/quotations, PDF printing, ledger vouchers.

Ports: UI `http://localhost:5180`, API `http://localhost:8010`.
Database changes live in `backend/db/migrations/` and are applied by `python scripts/init_db.py` (additive; `--reset` is the only destructive option and asks first).
