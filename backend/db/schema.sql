-- =============================================================================
-- Voice Invoice — Neon Postgres schema
-- Idempotent: safe to run repeatedly.  Apply with:  python scripts/init_db.py
-- All business text (names, units) is stored in English; Hindi/Marathi live
-- only in the alias columns that help speech matching.
-- =============================================================================

CREATE EXTENSION IF NOT EXISTS pgcrypto;   -- gen_random_uuid()

-- ---------- Parties (customers + suppliers) ----------------------------------
CREATE TABLE IF NOT EXISTS parties (
    id            SERIAL PRIMARY KEY,
    name          VARCHAR(150) NOT NULL,
    party_type    VARCHAR(10)  NOT NULL CHECK (party_type IN ('CUSTOMER', 'SUPPLIER')),
    phone         VARCHAR(20),
    gstin         VARCHAR(20),
    city          VARCHAR(80),
    address       VARCHAR(250),
    aliases       JSONB        NOT NULL DEFAULT '[]'::jsonb,   -- spoken variants (Hindi / Marathi / Latin)
    is_active     BOOLEAN      NOT NULL DEFAULT TRUE,
    created_at    TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at    TIMESTAMPTZ  NOT NULL DEFAULT now(),
    CONSTRAINT uq_parties_name_type UNIQUE (name, party_type)
);
CREATE INDEX IF NOT EXISTS ix_parties_type_active ON parties (party_type, is_active);

