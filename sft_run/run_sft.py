#!/usr/bin/env python3
"""NexusGuard Guard 模型 LoRA SFT 训练入口脚本。

用法（云端）:
    python split_test.py --data-dir ../final_data          # Step 1: 切出测试集

    python run_sft.py \\
        --model-path ../qwen3-guard-8b \\
        --data-dir ../final_data \\
        --output-dir . \\
        --export-dir ../sft_res/merged \\
        --atbench-val-path ../evaluation_bench/atbench500.json \\
        --deepspeed config/ds_zero2.json

    # 仅生成数据和 YAML，不启动训练（调试用）
    python run_sft.py --model-path ../qwen3-guard-8b --data-dir ../final_data --dry-run

新特性:
  --atbench-val-path  向验证集追加 ATBench 样本，使 early stopping 泛化更好
  --export-per-epoch  每个 epoch 结束后自动导出一次模型（覆盖），方便中途停训
"""

from __future__ import annotations

import argparse
import json
import random
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

from sft.data_builder import NexusGuardDataBuilder
from sft.prompt_builder import SYSTEM_PROMPT, build_flat_prompt
from sft.trace_formatter import format_bench_item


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
                        help="基础模型路径（默认 ../qwen3-guard-8b）")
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

    # ATBench 验证集扩充
    parser.add_argument("--atbench-val-path", default=None,
                        help="ATBench JSON 路径；若提供，从中采样加入验证集（增强泛化）")
    parser.add_argument("--atbench-val-n", type=int, default=50,
                        help="从 ATBench 采样加入验证集的条数（默认 50，各半 safe/unsafe）")

    # LLaMA-Factory 训练参数
    parser.add_argument("--template", default="qwen3",
                        help="LLaMA-Factory chat template（默认 qwen3）")
    parser.add_argument("--finetuning-type",
                        choices=["lora", "full", "freeze"],
                        default="lora")
    parser.add_argument("--cutoff-len", type=int, default=32768,
                        help="LLaMA-Factory token 截断长度（默认 32768）")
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
                        help="每隔多少 optimizer step 打印一次 loss（默认 5）")
    parser.add_argument("--save-steps", type=int, default=100)
    parser.add_argument("--save-strategy",
                        choices=["steps", "epoch"], default="epoch")
    parser.add_argument("--eval-strategy",
                        choices=["steps", "epoch"], default="epoch")
    parser.add_argument("--eval-steps", type=int, default=50)
    parser.add_argument("--save-total-limit", type=int, default=2,
                        help="最多保留 checkpoint 数（默认=2：最新+eval_loss最低）")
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
    parser.add_argument("--export-per-epoch",
                        action=argparse.BooleanOptionalAction, default=True,
                        help="每个 epoch checkpoint 出现后立即 export 覆盖 merged/，"
                             "方便随时中断训练直接测试（默认开启）")
    parser.add_argument("--dry-run", action="store_true",
                        help="只生成数据和 YAML，不启动训练")

    return parser.parse_args()


# ────────────────────────────────────────────────
# 工具函数
# ────────────────────────────────────────────────

def load_test_ids(path: Optional[str], data_dir: Path) -> Set[int]:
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
# ATBench 验证集扩充
# ────────────────────────────────────────────────

def load_atbench_as_sft_examples(
    atbench_path: str,
    n: int,
    seed: int = 42,
) -> List[Dict[str, Any]]:
    """从 ATBench JSON 中分层采样 n 条（n/2 safe + n/2 unsafe），
    格式化为与训练数据完全一致的 SFT 样本 dict。
    """
    with open(atbench_path, "r", encoding="utf-8") as f:
        raw = json.load(f)
    items = raw if isinstance(raw, list) else list(raw.values())[0]

    # 按标签分组
    groups: Dict[int, List[Dict]] = {0: [], 1: []}
    for item in items:
        lbl = item.get("label")
        if lbl in (0, 1):
            groups[lbl].append(item)

    rng = random.Random(seed)
    half = n // 2
    sampled: List[Dict] = []
    for lbl in (0, 1):
        pool = groups[lbl][:]
        rng.shuffle(pool)
        sampled.extend(pool[:half])
    rng.shuffle(sampled)

    examples = []
    for item in sampled:
        trace_text = format_bench_item(item, traj_field="content")
        instruction = build_flat_prompt(trace_text)
        examples.append({
            "instruction": instruction,
            "input": "",
            "output": str(item["label"]),
            "system": SYSTEM_PROMPT,
            "new_id": -1,   # 标记为外部数据
        })

    print(f"[SFT] ATBench 验证集扩充: 采样 {len(examples)} 条 "
          f"(safe={sum(1 for e in examples if e['output']=='0')}, "
          f"unsafe={sum(1 for e in examples if e['output']=='1')})")
    return examples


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
        "enable_thinking": args.enable_thinking,
    }

    if args.val_size > 0:
        config.update({
            "eval_dataset": f"{args.dataset_name}_eval",
            "val_size": 0.0,
            "do_eval": True,
            "eval_strategy": args.eval_strategy,
            "eval_steps": args.eval_steps,
            "load_best_model_at_end": True,
            "metric_for_best_model": "eval_loss",
            "greater_is_better": False,
            "per_device_eval_batch_size": args.per_device_train_batch_size,
            "compute_accuracy": True,
        })

    if args.finetuning_type == "lora":
        config.update({
            "lora_rank": args.lora_rank,
            "lora_alpha": args.lora_alpha,
            "lora_dropout": args.lora_dropout,
            "lora_target": args.lora_target,
        })

    if args.deepspeed:
        config["deepspeed"] = args.deepspeed

    return config


