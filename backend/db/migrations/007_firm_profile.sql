-- 007 - Business profile shown on invoices and in onboarding. Idempotent.
ALTER TABLE firm_settings ADD COLUMN IF NOT EXISTS address VARCHAR(300);
ALTER TABLE firm_settings ADD COLUMN IF NOT EXISTS phone   VARCHAR(20);
ALTER TABLE firm_settings ADD COLUMN IF NOT EXISTS email   VARCHAR(254);
