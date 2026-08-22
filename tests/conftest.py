import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest

from backend.scripts.ingest_data import run_ingestion
from backend.rag.ingest import run_ingestion as run_doc_ingestion
from backend.database.session import SessionLocal
from backend.database.repository import UserContext


@pytest.fixture(scope="session", autouse=True)
def _ingest_once():
    run_ingestion(drop=True)
    run_doc_ingestion()
    yield


@pytest.fixture()
def db():
    session = SessionLocal()
    yield session
    session.close()


@pytest.fixture()
def northstar_ctx():
    return UserContext(user_id="cust_northstar", role="customer", account_id="ACCT-001", display_name="Northstar Logistics")


@pytest.fixture()
def lumenworks_ctx():
    return UserContext(user_id="cust_lumenworks", role="customer", account_id="ACCT-002", display_name="LumenWorks")


@pytest.fixture()
def internal_ctx():
    return UserContext(user_id="internal_ops", role="internal", account_id=None, display_name="ParcelPilot Ops")
