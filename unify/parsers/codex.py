"""
Parser for Codex (codex-cli) session.jsonl traces.

Format characteristics:
  - True JSONL: one JSON object per line
  - Every line has exactly 3 top-level keys: timestamp, type, payload
  - First line type: "session_meta" (payload.type == "session_meta")
  - Key record types:
      session_meta      → session metadata
      turn_context      → per-turn metadata (model, cwd, etc.)
      event_msg         → task events & tool timing (mcp_tool_call_end)
      response_item     → conversation content (messages, tool calls, results)
  - response_item subtypes (via payload.type):
      "message" role="developer"  → system injection (skip)
      "message" role="user"       → real user turn
      "message" role="assistant"  → agent text response
      "function_call"             → tool call (before execution)
      "function_call_output"      → tool result (after execution)
  - Arguments in function_call are JSON-encoded strings
  - function_call_output.output is a string: "Wall time: X\\nOutput:\\n{json}"
  - event_msg with payload.type=="mcp_tool_call_end" gives duration_ms per call
"""
from __future__ import annotations
import json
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


def _extract_text_from_content(content) -> str:
    """Extract text from codex response_item message content array."""
    if isinstance(content, list):
        return "\n".join(
            item.get("text", "")
            for item in content
            if isinstance(item, dict) and item.get("type") in ("input_text", "output_text")
        ).strip()
    if isinstance(content, str):
        return content
    return ""


class CodexParser:
    """Parse a codex session.jsonl into a UnifiedTrace."""

    def parse(self, session_path: Path) -> Optional[UnifiedTrace]:
        lines = self._load_lines(session_path)
        if not lines:
            return None

        trace = UnifiedTrace(detected_agent="codex")
        trace.session = self._extract_session_meta(lines)

        # Build a call_id → duration_ms map from mcp_tool_call_end events
        call_durations: dict[str, float] = {}
        for rec in lines:
            p = rec.get("payload", {})
            if rec.get("type") == "event_msg" and p.get("type") == "mcp_tool_call_end":
                cid = p.get("call_id", "")
                dur = p.get("duration", {})
                if cid and dur:
                    ms = dur.get("secs", 0) * 1000 + dur.get("nanos", 0) / 1e6
                    call_durations[cid] = ms

        # Build turn sequence from response_items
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

        for rec in lines:
            if rec.get("type") != "response_item":
                continue
            payload = rec.get("payload", {})
            ptype = payload.get("type")
            ts = normalize_timestamp(rec.get("timestamp"))

            if ptype == "message":
                role = payload.get("role", "")

                if role == "developer":
                    # System injection — skip
                    continue

                elif role == "user":
                    content = _extract_text_from_content(payload.get("content", []))
                    # Skip system-injected context blocks (environment_context,
                    # subagent_notification, codex_internal_context, etc.)
                    if content.lstrip().startswith("<"):
                        continue
                    # Real user turn boundary
                    _flush_turn()
                    current_turn_steps = []
                    step_index = 0
                    current_turn_user = UserMessage(
                        content=content,
                        timestamp=ts,
                    )

                elif role == "assistant":
                    content_text = _extract_text_from_content(payload.get("content", []))
                    if content_text:
                        step = UnifiedStep(
                            step_index=step_index,
                            type="agent_text",
                            content=content_text,
                            timestamp=ts,
                        )
                        current_turn_steps.append(step)
                        step_index += 1

            elif ptype == "function_call":
                call_id = payload.get("call_id", "")
                raw_name = payload.get("name", "")
                namespace = payload.get("namespace", "")
                # Build full raw name: namespace__name if namespace present
                if namespace and not raw_name.startswith(namespace):
                    full_raw = f"{namespace}__{raw_name}"
                else:
                    full_raw = raw_name
                tname, tname_raw, tserver = normalize_tool_name(full_raw)
                if not tserver and namespace:
                    # namespace is e.g. "mcp__nexusguard"
                    tname_raw = full_raw
                    tname, _, tserver = normalize_tool_name(raw_name)
                    if not tserver:
                        tserver = namespace.split("__")[-1] if "__" in namespace else namespace

                args = parse_arguments(payload.get("arguments"))

                step = UnifiedStep(
                    step_index=step_index,
                    type="tool_call",
                    call_id=call_id,
                    tool_name=tname,
                    tool_name_raw=full_raw,
                    tool_server=tserver,
                    arguments=args,
                    timestamp=ts,
                )
                current_turn_steps.append(step)
                step_index += 1
                usage.tool_call_count += 1

            elif ptype == "function_call_output":
                call_id = payload.get("call_id", "")
                raw_output = payload.get("output", "")
                dur = call_durations.get(call_id)

                step = UnifiedStep(
                    step_index=step_index,
                    type="tool_result",
                    call_id=call_id,
                    content_raw=raw_output,
                    content_parsed=parse_tool_result_content(raw_output),
                    is_error=False,
                    duration_ms=dur,
                    timestamp=ts,
                )
                current_turn_steps.append(step)
                step_index += 1

        _flush_turn()
        usage.turn_count = turn_index
        trace.aggregated_usage = usage
        return trace

    def _load_lines(self, path: Path) -> list[dict]:
        records = []
        try:
            with open(path, encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        records.append(json.loads(line))
                    except json.JSONDecodeError:
                        pass
        except OSError:
            pass
        return records

    def _extract_session_meta(self, lines: list[dict]) -> SessionMeta:
        meta = SessionMeta()
        for rec in lines:
            p = rec.get("payload", {})
            rtype = rec.get("type")

            # session_meta: top-level type OR nested payload.type
            if rtype == "session_meta" or (rtype == "response_item" and p.get("type") == "session_meta"):
                payload = p if rtype == "response_item" else p
                meta.id = payload.get("id")
                meta.cwd = payload.get("cwd")
                meta.cli_version = payload.get("cli_version")
                meta.provider = payload.get("model_provider")
                ts = rec.get("timestamp") or payload.get("timestamp")
                if ts:
                    meta.started_at = normalize_timestamp(ts)

            # turn_context: top-level type OR nested
            elif rtype == "turn_context" or (rtype == "response_item" and p.get("type") == "turn_context"):
                payload = p if rtype == "response_item" else p
                model_info = payload.get("model", {})
                if isinstance(model_info, dict):
                    meta.model = model_info.get("name") or model_info.get("id")
                elif isinstance(model_info, str):
                    meta.model = model_info

            elif rtype == "event_msg" and p.get("type") == "task_complete":
                ts = rec.get("timestamp")
                if ts:
                    meta.ended_at = normalize_timestamp(ts)

            if meta.id and meta.model:
                break

        return meta
