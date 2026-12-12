-- 006 - Login: users (email + password and/or Google). Idempotent.
CREATE TABLE IF NOT EXISTS users (
    id             UUID PRIMARY KEY,
    email          VARCHAR(254) NOT NULL UNIQUE,
    name           VARCHAR(150) NOT NULL DEFAULT '',
    password_hash  VARCHAR(300),
    google_sub     VARCHAR(64) UNIQUE,
    is_active      BOOLEAN NOT NULL DEFAULT TRUE,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_login_at  TIMESTAMPTZ
);
