CREATE TABLE IF NOT EXISTS purchase_users (
    user_id VARCHAR(100) PRIMARY KEY,
    role VARCHAR(20) NOT NULL
        CHECK (role IN ('employee', 'manager', 'admin')),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS purchase_api_tokens (
    token_hash VARCHAR(64) PRIMARY KEY,
    user_id VARCHAR(100) NOT NULL
        REFERENCES purchase_users(user_id),
    revoked_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_purchase_tokens_user
ON purchase_api_tokens(user_id);
