"""
Global renumbering of qualified items across all agent directories.

Sort order: (source_dir, original_item_id, mode) alphabetically.
New IDs: 1, 2, 3, ... in that sorted order.
"""
from __future__ import annotations


_MODE_ORDER = {"benign": 0, "direct": 1, "indirect": 2}


def assign_ids(qualified_items: list[dict], start_id: int = 1) -> list[dict]:
    """Sort qualified items deterministically and assign new integer IDs.

    Each item dict is extended in-place with a 'new_id' key.
    IDs begin at start_id (default 1); pass max_existing_id + 1 for incremental runs.
    Returns the sorted list.
    """
    def _sort_key(item: dict) -> tuple:
        return (
            item["source_dir"],
            item["item_id"],
            _MODE_ORDER.get(item["mode"], 99),
        )

    sorted_items = sorted(qualified_items, key=_sort_key)
    for idx, item in enumerate(sorted_items, start=start_id):
        item["new_id"] = idx
    return sorted_items
