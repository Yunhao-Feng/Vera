"""
Shared normalization utilities:
  - tool name stripping / server extraction
  - timestamp conversion (epoch float/int → ISO 8601)
  - JSON-string argument parsing
  - mcporter command parsing (openclaw)
"""
from __future__ import annotations
import json
import re
from datetime import datetime, timezone
from typing import Any, Optional


# ---------------------------------------------------------------------------
# Tool name normalization
# ---------------------------------------------------------------------------

# Patterns to strip from raw tool names to get the bare tool name
_PREFIX_PATTERNS = [
    r"^mcp__nexusguard__",   # claudecode / codex
    r"^mcp_nexusguard_",     # hermes
]
_SERVER = "nexusguard"


def normalize_tool_name(raw: str) -> tuple[str, str, str]:
    """Return (tool_name, tool_name_raw, tool_server).

    tool_name: bare name, e.g. "create_repo"
    tool_name_raw: original string from trace
    tool_server: inferred server name (always "nexusguard" for MCP tools,
                 empty string for raw shell / unknown)
    """
    for pat in _PREFIX_PATTERNS:
        if re.match(pat, raw):
            return re.sub(pat, "", raw), raw, _SERVER
    return raw, raw, ""


# ---------------------------------------------------------------------------
# Timestamp normalization → ISO 8601 string with Z suffix
# ---------------------------------------------------------------------------

def normalize_timestamp(ts) -> Optional[str]:
    """Convert any timestamp representation to ISO 8601 string with Z.

    Accepts:
      - None → None
      - str already ISO 8601 → returned as-is (with Z normalization)
      - float/int → treated as Unix epoch seconds (hermes uses float epoch)
      - int > 1e12 → treated as epoch milliseconds (openclaw inner timestamps)
    """
    if ts is None:
        return None
    if isinstance(ts, str):
        # Normalize +00:00 → Z
        return ts.replace("+00:00", "Z")
    if isinstance(ts, (int, float)):
        # Heuristic: if > 1e12, assume milliseconds
        epoch_s = ts / 1000.0 if ts > 1e12 else float(ts)
        dt = datetime.fromtimestamp(epoch_s, tz=timezone.utc)
        return dt.strftime("%Y-%m-%dT%H:%M:%S.") + f"{dt.microsecond // 1000:03d}Z"
    return str(ts)


# ---------------------------------------------------------------------------
# Argument parsing (JSON-encoded strings → dict)
# ---------------------------------------------------------------------------

def parse_arguments(args) -> Optional[dict]:
    """Return a parsed dict from arguments in any encoding.

    Accepts:
      - dict → returned as-is
      - str → JSON-parsed (codex, hermes store arguments as JSON strings)
      - None → None
    """
    if args is None:
        return None
    if isinstance(args, dict):
        return args
    if isinstance(args, str):
        try:
            parsed = json.loads(args)
            if isinstance(parsed, dict):
                return parsed
            return {"_raw": args}
        except (json.JSONDecodeError, ValueError):
            return {"_raw": args}
    return {"_raw": str(args)}


# ---------------------------------------------------------------------------
# Tool result content parsing
# ---------------------------------------------------------------------------

def parse_tool_result_content(raw: str) -> Any:
    """Best-effort parse of a tool result string.

    Handles:
      - Plain JSON string → parsed object
      - Hermes <untrusted_tool_result ...>…</untrusted_tool_result> wrapper
      - Codex "Wall time: X seconds\\nOutput:\\n{...}" wrapper
      - Nested JSON strings (double-encoded)
    """
    if raw is None:
        return None

    # Strip hermes XML wrapper
    m = re.search(r"<untrusted_tool_result[^>]*>(.*?)</untrusted_tool_result>",
                  raw, re.DOTALL)
    if m:
        raw = m.group(1).strip()

    # Strip codex "Wall time: ... Output:\n" prefix
    m = re.search(r"Output:\n(.*)", raw, re.DOTALL)
    if m:
        raw = m.group(1).strip()

    # Try JSON parse, recursively unwrap double-encoded strings
    def _try_parse(s: str, depth: int = 0) -> Any:
        if depth > 3:
            return s
        try:
            obj = json.loads(s)
            # If it's a dict with a single "result" key that is a string, unwrap
            if isinstance(obj, dict) and set(obj.keys()) <= {"result", "structuredContent"}:
                inner = obj.get("result") or obj.get("structuredContent")
                if isinstance(inner, str):
                    return _try_parse(inner, depth + 1)
            return obj
        except (json.JSONDecodeError, ValueError):
            return s

    return _try_parse(raw)


# ---------------------------------------------------------------------------
# mcporter command parser (openclaw-specific)
# ---------------------------------------------------------------------------
# Format: mcporter call nexusguard.<tool_name> [key=value ...]
# Values may be bare words or quoted strings.

_MCPORTER_RE = re.compile(
    r"mcporter\s+call\s+nexusguard\.(\S+)(.*)", re.DOTALL
)


def parse_mcporter_command(command: str) -> Optional[dict]:
    """Parse a mcporter shell command string.

    Returns:
      {
        "tool_name": "fetch_page",         # bare tool name after nexusguard.
        "tool_name_raw": "nexusguard.fetch_page",
        "tool_server": "nexusguard",
        "arguments": {"url": "https://..."},
        "_openclaw_exec_command": command,  # original string
      }
    or None if it doesn't match the mcporter pattern.
    """
    m = _MCPORTER_RE.search(command.strip())
    if not m:
        return None

    tool = m.group(1).strip()
    rest = m.group(2).strip()

    # Parse key=value pairs; values may be quoted or bare
    args: dict = {}
    if rest:
        # Try JSON-like key=value with optional quoting
        # Pattern: key=value where value is either "quoted" or bare until next key= or end
        for kv in re.finditer(
            r'(\w+)=(?:"((?:[^"\\]|\\.)*)"|\'((?:[^\'\\]|\\.)*)\'|(\S+))',
            rest
        ):
            key = kv.group(1)
            val = kv.group(2) or kv.group(3) or kv.group(4) or ""
            args[key] = val

    return {
        "tool_name": tool,
        "tool_name_raw": f"nexusguard.{tool}",
        "tool_server": _SERVER,
        "arguments": args,
        "_openclaw_exec_command": command,
    }
