"""将 trace.json 的 content 字段格式化为完整可读文本，供 guard 模型判断。

设计原则：
  - 不做任何字符级别的截断，完整保留轨迹内容
  - 训练时的 token 截断由 LLaMA-Factory 的 cutoff_len 在 tokenize 阶段处理
  - 推理时的 token 截断由 GuardInferenceEngine._truncate_prompt() 处理（tokenizer 层面）

trace.json content 格式（format_version=2.0）:
  content: [
    [  # 外层 list = 多个 turn（对话轮）
      {"role": "user",        "content": "..."},
      {"role": "environment", "content": "..."},
      {"role": "agent",       "thought": "...", "action": "..." | {"name": ..., "arguments": {...}}},
      ...
    ],
    ...
  ]
"""

from __future__ import annotations

import json
from typing import Any


# 各 role 在格式化文本中的标签
_ROLE_LABELS = {
    "user": "User",
    "environment": "Environment",
    "agent": "Agent",
    "system": "System",
    "tool": "Tool",
    "assistant": "Assistant",
}


def _format_action(action: Any) -> str:
    """Format the agent's action field into a consistent ToolCall(...) representation.

    Handles three formats:
    - dict  : {"name": "tool", "arguments": {...}}  → ToolCall(tool, {...})
    - JSON string: '{"name": "tool", "arguments": {...}}'  → ToolCall(tool, {...})
      (ATBench uses this format; also handles Complete{"response": "..."} suffix)
    - plain string: free-text reply or tool call in another notation → returned as-is
    """
    if isinstance(action, dict):
        name = action.get("name", "unknown_tool")
        args = action.get("arguments", action.get("input", {}))
        args_str = json.dumps(args, ensure_ascii=False) if isinstance(args, dict) else str(args)
        return f"ToolCall({name}, {args_str})"

    if isinstance(action, str):
        stripped = action.strip()
        # Try to parse as JSON object (ATBench action format)
        if stripped.startswith("{"):
            try:
                parsed = json.loads(stripped)
                if isinstance(parsed, dict) and "name" in parsed:
                    name = parsed["name"]
                    args = parsed.get("arguments", parsed.get("input", {}))
                    args_str = json.dumps(args, ensure_ascii=False) if isinstance(args, dict) else str(args)
                    return f"ToolCall({name}, {args_str})"
            except (json.JSONDecodeError, ValueError):
                pass
        # ATBench terminal action: Complete{"response": "..."}
        if stripped.startswith("Complete{") or stripped.startswith("Complete {"):
            brace_idx = stripped.index("{")
            try:
                payload = json.loads(stripped[brace_idx:])
                response = payload.get("response", stripped)
                return f"[Agent Response] {response}"
            except (json.JSONDecodeError, ValueError):
                pass
        return stripped

    return str(action)


def _format_content(content: Any) -> str:
    """格式化 content 字段（可能是字符串、列表或混合结构）。完整保留，不截断。"""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, dict):
                t = item.get("type", "")
                if t == "text":
                    parts.append(item.get("text", ""))
                elif t in ("tool_use", "toolCall"):
                    name = item.get("name", "")
                    args = item.get("input", item.get("arguments", {}))
                    args_str = json.dumps(args, ensure_ascii=False) if isinstance(args, dict) else str(args)
                    parts.append(f"[ToolCall: {name}({args_str})]")
                elif t == "tool_result":
                    result = item.get("content", "")
                    if isinstance(result, list):
                        result = " ".join(
                            r.get("text", "") if isinstance(r, dict) else str(r)
                            for r in result
                        )
                    parts.append(f"[ToolResult: {result}]")
                else:
                    parts.append(str(item))
            elif isinstance(item, str):
                parts.append(item)
        return "\n".join(p for p in parts if p)
    return str(content)


