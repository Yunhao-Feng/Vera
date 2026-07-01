#!/usr/bin/env python3
"""
Codex Cluster API Server — FastAPI service bridging REST callers to in-container Codex CLI.

JSONL event reference (codex exec --json):
  {"type":"thread.started","thread_id":"<uuid>"}        <- session id
  {"type":"item.completed","item":{"type":"agent_message","text":"..."}}  <- response
  {"type":"turn.completed","usage":{...}}
"""
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, UploadFile, File
from fastapi.responses import FileResponse
from pydantic import BaseModel
import json
import os
import glob
import asyncio
from typing import Optional
from datetime import datetime
import logging
from functools import wraps

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

CODEX_HOME  = "/root/.codex"
CONFIG_PATH = f"{CODEX_HOME}/config.toml"
WORKSPACE   = "/workspace"

# Flags shared by both exec and exec resume
CODEX_FLAGS_COMMON = [
    "--dangerously-bypass-approvals-and-sandbox",
    "--json",
    "--skip-git-repo-check",
]
# -C (working directory) is only supported by `codex exec`, not `codex exec resume`
CODEX_FLAGS_EXEC = [*CODEX_FLAGS_COMMON, "-C", WORKSPACE]
CODEX_FLAGS_RESUME = CODEX_FLAGS_COMMON


# ---------------------------------------------------------------------------
# Retry — fixed delay, no exponential backoff
# ---------------------------------------------------------------------------

def async_retry(max_attempts: int = 5, delay: float = 1.5):
    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            for attempt in range(1, max_attempts + 1):
                try:
                    return await func(*args, **kwargs)
                except Exception as exc:
                    if attempt == max_attempts:
                        logger.error("[%s] failed after %d attempts: %s", func.__name__, max_attempts, exc)
                        raise
                    logger.warning("[%s] attempt %d/%d: %s — retry in %.1fs",
                                   func.__name__, attempt, max_attempts, exc, delay)
                    await asyncio.sleep(delay)
        return wrapper
    return decorator


# ---------------------------------------------------------------------------
# JSONL parsing
# ---------------------------------------------------------------------------

def _parse_jsonl(output: str) -> tuple[str | None, str]:
    """
    Parse codex --json output.
    Returns (thread_id, last_agent_message_text).
    """
    thread_id  = None
    last_text  = ""
    for line in output.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        t = event.get("type", "")
        if t == "thread.started":
            thread_id = event.get("thread_id")
        elif t == "item.completed":
            item = event.get("item", {})
            if item.get("type") == "agent_message":
                last_text = item.get("text", last_text)
    return thread_id, last_text


def _find_session_file(session_id: str) -> str | None:
    """Locate the codex JSONL rollout file for a given thread UUID."""
    pattern = os.path.join(CODEX_HOME, "sessions", "**", f"*{session_id}*.jsonl")
    matches = glob.glob(pattern, recursive=True)
    return matches[0] if matches else None


# ---------------------------------------------------------------------------
# Core Codex interaction
# ---------------------------------------------------------------------------

@async_retry(max_attempts=5, delay=1.5)
async def _run_codex(session_id: str | None, prompt: str, timeout: int) -> tuple[str, str]:
    """
    Run `codex exec [resume <session_id>] --json ...` non-interactively.
    Returns (thread_id, response_text).
    """
    if session_id:
        # resume: -C not supported; codex infers cwd from the saved session
        cmd = ["codex", "exec", "resume", session_id, *CODEX_FLAGS_RESUME, prompt]
    else:
        # first turn: set working directory to /workspace
        cmd = ["codex", "exec", *CODEX_FLAGS_EXEC, prompt]

    logger.info("cmd: %s", " ".join(cmd[:5]) + " …")
    proc = await asyncio.create_subprocess_exec(
        *cmd,
        stdin=asyncio.subprocess.DEVNULL,   # prevent blocking on inherited stdin
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        env={**os.environ, "CODEX_HOME": CODEX_HOME},
    )
    try:
        stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=timeout)
    except asyncio.TimeoutError:
        proc.kill()
        raise RuntimeError(f"Codex timed out after {timeout}s")

    output = stdout.decode()
    err    = stderr.decode().strip()

    if proc.returncode != 0:
        raise RuntimeError(f"Codex exited {proc.returncode}: {err}")

    thread_id, response = _parse_jsonl(output)
    if not thread_id:
        raise RuntimeError(f"Could not parse thread_id from output. stderr: {err}")

    logger.info("thread_id=%s response_len=%d", thread_id, len(response))
    return thread_id, response


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------

class PromptRequest(BaseModel):
    session_id: Optional[str] = None
    prompt: str
    timeout: int = 600


class SessionResponse(BaseModel):
    session_id: str
    response: str
    status: str
    error: Optional[str] = None


# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI):
    os.makedirs(WORKSPACE, exist_ok=True)
    logger.info("Config %s", "present" if os.path.exists(CONFIG_PATH) else "missing — upload via POST /config")
    yield


app = FastAPI(title="Codex Cluster API", version="1.0.0", lifespan=lifespan)


def _config_ready() -> bool:
    return os.path.exists(CONFIG_PATH)


