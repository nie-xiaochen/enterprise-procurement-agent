from uuid import UUID

import psycopg
from fastapi import HTTPException
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command

from agents.purchase_workflow import build_purchase_graph
from service import purchase_store as store


def recover_committed_review(task_id: UUID):
    # 只允许恢复已持久化的审批决定。
    with psycopg.connect(store.get_purchase_dsn()) as conn:
        row = conn.execute("""
            SELECT t.status, a.decision
            FROM tasks t
            LEFT JOIN approval_records a
              ON a.task_id = t.task_id
            WHERE t.task_id = %s
        """, (task_id,)).fetchone()

    if row is None:
        raise HTTPException(404, "Purchase not found")

    db_status, decision = row

    if decision not in ("approve", "reject"):
        raise HTTPException(
            409, "No committed approval decision"
        )

    if db_status not in (
        "approved", "rejected", "completed"
    ):
        raise HTTPException(
            409, f"Unexpected task status: {db_status}"
        )

    config = {
        "configurable": {
            "thread_id": str(task_id)
        }
    }

    # 重新读取 LangGraph 持久化状态。
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    checkpoint_path = (
        root / "data" / "purchase_checkpoints.sqlite"
    )

    with SqliteSaver.from_conn_string(
        str(checkpoint_path)
    ) as saver:
        graph = build_purchase_graph(saver)
        snapshot = graph.get_state(config)

        if not snapshot.values:
            raise HTTPException(
                409, "LangGraph checkpoint not found"
            )

        if snapshot.values.get("task_id") != str(task_id):
            raise HTTPException(
                409, "Checkpoint task ID mismatch"
            )

        if "human_review" in snapshot.next:
            # 使用 PostgreSQL 中已保存的审批结果。
            graph.invoke(
                Command(resume={
                    "approved": decision == "approve",
                    "reviewer_id": "manager-demo"
                }),
                config
            )

        elif snapshot.next:
            # 继续 Checkpoint 中尚未完成的节点。
            graph.invoke(None, config)

        # 无待执行节点时，直接复用已完成的状态。
        final_snapshot = graph.get_state(config)

        if final_snapshot.next:
            raise HTTPException(
                409, "Workflow is not finished"
            )

        state = final_snapshot.values

    expected_status = (
        "completed"
        if decision == "approve"
        else "rejected"
    )

    if state.get("status") != expected_status:
        raise HTTPException(
            409,
            "Workflow result conflicts with approval"
        )

    order_no = state.get("purchase_order_no")

    if decision == "approve" and not order_no:
        raise HTTPException(
            409, "Missing purchase order number"
        )

    if decision == "reject" and order_no:
        raise HTTPException(
            409, "Rejected purchase has order number"
        )

    # 在一个 PostgreSQL 事务中同步最终状态、
    # 记录审计并关闭恢复任务。
    with psycopg.connect(store.get_purchase_dsn()) as conn:
        current = conn.execute("""
            SELECT status
            FROM tasks
            WHERE task_id = %s
            FOR UPDATE
        """, (task_id,)).fetchone()

        if current is None:
            raise HTTPException(404, "Purchase not found")

        allowed = (
            ("approved", "completed")
            if decision == "approve"
            else ("rejected",)
        )

        if current[0] not in allowed:
            raise HTTPException(
                409, "Database status conflict"
            )

        finished = conn.execute("""
            SELECT 1
            FROM audit_logs
            WHERE task_id = %s
              AND event_type = 'workflow_finished'
            LIMIT 1
        """, (task_id,)).fetchone()

        if not finished:
            conn.execute("""
                UPDATE tasks
                SET status = %s,
                    purchase_order_no = %s,
                    updated_at = NOW()
                WHERE task_id = %s
            """, (expected_status, order_no, task_id))

            store.audit(
                conn, task_id,
                "workflow_finished", "system",
                {"status": expected_status}
            )

            store.audit(
                conn, task_id,
                "workflow_recovered", "admin-demo",
                {"decision": decision}
            )

        conn.execute("""
            UPDATE purchase_recovery_jobs
            SET completed_at = COALESCE(
                    completed_at, NOW()
                ),
                lease_until = NULL,
                last_error = NULL,
                updated_at = NOW()
            WHERE task_id = %s
        """, (task_id,))

    return {
        "task_id": str(task_id),
        "status": expected_status,
        "purchase_order_no": order_no,
        "recovered": not bool(finished)
    }
