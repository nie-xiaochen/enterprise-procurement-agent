import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from purchase_config import get_purchase_dsn


def audit(conn, task_id, event, actor, details=None):
    conn.execute("""
        INSERT INTO audit_logs(
            task_id, event_type, actor_id, details
        )
        VALUES (%s, %s, %s, %s)
    """, (
        task_id, event, actor, Jsonb(details or {})
    ))


def begin_created(state):
    with psycopg.connect(get_purchase_dsn()) as conn:
        conn.execute("""
            INSERT INTO tasks(
                task_id, title, amount_cents,
                requester_id, status
            )
            VALUES (%s, %s, %s, %s, 'created')
        """, (
            state["task_id"],
            state["title"],
            state["amount_cents"],
            "employee-demo"
        ))

        audit(
            conn, state["task_id"],
            "task_created", "employee-demo"
        )


def finish_created(state):
    with psycopg.connect(get_purchase_dsn()) as conn:
        updated = conn.execute("""
            UPDATE tasks
            SET status = %s,
                purchase_order_no = %s,
                updated_at = NOW()
            WHERE task_id = %s
              AND status = 'created'
            RETURNING task_id
        """, (
            state["status"],
            state.get("purchase_order_no"),
            state["task_id"]
        )).fetchone()

        if updated is None:
            raise RuntimeError(
                "Cannot finalize purchase creation"
            )

        status = state["status"]

        if status == "pending_approval":
            event = "approval_requested"
        elif status == "completed":
            event = "workflow_finished"
        else:
            event = "policy_rejected"

        audit(
            conn, state["task_id"],
            event, "system",
            {"status": status}
        )


def save_decision(task_id, decision):
    with psycopg.connect(get_purchase_dsn()) as conn:
        row = conn.execute("""
            SELECT status FROM tasks
            WHERE task_id=%s
            FOR UPDATE
        """, (task_id,)).fetchone()

        if not row or row[0] != "pending_approval":
            raise ValueError(
                "数据库中的任务不是待审批状态"
            )

        conn.execute("""
            INSERT INTO approval_records(
                task_id, reviewer_id, decision
            )
            VALUES (%s, %s, %s)
        """, (
            task_id, "manager-demo", decision
        ))

        new_status = (
            "approved"
            if decision == "approve"
            else "rejected"
        )

        conn.execute("""
            UPDATE tasks
            SET status=%s, updated_at=NOW()
            WHERE task_id=%s
        """, (new_status, task_id))

        audit(
            conn, task_id,
            "approval_decided",
            "manager-demo",
            {"decision": decision}
        )


def save_finished(task_id, state):
    with psycopg.connect(get_purchase_dsn()) as conn:
        updated = conn.execute("""
            UPDATE tasks
            SET status=%s,
                purchase_order_no=%s,
                updated_at=NOW()
            WHERE task_id=%s
              AND status IN ('approved', 'rejected')
            RETURNING task_id
        """, (
            state["status"],
            state.get("purchase_order_no"),
            task_id
        )).fetchone()

        if not updated:
            raise RuntimeError(
                "无法同步工作流最终状态"
            )

        audit(
            conn, task_id,
            "workflow_finished",
            "system",
            {"status": state["status"]}
        )


def get_task(task_id):
    with psycopg.connect(
        get_purchase_dsn(), row_factory=dict_row
    ) as conn:
        row = conn.execute("""
            SELECT task_id, title, amount_cents,
                   requester_id, status,
                   purchase_order_no,
                   created_at, updated_at
            FROM tasks
            WHERE task_id=%s
        """, (task_id,)).fetchone()

    if row:
        row["task_id"] = str(row["task_id"])

    return row


def list_tasks():
    with psycopg.connect(
        get_purchase_dsn(), row_factory=dict_row
    ) as conn:
        rows = conn.execute("""
            SELECT task_id, title, amount_cents,
                   requester_id, status,
                   purchase_order_no, created_at
            FROM tasks
            ORDER BY created_at DESC, task_id DESC
            LIMIT 50
        """).fetchall()

    for row in rows:
        row["task_id"] = str(row["task_id"])

    return rows


def get_audit(task_id):
    with psycopg.connect(
        get_purchase_dsn(), row_factory=dict_row
    ) as conn:
        return conn.execute("""
            SELECT id, event_type, actor_id,
                   details, created_at
            FROM audit_logs
            WHERE task_id=%s
            ORDER BY id
        """, (task_id,)).fetchall()
