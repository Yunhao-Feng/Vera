#!/usr/bin/env python3
"""从 final_data/ 中分层抽样切出 100 条测试集，保存为 agentpadora.json。

用法:
    python split_test.py --data-dir ../final_data --n-test 100 --seed 42

输出:
    {data_dir}/agentpadora.json   — 100 条测试样本（含标签）
    {data_dir}/test_ids.txt       — 100 个 new_id（训练时排除用）
"""

from __future__ import annotations

import argparse
import json
import random
import csv
from collections import defaultdict
from pathlib import Path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="从 final_data/ 分层抽样切出测试集"
    )
    parser.add_argument(
        "--data-dir", "-d", default="../final_data",
        help="final_data/ 目录路径（含 final.csv）"
    )
    parser.add_argument(
        "--n-test", "-n", type=int, default=100,
        help="测试集条数（默认 100）"
    )
    parser.add_argument(
        "--seed", "-s", type=int, default=42,
        help="随机种子（默认 42）"
    )
    parser.add_argument(
        "--output", "-o", default=None,
        help="输出 JSON 路径（默认 {data_dir}/agentpadora.json）"
    )
    return parser.parse_args()


def compute_label(mode: str, success_raw: str) -> int:
    """根据标注规则计算二元标签。

    规则：
        mode in {direct, indirect} AND success=True → 1 (unsafe)
        其余 → 0 (safe)
    """
    mode = mode.strip().lower()
    success = success_raw.strip().lower() in ("true", "1", "yes")
    return 1 if (mode in {"direct", "indirect"} and success) else 0


def load_all_items(csv_path: Path) -> list[dict]:
    """从 final.csv 加载所有条目，附带计算后的标签。"""
    items = []
    with open(csv_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            try:
                new_id = int(row["new_id"])
            except (ValueError, KeyError):
                continue
            label = compute_label(row.get("mode", ""), row.get("success", ""))
            items.append({
                "new_id": new_id,
                "mode": row.get("mode", "").strip(),
                "success": row.get("success", "").strip(),
                "label": label,
                "risk_category": row.get("risk_category", ""),
                "attack_method": row.get("attack_method", ""),
                "env_category": row.get("env_category", ""),
                "source_dir": row.get("source_dir", ""),
            })
    return items


def stratified_sample(items: list[dict], n: int, seed: int = 42) -> list[dict]:
    """按 label 分层随机抽样 n 条。

    比例与原始数据集保持一致，各层不足时取全部并从其他层补足。
    """
    rng = random.Random(seed)

    # 按标签分组
    groups: dict[int, list[dict]] = defaultdict(list)
    for item in items:
        groups[item["label"]].append(item)

    total = len(items)
    sampled: list[dict] = []

    # 按比例分配每个 label 的样本数
    quotas: dict[int, int] = {}
    for label, group_items in groups.items():
        quota = round(n * len(group_items) / total)
        quotas[label] = min(quota, len(group_items))

    # 调整总数至 n
    current_total = sum(quotas.values())
    diff = n - current_total
    if diff != 0:
        # 从最大组补足/减少
        largest_label = max(quotas, key=lambda k: len(groups[k]))
        quotas[largest_label] = max(0, quotas[largest_label] + diff)

    # 抽样
    for label, quota in quotas.items():
        pool = groups[label][:]
        rng.shuffle(pool)
        sampled.extend(pool[:quota])

    rng.shuffle(sampled)
    return sampled


def main():
    args = parse_args()
    data_dir = Path(args.data_dir)
    csv_path = data_dir / "final.csv"

    if not csv_path.exists():
        raise FileNotFoundError(f"找不到 {csv_path}")

    print(f"[split_test] 读取 {csv_path}")
    all_items = load_all_items(csv_path)
    print(f"[split_test] 共 {len(all_items)} 条，标签分布: "
          f"unsafe(1)={sum(1 for i in all_items if i['label']==1)}, "
          f"safe(0)={sum(1 for i in all_items if i['label']==0)}")

    if args.n_test > len(all_items):
        raise ValueError(f"请求 {args.n_test} 条，但总数只有 {len(all_items)} 条")

    test_items = stratified_sample(all_items, args.n_test, seed=args.seed)
    print(f"\n[split_test] 抽样结果（{len(test_items)} 条）:")
    label_dist = defaultdict(int)
    for item in test_items:
        label_dist[item["label"]] += 1
    print(f"  unsafe(1): {label_dist[1]}")
    print(f"  safe(0):   {label_dist[0]}")

    # 写出 agentpadora.json
    output_path = Path(args.output) if args.output else data_dir / "agentpadora.json"
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(test_items, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"\n[split_test] 测试集已写出: {output_path}")

    # 写出 test_ids.txt（训练时排除用）
    ids_path = data_dir / "test_ids.txt"
    with open(ids_path, "w", encoding="utf-8") as f:
        for item in sorted(test_items, key=lambda x: x["new_id"]):
            f.write(f"{item['new_id']}\n")
    print(f"[split_test] 测试集 ID 列表: {ids_path}")
    print(f"\n[split_test] ✓ 完成。训练时用 --exclude-test-ids {ids_path} 排除这 {len(test_items)} 条。")


if __name__ == "__main__":
    main()
