#!/usr/bin/env python3
"""
Codex Container — usage example.

Security model:
  - The image contains only a blank config.toml template (no credentials).
  - At runtime this script reads config/api.yaml + config/codex.yaml,
    assembles the final TOML in memory, and uploads it via POST /config.
  - The API key is passed to the container as ANTCHAT_API_KEY env var —
    never baked into the image.

Lifecycle:
  1. Start container (with ANTCHAT_API_KEY env var)
  2. Build + upload config.toml (in-memory)
  3. Upload files / folders into /workspace
  4. Run multi-turn prompts in the same session
  5. Export complete session JSONL
  6. Destroy container
"""
import json
import subprocess
import sys
import time
import functools
from pathlib import Path
from typing import Optional

import requests
import yaml

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

REPO_ROOT      = Path(__file__).resolve().parents[2]
TOML_TEMPLATE  = Path(__file__).parent / "codex.toml"   # blank template, safe in git

CONTAINER_NAME = "codex-demo"
IMAGE          = "codex-cluster:v1"
HOST_PORT      = 9000
BASE_URL       = f"http://localhost:{HOST_PORT}"

MAX_RETRIES    = 10
RETRY_DELAY    = 1.0   # seconds — fixed, no exponential backoff


# ---------------------------------------------------------------------------
# Retry decorator
# ---------------------------------------------------------------------------

def retry(max_attempts: int = MAX_RETRIES, delay: float = RETRY_DELAY):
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
                    print(f"[{func.__name__}] attempt {attempt}/{max_attempts}: {exc} — retry in {delay}s")
                    time.sleep(delay)
        return wrapper
    return decorator


# ---------------------------------------------------------------------------
# Config assembly (pure in-memory — no secrets written to disk)
# ---------------------------------------------------------------------------

def build_config_toml() -> tuple[str, str]:
    """
    Read api.yaml + codex.yaml, fill the blank codex.toml template in memory.
    Returns (toml_content: str, api_key: str).
    """
    api = yaml.safe_load((REPO_ROOT / "config" / "api.yaml").read_text())["openai"]
    oc  = yaml.safe_load((REPO_ROOT / "config" / "codex.yaml").read_text())

    base_url  = api["url"]
    api_key   = api["keys"][0]
    model     = oc["model_name"]

    template  = TOML_TEMPLATE.read_text()

    # Fill in the two blanks: model and base_url
    toml = template.replace('model = ""', f'model = "{model}"') \
                   .replace('base_url = ""', f'base_url = "{base_url}"')

    return toml, api_key


# ---------------------------------------------------------------------------
# Container management
# ---------------------------------------------------------------------------

def start_container(api_key: str) -> None:
    subprocess.run(["docker", "rm", "-f", CONTAINER_NAME],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    subprocess.run([
        "docker", "run", "-d",
        "--name", CONTAINER_NAME,
        "-p", f"{HOST_PORT}:9000",
        "-e", f"ANTCHAT_API_KEY={api_key}",
        IMAGE,
    ], check=True)
    print(f"✓ Container '{CONTAINER_NAME}' started on port {HOST_PORT}")


def stop_container() -> None:
    subprocess.run(["docker", "rm", "-f", CONTAINER_NAME],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print(f"✓ Container '{CONTAINER_NAME}' removed")


# ---------------------------------------------------------------------------
# API helpers
# ---------------------------------------------------------------------------

@retry()
def wait_for_api() -> None:
    requests.get(f"{BASE_URL}/health", timeout=5).raise_for_status()
    print("✓ API server is up")


@retry()
def upload_config(toml_content: str) -> None:
    r = requests.post(
        f"{BASE_URL}/config",
        files={"file": ("config.toml", toml_content.encode(), "application/toml")},
        timeout=15,
    )
    r.raise_for_status()
    print("✓ config.toml uploaded")


@retry()
def wait_ready() -> None:
    r = requests.get(f"{BASE_URL}/health", timeout=5)
    r.raise_for_status()
    if not r.json().get("config_exists"):
        raise RuntimeError("Config not ready yet")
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
    # Assemble config in memory — no secrets written to disk
    toml_content, api_key = build_config_toml()

    start_container(api_key)
    try:
        wait_for_api()
        upload_config(toml_content)
        wait_ready()

        # Upload a single file into /workspace (the agent's project root)
        sample = Path("sample.py")
        sample.write_text("def add(a, b):\n    return a - b  # bug: should be +\n")
        upload_file(sample, "sample.py")   # lands at /workspace/sample.py
        sample.unlink()

        # Upload a whole project folder (uncomment when you have one)
        # upload_folder(Path("my_project/"), "my_project")

        # Multi-turn conversation — reuse session_id across all turns
        r1 = send_prompt("Review sample.py in the current directory and identify any bugs.")
        session_id = r1["session_id"]
        print(f"\n[turn 1] session={session_id}\n{r1['response']}")

        r2 = send_prompt("Fix the bug and show the corrected file.", session_id=session_id)
        print(f"\n[turn 2] session={session_id}\n{r2['response']}")

        # Export complete session history (queries + responses + tool calls)
        if session_id and session_id != "unknown":
            export_session(session_id, Path(f"session_{session_id}.jsonl"))
        else:
            print("⚠ No valid session_id — skipping export")

        sessions = list_sessions()
        print(f"\nSessions ({len(sessions)}):")
        for s in sessions:
            print(f"  {s['session_id']}  {s['updated_at']}  {s['size_bytes']}B")

    finally:
        stop_container()


if __name__ == "__main__":
    main()
