from backend.tools import policy as policy_tool


def test_lumenworks_ord2002_gets_fixed_300_credit(db, lumenworks_ctx):
    """ORD-2002: LumenWorks, pickup window ended at 05:30, still not picked
    up at the dataset reference time (11:00) -> 5.5h delay, carrier_fault=True,
    customer_fault=False. LumenWorks agreement §3 replaces the SOP default
    (>2h / lower of INR 500 or 10%) with a fixed INR 300 credit once >4h late.
    """
    result = policy_tool.calculate_service_credit(db, "ORD-2002", lumenworks_ctx)
    assert result["ok"] is True
    data = result["data"]
    assert data["eligible"] is True
    assert data["credit_amount_inr"] == 300.0
    assert "LumenWorks" in data["rule_applied"]


def test_lumenworks_ord2001_no_cancellation_override(db, lumenworks_ctx):
    """ORD-2001: LumenWorks, cancelled 75 min after booking. LumenWorks has
    NO cancellation-fee override, so the default SOP fee (INR 250) applies.
    """
    result = policy_tool.calculate_cancellation_eligibility(db, "ORD-2001", lumenworks_ctx)
    assert result["ok"] is True
    data = result["data"]
    assert data["eligible"] is True
    assert data["fee_inr"] == 250.0
    assert "LumenWorks" not in data["rule_applied"] or "no customer agreement" in data["rule_applied"].lower()
