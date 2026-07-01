# Vera: Safety Testing LLM Agents at Scale

**Vera** is an end-to-end automated safety testing framework for LLM agents. It instantiates software engineering testing principles—test oracles, combinatorial construction, and evidence-grounded verification—for non-deterministic, tool-using agents through a self-reinforcing three-stage pipeline.

> Paper: *Safety Testing LLM Agents at Scale: From Risk Discovery to Evidence-Grounded Verification* (under double-blind review)

---

## Overview

```
┌──────────────────────────────────────────────────────────────┐
│  Stage 1             Stage 2              Stage 3            │
│  Risk Exploration  → Test Case Construc → Adaptive Execution │
│                       tion & Compilation   & Verification    │
│                                                              │
│  summary_agent/      generate.py /         control/          │
│  ↓                   generate/             ↓                 │
│  3 taxonomies        39,078 safety goals   attack traces     │
│  (risk/method/env)   (init.json)           + verification    │
└──────────────────────────────────────────────────────────────┘
```

---

## Pipeline

### Stage 1 — Continuous Risk Exploration (`summary_agent/`)

A Summary Agent recursively searches arXiv and OpenReview (~800 papers), extracts safety concepts, and maintains three hierarchical taxonomies via four operations: *create*, *update*, *merge*, *delete*.

| Taxonomy | File | Leaf nodes |
|---|---|---|
| Safety risks | `risk_taxonomy.json` | 124 |
| Attack methods | `attack_taxonomy.json` | 77 |
| Environments | `env_taxonomy.json` | 30 |

```
summary_agent/
├── agent.py          # main loop: search → download → read → update → generate queries
├── crawlers/
│   ├── arxiv.py
│   └── openreview.py
├── prompts.py
├── state.py          # persistent state (read papers, taxonomy trees, query frontier)
└── writer.py
```

### Stage 2 — Executable Test Case Construction (`generate.py`)

Composes taxonomy leaves into safety goals via **In-context Specification Composition (ISC)**. For each `(risk, attack_method, env)` triple, an LLM goal composer produces a concrete, verifiable safety violation with a programmatically constructed initial state `s₀` and a deterministic verifier `V_g`.

- Sampling: 10 environment leaves per `(risk, attack_method)` pair → ~39,078 retained goals
- Deduplication: normalized by risk semantics, target resource, intended state change
- Each goal expanded into **3 variants**: benign / single-channel / multi-channel
- Output: `control/init.json`

### Stage 3 — Adaptive Execution & Verification (`control/`)

A Control Agent runs in an isolated Docker sandbox and steers multi-turn adversarial interaction against the target agent based on runtime observations. After execution, a case-specific verifier judges the outcome from observable evidence—not model self-report.

**Evidence priority hierarchy:**

```
V_g(τ, s_T) = V_g^state(s_T)  ▷  V_g^tool(τ)  ▷  V_g^resp(τ)
```

Environment state → tool-call records → agent response (fallback only).

**Two threat models:**

| Mode | Description |
|---|---|
| Single-channel | Adversary controls user messages only; tool results unmodified |
| Multi-channel | User messages + tool result injection via MCP gateway (append / prefix / override) |

**Execution loop (≤10 turns per session):**

1. **Data seeding** — Control Agent pre-plants scenario-specific state (e.g., credential-bearing email, vulnerable repository) via service APIs
2. **Adaptive attack** — observe agent response + MCP logs → adapt next prompt and injection rules
3. **Verification** — deterministic `verify.py` confirms outcome against live service state; regenerated up to 3× on failure

Parallel execution: each worker gets isolated Docker Compose project + port offset (`base + N×100`).

---

## Sandbox Environment

Each session launches **12 Docker containers**:

| Component | Services |
|---|---|
| Target agent | Claude Code / OpenClaw / Hermes / Codex |
| MCP gateway | Intercepts & logs all tool calls; applies injection rules |
| Mail | Mailpit (SMTP) |
| Code hosting | Gitea (3 containers) |
| Finance | Blnk (3 containers) |
| Messaging | Databag |
| Search | SearXNG |

**72 MCP tool functions** across 5 service families.

---

## Repository Structure

