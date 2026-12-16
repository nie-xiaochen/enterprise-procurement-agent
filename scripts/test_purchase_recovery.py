import json
import sys
from pathlib import Path
from uuid import UUID
from urllib.request import Request, urlopen
from urllib.error import HTTPError

import psycopg


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from purchase_config import get_purchase_dsn, purchase_config

tokens = purchase_config(".env.purchase_roles")
dsn = get_purchase_dsn()

BASE = "http://127.0.0.1:8080/api/v1/purchases"


def api(method, path, role, data=None):
    headers = {
        "Authorization": f"Bearer {tokens[role]}",
        "Content-Type": "application/json",
    }

    request = Request(
        BASE + path,
        method=method,
        headers=headers,
        data=(
            json.dumps(data).encode()
            if data is not None
            else None
        ),
    )

    try:
        with urlopen(request, timeout=60) as response:
            return response.status, json.load(response)

    except HTTPError as error:
        return error.code, json.load(error)


print("===== 1. 创建待审批任务 =====")

code, task = api(
    "POST",
    "",
    "EMPLOYEE_TOKEN",
    {
        "title": "管理员故障恢复测试",
        "amount_cents": 200000
    }
)

assert code == 201, (code, task)
assert task["status"] == "pending_approval"

task_id = UUID(task["task_id"])

print("任务 ID:", task_id)
print("任务状态:", task["status"])


print("\n===== 2. 模拟审批提交后崩溃 =====")

with psycopg.connect(dsn) as conn:
    updated = conn.execute("""
        UPDATE tasks
        SET status = 'approved',
            updated_at = NOW()
        WHERE task_id = %s
          AND status = 'pending_approval'
        RETURNING task_id
    """, (task_id,)).fetchone()

    assert updated is not None

    conn.execute("""
        INSERT INTO approval_records(
            task_id, reviewer_id, decision
        )
        VALUES (%s, 'manager-demo', 'approve')
    """, (task_id,))

    conn.execute("""
        INSERT INTO audit_logs(
            task_id, event_type, actor_id, details
        )
        VALUES (
            %s,
            'approval_decided',
            'manager-demo',
            '{"decision":"approve"}'::jsonb
        )
    """, (task_id,))

print("审批决定已经提交到 PostgreSQL")
print("LangGraph 尚未恢复执行")


print("\n===== 3. 验证普通用户无恢复权限 =====")

for role in ("EMPLOYEE_TOKEN", "MANAGER_TOKEN"):
    code, result = api(
        "POST",
        f"/{task_id}/recover",
        role
    )

    assert code == 403, (role, code, result)

print("员工和经理均无法调用管理员恢复 API")


print("\n===== 4. 管理员恢复任务 =====")

code, result = api(
    "POST",
    f"/{task_id}/recover",
    "ADMIN_TOKEN"
)

assert code == 200, (code, result)
assert result["status"] == "completed"
assert result["purchase_order_no"]

first_order = result["purchase_order_no"]

print("恢复状态:", result["status"])
print("采购单号:", first_order)
print("首次恢复:", result["recovered"])


print("\n===== 5. 重复调用恢复接口 =====")

code, result = api(
    "POST",
    f"/{task_id}/recover",
    "ADMIN_TOKEN"
)

assert code == 200, (code, result)
assert result["status"] == "completed"
assert result["purchase_order_no"] == first_order
assert result["recovered"] is False

print("重复恢复返回相同采购结果")
print("没有重新完成工作流")


print("\n===== 6. 检查 PostgreSQL =====")

with psycopg.connect(dsn) as conn:
    task_row = conn.execute("""
        SELECT status, purchase_order_no
        FROM tasks
        WHERE task_id = %s
    """, (task_id,)).fetchone()

    approval_count = conn.execute("""
        SELECT COUNT(*)
        FROM approval_records
        WHERE task_id = %s
    """, (task_id,)).fetchone()[0]

    recovered_count = conn.execute("""
        SELECT COUNT(*)
        FROM audit_logs
        WHERE task_id = %s
          AND event_type = 'workflow_recovered'
    """, (task_id,)).fetchone()[0]

    finished_count = conn.execute("""
        SELECT COUNT(*)
        FROM audit_logs
        WHERE task_id = %s
          AND event_type = 'workflow_finished'
    """, (task_id,)).fetchone()[0]

    recovery_job = conn.execute("""
        SELECT completed_at
        FROM purchase_recovery_jobs
        WHERE task_id = %s
    """, (task_id,)).fetchone()

assert task_row == ("completed", first_order)
assert approval_count == 1
assert recovered_count == 1
assert finished_count == 1
assert recovery_job is not None
assert recovery_job[0] is not None

print("最终状态:", task_row[0])
print("审批记录数:", approval_count)
print("恢复审计数:", recovered_count)
print("完成审计数:", finished_count)
print("恢复队列状态: 已完成")

print("\n管理员故障恢复测试全部通过")
