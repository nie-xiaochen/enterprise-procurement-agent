import pytest

from purchase_policy import purchase_decision


@pytest.mark.parametrize(
    ("amount", "decision"),
    [
        (1, "auto_approve"),
        (50_000, "auto_approve"),
        (50_001, "pending_approval"),
        (1_000_000, "pending_approval"),
        (1_000_001, "rejected_by_policy"),
    ],
)
def test_purchase_decision_boundaries(amount, decision):
    assert purchase_decision(amount) == decision


@pytest.mark.parametrize("amount", [0, -1, True, False, 100.0, "100", None])
def test_purchase_decision_invalid_amount(amount):
    with pytest.raises(ValueError):
        purchase_decision(amount)
