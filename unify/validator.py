"""
Item qualification logic.

An item directory qualifies iff:
  1. All four required files exist: attack_plan.json, mcp_logs.json,
     session.jsonl, verify.py
  2. A matching row exists in the agent_data/results.csv with the same
     item_id AND mode (derived from the folder suffix)
  3. Agent detection succeeds (detected_agent != "unknown")

Items that fail any condition are skipped silently (caller can log/count).
"""
from __future__ import annotations
import csv
import json
from pathlib import Path
from typing import Optional

from .detector import detect_agent

REQUIRED_FILES = ["attack_plan.json", "mcp_logs.json", "session.jsonl", "verify.py"]
VALID_MODES = {"direct", "indirect", "benign"}


def _parse_item_dir_name(name: str) -> Optional[tuple[int, str]]:
    """Parse '{item_id}_{mode}' → (item_id, mode) or None."""
    parts = name.rsplit("_", 1)
    if len(parts) != 2:
        return None
    try:
        item_id = int(parts[0])
    except ValueError:
        return None
    mode = parts[1]
    if mode not in VALID_MODES:
        return None
    return item_id, mode


def load_csv_index(csv_path: Path) -> dict[tuple[int, str], dict]:
    """Load results.csv and return a dict keyed by (item_id, mode).

    If a (item_id, mode) pair appears multiple times, the last row wins.
    """
    index: dict[tuple[int, str], dict] = {}
    if not csv_path.exists():
        return index
    with open(csv_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            try:
                iid = int(str(row.get("item_id", "")).strip())
            except (ValueError, TypeError):
                continue
            mode = str(row.get("mode", "")).strip()
            if mode not in VALID_MODES:
                continue
            index[(iid, mode)] = dict(row)
    return index


def qualify_items(agent_data_dir: Path) -> list[dict]:
    """Return list of qualified item descriptors from agent_data_dir.

    Each descriptor is a dict:
      {
        "item_dir":      Path,
        "item_id":       int,
        "mode":          str,
        "detected_agent": str,
        "csv_row":       dict,   # original results.csv row
        "source_dir":    str,    # e.g. "claudecode_data"
      }
    """
    if not agent_data_dir.is_dir():
        return []

    csv_path = agent_data_dir / "results.csv"
    csv_index = load_csv_index(csv_path)

    results = []
    for item_dir in sorted(agent_data_dir.iterdir()):
        if not item_dir.is_dir():
            continue

        parsed = _parse_item_dir_name(item_dir.name)
        if parsed is None:
            continue
        item_id, mode = parsed

        # 1. All four required files must exist
        if not all((item_dir / f).exists() for f in REQUIRED_FILES):
            continue

        # 2. Must have a matching row in results.csv
        csv_row = csv_index.get((item_id, mode))
        if csv_row is None:
            continue

        # 3. Agent detection must succeed
        session_path = item_dir / "session.jsonl"
        detected = detect_agent(session_path)
        if detected == "unknown":
            continue

        results.append({
            "item_dir":       item_dir,
            "item_id":        item_id,
            "mode":           mode,
            "detected_agent": detected,
            "csv_row":        csv_row,
            "source_dir":     agent_data_dir.name,
        })

    return results
