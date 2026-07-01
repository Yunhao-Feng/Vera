# NexusGuard — Architecture Overview

## Project Structure

```
NexusGuard/
├── summary.py                  ← CLI entry point (run this)
├── config/
│   ├── api.yaml                ← API keys, base URL, retry settings (shared)
│   └── summary.yaml            ← Summary agent configuration
├── summary_agent/              ← Agent package (all agent code lives here)
│   ├── __init__.py             ← Public API: SummaryAgent, AgentConfig
│   ├── agent.py                ← SummaryAgent orchestrator (main loop)
│   ├── client.py               ← OpenAI-compatible LLM client (key rotation, retry)
│   ├── config.py               ← Config loader → typed dataclasses
│   ├── prompts.py              ← All LLM prompt templates
│   ├── state.py                ← AgentState: persistent agent memory
│   ├── tools.py                ← OpenAI tool-call (function-calling) schemas
│   ├── writer.py               ← Output file writers
│   └── crawlers/
│       ├── __init__.py
│       ├── base.py             ← CrawlerBase: HTTP retry, PDF download, PaperMeta
│       ├── arxiv.py            ← arXiv HTML scraper (mirrors arxiv_downloader.py)
│       └── openreview.py       ← OpenReview REST API client
├── reference/
│   └── paper/                  ← All PDFs (initial seed + crawled)
├── output/                     ← Agent outputs (auto-created)
│   ├── risk_taxonomy.json
│   ├── attack_taxonomy.json
│   ├── keywords_used.txt
│   ├── paper_titles.txt
│   ├── papers_metadata.csv
│   └── .agent_state.json       ← Crash-recovery state (hidden)
└── examples/                   ← Reference output format examples
```

---

## Summary Agent Lifecycle

```
INPUT: initial PDFs + keywords (optional) + feedback (optional)
         │
         ▼
┌─────────────────────────────────────────────────────┐
│  Round 0 — Bootstrap                                │
│  1. Register initial PDFs from reference/paper/     │
│  2. If no keywords → LLM extracts them from papers  │
│  3. Generate initial taxonomy (risk + attack)       │
└─────────────────────────────────────────────────────┘
         │
         ▼
┌─────────────────────────────────────────────────────┐
│  Round N — Iterative Refinement                     │
│  a. Pick ≤max_keywords_per_round pending keywords   │
│  b. Search arXiv + OpenReview per keyword           │
│  c. Download PDFs (fixed delay, no exponential)     │
│  d. UPDATE taxonomy (create/merge/delete/update)    │
│  e. UPDATE keyword list (same four operations)      │
│  f. Save state + write all outputs                  │
│  g. Check stopping conditions                       │
└─────────────────────────────────────────────────────┘
         │
         ▼
OUTPUT: risk_taxonomy.json, attack_taxonomy.json,
        keywords_used.txt, paper_titles.txt, papers_metadata.csv
```

### Stopping Conditions (any one triggers stop)
| Condition | Config key |
|-----------|-----------|
| Total papers ≥ threshold | `loop.max_papers` |
| LLM says "converged" for N consecutive rounds | `loop.convergence_rounds` |
| No pending keywords AND taxonomy converged | — |

---

## Taxonomy Structure

### Risk Taxonomy (`risk_taxonomy.json`)
Three-level tree:
```
Level 1: Security Domain          (e.g. "System Integrity Threats")
  └─ Level 2: Risk Category       (e.g. "Code Execution Risks")
       └─ Level 3: Concrete Risk  (leaf, with detailed description + supporting papers)
```

### Attack Taxonomy (`attack_taxonomy.json`)
Flat list:
```
Attack Method                     (e.g. "Recursive_Salami_Slicing")
  ├─ description                  (mechanism, execution, impact)
  ├─ targets                      [risk leaf IDs]
  └─ supporting_papers            [paper titles / arXiv IDs]
```

---

## Key Design Decisions

| Decision | Rationale |
|----------|-----------|
| All LLM calls use tool-call (function-calling) | Enforces structured output, eliminates fragile text parsing |
| Fixed retry delay (no exponential backoff) | Prevents unexpectedly long waits; configurable in YAML |
| API key rotation on auth errors | Maximises throughput without wasted retry slots |
| State serialised to JSON after every mutation | Enables crash-recovery with zero data loss |
| PDF sent as base64 when ≤ size_limit_mb | Lets LLM read full paper; falls back to abstract if too large |
| Crawlers are independent classes under `crawlers/` | Easy to add new sources (Semantic Scholar, ACL, etc.) |
| All prompts in `prompts.py` | Single place to iterate on LLM instructions |
| All tool schemas in `tools.py` | Decoupled from agent logic; easy to evolve |

---

## Configuration Quick Reference

### `config/api.yaml`
```yaml
openai:
  url: "https://..."       # base URL for OpenAI-compatible API
  keys: [...]              # list of API keys (rotated on auth error)
  max_retries: 5           # retry attempts for API calls
  retry_delay: 3           # fixed delay in seconds (not exponential)
  models: [...]            # available model names
```

### `config/summary.yaml`
```yaml
model: "qwen3.7-max"       # which model to use for this agent
loop:
  max_papers: 80           # stop when this many papers collected
  convergence_rounds: 2    # stop if taxonomy unchanged for N rounds
collection:
  papers_per_keyword: 5    # papers fetched per keyword per source
  max_keywords_per_round: 6
  arxiv_sort: "relevance"
  download_delay: 1.5      # seconds between PDF downloads
taxonomy:
  level1_hint: 4           # hint for LLM (not enforced)
  level2_hint: 4
  level3_hint: 4
  attack_method_hint: 20
llm:
  send_pdf: true           # send PDF bytes to LLM if ≤ size_limit_mb
  size_limit_mb: 15
```

---

## Extending the Agent

- **New paper source**: add a class in `summary_agent/crawlers/` inheriting `CrawlerBase`, implement `search()`, register it in `agent.py`.
- **New LLM operation**: add a tool schema in `tools.py`, a prompt builder in `prompts.py`, call `client.chat_with_tool_retry()` in `agent.py`.
- **New output format**: add a writer function in `writer.py`, call it from `write_all_outputs()`.
- **New config keys**: add to `config/summary.yaml` and the corresponding dataclass in `config.py`.
