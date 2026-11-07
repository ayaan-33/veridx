"""Shared machinery: validated JSON calls and the bounded tool-use loop."""
from __future__ import annotations

import json
from typing import Callable, Optional, Type, TypeVar

from pydantic import BaseModel, ValidationError

from ..jsonparse import extract_json
from ..llm import LLMClient

T = TypeVar("T", bound=BaseModel)


class AgentError(RuntimeError):
    """An agent failed to return a valid structured answer after retries."""


def _repair_msg(err: Exception) -> str:
    return (f"Your previous reply could not be used: {str(err)[:300]}\n"
            "Reply again with ONLY the JSON object in the required format.")


def call_json(client: LLMClient, role: str, messages: list[dict], *, task: str,
              schema: Optional[Type[T]] = None, retries: int = 2, temperature: float = 0.0,
              max_tokens: int = 1500, sample_tag: str = "", on_response: Callable | None = None):
    """Call a role and return (parsed_object, last_response). Retries with a
    repair message when the JSON is missing or fails schema validation."""
    msgs = list(messages)
    last_err: Exception | None = None
    for _ in range(retries + 1):
        r = client.chat(role, msgs, task=task, temperature=temperature, max_tokens=max_tokens,
                        sample_tag=sample_tag)
        if on_response:
            on_response(r)
        try:
            data = extract_json(r.text)
            return (schema.model_validate(data) if schema else data), r
        except (ValueError, ValidationError) as e:
            last_err = e
            msgs = msgs + [{"role": "assistant", "content": r.text or "(empty)"},
                           {"role": "user", "content": _repair_msg(e)}]
    raise AgentError(f"{task}: invalid output after {retries + 1} attempts: {last_err}")


def run_tool_loop(client: LLMClient, role: str, system: str, user: str, *, task: str,
                  tools: dict[str, Callable[..., dict]], max_tool_calls: int, schema: Type[T],
                  tool_log: list | None = None, agent_name: str = "", temperature: float = 0.0,
                  max_tokens: int = 1500, sample_tag: str = "", on_response: Callable | None = None) -> T:
    """Let an agent call tools (bounded) until it returns {"action": "final", ...}."""
    messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    used = 0
    for _ in range(max_tool_calls + 3):
        data, r = call_json(client, role, messages, task=task, temperature=temperature,
                            max_tokens=max_tokens, sample_tag=sample_tag, on_response=on_response)
        action = str(data.get("action", "final")).lower()
        if action == "tool":
            name = data.get("tool")
            args = data.get("args") or {}
            messages.append({"role": "assistant", "content": json.dumps(data)})
            if used >= max_tool_calls or name not in tools:
                reason = ("tool-call limit reached" if used >= max_tool_calls
                          else f"unknown tool: {name}")
                result = {"error": reason}
                if tool_log is not None:
                    tool_log.append({"agent": agent_name, "tool": name, "args": args,
                                     "result": result, "executed": False, "found": False})
                messages.append({"role": "user", "content":
                                 "No more tool calls are allowed. Reply now with your final JSON (action=final)."})
                continue
            try:
                result = tools[name](**args)
            except TypeError as e:
                result = {"error": f"bad arguments: {e}"}
            used += 1
            if tool_log is not None:
                tool_log.append({"agent": agent_name, "tool": name, "args": args, "result": result,
                                 "executed": True,
                                 "found": bool(result.get("found", "error" not in result))})
            messages.append({"role": "user", "content":
                             f"TOOL RESULT ({name}): {json.dumps(result, ensure_ascii=False)}\n"
                             "Continue. Reply with JSON only."})
            continue
        final = {k: v for k, v in data.items() if k != "action"}
        try:
            return schema.model_validate(final)
        except ValidationError as e:
            messages += [{"role": "assistant", "content": json.dumps(data)},
                         {"role": "user", "content": _repair_msg(e)}]
    raise AgentError(f"{task}: no final answer within the step budget")
