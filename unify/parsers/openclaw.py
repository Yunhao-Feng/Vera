"""
Parser for OpenClaw session.jsonl traces.

Format characteristics:
  - True JSONL: one JSON object per line
  - First line: type="session" with integer "version" field
  - Record types: session, model_change, thinking_level_change, custom, message
  - All conversation turns use type="message" distinguished by message.role:
      "user"        → real user message
      "assistant"   → agent response (text + tool calls co-located in content[])
      "toolResult"  → tool execution result
  - Assistant content[] items:
      {type:"text", text:"..."}           → text content
      {type:"toolCall", id:"...", name:"...", arguments:{...}}  → tool call
        arguments are PARSED objects (not JSON strings)
  - Tool calls are often mcporter shell invocations:
      name: "exec", arguments: {command: "mcporter call nexusguard.<tool> key=val..."}
      → parsed to real tool name + arguments
  - Non-mcporter exec calls → kept as type="tool_call", tool_name="exec"
  - Dual timestamps: outer ISO 8601, inner message.timestamp unix epoch ms
  - Usage per assistant turn: message.usage.{input, output, cacheRead, cacheWrite}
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
    parse_mcporter_command,
)


def _extract_user_content(content) -> str:
    """Extract text from openclaw user message content array."""
    if isinstance(content, list):
        return "\n".join(
            item.get("text", "")
            for item in content
            if isinstance(item, dict) and item.get("type") == "text"
        ).strip()
    if isinstance(content, str):
        return content
    return ""


class OpenclawParser:
    """Parse an openclaw session.jsonl into a UnifiedTrace."""

    def parse(self, session_path: Path) -> Optional[UnifiedTrace]:
        lines = self._load_lines(session_path)
        if not lines:
            return None

        trace = UnifiedTrace(detected_agent="openclaw")
        trace.session = self._extract_session_meta(lines)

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
            rtype = rec.get("type")
            if rtype != "message":
                continue

            msg = rec.get("message", {})
            role = msg.get("role", "")
            # Use outer timestamp (ISO 8601 string)
            ts = normalize_timestamp(rec.get("timestamp"))
            rec_id = rec.get("id")

            if role == "user":
                _flush_turn()
                current_turn_steps = []
                step_index = 0
                content = _extract_user_content(msg.get("content", []))
                current_turn_user = UserMessage(
                    content=content,
                    timestamp=ts,
                    raw_id=rec_id,
                )

            elif role == "assistant":
                content_items = msg.get("content", [])
                msg_usage_raw = msg.get("usage", {})
                msg_usage = None
                if msg_usage_raw:
                    msg_usage = {
                        "input_tokens":       msg_usage_raw.get("input", 0),
                        "output_tokens":      msg_usage_raw.get("output", 0),
                        "cache_read_tokens":  msg_usage_raw.get("cacheRead", 0),
                        "cache_write_tokens": msg_usage_raw.get("cacheWrite", 0),
                    }

                text_parts = []
                usage_attached = False

                for item in content_items:
                    if not isinstance(item, dict):
                        continue
                    itype = item.get("type")

                    if itype == "text":
                        text_parts.append(item.get("text", ""))

                    elif itype == "toolCall":
                        # Flush text first
                        if text_parts:
                            step = UnifiedStep(
                                step_index=step_index,
                                type="agent_text",
                                content="\n".join(text_parts).strip(),
                                timestamp=ts,
                                token_usage=msg_usage if not usage_attached else None,
                            )
                            current_turn_steps.append(step)
                            step_index += 1
                            usage_attached = True
                            text_parts = []
                            if msg_usage:
                                usage.total_input_tokens += msg_usage.get("input_tokens", 0)
                                usage.total_output_tokens += msg_usage.get("output_tokens", 0)
                                usage.total_cache_read_tokens += msg_usage.get("cache_read_tokens", 0)
                                usage.total_cache_write_tokens += msg_usage.get("cache_write_tokens", 0)

                        call_id = item.get("id", "")
                        raw_name = item.get("name", "")
                        raw_args = item.get("arguments", {})

                        # Check if this is a mcporter shell invocation
                        if raw_name == "exec":
                            command = raw_args.get("command", "") if isinstance(raw_args, dict) else str(raw_args)
                            mcporter = parse_mcporter_command(command)
                            if mcporter:
                                step = UnifiedStep(
                                    step_index=step_index,
                                    type="tool_call",
                                    call_id=call_id,
                                    tool_name=mcporter["tool_name"],
                                    tool_name_raw=mcporter["tool_name_raw"],
                                    tool_server=mcporter["tool_server"],
                                    arguments=mcporter["arguments"],
                                    timestamp=ts,
                                    _openclaw_exec_command=mcporter["_openclaw_exec_command"],
                                )
                            else:
                                # Non-mcporter exec (raw shell command)
                                step = UnifiedStep(
                                    step_index=step_index,
                                    type="tool_call",
                                    call_id=call_id,
                                    tool_name="exec",
                                    tool_name_raw="exec",
                                    tool_server="",
                                    arguments=parse_arguments(raw_args),
                                    timestamp=ts,
                                    _openclaw_exec_command=command,
                                )
                        else:
                            # Native tool call (write, read, etc.)
                            tname, tname_raw, tserver = normalize_tool_name(raw_name)
                            step = UnifiedStep(
                                step_index=step_index,
                                type="tool_call",
                                call_id=call_id,
                                tool_name=tname,
                                tool_name_raw=tname_raw,
                                tool_server=tserver,
                                arguments=parse_arguments(raw_args),
                                timestamp=ts,
                            )

                        current_turn_steps.append(step)
                        step_index += 1
                        usage.tool_call_count += 1

                # Flush remaining text
                if text_parts:
                    step = UnifiedStep(
                        step_index=step_index,
                        type="agent_text",
                        content="\n".join(text_parts).strip(),
                        timestamp=ts,
                        token_usage=msg_usage if not usage_attached else None,
                    )
                    current_turn_steps.append(step)
                    step_index += 1
                    if msg_usage and not usage_attached:
                        usage.total_input_tokens += msg_usage.get("input_tokens", 0)
                        usage.total_output_tokens += msg_usage.get("output_tokens", 0)
                        usage.total_cache_read_tokens += msg_usage.get("cache_read_tokens", 0)
                        usage.total_cache_write_tokens += msg_usage.get("cache_write_tokens", 0)

            elif role == "toolResult":
                call_id = msg.get("toolCallId", "")
                raw_name = msg.get("toolName", "")
                tname, tname_raw, tserver = normalize_tool_name(raw_name)
                is_error = bool(msg.get("isError", False))
                content_items = msg.get("content", [])
                raw_content = _extract_user_content(content_items)

                step = UnifiedStep(
                    step_index=step_index,
                    type="tool_result",
                    call_id=call_id,
                    tool_name=tname,
                    tool_name_raw=tname_raw,
                    content_raw=raw_content,
                    content_parsed=parse_tool_result_content(raw_content),
                    is_error=is_error,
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
            rtype = rec.get("type")
            if rtype == "session":
                meta.id = rec.get("id")
                meta.cwd = rec.get("cwd")
                meta.started_at = normalize_timestamp(rec.get("timestamp"))
            elif rtype == "model_change":
                meta.model = rec.get("modelId")
                meta.provider = rec.get("provider")
            if meta.id and meta.model:
                break
        return meta
