#!/usr/bin/env python3
"""
Hermes Cluster API Server — FastAPI service bridging REST callers to an in-container Hermes session.
"""
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, UploadFile, File
from fastapi.responses import Response
from pydantic import BaseModel
import re
import os
import asyncio
import uuid
from typing import Optional
from datetime import datetime
import logging
import yaml
from functools import wraps

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

HERMES_HOME  = "/root/.hermes"
CONFIG_PATH  = f"{HERMES_HOME}/config.yaml"
WORKSPACE    = "/workspace"
HERMES_BIN   = os.environ.get("HERMES_BIN", "hermes")

# -Q output first line: "session_id: 20260610_133911_7c612e"
_SESSION_LINE_RE = re.compile(r"^session_id:\s*(\d{8}_\d{6}_[a-f0-9]+)")
# "↻ Resumed session …" meta line to strip
_META_LINE_RE    = re.compile(r"^↻ Resumed session")


# ---------------------------------------------------------------------------
# Retry decorator — fixed 1 s delay, no exponential backoff
# ---------------------------------------------------------------------------

def async_retry(max_attempts: int = 5, delay: float = 1.0):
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
                    logger.warning("[%s] attempt %d/%d failed: %s — retrying in %.1fs",
                                   func.__name__, attempt, max_attempts, exc, delay)
                    await asyncio.sleep(delay)
        return wrapper
    return decorator


# ---------------------------------------------------------------------------
# Hermes CLI helpers
# ---------------------------------------------------------------------------

async def _exec(cmd: list[str], timeout: int = 60, cwd: str = WORKSPACE) -> tuple[str, str, int]:
    env = {**os.environ, "HOME": "/root"}
    proc = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        cwd=cwd,
        env=env,
    )
    try:
        stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=timeout)
    except asyncio.TimeoutError:
        proc.kill()
        raise RuntimeError(f"Command timed out after {timeout}s: {' '.join(cmd)}")
    return stdout.decode(), stderr.decode(), proc.returncode


async def _latest_session_id() -> Optional[str]:
    """Return the most recent session ID via `hermes sessions list --limit 1`."""
    stdout, _, rc = await _exec(
        [HERMES_BIN, "sessions", "list", "--limit", "1"], cwd=HERMES_HOME
    )
    if rc != 0:
        return None
    for line in stdout.splitlines():
        if not line.strip() or "─" in line or line.strip().startswith("Title"):
            continue
        # Last whitespace-separated token is the session ID
        token = line.split()[-1]
        if re.match(r"^\d{8}_\d{6}_[a-f0-9]+$", token):
            return token
    return None


@async_retry(max_attempts=5, delay=1.0)
async def _run_prompt(session_id: Optional[str], prompt: str, timeout: int) -> dict:
    """
    First turn  : hermes chat -q <prompt> -Q --yolo --accept-hooks
                  → session ID resolved by querying `hermes sessions list` afterwards
    Subsequent  : hermes chat -q <prompt> --resume <session_id> -Q --yolo --accept-hooks
    """
    if session_id:
        cmd = [HERMES_BIN, "chat", "-q", prompt,
               "--resume", session_id, "-Q", "--yolo", "--accept-hooks"]
    else:
        cmd = [HERMES_BIN, "chat", "-q", prompt, "-Q", "--yolo", "--accept-hooks"]

    stdout, stderr, rc = await _exec(cmd, timeout=timeout)

    if rc != 0:
        raise RuntimeError(f"Hermes error (rc={rc}): {stderr.strip()}")

    # Strip known meta lines; everything else is the response
    response_lines = []
    detected_id = session_id
    for line in stdout.splitlines():
        m = _SESSION_LINE_RE.match(line.strip())
        if m:
            detected_id = detected_id or m.group(1)   # capture if not already known
        elif _META_LINE_RE.match(line.strip()):
            pass  # skip "↻ Resumed …"
        else:
            response_lines.append(line)

    # If session ID wasn't in stdout, ask hermes directly (most reliable)
    if not detected_id:
        detected_id = await _latest_session_id()

    return {
        "session_id": detected_id or str(uuid.uuid4()),
        "response":   "\n".join(response_lines).strip(),
        "status":     "completed",
    }