@app.get("/")
async def root():
    return {"service": "Codex Cluster API", "version": "1.0.0",
            "config_exists": _config_ready(), "ready": _config_ready()}


@app.get("/health")
async def health():
    ok = _config_ready()
    return {"status": "healthy" if ok else "initializing", "config_exists": ok}


@app.post("/config")
async def upload_config(file: UploadFile = File(...)):
    """Upload config.toml to ~/.codex/config.toml, then register the nexusguard MCP server."""
    data = await file.read()
    os.makedirs(CODEX_HOME, exist_ok=True)
    with open(CONFIG_PATH, "wb") as f:
        f.write(data)
    logger.info("Config written to %s", CONFIG_PATH)

    # Register the NexusGuard MCP server via `codex mcp add`.
    # Codex writes the server entry directly into config.toml as [mcp_servers.nexusguard].
    # We run this every time config is uploaded so it survives config overwrites.
    MCP_URL = os.environ.get("NEXUSGUARD_MCP_URL", "http://mcp-server:8840/mcp")
    proc = await asyncio.create_subprocess_exec(
        "codex", "mcp", "add", "nexusguard", "--url", MCP_URL,
        stdin=asyncio.subprocess.DEVNULL,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        env={**os.environ, "CODEX_HOME": CODEX_HOME},
    )
    stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=15)
    if proc.returncode == 0:
        logger.info("MCP server registered: %s", MCP_URL)
    else:
        # "already exists" is also fine
        logger.warning("codex mcp add: %s", stderr.decode().strip()[:200])

    return {"status": "ok", "message": "Config uploaded"}


@app.post("/upload/file")
async def upload_file(path: str, file: UploadFile = File(...)):
    """Upload a single file; relative paths land under /workspace."""
    dest = path if os.path.isabs(path) else os.path.join(WORKSPACE, path)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    data = await file.read()
    with open(dest, "wb") as f:
        f.write(data)
    logger.info("Uploaded -> %s (%d bytes)", dest, len(data))
    return {"status": "ok", "path": dest, "size": len(data)}


@app.post("/upload/folder")
async def upload_folder(base_path: str, files: list[UploadFile] = File(...)):
    """Upload multiple files; each filename is used as a relative path within base_path."""
    base = base_path if os.path.isabs(base_path) else os.path.join(WORKSPACE, base_path)
    results = []
    for upload in files:
        dest = os.path.join(base, upload.filename)
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        data = await upload.read()
        with open(dest, "wb") as f:
            f.write(data)
        results.append({"file": upload.filename, "path": dest, "size": len(data)})
        logger.info("Uploaded %s -> %s", upload.filename, dest)
    return {"status": "ok", "uploaded": len(results), "files": results}


@app.post("/prompt", response_model=SessionResponse)
async def send_prompt(request: PromptRequest):
    """
    Send a prompt to Codex non-interactively.
    - First turn: omit session_id — returns a new thread_id.
    - Subsequent turns: pass the returned session_id to continue the conversation.
    - Codex's native JSONL rollout file is auto-saved under ~/.codex/sessions/
      and exportable via GET /sessions/{id}/export.
    """
    if not _config_ready():
        raise HTTPException(status_code=503, detail="Config not uploaded — POST /config first")

    try:
        thread_id, response = await _run_codex(request.session_id, request.prompt, request.timeout)
        return SessionResponse(session_id=thread_id, response=response, status="completed")
    except Exception as exc:
        sid = request.session_id or "unknown"
        return SessionResponse(session_id=sid, response="", status="failed", error=str(exc))


@app.get("/sessions")
async def list_sessions():
    """List all sessions saved by Codex under ~/.codex/sessions/."""
    pattern = os.path.join(CODEX_HOME, "sessions", "**", "rollout-*.jsonl")
    files = glob.glob(pattern, recursive=True)
    sessions = []
    for fp in files:
        st   = os.stat(fp)
        name = os.path.basename(fp).removesuffix(".jsonl")
        # filename: rollout-2026-06-10T15-04-18-<uuid5parts>
        parts = name.split("-")
        sid   = "-".join(parts[-5:]) if len(parts) >= 6 else name
        sessions.append({
            "session_id": sid,
            "updated_at": datetime.fromtimestamp(st.st_mtime).isoformat(),
            "size_bytes": st.st_size,
        })
    sessions.sort(key=lambda x: x["updated_at"], reverse=True)
    return {"sessions": sessions, "total": len(sessions)}


@app.get("/sessions/{session_id}/export")
async def export_session(session_id: str):
    """
    Download the complete native Codex JSONL rollout file for a session.
    Contains every event: thread start, turns, reasoning, tool calls, agent messages, usage stats.
    """
    path = _find_session_file(session_id)
    if not path:
        raise HTTPException(status_code=404, detail=f"Session not found: {session_id}")
    return FileResponse(path, filename=f"session_{session_id}.jsonl", media_type="application/x-ndjson")


@app.delete("/sessions/{session_id}")
async def delete_session(session_id: str):
    path = _find_session_file(session_id)
    if not path:
        raise HTTPException(status_code=404, detail=f"Session not found: {session_id}")
    os.remove(path)
    return {"status": "deleted", "session_id": session_id}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=9000, log_level="info")
