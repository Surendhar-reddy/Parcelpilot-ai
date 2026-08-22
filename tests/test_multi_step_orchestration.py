"""Verifies the orchestrator's tool loop performs genuine multi-step
reasoning (order -> account context -> deterministic calculation -> final
answer) across several LLM round-trips, using a scripted FakeLLMClient so
the test is deterministic and requires no real API key or network call.
"""
from backend.agent.llm_client import LLMClient, LLMResponse, ToolCall
from backend.agent.orchestrator import run_agent_turn


class FakeLLMClient(LLMClient):
    """Replays a fixed script of responses, one per call to .create()."""

    def __init__(self, script: list[LLMResponse]):
        self._script = list(script)
        self.calls = 0

    def create(self, system: str, messages: list[dict], tools: list[dict]) -> LLMResponse:
        resp = self._script[self.calls]
        self.calls += 1
        return resp


def test_multi_step_cancellation_flow_uses_multiple_tools_in_sequence(db, northstar_ctx):
    """Scripts a realistic multi-step flow: the model first looks up the
    order, then calls the deterministic cancellation calculator, then
    answers -- three separate round-trips, not one batch."""
    script = [
        LLMResponse(
            text="",
            tool_calls=[ToolCall(id="t1", name="get_order", input={"order_id": "ORD-1001"})],
            stop_reason="tool_use",
            raw_content=[{"type": "tool_use", "id": "t1", "name": "get_order",
                          "input": {"order_id": "ORD-1001"}}],
        ),
        LLMResponse(
            text="",
            tool_calls=[ToolCall(id="t2", name="calculate_cancellation_eligibility",
                                  input={"order_id": "ORD-1001"})],
            stop_reason="tool_use",
            raw_content=[{"type": "tool_use", "id": "t2", "name": "calculate_cancellation_eligibility",
                          "input": {"order_id": "ORD-1001"}}],
        ),
        LLMResponse(
            text="Yes -- ORD-1001 can be cancelled with no fee under your Enterprise Agreement.",
            tool_calls=[],
            stop_reason="end_turn",
            raw_content=[{"type": "text", "text": "final"}],
        ),
    ]
    fake = FakeLLMClient(script)

    result = run_agent_turn(
        db=db,
        llm_client=fake,
        user_context=northstar_ctx,
        conversation=[{"role": "user", "content": "Can I cancel ORD-1001 without a fee?"}],
        max_iterations=6,
    )

    assert fake.calls == 3  # three genuine round-trips, not one batch
    tool_names = [a.tool_name for a in result.tool_activity]
    assert tool_names == ["get_order", "calculate_cancellation_eligibility"]
    assert all(a.ok for a in result.tool_activity)
    assert "no fee" in result.reply_text.lower()
    assert result.pending_action is None
    assert result.access_denied is False


def test_prepare_escalation_stops_loop_and_surfaces_pending_action(db, internal_ctx):
    """When the model calls prepare_escalation mid-loop, the orchestrator
    must surface a pending action and stop -- it must never proceed to
    execute in the same turn."""
    script = [
        LLMResponse(
            text="",
            tool_calls=[ToolCall(id="t1", name="prepare_escalation",
                                  input={"ticket_id": "TKT-505", "severity": "P1",
                                         "reason": "Suspected credential exposure"})],
            stop_reason="tool_use",
            raw_content=[{"type": "tool_use", "id": "t1", "name": "prepare_escalation",
                          "input": {"ticket_id": "TKT-505", "severity": "P1",
                                    "reason": "Suspected credential exposure"}}],
        ),
        LLMResponse(
            text="I can create a P1 escalation for TKT-505. Shall I go ahead?",
            tool_calls=[],
            stop_reason="end_turn",
            raw_content=[{"type": "text", "text": "final"}],
        ),
    ]
    fake = FakeLLMClient(script)

    result = run_agent_turn(
        db=db,
        llm_client=fake,
        user_context=internal_ctx,
        conversation=[{"role": "user", "content": "Escalate TKT-505, possible credential exposure."}],
        max_iterations=6,
    )

    assert fake.calls == 2
    assert result.pending_action is not None
    assert result.pending_action.ticket_id == "TKT-505"
    assert result.pending_action.action_type == "create_escalation"
    # Loop must stop here -- no execute_escalation call was scripted or possible.
