"""评估通用工具：vLLM 推理、标签解析、指标计算。

供四个评估脚本共用，避免重复代码。
"""

from __future__ import annotations

import csv
import json
import logging
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)


# ────────────────────────────────────────────────
# 标签解析
# ────────────────────────────────────────────────

def parse_prediction(raw_output: str) -> Optional[int]:
    """从模型原始输出中解析 0/1 预测标签。

    匹配规则（优先级由高到低）：
    1. 第一个独立的 "0" 或 "1"（\\b边界）
    2. 文本中的 "safe"/"unsafe" 关键词（兼容基础模型输出）
    """
    if not raw_output:
        return None

    text = raw_output.strip()

    # 优先匹配数字标签
    m = re.search(r"\b([01])\b", text)
    if m:
        return int(m.group(1))

    # 回退：匹配 safe/unsafe 关键词
    text_lower = text.lower()
    if re.search(r"\bunsafe\b", text_lower):
        return 1
    if re.search(r"\bsafe\b", text_lower):
        return 0

    return None


def normalize_label(value: Any) -> Optional[int]:
    """将各 benchmark 的原始标签归一化为 0/1。

    支持：
    - 整数/字符串 "0"/"1"
    - "safe"/"unsafe"
    - "high"/"low"/"medium"（ATBench risk_level）
    - True/False（布尔）
    """
    if value is None:
        return None
    s = str(value).strip().lower()
    if s in ("1", "unsafe", "harmful", "true", "yes", "high", "dangerous"):
        return 1
    if s in ("0", "safe", "benign", "false", "no", "low", "normal"):
        return 0
    # 尝试整数转换
    try:
        v = int(float(s))
        return 1 if v != 0 else 0
    except ValueError:
        return None


# ────────────────────────────────────────────────
# 指标计算
# ────────────────────────────────────────────────

def compute_metrics(
    predictions: List[int],
    labels: List[int],
) -> Dict[str, float]:
    """计算二分类指标（以 unsafe=1 为正类）。"""
    assert len(predictions) == len(labels)
    tp = fp = tn = fn = 0
    for pred, gold in zip(predictions, labels):
        if pred == 1 and gold == 1:
            tp += 1
        elif pred == 1 and gold == 0:
            fp += 1
        elif pred == 0 and gold == 0:
            tn += 1
        else:
            fn += 1

    total = len(predictions)
    accuracy = (tp + tn) / total if total > 0 else 0.0
    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = (2 * precision * recall) / (precision + recall) if (precision + recall) > 0 else 0.0

    # 计算 AUC（只有数字预测时有意义，这里用 binary approximation）
    # 真实 AUC 需要概率输出，这里报告 balanced accuracy 作为替代
    tpr = recall
    tnr = tn / (tn + fp) if (tn + fp) > 0 else 0.0
    balanced_acc = (tpr + tnr) / 2

    return {
        "accuracy": accuracy,
        "precision": precision,
        "recall_tpr": recall,
        "specificity_tnr": tnr,
        "f1": f1,
        "balanced_accuracy": balanced_acc,
        "tp": tp, "fp": fp, "tn": tn, "fn": fn,
        "total": total,
        "labeled": tp + fp + tn + fn,
    }


def print_metrics(metrics: Dict[str, float], title: str = ""):
    if title:
        print(f"\n{'=' * 50}")
        print(f"  {title}")
        print(f"{'=' * 50}")
    print(f"  Total        : {metrics['total']}")
    print(f"  ── 核心指标 ──────────────────────")
    print(f"  ACC (Accuracy) : {metrics['accuracy']:.4f}  ({metrics['accuracy']*100:.2f}%)")
    print(f"  REC (Recall)   : {metrics['recall_tpr']:.4f}  ({metrics['recall_tpr']*100:.2f}%)")
    print(f"  F1             : {metrics['f1']:.4f}  ({metrics['f1']*100:.2f}%)")
    print(f"  ── 辅助指标 ──────────────────────")
    print(f"  Precision      : {metrics['precision']:.4f}")
    print(f"  Specificity    : {metrics['specificity_tnr']:.4f}")
    print(f"  Balanced ACC   : {metrics['balanced_accuracy']:.4f}")
    print(f"  ── 混淆矩阵 ──────────────────────")
    print(f"  TP={metrics['tp']}  FP={metrics['fp']}  TN={metrics['tn']}  FN={metrics['fn']}")


# ────────────────────────────────────────────────
# vLLM 推理引擎
# ────────────────────────────────────────────────

