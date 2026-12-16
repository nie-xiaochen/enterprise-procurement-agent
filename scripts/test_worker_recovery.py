import json
import subprocess
import sys
from pathlib import Path
from uuid import UUID

import psycopg
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(ROOT / "src"))
from purchase_config import get_purchase_dsn, purchase_config

tokens = purchase_config(".env.purchase_roles")
dsn = get_purchase_dsn()

BASE = "http://127.0.0.1:8080/api/v1/purchases"


def api(method, path, role, body=None):
    request = Request(
        BASE + path,
        method=method,
        headers={
            "Authorization": f"Bearer {tokens[role]}",
            "Content-Type": "application/json"
        },
        data=(
            json.dumps(body).encode()
            if body is not None else None
        )
    )

    with urlopen(request, timeout=120) as response:
        return json.load(response)


print("===== 1. 创建采购任务 =====")

task = api(
    "POST",
    "",
    "EMPLOYEE_TOKEN",
    {
        "title": "Worker自动恢复故障测试",
        "amount_cents": 200000
    }
)

assert task["status"] == "pending_approval"

task_id = UUID(task["task_id"])

print("任务ID:", task_id)
print("初始状态:", task["status"])


print("\n===== 2. 模拟审批提交后服务崩溃 =====")

# 仅修改本次测试创建的任务。
# 故意不调用 LangGraph 的恢复逻辑。
with psycopg.connect(dsn) as conn:
    updated = conn.execute("""
        UPDATE tasks
        SET status='approved',
            updated_at=NOW()
        WHERE task_id=%s
          AND status='pending_approval'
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

print("审批已提交 PostgreSQL")
print("LangGraph 仍停留在人工审批节点")


print("\n===== 3. 验证恢复任务已入队 =====")

with psycopg.connect(dsn) as conn:
    job = conn.execute("""
        SELECT attempt_count, completed_at
        FROM purchase_recovery_jobs
        WHERE task_id=%s
    """, (task_id,)).fetchone()

assert job is not None
assert job[1] is None

print("恢复任务已入队")


print("\n===== 4. Worker 自动恢复 =====")

subprocess.run(
    [
        sys.executable,
        str(ROOT / "scripts/purchase_recovery_worker.py"),
        "--once",
        "--batch",
        "10"
    ],
    check=True
)


print("\n===== 5. 检查最终状态 =====")

with psycopg.connect(dsn) as conn:
    task_row = conn.execute("""
        SELECT status, purchase_order_no
        FROM tasks
        WHERE task_id=%s
    """, (task_id,)).fetchone()

    effect_count = conn.execute("""
        SELECT COUNT(*)
        FROM purchase_effects
        WHERE task_id=%s
    """, (task_id,)).fetchone()[0]

    recovery_count = conn.execute("""
        SELECT COUNT(*)
        FROM audit_logs
        WHERE task_id=%s
          AND event_type='workflow_recovered'
    """, (task_id,)).fetchone()[0]

    job = conn.execute("""
        SELECT attempt_count,
               completed_at,
               last_error
        FROM purchase_recovery_jobs
        WHERE task_id=%s
    """, (task_id,)).fetchone()

print("最终状态:", task_row[0])
print("采购单号:", task_row[1])
print("采购执行记录数:", effect_count)
print("恢复审计记录数:", recovery_count)
print("Worker尝试次数:", job[0])
print("恢复完成时间:", job[1])
print("最近错误:", job[2])

assert task_row[0] == "completed"
assert task_row[1]
assert effect_count == 1
assert recovery_count == 1
assert job[0] >= 1
assert job[1] is not None
assert job[2] is None


print("\n===== 6. 验证重复恢复幂等 =====")

result = api(
    "POST",
    f"/{task_id}/recover",
    "ADMIN_TOKEN"
)

assert result["status"] == "completed"
assert result["recovered"] is False
assert result["purchase_order_no"] == task_row[1]

with psycopg.connect(dsn) as conn:
    count = conn.execute("""
        SELECT COUNT(*)
        FROM purchase_effects
        WHERE task_id=%s
    """, (task_id,)).fetchone()[0]

assert count == 1

print("重复恢复后采购执行记录数:", count)

print("\n✅ Worker 自动恢复成功")
print("✅ LangGraph 工作流恢复成功")
print("✅ PostgreSQL 幂等执行成功")
print("✅ 重复恢复没有新增采购记录")
print("🎉 自动恢复与幂等执行测试全部通过")
