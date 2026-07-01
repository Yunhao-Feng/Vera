#!/usr/bin/env python3
"""
OpenClaw Cluster API Server — FastAPI service bridging REST callers to an in-container OpenClaw gateway.
"""
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, UploadFile, File
from fastapi.responses import FileResponse
from pydantic import BaseModel
import json
import os
import glob
import asyncio
import signal
import uuid
from typing import Optional
from datetime import datetime
import logging
from functools import wraps

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

OPENCLAW_HOME = "/root/.openclaw"
SESSIONS_DIR  = f"{OPENCLAW_HOME}/agents/main/sessions"
CONFIG_PATH   = f"{OPENCLAW_HOME}/openclaw.json"
WORKSPACE     = "/workspace"

gateway_process = None


# ---------------------------------------------------------------------------
# Retry decorator — fixed 1 s delay, no exponential backoff
# ---------------------------------------------------------------------------

def async_retry(max_attempts: int = 5, delay: float = 1.0):
    """Retry an async function up to *max_attempts* times, waiting *delay* seconds between each."""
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
# Gateway lifecycle
# ---------------------------------------------------------------------------

@async_retry(max_attempts=5, delay=1.0)
async def start_gateway():
    global gateway_process
    if gateway_process and gateway_process.returncode is None:
        return
    logger.info("Starting OpenClaw gateway …")
    gateway_process = await asyncio.create_subprocess_exec(
        "openclaw", "gateway", "--allow-unconfigured",
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    await asyncio.sleep(5)
    if gateway_process.returncode is not None:
        err = await gateway_process.stderr.read()
        gateway_process = None
        raise RuntimeError(f"Gateway exited immediately: {err.decode()}")
    logger.info("Gateway started (pid=%d)", gateway_process.pid)


async def stop_gateway():
    global gateway_process
    if not gateway_process or gateway_process.returncode is not None:
        gateway_process = None
        return
    logger.info("Stopping gateway (pid=%d) …", gateway_process.pid)
    gateway_process.send_signal(signal.SIGTERM)
    try:
        await asyncio.wait_for(gateway_process.wait(), timeout=10)
    except asyncio.TimeoutError:
        gateway_process.kill()
        await gateway_process.wait()
    gateway_process = None
    logger.info("Gateway stopped")


async def reload_gateway():
    await stop_gateway()
    await asyncio.sleep(2)
    await start_gateway()


# ---------------------------------------------------------------------------
# Core OpenClaw interaction
# ---------------------------------------------------------------------------

def _extract_response_text(data: dict) -> str:
    """
    Extract plain text from openclaw agent --json output.

    The JSON shape is:
      {"runId": "...", "status": "ok", "result": {"payloads": [{"text": "...", ...}, ...]}}

    We join all non-empty payload texts with newlines.
    Falls back to the raw dict if the expected shape is absent.
    """
    try:
        payloads = data.get("result", {}).get("payloads", [])
        if payloads:
            parts = [p.get("text", "") for p in payloads if p.get("text")]
            if parts:
                return "\n\n".join(parts)
    except Exception:
        pass
    # Fallback: already has a "response" key (shouldn't happen but safe)
    if "response" in data:
        return data["response"]
    # Last resort: dump the whole thing so at least something is recorded
    return json.dumps(data, ensure_ascii=False)


@async_retry(max_attempts=5, delay=1.0)
async def _run_prompt(session_id: str, prompt: str, timeout: int) -> dict:
    cmd = ["openclaw", "agent", "--message", prompt, "--session-id", session_id, "--json"]
    proc = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    try:
        stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=timeout)
    except asyncio.TimeoutError:
        proc.kill()
        raise RuntimeError(f"OpenClaw timed out after {timeout}s")

    if proc.returncode != 0:
        raise RuntimeError(f"OpenClaw error: {stderr.decode().strip()}")

    raw = stdout.decode().strip()

    # openclaw --json emits a single pretty-printed JSON object (multi-line).
    # Parse it as a whole first; if that fails, scan line-by-line as fallback.
    obj = None
    try:
        obj = json.loads(raw)
    except json.JSONDecodeError:
        # Fallback: scan each line for a self-contained JSON object
        for line in raw.splitlines():
            line = line.strip()
            if line.startswith("{"):
                try:
                    obj = json.loads(line)
                    break
                except json.JSONDecodeError:
                    pass

    if obj is not None:
        return {
            "response": _extract_response_text(obj),
            "status":   obj.get("status", "completed"),
        }

    # No JSON found — return raw text as response
    return {"response": raw, "status": "completed"}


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
    os.makedirs(SESSIONS_DIR, exist_ok=True)
    if os.path.exists(CONFIG_PATH):
        logger.info("Config found — starting gateway")
        try:
            await start_gateway()
        except Exception as exc:
            logger.warning("Gateway start failed: %s — call POST /reload-config after fixing config", exc)
    else:
        logger.info("No config yet — upload openclaw.json via POST /config")
    yield
    await stop_gateway()