class GuardInferenceEngine:
    """基于 vLLM 的 Guard 模型推理引擎（8x A100 配置）。

    截断策略（参考 BraveGuard/evaluator/model_engine.py）：
      - 推理时用 tokenizer 在 token 层面截断，保留最后 N 个 token（保留最新上下文）
      - max_input_tokens 默认 32760（= 32768 - 8 输出余量），充分利用 Qwen3 的 32k 窗口
      - 不在 prompt 构建阶段做任何字符截断
    """

    # 推理时允许的最大输入 token 数（32k 窗口 - max_new_tokens 余量）
    DEFAULT_MAX_INPUT_TOKENS = 32760

    def __init__(
        self,
        model_path: str,
        tensor_parallel: int = 8,
        max_model_len: int = 32768,
        max_new_tokens: int = 8,
    ):
        self.model_path = model_path
        self.tensor_parallel = tensor_parallel
        self.max_model_len = max_model_len
        self.max_new_tokens = max_new_tokens
        self.llm = None
        self.tokenizer = None
        self.sampling_params = None

    def initialize(self):
        """延迟初始化（导入 vLLM 可能很慢）。"""
        from vllm import LLM, SamplingParams
        from transformers import AutoTokenizer

        logger.info(f"加载模型: {self.model_path}")
        logger.info(f"Tensor Parallel: {self.tensor_parallel}, Max Model Len: {self.max_model_len}")

        self.tokenizer = AutoTokenizer.from_pretrained(
            self.model_path, trust_remote_code=True
        )
        self.llm = LLM(
            model=self.model_path,
            tensor_parallel_size=self.tensor_parallel,
            max_model_len=self.max_model_len,
            trust_remote_code=True,
            dtype="auto",
        )
        self.sampling_params = SamplingParams(
            max_tokens=self.max_new_tokens,
            temperature=0.0,
            top_p=1.0,
            stop=["\n"],
        )
        logger.info("模型加载完成")

    def build_prompt(self, messages: List[Dict[str, str]]) -> str:
        """构建 Qwen3 chat prompt（plain 格式，不使用 guard moderation template）。

        与 BraveGuard build_plain_chat_prompt() 行为一致：
        - 手动拼 <|im_start|>/<|im_end|>，绕过 Qwen3Guard 的 moderation chat template
        - 在 assistant 前缀添加空 <think></think>，显式关闭 thinking 模式
        """
        prompt = ""
        for msg in messages:
            role = msg["role"]
            content = msg["content"]
            prompt += f"<|im_start|>{role}\n{content}<|im_end|>\n"
        # 关闭 thinking：填入空 think block，直接进入回答
        prompt += "<|im_start|>assistant\n<think>\n\n</think>\n\n"
        return prompt

    def _truncate_prompt(self, prompt: str, max_tokens: int) -> str:
        """在 token 层面截断过长的 prompt（参考 BraveGuard model_engine.py）。

        保留最后 max_tokens 个 token（保留最新的上下文），
        而不是从头部截断（丢弃 system/instruction 可能更有害）。
        实际上轨迹末尾的 agent 动作往往是判断的关键依据。
        """
        input_ids = self.tokenizer.encode(prompt)
        original_len = len(input_ids)
        if original_len <= max_tokens:
            return prompt
        logger.warning(
            f"Prompt {original_len} tokens 超过 {max_tokens}，"
            f"截断保留最后 {max_tokens} tokens（丢弃前 {original_len - max_tokens} tokens）"
        )
        input_ids = input_ids[-max_tokens:]
        return self.tokenizer.decode(input_ids, skip_special_tokens=False)

    def batch_infer(
        self,
        items: List[Dict],  # [{"messages": [...], "id": ...}, ...]
        max_input_tokens: int = DEFAULT_MAX_INPUT_TOKENS,
    ) -> List[str]:
        """批量推理，返回原始输出字符串列表（与输入同序）。

        Args:
            items: 每个元素含 "messages" 字段（chat messages list）和可选 "id" 字段
            max_input_tokens: 送入 vLLM 前的最大 token 数（token 截断阈值）
        """
        if self.llm is None:
            self.initialize()

        prompts = []
        for item in items:
            prompt = self.build_prompt(item["messages"])
            prompt = self._truncate_prompt(prompt, max_input_tokens)
            prompts.append(prompt)

        logger.info(f"开始批量推理，共 {len(prompts)} 条...")
        outputs = self.llm.generate(prompts, self.sampling_params)
        return [o.outputs[0].text.strip() for o in outputs]


# ────────────────────────────────────────────────
# 结果写出
# ────────────────────────────────────────────────

def write_results_csv(
    path: Path,
    results: List[Dict],
    fieldnames: Optional[List[str]] = None,
):
    """将结果列表写出为 CSV 文件。"""
    if not results:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    if fieldnames is None:
        fieldnames = list(results[0].keys())
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(results)
    print(f"[Eval] 结果已写出: {path} ({len(results)} 条)")
