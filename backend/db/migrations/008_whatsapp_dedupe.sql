-- 008 - WhatsApp: message ids already handled, so a retried delivery is not processed twice. Idempotent.
CREATE TABLE IF NOT EXISTS whatsapp_messages (
    id          VARCHAR(200) PRIMARY KEY,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
