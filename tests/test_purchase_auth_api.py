import json
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pytest
from purchase_config import purchase_config


ROOT = Path(__file__).resolve().parents[1]
BASE = "http://127.0.0.1:8080"

TOKENS = purchase_config(".env.purchase_roles")
pytestmark = pytest.mark.purchase_live

ROLES = {
    "EMPLOYEE_TOKEN": {
        "user_id": "employee-demo",
        "role": "employee",
    },
    "MANAGER_TOKEN": {
        "user_id": "manager-demo",
        "role": "manager",
    },
    "ADMIN_TOKEN": {
        "user_id": "admin-demo",
        "role": "admin",
    },
}

# 使用合法 UUID，但不需要真实任务。
FAKE_TASK_ID = "00000000-0000-0000-0000-000000000000"


def request_api(method, path, token=None, payload=None):
    headers = {}

    if token is not None:
        headers["Authorization"] = f"Bearer {token}"

    data = None

    if payload is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(payload).encode("utf-8")

    req = Request(
        BASE + path,
        method=method,
        headers=headers,
        data=data,
    )

    try:
        with urlopen(req, timeout=15) as response:
            raw = response.read()
            body = json.loads(raw) if raw else None
            return response.status, body

    except HTTPError as error:
        raw = error.read()

        try:
            body = json.loads(raw) if raw else None
        except json.JSONDecodeError:
            body = None

        return error.code, body


@pytest.fixture(scope="module", autouse=True)
def verify_test_environment():
    for key in ROLES:
        assert TOKENS.get(key), f"缺少测试 Token: {key}"


def test_health():
    status, result = request_api("GET", "/health")

    assert status == 200
    assert result["status"] == "ok"


@pytest.mark.parametrize("token_key", list(ROLES))
def test_valid_role_identity(token_key):
    status, result = request_api(
        "GET",
        "/api/v1/purchases/me",
        TOKENS[token_key],
    )

    assert status == 200
    assert result == ROLES[token_key]


def test_missing_token_returns_401():
    status, _ = request_api(
        "GET",
        "/api/v1/purchases/me",
    )

    assert status == 401


def test_invalid_token_returns_401():
    status, _ = request_api(
        "GET",
        "/api/v1/purchases/me",
        "invalid-test-token",
    )

    assert status == 401


def test_anonymous_cannot_list_purchases():
    status, _ = request_api(
        "GET",
        "/api/v1/purchases",
    )

    assert status == 401


def test_invalid_token_cannot_list_purchases():
    status, _ = request_api(
        "GET",
        "/api/v1/purchases",
        "invalid-test-token",
    )

    assert status == 401


@pytest.mark.parametrize("token_key", list(ROLES))
def test_valid_roles_can_read_purchase_list(token_key):
    status, result = request_api(
        "GET",
        "/api/v1/purchases",
        TOKENS[token_key],
    )

    assert status == 200
    assert isinstance(result, (dict, list))


def test_employee_cannot_review():
    status, _ = request_api(
        "POST",
        f"/api/v1/purchases/{FAKE_TASK_ID}/review",
        TOKENS["EMPLOYEE_TOKEN"],
        {"decision": "approve"},
    )

    assert status == 403


def test_admin_cannot_review_as_manager():
    status, _ = request_api(
        "POST",
        f"/api/v1/purchases/{FAKE_TASK_ID}/review",
        TOKENS["ADMIN_TOKEN"],
        {"decision": "approve"},
    )

    assert status == 403


@pytest.mark.parametrize(
    "token_key",
    ["EMPLOYEE_TOKEN", "MANAGER_TOKEN"],
)
def test_non_admin_cannot_recover(token_key):
    status, _ = request_api(
        "POST",
        f"/api/v1/purchases/{FAKE_TASK_ID}/recover",
        TOKENS[token_key],
        {},
    )

    assert status == 403
