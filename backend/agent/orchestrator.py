"""
Agent orchestrator: the multi-step tool loop.

USER QUESTION -> LLM (with tools) -> [tool calls?] -> execute tools (access
control + deterministic calc enforced in the tool layer) -> feed results
back -> repeat until the LLM gives a final text answer or a
prepare_escalation call surfaces a pending action -- whichever comes first.

Bounded by settings.max_agent_iterations so a misbehaving loop can't run
forever. Chain-of-thought is never exposed -- only safe activity labels
and final text.
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from backend.agent.llm_client import LLMClient, ToolCall
from backend.agent.prompts import build_system_prompt
from backend.agent.state import ChatTurnResult, PendingAction, ToolActivity
from backend.agent.tool_schemas import ACTIVITY_LABELS, TOOLS
from backend.database import repository as repo
from backend.database.repository import UserContext
from backend.tools import actions as actions_tool
from backend.tools import data as data_tool
from backend.tools import documents as documents_tool
from backend.tools import policy as policy_tool


def _dispatch_tool(db: Session, name: str, params: dict, user_context: UserContext) -> dict:
    if name == "search_documents":
        return documents_tool.search_documents(
            query=params["query"],
            user_context=user_context,
            document_type=params.get("document_type"),
            include_deprecated=params.get("include_deprecated", False),
        )
    if name == "get_account":
        return data_tool.get_account(db, params["account_id"], user_context)
    if name == "get_order":
        return data_tool.get_order(db, params["order_id"], user_context)
    if name == "get_account_orders":
        return data_tool.get_account_orders(db, params["account_id"], user_context)
    if name == "get_ticket":
        return data_tool.get_ticket(db, params["ticket_id"], user_context)
    if name == "get_open_tickets":
        return data_tool.get_open_tickets(db, params["account_id"], user_context)
    if name == "get_account_tickets":
        return data_tool.get_account_tickets(db, params["account_id"], user_context)
    if name == "calculate_cancellation_eligibility":
        return policy_tool.calculate_cancellation_eligibility(db, params["order_id"], user_context)
    if name == "calculate_service_credit":
        return policy_tool.calculate_service_credit(db, params["order_id"], user_context)
    if name == "evaluate_sla":
        return policy_tool.evaluate_sla(db, params["ticket_id"], user_context)
    if name == "check_bulk_upload_entitlement":
        return policy_tool.check_bulk_upload_entitlement(
            db, params["account_id"], params["row_count"], user_context
        )
    if name == "check_pickup_webhook_delay":
        return policy_tool.check_pickup_webhook_delay(
            db, params["order_id"], user_context,
            params.get("customer_reported_pickup_minutes_ago"),
        )
    if name == "prepare_escalation":
        return actions_tool.prepare_escalation(
            db, params["ticket_id"], params["severity"], params["reason"], user_context
        )
    return {"ok": False, "error": "unknown_tool", "message": f"Unknown tool: {name}"}


def run_agent_turn(
    db: Session,
    llm_client: LLMClient,
    user_context: UserContext,
    conversation: list[dict],
    max_iterations: int = 6,
) -> ChatTurnResult:
    """conversation: list of {"role": "user"|"assistant", "content": ...}
    for prior turns, PLUS the new user message already appended by the caller.
    """
    account_name = None
    if user_context.account_id:
        acc = repo.get_account(db, user_context.account_id, user_context)
        account_name = acc.account_name if acc else None

    system = build_system_prompt(user_context, account_name)
    messages = list(conversation)

    activity: list[ToolActivity] = []
    evidence: list[dict] = []
    pending_action: PendingAction | None = None
    access_denied = False

    for _ in range(max_iterations):
        response = llm_client.create(system=system, messages=messages, tools=TOOLS)

        if not response.tool_calls:
            return ChatTurnResult(
                reply_text=response.text.strip(),
                tool_activity=activity,
                evidence=evidence,
                pending_action=pending_action,
                access_denied=access_denied,
            )

        # Replay the assistant turn and append the tool results for the next model call.
        messages.append({"role": "assistant", "content": response.raw_content})

        tool_result_blocks = []
        escalation_prepared = False

        for tc in response.tool_calls:
            result = _dispatch_tool(db, tc.name, tc.input, user_context)

            if result.get("error") == "access_denied":
                access_denied = True

            if tc.name == "search_documents" and result.get("ok"):
                for r in result.get("results", []):
                    evidence.append(r)

            if tc.name == "prepare_escalation" and result.get("ok"):
                escalation_prepared = True
                a = result["action"]
                pending_action = PendingAction(
                    action_type=a["action_type"],
                    ticket_id=a["ticket_id"],
                    account_id=a["account_id"],
                    severity=a["severity"],
                    reason=a["reason"],
                    confirmation_token=a["confirmation_token"],
                    display_summary=result["summary"],
                )

            activity.append(ToolActivity(
                tool_name=tc.name,
                label=ACTIVITY_LABELS.get(tc.name, tc.name),
                params=tc.input,
                ok=bool(result.get("ok")),
                summary=result.get("message") or result.get("note"),
            ))

            tool_result_blocks.append({
                "type": "tool_result",
                "tool_use_id": tc.id,
                "name": tc.name,
                "content": _safe_json(result),
            })

        messages.append({"role": "user", "content": tool_result_blocks})

        if escalation_prepared:
            # Ask the model for one more turn to produce the confirmation text,
            # then stop regardless -- we never let the loop continue into
            # execution territory within this turn.
            final = llm_client.create(system=system, messages=messages, tools=TOOLS)
            return ChatTurnResult(
                reply_text=final.text.strip() or (pending_action.display_summary if pending_action else ""),
                tool_activity=activity,
                evidence=evidence,
                pending_action=pending_action,
                access_denied=access_denied,
            )

    return ChatTurnResult(
        reply_text=(
            "I wasn't able to fully resolve this in the available steps. "
            "I'd recommend escalating this to the support team for a closer look."
        ),
        tool_activity=activity,
        evidence=evidence,
        pending_action=pending_action,
        access_denied=access_denied,
        confidence="LOW_ESCALATE",
    )


def _safe_json(obj: dict) -> str:
    import json
    return json.dumps(obj, default=str)
