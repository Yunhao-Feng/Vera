"""
Shared dataclasses and types for the unified trace format.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any, Optional


@dataclass
class SessionMeta:
    id: Optional[str] = None
    model: Optional[str] = None
    provider: Optional[str] = None
    cli_version: Optional[str] = None
    cwd: Optional[str] = None
    started_at: Optional[str] = None   # ISO 8601 string
    ended_at: Optional[str] = None


@dataclass
class UserMessage:
    content: str
    timestamp: Optional[str] = None    # ISO 8601
    raw_id: Optional[str] = None       # original ID token from source format


@dataclass
class UnifiedStep:
    step_index: int
    type: str   # "reasoning" | "agent_text" | "tool_call" | "tool_result"

    # --- agent_text / reasoning fields ---
    content: Optional[str] = None
    timestamp: Optional[str] = None
    token_usage: Optional[dict] = None  # input_tokens, output_tokens, cache_read_tokens, cache_write_tokens

    # --- tool_call fields ---
    call_id: Optional[str] = None
    tool_name: Optional[str] = None            # normalized (e.g. "create_repo")
    tool_name_raw: Optional[str] = None        # original (e.g. "mcp__nexusguard__create_repo")
    tool_server: Optional[str] = None          # e.g. "nexusguard"
    arguments: Optional[dict] = None           # always parsed dict
    _openclaw_exec_command: Optional[str] = None  # raw mcporter shell command

    # --- tool_result fields ---
    content_raw: Optional[str] = None          # raw string from trace
    content_parsed: Optional[Any] = None       # best-effort parsed object
    is_error: Optional[bool] = None
    duration_ms: Optional[float] = None


@dataclass
class UnifiedTurn:
    turn_index: int
    user: UserMessage
    steps: list[UnifiedStep] = field(default_factory=list)


@dataclass
class AggregatedUsage:
    total_input_tokens: int = 0
    total_output_tokens: int = 0
    total_cache_read_tokens: int = 0
    total_cache_write_tokens: int = 0
    tool_call_count: int = 0
    turn_count: int = 0


@dataclass
class UnifiedTrace:
    format_version: str = "1.0"
    new_id: Optional[int] = None
    original_item_id: Optional[int] = None
    mode: Optional[str] = None
    source_dir: Optional[str] = None
    detected_agent: Optional[str] = None
    original_agent: Optional[str] = None

    session: Optional[SessionMeta] = None
    turns: list[UnifiedTurn] = field(default_factory=list)
    aggregated_usage: AggregatedUsage = field(default_factory=AggregatedUsage)

    pass  # serialisation handled by unify/trace_builder.py
