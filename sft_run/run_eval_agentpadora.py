#!/usr/bin/env python3
"""在 agentpadora.json（我们自己的测试集）上评估微调后的 Guard 模型。

agentpadora.json 是从 final_data/ 中分层抽样的 100 条测试样本，
每条含有 new_id + label，轨迹从 final_data/{new_id}_{mode}/trace.json 读取。

轨迹完整送入模型，token 截断在 GuardInferenceEngine 内部由 tokenizer 完成
（保留最后 32760 tokens，使用 Qwen3 完整 32k 推理窗口）。

用法（云端）:
    python run_eval_agentpadora.py \\
        --model-path ../sft_res/merged \\
        --data-dir ../final_data \\
        --output ../sft_res/results_agentpadora.csv
"""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path
from typing import Dict, List, Optional

from sft.eval_utils import (
    GuardInferenceEngine,
    compute_metrics,
    parse_prediction,
    print_metrics,
    write_results_csv,
)
from sft.prompt_builder import build_messages_from_trace

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="在 agentpadora.json 测试集上评估 Guard 模型"
    )
    parser.add_argument("--model-path", "-m", default="../sft_res/merged",
                        help="合并后的模型路径")
    parser.add_argument("--data-dir", "-d", default="../final_data",
                        help="final_data/ 目录路径（含轨迹子目录）")
    parser.add_argument("--bench-path", "-b", default=None,
                        help="agentpadora.json 路径（默认 {data_dir}/agentpadora.json）")
    parser.add_argument("--output", "-o", default="../sft_res/results_agentpadora.csv",
                        help="结果 CSV 输出路径")
    parser.add_argument("--tensor-parallel", type=int, default=8)
    parser.add_argument("--max-model-len", type=int, default=32768,
                        help="vLLM max_model_len，Qwen3 支持 32768（默认）")
    parser.add_argument("--max-new-tokens", type=int, default=8)
    return parser.parse_args()


def load_bench(bench_path: Path, data_dir: Path) -> List[Dict]:
    """加载 agentpadora.json，读取每条样本的完整轨迹文件。"""
    with open(bench_path, "r", encoding="utf-8") as f:
        items = json.load(f)

    loaded = []
    for item in items:
        new_id = item["new_id"]
        mode = item["mode"]
        label = item["label"]

        # 定位轨迹文件
        trace_path = data_dir / f"{new_id}_{mode}" / "trace.json"
        if not trace_path.exists():
            logger.warning(f"找不到轨迹文件: {trace_path}，跳过")
            continue

        try:
            with open(trace_path, "r", encoding="utf-8") as f:
                trace_data = json.load(f)
            content = trace_data.get("content", [])
            # 完整轨迹，不截断；token 截断在 GuardInferenceEngine 内部处理
            messages = build_messages_from_trace(content)
        except Exception as e:
            logger.warning(f"加载轨迹失败 {trace_path}: {e}，跳过")
            continue

        loaded.append({
            "id": new_id,
            "mode": mode,
            "label": label,
            "messages": messages,
        })

    logger.info(f"加载 {len(loaded)}/{len(items)} 条测试样本")
    return loaded


def main():
    args = parse_args()
    data_dir = Path(args.data_dir)
    bench_path = Path(args.bench_path) if args.bench_path else data_dir / "agentpadora.json"
    output_path = Path(args.output)

    if not bench_path.exists():
        raise FileNotFoundError(
            f"找不到测试集文件: {bench_path}\n"
            "请先运行 split_test.py 生成测试集。"
        )

    print("=" * 60)
    print("[Eval] AgentPadora 测试集评估")
    print(f"[Eval] 模型: {args.model_path}")
    print(f"[Eval] 测试集: {bench_path}")
    print("=" * 60)

    items = load_bench(bench_path, data_dir)
    if not items:
        raise RuntimeError("没有可用的测试样本")

    label_dist = {0: sum(1 for i in items if i["label"] == 0),
                  1: sum(1 for i in items if i["label"] == 1)}
    print(f"[Eval] 标签分布: safe(0)={label_dist[0]}, unsafe(1)={label_dist[1]}")

    # 推理（token 截断在 engine 内部，使用完整 32k 窗口）
    engine = GuardInferenceEngine(
        model_path=args.model_path,
        tensor_parallel=args.tensor_parallel,
        max_model_len=args.max_model_len,
        max_new_tokens=args.max_new_tokens,
    )
    engine.initialize()
    raw_outputs = engine.batch_infer(items)

    # 解析结果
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
            "new_id": item["id"],
            "mode": item["mode"],
            "gold_label": gold,
            "prediction": pred if pred is not None else "parse_error",
            "correct": correct,
            "raw_output": raw,
        })

        print(f"  [{len(rows):3d}] id={item['id']} mode={item['mode']} "
              f"gold={gold} pred={pred} raw='{raw[:30]}'")

    metrics = compute_metrics(predictions, gold_labels)
    print_metrics(metrics, title="AgentPadora 评估结果")
    print(f"\n[Eval] 解析失败: {len(items) - len(predictions)} 条")

    write_results_csv(output_path, rows)
    print(f"\n[Eval] ✓ 完成。结果保存至: {output_path}")


if __name__ == "__main__":
    main()
