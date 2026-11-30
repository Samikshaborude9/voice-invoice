-- =============================================================================
-- 002 — SoulAgroNexus-grade sales & purchase: batches, tax split, payments, returns.
-- Additive and idempotent. Applied by scripts/init_db.py after schema.sql.
-- =============================================================================

-- ---------- Firm (own state decides CGST+SGST vs IGST) -------------------------------
CREATE TABLE IF NOT EXISTS firm_settings (
    id          SMALLINT PRIMARY KEY DEFAULT 1 CHECK (id = 1),
    firm_name   VARCHAR(150) NOT NULL DEFAULT 'My Agro Shop',
    gstin       VARCHAR(20),
    state_code  VARCHAR(2)   NOT NULL DEFAULT '27'
);

-- ---------- Parties: state, credit limit, opening balance ---------------------------------
ALTER TABLE parties ADD COLUMN IF NOT EXISTS gst_state_code  VARCHAR(2);
ALTER TABLE parties ADD COLUMN IF NOT EXISTS credit_limit    NUMERIC(14,2);          -- NULL/0 = no limit
ALTER TABLE parties ADD COLUMN IF NOT EXISTS opening_balance NUMERIC(14,2) NOT NULL DEFAULT 0;  -- amount owed (customer owes us / we owe supplier)

-- ---------- Stock batches (one row per purchased batch) -------------------------------------
CREATE TABLE IF NOT EXISTS stock_batches (
    id                  SERIAL PRIMARY KEY,
    product_id          INTEGER NOT NULL REFERENCES products (id),
    batch_no            VARCHAR(50) NOT NULL,
    mfg_date            DATE,
    exp_date            DATE NOT NULL DEFAULT DATE '2099-12-31',   -- 2099-12-31 = does not expire
    mrp                 NUMERIC(12,2) NOT NULL DEFAULT 0,
    purchase_rate       NUMERIC(12,2) NOT NULL DEFAULT 0,
    sale_rate_cash      NUMERIC(12,2) NOT NULL DEFAULT 0,
    sale_rate_credit    NUMERIC(12,2) NOT NULL DEFAULT 0,
    sale_rate_outlet    NUMERIC(12,2) NOT NULL DEFAULT 0,
    purchase_invoice_id UUID REFERENCES invoices (id),
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_stock_batches_product_batch UNIQUE (product_id, batch_no)
);
CREATE INDEX IF NOT EXISTS ix_stock_batches_product_exp ON stock_batches (product_id, exp_date);

-- ---------- Stock ledger: link to batch, more movement types -----------------------------------
ALTER TABLE stock_movements ADD COLUMN IF NOT EXISTS batch_id INTEGER REFERENCES stock_batches (id);
ALTER TABLE stock_movements DROP CONSTRAINT IF EXISTS stock_movements_movement_type_check;
ALTER TABLE stock_movements ADD CONSTRAINT stock_movements_movement_type_check
    CHECK (movement_type IN ('SALE', 'PURCHASE', 'SALES_RETURN', 'PURCHASE_RETURN', 'OPENING', 'ADJUST'));
CREATE INDEX IF NOT EXISTS ix_stock_movements_batch ON stock_movements (batch_id);

-- ---------- Invoices ---------------------------------------------------------------------------------
ALTER TABLE invoices DROP CONSTRAINT IF EXISTS invoices_bill_type_check;
ALTER TABLE invoices ADD CONSTRAINT invoices_bill_type_check
    CHECK (bill_type IN ('SALES', 'PURCHASE', 'SALES_RETURN', 'PURCHASE_RETURN'));
