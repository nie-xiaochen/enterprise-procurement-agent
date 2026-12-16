import json
from pathlib import Path
from uuid import uuid4
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import psycopg
import pytest
from purchase_config import purchase_config, get_purchase_dsn


ROOT = Path(__file__).resolve().parents[1]

TOKENS = purchase_config(".env.purchase_roles")
pytestmark = pytest.mark.purchase_live


BASE = "http://127.0.0.1:8080/api/v1/purchases"


def api(method, path, role, payload=None):
    headers = {
        "Authorization": f"Bearer {TOKENS[role]}",
    }

    data = None

    if payload is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(payload).encode("utf-8")

    request = Request(
        BASE + path,
        method=method,
        headers=headers,
        data=data,
    )

    try:
        with urlopen(request, timeout=90) as response:
            return response.status, json.load(response)

    except HTTPError as error:
        body = error.read().decode("utf-8")
        return error.code, body


def create_purchase(amount):
    title = f"pytest采购集成测试-{uuid4().hex[:8]}"

    code, task = api(
        "POST",
        "",
        "EMPLOYEE_TOKEN",
        {
            "title": title,
            "amount_cents": amount,
        },
    )

    assert code == 201, (code, task)
    assert task["task_id"]

    return task


def database_counts(task_id):
    with psycopg.connect(get_purchase_dsn()) as conn:
        approval_count = conn.execute("""
            SELECT COUNT(*)
            FROM approval_records
            WHERE task_id = %s
        """, (task_id,)).fetchone()[0]

        effect_count = conn.execute("""
            SELECT COUNT(*)
            FROM purchase_effects
            WHERE task_id = %s
        """, (task_id,)).fetchone()[0]

        finished_count = conn.execute("""
            SELECT COUNT(*)
            FROM audit_logs
            WHERE task_id = %s
              AND event_type = 'workflow_finished'
        """, (task_id,)).fetchone()[0]

    return approval_count, effect_count, finished_count


@pytest.mark.parametrize(
    "amount, expected",
    [
        (20000, "completed"),
        (1000001, "rejected_by_policy"),
    ]
)
def test_purchase_policy_branches(amount, expected):
    task = create_purchase(amount)

    assert task["status"] == expected

    _, effects, _ = database_counts(task["task_id"])

    if expected == "completed":
        assert task["purchase_order_no"]
        assert effects == 1
    else:
        assert effects == 0


def test_manager_approval_and_recovery_idempotency():
    task = create_purchase(200000)

    assert task["status"] == "pending_approval"

    task_id = task["task_id"]

    code, result = api(
        "POST",
        f"/{task_id}/review",
        "MANAGER_TOKEN",
        {"decision": "approve"},
    )

    assert code == 200, (code, result)
    assert result["status"] == "completed"

    order_no = result["purchase_order_no"]
    assert order_no

    approvals, effects, finished = database_counts(task_id)

    assert approvals == 1
    assert effects == 1
    assert finished == 1

    # 管理员再次恢复已完成任务。
    code, replay = api(
        "POST",
        f"/{task_id}/recover",
        "ADMIN_TOKEN",
        {},
    )

    assert code == 200, (code, replay)
    assert replay["status"] == "completed"
    assert replay["purchase_order_no"] == order_no
    assert replay["recovered"] is False

    approvals, effects, finished = database_counts(task_id)

    assert approvals == 1
    assert effects == 1
    assert finished == 1


def test_manager_rejection_does_not_execute_purchase():
    task = create_purchase(200000)

    assert task["status"] == "pending_approval"

    task_id = task["task_id"]

    code, result = api(
        "POST",
        f"/{task_id}/review",
        "MANAGER_TOKEN",
        {"decision": "reject"},
    )

    assert code == 200, (code, result)
    assert result["status"] == "rejected"

    approvals, effects, _ = database_counts(task_id)

    assert approvals == 1
    assert effects == 0

    with psycopg.connect(get_purchase_dsn()) as conn:
        row = conn.execute("""
            SELECT status, purchase_order_no
            FROM tasks
            WHERE task_id = %s
        """, (task_id,)).fetchone()

    assert row[0] == "rejected"
    assert row[1] is None
