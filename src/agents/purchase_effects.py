from uuid import UUID

import psycopg

from purchase_policy import (
    APPROVAL_THRESHOLD,
    BUDGET_LIMIT,
)
from service import purchase_store as store


def record_demo_purchase(state: dict) -> str:
    task_id = UUID(str(state["task_id"]))
    amount = state["amount_cents"]

    if type(amount) is not int or amount <= 0:
        raise ValueError("Invalid purchase amount")

    operation_key = f"demo_purchase:{task_id}"
    order_no = f"DEMO-PO-{task_id.hex}"

    with psycopg.connect(store.get_purchase_dsn()) as conn:
        # 锁定当前任务，避免并发执行重复创建结果。
        task = conn.execute("""
            SELECT amount_cents, status
            FROM tasks
            WHERE task_id = %s
            FOR UPDATE
        """, (task_id,)).fetchone()

        if task is None:
            raise RuntimeError("Purchase task not found")

        db_amount, db_status = task

        if db_amount != amount:
            raise RuntimeError(
                "Idempotency key reused with different amount"
            )

        if db_status == "rejected":
            raise RuntimeError("Rejected purchase cannot execute")

        # 已执行过的任务，直接返回原结果。
        existing = conn.execute("""
            SELECT operation_key, amount_cents,
                   purchase_order_no
            FROM purchase_effects
            WHERE task_id = %s
        """, (task_id,)).fetchone()

        if existing:
            if existing[0] != operation_key or existing[1] != amount:
                raise RuntimeError("Idempotency record mismatch")

            return existing[2]

        # 只有小额自动审批，或数据库中已获批准的任务
        # 才允许首次执行采购。
        approval = conn.execute("""
            SELECT 1
            FROM approval_records
            WHERE task_id = %s
              AND decision = 'approve'
        """, (task_id,)).fetchone()

        allowed = (
            db_status == "created"
            and amount <= APPROVAL_THRESHOLD
        ) or (
            db_status == "approved"
            and approval is not None
        )

        if not allowed or amount > BUDGET_LIMIT:
            raise RuntimeError(
                "Purchase execution is not authorized"
            )

        inserted = conn.execute("""
            INSERT INTO purchase_effects(
                task_id,
                operation_key,
                purchase_order_no,
                amount_cents
            )
            VALUES (%s, %s, %s, %s)
            ON CONFLICT (task_id) DO NOTHING
            RETURNING purchase_order_no
        """, (
            task_id,
            operation_key,
            order_no,
            amount
        )).fetchone()

        if inserted is None:
            saved = conn.execute("""
                SELECT operation_key, amount_cents,
                       purchase_order_no
                FROM purchase_effects
                WHERE task_id = %s
            """, (task_id,)).fetchone()

            if (
                saved is None
                or saved[0] != operation_key
                or saved[1] != amount
            ):
                raise RuntimeError("Idempotency conflict")

            return saved[2]

        # 与执行账本在同一事务中保存审计日志。
        store.audit(
            conn,
            task_id,
            "purchase_effect_recorded",
            "system",
            {"purchase_order_no": order_no}
        )

        return inserted[0]