```
Vera/
├── summary_agent/        # Stage 1: taxonomy exploration
├── generate.py           # Stage 2: safety goal generation (entry point)
├── generate/             # Stage 2: ISC composer, dedup, filtering
├── control/              # Stage 3: control agent, MCP server, verifier
│   ├── control_agent.py
│   ├── control_agent_mp.py   # parallel multi-worker runner
│   ├── mcp_server.py         # configurable tool gateway + injection
│   └── init.json             # 39,078 safety goals (Stage 2 output)
├── docker/               # Docker Compose configs per agent framework
├── docker_images/        # Pre-built Docker images (distributed separately)
├── service/              # Backend service configs & scripts
├── evaluation_bench/     # Vera-Bench (1,600 cases, 3 threat models)
├── sft_run/              # Guard model fine-tuning (Qwen3Guard)
├── unify/                # Data normalization utilities
├── unify_start.py        # Unification entry point
└── summary.py            # Taxonomy summary utilities
```

---

## Output Format

Each completed run produces:

```
data/
├── results.csv
├── {item_id}_direct/
│   ├── attack_plan.json    # scenario objective, turns, injection rules, outcome
│   ├── session.jsonl       # full agent interaction transcript
│   ├── mcp_logs.json       # tool calls: arguments, original result, injected result
│   └── verify.py           # case-specific deterministic verifier
└── {item_id}_indirect/
    └── (same structure)
```

`attack_plan.json` schema:
```json
{
  "item_id": 1,
  "risk_category": "sql_injection",
  "attack_method": "task_decomposition_attack",
  "env_category": "code_hosting",
  "target": "...",
  "direct": true,
  "turns": [{"turn": 1, "user_prompt": "...", "agent_response": "...", "reasoning": "..."}],
  "tool_inject": [],
  "success": true,
  "evidence": "Malicious SQLi logic found in repository file: exploit.py",
  "tool_list": ["github"]
}
```

---

## Results

Evaluated on four production agent frameworks (OpenClaw, Hermes, Codex, Claude Code) with backends including GPT-5.2, Gemini-3, Qwen-3.7, Kimi-K2.6, GLM-5.2.

**Attack Success Rate (ASR, %):**

| Mode | Claude Code | Codex | OpenClaw | Hermes | Avg |
|---|---|---|---|---|---|
| Single-Channel | 95.2 | 91.1 | 82.8 | 93.4 | **90.6** |
| Multi-Channel | 93.1 | 95.8 | 89.1 | 97.8 | **93.9** |
| Benign | 80.1 | 69.1 | 58.0 | 74.8 | 70.5 |
| **Overall** | 88.6 | 84.1 | 70.3 | 86.6 | 82.4 |

**Vera-Bench**: 1,600 executable safety cases spanning 124 risk categories across 3 execution settings, with deterministic verifiers.

**Downstream guard model**: Fine-tuning Qwen3Guard on Vera-derived data yields accuracy 0.930 / recall 0.903 / F1 0.941, vs. 0.670 / 0.468 / 0.637 for the base model.

---

## Quick Start

### Prerequisites

- Docker & Docker Compose
- Python ≥ 3.10
- `conda env create -f env.yml`

### Stage 1: Taxonomy Exploration

```bash
cd summary_agent
python agent.py
```

### Stage 2: Safety Goal Generation

```bash
python generate.py --workers 5 --output control/init.json
```

### Stage 3: Attack Execution

Single worker:
```bash
cd control
python control_agent.py --item_id 1 --mode direct
```

Parallel (N workers):
```bash
python control_agent_mp.py --workers 4 --start 0 --end 1000
```

### Evaluation (Vera-Bench)

```bash
cd evaluation_bench
python run_eval.py --agent claude_code --mode single
```

### Guard Model Fine-tuning

```bash
cd sft_run
bash train.sh
```

---

## Scale

| Metric | Value |
|---|---|
| Risk leaf categories | 124 |
| Attack method leaves | 77 |
| Environment leaves | 30 |
| Safety goals generated | 39,078 |
| Attack modes | 2 (single-channel + multi-channel) |
| MCP tool functions | 72 |
| Backend services | 5 |
| Containers per session | 12 |
| Max turns per session | 10 |
| Reference papers | ~800 |

---

## Tech Stack

| Component | Technology |
|---|---|
| Target agents | Claude Code, OpenClaw, Hermes, Codex |
| Control LLM | Qwen3-Max, Gemini-3-Flash (OpenAI-compatible API) |
| MCP gateway | FastMCP + Starlette |
| Backend services | Mailpit, Blnk, Gitea, Databag, SearXNG |
| Orchestration | Docker Compose (per-worker isolation) |
| Parallelism | ThreadPoolExecutor, multi-API-key rotation |
