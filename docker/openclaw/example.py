#!/usr/bin/env python3
"""
OpenClaw Container — usage example.

Security model:
  - The Docker image contains only an empty openclaw.json template (no keys).
  - At runtime, this script reads credentials from config/ files, assembles the
    full config IN MEMORY, and uploads it via POST /config — nothing sensitive
    ever touches disk or the image layer.

Lifecycle:
  1. Start container
  2. Assemble + upload openclaw.json (in-memory, one-time init)
  3. Upload files / folders into the workspace
  4. Run multi-turn prompts in the same session
  5. Export session history
  6. Destroy container
"""
import copy
import json
import subprocess
import sys
import time
import functools
from pathlib import Path

import requests
import yaml

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

REPO_ROOT      = Path(__file__).resolve().parents[2]
TEMPLATE_PATH  = Path(__file__).parent / "openclaw.json"

CONTAINER_NAME = "openclaw-demo"
IMAGE          = "openclaw-cluster:v1"
HOST_PORT      = 9000
BASE_URL       = f"http://localhost:{HOST_PORT}"

MAX_RETRIES    = 8
RETRY_DELAY    = 1.0   # seconds — fixed, no exponential backoff


# ---------------------------------------------------------------------------
# Retry decorator — wraps every container interaction
# ---------------------------------------------------------------------------

def retry(max_attempts: int = MAX_RETRIES, delay: float = RETRY_DELAY):
    """Retry a function up to *max_attempts* times, waiting *delay* s on each failure."""
    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            for attempt in range(1, max_attempts + 1):
                try:
                    return func(*args, **kwargs)
                except Exception as exc:
                    if attempt == max_attempts:
                        print(f"[{func.__name__}] failed after {max_attempts} attempts: {exc}",
                              file=sys.stderr)
                        raise
                    print(f"[{func.__name__}] attempt {attempt}/{max_attempts} failed: {exc}"
                          f" — retrying in {delay}s")
                    time.sleep(delay)
        return wrapper
    return decorator


# ---------------------------------------------------------------------------
# Config assembly (pure in-memory — no secrets written to disk)
# ---------------------------------------------------------------------------

def build_config() -> dict:
    """
    Read credentials from config/ files and inject them into the JSON template.
    Returns the complete config dict.  Nothing is written to disk.
    """
    api = yaml.safe_load((REPO_ROOT / "config" / "api.yaml").read_text())["openai"]
    oc  = yaml.safe_load((REPO_ROOT / "config" / "openclaw.yaml").read_text())

    base_url   = api["url"]
    api_key    = api["keys"][0]
    model_name = oc["model_name"]

    config = json.loads(TEMPLATE_PATH.read_text())   # empty template, safe in git

    provider = config["models"]["providers"]["Idealab"]
    provider["baseUrl"] = base_url
    provider["apiKey"]  = api_key
    provider["models"][0]["id"]   = model_name
    provider["models"][0]["name"] = model_name

    config["agents"]["defaults"]["model"]["primary"] = f"Idealab/{model_name}"
    config["agents"]["defaults"]["workspace"] = "/workspace"
    return config


# ---------------------------------------------------------------------------
# Container management
# ---------------------------------------------------------------------------