-- ---------- Products (catalog + stock) ----------------------------------------
CREATE TABLE IF NOT EXISTS products (
    id              SERIAL PRIMARY KEY,
    sku             VARCHAR(30)  NOT NULL UNIQUE,
    name            VARCHAR(150) NOT NULL UNIQUE,              -- canonical English name
    category        VARCHAR(40)  NOT NULL,                     -- Fertilizer / Pesticide / Seed / Equipment
    unit            VARCHAR(20)  NOT NULL DEFAULT 'pcs',       -- pcs / bag / packet / bottle / roll
    hsn_code        VARCHAR(12),
    gst_rate        NUMERIC(5,2) NOT NULL DEFAULT 18 CHECK (gst_rate >= 0 AND gst_rate <= 100),
    sale_price      NUMERIC(12,2) NOT NULL DEFAULT 0 CHECK (sale_price >= 0),
    purchase_price  NUMERIC(12,2) NOT NULL DEFAULT 0 CHECK (purchase_price >= 0),
    stock_qty       NUMERIC(14,3) NOT NULL DEFAULT 0,
    reorder_level   NUMERIC(14,3) NOT NULL DEFAULT 0,
    aliases         JSONB        NOT NULL DEFAULT '[]'::jsonb, -- spoken variants (Hindi / Marathi / Latin)
    is_active       BOOLEAN      NOT NULL DEFAULT TRUE,
    created_at      TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ  NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_products_category ON products (category) WHERE is_active;

-- ---------- Invoices -----------------------------------------------------------
-- A row exists as DRAFT while the user is speaking, and becomes SAVED on confirmation.
CREATE TABLE IF NOT EXISTS invoices (
    id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    bill_type         VARCHAR(10) NOT NULL DEFAULT 'SALES' CHECK (bill_type IN ('SALES', 'PURCHASE')),
    bill_number       VARCHAR(30) UNIQUE,                       -- set only when SAVED, e.g. SB/26-27/0001
    status            VARCHAR(12) NOT NULL DEFAULT 'DRAFT' CHECK (status IN ('DRAFT', 'SAVED', 'CANCELLED')),
    party_id          INTEGER REFERENCES parties (id),
    party_name        VARCHAR(150),                             -- snapshot (English)
    language          VARCHAR(10) NOT NULL DEFAULT 'auto',      -- auto | en | hi | mr
    subtotal          NUMERIC(14,2) NOT NULL DEFAULT 0,         -- sum of qty * rate
    discount_total    NUMERIC(14,2) NOT NULL DEFAULT 0,
    taxable_total     NUMERIC(14,2) NOT NULL DEFAULT 0,
    gst_total         NUMERIC(14,2) NOT NULL DEFAULT 0,
    freight           NUMERIC(14,2) NOT NULL DEFAULT 0,
    round_off         NUMERIC(8,2)  NOT NULL DEFAULT 0,
    grand_total       NUMERIC(14,2) NOT NULL DEFAULT 0,
    notes             TEXT,
    pending           JSONB,                                    -- open question to the user (clarify / confirm)
    current_line_id   UUID,                                     -- the line "it" refers to
    highlight_line_id UUID,                                     -- last changed line (UI highlight)
    version           INTEGER NOT NULL DEFAULT 1,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    saved_at          TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS ix_invoices_status_created ON invoices (status, created_at DESC);
CREATE INDEX IF NOT EXISTS ix_invoices_party ON invoices (party_id);

CREATE TABLE IF NOT EXISTS invoice_items (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    invoice_id      UUID NOT NULL REFERENCES invoices (id) ON DELETE CASCADE,
    line_no         INTEGER NOT NULL,
    product_id      INTEGER NOT NULL REFERENCES products (id),
    product_name    VARCHAR(150) NOT NULL,                      -- snapshot (English catalog name)
    hsn_code        VARCHAR(12),
    unit            VARCHAR(20) NOT NULL DEFAULT 'pcs',
    quantity        NUMERIC(14,3) NOT NULL CHECK (quantity > 0),
    rate            NUMERIC(12,2) NOT NULL CHECK (rate >= 0),
    discount_pct    NUMERIC(5,2)  NOT NULL DEFAULT 0 CHECK (discount_pct >= 0 AND discount_pct <= 100),
    discount_amt    NUMERIC(14,2) NOT NULL DEFAULT 0,
    gst_rate        NUMERIC(5,2)  NOT NULL DEFAULT 0 CHECK (gst_rate >= 0 AND gst_rate <= 100),
    taxable_amt     NUMERIC(14,2) NOT NULL DEFAULT 0,
    gst_amt         NUMERIC(14,2) NOT NULL DEFAULT 0,
    line_total      NUMERIC(14,2) NOT NULL DEFAULT 0,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_invoice_items_line UNIQUE (invoice_id, line_no)
);
CREATE INDEX IF NOT EXISTS ix_invoice_items_invoice ON invoice_items (invoice_id);
CREATE INDEX IF NOT EXISTS ix_invoice_items_product ON invoice_items (product_id);

-- ---------- Bill numbering (per bill type + financial year) -----------------------
CREATE TABLE IF NOT EXISTS bill_sequences (
    bill_type      VARCHAR(10) NOT NULL,
    fin_year       VARCHAR(7)  NOT NULL,                        -- '26-27'
    last_number    INTEGER     NOT NULL DEFAULT 0,
    PRIMARY KEY (bill_type, fin_year)
);

-- ---------- Stock ledger (one row per stock change, written when a bill is SAVED) --
CREATE TABLE IF NOT EXISTS stock_movements (
    id              SERIAL PRIMARY KEY,
    product_id      INTEGER NOT NULL REFERENCES products (id),
    invoice_id      UUID REFERENCES invoices (id),
    movement_type   VARCHAR(10) NOT NULL CHECK (movement_type IN ('SALE', 'PURCHASE', 'ADJUST')),
    qty_change      NUMERIC(14,3) NOT NULL,                     -- negative for sales
    balance_after   NUMERIC(14,3) NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_stock_movements_product ON stock_movements (product_id, created_at DESC);

-- ---------- Voice command audit + undo snapshots ------------------------------------
CREATE TABLE IF NOT EXISTS command_log (
    id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    invoice_id       UUID NOT NULL REFERENCES invoices (id) ON DELETE CASCADE,
    source           VARCHAR(10) NOT NULL DEFAULT 'voice',      -- voice | typed
    raw_text         TEXT NOT NULL,
    normalized_text  TEXT,
    detected_lang    VARCHAR(10),
    parser           VARCHAR(10),                               -- rules | llm | none
    actions          JSONB NOT NULL DEFAULT '[]'::jsonb,        -- structured JSON actions executed
    result_status    VARCHAR(20) NOT NULL,                      -- ok | clarify | confirm | unclear | error
    reply_text       TEXT,
    snapshot_before  JSONB,                                     -- invoice state before the command ("Undo last")
    undone           BOOLEAN NOT NULL DEFAULT FALSE,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_command_log_invoice ON command_log (invoice_id, created_at DESC);
