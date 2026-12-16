import psycopg
from langchain_core.tools import tool

from purchase_config import get_purchase_dsn
from purchase_policy import (
    APPROVAL_THRESHOLD,
    BUDGET_LIMIT,
    purchase_decision,
)


@tool
def check_purchase_policy(amount_cents: int) -> dict:
    """
    根据企业采购规则检查单笔采购金额。

    参数:
        amount_cents: 采购金额，单位为分。

    返回:
        预算检查结果、是否需要经理审批及原因。
    """
    try:
        decision = purchase_decision(amount_cents)
    except ValueError:
        return {
            "valid": False,
            "reason": "采购金额必须大于零",
        }

    if decision == "rejected_by_policy":
        reason = "采购金额超过单笔预算上限"

    elif decision == "pending_approval":
        reason = "金额超过自动审批阈值，需要经理审批"

    else:
        reason = "符合自动审批规则"

    return {
        "valid": True,
        "amount_cents": amount_cents,
        "budget_limit_cents": BUDGET_LIMIT,
        "approval_threshold_cents": APPROVAL_THRESHOLD,
        "decision": decision,
        "reason": reason,
    }


@tool
def query_purchase_history(
    title_keyword: str,
    limit: int = 5,
    exclude_task_id: str | None = None,
) -> dict:
    """
    查询企业历史已完成采购记录。

    参数:
        title_keyword: 采购标题关键词。
        limit: 返回记录数量，最多10条。
        exclude_task_id: 要排除的当前采购任务UUID。

    仅查询数据，不执行修改。
    """
    limit = max(1, min(limit, 10))

    with psycopg.connect(
        get_purchase_dsn(),
        connect_timeout=5,
    ) as conn:

        rows = conn.execute("""
            SELECT
                title,
                amount_cents,
                purchase_order_no,
                created_at
            FROM tasks
            WHERE status = 'completed'
              AND title ILIKE %s
              AND (
                  %s::uuid IS NULL
                  OR task_id <> %s::uuid
              )
            ORDER BY created_at DESC
            LIMIT %s
        """, (
            f"%{title_keyword}%",
            exclude_task_id,
            exclude_task_id,
            limit,
        )).fetchall()

    records = []

    for row in rows:
        records.append({
            "title": row[0],
            "amount_cents": row[1],
            "purchase_order_no": row[2],
            "created_at": row[3].isoformat(),
        })

    return {
        "keyword": title_keyword,
        "count": len(records),
        "records": records,
    }


PURCHASE_TOOLS = [
    check_purchase_policy,
    query_purchase_history,
]