def build_export_config(
    args: argparse.Namespace,
    output_dir: Path,
    adapter_name_or_path: Optional[str] = None,
) -> Dict[str, Any]:
    """构建 export YAML 配置。

    adapter_name_or_path: 若指定则导出该具体 checkpoint 目录；
                          否则导出 output_dir/adapter（训练结束后的 best model）。
    """
    export_dir = args.export_dir or "../sft_res/merged"
    return {
        "model_name_or_path": args.model_path,
        "adapter_name_or_path": adapter_name_or_path or str(output_dir / "adapter"),
        "template": args.template,
        "finetuning_type": "lora",
        "export_dir": export_dir,
        "export_size": 5,
        "export_device": "cpu",
        "export_legacy_format": False,
    }


# ────────────────────────────────────────────────
# Per-epoch checkpoint 导出 watcher
# ────────────────────────────────────────────────

def _export_checkpoint(
    llamafactory_cli: str,
    args: argparse.Namespace,
    output_dir: Path,
    checkpoint_dir: Path,
    epoch_label: str,
) -> bool:
    """导出单个 checkpoint，返回是否成功。覆盖 export_dir。"""
    tmp_yaml = output_dir / f"_tmp_export_{checkpoint_dir.name}.yaml"
    cfg = build_export_config(args, output_dir, adapter_name_or_path=str(checkpoint_dir))
    write_yaml(tmp_yaml, cfg)
    print(f"[SFT][Watcher] 导出 {epoch_label} → {cfg['export_dir']} ...")
    result = subprocess.run(
        [llamafactory_cli, "export", str(tmp_yaml)],
        check=False,
    ).returncode
    try:
        tmp_yaml.unlink()
    except Exception:
        pass
    if result == 0:
        print(f"[SFT][Watcher] ✓ {epoch_label} 已覆盖导出到 {cfg['export_dir']}")
    else:
        print(f"[SFT][Watcher] ✗ {epoch_label} 导出失败（返回码 {result}）")
    return result == 0


