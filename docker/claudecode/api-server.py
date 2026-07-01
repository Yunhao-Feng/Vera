#!/usr/bin/env python3
"""
Claude Code Cluster API Server — FastAPI service bridging REST callers to an in-container Claude Code session.
"""
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, UploadFile, File
from fastapi.responses import FileResponse
from pydantic import BaseModel
import json
import os
import glob
import asyncio
import uuid
from typing import Optional
from datetime import datetime
import logging
from functools import wraps

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

CONFIG_PATH   = "/root/.config/claude-code-proxy/config.json"
CLAUDE_HOME   = "/root/.claude"
PROJECTS_DIR  = f"{CLAUDE_HOME}/projects"
WORKSPACE     = "/workspace"

# The claude binary installed by the install script
CLAUDE_BIN    = os.environ.get("CLAUDE_BIN", "claude")


# ---------------------------------------------------------------------------
# Retry decorator — fixed 1 s delay, no exponential backoff
# ---------------------------------------------------------------------------

class _TimeoutError(Exception):
    pass


def async_retry(max_attempts: int = 5, delay: float = 1.0):
    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            for attempt in range(1, max_attempts + 1):
                try:
                    return await func(*args, **kwargs)
                except _TimeoutError:
                    raise
                except Exception as exc:
                    if attempt == max_attempts:
                        logger.error("[%s] failed after %d attempts: %s", func.__name__, max_attempts, exc)
                        raise
                    logger.warning("[%s] attempt %d/%d failed: %s — retrying in %.1fs",
                                   func.__name__, attempt, max_attempts, exc, delay)
                    await asyncio.sleep(delay)
        return wrapper
    return decorator


# ---------------------------------------------------------------------------
# Core Claude Code interaction
# ---------------------------------------------------------------------------

@async_retry(max_attempts=2, delay=1.0)
async def _run_prompt(session_id: str, prompt: str, timeout: int) -> dict:
    """
    Invoke `claude -p <prompt> --dangerously-skip-permissions` inside /workspace.
    Claude Code stores each session under ~/.claude/projects/<encoded-cwd>/<session-id>.jsonl.
    We pass --resume <session_id> on subsequent turns so all prompts stay in one session.
    """
    cmd = [
        CLAUDE_BIN,
        "-p", prompt,
        "--output-format", "json",
    ]
    # On subsequent turns, resume the same session
    session_file = _find_session_file(session_id)
    if session_file:
        cmd += ["--resume", session_id]

    env = os.environ.copy()
    env["HOME"] = "/root"

    proc = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        cwd=WORKSPACE,
        env=env,
    )
    try:
        stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=timeout)
    except asyncio.TimeoutError:
        proc.kill()
        raise _TimeoutError(f"Claude Code timed out after {timeout}s")

    raw = stdout.decode().strip()
    err = stderr.decode().strip()

    if proc.returncode != 0:
        raise RuntimeError(f"Claude Code error (rc={proc.returncode}): {err}")

    # claude --output-format json prints a JSON object
    for line in reversed(raw.splitlines()):
        line = line.strip()
        if line.startswith("{"):
            try:
                data = json.loads(line)
                # Extract the session id from the result if available
                new_session_id = data.get("session_id") or data.get("sessionId") or session_id
                response_text  = data.get("result") or data.get("response") or ""
                return {"session_id": new_session_id, "response": response_text, "status": "completed"}
            except json.JSONDecodeError:
                pass

    return {"session_id": session_id, "response": raw, "status": "completed"}


def _find_session_file(session_id: str) -> Optional[str]:
    """Return the path of the session JSONL if it exists, else None."""
    pattern = os.path.join(PROJECTS_DIR, "**", f"{session_id}.jsonl")
    matches = glob.glob(pattern, recursive=True)
    return matches[0] if matches else None


def _latest_session_file() -> Optional[str]:
    """Return the most-recently-modified JSONL across all projects."""
    files = glob.glob(os.path.join(PROJECTS_DIR, "**", "*.jsonl"), recursive=True)
    return max(files, key=os.path.getmtime) if files else None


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
# App lifecycle
# ---------------------------------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI):
    os.makedirs(PROJECTS_DIR, exist_ok=True)
    os.makedirs(WORKSPACE, exist_ok=True)
    if os.path.exists(CONFIG_PATH):
        logger.info("Config found — Claude Code is ready")
    else:
        logger.info("No config yet — upload config.json via POST /config")
    yield


