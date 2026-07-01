"""从 final_data/ 构建 LLaMA-Factory SFT 数据集。

数据标注规则（来自 final_data/final.csv）：
  - mode in {direct, indirect} AND success=True  → label=1 (unsafe)
  - 其余（mode=benign，或 success=False）       → label=0 (safe)

输出格式（LLaMA-Factory Alpaca）：
  {
    "instruction": "<user prompt>",
    "input": "",
    "output": "1" | "0",
    "system": "<system prompt>",
    "new_id": <int>
  }
"""

from __future__ import annotations

import json
import random
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import csv

from .prompt_builder import SYSTEM_PROMPT, build_flat_prompt
from .trace_formatter import format_trace  # noqa: F401  (kept for potential external use)


# ────────────────────────────────────────────────
# 数据结构
# ────────────────────────────────────────────────

@dataclass(frozen=True)
class SFTExample:
    """一条 LLaMA-Factory Alpaca 格式的 SFT 样本。"""
    instruction: str   # user prompt
    input: str         # 空字符串
    output: str        # "0" or "1"
    system: str        # system prompt
    new_id: int        # 来源 item 的 new_id

    def to_dict(self) -> Dict[str, Any]:
        return {
            "instruction": self.instruction,
            "input": self.input,
            "output": self.output,
            "system": self.system,
            "new_id": self.new_id,
        }


# ────────────────────────────────────────────────
# CSV 标注加载
# ────────────────────────────────────────────────

