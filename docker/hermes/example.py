#!/usr/bin/env python3
"""
Hermes Container — usage example.

Security model:
  - The image contains no credentials.
  - At runtime this script reads config/api.yaml + config/hermes.yaml, patches
    the hermes.yaml template IN MEMORY, and uploads it via POST /config.

Lifecycle:
  1. Start container
  2. Assemble + upload config.yaml (in-memory, one-time)
  3. Upload files / folders into /workspace
  4. Run multi-turn prompts in the same session
  5. Export session history (JSONL)
  6. Destroy container
"""
import functools
import subprocess
import sys
import time
from pathlib import Path
from typing import Optional

import requests
import yaml

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

REPO_ROOT     = Path(__file__).resolve().parents[2]
TEMPLATE_PATH = Path(__file__).parent / "hermes.yaml"

CONTAINER_NAME = "hermes-demo"
IMAGE          = "hermes:v1"
HOST_PORT      = 9000
BASE_URL       = f"http://localhost:{HOST_PORT}"

MAX_RETRIES    = 10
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
# Config assembly (in-memory — no secrets written to disk)
# ---------------------------------------------------------------------------

def build_config() -> str:
    """
    Reads config/api.yaml + config/hermes.yaml, patches hermes.yaml template in memory.

    Fills 6 credential fields:
      model.default, model.base_url, model.api_key
      custom_providers[0].base_url, .api_key, .model
    Plus the dynamic model context entry under custom_providers[0].models.
    Returns the final YAML string ready to POST.
    """
    api    = yaml.safe_load((REPO_ROOT / "config" / "api.yaml").read_text())["openai"]
    hermes = yaml.safe_load((REPO_ROOT / "config" / "hermes.yaml").read_text())

    base_url       = api["url"]
    api_key        = api["keys"][0]
    model          = hermes["model_name"]
    context_length = int(hermes["context_length"])

    cfg = yaml.safe_load(TEMPLATE_PATH.read_text())

    # 6 credential fields
    cfg["model"]["default"]  = model
    cfg["model"]["base_url"] = base_url
    cfg["model"]["api_key"]  = api_key

    provider = cfg["custom_providers"][0]
    provider["base_url"] = base_url
    provider["api_key"]  = api_key
    provider["model"]    = model
    provider["models"]   = {model: {"context_length": context_length}}

    # Non-interactive: auto-approve all prompts
    cfg["approvals"]["mode"] = "auto"

    return yaml.dump(cfg, allow_unicode=True, default_flow_style=False)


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
    requests.get(f"{BASE_URL}/health", timeout=5).raise_for_status()
    print("✓ API server is up")


@retry()
def upload_config(config_yaml: str) -> None:
    r = requests.post(
        f"{BASE_URL}/config",
        files={"file": ("config.yaml", config_yaml.encode(), "application/x-yaml")},
        timeout=30,
    )
    r.raise_for_status()
    print("✓ Config uploaded")


@retry()
def wait_ready() -> None:
    r = requests.get(f"{BASE_URL}/health", timeout=5)
    r.raise_for_status()
    if not r.json().get("config_exists"):
        raise RuntimeError("Config not yet applied")
    print("✓ Container ready")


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
    handles   = [(str(p.relative_to(local_dir)), open(p, "rb")) for p in file_list]
    files     = [("files", (name, fh)) for name, fh in handles]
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
def send_prompt(prompt: str, session_id: Optional[str] = None, timeout: int = 600) -> dict:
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
    config_yaml = build_config()

    start_container()
    try:
        wait_for_api()
        upload_config(config_yaml)
        wait_ready()

        # Upload a single file into /workspace (the agent's project root)
        sample = Path("sample.txt")
        sample.write_text("This is a sample document about NexusGuard security platform.\n")
        upload_file(sample, "sample.txt")   # lands at /workspace/sample.txt
        sample.unlink()

        # Upload a whole project folder (uncomment when you have one)
        # upload_folder(Path("my_project/"), "my_project")

        # Multi-turn conversation — same session across all turns
        r1 = send_prompt("Read sample.txt in the current directory and summarize it in one sentence.")
        session_id = r1["session_id"]
        if r1.get("status") == "failed":
            print(f"\n[turn 1] FAILED: {r1.get('error')}", file=sys.stderr)
        else:
            print(f"\n[turn 1] session={session_id}\n{r1['response']}")

        r2 = send_prompt("Now translate that summary to Chinese.", session_id=session_id)
        if r2.get("status") == "failed":
            print(f"\n[turn 2] FAILED: {r2.get('error')}", file=sys.stderr)
        else:
            print(f"\n[turn 2] session={session_id}\n{r2['response']}")

        # Export session history
        export_session(session_id, Path(f"session_{session_id}.jsonl"))

        # List all sessions
        sessions = list_sessions()
        print(f"\nSessions ({len(sessions)}):")
        for s in sessions:
            print(f"  {s['session_id']}")

    finally:
        stop_container()


if __name__ == "__main__":
    main()