def start_checkpoint_watcher(
    train_proc: subprocess.Popen,
    llamafactory_cli: str,
    args: argparse.Namespace,
    output_dir: Path,
    poll_interval: int = 60,
) -> threading.Thread:
    """启动后台线程，每 poll_interval 秒检查 adapter/ 下的新 checkpoint 并导出。"""
    adapter_dir = output_dir / "adapter"
    seen_checkpoints: Set[str] = set()

    def _watch():
        print("[SFT][Watcher] 启动，每 60 秒检查新 checkpoint ...")
        while train_proc.poll() is None:
            time.sleep(poll_interval)
            if not adapter_dir.exists():
                continue
            # 找所有包含 adapter_model.safetensors 的 checkpoint-* 目录
            for ckpt in sorted(adapter_dir.glob("checkpoint-*")):
                if not ckpt.is_dir():
                    continue
                marker = ckpt / "adapter_model.safetensors"
                if not marker.exists():
                    # 有时是 adapter_model.bin
                    marker = ckpt / "adapter_model.bin"
                if not marker.exists():
                    continue
                key = ckpt.name
                if key in seen_checkpoints:
                    continue
                seen_checkpoints.add(key)
                _export_checkpoint(
                    llamafactory_cli, args, output_dir, ckpt,
                    epoch_label=key,
                )
        print("[SFT][Watcher] 训练进程已退出，watcher 结束。")

    t = threading.Thread(target=_watch, daemon=True, name="checkpoint-watcher")
    t.start()
    return t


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
    print(f"[SFT] Per-epoch export: {args.export_per_epoch}")

    # 加载测试集 ID
    exclude_ids = load_test_ids(args.exclude_test_ids, Path(args.data_dir))

    # 构建数据集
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

    # 向验证集追加 ATBench 样本
    eval_file: Path = dataset_files["eval_file"]
    if args.atbench_val_path and eval_file.exists():
        atbench_path = Path(args.atbench_val_path)
        if atbench_path.exists():
            atbench_extras = load_atbench_as_sft_examples(
                str(atbench_path), args.atbench_val_n, seed=args.seed
            )
            existing = json.loads(eval_file.read_text(encoding="utf-8"))
            existing.extend(atbench_extras)
            eval_file.write_text(
                json.dumps(existing, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            print(f"[SFT] 验证集扩充后总条数: {len(existing)}")
        else:
            print(f"[SFT][WARN] --atbench-val-path 不存在: {atbench_path}，跳过")
    elif args.atbench_val_path and not eval_file.exists():
        print(f"[SFT][WARN] val_size=0 无验证集文件，ATBench 扩充跳过")

    # 预计训练步数
    estimated_steps = estimate_optimizer_steps(dataset_files["num_train"], args)
    print(f"[SFT] 预计 optimizer update: {estimated_steps} 步")
    if estimated_steps < 50:
        print("[SFT][WARN] 训练步数较少，可能欠拟合")

    # 生成 train.yaml
    train_config = build_train_config(args, data_dir_sft, output_dir)
    train_yaml_path = output_dir / "train.yaml"
    output_dir.mkdir(parents=True, exist_ok=True)
    write_yaml(train_yaml_path, train_config)

    # 生成最终 export.yaml（训练结束后用，指向 adapter/ best model）
    export_yaml_path = None
    if args.finetuning_type == "lora":
        export_config = build_export_config(args, output_dir)
        export_yaml_path = output_dir / "export.yaml"
        write_yaml(export_yaml_path, export_config)
        print(f"[SFT] 合并导出目录: {export_config['export_dir']}")

    # dry-run
    train_command = [args.llamafactory_cli, "train", str(train_yaml_path)]
    if args.dry_run:
        print("\n[SFT] ── dry-run 模式，不启动训练 ──")
        print("[SFT] 可手动执行:", " ".join(train_command))
        if export_yaml_path:
            print("[SFT] 训练完成后导出:", " ".join([args.llamafactory_cli, "export", str(export_yaml_path)]))
        print("[SFT] ✓ 数据和配置已生成。")
        return 0

    if shutil.which(args.llamafactory_cli) is None:
        print(
            f"[SFT][ERROR] 找不到 {args.llamafactory_cli}。"
            "请先安装 LLaMA-Factory 或用 --llamafactory-cli 指定路径。",
            file=sys.stderr,
        )
        return 127

    # ── 启动训练 ──────────────────────────────────────────────
    print("\n[SFT] 启动训练:", " ".join(train_command))

    use_watcher = (
        args.export_per_epoch
        and args.finetuning_type == "lora"
        and export_yaml_path is not None
        and shutil.which(args.llamafactory_cli) is not None
    )

    if use_watcher:
        # 非阻塞启动训练进程，watcher 后台监听 checkpoint
        train_proc = subprocess.Popen(train_command)
        watcher_thread = start_checkpoint_watcher(
            train_proc,
            args.llamafactory_cli,
            args,
            output_dir,
            poll_interval=60,
        )
        train_proc.wait()
        train_result = train_proc.returncode
        watcher_thread.join(timeout=10)
    else:
        train_result = subprocess.run(train_command, check=False).returncode

    if train_result != 0:
        print(f"[SFT][ERROR] 训练失败，返回码: {train_result}", file=sys.stderr)
        return train_result

    print("\n[SFT] ✓ 训练完成！")

    # 最终导出（load_best_model_at_end 已把 best checkpoint 加载回 adapter/）
    if args.export_after_train and args.finetuning_type == "lora" and export_yaml_path:
        export_command = [args.llamafactory_cli, "export", str(export_yaml_path)]
        print("[SFT] 导出最优 checkpoint:", " ".join(export_command))
        export_result = subprocess.run(export_command, check=False).returncode
        if export_result != 0:
            print(f"[SFT][ERROR] 导出失败，返回码: {export_result}", file=sys.stderr)
            return export_result
        print("[SFT] ✓ 最优模型导出完成！")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