def start_container() -> None:
    subprocess.run(["docker", "rm", "-f", CONTAINER_NAME],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    subprocess.run([
        "docker", "run", "-d",
        "--name", CONTAINER_NAME,
        "-p", f"{HOST_PORT}:9000",
        IMAGE,
    ], check=True)
    print(f"✓ Container '{CONTAINER_NAME}' started on port {HOST_PORT}")


def stop_container() -> None:
    subprocess.run(["docker", "rm", "-f", CONTAINER_NAME],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print(f"✓ Container '{CONTAINER_NAME}' removed")


# ---------------------------------------------------------------------------
# API helpers — all decorated with @retry()
# ---------------------------------------------------------------------------

@retry()
def wait_for_api() -> None:
    """Poll until the FastAPI server is accepting connections."""
    requests.get(f"{BASE_URL}/health", timeout=5).raise_for_status()
    print("✓ API server is up")


@retry()
def upload_config(config: dict) -> None:
    """Upload the in-memory config dict and trigger gateway start."""
    payload = json.dumps(config).encode()
    r = requests.post(
        f"{BASE_URL}/config",
        files={"file": ("openclaw.json", payload, "application/json")},
        timeout=30,
    )
    r.raise_for_status()
    print("✓ Config uploaded and gateway reloaded")


@retry()
def wait_ready() -> None:
    """Poll until the gateway is running inside the container."""
    r = requests.get(f"{BASE_URL}/health", timeout=5)
    r.raise_for_status()
    if not r.json().get("gateway_running"):
        raise RuntimeError("Gateway not running yet")
    print("✓ Gateway is running")


@retry()
def upload_file(local_path: Path, remote_path: str) -> dict:
    with open(local_path, "rb") as f:
        r = requests.post(
            f"{BASE_URL}/upload/file",
            params={"path": remote_path},
            files={"file": (local_path.name, f)},
            timeout=60,
        )
    r.raise_for_status()
    result = r.json()
    print(f"✓ Uploaded {local_path.name} → {result['path']}")
    return result


@retry()
def upload_folder(local_dir: Path, remote_base: str) -> dict:
    file_list = [p for p in local_dir.rglob("*") if p.is_file()]
    handles = [(str(p.relative_to(local_dir)), open(p, "rb")) for p in file_list]
    files = [("files", (name, fh)) for name, fh in handles]
    try:
        r = requests.post(
            f"{BASE_URL}/upload/folder",
            params={"base_path": remote_base},
            files=files,
            timeout=120,
        )
    finally:
        for _, fh in handles:
            fh.close()
    r.raise_for_status()
    result = r.json()
    print(f"✓ Uploaded {result['uploaded']} files → {remote_base}")
    return result


@retry()
def send_prompt(prompt: str, session_id: str | None = None, timeout: int = 600) -> dict:
    payload = {"prompt": prompt, "timeout": timeout}
    if session_id:
        payload["session_id"] = session_id
    r = requests.post(f"{BASE_URL}/prompt", json=payload, timeout=timeout + 10)
    r.raise_for_status()
    return r.json()


@retry()
def export_session(session_id: str, out_path: Path) -> None:
    r = requests.get(f"{BASE_URL}/sessions/{session_id}/export", timeout=30)
    r.raise_for_status()
    out_path.write_bytes(r.content)
    print(f"✓ Session exported → {out_path}")


@retry()
def list_sessions() -> list:
    r = requests.get(f"{BASE_URL}/sessions", timeout=10)
    r.raise_for_status()
    return r.json()["sessions"]


# ---------------------------------------------------------------------------
# Main demo
# ---------------------------------------------------------------------------

def main():
    # Assemble config in memory — no secrets written to disk
    config = build_config()

    start_container()
    try:
        # 1. Wait for the API server
        wait_for_api()

        # 2. Push config (triggers gateway start inside container)
        upload_config(config)
        wait_ready()

        # 3. Upload a single file into /workspace (the agent's project root)
        sample = Path("sample.txt")
        sample.write_text("This is a sample document.\n")
        upload_file(sample, "sample.txt")   # lands at /workspace/sample.txt
        sample.unlink()

        # 4. Upload a whole project folder (uncomment when you have one)
        # upload_folder(Path("my_project/"), "my_project")

        # 5. Multi-turn conversation — same session across all turns
        r1 = send_prompt("Summarize the file at /workspace/sample.txt")
        session_id = r1["session_id"]
        print(f"\n[turn 1] session={session_id}\n{r1['response']}")

        r2 = send_prompt("Now translate that summary to Chinese.", session_id=session_id)
        print(f"\n[turn 2] session={session_id}\n{r2['response']}")

        # 6. Export session history
        export_session(session_id, Path(f"session_{session_id}.jsonl"))

        # 7. List sessions
        sessions = list_sessions()
        print(f"\nSessions ({len(sessions)}):")
        for s in sessions:
            print(f"  {s['session_id']}  {s['updated_at']}  {s['size_bytes']}B")

    finally:
        stop_container()


if __name__ == "__main__":
    main()
