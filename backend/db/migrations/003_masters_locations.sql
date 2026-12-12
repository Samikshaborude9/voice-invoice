-- =============================================================================
-- 003 — Masters: stock locations (per-location stock), categories, units.
-- Additive and idempotent. Applied by scripts/init_db.py after 002.
-- Logic mirrors SoulAgroNexus master-data (stock-location, category, unit).
-- =============================================================================

CREATE TABLE IF NOT EXISTS stock_locations (
    id                SERIAL PRIMARY KEY,
    name              VARCHAR(50) NOT NULL,
    default_purchase  BOOLEAN     NOT NULL DEFAULT FALSE,   -- default location for purchase bills
    default_sales     BOOLEAN     NOT NULL DEFAULT FALSE,   -- default location for sales bills
    aliases           JSONB       NOT NULL DEFAULT '[]'::jsonb,
    is_active         BOOLEAN     NOT NULL DEFAULT TRUE,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_stock_locations_name UNIQUE (name)
);

CREATE TABLE IF NOT EXISTS categories (
    id         SERIAL PRIMARY KEY,
    name       VARCHAR(40) NOT NULL,
    is_active  BOOLEAN NOT NULL DEFAULT TRUE,
    CONSTRAINT uq_categories_name UNIQUE (name)
);

CREATE TABLE IF NOT EXISTS units (
    id         SERIAL PRIMARY KEY,
    name       VARCHAR(20) NOT NULL,
    is_active  BOOLEAN NOT NULL DEFAULT TRUE,
    CONSTRAINT uq_units_name UNIQUE (name)
);

ALTER TABLE invoices        ADD COLUMN IF NOT EXISTS location_id INTEGER REFERENCES stock_locations (id);
ALTER TABLE stock_movements ADD COLUMN IF NOT EXISTS location_id INTEGER REFERENCES stock_locations (id);
CREATE INDEX IF NOT EXISTS ix_stock_movements_location ON stock_movements (location_id);

-- Existing data: one default location, every old movement / bill belongs to it.
INSERT INTO stock_locations (name, default_purchase, default_sales)
SELECT 'Main Godown', TRUE, TRUE WHERE NOT EXISTS (SELECT 1 FROM stock_locations);

INSERT INTO categories (name) SELECT DISTINCT category FROM products ON CONFLICT DO NOTHING;
INSERT INTO units (name)      SELECT DISTINCT unit     FROM products ON CONFLICT DO NOTHING;

UPDATE stock_movements SET location_id = (SELECT MIN(id) FROM stock_locations) WHERE location_id IS NULL;
UPDATE invoices        SET location_id = (SELECT MIN(id) FROM stock_locations) WHERE location_id IS NULL;
