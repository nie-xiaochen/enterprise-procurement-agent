"""Read purchase settings on demand, with environment variables taking precedence."""

import os
from pathlib import Path

from dotenv import dotenv_values

_SOURCE_DIR = Path(__file__).resolve().parent
ROOT = _SOURCE_DIR.parent if _SOURCE_DIR.name == "src" else _SOURCE_DIR


def purchase_config(filename: str) -> dict[str, str | None]:
    values = dict(dotenv_values(ROOT / filename))
    # Only override file keys or known purchase configuration names.
    names = set(values) | {
        ".env.business": {"PURCHASE_DATABASE_URL"},
        ".env.purchase_ai": {
            "AUTODL_API_KEY", "AUTODL_BASE_URL", "AUTODL_MODEL", "GLM_API_KEY",
            "GLM_MODEL", "PURCHASE_LLM_API_KEY", "PURCHASE_LLM_BASE_URL",
            "PURCHASE_LLM_MODEL",
        },
        ".env.purchase_roles": {"EMPLOYEE_TOKEN", "MANAGER_TOKEN", "ADMIN_TOKEN"},
    }.get(filename, set())
    values.update({name: os.environ[name] for name in names if name in os.environ})
    return values


def get_purchase_dsn() -> str:
    dsn = purchase_config(".env.business").get("PURCHASE_DATABASE_URL")
    if not dsn or not dsn.strip() or dsn.startswith("REPLACE_WITH_"):
        raise RuntimeError("请在 .env.business 或环境变量中配置 PURCHASE_DATABASE_URL")
    return dsn
