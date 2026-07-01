# OpenClaw Cluster — Usage Guide

## Architecture

```
caller (example.py)
  │ reads config/api.yaml + config/openclaw.yaml  ← credentials stay here, never in image
  │ assembles full config IN MEMORY
  │
  │  HTTP :9000
  ▼
FastAPI server  (cluster-api-server.py)
  │  subprocess
  ▼
openclaw gateway  (:18789, loopback only)
  │  openai-completions API
  ▼
Idealab / LLM endpoint
```

**Security model:** the Docker image ships only an empty `openclaw.json` template — no credentials, ever. At runtime the caller reads `config/api.yaml` + `config/openclaw.yaml`, assembles the config in memory, and pushes it to the container via `POST /config`. Nothing sensitive touches disk or any image layer.

---

## Quickstart

### 1. Build

```bash
cd docker/openclaw
bash docker.sh          # just: docker build -f Dockerfile.cluster -t openclaw-cluster:v1 .
```

### 2. Run the example

```bash
python3 example.py
```

`example.py` handles the full lifecycle automatically:
start container → assemble config in memory → upload → wait for gateway → upload files → multi-turn chat → export history → destroy container.

---

## API Reference

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/health` | Health + gateway status |
| `GET` | `/` | Service info |
| `POST` | `/config` | Upload assembled `openclaw.json` and start gateway |
| `POST` | `/reload-config` | Reload gateway from existing on-disk config |
| `POST` | `/upload/file?path=<dest>` | Upload a single file into the workspace |
| `POST` | `/upload/folder?base_path=<dir>` | Upload multiple files preserving relative paths |
| `POST` | `/prompt` | Send a prompt; returns the full response |
| `GET` | `/sessions` | List all sessions |
| `GET` | `/sessions/{id}/export` | Download session JSONL |
| `DELETE` | `/sessions/{id}` | Delete a session |

### POST /config

Send the complete config JSON as a multipart file upload.  The server validates JSON, writes it to `/root/.openclaw/openclaw.json`, and restarts the gateway.

### POST /prompt

```json
{
  "prompt": "Summarize the file at /root/.openclaw/workspace/data.txt",
  "session_id": "my-session",
  "timeout": 600
}
```

`session_id` is optional — omit it on the first turn and reuse the returned value for all subsequent turns to keep the same conversation context.

Response:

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
| Inside container (gateway start, CLI calls) | 1 s fixed | 5 |
| Caller side (`example.py`) | 1 s fixed | 8 |

---

## Troubleshooting

| Symptom | Fix |
|---------|-----|
| `/health` connection refused | Server still starting — `wait_for_api()` retries automatically |
| `gateway_running: false` | Config upload failed — check `docker logs -f openclaw` |
| Prompt times out | Increase `timeout`; verify API key in `config/api.yaml` |
| `400 Invalid JSON` on `/config` | Template `openclaw.json` is malformed — validate with `python3 -m json.tool openclaw.json` |

```bash
docker logs -f openclaw
```
