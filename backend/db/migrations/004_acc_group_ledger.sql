-- =============================================================================
-- 004 — Account groups + ledgers (SoulAgroNexus AccGroups / AccLedgers).
-- Groups 1-28 and ledgers 1-30 are fixed (not editable / not deletable). Idempotent.
-- Group ids 5,6 (expenses) 7,8 (bank) 11 (cash) 25,26 (debtors / creditors) match SoulAgroNexus' filters.
-- =============================================================================

CREATE TABLE IF NOT EXISTS acc_groups (
    id                   INTEGER PRIMARY KEY,
    name                 VARCHAR(100) NOT NULL,
    under_group_id       INTEGER REFERENCES acc_groups (id),
    affect_gross_profit  CHAR(1) NOT NULL DEFAULT 'N',
    nature               VARCHAR(30) NOT NULL DEFAULT '',
    aliases              JSONB NOT NULL DEFAULT '[]'::jsonb,
    CONSTRAINT uq_acc_groups_name UNIQUE (name)
);

CREATE TABLE IF NOT EXISTS acc_ledgers (
    id               INTEGER PRIMARY KEY,
    name             VARCHAR(150) NOT NULL,
    group_id         INTEGER NOT NULL REFERENCES acc_groups (id),
    contact          VARCHAR(20),
    gstin            VARCHAR(20),
    pan              VARCHAR(10),
    address          VARCHAR(250),
    email            VARCHAR(100),
    gst_state_code   VARCHAR(2),
    credit_limit     NUMERIC(14,2),
    opening_balance  NUMERIC(14,2) NOT NULL DEFAULT 0,
    dr_cr_type       VARCHAR(2) NOT NULL DEFAULT 'DR' CHECK (dr_cr_type IN ('DR', 'CR')),
    opening_as_on    DATE,
    description      VARCHAR(250),
    bank_name        VARCHAR(80),
    account_no       VARCHAR(18),
    ifsc_code        VARCHAR(11),
    upi_id           VARCHAR(80),
    is_default_bank  BOOLEAN NOT NULL DEFAULT FALSE,
    aliases          JSONB NOT NULL DEFAULT '[]'::jsonb,
    is_active        BOOLEAN NOT NULL DEFAULT TRUE,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_acc_ledgers_name UNIQUE (name)
);
CREATE INDEX IF NOT EXISTS ix_acc_ledgers_group ON acc_ledgers (group_id);

INSERT INTO acc_groups (id, name, under_group_id, affect_gross_profit, nature) VALUES
 (1,  'Capital Account',     NULL, 'N', 'Liabilities'),
 (2,  'Current Assets',      NULL, 'N', 'Assets'),
 (3,  'Current Liabilities', NULL, 'N', 'Liabilities'),
 (4,  'Fixed Assets',        NULL, 'N', 'Assets'),
 (5,  'Direct Expenses',     NULL, 'Y', 'Expenses'),
 (6,  'Indirect Expenses',   NULL, 'N', 'Expenses'),
 (7,  'Bank Accounts',       2,    'N', 'Assets'),
 (8,  'Bank OD Accounts',    3,    'N', 'Liabilities'),
 (9,  'Direct Incomes',      NULL, 'Y', 'Income'),
 (10, 'Indirect Incomes',    NULL, 'N', 'Income'),
 (11, 'Cash-in-Hand',        2,    'N', 'Assets'),
 (12, 'Deposits (Asset)',    2,    'N', 'Assets'),
 (13, 'Duties & Taxes',      3,    'N', 'Liabilities'),
 (14, 'Loans & Advances (Asset)', 2, 'N', 'Assets'),
 (15, 'Loans (Liability)',   NULL, 'N', 'Liabilities'),
 (16, 'Investments',         NULL, 'N', 'Assets'),
 (17, 'Misc. Expenses (Asset)', NULL, 'N', 'Assets'),
 (18, 'Provisions',          3,    'N', 'Liabilities'),
 (19, 'Purchase Accounts',   NULL, 'Y', 'Expenses'),
 (20, 'Reserves & Surplus',  1,    'N', 'Liabilities'),
 (21, 'Retained Earnings',   1,    'N', 'Liabilities'),
 (22, 'Sales Accounts',      NULL, 'Y', 'Income'),
 (23, 'Secured Loans',       15,   'N', 'Liabilities'),
 (24, 'Stock-in-Hand',       2,    'Y', 'Assets'),
 (25, 'Sundry Debtors',      2,    'N', 'Assets'),
 (26, 'Sundry Creditors',    3,    'N', 'Liabilities'),
 (27, 'Suspense A/c',        NULL, 'N', 'Assets'),
 (28, 'Unsecured Loans',     15,   'N', 'Liabilities')
ON CONFLICT (id) DO NOTHING;

INSERT INTO acc_ledgers (id, name, group_id, dr_cr_type) VALUES
 (1, 'Cash',              11, 'DR'),
 (2, 'Sales',             22, 'CR'),
 (3, 'Purchase',          19, 'DR'),
 (4, 'Discount Allowed',   6, 'DR'),
 (5, 'Discount Received', 10, 'CR'),
 (6, 'Round Off',          6, 'DR'),
 (7, 'Freight & Postage',  5, 'DR'),
 (8, 'CGST',              13, 'CR'),
 (9, 'SGST',              13, 'CR'),
 (10, 'IGST',             13, 'CR')
ON CONFLICT (id) DO NOTHING;