@async_retry(max_attempts=5, delay=1.0)
async def _list_sessions_cli() -> list[dict]:
    """Parse `hermes sessions list` output into a list of dicts."""
    stdout, _, rc = await _exec([HERMES_BIN, "sessions", "list", "--limit", "100"], cwd=HERMES_HOME)
    if rc != 0:
        return []
    sessions = []
    for line in stdout.splitlines():
        # Skip header / separator lines
        if not line.strip() or "─" in line or line.strip().startswith("Title"):
            continue
        parts = line.rsplit(None, 1)  # last token = session ID
        if len(parts) < 2:
            continue
        session_id = parts[-1].strip()
        if re.match(r"\d{8}_\d{6}_[a-f0-9]+", session_id):
            sessions.append({"session_id": session_id})
    return sessions


@async_retry(max_attempts=5, delay=1.0)
async def _export_session_cli(session_id: str) -> bytes:
    """Export a session to JSONL via `hermes sessions export - --session-id <id>`."""
    stdout, stderr, rc = await _exec(
        [HERMES_BIN, "sessions", "export", "-", "--session-id", session_id],
        timeout=30, cwd=HERMES_HOME,
    )
    if rc != 0:
        raise RuntimeError(f"Export failed: {stderr.strip()}")
    return stdout.encode()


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
    os.makedirs(WORKSPACE, exist_ok=True)
    os.makedirs(HERMES_HOME, exist_ok=True)
    if os.path.exists(CONFIG_PATH):
        logger.info("Config found — Hermes is ready")
    else:
        logger.info("No config yet — upload config.yaml via POST /config")
    yield


app = FastAPI(title="Hermes Cluster API", version="1.0.0", lifespan=lifespan)


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

def _config_exists() -> bool:
    return os.path.exists(CONFIG_PATH)


@app.get("/")
async def root():
    return {
        "service": "Hermes Cluster API",
        "version": "1.0.0",
        "config_exists": _config_exists(),
        "ready": _config_exists(),
    }


@app.get("/health")
async def health():
    ok = _config_exists()
    return {"status": "healthy" if ok else "initializing", "config_exists": ok}


@app.post("/config")
async def upload_config(file: UploadFile = File(...)):
    """Upload assembled config.yaml — written directly to ~/.hermes/config.yaml."""
    data = await file.read()
    try:
        yaml.safe_load(data)
    except yaml.YAMLError as exc:
        raise HTTPException(status_code=400, detail=f"Invalid YAML: {exc}")
    os.makedirs(HERMES_HOME, exist_ok=True)
    with open(CONFIG_PATH, "wb") as f:
        f.write(data)
    logger.info("Config written to %s", CONFIG_PATH)
    return {"status": "ok", "message": "Config uploaded"}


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
    """
    Send a prompt to Hermes.
    - First call: omit session_id → Hermes creates a new session, returns its ID.
    - Subsequent calls: pass the returned session_id → resumes the same session.
    """
    if not _config_exists():
        raise HTTPException(status_code=503, detail="No config — POST /config first")

    try:
        result = await _run_prompt(request.session_id or None, request.prompt, request.timeout)
        return SessionResponse(
            session_id=result["session_id"],
            response=result["response"],
            status=result["status"],
        )
    except Exception as exc:
        return SessionResponse(
            session_id=request.session_id or "",
            response="",
            status="failed",
            error=str(exc),
        )


@app.get("/sessions")
async def list_sessions():
    """List all sessions via `hermes sessions list`."""
    sessions = await _list_sessions_cli()
    return {"sessions": sessions, "total": len(sessions)}


@app.get("/sessions/{session_id}/export")
async def export_session(session_id: str):
    """Download the JSONL history of a session via `hermes sessions export`."""
    try:
        data = await _export_session_cli(session_id)
    except RuntimeError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    return Response(
        content=data,
        media_type="application/x-ndjson",
        headers={"Content-Disposition": f'attachment; filename="session_{session_id}.jsonl"'},
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=9000, log_level="info")
