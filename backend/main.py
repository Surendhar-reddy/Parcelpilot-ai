from __future__ import annotations

from contextlib import asynccontextmanager
from dataclasses import asdict
from typing import Literal, Optional

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.agent.llm_client import build_llm_client
from backend.agent.orchestrator import run_agent_turn
from backend.auth import DEMO_USERS, login as auth_login, resolve_session
from backend.config import settings
from backend.database import repository as repo
from backend.database.repository import UserContext
from backend.database.session import get_session, init_db
from backend.rag.ingest import run_ingestion as run_document_ingestion
from backend.scripts.ingest_data import run_ingestion as run_structured_ingestion
from backend.tools import actions as actions_tool
from backend.tools import data as data_tool

_startup_status = {
    "database_initialized": False,
    "knowledge_base_initialized": False,
    "initialization_error": None,
}


@asynccontextmanager
async def lifespan(_app: FastAPI):
    try:
        database_path = settings.resolve_path(settings.sqlite_path)
        chunks_path = settings.resolve_path(settings.vector_store_path)

        if not database_path.exists():
            run_structured_ingestion(drop=True)
        else:
            init_db()
        _startup_status["database_initialized"] = database_path.exists()

        if not chunks_path.exists():
            run_document_ingestion()
        _startup_status["knowledge_base_initialized"] = chunks_path.exists()
    except Exception as exc:
        _startup_status["initialization_error"] = str(exc)
    yield


app = FastAPI(title="ParcelPilot AI Support API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins.split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------

class LoginRequest(BaseModel):
    user_id: str


class LoginResponse(BaseModel):
    token: str
    user_id: str
    role: str
    account_id: Optional[str]
    display_name: str


@app.get("/api/auth/demo-users")
def list_demo_users():
    return [
        {"user_id": u.user_id, "role": u.role, "account_id": u.account_id, "display_name": u.display_name}
        for u in DEMO_USERS.values()
    ]


@app.post("/api/auth/login", response_model=LoginResponse)
def login(req: LoginRequest):
    token, ctx = auth_login(req.user_id)
    return LoginResponse(
        token=token, user_id=ctx.user_id, role=ctx.role,
        account_id=ctx.account_id, display_name=ctx.display_name,
    )


# ---------------------------------------------------------------------------
# Chat
# ---------------------------------------------------------------------------

class ChatMessage(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    messages: list[ChatMessage]  # full running conversation, last item = new user message


class ToolActivityOut(BaseModel):
    tool_name: str
    label: str
    ok: bool
    summary: Optional[str] = None


class PendingActionOut(BaseModel):
    action_type: str
    ticket_id: str
    account_id: str
    severity: str
    reason: str
    confirmation_token: str
    display_summary: str


class ChatResponse(BaseModel):
    reply: str
    tool_activity: list[ToolActivityOut]
    evidence: list[dict]
    pending_action: Optional[PendingActionOut] = None
    access_denied: bool = False
    confidence: Optional[str] = None


@app.post("/api/chat", response_model=ChatResponse)
def chat(
    req: ChatRequest,
    user_context: UserContext = Depends(resolve_session),
    db: Session = Depends(get_session),
):
    try:
        llm_client = build_llm_client()
    except RuntimeError as e:
        raise HTTPException(status_code=500, detail=str(e))

    conversation = [{"role": m.role, "content": m.content} for m in req.messages]

    result = run_agent_turn(
        db=db,
        llm_client=llm_client,
        user_context=user_context,
        conversation=conversation,
        max_iterations=settings.max_agent_iterations,
    )

    return ChatResponse(
        reply=result.reply_text,
        tool_activity=[
            ToolActivityOut(tool_name=t.tool_name, label=t.label, ok=t.ok, summary=t.summary)
            for t in result.tool_activity
        ],
        evidence=result.evidence,
        pending_action=(
            PendingActionOut(**asdict(result.pending_action)) if result.pending_action else None
        ),
        access_denied=result.access_denied,
        confidence=result.confidence,
    )


# ---------------------------------------------------------------------------
# Direct data endpoints (used by the Orders/Tickets tabs in the frontend)
# ---------------------------------------------------------------------------

@app.get("/api/orders/{order_id}")
def get_order(order_id: str, user_context: UserContext = Depends(resolve_session), db: Session = Depends(get_session)):
    result = data_tool.get_order(db, order_id, user_context)
    if not result["ok"]:
        code = 403 if result["error"] == "access_denied" else 404
        raise HTTPException(status_code=code, detail=result["message"])
    return result["data"]


@app.get("/api/orders")
def get_my_orders(user_context: UserContext = Depends(resolve_session), db: Session = Depends(get_session)):
    if user_context.role != "customer":
        raise HTTPException(status_code=400, detail="Internal users: use /api/orders/{order_id} with a specific account context.")
    result = data_tool.get_account_orders(db, user_context.account_id, user_context)
    return result["data"]


@app.get("/api/tickets/{ticket_id}")
def get_ticket(ticket_id: str, user_context: UserContext = Depends(resolve_session), db: Session = Depends(get_session)):
    result = data_tool.get_ticket(db, ticket_id, user_context)
    if not result["ok"]:
        code = 403 if result["error"] == "access_denied" else 404
        raise HTTPException(status_code=code, detail=result["message"])
    return result["data"]


@app.get("/api/tickets")
def get_my_tickets(user_context: UserContext = Depends(resolve_session), db: Session = Depends(get_session)):
    if user_context.role != "customer":
        raise HTTPException(status_code=400, detail="Internal users: use /api/tickets/{ticket_id} with a specific account context.")
    result = data_tool.get_account_tickets(db, user_context.account_id, user_context)
    return result["data"]


# ---------------------------------------------------------------------------
# Action confirmation -- the ONLY path that can execute a state-changing action
# ---------------------------------------------------------------------------

class ConfirmActionRequest(BaseModel):
    ticket_id: str
    severity: Literal["P1", "P2", "P3"]
    reason: str
    confirmation_token: str
    confirmed: bool


@app.post("/api/actions/confirm")
def confirm_action(
    req: ConfirmActionRequest,
    user_context: UserContext = Depends(resolve_session),
    db: Session = Depends(get_session),
):
    valid_token = actions_tool.consume_pending_escalation(
        req.confirmation_token, req.ticket_id, req.severity, req.reason, user_context
    )
    if not valid_token:
        raise HTTPException(status_code=400, detail="Invalid, expired, or already used confirmation token.")
    if not req.confirmed:
        return {"ok": True, "status": "REJECTED", "message": "Action cancelled -- nothing was executed."}

    result = actions_tool.execute_escalation(
        db, req.ticket_id, req.severity, req.reason, user_context
    )
    if not result["ok"]:
        code = 403 if result["error"] == "access_denied" else 404
        raise HTTPException(status_code=code, detail=result["message"])
    return result


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/health")
def api_health():
    return health()


@app.get("/health/ready")
def readiness():
    ready = (
        _startup_status["database_initialized"]
        and _startup_status["knowledge_base_initialized"]
        and _startup_status["initialization_error"] is None
    )
    return {
        "status": "ok" if ready else "not_ready",
        "database_initialized": _startup_status["database_initialized"],
        "knowledge_base_initialized": _startup_status["knowledge_base_initialized"],
    }
