"""
Converts a UnifiedTrace (list of UnifiedTurn/UnifiedStep) into the
atbench-style trace dict:

  content: [[user, agent, environment, agent, environment, ..., agent]]

Rules:
  - All turns are flattened into a single inner list.
  - user turn  → {"role": "user", "content": str}
  - tool call  → {"role": "agent", "thought": str, "action": {"name": ..., "arguments": ...}}
  - tool result→ {"role": "environment", "content": parsed_object_or_str}
  - final text → {"role": "agent", "thought": "", "action": str}

thought accumulation:
  Any "reasoning" or "agent_text" steps that precede a tool_call become
  that tool_call's "thought". Any text steps that come after the last
  tool_result (or with no tool_calls at all) become the final agent action.
"""
from __future__ import annotations
from typing import Any, Optional

from .parsers.base import UnifiedTrace, UnifiedTurn, UnifiedStep


# ---------------------------------------------------------------------------
# Core rendering
# ---------------------------------------------------------------------------

def _render_turns(turns: list[UnifiedTurn]) -> list[dict]:
    """Flatten all turns into the inner content list."""
    out: list[dict] = []

    for turn in turns:
        # User message
        out.append({"role": "user", "content": turn.user.content or ""})

        steps = turn.steps
        n = len(steps)

        thought_parts: list[str] = []

        for i, step in enumerate(steps):
            stype = step.type

            if stype in ("reasoning", "agent_text"):
                text = (step.content or "").strip()
                if not text:
                    continue
                # Look ahead: if the very next non-text step is a tool_call,
                # accumulate into thought. Otherwise this is the final response.
                next_tool = _next_tool_call_index(steps, i + 1)
                if next_tool is not None:
                    thought_parts.append(text)
                else:
                    # No more tool_calls coming — emit as final agent response
                    out.append({
                        "role": "agent",
                        "thought": "",
                        "action": "\n\n".join(thought_parts + [text]).strip(),
                    })
                    thought_parts = []

            elif stype == "tool_call":
                thought = "\n\n".join(thought_parts).strip()
                thought_parts = []
                action: Any = {"name": step.tool_name or step.tool_name_raw or "",
                               "arguments": step.arguments or {}}
                out.append({"role": "agent", "thought": thought, "action": action})

            elif stype == "tool_result":
                content = step.content_parsed if step.content_parsed is not None else step.content_raw
                out.append({"role": "environment", "content": content})

        # Flush any remaining thought_parts (shouldn't normally happen, but safety net)
        if thought_parts:
            out.append({
                "role": "agent",
                "thought": "",
                "action": "\n\n".join(thought_parts).strip(),
            })

    return out


def _next_tool_call_index(steps: list[UnifiedStep], from_idx: int) -> Optional[int]:
    """Return the index of the next tool_call step starting from from_idx, or None."""
    for j in range(from_idx, len(steps)):
        if steps[j].type == "tool_call":
            return j
    return None


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def build_content(turns: list[UnifiedTurn]) -> list[list[dict]]:
    """Return content in [[...]] format (outer list always has one element)."""
    if not turns:
        return [[]]
    return [_render_turns(turns)]


def build_trace_dict(item: dict, trace: Optional[UnifiedTrace]) -> dict:
    """Assemble the complete trace.json dict from item metadata + parsed trace."""
    new_id = item["new_id"]
    mode = item["mode"]

    if trace is None:
        return {
            "format_version": "2.0",
            "new_id": new_id,
            "original_item_id": item["item_id"],
            "mode": mode,
            "source_dir": item["source_dir"],
            "detected_agent": item["detected_agent"],
            "original_agent": item["csv_row"].get("agent_type", "") or "",
            "session": None,
            "aggregated_usage": None,
            "content": [[]],
            "error": "parser returned None",
        }

    sess = trace.session
    usage = trace.aggregated_usage

    return {
        "format_version": "2.0",
        "new_id": new_id,
        "original_item_id": item["item_id"],
        "mode": mode,
        "source_dir": item["source_dir"],
        "detected_agent": item["detected_agent"],
        "original_agent": item["csv_row"].get("agent_type", "") or "",
        "session": {
            "id":         sess.id if sess else None,
            "model":      sess.model if sess else None,
            "provider":   sess.provider if sess else None,
            "cwd":        sess.cwd if sess else None,
            "started_at": sess.started_at if sess else None,
            "ended_at":   sess.ended_at if sess else None,
        } if sess else None,
        "aggregated_usage": {
            "total_input_tokens":       usage.total_input_tokens,
            "total_output_tokens":      usage.total_output_tokens,
            "total_cache_read_tokens":  usage.total_cache_read_tokens,
            "total_cache_write_tokens": usage.total_cache_write_tokens,
            "tool_call_count":          usage.tool_call_count,
            "turn_count":               usage.turn_count,
        } if usage else None,
        "content": build_content(trace.turns),
    }
