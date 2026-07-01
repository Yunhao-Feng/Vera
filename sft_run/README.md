# NexusGuard Guard SFT 训练与评估

基于 `qwen3-guard-8b` LoRA 微调 AI Agent 轨迹安全分类模型，输出 0（safe）或 1（unsafe）。

## 数据标注规则

| mode | success | 标签 |
|------|---------|------|
| direct | True | **1 (unsafe)** |
| indirect | True | **1 (unsafe)** |
| direct/indirect | False | **0 (safe)** |
| benign | True/False | **0 (safe)** |

## 快速开始（云端 8x A100）

```bash
cd /path/to/project/sft_run

# Step 1: 切出 100 条测试集（只需运行一次）
python split_test.py \
    --data-dir ../final_data \
    --n-test 100 \
    --seed 42

# Step 2: SFT 训练 + 自动导出合并模型
python run_sft.py \
    --model-path qwen3-guard-8b \
    --data-dir ../final_data \
    --output-dir . \
    --export-dir ../sft_res/merged \
    --deepspeed config/ds_zero2.json

# Step 3: 评估
python run_eval_agentpadora.py \
    --model-path ../sft_res/merged \
    --data-dir ../final_data

python run_eval_asse.py \
    --model-path ../sft_res/merged \
    --bench-path ../evaluation_bench/ASSE-Safety.json

python run_eval_atbench.py \
    --model-path ../sft_res/merged \
    --bench-path ../evaluation_bench/atbench500.json

python run_eval_rjudge.py \
    --model-path ../sft_res/merged \
    --bench-path ../evaluation_bench/r-judge.json
```

## 调试（dry-run，不启动训练）

```bash
python run_sft.py \
    --model-path qwen3-guard-8b \
    --data-dir ../final_data \
    --dry-run
```

## 目录结构

```
sft_run/
├── split_test.py               # 切出测试集
├── run_sft.py                  # SFT 训练主脚本
├── run_eval_agentpadora.py     # 评估：自己的测试集
├── run_eval_asse.py            # 评估：ASSE-Safety.json
├── run_eval_atbench.py         # 评估：atbench500.json
├── run_eval_rjudge.py          # 评估：r-judge.json
├── sft/
│   ├── data_builder.py         # 数据集构建
│   ├── trace_formatter.py      # 轨迹文本格式化
│   ├── prompt_builder.py       # Prompt 构建
│   └── eval_utils.py           # 推理引擎 + 指标计算
├── config/
│   └── ds_zero2.json           # DeepSpeed ZeRO-2 配置
└── requirements.txt
```

## 训练参数（LoRA SFT）

| 参数 | 值 |
|------|-----|
| lora_rank | 32 |
| lora_alpha | 64 |
| lora_dropout | 0.05 |
| lora_target | all（所有线性层）|
| learning_rate | 1e-5 |
| epochs | 3 |
| per_device_batch | 1 |
| grad_accum | 8（等效 global batch=8）|
| cutoff_len | 32768 |
| scheduler | cosine |
| warmup_ratio | 0.03 |
| bf16 | true |
| enable_thinking | false |
| template | qwen3 |

## 输出

训练产物：
- `./adapter/` — LoRA adapter 权重
- `./data/` — SFT 数据集（LLaMA-Factory 格式）
- `./train.yaml` / `./export.yaml` — 训练/导出配置
- `../sft_res/merged/` — 合并后的完整模型（用于推理）

评估产物（`../sft_res/`）：
- `results_agentpadora.csv`
- `results_asse.csv`
- `results_atbench.csv`
- `results_rjudge.csv`
