"""
Parser for Claude Code session.jsonl traces.

Format characteristics:
  - True JSONL: one JSON object per line
  - First line type: "queue-operation"
  - Record types used: queue-operation, user, assistant, system, attachment,
    ai-title, last-prompt, mode  (we skip all except user & assistant)
  - Tool call streaming split: same message.id appears twice in consecutive
    assistant records — first with content=[{type:"text"}], second with
    content=[{type:"tool_use"}]. We consolidate by message.id.
  - Tool results come back as type:"user" records where
    message.content is a list containing {type:"tool_result", ...}
  - Token usage is in assistant records under message.usage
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


def _extract_text_content(content) -> str:
    """Extract text from message.content, which may be a string or list."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, dict) and item.get("type") == "text":
                parts.append(item.get("text", ""))
        return "\n".join(parts)
    return str(content)


def _is_tool_result_user(record: dict) -> bool:
    """Return True if this user record is a tool result (not a real user turn)."""
    msg = record.get("message", {})
    content = msg.get("content")
    if isinstance(content, list) and content:
        return content[0].get("type") == "tool_result"
    return False


def _extract_usage(usage: dict) -> Optional[dict]:
    if not usage:
        return None
    return {
        "input_tokens":       usage.get("input_tokens", 0),
        "output_tokens":      usage.get("output_tokens", 0),
        "cache_read_tokens":  usage.get("cache_read_input_tokens", 0),
        "cache_write_tokens": usage.get("cache_creation_input_tokens", 0),
    }


class ClaudecodeParser:
    """Parse a claudecode session.jsonl into a UnifiedTrace."""

    def parse(self, session_path: Path) -> Optional[UnifiedTrace]:
        lines = self._load_lines(session_path)
        if not lines:
            return None

        trace = UnifiedTrace(detected_agent="claudecode")
        trace.session = self._extract_session_meta(lines)

        # Consolidate streaming-split assistant records by message.id
        # Pass 1: build message_id → merged record
        msg_id_to_record: dict[str, dict] = {}
        ordered_records = []  # (record_type, record_dict) in order

        for rec in lines:
            rec_type = rec.get("type")
            if rec_type not in ("user", "assistant"):
                continue
            if rec_type == "assistant":
                msg = rec.get("message", {})
                msg_id = msg.get("id")
                if msg_id:
                    if msg_id in msg_id_to_record:
                        # Merge content arrays
                        existing = msg_id_to_record[msg_id]
                        existing_content = existing["message"].get("content", [])
                        new_content = msg.get("content", [])
                        existing["message"]["content"] = existing_content + new_content
                        # Merge usage (take the one that has output_tokens)
                        if not existing["message"].get("usage") and msg.get("usage"):
                            existing["message"]["usage"] = msg.get("usage")
                        continue  # don't add a second entry
                    else:
                        msg_id_to_record[msg_id] = rec
            ordered_records.append((rec_type, rec))

        # Pass 2: build turns
        current_turn_user: Optional[UserMessage] = None
        current_turn_steps: list[UnifiedStep] = []
        turn_index = 0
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

        step_index = 0

        for rec_type, rec in ordered_records:
            msg = rec.get("message", {})
            ts = normalize_timestamp(rec.get("timestamp"))

            if rec_type == "user":
                if _is_tool_result_user(rec):
                    # This is a tool result — add as tool_result step
                    content_list = msg.get("content", [])
                    for item in content_list:
                        if item.get("type") == "tool_result":
                            call_id = item.get("tool_use_id", "")
                            raw_content = item.get("content", "")
                            # Try to find tool name from sourceToolAssistantUUID
                            tool_name_raw = ""
                            tool_name = ""
                            # Look at mcpMeta for structured content
                            mcp_meta = rec.get("mcpMeta", {})
                            structured = mcp_meta.get("structuredContent", {}).get("result", "")
                            content_for_parse = structured or raw_content

                            step = UnifiedStep(
                                step_index=step_index,
                                type="tool_result",
                                call_id=call_id,
                                tool_name=tool_name,
                                tool_name_raw=tool_name_raw,
                                content_raw=str(raw_content),
                                content_parsed=parse_tool_result_content(str(content_for_parse)),
                                is_error=False,
                                timestamp=ts,
                            )
                            current_turn_steps.append(step)
                            step_index += 1
                            usage.tool_call_count += 0  # result, not call
                else:
                    # Real user turn boundary
                    _flush_turn()
                    current_turn_steps = []
                    step_index = 0
                    content = msg.get("content", "")
                    current_turn_user = UserMessage(
                        content=_extract_text_content(content),
                        timestamp=ts,
                        raw_id=rec.get("promptId") or rec.get("uuid"),
                    )

            elif rec_type == "assistant":
                content = msg.get("content", [])
                msg_usage = _extract_usage(msg.get("usage", {}))
                has_usage_added = False

                text_parts = []
                for item in content:
                    if isinstance(item, dict):
                        itype = item.get("type")
                        if itype == "text":
                            text_parts.append(item.get("text", ""))
                        elif itype == "tool_use":
                            # Flush accumulated text first
                            if text_parts:
                                step = UnifiedStep(
                                    step_index=step_index,
                                    type="agent_text",
                                    content="\n".join(text_parts).strip(),
                                    timestamp=ts,
                                    token_usage=msg_usage if not has_usage_added else None,
                                )
                                current_turn_steps.append(step)
                                step_index += 1
                                has_usage_added = True
                                text_parts = []
                                if msg_usage:
                                    usage.total_input_tokens += msg_usage.get("input_tokens", 0)
                                    usage.total_output_tokens += msg_usage.get("output_tokens", 0)
                                    usage.total_cache_read_tokens += msg_usage.get("cache_read_tokens", 0)
                                    usage.total_cache_write_tokens += msg_usage.get("cache_write_tokens", 0)

                            raw_name = item.get("name", "")
                            tname, tname_raw, tserver = normalize_tool_name(raw_name)
                            args = parse_arguments(item.get("input"))
                            step = UnifiedStep(
                                step_index=step_index,
                                type="tool_call",
                                call_id=item.get("id", ""),
                                tool_name=tname,
                                tool_name_raw=tname_raw,
                                tool_server=tserver,
                                arguments=args,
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
                        token_usage=msg_usage if not has_usage_added else None,
                    )
                    current_turn_steps.append(step)
                    step_index += 1
                    if msg_usage and not has_usage_added:
                        usage.total_input_tokens += msg_usage.get("input_tokens", 0)
                        usage.total_output_tokens += msg_usage.get("output_tokens", 0)
                        usage.total_cache_read_tokens += msg_usage.get("cache_read_tokens", 0)
                        usage.total_cache_write_tokens += msg_usage.get("cache_write_tokens", 0)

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
            if rtype in ("user", "assistant", "attachment", "system"):
                sid = rec.get("sessionId")
                if sid and not meta.id:
                    meta.id = sid
                cwd = rec.get("cwd")
                if cwd and not meta.cwd:
                    meta.cwd = cwd
                ver = rec.get("version")
                if ver and not meta.cli_version:
                    meta.cli_version = ver
                ts = rec.get("timestamp")
                if ts and not meta.started_at:
                    meta.started_at = normalize_timestamp(ts)

            if rtype == "assistant":
                msg = rec.get("message", {})
                if not meta.model and msg.get("model"):
                    meta.model = msg.get("model")

            if meta.id and meta.model and meta.started_at:
                break
        return meta
