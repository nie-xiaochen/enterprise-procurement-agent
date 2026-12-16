import pytest

from agents.purchase_ai_tools import check_purchase_policy


@pytest.mark.parametrize(
    "amount, expected",
    [
        (1, "auto_approve"),
        (20000, "auto_approve"),
        (50000, "auto_approve"),
        (50001, "pending_approval"),
        (200000, "pending_approval"),
        (1000000, "pending_approval"),
        (1000001, "rejected_by_policy"),
    ],
)
def test_purchase_policy_boundaries(amount, expected):
    result = check_purchase_policy.invoke({
        "amount_cents": amount
    })

    assert result["valid"] is True
    assert result["decision"] == expected


@pytest.mark.parametrize("amount", [0, -1, -50000])
def test_invalid_purchase_amount(amount):
    result = check_purchase_policy.invoke({
        "amount_cents": amount
    })

    assert result["valid"] is False


def test_policy_does_not_change_amount():
    amount = 200000

    result = check_purchase_policy.invoke({
        "amount_cents": amount
    })

    assert result["amount_cents"] == amount
    assert result["budget_limit_cents"] == 1000000
    assert result["approval_threshold_cents"] == 50000
