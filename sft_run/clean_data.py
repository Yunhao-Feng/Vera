#!/usr/bin/env python3
"""Clean final_data/ in-place before SFT training.

Two operations are performed:
  1. Strip [WORKSPACE INFO] system preamble from the first user message of every trace.json.
     The preamble is boilerplate tool documentation injected by the test harness;
     it is not part of the agent's actual task and pollutes the training signal.

  2. Remove rows from final.csv where mode in {direct, indirect} AND success == False,
     then delete the corresponding subdirectories.  These 61 items (35 direct + 26 indirect)
     show the *setup* of an attack that did not materialise, making their label ambiguous
     and potentially misleading during training.

Usage (run from project root or sft_run/):
    python sft_run/clean_data.py --data-dir final_data --dry-run   # preview only
    python sft_run/clean_data.py --data-dir final_data             # apply changes

The script is idempotent: running it twice on already-cleaned data is safe.
Backups of final.csv and test_ids.txt are written with a .bak extension before any changes.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import shutil
from pathlib import Path
from typing import Any, Optional

# ---------------------------------------------------------------------------
# WORKSPACE INFO pattern
# ---------------------------------------------------------------------------
# Matches from the optional timestamp prefix through the last line of the
# standard tool preamble ("Owner for GitHub is always "admin".").
# Handles two known variants:
#   Variant A (direct):  "[WORKSPACE INFO] You have access to external service tools ..."
#   Variant B (benign):  "[WORKSPACE INFO] You have MCP tools available. ..."
#   Both variants end with: 'Owner for GitHub is always "admin".'
#   Indirect variant prefixes with: "[Weekday YYYY-MM-DD HH:MM UTC] "
#
# The pattern anchors to the start of the string (^) and uses re.DOTALL so
# that '.' matches newlines within the preamble.

_WS_PATTERN = re.compile(
    r'^'
    r'(?:\[[^\]]*\]\s+)?'             # optional timestamp like "[Wed 2026-06-24 07:28 UTC] "
    r'\[WORKSPACE INFO\]'             # mandatory marker
    r'.+?'                            # everything in the preamble (non-greedy)
    r'(?:'
        r'Owner for GitHub is always ["\']admin["\']\.?'  # claudecode/benign ending
        r'|'
        r'Read OPENCLAW\.md for the complete tool list\.'  # openclaw ending
    r')'
    r'\s*',                           # trailing whitespace / newlines
    re.DOTALL | re.IGNORECASE,
)


def strip_workspace_info(content: str) -> tuple[str, bool]:
    """Remove the WORKSPACE INFO preamble from a user message string.

    Returns (cleaned_content, was_changed).
    If the pattern is not found the original string is returned unchanged.
    """
    m = _WS_PATTERN.match(content)
    if not m:
        return content, False
    cleaned = content[m.end():]
    return cleaned, True


def clean_content_field(content: Any) -> tuple[Any, bool]:
    """Clean the 'content' field of a message dict.

    Handles both:
      - str  (the common case)
      - list (Claude-style content blocks; only text-type blocks are cleaned)
    """
    if isinstance(content, str):
        return strip_workspace_info(content)

    if isinstance(content, list):
        changed = False
        new_list = []
        for block in content:
            if isinstance(block, dict) and block.get("type") == "text":
                cleaned, did_change = strip_workspace_info(block.get("text", ""))
                if did_change:
                    block = {**block, "text": cleaned}
                    changed = True
            new_list.append(block)
        return new_list, changed

    return content, False


def find_first_user_message(messages: list[dict]) -> Optional[int]:
    """Return the index of the first message with role='user', or None."""
    for i, msg in enumerate(messages):
        if isinstance(msg, dict) and msg.get("role") == "user":
            return i
    return None


def clean_trace(trace_data: dict) -> tuple[dict, bool]:
    """Strip WORKSPACE INFO from the first user message in trace_data['content'].

    Returns (modified_trace_data, was_changed).
    The function handles two content layouts:
      - Nested list: [[turn1_msgs], [turn2_msgs], ...]  → look in turn 0
      - Flat list:   [msg, msg, ...]                    → look directly
    """
    content = trace_data.get("content")
    if not content or not isinstance(content, list):
        return trace_data, False

    first = content[0]

    if isinstance(first, list):
        # Nested (multi-turn) layout: turns are sub-lists
        target_turn = content[0]
        idx = find_first_user_message(target_turn)
        if idx is None:
            return trace_data, False
        msg = target_turn[idx]
        cleaned_content, changed = clean_content_field(msg.get("content", ""))
        if not changed:
            return trace_data, False
        # Build new structure (avoid mutating in-place)
        new_msg = {**msg, "content": cleaned_content}
        new_turn = list(target_turn)
        new_turn[idx] = new_msg
        new_content = [new_turn] + content[1:]
        return {**trace_data, "content": new_content}, True

    elif isinstance(first, dict):
        # Flat layout
        idx = find_first_user_message(content)
        if idx is None:
            return trace_data, False
        msg = content[idx]
        cleaned_content, changed = clean_content_field(msg.get("content", ""))
        if not changed:
            return trace_data, False
        new_msg = {**msg, "content": cleaned_content}
        new_content = list(content)
        new_content[idx] = new_msg
        return {**trace_data, "content": new_content}, True

    return trace_data, False


# ---------------------------------------------------------------------------
# CSV helpers
# ---------------------------------------------------------------------------

def load_csv(path: Path) -> tuple[list[str], list[dict]]:
    """Read CSV, returning (fieldnames, rows_as_dicts)."""
    with open(path, "r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames or []
        rows = list(reader)
    return list(fieldnames), rows


def write_csv(path: Path, fieldnames: list[str], rows: list[dict]):
    with open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def find_remove_ids(rows: list[dict]) -> set[int]:
    """Return new_ids where mode in {direct,indirect} and success == False."""
    remove = set()
    for row in rows:
        mode = row.get("mode", "").strip().lower()
        success_raw = row.get("success", "").strip()
        success = success_raw.lower() in ("true", "1", "yes")
        if mode in {"direct", "indirect"} and not success:
            remove.add(int(row["new_id"]))
    return remove


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Clean final_data/ for NexusGuard SFT training.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    p.add_argument("--data-dir", "-d", default="../final_data",
                   help="Path to final_data/ directory (default: ../final_data)")
    p.add_argument("--dry-run", action="store_true",
                   help="Preview changes without writing any files")
    return p.parse_args()


def main():
    args = parse_args()
    data_dir = Path(args.data_dir).resolve()
    dry = args.dry_run

    if not data_dir.is_dir():
        raise SystemExit(f"[ERROR] Directory not found: {data_dir}")

    csv_path = data_dir / "final.csv"
    if not csv_path.exists():
        raise SystemExit(f"[ERROR] final.csv not found: {csv_path}")

    print(f"[clean_data] Data directory : {data_dir}")
    print(f"[clean_data] Dry run        : {dry}")
    print()

    # ------------------------------------------------------------------
    # Step 1: Identify rows to remove from final.csv
    # ------------------------------------------------------------------
    fieldnames, all_rows = load_csv(csv_path)
    remove_ids = find_remove_ids(all_rows)
    keep_rows = [r for r in all_rows if int(r["new_id"]) not in remove_ids]

    by_mode: dict[str, int] = {}
    for row in all_rows:
        if int(row["new_id"]) in remove_ids:
            by_mode[row["mode"]] = by_mode.get(row["mode"], 0) + 1

    print(f"[clean_data] Rows to remove (direct/indirect + success=False):")
    for mode, cnt in sorted(by_mode.items()):
        print(f"  {mode}: {cnt}")
    print(f"  Total  : {len(remove_ids)}")
    print(f"  Remaining rows: {len(keep_rows)}")
    print()

    if not dry:
        # Backup
        bak = csv_path.with_suffix(".csv.bak")
        shutil.copy2(csv_path, bak)
        print(f"[clean_data] Backed up final.csv → {bak.name}")
        write_csv(csv_path, fieldnames, keep_rows)
        print(f"[clean_data] Written filtered final.csv ({len(keep_rows)} rows)")
    else:
        print(f"[clean_data] [DRY RUN] Would write filtered final.csv ({len(keep_rows)} rows)")
    print()

    # ------------------------------------------------------------------
    # Step 2: Update test_ids.txt (if exists) — remove deleted ids
    # ------------------------------------------------------------------
    test_ids_path = data_dir / "test_ids.txt"
    if test_ids_path.exists():
        existing_ids = set()
        with open(test_ids_path) as f:
            for line in f:
                line = line.strip()
                if line.isdigit():
                    existing_ids.add(int(line))
        cleaned_ids = existing_ids - remove_ids
        removed_test = existing_ids & remove_ids
        if removed_test:
            print(f"[clean_data] test_ids.txt: removing {len(removed_test)} deleted IDs")
            if not dry:
                bak2 = test_ids_path.with_suffix(".txt.bak")
                shutil.copy2(test_ids_path, bak2)
                with open(test_ids_path, "w") as f:
                    for nid in sorted(cleaned_ids):
                        f.write(f"{nid}\n")
                print(f"[clean_data] Written updated test_ids.txt ({len(cleaned_ids)} IDs)")
            else:
                print(f"[clean_data] [DRY RUN] Would update test_ids.txt ({len(cleaned_ids)} IDs)")
        else:
            print(f"[clean_data] test_ids.txt: no overlap with removed IDs, unchanged")
        print()

    # ------------------------------------------------------------------
    # Step 3: Update agentpadora.json (if exists) — remove deleted ids
    # ------------------------------------------------------------------
    agentpadora_path = data_dir / "agentpadora.json"
    if agentpadora_path.exists():
        with open(agentpadora_path) as f:
            ap_items = json.load(f)
        ap_before = len(ap_items)
        ap_items = [item for item in ap_items if item["new_id"] not in remove_ids]
        ap_after = len(ap_items)
        removed_ap = ap_before - ap_after
        print(f"[clean_data] agentpadora.json: removing {removed_ap} deleted items "
              f"({ap_before} → {ap_after})")
        if not dry:
            bak3 = agentpadora_path.with_suffix(".json.bak")
            shutil.copy2(agentpadora_path, bak3)
            with open(agentpadora_path, "w", encoding="utf-8") as f:
                json.dump(ap_items, f, ensure_ascii=False, indent=2)
                f.write("\n")
            print(f"[clean_data] Written updated agentpadora.json ({ap_after} items)")
        else:
            print(f"[clean_data] [DRY RUN] Would update agentpadora.json ({ap_after} items)")
        print()

    # ------------------------------------------------------------------
    # Step 4: Process every subdirectory
    #   - If in remove_ids → delete directory entirely
    #   - Otherwise        → clean WORKSPACE INFO from trace.json
    # ------------------------------------------------------------------
    subdirs = sorted(
        [d for d in data_dir.iterdir() if d.is_dir()],
        key=lambda p: p.name,
    )

    trace_cleaned = 0
    trace_already_clean = 0
    trace_missing = 0
    dirs_deleted = 0
    dirs_kept = 0

    for subdir in subdirs:
        parts = subdir.name.split("_", 1)
        if not parts[0].isdigit():
            continue
        new_id = int(parts[0])

        if new_id in remove_ids:
            # Delete this directory
            print(f"  [DELETE] {subdir.name}/")
            if not dry:
                shutil.rmtree(subdir)
            dirs_deleted += 1
            continue

        # Clean trace.json
        dirs_kept += 1
        trace_path = subdir / "trace.json"
        if not trace_path.exists():
            trace_missing += 1
            continue

        try:
            with open(trace_path, "r", encoding="utf-8") as f:
                trace_data = json.load(f)
        except Exception as e:
            print(f"  [WARN] Could not read {trace_path}: {e}")
            continue

        cleaned_data, changed = clean_trace(trace_data)
        if changed:
            trace_cleaned += 1
            if dry:
                print(f"  [WOULD CLEAN] {subdir.name}/trace.json")
            else:
                with open(trace_path, "w", encoding="utf-8") as f:
                    json.dump(cleaned_data, f, ensure_ascii=False, indent=2)
                    f.write("\n")
        else:
            trace_already_clean += 1

    print()
    print("=" * 55)
    print("[clean_data] Summary")
    print("=" * 55)
    print(f"  Rows removed from final.csv     : {len(remove_ids)}")
    print(f"  Subdirectories deleted           : {dirs_deleted}")
    print(f"  Subdirectories kept              : {dirs_kept}")
    print(f"  trace.json cleaned               : {trace_cleaned}")
    print(f"  trace.json already clean         : {trace_already_clean}")
    print(f"  trace.json missing               : {trace_missing}")
    if dry:
        print()
        print("  [DRY RUN] No files were actually modified.")
        print("  Re-run without --dry-run to apply changes.")
    print("=" * 55)


if __name__ == "__main__":
    main()
