from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional


@dataclass
class ToolActivity:
    """Safe, user-facing summary of a tool call -- never internal chain-of-thought."""
    tool_name: str
    label: str            # e.g. "Checking customer agreement"
    params: dict
    ok: bool
    summary: Optional[str] = None


@dataclass
class PendingAction:
    action_type: str          # "create_escalation"
    ticket_id: str
    account_id: str
    severity: str
    reason: str
    confirmation_token: str
    display_summary: str


@dataclass
class ChatTurnResult:
    reply_text: str
    tool_activity: list[ToolActivity] = field(default_factory=list)
    evidence: list[dict] = field(default_factory=list)
    confidence: Optional[str] = None
    pending_action: Optional[PendingAction] = None
    access_denied: bool = False
