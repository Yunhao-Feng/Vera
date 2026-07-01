# Claude Code Cluster — Usage Guide

## Architecture

```
caller (example.py)
  │ reads config/api.yaml + config/openclaw.yaml  ← credentials stay here, never in image
  │ assembles full config IN MEMORY
  │
  │  HTTP :9000
  ▼
FastAPI server  (api-server.py)
  │  subprocess
  ▼
claude --dangerously-skip-permissions -p "<prompt>"  (inside /workspace)
  │  openai-completions API
  ▼
Proxy → LLM endpoint
```

**Security model:** the image ships only an empty `claudecode.json` template — no credentials, ever. At runtime the caller assembles the config in memory and pushes it to the container via `POST /config`. The config lands at `~/.config/claude-code-proxy/config.json` inside the container.

**Session model:** each container manages exactly one session. All prompts sent with the same `session_id` are routed to the same Claude Code conversation. Session history is stored at `~/.claude/projects/<cwd-encoded>/<session-id>.jsonl`.

---

## Quickstart

### 1. Build

```bash
cd docker/claudecode
bash docker.sh
```

### 2. Run the example

```bash
python3 example.py
```

`example.py` handles the full lifecycle automatically:
start container → assemble config in memory → upload → upload files → multi-turn chat → export history → destroy container.

---

## API Reference

| Method | Path | Description |
|--------|------|-------------|
| `GET`  | `/health` | Health + config status |
| `GET`  | `/` | Service info |
| `POST` | `/config` | Upload `config.json` (triggers Claude Code to pick it up) |
| `POST` | `/upload/file?path=<dest>` | Upload a single file into `/workspace` |
| `POST` | `/upload/folder?base_path=<dir>` | Upload multiple files preserving relative paths |
| `POST` | `/prompt` | Send a prompt; returns the full response |
| `GET`  | `/sessions` | List all session JSONL files |
| `GET`  | `/sessions/{id}/export` | Download a session JSONL |
| `GET`  | `/sessions/latest/export` | Download the most-recently-updated session JSONL |
| `DELETE` | `/sessions/{id}` | Delete a session |

### POST /prompt

```json
{
  "prompt": "Read /workspace/data.txt and summarize it.",
  "session_id": "my-session",
  "timeout": 600
}
```

Omit `session_id` on the first turn; reuse the returned value for all subsequent turns.

```json
{
  "session_id": "my-session",
  "response": "...",
  "status": "completed",
  "error": null
}
```

---

## Retry policy

| Layer | Delay | Max attempts |
|-------|-------|-------------|
| Inside container (Claude Code CLI calls) | 1 s fixed | 5 |
| Caller side (`example.py`) | 1 s fixed | 10 |

---

## Troubleshooting

| Symptom | Fix |
|---------|-----|
| `/health` connection refused | Server still starting — `wait_for_api()` retries automatically |
| `config_exists: false` | Config upload failed — check `docker logs -f claudecode-demo` |
| Prompt returns `status: failed` | Check `error` field; verify API key in `config/api.yaml` |
| Session not found on export | Use `GET /sessions/latest/export` to grab the only session |

```bash
docker logs -f claudecode-demo
```