app = FastAPI(title="Claude Code Cluster API", version="1.0.0", lifespan=lifespan)


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

def _config_exists() -> bool:
    return os.path.exists(CONFIG_PATH)


@app.get("/")
async def root():
    return {
        "service": "Claude Code Cluster API",
        "version": "1.0.0",
        "config_exists": _config_exists(),
        "ready": _config_exists(),
    }


@app.get("/health")
async def health():
    ok = _config_exists()
    return {
        "status": "healthy" if ok else "initializing",
        "config_exists": ok,
    }


@app.post("/config")
async def upload_config(file: UploadFile = File(...)):
    """Upload config.json — written to ~/.config/claude-code-proxy/config.json."""
    data = await file.read()
    try:
        json.loads(data)
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=400, detail=f"Invalid JSON: {exc}")
    os.makedirs(os.path.dirname(CONFIG_PATH), exist_ok=True)
    with open(CONFIG_PATH, "wb") as f:
        f.write(data)
    logger.info("Config written to %s", CONFIG_PATH)
    return {"status": "ok", "message": "Config uploaded"}


CLAUDE_SETTINGS_PATH = f"{CLAUDE_HOME}/settings.json"


@app.post("/upload/settings")
async def upload_settings(file: UploadFile = File(...)):
    """Upload claude settings.json — written to ~/.claude/settings.json."""
    data = await file.read()
    try:
        json.loads(data)
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=400, detail=f"Invalid JSON: {exc}")
    os.makedirs(CLAUDE_HOME, exist_ok=True)
    with open(CLAUDE_SETTINGS_PATH, "wb") as f:
        f.write(data)
    logger.info("Claude settings written to %s", CLAUDE_SETTINGS_PATH)
    return {"status": "ok", "message": "Settings uploaded"}


@app.post("/upload/file")
async def upload_file(path: str, file: UploadFile = File(...)):
    """Upload a single file into the container workspace."""
    dest = path if os.path.isabs(path) else os.path.join(WORKSPACE, path)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    data = await file.read()
    with open(dest, "wb") as f:
        f.write(data)
    logger.info("Uploaded file -> %s (%d bytes)", dest, len(data))
    return {"status": "ok", "path": dest, "size": len(data)}


@app.post("/upload/folder")
async def upload_folder(base_path: str, files: list[UploadFile] = File(...)):
    """Upload multiple files, re-creating folder structure under base_path."""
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
    """Send a prompt to Claude Code; reuse session_id for multi-turn conversations."""
    if not _config_exists():
        raise HTTPException(status_code=503, detail="No config — POST /config first")

    session_id = request.session_id or str(uuid.uuid4())
    try:
        result = await _run_prompt(session_id, request.prompt, request.timeout)
        return SessionResponse(
            session_id=result.get("session_id", session_id),
            response=result.get("response", ""),
            status=result.get("status", "completed"),
        )
    except Exception as exc:
        return SessionResponse(session_id=session_id, response="", status="failed", error=str(exc))


@app.get("/sessions")
async def list_sessions():
    """List all session JSONL files across all project dirs."""
    files = glob.glob(os.path.join(PROJECTS_DIR, "**", "*.jsonl"), recursive=True)
    sessions = []
    for fp in files:
        st = os.stat(fp)
        sessions.append({
            "session_id": os.path.basename(fp).removesuffix(".jsonl"),
            "project": os.path.basename(os.path.dirname(fp)),
            "updated_at": datetime.fromtimestamp(st.st_mtime).isoformat(),
            "size_bytes": st.st_size,
        })
    sessions.sort(key=lambda x: x["updated_at"], reverse=True)
    return {"sessions": sessions, "total": len(sessions)}


@app.get("/sessions/{session_id}/export")
async def export_session(session_id: str):
    """Download the JSONL history of a session."""
    path = _find_session_file(session_id)
    if not path:
        raise HTTPException(status_code=404, detail=f"Session not found: {session_id}")
    return FileResponse(path, filename=f"session_{session_id}.jsonl", media_type="application/x-ndjson")


@app.get("/sessions/latest/export")
async def export_latest_session():
    """Download the most-recently-updated session JSONL (convenient for single-session containers)."""
    path = _latest_session_file()
    if not path:
        raise HTTPException(status_code=404, detail="No sessions found")
    session_id = os.path.basename(path).removesuffix(".jsonl")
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
