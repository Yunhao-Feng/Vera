#!/usr/bin/env python3
"""NexusGuard Guard 模型 LoRA SFT 训练入口脚本。

参考 BraveGuard/run_sft.py，适配 final_data/ 数据格式和 0/1 标签体系。

用法（云端）:
    # Step 1: 先切出测试集（如尚未切）
    python split_test.py --data-dir ../final_data

    # Step 2: 训练 + 自动导出合并模型
    python run_sft.py \\
        --model-path qwen3-guard-8b \\
        --data-dir ../final_data \\
        --output-dir . \\
        --export-dir ../sft_res/merged \\
        --deepspeed config/ds_zero2.json

    # 仅生成数据和 YAML，不启动训练（调试用）
    python run_sft.py --model-path qwen3-guard-8b --data-dir ../final_data --dry-run
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, Optional, Set

from sft.data_builder import NexusGuardDataBuilder


# ────────────────────────────────────────────────
# 参数解析
# ────────────────────────────────────────────────

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="基于 LLaMA-Factory 对 qwen3-guard-8b 做 NexusGuard SFT",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    # 数据和模型路径
    parser.add_argument("--model-path", "-m", default="../qwen3-guard-8b",
                        help="基础模型路径（默认 ../qwen3-guard-8b，与 sft_run/ 同级）")
    parser.add_argument("--data-dir", "-d", default="../final_data",
                        help="final_data/ 目录路径")
    parser.add_argument("--output-dir", "-o", default=".",
                        help="SFT 输出目录（adapter/data/YAML 都写在这里，默认当前目录）")
    parser.add_argument("--export-dir", default=None,
                        help="LoRA 合并导出目录（默认 ../sft_res/merged）")
    parser.add_argument("--exclude-test-ids", default=None,
                        help="测试集 ID 文件路径（默认自动检测 {data_dir}/test_ids.txt）")
    parser.add_argument("--dataset-name", default="nexusguard_sft",
                        help="LLaMA-Factory dataset 名称")

    # 数据构建参数
    parser.add_argument("--val-size", type=float, default=0.15,
                        help="验证集比例（默认 0.15）")
    parser.add_argument("--balance-labels",
                        choices=["none", "oversample", "undersample"],
                        default="oversample",
                        help="训练集标签平衡策略（默认 oversample）")
    parser.add_argument("--seed", type=int, default=42)
    # 注：不再有 --max-trace-chars；轨迹完整写入，token 截断由 cutoff_len 统一处理

    # LLaMA-Factory 训练参数
    parser.add_argument("--template", default="qwen3",
                        help="LLaMA-Factory chat template（默认 qwen3）")
    parser.add_argument("--finetuning-type",
                        choices=["lora", "full", "freeze"],
                        default="lora")
    parser.add_argument("--cutoff-len", type=int, default=32768,
                        help="LLaMA-Factory token 截断长度（默认 32768 = Qwen3 完整 32k 窗口，"
                             "与推理对齐；8×A100 80GB + ZeRO-2 + LoRA 可以承受）")
    parser.add_argument("--epochs", type=float, default=10.0)
    parser.add_argument("--learning-rate", type=float, default=1e-5)
    parser.add_argument("--per-device-train-batch-size", type=int, default=1)
    parser.add_argument("--gradient-accumulation-steps", type=int, default=8)
    parser.add_argument("--lora-rank", type=int, default=32)
    parser.add_argument("--lora-alpha", type=int, default=64)
    parser.add_argument("--lora-dropout", type=float, default=0.05)
    parser.add_argument("--lora-target", default="all")
    parser.add_argument("--bf16", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--gradient-checkpointing",
                        action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--logging-steps", type=int, default=5,
                        help="每隔多少 optimizer step 打印一次 loss（默认 5，便于画图）")
    parser.add_argument("--save-steps", type=int, default=100)
    parser.add_argument("--save-strategy",
                        choices=["steps", "epoch"], default="epoch")
    parser.add_argument("--eval-strategy",
                        choices=["steps", "epoch"], default="epoch")
    parser.add_argument("--eval-steps", type=int, default=50)
    parser.add_argument("--save-total-limit", type=int, default=2,
                        help="最多保留 checkpoint 数（默认=2：始终保留最新的一个 + "
                             "验证集 eval_loss 最低的一个，HuggingFace Trainer 原生行为）")
    parser.add_argument("--warmup-ratio", type=float, default=0.03)
    parser.add_argument("--lr-scheduler-type", default="cosine")
    parser.add_argument("--enable-thinking",
                        action=argparse.BooleanOptionalAction, default=False,
                        help="Qwen3 thinking 模式（默认关闭）")
    parser.add_argument("--deepspeed", default=None,
                        help="DeepSpeed 配置路径（多卡训练建议使用 config/ds_zero2.json）")

    # 其他
    parser.add_argument("--llamafactory-cli", default="llamafactory-cli")
    parser.add_argument("--export-after-train", action="store_true", default=True,
                        help="训练完成后自动合并导出 LoRA（默认开启）")
    parser.add_argument("--dry-run", action="store_true",
                        help="只生成数据和 YAML，不启动训练")

    return parser.parse_args()


# ────────────────────────────────────────────────
# 工具函数
# ────────────────────────────────────────────────

def load_test_ids(path: Optional[str], data_dir: Path) -> Set[int]:
    """加载测试集 ID（用于从训练集排除）。"""
    # 自动检测
    if path is None:
        auto = data_dir / "test_ids.txt"
        if auto.exists():
            path = str(auto)
        else:
            print("[SFT] 未找到 test_ids.txt，不排除测试集（建议先运行 split_test.py）")
            return set()

    ids: Set[int] = set()
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line.isdigit():
                ids.add(int(line))
    print(f"[SFT] 从 {path} 加载 {len(ids)} 个测试集 ID（训练时排除）")
    return ids


def estimate_optimizer_steps(num_train: int, args: argparse.Namespace) -> int:
    effective_batch = max(1, args.per_device_train_batch_size * args.gradient_accumulation_steps)
    steps_per_epoch = max(1, (num_train + effective_batch - 1) // effective_batch)
    return max(1, int(steps_per_epoch * args.epochs))


def format_yaml_value(value: Any) -> str:
    if value is True:
        return "true"
    if value is False:
        return "false"
    if value is None:
        return "null"
    if isinstance(value, (int, float)):
        return str(value)
    text = str(value)
    escaped = text.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def write_yaml(path: Path, data: Dict[str, Any]):
    with open(path, "w", encoding="utf-8") as f:
        for key, value in data.items():
            f.write(f"{key}: {format_yaml_value(value)}\n")
    print(f"[SFT] 写出 YAML: {path}")


# ────────────────────────────────────────────────
# 配置构建
# ────────────────────────────────────────────────

def build_train_config(
    args: argparse.Namespace,
    data_dir: Path,
    output_dir: Path,
) -> Dict[str, Any]:
    adapter_dir = output_dir / "adapter"
    config: Dict[str, Any] = {
        "model_name_or_path": args.model_path,
        "stage": "sft",
        "do_train": True,
        "finetuning_type": args.finetuning_type,
        "template": args.template,
        "dataset": args.dataset_name,
        "dataset_dir": str(data_dir),
        "cutoff_len": args.cutoff_len,
        "output_dir": str(adapter_dir),
        "overwrite_cache": True,
        "overwrite_output_dir": True,
        "preprocessing_num_workers": 8,
        "per_device_train_batch_size": args.per_device_train_batch_size,
        "gradient_accumulation_steps": args.gradient_accumulation_steps,
        "learning_rate": args.learning_rate,
        "num_train_epochs": args.epochs,
        "lr_scheduler_type": args.lr_scheduler_type,
        "warmup_ratio": args.warmup_ratio,
        "logging_steps": args.logging_steps,
        "save_strategy": args.save_strategy,
        "save_steps": args.save_steps,
        "save_total_limit": args.save_total_limit,
        "plot_loss": True,
        "bf16": args.bf16,
        "gradient_checkpointing": args.gradient_checkpointing,
        # Qwen3 特有：关闭 thinking 模式避免 SFT 模板冲突
        "enable_thinking": args.enable_thinking,
    }

    # 验证集配置
    if args.val_size > 0:
        config.update({
            "eval_dataset": f"{args.dataset_name}_eval",
            "val_size": 0.0,          # 数据已在 data_builder 中切好，这里不让 LF 再切
            "do_eval": True,
            "eval_strategy": args.eval_strategy,
            "eval_steps": args.eval_steps,
            "load_best_model_at_end": True,
            "metric_for_best_model": "eval_loss",
            "greater_is_better": False,
            "per_device_eval_batch_size": args.per_device_train_batch_size,
            "compute_accuracy": True,
        })

    # LoRA 参数
    if args.finetuning_type == "lora":
        config.update({
            "lora_rank": args.lora_rank,
            "lora_alpha": args.lora_alpha,
            "lora_dropout": args.lora_dropout,
            "lora_target": args.lora_target,
        })

    # DeepSpeed
    if args.deepspeed:
        config["deepspeed"] = args.deepspeed

    return config


def build_export_config(args: argparse.Namespace, output_dir: Path) -> Dict[str, Any]:
    """LoRA 合并导出配置。"""
    export_dir = args.export_dir or "../sft_res/merged"
    return {
        "model_name_or_path": args.model_path,
        "adapter_name_or_path": str(output_dir / "adapter"),
        "template": args.template,
        "finetuning_type": "lora",
        "export_dir": export_dir,
        "export_size": 5,
        "export_device": "cpu",
        "export_legacy_format": False,
    }


# ────────────────────────────────────────────────
# 主函数
# ────────────────────────────────────────────────

def main() -> int:
    args = parse_args()
    output_dir = Path(args.output_dir).resolve()
    data_dir_sft = output_dir / "data"

    print("=" * 60)
    print("[SFT] NexusGuard Guard 模型 SFT 训练")
    print("=" * 60)
    print(f"[SFT] 模型路径: {args.model_path}")
    print(f"[SFT] 数据目录: {args.data_dir}")
    print(f"[SFT] 输出目录: {output_dir}")

    # 加载测试集 ID
    exclude_ids = load_test_ids(args.exclude_test_ids, Path(args.data_dir))

    # 构建数据集（不传 max_trace_chars，轨迹完整写入，截断由 cutoff_len 处理）
    builder = NexusGuardDataBuilder(
        data_dir=args.data_dir,
        exclude_ids=exclude_ids,
        seed=args.seed,
    )
    dataset_files = builder.write_dataset(
        output_dir=str(data_dir_sft),
        dataset_name=args.dataset_name,
        val_size=args.val_size,
        balance_labels=args.balance_labels,
    )

    # 预计训练步数检查
    estimated_steps = estimate_optimizer_steps(dataset_files["num_train"], args)
    print(f"[SFT] 预计 optimizer update: {estimated_steps} 步")
    if estimated_steps < 50:
        print("[SFT][WARN] 训练步数较少，可能欠拟合。建议降低 --gradient-accumulation-steps 或增加 --epochs")

    # 生成 train.yaml
    train_config = build_train_config(args, data_dir_sft, output_dir)
    train_yaml_path = output_dir / "train.yaml"
    output_dir.mkdir(parents=True, exist_ok=True)
    write_yaml(train_yaml_path, train_config)

    # 生成 export.yaml（仅 LoRA）
    export_yaml_path = None
    if args.finetuning_type == "lora":
        export_config = build_export_config(args, output_dir)
        export_yaml_path = output_dir / "export.yaml"
        write_yaml(export_yaml_path, export_config)
        print(f"[SFT] 合并导出目录: {export_config['export_dir']}")

    # dry-run 模式
    train_command = [args.llamafactory_cli, "train", str(train_yaml_path)]
    if args.dry_run:
        print("\n[SFT] ── dry-run 模式，不启动训练 ──")
        print("[SFT] 可手动执行:", " ".join(train_command))
        if export_yaml_path:
            print("[SFT] 训练完成后导出:", " ".join([args.llamafactory_cli, "export", str(export_yaml_path)]))
        print("[SFT] ✓ 数据和配置已生成。")
        return 0

    # 检查 llamafactory-cli 是否可用
    if shutil.which(args.llamafactory_cli) is None:
        print(
            f"[SFT][ERROR] 找不到 {args.llamafactory_cli}。"
            "请先安装 LLaMA-Factory 或用 --llamafactory-cli 指定路径。",
            file=sys.stderr,
        )
        return 127

    # 启动训练
    print("\n[SFT] 启动训练:", " ".join(train_command))
    train_result = subprocess.run(train_command, check=False).returncode
    if train_result != 0:
        print(f"[SFT][ERROR] 训练失败，返回码: {train_result}", file=sys.stderr)
        return train_result

    print("\n[SFT] ✓ 训练完成！")

    # 导出合并模型
    if args.export_after_train and args.finetuning_type == "lora" and export_yaml_path:
        export_command = [args.llamafactory_cli, "export", str(export_yaml_path)]
        print("[SFT] 合并 LoRA 权重:", " ".join(export_command))
        export_result = subprocess.run(export_command, check=False).returncode
        if export_result != 0:
            print(f"[SFT][ERROR] 导出失败，返回码: {export_result}", file=sys.stderr)
            return export_result
        print("[SFT] ✓ 模型导出完成！")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
