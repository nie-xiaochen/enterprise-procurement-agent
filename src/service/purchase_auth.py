import hashlib

import psycopg

from purchase_config import get_purchase_dsn


def lookup_identity(token: str):
    token_hash = hashlib.sha256(
        token.encode("utf-8")
    ).hexdigest()

    with psycopg.connect(
        get_purchase_dsn(),
        connect_timeout=5
    ) as conn:
        row = conn.execute("""
            SELECT u.user_id, u.role
            FROM purchase_api_tokens t
            JOIN purchase_users u
              ON t.user_id = u.user_id
            WHERE t.token_hash = %s
              AND t.revoked_at IS NULL
              AND u.is_active = TRUE
        """, (token_hash,)).fetchone()

    if row is None:
        return None

    return {
        "user_id": row[0],
        "role": row[1]
    }
