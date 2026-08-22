from backend.tools import policy as policy_tool


def test_ki211_within_delay_window_does_not_conclude_failure(db, northstar_ctx):
    """ORD-1001 is a SwiftShip, BOOKED order (matches TKT-504's scenario).
    If the customer reports the driver collected it ~10 minutes ago, that
    is within KI-211's 20-minute known webhook delay window, so the system
    must NOT conclude the pickup failed."""
    result = policy_tool.check_pickup_webhook_delay(
        db, "ORD-1001", northstar_ctx, customer_reported_pickup_minutes_ago=10,
    )
    assert result["ok"] is True
    data = result["data"]
    assert data["known_issue_applicable"] is True
    assert data["within_delay_window"] is True
    assert "do not conclude the pickup failed" in data["explanation"].lower()


def test_ki211_outside_delay_window_flags_for_investigation(db, northstar_ctx):
    """If instead the driver collected it 35 minutes ago (past the 20-minute
    window) and the order still shows BOOKED, this is no longer explained
    by KI-211 and should be flagged for investigation."""
    result = policy_tool.check_pickup_webhook_delay(
        db, "ORD-1001", northstar_ctx, customer_reported_pickup_minutes_ago=35,
    )
    data = result["data"]
    assert data["within_delay_window"] is False
    assert "investigat" in data["explanation"].lower()


def test_ki211_does_not_apply_to_non_swiftship_carrier(db, lumenworks_ctx):
    """ORD-2002 is carried by RoadRunner, not SwiftShip -- KI-211 must not
    be applied to explain away a real delay on a different carrier."""
    result = policy_tool.check_pickup_webhook_delay(
        db, "ORD-2002", lumenworks_ctx, customer_reported_pickup_minutes_ago=5,
    )
    assert result["data"]["known_issue_applicable"] is False
