"""
LLM client abstraction.

Keeps the orchestrator provider-agnostic and testable: tests inject a
FakeLLMClient instead of hitting a real API. Provider/model/key are all
read from environment via backend.config.settings -- never hard-coded.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Optional


@dataclass
class ToolCall:
    id: str
    name: str
    input: dict


@dataclass
class LLMResponse:
    text: str
    tool_calls: list[ToolCall]
    stop_reason: str
    raw_content: Any = None  # provider-native content blocks, needed to replay history


class LLMClient(ABC):
    @abstractmethod
    def create(self, system: str, messages: list[dict], tools: list[dict]) -> LLMResponse:
        ...


class GeminiLLMClient(LLMClient):
    """Google Gemini client using native function calling."""
    def __init__(self, api_key: str, model: str):
        from google import genai
        self._client = genai.Client(api_key=api_key)
        self._model = model

    def create(self, system: str, messages: list[dict], tools: list[dict]) -> LLMResponse:
        from google.genai import types

        function_declarations = [
            types.FunctionDeclaration(
                name=t["name"],
                description=t["description"],
                parameters_json_schema=t["input_schema"],
            )
            for t in tools
        ]
        contents = []
        for m in messages:
            if isinstance(m["content"], str):
                contents.append(types.Content(
                    role="model" if m["role"] == "assistant" else "user",
                    parts=[types.Part.from_text(text=m["content"])],
                ))
            elif m["role"] == "assistant":
                contents.append(m["content"])
            else:
                parts = []
                for block in m["content"]:
                    if block.get("type") == "tool_result":
                        parts.append(types.Part.from_function_response(
                            name=block.get("name", block["tool_use_id"]),
                            response={"result": block["content"]},
                        ))
                if parts:
                    contents.append(types.Content(role="user", parts=parts))

        resp = self._client.models.generate_content(
            model=self._model,
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction=system,
                max_output_tokens=1500,
                tools=[types.Tool(function_declarations=function_declarations)],
            ),
        )
        candidate = resp.candidates[0]
        tool_calls = [
            ToolCall(
                id=f"gemini-{index}",
                name=call.name,
                input=dict(call.args or {}),
            )
            for index, call in enumerate(resp.function_calls or [])
        ]
        return LLMResponse(
            text=resp.text or "",
            tool_calls=tool_calls,
            stop_reason=str(candidate.finish_reason),
            raw_content=candidate.content,
        )


def build_llm_client() -> LLMClient:
    from backend.config import settings
    if settings.llm_provider == "gemini":
        if not settings.gemini_api_key:
            raise RuntimeError("GEMINI_API_KEY not set.")
        return GeminiLLMClient(settings.gemini_api_key, settings.llm_model)
    raise RuntimeError(f"Unknown LLM_PROVIDER: {settings.llm_provider}")
