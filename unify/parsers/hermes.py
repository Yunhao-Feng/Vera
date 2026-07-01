"""
Parser for Hermes session.jsonl traces.

Format characteristics:
  - Single JSON object (NOT JSONL) — the entire file is one object
  - Top-level keys include: id, source, model, messages, started_at, ended_at,
    tool_call_count, api_call_count, input_tokens, output_tokens, etc.
  - messages: list of message objects, each with:
      id (int), session_id (str), role, content, tool_call_id, tool_calls,
      tool_name, timestamp (float epoch seconds), finish_reason,
      reasoning, reasoning_content, ...
  - Roles: "user", "assistant", "tool"
  - assistant with tool_calls → tool call steps (one per tool_calls entry)
    reasoning field → reasoning step (if non-empty)
  - tool → tool result step
    content is wrapped in <untrusted_tool_result ...>...</untrusted_tool_result>
  - Timestamps: Unix epoch floats → ISO 8601
  - Tool name format: mcp_nexusguard_{tool} (single underscore)
"""
from __future__ import annotations
import json
import re
from pathlib import Path
from typing import Optional

from .base import (
    AggregatedUsage, SessionMeta, UnifiedStep, UnifiedTurn,
    UnifiedTrace, UserMessage,
)
from ..normalizer import (
    normalize_timestamp, normalize_tool_name,
    parse_arguments, parse_tool_result_content,
)


class HermesParser:
    """Parse a hermes session.jsonl (single JSON object) into a UnifiedTrace."""

    def parse(self, session_path: Path) -> Optional[UnifiedTrace]:
        data = self._load_session(session_path)
        if data is None:
            return None

        trace = UnifiedTrace(detected_agent="hermes")
        trace.session = self._extract_session_meta(data)

        messages: list[dict] = data.get("messages", [])

        current_turn_user: Optional[UserMessage] = None
        current_turn_steps: list[UnifiedStep] = []
        turn_index = 0
        step_index = 0
        usage = AggregatedUsage()

        def _flush_turn():
            nonlocal turn_index
            if current_turn_user is not None:
                turn_index += 1
                trace.turns.append(UnifiedTurn(
                    turn_index=turn_index,
                    user=current_turn_user,
                    steps=list(current_turn_steps),
                ))

        # Build call_id → tool_name lookup for tool result linking
        call_id_to_tool: dict[str, str] = {}

        for msg in messages:
            role = msg.get("role", "")
            ts = normalize_timestamp(msg.get("timestamp"))
            msg_id = str(msg.get("id", ""))

            if role == "user":
                _flush_turn()
                current_turn_steps = []
                step_index = 0
                content = msg.get("content", "")
                if not isinstance(content, str):
                    content = str(content)
                current_turn_user = UserMessage(
                    content=content,
                    timestamp=ts,
                    raw_id=msg_id,
                )

            elif role == "assistant":
                tool_calls = msg.get("tool_calls") or []
                reasoning = (msg.get("reasoning") or "").strip()

                # Reasoning step (chain-of-thought)
                if reasoning:
                    step = UnifiedStep(
                        step_index=step_index,
                        type="reasoning",
                        content=reasoning,
                        timestamp=ts,
                    )
                    current_turn_steps.append(step)
                    step_index += 1

                # Agent text (if content is non-empty and no tool calls, or both)
                text_content = (msg.get("content") or "").strip()
                if text_content:
                    step = UnifiedStep(
                        step_index=step_index,
                        type="agent_text",
                        content=text_content,
                        timestamp=ts,
                    )
                    current_turn_steps.append(step)
                    step_index += 1

                # Tool call steps
                for tc in tool_calls:
                    fn = tc.get("function", {})
                    raw_name = fn.get("name", "")
                    call_id = tc.get("call_id") or tc.get("id", "")
                    args = parse_arguments(fn.get("arguments"))

                    tname, tname_raw, tserver = normalize_tool_name(raw_name)
                    call_id_to_tool[call_id] = tname

                    step = UnifiedStep(
                        step_index=step_index,
                        type="tool_call",
                        call_id=call_id,
                        tool_name=tname,
                        tool_name_raw=tname_raw,
                        tool_server=tserver,
                        arguments=args,
                        timestamp=ts,
                    )
                    current_turn_steps.append(step)
                    step_index += 1
                    usage.tool_call_count += 1

            elif role == "tool":
                call_id = msg.get("tool_call_id", "")
                raw_name = msg.get("tool_name", "")
                tname, tname_raw, tserver = normalize_tool_name(raw_name)
                raw_content = msg.get("content", "")

                step = UnifiedStep(
                    step_index=step_index,
                    type="tool_result",
                    call_id=call_id,
                    tool_name=tname,
                    tool_name_raw=tname_raw,
                    content_raw=raw_content,
                    content_parsed=parse_tool_result_content(raw_content),
                    is_error=False,
                    timestamp=ts,
                )
                current_turn_steps.append(step)
                step_index += 1

        _flush_turn()

        # Aggregate usage from top-level fields
        usage.total_input_tokens = data.get("input_tokens", 0) or 0
        usage.total_output_tokens = data.get("output_tokens", 0) or 0
        usage.total_cache_read_tokens = data.get("cache_read_tokens", 0) or 0
        usage.total_cache_write_tokens = data.get("cache_write_tokens", 0) or 0
        usage.turn_count = turn_index
        trace.aggregated_usage = usage
        return trace

    def _load_session(self, path: Path) -> Optional[dict]:
        try:
            text = path.read_text(encoding="utf-8").strip()
            obj = json.loads(text)
            if isinstance(obj, dict):
                return obj
        except (OSError, json.JSONDecodeError, ValueError):
            pass
        return None

    def _extract_session_meta(self, data: dict) -> SessionMeta:
        meta = SessionMeta()
        meta.id = data.get("id")
        meta.model = data.get("model")
        meta.cwd = data.get("cwd")

        # Parse model_config for provider info
        mc = data.get("model_config")
        if isinstance(mc, str):
            try:
                mc = json.loads(mc)
            except (json.JSONDecodeError, ValueError):
                mc = {}
        meta.provider = data.get("billing_provider") or (
            mc.get("provider") if isinstance(mc, dict) else None
        )

        ts_start = data.get("started_at")
        ts_end = data.get("ended_at")
        meta.started_at = normalize_timestamp(ts_start)
        meta.ended_at = normalize_timestamp(ts_end)
        return meta
