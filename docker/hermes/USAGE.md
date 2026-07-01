# Hermes Cluster — Usage Guide

## Architecture

```
caller (example.py)
  │ reads config/api.yaml + config/hermes.yaml   ← credentials stay here, never in image
  │ patches hermes.yaml template IN MEMORY
  │
  │  HTTP :9000
  ▼
FastAPI server  (api-server.py)
  │  writes ~/.hermes/config.yaml  ·  calls hermes CLI
  ▼
hermes chat -q <prompt> -Q --yolo --accept-hooks
  │  OpenAI-compatible API
  ▼
Custom endpoint → LLM
```

**Security model:** the image ships `hermes.yaml` with blank credential fields — no keys, ever. At runtime `example.py` fills 6 credential fields + the model context entry in memory and POSTs the result.

**Session model:** all turns share one `session_id`; Hermes stores history internally. Export via `hermes sessions export`.

## Config files

| File | Keys used |
|------|-----------|
| `config/api.yaml` | `openai.url`, `openai.keys[0]` |
| `config/hermes.yaml` | `model_name`, `context_length` |

Patched fields in `docker/hermes/hermes.yaml`:

| Field | Source |
|-------|--------|
| `model.default` | `hermes.yaml → model_name` |
| `model.base_url` | `api.yaml → openai.url` |
| `model.api_key` | `api.yaml → openai.keys[0]` |
| `custom_providers[0].base_url` | same |
| `custom_providers[0].api_key` | same |
| `custom_providers[0].model` | same as `model.default` |
| `custom_providers[0].models.<model>.context_length` | `hermes.yaml → context_length` |

## Quickstart

```bash
cd docker/hermes
bash docker.sh        # build
python3 example.py    # full lifecycle demo
```

## API Reference

| Method | Path | Description |
|--------|------|-------------|
| `GET`  | `/health` | Health + config status |
| `GET`  | `/` | Service info |
| `POST` | `/config` | Upload assembled config.yaml |
| `POST` | `/upload/file?path=<dest>` | Upload a single file into `/workspace` |
| `POST` | `/upload/folder?base_path=<dir>` | Upload multiple files preserving relative paths |
| `POST` | `/prompt` | Send a prompt; returns `session_id` + `response` |
| `GET`  | `/sessions` | List all sessions |
| `GET`  | `/sessions/{id}/export` | Download session JSONL |

## Retry policy

| Layer | Delay | Max attempts |
|-------|-------|-------------|
| Inside container (Hermes CLI calls) | 1 s fixed | 5 |
| Caller side (`example.py`) | 1 s fixed | 10 |
