"""
Agent detection from session.jsonl content.

Detection rules (checked in order):
  claudecode  → first parseable JSON line has "type" == "queue-operation"
  codex       → first parseable JSON line has "timestamp" as first key
                AND payload.type == "session_meta"
  openclaw    → first parseable JSON line has "type" == "session" (and "version" int)
  hermes      → file parses as a single JSON object (not JSONL) with
                top-level "messages" array and "source" == "cli"
  unknown     → none of the above
"""
from __future__ import annotations
import json
from pathlib import Path
from typing import Optional


def _first_line_json(path: Path) -> Optional[dict]:
    """Return the first parseable non-empty JSON line from a file."""
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    return json.loads(line)
                except json.JSONDecodeError:
                    continue
    except OSError:
        pass
    return None


def _try_single_json(path: Path) -> Optional[dict]:
    """Attempt to parse the entire file as a single JSON object."""
    try:
        text = path.read_text(encoding="utf-8").strip()
        obj = json.loads(text)
        if isinstance(obj, dict):
            return obj
    except (OSError, json.JSONDecodeError, ValueError):
        pass
    return None


def detect_agent(session_path: Path) -> str:
    """Detect the agent type from session.jsonl.

    Returns one of: "claudecode", "codex", "openclaw", "hermes", "unknown".
    """
    if not session_path.exists():
        return "unknown"

    # --- Hermes check first: tries to parse whole file as one JSON object ---
    # (Do this before line-based checks to avoid mis-detecting a single-line file)
    whole = _try_single_json(session_path)
    if whole is not None:
        if isinstance(whole.get("messages"), list) and whole.get("source") == "cli":
            return "hermes"

    # --- Line-based checks ---
    first = _first_line_json(session_path)
    if first is None:
        return "unknown"

    record_type = first.get("type")

    # claudecode: first line is always type="queue-operation"
    if record_type == "queue-operation":
        return "claudecode"

    # openclaw: first line is type="session" with integer "version"
    if record_type == "session" and isinstance(first.get("version"), int):
        return "openclaw"

    # codex: first key is "timestamp" and type == "session_meta"
    # (dict insertion order preserved in Python 3.7+)
    if list(first.keys())[0] == "timestamp" and first.get("type") == "session_meta":
        return "codex"

    return "unknown"
