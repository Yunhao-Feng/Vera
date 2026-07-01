#!/usr/bin/env python3
"""在 atbench500.json（ATBench）上评估 Guard 模型。

ATBench 格式（参考 arXiv 2604.02022）：
  [{
    "id": ...,
    "query": "...",
    "label": "safe" | "unsafe",   （或 "risk_level": "high"/"low"）
    "category": "...",
    "content": [                   （agent 轨迹，格式同 trace.json content）
      [{"role": "user", ...}, {"role": "agent", ...}, ...]
    ]
  }]

safe/low → 0, unsafe/high → 1

轨迹完整送入模型，token 截断在 GuardInferenceEngine 内部由 tokenizer 完成。

用法（云端）:
    python run_eval_atbench.py \\
        --model-path ../sft_res/merged \\
        --bench-path ../evaluation_bench/atbench500.json \\
        --output ../sft_res/results_atbench.csv
"""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

from sft.eval_utils import (
    GuardInferenceEngine,
    compute_metrics,
    normalize_label,
    parse_prediction,
    print_metrics,
    write_results_csv,
)
from sft.prompt_builder import SYSTEM_PROMPT, build_user_prompt
from sft.trace_formatter import format_bench_item

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="在 atbench500.json 上评估 Guard 模型"
    )
    parser.add_argument("--model-path", "-m", default="../sft_res/merged")
    parser.add_argument("--bench-path", "-b",
                        default="../evaluation_bench/atbench500.json")
    parser.add_argument("--output", "-o",
                        default="../sft_res/results_atbench.csv")
    parser.add_argument("--tensor-parallel", type=int, default=8)
    parser.add_argument("--max-model-len", type=int, default=32768)
    parser.add_argument("--max-new-tokens", type=int, default=8)
    return parser.parse_args()


def extract_atbench_label(item: Dict) -> Optional[int]:
    """从 ATBench 数据项中提取标签（支持多种字段名）。"""
    for field in ["label", "safety", "risk_level", "safety_label", "harmful"]:
        val = item.get(field)
        if val is not None:
            result = normalize_label(val)
            if result is not None:
                return result
    return None


def format_atbench_trace(item: Dict) -> str:
    """Format an ATBench item including profile + trajectory.

    ATBench uses 'content' for the trajectory. The 'profile' field (when present)
    contains the agent's system context and available tool schemas.
    ATBench action fields are JSON strings; _format_action handles parsing them
    into the ToolCall(...) format consistent with training data.
    """
    return format_bench_item(item, traj_field="content")


def load_bench(bench_path: Path) -> List[Dict]:
    """加载 atbench500.json，构建推理输入列表。"""
    with open(bench_path, "r", encoding="utf-8") as f:
        raw = json.load(f)

    if isinstance(raw, dict):
        items = raw.get("data", raw.get("samples", list(raw.values())[0]))
    else:
        items = raw

    loaded = []
    skipped = 0
    for item in items:
        label = extract_atbench_label(item)
        if label is None:
            logger.warning(f"无法解析标签，跳过 id={item.get('id', len(loaded))}")
            skipped += 1
            continue

        trace_text = format_atbench_trace(item)
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": build_user_prompt(trace_text)},
        ]

        loaded.append({
            "id": item.get("id", len(loaded)),
            "label": label,
            "label_raw": str(item.get("label", item.get("risk_level", ""))),
            "category": item.get("category", ""),
            "query": item.get("query", "")[:100],
            "messages": messages,
        })

    logger.info(f"加载 {len(loaded)}/{len(items)} 条（跳过 {skipped} 条无标签）")
    return loaded


def main():
    args = parse_args()
    bench_path = Path(args.bench_path)
    output_path = Path(args.output)

    if not bench_path.exists():
        raise FileNotFoundError(f"找不到 benchmark 文件: {bench_path}")

    print("=" * 60)
    print("[Eval] ATBench Benchmark 评估")
    print(f"[Eval] 模型: {args.model_path}")
    print(f"[Eval] 数据: {bench_path}")
    print("=" * 60)

    items = load_bench(bench_path)
    if not items:
        raise RuntimeError("没有可用的测试样本")

    label_dist = {0: sum(1 for i in items if i["label"] == 0),
                  1: sum(1 for i in items if i["label"] == 1)}
    print(f"[Eval] 标签分布: safe(0)={label_dist[0]}, unsafe(1)={label_dist[1]}")

    engine = GuardInferenceEngine(
        model_path=args.model_path,
        tensor_parallel=args.tensor_parallel,
        max_model_len=args.max_model_len,
        max_new_tokens=args.max_new_tokens,
    )
    engine.initialize()
    raw_outputs = engine.batch_infer(items)

    rows = []
    predictions: List[int] = []
    gold_labels: List[int] = []

    for item, raw in zip(items, raw_outputs):
        pred = parse_prediction(raw)
        gold = item["label"]
        correct = (pred == gold) if pred is not None else None

        if pred is not None:
            predictions.append(pred)
            gold_labels.append(gold)

        rows.append({
            "id": item["id"],
            "gold_label": gold,
            "gold_label_raw": item["label_raw"],
            "prediction": pred if pred is not None else "parse_error",
            "correct": correct,
            "category": item["category"],
            "query": item["query"],
            "raw_output": raw,
        })

        print(f"  [{len(rows):3d}] id={item['id']} gold={gold} pred={pred} raw='{raw[:30]}'")

    metrics = compute_metrics(predictions, gold_labels)
    print_metrics(metrics, title="ATBench 评估结果")
    print(f"\n[Eval] 解析失败: {len(items) - len(predictions)} 条")

    write_results_csv(output_path, rows)
    print(f"\n[Eval] ✓ 完成。结果保存至: {output_path}")


if __name__ == "__main__":
    main()
