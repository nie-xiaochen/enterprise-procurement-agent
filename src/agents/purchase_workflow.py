from typing import TypedDict
from langgraph.graph import StateGraph, START, END
from langgraph.types import interrupt

from purchase_policy import (
    APPROVAL_THRESHOLD as APPROVAL_THRESHOLD,
    BUDGET_LIMIT as BUDGET_LIMIT,
    purchase_decision,
)


class PurchaseState(TypedDict, total=False):
    task_id: str
    title: str
    amount_cents: int
    status: str
    reviewer_id: str
    purchase_order_no: str


def validate_purchase(state: PurchaseState):
    amount = state["amount_cents"]

    if type(amount) is not int or amount <= 0:
        raise ValueError("采购金额必须是正整数（单位：分）")

    if not state.get("title"):
        raise ValueError("采购名称不能为空")

    return {"status": "validated"}


def check_budget(state: PurchaseState):
    decision = purchase_decision(state["amount_cents"])
    return {"status": "approved" if decision == "auto_approve" else decision}


def route_after_budget(state: PurchaseState):
    status = state["status"]

    if status == "rejected_by_policy":
        return "finish"

    if status == "pending_approval":
        return "human_review"

    return "execute_purchase"


def human_review(state: PurchaseState):
    decision = interrupt({
        "task_id": state["task_id"],
        "title": state["title"],
        "amount_cents": state["amount_cents"],
        "message": "采购金额超过审批阈值，需要经理审批"
    })

    if (
        not isinstance(decision, dict)
        or type(decision.get("approved")) is not bool
        or not decision.get("reviewer_id")
    ):
        raise ValueError("审批决定格式不正确")

    return {
        "status": (
            "approved"
            if decision["approved"]
            else "rejected"
        ),
        "reviewer_id": decision["reviewer_id"]
    }


def route_after_review(state: PurchaseState):
    if state["status"] == "approved":
        return "execute_purchase"

    return "finish"


def execute_purchase(state: PurchaseState):
    from agents.purchase_effects import record_demo_purchase

    order_no = record_demo_purchase(state)

    return {
        "status": "completed",
        "purchase_order_no": order_no
    }


def build_purchase_graph(checkpointer):
    builder = StateGraph(PurchaseState)

    builder.add_node("validate", validate_purchase)
    builder.add_node("check_budget", check_budget)
    builder.add_node("human_review", human_review)
    builder.add_node("execute_purchase", execute_purchase)

    builder.add_edge(START, "validate")
    builder.add_edge("validate", "check_budget")

    builder.add_conditional_edges(
        "check_budget",
        route_after_budget,
        {
            "finish": END,
            "human_review": "human_review",
            "execute_purchase": "execute_purchase"
        }
    )

    builder.add_conditional_edges(
        "human_review",
        route_after_review,
        {
            "finish": END,
            "execute_purchase": "execute_purchase"
        }
    )

    builder.add_edge("execute_purchase", END)

    return builder.compile(checkpointer=checkpointer)
