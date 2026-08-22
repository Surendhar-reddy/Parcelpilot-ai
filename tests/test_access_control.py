from backend.tools import data as data_tool


def test_customer_can_access_own_order(db, northstar_ctx):
    result = data_tool.get_order(db, "ORD-1001", northstar_ctx)
    assert result["ok"] is True
    assert result["data"]["account_id"] == "ACCT-001"


def test_customer_cannot_access_other_account_order(db, northstar_ctx):
    result = data_tool.get_order(db, "ORD-2001", northstar_ctx)  # LumenWorks order
    assert result["ok"] is False
    assert result["error"] == "access_denied"


def test_customer_cannot_access_other_account_ticket(db, lumenworks_ctx):
    result = data_tool.get_ticket(db, "TKT-501", lumenworks_ctx)  # Northstar ticket
    assert result["ok"] is False
    assert result["error"] == "access_denied"


def test_customer_cannot_list_other_account_orders(db, northstar_ctx):
    result = data_tool.get_account_orders(db, "ACCT-002", northstar_ctx)
    assert result["ok"] is False
    assert result["error"] == "access_denied"


def test_internal_user_can_access_any_account(db, internal_ctx):
    result = data_tool.get_order(db, "ORD-2001", internal_ctx)
    assert result["ok"] is True
    result2 = data_tool.get_ticket(db, "TKT-501", internal_ctx)
    assert result2["ok"] is True


def test_customer_gets_own_account_only(db, northstar_ctx):
    result = data_tool.get_account(db, "ACCT-002", northstar_ctx)
    assert result["ok"] is False
    assert result["error"] == "access_denied"
