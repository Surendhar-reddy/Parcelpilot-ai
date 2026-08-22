from backend.tools import data as data_tool, policy as policy_tool


def test_tkt450_historical_resolution_flagged_and_not_authoritative(db, northstar_ctx):
    """TKT-450's historical_resolution claims a INR 250 fee was charged to
    Northstar after 30 minutes. That contradicts the ACTIVE Northstar
    Enterprise Agreement (zero fee, any time, before pickup). The ticket
    tool must surface the historical note with an explicit non-authoritative
    warning, and the deterministic calculator (the actual source of truth
    for a *current* question) must NOT reproduce the historical fee."""
    ticket_result = data_tool.get_ticket(db, "TKT-450", northstar_ctx)
    assert ticket_result["ok"] is True
    assert "historical_resolution" in ticket_result["data"]
    assert "250" in ticket_result["data"]["historical_resolution"]
    assert "historical_resolution_warning" in ticket_result["data"]
    assert "context only" in ticket_result["data"]["historical_resolution_warning"].lower()

    # The CURRENT answer for a similarly-shaped Northstar order (ORD-1001,
    # BOOKED, requested well after 30 min) must be the zero-fee agreement
    # outcome, not the historical INR 250 outcome.
    calc_result = policy_tool.calculate_cancellation_eligibility(db, "ORD-1001", northstar_ctx)
    assert calc_result["data"]["fee_inr"] == 0.0
    assert "Enterprise Agreement" in calc_result["data"]["rule_applied"]


def test_tkt451_historical_resolution_flagged_and_not_authoritative(db, lumenworks_ctx):
    """TKT-451's historical_resolution claims Growth plan caps bulk upload
    at 3,000 rows. The CURRENT Product Operations Guide says the real
    entitlement is 5,000 rows and 3,000 is only where KI-208 (a known
    issue) starts causing intermittent failures -- not a plan limit."""
    ticket_result = data_tool.get_ticket(db, "TKT-451", lumenworks_ctx)
    assert ticket_result["ok"] is True
    assert "3,000" in ticket_result["data"]["historical_resolution"]
    assert "historical_resolution_warning" in ticket_result["data"]

    # Current authoritative entitlement check for a 4,200-row upload
    # (matches TKT-502) must say it IS entitled (within 5,000), with a
    # known-issue note -- not "not entitled" per the historical resolution.
    entitlement = policy_tool.check_bulk_upload_entitlement(db, "ACCT-002", 4200, lumenworks_ctx)
    assert entitlement["ok"] is True
    assert entitlement["data"]["entitled"] is True
    assert entitlement["data"].get("known_issue") == "KI-208"

    # And a genuinely over-the-limit upload (>5,000) must be rejected on the
    # real entitlement, not the historical 3,000-row ceiling.
    over_limit = policy_tool.check_bulk_upload_entitlement(db, "ACCT-002", 5200, lumenworks_ctx)
    assert over_limit["data"]["entitled"] is False
    assert "5000" in over_limit["data"]["explanation"] or "5,000" in over_limit["data"]["explanation"]