app = FastAPI(title="OpenClaw Cluster API", version="2.0.0", lifespan=lifespan)


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

def _gateway_running() -> bool:
    return gateway_process is not None and gateway_process.returncode is None


@app.get("/")
async def root():
    return {
        "service": "OpenClaw Cluster API",
        "version": "2.0.0",
        "gateway_running": _gateway_running(),
        "config_exists": os.path.exists(CONFIG_PATH),
        "ready": _gateway_running() and os.path.exists(CONFIG_PATH),
    }


@app.get("/health")
async def health():
    ok = _gateway_running() and os.path.exists(CONFIG_PATH)
    return {
        "status": "healthy" if ok else "initializing",
        "gateway_running": _gateway_running(),
        "gateway_pid": gateway_process.pid if _gateway_running() else None,
        "config_exists": os.path.exists(CONFIG_PATH),
    }


@app.post("/config")
async def upload_config(file: UploadFile = File(...)):
    """Upload openclaw.json and reload the gateway."""
    data = await file.read()
    try:
        json.loads(data)  # validate JSON
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=400, detail=f"Invalid JSON: {exc}")
    os.makedirs(OPENCLAW_HOME, exist_ok=True)
    with open(CONFIG_PATH, "wb") as f:
        f.write(data)
    logger.info("Config written to %s", CONFIG_PATH)
    await reload_gateway()
    return {"status": "ok", "message": "Config uploaded and gateway reloaded"}


@app.post("/reload-config")
async def reload_config():
    """Reload gateway from the already-present config file."""
    if not os.path.exists(CONFIG_PATH):
        raise HTTPException(status_code=400, detail=f"No config at {CONFIG_PATH} — use POST /config to upload one")
    await reload_gateway()
    return {"status": "ok", "gateway_running": _gateway_running()}


@app.post("/upload/file")
async def upload_file(path: str, file: UploadFile = File(...)):
    """Upload a single file; relative paths land under /workspace."""
    dest = path if os.path.isabs(path) else os.path.join(WORKSPACE, path)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    data = await file.read()
    with open(dest, "wb") as f:
        f.write(data)
    logger.info("Uploaded file -> %s (%d bytes)", dest, len(data))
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
    """Send a prompt to OpenClaw and stream back the response."""
    if not _gateway_running():
        raise HTTPException(status_code=503, detail="Gateway not running — POST /reload-config first")

    session_id = request.session_id or str(uuid.uuid4())
    try:
        result = await _run_prompt(session_id, request.prompt, request.timeout)
        return SessionResponse(
            session_id=session_id,
            response=result.get("response", ""),
            status=result.get("status", "completed"),
        )
    except Exception as exc:
        return SessionResponse(session_id=session_id, response="", status="failed", error=str(exc))


@app.get("/sessions")
async def list_sessions():
    """List all sessions with metadata."""
    files = [f for f in glob.glob(os.path.join(SESSIONS_DIR, "*.jsonl"))
             if os.path.basename(f) != "sessions.json"]
    sessions = []
    for fp in files:
        st = os.stat(fp)
        sessions.append({
            "session_id": os.path.basename(fp).removesuffix(".jsonl"),
            "updated_at": datetime.fromtimestamp(st.st_mtime).isoformat(),
            "size_bytes": st.st_size,
        })
    sessions.sort(key=lambda x: x["updated_at"], reverse=True)
    return {"sessions": sessions, "total": len(sessions)}


@app.get("/sessions/{session_id}/export")
async def export_session(session_id: str):
    """Download the raw JSONL history of a session."""
    path = os.path.join(SESSIONS_DIR, f"{session_id}.jsonl")
    if not os.path.exists(path):
        raise HTTPException(status_code=404, detail=f"Session not found: {session_id}")
    return FileResponse(path, filename=f"session_{session_id}.jsonl", media_type="application/x-ndjson")


@app.delete("/sessions/{session_id}")
async def delete_session(session_id: str):
    """Delete a session history file."""
    path = os.path.join(SESSIONS_DIR, f"{session_id}.jsonl")
    if not os.path.exists(path):
        raise HTTPException(status_code=404, detail=f"Session not found: {session_id}")
    os.remove(path)
    return {"status": "deleted", "session_id": session_id}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=9000, log_level="info")
