-- 005 - WhatsApp: remembers which draft bill each WhatsApp number is working on. Idempotent.
CREATE TABLE IF NOT EXISTS whatsapp_sessions (
    phone       VARCHAR(20) PRIMARY KEY,
    invoice_id  UUID REFERENCES invoices (id) ON DELETE SET NULL,
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
