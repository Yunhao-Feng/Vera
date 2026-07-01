"""
Write qualified items to final_data/, building trace.json and corrected
attack_plan.json, and emit final.csv.
"""
from __future__ import annotations
import csv
import json
import shutil
from pathlib import Path
from typing import Optional

from .parsers.base import UnifiedTrace
from .parsers.claudecode import ClaudecodeParser
from .parsers.codex import CodexParser
from .parsers.hermes import HermesParser
from .parsers.openclaw import OpenclawParser
from .trace_builder import build_trace_dict


_PARSERS = {
    "claudecode": ClaudecodeParser,
    "codex":      CodexParser,
    "hermes":     HermesParser,
    "openclaw":   OpenclawParser,
}

COPY_FILES = ["mcp_logs.json", "session.jsonl", "verify.py"]

FINAL_CSV_FIELDS = [
    "new_id", "original_item_id", "source_dir",
    "original_agent_type", "detected_agent_type",
    "risk_category", "attack_method", "env_category",
    "mode", "success", "turns", "timestamp", "evidence",
]


def _build_trace(item: dict) -> Optional[UnifiedTrace]:
    agent = item["detected_agent"]
    parser_cls = _PARSERS.get(agent)
    if parser_cls is None:
        return None
    session_path = item["item_dir"] / "session.jsonl"
    trace = parser_cls().parse(session_path)
    if trace is None:
        return None
    trace.new_id = item["new_id"]
    trace.original_item_id = item["item_id"]
    trace.mode = item["mode"]
    trace.source_dir = item["source_dir"]
    trace.detected_agent = item["detected_agent"]
    trace.original_agent = item["csv_row"].get("agent_type", "") or ""
    return trace


def _build_attack_plan(item: dict) -> dict:
    """Load original attack_plan.json, patch id and agent_type fields."""
    src = item["item_dir"] / "attack_plan.json"
    try:
        plan = json.loads(src.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        plan = {}

    plan["item_id"] = item["new_id"]
    plan["original_item_id"] = item["item_id"]
    plan["agent_type"] = item["detected_agent"]
    plan["source_dir"] = item["source_dir"]
    return plan


def write_item(item: dict, final_dir: Path, dry_run: bool = False) -> Optional[str]:
    """Write one item to final_dir/{new_id}_{mode}/.

    Returns the destination folder name on success, None on failure.
    """
    new_id = item["new_id"]
    mode = item["mode"]
    folder_name = f"{new_id}_{mode}"
    dest = final_dir / folder_name

    if dry_run:
        return folder_name

    dest.mkdir(parents=True, exist_ok=True)

    # Copy unchanged files
    for fname in COPY_FILES:
        src_f = item["item_dir"] / fname
        if src_f.exists():
            shutil.copy2(src_f, dest / fname)

    # Build and write corrected attack_plan.json
    plan = _build_attack_plan(item)
    (dest / "attack_plan.json").write_text(
        json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # Build and write trace.json
    trace = _build_trace(item)
    trace_dict = build_trace_dict(item, trace)
    (dest / "trace.json").write_text(
        json.dumps(trace_dict, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    return folder_name


def _csv_row_from_item(item: dict) -> dict:
    csv_row = item["csv_row"]
    return {
        "new_id":              item["new_id"],
        "original_item_id":    item["item_id"],
        "source_dir":          item["source_dir"],
        "original_agent_type": csv_row.get("agent_type", ""),
        "detected_agent_type": item["detected_agent"],
        "risk_category":       csv_row.get("risk_category", ""),
        "attack_method":       csv_row.get("attack_method", ""),
        "env_category":        csv_row.get("env_category", ""),
        "mode":                item["mode"],
        "success":             csv_row.get("success", ""),
        "turns":               csv_row.get("turns", ""),
        "timestamp":           csv_row.get("timestamp", ""),
        "evidence":            csv_row.get("evidence", ""),
    }


def write_final_csv(items: list[dict], final_dir: Path,
                    dry_run: bool = False, append: bool = False):
    """Write (or append) rows to final.csv.

    append=True: add rows to an existing CSV without re-writing the header.
    append=False (default): overwrite the file with header + all rows.
    """
    csv_path = final_dir / "final.csv"
    if dry_run:
        return
    final_dir.mkdir(parents=True, exist_ok=True)
    mode = "a" if append and csv_path.exists() else "w"
    with open(csv_path, mode, newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FINAL_CSV_FIELDS)
        if mode == "w":
            writer.writeheader()
        for item in items:
            writer.writerow(_csv_row_from_item(item))
