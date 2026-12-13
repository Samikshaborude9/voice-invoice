
 -- 009 - Udhaar: money received from / paid to a party outside a bill. Never edited, only reversed. Idempotent.
CREATE TABLE IF NOT EXISTS receipts (
    id                UUID PRIMARY KEY,
    receipt_number    VARCHAR(30) NOT NULL UNIQUE,
    direction         VARCHAR(10) NOT NULL CHECK (direction IN ('RECEIVED', 'PAID')),
    party_id          INTEGER NOT NULL REFERENCES parties (id),
    party_name        VARCHAR(150) NOT NULL,
    amount            NUMERIC(14, 2) NOT NULL CHECK (amount > 0),
    mode              VARCHAR(10) NOT NULL DEFAULT 'CASH' CHECK (mode IN ('CASH', 'UPI', 'BANK')),
    receipt_date      DATE NOT NULL DEFAULT CURRENT_DATE,
    narration         TEXT,
    status            VARCHAR(10) NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE', 'REVERSED')),
    source            VARCHAR(10) NOT NULL DEFAULT 'voice',
    voice_invoice_id  UUID,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    reversed_at       TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS ix_receipts_party ON receipts (party_id, status);
