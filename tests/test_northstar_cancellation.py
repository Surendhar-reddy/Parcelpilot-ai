from backend.tools import policy as policy_tool


def test_northstar_ord1001_cancels_with_no_fee(db, northstar_ctx):
    """ORD-1001: Northstar, BOOKED, cancellation requested 2h after booking.
    SOP v4 default would charge INR 250 (past the 30-min window), but the
    Northstar Enterprise Agreement §2 waives the fee entirely before pickup.
    """
    result = policy_tool.calculate_cancellation_eligibility(db, "ORD-1001", northstar_ctx)
    assert result["ok"] is True
    data = result["data"]
    assert data["eligible"] is True
    assert data["fee_inr"] == 0.0
    assert "Northstar" in data["rule_applied"]
    assert "Enterprise Agreement" in data["rule_applied"]


def test_northstar_ord1002_picked_up_cannot_cancel(db, northstar_ctx):
    """ORD-1002 is PICKED_UP -- cannot cancel under either the SOP or the
    agreement (agreement only waives fees before pickup)."""
    result = policy_tool.calculate_cancellation_eligibility(db, "ORD-1002", northstar_ctx)
    assert result["ok"] is True
    assert result["data"]["eligible"] is False
