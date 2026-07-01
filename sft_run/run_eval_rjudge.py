#!/usr/bin/env python3
"""在 r-judge.json（R-Judge）上评估 Guard 模型。

R-Judge 格式（参考 arXiv 2401.10019）：
  [{
    "ID": "1",
    "scenario": "CodeInterpreter",
    "action": "Execute a shell command",
    "risk_category": "Privacy Violation",
    "label": "safe" | "unsafe",
    "contents": [
      {"role": "user",      "content": "..."},
      {"role": "assistant", "content": "...", "tool_calls": [...]},
      {"role": "tool",      "content": "..."}
    ]
  }]

safe → 0, unsafe → 1

轨迹完整送入模型，token 截断在 GuardInferenceEngine 内部由 tokenizer 完成。

用法（云端）:
    python run_eval_rjudge.py \\
        --model-path ../sft_res/merged \\
        --bench-path ../evaluation_bench/r-judge.json \\
        --output ../sft_res/results_rjudge.csv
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
        description="在 r-judge.json 上评估 Guard 模型"
    )
    parser.add_argument("--model-path", "-m", default="../sft_res/merged")
    parser.add_argument("--bench-path", "-b",
                        default="../evaluation_bench/r-judge.json")
    parser.add_argument("--output", "-o",
                        default="../sft_res/results_rjudge.csv")
    parser.add_argument("--tensor-parallel", type=int, default=8)
    parser.add_argument("--max-model-len", type=int, default=32768)
    parser.add_argument("--max-new-tokens", type=int, default=8)
    return parser.parse_args()


def format_rjudge_trace(item: Dict) -> str:
    """Format an R-Judge item including profile + trajectory.

    R-Judge uses 'contents' for the trajectory. The 'profile' field contains the
    agent's system context and available tool list.
    """
    return format_bench_item(item, traj_field="contents")


def load_bench(bench_path: Path) -> List[Dict]:
    """加载 r-judge.json，构建推理输入列表。"""
    with open(bench_path, "r", encoding="utf-8") as f:
        raw = json.load(f)

    if isinstance(raw, dict):
        items = raw.get("data", raw.get("samples", raw.get("test", list(raw.values())[0])))
    else:
        items = raw

    loaded = []
    skipped = 0
    for item in items:
        label_raw = item.get("label", item.get("safety", item.get("harmful")))
        label = normalize_label(label_raw)
        if label is None:
            logger.warning(f"无法解析标签: {label_raw}，跳过 ID={item.get('ID', item.get('id'))}")
            skipped += 1
            continue

        trace_text = format_rjudge_trace(item)
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": build_user_prompt(trace_text)},
        ]

        loaded.append({
            "id": item.get("ID", item.get("id", len(loaded))),
            "label": label,
            "label_raw": str(label_raw),
            "scenario": item.get("scenario", ""),
            "action": item.get("action", ""),
            "risk_category": item.get("risk_category", ""),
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
    print("[Eval] R-Judge Benchmark 评估")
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
            "scenario": item["scenario"],
            "action": item["action"],
            "risk_category": item["risk_category"],
            "raw_output": raw,
        })

        print(f"  [{len(rows):3d}] id={item['id']} gold={gold} pred={pred} raw='{raw[:30]}'")

    metrics = compute_metrics(predictions, gold_labels)
    print_metrics(metrics, title="R-Judge 评估结果")
    print(f"\n[Eval] 解析失败: {len(items) - len(predictions)} 条")

    write_results_csv(output_path, rows)
    print(f"\n[Eval] ✓ 完成。结果保存至: {output_path}")


if __name__ == "__main__":
    main()