ALTER TABLE invoices ADD COLUMN IF NOT EXISTS ref_invoice_id     UUID REFERENCES invoices (id);   -- return -> original bill
ALTER TABLE invoices ADD COLUMN IF NOT EXISTS bill_date          DATE NOT NULL DEFAULT CURRENT_DATE;
ALTER TABLE invoices ADD COLUMN IF NOT EXISTS tax_type           CHAR(1) NOT NULL DEFAULT 'E';   -- E exclusive | I inclusive | N no tax
ALTER TABLE invoices ADD COLUMN IF NOT EXISTS rate_type          VARCHAR(10) NOT NULL DEFAULT 'CASH';  -- CASH | CREDIT | OUTLET | MRP
ALTER TABLE invoices ADD COLUMN IF NOT EXISTS pay_mode           VARCHAR(10) NOT NULL DEFAULT 'CASH';  -- CASH | CREDIT
ALTER TABLE invoices ADD COLUMN IF NOT EXISTS payment_term       VARCHAR(40);
ALTER TABLE invoices ADD COLUMN IF NOT EXISTS cash_paid          NUMERIC(14,2) NOT NULL DEFAULT 0;
ALTER TABLE invoices ADD COLUMN IF NOT EXISTS bank_paid          NUMERIC(14,2) NOT NULL DEFAULT 0;
ALTER TABLE invoices ADD COLUMN IF NOT EXISTS bank_mode          VARCHAR(30);                      -- UPI / NEFT / cheque ...
ALTER TABLE invoices ADD COLUMN IF NOT EXISTS credit_amount      NUMERIC(14,2) NOT NULL DEFAULT 0; -- unpaid (udhaar) part
ALTER TABLE invoices ADD COLUMN IF NOT EXISTS postage            NUMERIC(14,2) NOT NULL DEFAULT 0;
ALTER TABLE invoices ADD COLUMN IF NOT EXISTS gross_bill_discount NUMERIC(14,2) NOT NULL DEFAULT 0;
ALTER TABLE invoices ADD COLUMN IF NOT EXISTS round_off_manual   NUMERIC(8,2);                     -- NULL = automatic
ALTER TABLE invoices ADD COLUMN IF NOT EXISTS narration          TEXT;
ALTER TABLE invoices ADD COLUMN IF NOT EXISTS vehicle            VARCHAR(40);
ALTER TABLE invoices ADD COLUMN IF NOT EXISTS crop_type          VARCHAR(40);
ALTER TABLE invoices ADD COLUMN IF NOT EXISTS supplier_bill_no   VARCHAR(40);
ALTER TABLE invoices ADD COLUMN IF NOT EXISTS cgst_total         NUMERIC(14,2) NOT NULL DEFAULT 0;
ALTER TABLE invoices ADD COLUMN IF NOT EXISTS sgst_total         NUMERIC(14,2) NOT NULL DEFAULT 0;
ALTER TABLE invoices ADD COLUMN IF NOT EXISTS igst_total         NUMERIC(14,2) NOT NULL DEFAULT 0;

-- ---------- Invoice lines (one line per batch) --------------------------------------------------------
ALTER TABLE invoice_items ADD COLUMN IF NOT EXISTS batch_id     INTEGER REFERENCES stock_batches (id);
ALTER TABLE invoice_items ADD COLUMN IF NOT EXISTS batch_no     VARCHAR(50);
ALTER TABLE invoice_items ADD COLUMN IF NOT EXISTS mfg_date     DATE;
ALTER TABLE invoice_items ADD COLUMN IF NOT EXISTS exp_date     DATE;
ALTER TABLE invoice_items ADD COLUMN IF NOT EXISTS mrp          NUMERIC(12,2) NOT NULL DEFAULT 0;
ALTER TABLE invoice_items ADD COLUMN IF NOT EXISTS free_qty     NUMERIC(14,3) NOT NULL DEFAULT 0;   -- free goods, stock moves, not billed
ALTER TABLE invoice_items ADD COLUMN IF NOT EXISTS scheme_pct   NUMERIC(5,2)  NOT NULL DEFAULT 0;   -- purchase scheme
ALTER TABLE invoice_items ADD COLUMN IF NOT EXISTS scheme_amt   NUMERIC(14,2) NOT NULL DEFAULT 0;
ALTER TABLE invoice_items ADD COLUMN IF NOT EXISTS cgst_amt     NUMERIC(14,2) NOT NULL DEFAULT 0;
ALTER TABLE invoice_items ADD COLUMN IF NOT EXISTS sgst_amt     NUMERIC(14,2) NOT NULL DEFAULT 0;
ALTER TABLE invoice_items ADD COLUMN IF NOT EXISTS igst_amt     NUMERIC(14,2) NOT NULL DEFAULT 0;
ALTER TABLE invoice_items ADD COLUMN IF NOT EXISTS sale_rate_cash   NUMERIC(12,2);   -- purchase lines: rates for the new batch
ALTER TABLE invoice_items ADD COLUMN IF NOT EXISTS sale_rate_credit NUMERIC(12,2);
ALTER TABLE invoice_items ADD COLUMN IF NOT EXISTS sale_rate_outlet NUMERIC(12,2);
ALTER TABLE invoice_items ADD COLUMN IF NOT EXISTS ref_item_id  UUID REFERENCES invoice_items (id);  -- return line -> original line
ALTER TABLE invoice_items ADD COLUMN IF NOT EXISTS returned_qty NUMERIC(14,3) NOT NULL DEFAULT 0;     -- on the ORIGINAL line
ALTER TABLE invoice_items DROP CONSTRAINT IF EXISTS invoice_items_quantity_check;
ALTER TABLE invoice_items ADD CONSTRAINT invoice_items_quantity_check CHECK (quantity >= 0);
CREATE INDEX IF NOT EXISTS ix_invoice_items_batch ON invoice_items (batch_id);

-- ---------- Widen type columns: 'PURCHASE_RETURN' is 15 characters ----------------------------------
ALTER TABLE invoices         ALTER COLUMN bill_type     TYPE VARCHAR(20);
ALTER TABLE bill_sequences   ALTER COLUMN bill_type     TYPE VARCHAR(20);
ALTER TABLE stock_movements  ALTER COLUMN movement_type TYPE VARCHAR(20);
