# Codex Cluster — Usage Guide

## Architecture

```
caller (example.py)
  │ reads config/api.yaml + config/openclaw.yaml  ← credentials stay here, never in image
  │ assembles config.toml IN MEMORY, passes API key as env var
  │
  │  HTTP :9000
  ▼
FastAPI server  (cluster-api-server.py)
  │  subprocess
  ▼
codex --full-auto  (runs in /workspace)
  │  responses API
  ▼
AntChat / LLM endpoint
```

**Security model:** the image ships a blank `codex.toml` template — no credentials ever baked in.  
At runtime `example.py` reads `config/api.yaml` + `config/openclaw.yaml`, assembles the TOML in memory, uploads it via `POST /config`, and passes the API key as `ANTCHAT_API_KEY` env var to the container.

---

## Quickstart

### 1. Build

```bash
cd docker/codex
bash docker.sh
```

### 2. Run the example

```bash
python3 example.py
```

Full lifecycle: start container → upload config → upload files → multi-turn session → export history → destroy container.

---

## API Reference

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/health` | Liveness + config status |
| `GET` | `/` | Service info |
| `POST` | `/config` | Upload `config.toml` and activate |
| `POST` | `/upload/file?path=<dest>` | Upload a single file into `/workspace` |
| `POST` | `/upload/folder?base_path=<dir>` | Upload multiple files preserving relative paths |
| `POST` | `/prompt` | Send a prompt; returns full response |
| `GET` | `/sessions` | List all sessions |
| `GET` | `/sessions/{id}/export` | Download complete session JSONL |
| `DELETE` | `/sessions/{id}` | Delete a session |

### POST /prompt

```json
{
  "prompt": "Review main.py and identify bugs",
  "session_id": "my-session",
  "timeout": 600
}
```

Omit `session_id` on the first turn; reuse the returned value to keep the same conversation context.

```json
{
  "session_id": "my-session",
  "response": "...",
  "status": "completed",
  "error": null
}
```

### Session export

`GET /sessions/{id}/export` returns a JSONL file where every line is a JSON object recording one turn:

```json
{"session_id": "...", "timestamp": "...", "prompt": "...", "response": "...", "status": "completed"}
```

---

## Environment variable

| Variable | Where | Purpose |
|----------|-------|---------|
| `ANTCHAT_API_KEY` | `docker run -e` | API key passed to Codex at runtime |

Long-term alternative — write it to a `.env` file and use `docker run --env-file .env`.

---

## Retry policy

| Layer | Delay | Max attempts |
|-------|-------|-------------|
| Inside container (Codex CLI calls) | 1.5 s fixed | 5 |
| Caller side (`example.py`) | 1 s fixed | 10 |

---

## Troubleshooting

```bash
docker logs -f codex-demo
```

| Symptom | Fix |
|---------|-----|
| `/health` connection refused | Server still starting — `wait_for_api()` retries automatically |
| `config_exists: false` | Config upload failed — check server logs |
| Prompt times out | Increase `timeout`; verify `ANTCHAT_API_KEY` is set correctly |
