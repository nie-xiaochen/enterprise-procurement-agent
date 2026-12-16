"""Initialize local demo users after applying the database migrations."""

import hashlib
import os
import sys
from pathlib import Path
from secrets import token_urlsafe

import psycopg

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from purchase_config import get_purchase_dsn, purchase_config  # noqa: E402

ROLES = ("employee", "manager", "admin")


def main():
    dsn = get_purchase_dsn()
    token_path = ROOT / ".env.purchase_roles"
    if not token_path.exists():
        if any(os.environ.get(f"{role.upper()}_TOKEN") for role in ROLES):
            raise SystemExit("请先将环境中的角色 Token 保存到 .env.purchase_roles")
        fd = os.open(token_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as file:
            for role in ROLES:
                file.write(f"{role.upper()}_TOKEN={token_urlsafe(32)}\n")

    config = purchase_config(".env.purchase_roles")
    tokens = {role: config.get(f"{role.upper()}_TOKEN") for role in ROLES}
    if any(not value or value.startswith("REPLACE_WITH_") for value in tokens.values()):
        raise SystemExit("请配置有效的角色 Token，而不是示例占位符")
    if len(set(tokens.values())) != len(ROLES):
        raise SystemExit("三个角色必须使用不同的 Token")

    with psycopg.connect(dsn) as conn:
        for role, token in tokens.items():
            user_id = f"{role}-demo"
            digest = hashlib.sha256(token.encode("utf-8")).hexdigest()
            conn.execute(
                "INSERT INTO purchase_users(user_id, role) VALUES (%s, %s) "
                "ON CONFLICT (user_id) DO NOTHING",
                (user_id, role),
            )
            user = conn.execute(
                "SELECT role, is_active FROM purchase_users WHERE user_id = %s",
                (user_id,),
            ).fetchone()
            if user != (role, True):
                raise RuntimeError(f"演示账号 {user_id} 已停用或角色不匹配")
            conn.execute(
                "INSERT INTO purchase_api_tokens(token_hash, user_id) VALUES (%s, %s) "
                "ON CONFLICT (token_hash) DO NOTHING",
                (digest, user_id),
            )
            identity = conn.execute(
                "SELECT user_id, revoked_at FROM purchase_api_tokens WHERE token_hash = %s",
                (digest,),
            ).fetchone()
            if identity != (user_id, None):
                raise RuntimeError(f"演示账号 {user_id} 的 Token 已撤销或归属不匹配")
    print("演示账号已初始化。请在本地 .env.purchase_roles 中查看登录 Token。")


if __name__ == "__main__":
    main()