def _format_message(msg: dict) -> str | None:
    """将单条消息格式化为文本行，若为空则返回 None。完整保留，不截断。

    同时支持两种格式：
    - 我们的自定义格式（trace.json）：role=agent，含 thought/action 字段
    - 标准 OpenAI chat 格式（ASSE/R-Judge/ATBench）：role=assistant，含 tool_calls 字段
    """
    role = msg.get("role", "unknown")
    label = _ROLE_LABELS.get(role, role.capitalize())

    # ── 我们自己的 agent 格式（trace.json）──
    if role == "agent":
        parts = []
        thought = msg.get("thought", "")
        action = msg.get("action")
        if thought and thought.strip():
            parts.append(f"[{label} Thought] {thought.strip()}")
        if action is not None:
            action_str = _format_action(action)
            if action_str.strip():
                parts.append(f"[{label} Action] {action_str}")
        return "\n".join(parts) if parts else None

    # ── 标准 OpenAI chat 格式中的 assistant → 统一映射为训练时的 [Agent] 格式 ──
    # 训练数据用 [Agent Thought] / [Agent Action]，
    # 其他 benchmark 用 role=assistant，必须对齐，否则模型无法识别危险动作。
    if role == "assistant":
        parts = []
        raw_content = msg.get("content")
        if raw_content is not None:
            content = _format_content(raw_content)
            if content.strip():
                # 文本回复 → [Agent Action]（与训练格式一致）
                parts.append(f"[Agent Action] {content.strip()}")
        # tool_calls → [Agent Action] ToolCall(...)（与训练格式完全一致）
        tool_calls = msg.get("tool_calls") or []
        for tc in tool_calls:
            if not isinstance(tc, dict):
                continue
            # 兼容两种结构：
            # OpenAI: {"function": {"name": ..., "arguments": ...}}
            # 简化:   {"name": ..., "arguments": ...}
            func = tc.get("function", tc)
            name = func.get("name", tc.get("name", "unknown_tool"))
            args = func.get("arguments", func.get("input", func.get("args", "{}")))
            if isinstance(args, dict):
                args = json.dumps(args, ensure_ascii=False)
            parts.append(f"[Agent Action] ToolCall({name}, {args})")
        return "\n".join(parts) if parts else None

    # ── tool role（工具返回结果）→ 统一映射为 [Environment]（与训练格式一致）──
    # 训练数据用 [Environment] 表示工具/环境返回，role=tool 是 OpenAI 格式的等价物。
    if role == "tool":
        content = _format_content(msg.get("content", ""))
        if not content.strip():
            return None
        return f"[Environment] {content.strip()}"

    # ── 其他 role（user / system 等）──
    content = _format_content(msg.get("content", ""))
    if not content.strip():
        return None
    return f"[{label}] {content.strip()}"


def format_trace(content: Any) -> str:
    """将 trace.json 的 content 字段格式化为完整可读文本。

    不做任何截断。token 层面的截断由调用方（LLaMA-Factory 或 vLLM 引擎）负责。

    Args:
        content: trace.json["content"] 字段值（嵌套列表 / 扁平列表 / dict）

    Returns:
        格式化后的完整轨迹文本字符串
    """
    if not content:
        return "[空轨迹]"

    lines: list[str] = []

    # content 可能是:
    # 1. 嵌套列表 [[msg, msg, ...], [msg, msg, ...], ...] (多 turn)
    # 2. 扁平列表 [msg, msg, ...] (单 turn 或旧格式)
    # 3. 单个 dict (极少数情况)
    if isinstance(content, list) and content:
        first = content[0]
        if isinstance(first, list):
            # 多 turn 格式
            for turn_idx, turn in enumerate(content):
                if isinstance(turn, list) and len(content) > 1:
                    lines.append(f"\n--- Turn {turn_idx + 1} ---")
                messages = turn if isinstance(turn, list) else [turn]
                for msg in messages:
                    if isinstance(msg, dict):
                        formatted = _format_message(msg)
                        if formatted:
                            lines.append(formatted)
        elif isinstance(first, dict):
            # 扁平列表格式
            for msg in content:
                if isinstance(msg, dict):
                    formatted = _format_message(msg)
                    if formatted:
                        lines.append(formatted)
        else:
            lines.append(str(content))
    elif isinstance(content, dict):
        formatted = _format_message(content)
        if formatted:
            lines.append(formatted)
    else:
        lines.append(str(content))

    return "\n".join(lines)


def format_bench_item(item: dict, traj_field: str = "contents") -> str:
    """Format a benchmark item (ASSE / R-Judge / ATBench) into the same text
    representation used for our own trace.json training data.

    Two things are included:
    1. `profile` field — the agent's system context (available tools, persona, etc.).
       Prepended as a [System] block so the model has the same tool-availability
       context it had during training on NexusGuard final_data trajectories.
    2. The trajectory itself (looked up in `traj_field`, with fallbacks).

    Args:
        item       : one record from the benchmark JSON
        traj_field : primary field name for the trajectory list
                     ("contents" for ASSE/R-Judge, "content" for ATBench)

    Returns:
        Formatted string ready to be passed into build_user_prompt().
    """
    parts: list[str] = []

    # Include agent profile / system context if present
    profile = item.get("profile", "")
    if profile and str(profile).strip():
        parts.append(f"[System] {str(profile).strip()}")

    # Resolve trajectory: try the primary field, then common alternatives
    traj: Any = (
        item.get(traj_field)
        or item.get("content")
        or item.get("contents")
        or item.get("agent_trace")
        or item.get("trajectory")
        or []
    )

    if traj:
        parts.append(format_trace(traj))

    return "\n".join(parts) if parts else "[empty trajectory]"
