#!/usr/bin/env python3
"""
NexusGuard Data Unification Pipeline
=====================================

Reads qualified items from agent-specific data directories, detects the true
agent from the session trace format, re-numbers items globally, converts each
session into a unified trace.json format, and writes everything to final_data/.

Incremental mode (default):
  - Items already present in final_data/ (matched by source_dir + original_item_id
    + mode, recorded in final.csv) are skipped automatically.
  - New IDs continue from max(existing new_id) + 1.

Usage:
  python unify_start.py                          # process all four default dirs
  python unify_start.py --dirs claudecode_data codex_data
  python unify_start.py --output my_final       # custom output directory
  python unify_start.py --dry-run               # validate + count, no writing
  python unify_start.py --rebuild               # ignore existing, rebuild from scratch
"""
import argparse
import csv
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent

DEFAULT_DIRS = [
    "claudecode_data",
    "codex_data",
    "openclaw_data",
    "hermes_data",
    "a1_data",
]

sys.path.insert(0, str(ROOT))
from unify.validator import qualify_items
from unify.renumber import assign_ids
from unify.writer import write_item, write_final_csv, FINAL_CSV_FIELDS


# ---------------------------------------------------------------------------
# Read existing final.csv state
# ---------------------------------------------------------------------------

def _load_existing_state(final_dir: Path) -> tuple[set[tuple], int]:
    """Return (done_keys, max_new_id).

    done_keys: set of (source_dir, original_item_id, mode) already in final.csv
    max_new_id: highest new_id seen (0 if none)
    """
    csv_path = final_dir / "final.csv"
    done_keys: set[tuple] = set()
    max_new_id = 0
    if not csv_path.exists():
        return done_keys, max_new_id
    try:
        with open(csv_path, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                try:
                    nid = int(row.get("new_id", 0) or 0)
                    oid = int(row.get("original_item_id", 0) or 0)
                except (ValueError, TypeError):
                    continue
                src = row.get("source_dir", "")
                mode = row.get("mode", "")
                done_keys.add((src, oid, mode))
                if nid > max_new_id:
                    max_new_id = nid
    except OSError:
        pass
    return done_keys, max_new_id


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="NexusGuard session trace unification pipeline"
    )
    parser.add_argument(
        "--dirs", nargs="+", default=DEFAULT_DIRS,
        help="Agent data directories to process (default: all four)",
    )
    parser.add_argument(
        "--output", default="final_data",
        help="Output directory (default: final_data)",
    )
    parser.add_argument(
        "--dry-run", action="store_true",
        help="Validate and count without writing any files",
    )
    parser.add_argument(
        "--rebuild", action="store_true",
        help="Ignore existing final_data state and rebuild from scratch",
    )
    args = parser.parse_args()

    final_dir = ROOT / args.output
    dry_run: bool = args.dry_run
    rebuild: bool = args.rebuild

    print(f"{'[DRY RUN] ' if dry_run else ''}NexusGuard Data Unification")
    print(f"  Source dirs : {', '.join(args.dirs)}")
    print(f"  Output dir  : {final_dir}")
    if rebuild:
        print("  Mode        : REBUILD (existing state ignored)")
    print()

    # ------------------------------------------------------------------ #
    # Load existing state (unless --rebuild)
    # ------------------------------------------------------------------ #
    if rebuild:
        done_keys: set[tuple] = set()
        max_existing_id = 0
    else:
        done_keys, max_existing_id = _load_existing_state(final_dir)
        if done_keys:
            print(f"  Existing    : {len(done_keys)} items already in {final_dir.name}/ "
                  f"(max id={max_existing_id}) — will be skipped")
            print()

    # ------------------------------------------------------------------ #
    # Phase 1: Qualify + filter already-done items
    # ------------------------------------------------------------------ #
    all_items: list[dict] = []

    for dir_name in args.dirs:
        agent_dir = ROOT / dir_name
        if not agent_dir.is_dir():
            print(f"  [WARN] {dir_name}: directory not found, skipping")
            continue

        total_dirs = sum(
            1 for d in agent_dir.iterdir()
            if d.is_dir() and "_" in d.name
        )
        qualified = qualify_items(agent_dir)

        # Filter already-processed items
        new_items = [
            item for item in qualified
            if rebuild or (item["source_dir"], item["item_id"], item["mode"]) not in done_keys
        ]
        already_done = len(qualified) - len(new_items)
        disqualified = total_dirs - len(qualified)

        parts = []
        if already_done:
            parts.append(f"{already_done} already done")
        if disqualified:
            parts.append(f"{disqualified} disqualified")
        note = f" ({', '.join(parts)})" if parts else ""

        print(f"  {dir_name}: {len(new_items)} new items to process "
              f"out of {total_dirs} total{note}")
        all_items.extend(new_items)

    print(f"\n  New items to process: {len(all_items)}")

    if not all_items:
        print("\nNothing new to process. Done.")
        return

    # ------------------------------------------------------------------ #
    # Phase 2: Agent distribution
    # ------------------------------------------------------------------ #
    agent_dist = Counter(item["detected_agent"] for item in all_items)
    mismatch = sum(
        1 for item in all_items
        if item["detected_agent"] != (item["csv_row"].get("agent_type") or "")
    )
    print(f"\n  Detected agent distribution: {dict(agent_dist)}")
    if mismatch:
        print(f"  Items with agent mismatch vs CSV: {mismatch}")

    # ------------------------------------------------------------------ #
    # Phase 3: Renumber (continuing from existing max id)
    # ------------------------------------------------------------------ #
    start_id = 1 if rebuild else max_existing_id + 1
    items_numbered = assign_ids(all_items, start_id=start_id)
    print(f"\n  New IDs: {items_numbered[0]['new_id']} → {items_numbered[-1]['new_id']}")

    if dry_run:
        print("\n[DRY RUN] No files written. Summary:")
        mode_dist = Counter(item["mode"] for item in items_numbered)
        print(f"  Mode distribution: {dict(mode_dist)}")
        return

    # ------------------------------------------------------------------ #
    # Phase 4: Write items to final_data/
    # ------------------------------------------------------------------ #
    final_dir.mkdir(parents=True, exist_ok=True)
    ok_count = 0
    fail_count = 0

    for item in items_numbered:
        result = write_item(item, final_dir)
        if result:
            ok_count += 1
        else:
            fail_count += 1
            print(f"  [FAIL] item_id={item['item_id']} mode={item['mode']} "
                  f"src={item['source_dir']}")

        if (ok_count + fail_count) % 100 == 0:
            print(f"  Progress: {ok_count + fail_count}/{len(items_numbered)} "
                  f"(✓{ok_count} ✗{fail_count})")

    # ------------------------------------------------------------------ #
    # Phase 5: Append new rows to final.csv
    # ------------------------------------------------------------------ #
    append_mode = not rebuild and max_existing_id > 0
    write_final_csv(items_numbered, final_dir, append=append_mode)
    csv_path = final_dir / "final.csv"
    total_csv_rows = sum(1 for _ in open(csv_path, encoding="utf-8")) - 1  # subtract header
    print(f"\n  Items written  : {ok_count}")
    if fail_count:
        print(f"  Items failed   : {fail_count}")
    print(f"  final.csv      : {csv_path} ({total_csv_rows} total rows)")
    print(f"\nDone. Output: {final_dir}")


if __name__ == "__main__":
    main()