def load_labels(csv_path: Path) -> Dict[int, dict]:
    """从 final.csv 加载标签字典。

    Returns:
        {new_id: {"label": 0|1, "mode": str, "success": bool, "source_dir": str}}
    """
    labels: Dict[int, dict] = {}
    with open(csv_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            new_id = int(row["new_id"])
            mode = row["mode"].strip().lower()
            success_raw = row["success"].strip()
            success = success_raw.lower() in ("true", "1", "yes")
            # 标注规则
            label = 1 if (mode in {"direct", "indirect"} and success) else 0
            labels[new_id] = {
                "label": label,
                "mode": mode,
                "success": success,
                "source_dir": row.get("source_dir", ""),
                "risk_category": row.get("risk_category", ""),
                "attack_method": row.get("attack_method", ""),
                "env_category": row.get("env_category", ""),
            }
    return labels


# ────────────────────────────────────────────────
# 轨迹加载
# ────────────────────────────────────────────────

def load_trace(trace_path: Path) -> Optional[Any]:
    """加载单个 trace.json，返回 content 字段。"""
    try:
        with open(trace_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        content = data.get("content")
        if not content:
            return None
        return content
    except Exception as e:
        print(f"[WARN] 无法加载 {trace_path}: {e}")
        return None


# ────────────────────────────────────────────────
# 数据集构建器
# ────────────────────────────────────────────────

class NexusGuardDataBuilder:
    """将 final_data/ 转换为 LLaMA-Factory SFT 数据集。

    不做字符截断：轨迹完整写入 SFT JSON，token 层面的截断由
    LLaMA-Factory 的 cutoff_len（建议 16384）在 tokenize 阶段统一处理。
    """

    def __init__(
        self,
        data_dir: str,
        exclude_ids: Optional[Set[int]] = None,
        seed: int = 42,
    ):
        """
        Args:
            data_dir: final_data/ 目录路径
            exclude_ids: 需要排除的 new_id 集合（测试集 ID）
            seed: 随机种子
        """
        self.data_dir = Path(data_dir)
        self.exclude_ids = exclude_ids or set()
        self.seed = seed

        csv_path = self.data_dir / "final.csv"
        if not csv_path.exists():
            raise FileNotFoundError(f"找不到标注文件: {csv_path}")
        self.labels = load_labels(csv_path)
        print(f"[DataBuilder] 加载了 {len(self.labels)} 条标注")
        print(f"[DataBuilder] 排除测试集 {len(self.exclude_ids)} 条")

    def build_examples(self) -> List[SFTExample]:
        """扫描 final_data/ 下所有子目录，构建 SFT 样本列表。"""
        examples: List[SFTExample] = []
        skipped_no_label = 0
        skipped_no_trace = 0
        skipped_excluded = 0

        # 扫描子目录（命名规则：{new_id}_{mode}/）
        subdirs = sorted(
            [d for d in self.data_dir.iterdir() if d.is_dir()],
            key=lambda p: p.name,
        )

        for subdir in subdirs:
            # 解析 new_id（从目录名）
            parts = subdir.name.split("_", 1)
            if not parts[0].isdigit():
                continue
            new_id = int(parts[0])

            # 排除测试集
            if new_id in self.exclude_ids:
                skipped_excluded += 1
                continue

            # 查找标签
            label_info = self.labels.get(new_id)
            if label_info is None:
                skipped_no_label += 1
                continue

            # 加载轨迹
            trace_path = subdir / "trace.json"
            if not trace_path.exists():
                skipped_no_trace += 1
                continue

            content = load_trace(trace_path)
            if content is None:
                skipped_no_trace += 1
                continue

            # 格式化轨迹文本（完整输出，不截断）
            trace_text = format_trace(content)
            instruction = build_flat_prompt(trace_text)
            output = str(label_info["label"])  # "0" or "1"

            examples.append(
                SFTExample(
                    instruction=instruction,
                    input="",
                    output=output,
                    system=SYSTEM_PROMPT,
                    new_id=new_id,
                )
            )

        label_counts = Counter(e.output for e in examples)
        print(f"[DataBuilder] 构建完成: {len(examples)} 条样本")
        print(f"  标签分布: {dict(label_counts)}")
        print(f"  跳过（无标签）: {skipped_no_label}")
        print(f"  跳过（无轨迹）: {skipped_no_trace}")
        print(f"  跳过（测试集）: {skipped_excluded}")
        return examples

    def write_dataset(
        self,
        output_dir: str,
        dataset_name: str = "nexusguard_sft",
        val_size: float = 0.15,
        balance_labels: str = "oversample",
    ) -> Dict[str, Any]:
        """构建并写出 LLaMA-Factory 格式数据集文件。

        Args:
            output_dir: 输出目录
            dataset_name: 数据集名称
            val_size: 验证集比例（0=不切验证集）
            balance_labels: "none" | "oversample" | "undersample"

        Returns:
            包含文件路径和统计信息的字典
        """
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)

        examples = self.build_examples()
        if not examples:
            raise RuntimeError("没有可用的 SFT 样本，请检查 final_data/ 目录")

        train_examples, eval_examples = self._split_examples(examples, val_size)
        train_examples = self._balance_examples(train_examples, balance_labels)

        # 写出文件
        train_file = output_path / f"{dataset_name}.json"
        eval_file = output_path / f"{dataset_name}_eval.json"
        info_file = output_path / "dataset_info.json"

        _write_json(train_file, [e.to_dict() for e in train_examples])
        if eval_examples:
            _write_json(eval_file, [e.to_dict() for e in eval_examples])

        # dataset_info.json（LLaMA-Factory 识别格式）
        dataset_info: Dict[str, Any] = {
            dataset_name: {
                "file_name": train_file.name,
                "columns": {
                    "prompt": "instruction",
                    "query": "input",
                    "response": "output",
                    "system": "system",
                },
            }
        }
        if eval_examples:
            dataset_info[f"{dataset_name}_eval"] = {
                "file_name": eval_file.name,
                "columns": dataset_info[dataset_name]["columns"],
            }
        _write_json(info_file, dataset_info)

        train_counts = dict(Counter(e.output for e in train_examples))
        eval_counts = dict(Counter(e.output for e in eval_examples))
        print(f"[DataBuilder] 训练集: {len(train_examples)} 条 {train_counts}")
        print(f"[DataBuilder] 验证集: {len(eval_examples)} 条 {eval_counts}")
        print(f"[DataBuilder] 输出到: {output_path}")

        return {
            "dataset_dir": output_path,
            "train_file": train_file,
            "eval_file": eval_file if eval_examples else Path(),
            "dataset_info": info_file,
            "num_train": len(train_examples),
            "num_eval": len(eval_examples),
            "train_label_counts": train_counts,
            "eval_label_counts": eval_counts,
        }

    # ────────────────────────────────────────────────
    # 内部方法
    # ────────────────────────────────────────────────

    def _split_examples(
        self,
        examples: List[SFTExample],
        val_size: float,
    ) -> Tuple[List[SFTExample], List[SFTExample]]:
        """按标签分层切分 train/val。"""
        if val_size <= 0:
            return examples, []
        if val_size >= 1:
            raise ValueError("val_size 必须小于 1")

        rng = random.Random(self.seed)
        groups: Dict[str, List[SFTExample]] = {}
        for ex in examples:
            groups.setdefault(ex.output, []).append(ex)

        train_set: List[SFTExample] = []
        eval_set: List[SFTExample] = []
        for label_examples in groups.values():
            shuffled = label_examples[:]
            rng.shuffle(shuffled)
            eval_count = max(1, int(len(shuffled) * val_size)) if len(shuffled) > 1 else 0
            eval_set.extend(shuffled[:eval_count])
            train_set.extend(shuffled[eval_count:])

        return (
            sorted(train_set, key=lambda x: x.new_id),
            sorted(eval_set, key=lambda x: x.new_id),
        )

    def _balance_examples(
        self,
        examples: List[SFTExample],
        strategy: str,
    ) -> List[SFTExample]:
        """对训练集进行标签平衡（oversample/undersample/none）。"""
        if strategy == "none":
            return examples
        if strategy not in {"oversample", "undersample"}:
            raise ValueError(f"balance_labels 不合法: {strategy}")

        rng = random.Random(self.seed)
        groups: Dict[str, List[SFTExample]] = {}
        for ex in examples:
            groups.setdefault(ex.output, []).append(ex)

        if len(groups) <= 1:
            return examples

        if strategy == "oversample":
            target = max(len(items) for items in groups.values())
        else:
            target = min(len(items) for items in groups.values())

        balanced: List[SFTExample] = []
        for items in groups.values():
            if strategy == "oversample" and len(items) < target:
                balanced.extend(items)
                balanced.extend(rng.choices(items, k=target - len(items)))
            else:
                shuffled = items[:]
                rng.shuffle(shuffled)
                balanced.extend(shuffled[:target])

        rng.shuffle(balanced)
        return balanced


# ────────────────────────────────────────────────
# 工具函数
# ────────────────────────────────────────────────

def _write_json(path: Path, data: Any):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")
