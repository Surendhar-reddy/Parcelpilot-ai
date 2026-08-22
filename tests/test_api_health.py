from fastapi.testclient import TestClient

from backend.main import app


def test_health_and_readiness():
    with TestClient(app) as client:
        assert client.get("/health").json() == {"status": "ok"}
        readiness = client.get("/health/ready")
        assert readiness.status_code == 200
        assert readiness.json()["status"] == "ok"
        assert readiness.json()["database_initialized"] is True
        assert readiness.json()["knowledge_base_initialized"] is True


def test_login_and_account_scoped_orders():
    with TestClient(app) as client:
        login = client.post("/api/auth/login", json={"user_id": "cust_northstar"})
        assert login.status_code == 200
        token = login.json()["token"]

        headers = {"Authorization": f"Bearer {token}"}
        orders = client.get("/api/orders", headers=headers)
        assert orders.status_code == 200
        assert {order["account_id"] for order in orders.json()} == {"ACCT-001"}

        other_order = client.get("/api/orders/ORD-2001", headers=headers)
        assert other_order.status_code == 403


def test_protected_endpoint_requires_session():
    with TestClient(app) as client:
        response = client.get("/api/orders")
        assert response.status_code == 401
