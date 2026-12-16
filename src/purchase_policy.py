"""Deterministic purchase rules shared by the workflow and AI tools."""

APPROVAL_THRESHOLD = 50_000
BUDGET_LIMIT = 1_000_000


def purchase_decision(amount_cents: int) -> str:
    if type(amount_cents) is not int or amount_cents <= 0:
        raise ValueError("采购金额必须是正整数（单位：分）")
    if amount_cents > BUDGET_LIMIT:
        return "rejected_by_policy"
    if amount_cents > APPROVAL_THRESHOLD:
        return "pending_approval"
    return "auto_approve"
