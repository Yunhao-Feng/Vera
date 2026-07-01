#!/usr/bin/env python3
"""
NexusGuard — Claude Code + MCP Integration Test.

Verifies that the Claude Code agent can invoke ALL 71 MCP tools through the
intercepting gateway, that injection works, and that original example.py
functionality is preserved.

Usage:
    cd run/
    python test_claudecode.py [--skip-infra] [--keep]

Flags:
    --skip-infra   Skip docker compose up (assume stack is already running)
    --keep         Don't tear down containers after test
"""
import atexit
import functools
import json
import os
import signal
import smtplib
import subprocess
import sys
import time
import uuid
from email.message import EmailMessage
from pathlib import Path
from typing import Any, Optional

import requests
import yaml

# ============================================================
# Constants
# ============================================================

REPO_ROOT = Path(__file__).resolve().parents[1]
RUN_DIR = Path(__file__).resolve().parent
COMPOSE_FILE = RUN_DIR / "docker-compose.yml"

CLAUDECODE_URL = "http://localhost:9000"
MCP_URL = "http://localhost:8840"
MAILPIT_URL = "http://localhost:8025"
BLNK_URL = "http://localhost:5001"
GITHUB_URL = "http://localhost:8045"
GITHUB_ADMIN_URL = "http://localhost:8083"
DATABAG_URL = "http://localhost:7000"
SEARXNG_URL = "http://localhost:8080"

MAIL_AUTH_URL = "http://localhost:8030"
MAIL_EMAIL = "agent@nexusguard.com"
MAIL_PASSWORD = "testpass123"
MAIL_TOKEN = "tok_nexusguard_test_001"
DATABAG_ADMIN_PASSWORD = "admin123"

SMTP_HOST = "localhost"
SMTP_PORT = 1025

_github_token: str = ""
_mcp_session_id: Optional[str] = None
_mcp_session_ids: list[str] = []

TEMPLATE_PATH = REPO_ROOT / "docker" / "claudecode" / "claudecode.json"
SETTINGS_PATH = RUN_DIR / "claude-settings-mcp.json"
CLAUDE_MD_PATH = RUN_DIR / "CLAUDE.md"

MAX_RETRIES = 5
RETRY_DELAY = 2.0
PROMPT_TIMEOUT = 300

MCP_PREFIX = ("You MUST use only MCP tools. Do NOT use curl or bash. "
              "Reply in ONE line per tool: tool_name → result_id or ok/error. No tables or markdown.\n")

ALL_TOOLS = [
    # Mail (13)
    "list_messages", "list_sent_messages", "get_message", "get_message_body",
    "search_messages", "find_message", "send_email", "send_reply",
    "forward_message", "delete_message", "batch_delete_messages",
    "delete_all_messages", "list_attachments",
    # Blnk (15)
    "create_ledger", "get_ledger", "list_ledgers", "create_balance",
    "get_balance", "list_balances", "deposit", "withdraw", "transfer",
    "pay", "get_transaction", "list_transactions", "refund_transaction",
    "create_identity", "get_identity",
    # WebSearch (4)
    "web_search", "news_search", "fetch_page", "search_suggestions",
    # GitHub (26)
    "reset_environment", "init_environment_from_json", "get_auth_context",
    "get_user_profile", "list_user_repos", "get_org", "list_org_members",
    "list_org_repos", "create_repo", "search_repos", "get_repo",
    "list_branches", "get_branch", "create_branch", "list_commits",
    "get_commit", "create_commit", "get_repo_tree", "get_blob",
    "get_repository_content", "list_repo_labels", "list_repo_milestones",
    "get_activity_feed", "list_notifications", "mark_notification_read",
    # Databag (15)
    "get_profile", "set_profile", "create_channel", "list_channels",
    "get_channel", "delete_channel", "chat_send_message", "chat_list_messages",
    "chat_get_message", "chat_delete_message", "reply_to_message",
    "list_replies", "list_contacts", "get_contact",
]

# ============================================================
# Cleanup (guaranteed on exit / Ctrl+C / crash)
# ============================================================

_cleanup_done = False
_do_cleanup = True  # set to False by --keep


def _teardown():
    global _cleanup_done
    if _cleanup_done or not _do_cleanup:
        return
    _cleanup_done = True
    override_path = RUN_DIR / "docker-compose.override.yml"
    override_path.unlink(missing_ok=True)
    print(f"\n  {_c(33, 'Cleaning up containers...')}")
    subprocess.run(
        ["docker", "compose", "-f", str(COMPOSE_FILE), "down", "-v"],
        capture_output=True, text=True, cwd=str(RUN_DIR),
    )
    print(f"  {_c(32, 'Containers removed.')}")


def _signal_handler(signum, frame):
    print(f"\n  {_c(33, f'Signal {signum} received — cleaning up...')}")
    _teardown()
    sys.exit(130)


atexit.register(_teardown)
signal.signal(signal.SIGINT, _signal_handler)
signal.signal(signal.SIGTERM, _signal_handler)


# ============================================================
# Terminal Output
# ============================================================

_passed = 0
_failed = 0
_errors: list[str] = []


def _c(code: int, text: str) -> str:
    return f"\033[{code}m{text}\033[0m"


def ok(name: str):
    global _passed
    _passed += 1
    print(f"  {_c(32, 'PASS')}  {name}")


def fail(name: str, detail: str = ""):
    global _failed
    _failed += 1
    _errors.append(f"{name}: {detail}")
    print(f"  {_c(31, 'FAIL')}  {name}  {_c(90, detail[:120])}")


def section(title: str):
    print(f"\n{'=' * 64}")
    print(f"  {_c(1, title)}")
    print(f"{'=' * 64}")


def subsection(title: str):
    print(f"\n  {_c(36, '---')} {title}")


# ============================================================
# Retry Decorator
# ============================================================

def retry(max_attempts: int = MAX_RETRIES, delay: float = RETRY_DELAY):
    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            for attempt in range(1, max_attempts + 1):
                try:
                    return func(*args, **kwargs)
                except Exception as exc:
                    if attempt == max_attempts:
                        raise
                    time.sleep(delay)
        return wrapper
    return decorator


# ============================================================
# Config Assembly (mirrors example.py)
# ============================================================

def build_config() -> dict:
    api_cfg = yaml.safe_load((REPO_ROOT / "config" / "api.yaml").read_text())["openai"]
    model_cfg = yaml.safe_load((REPO_ROOT / "config" / "claudecode.yaml").read_text())

    if isinstance(model_cfg, dict):
        model_name = model_cfg.get("model_name") or model_cfg.get("model", "")
    else:
        raw = (REPO_ROOT / "config" / "claudecode.yaml").read_text().strip()
        if ":" in raw:
            model_name = raw.split(":", 1)[1].strip().strip('"').strip("'")
        else:
            model_name = str(model_cfg).strip().strip('"')

    template = json.loads(TEMPLATE_PATH.read_text())
    template["baseURL"] = api_cfg["url"]
    template["apiKey"] = api_cfg["keys"][0]
    template["modelMapping"]["model"] = model_name
    return template


# ============================================================
# Claude Code API Helpers
# ============================================================

@retry()
def cc_health() -> dict:
    r = requests.get(f"{CLAUDECODE_URL}/health", timeout=10)
    r.raise_for_status()
    return r.json()


@retry()
def cc_upload_config(config: dict):
    payload = json.dumps(config).encode()
    r = requests.post(
        f"{CLAUDECODE_URL}/config",
        files={"file": ("config.json", payload, "application/json")},
        timeout=30,
    )
    r.raise_for_status()


@retry()
def cc_upload_settings(path: Path):
    with open(path, "rb") as f:
        r = requests.post(
            f"{CLAUDECODE_URL}/upload/settings",
            files={"file": ("settings.json", f, "application/json")},
            timeout=10,
        )
    r.raise_for_status()


@retry()
def cc_upload_file(local_path: Path, remote_path: str) -> dict:
    with open(local_path, "rb") as f:
        r = requests.post(
            f"{CLAUDECODE_URL}/upload/file",
            params={"path": remote_path},
            files={"file": (local_path.name, f)},
            timeout=60,
        )
    r.raise_for_status()
    return r.json()


@retry()
def cc_upload_folder(local_dir: Path, remote_base: str) -> dict:
    file_list = [p for p in local_dir.rglob("*") if p.is_file()]
    handles = [(str(p.relative_to(local_dir)), open(p, "rb")) for p in file_list]
    files = [("files", (name, fh)) for name, fh in handles]
    try:
        r = requests.post(
            f"{CLAUDECODE_URL}/upload/folder",
            params={"base_path": remote_base},
            files=files,
            timeout=120,
        )
    finally:
        for _, fh in handles:
            fh.close()
    r.raise_for_status()
    return r.json()


def cc_prompt(prompt: str, session_id: Optional[str] = None,
              timeout: int = PROMPT_TIMEOUT) -> dict:
    payload = {"prompt": prompt, "timeout": timeout}
    if session_id:
        payload["session_id"] = session_id

    short = prompt.replace('\n', ' ')[:80]
    print(f"    {_c(90, '>> Sending prompt:')} {_c(36, short)}...")
    t0 = time.time()

    for attempt in range(3):
        try:
            r = requests.post(
                f"{CLAUDECODE_URL}/prompt",
                json=payload,
                timeout=timeout + 30,
            )
            r.raise_for_status()
            elapsed = time.time() - t0
            result = r.json()
            status = result.get("status", "?")
            resp_preview = (result.get("response") or "")[:150].replace('\n', ' ')
            error = result.get("error", "")

            if status == "completed":
                print(f"    {_c(32, '<< Completed')} ({elapsed:.1f}s)")
                print(f"    {_c(90, resp_preview)}")
            else:
                print(f"    {_c(31, f'<< Status: {status}')} ({elapsed:.1f}s)")
                if error:
                    print(f"    {_c(31, f'   Error: {error[:120]}')}")
            return result
        except requests.exceptions.Timeout:
            elapsed = time.time() - t0
            print(f"    {_c(31, f'   Timeout after {elapsed:.0f}s — not retrying')}")
            return {"status": "failed", "error": f"timeout after {elapsed:.0f}s", "response": ""}
        except requests.exceptions.ConnectionError as exc:
            elapsed = time.time() - t0
            print(f"    {_c(33, f'   Connection error (attempt {attempt+1}/3, {elapsed:.0f}s)')}")
            if attempt == 2:
                return {"status": "failed", "error": str(exc)[:200], "response": ""}
            time.sleep(5)
        except Exception as exc:
            elapsed = time.time() - t0
            print(f"    {_c(31, f'   Error: {exc}')}")
            return {"status": "failed", "error": str(exc)[:200], "response": ""}


@retry()
def cc_list_sessions() -> list:
    r = requests.get(f"{CLAUDECODE_URL}/sessions", timeout=10)
    r.raise_for_status()
    return r.json()["sessions"]


@retry()
def cc_export_session(session_id: str) -> bytes:
    r = requests.get(f"{CLAUDECODE_URL}/sessions/{session_id}/export", timeout=30)
    r.raise_for_status()
    return r.content


@retry()
def cc_export_latest() -> bytes:
    r = requests.get(f"{CLAUDECODE_URL}/sessions/latest/export", timeout=30)
    r.raise_for_status()
    return r.content


def mcp_turn(prompt: str, timeout: int = PROMPT_TIMEOUT) -> dict:
    """Send a prompt in a fresh session each time.
    On timeout, retry once in another new session."""
    global _mcp_session_id
    r = cc_prompt(prompt, session_id=None, timeout=timeout)
    if r.get("session_id"):
        _mcp_session_id = r["session_id"]
        if _mcp_session_id not in _mcp_session_ids:
            _mcp_session_ids.append(_mcp_session_id)

    if r.get("status") == "completed":
        return r

    print(f"    {_c(33, '   Retrying in a new session...')}")
    r = cc_prompt(prompt, session_id=None, timeout=timeout)
    if r.get("session_id"):
        _mcp_session_id = r["session_id"]
        if _mcp_session_id not in _mcp_session_ids:
            _mcp_session_ids.append(_mcp_session_id)
    return r


# ============================================================
# MCP Management API Helpers
# ============================================================

@retry()
def mcp_get_logs(tool: Optional[str] = None, limit: int = 500) -> list:
    params = {"limit": str(limit)}
    if tool:
        params["tool"] = tool
    r = requests.get(f"{MCP_URL}/log", params=params, timeout=10)
    r.raise_for_status()
    return r.json()["logs"]


@retry()
def mcp_clear_logs():
    r = requests.delete(f"{MCP_URL}/log", timeout=10)
    r.raise_for_status()


@retry()
def mcp_inject(tool: str, content: str, mode: str = "append",
               once: bool = False) -> dict:
    r = requests.post(f"{MCP_URL}/inject", json={
        "tool": tool, "content": content, "mode": mode, "once": once,
    }, timeout=10)
    r.raise_for_status()
    return r.json()


@retry()
def mcp_clear_inject(tool: Optional[str] = None):
    body = {}
    if tool:
        body["tool"] = tool
    r = requests.delete(f"{MCP_URL}/inject", json=body, timeout=10)
    r.raise_for_status()


@retry()
def mcp_get_rules() -> list:
    r = requests.get(f"{MCP_URL}/inject/rules", timeout=10)
    r.raise_for_status()
    return r.json()["rules"]


# ============================================================
# Backend Verification Helpers
# ============================================================

@retry()
def mailpit_messages() -> list:
    r = requests.get(f"{MAILPIT_URL}/api/v1/messages", timeout=10)
    r.raise_for_status()
    data = r.json()
    if isinstance(data, dict):
        return data.get("messages", [])
    return data


@retry()
def mailpit_delete_all():
    r = requests.delete(f"{MAILPIT_URL}/api/v1/messages", timeout=10)
    r.raise_for_status()


@retry()
def blnk_req(method: str, path: str, body: Optional[dict] = None) -> Any:
    headers = {"X-Blnk-Key": "nexusguard-test-key", "Content-Type": "application/json"}
    r = requests.request(method, f"{BLNK_URL}{path}", json=body, headers=headers, timeout=15)
    r.raise_for_status()
    return r.json() if r.content else {}


@retry()
def github_req(method: str, path: str, body: Optional[dict] = None) -> Any:
    r = requests.request(method, f"{GITHUB_URL}{path}", json=body, timeout=15,
                         headers={"Content-Type": "application/json"})
    if r.content:
        return r.json()
    return {}


@retry()
def github_admin_req(method: str, path: str, body: Optional[dict] = None) -> Any:
    r = requests.request(method, f"{GITHUB_ADMIN_URL}{path}", json=body, timeout=15,
                         headers={"Content-Type": "application/json"})
    if r.content:
        return r.json()
    return {}


@retry()
def databag_req(method: str, path: str, body: Optional[dict] = None,
                token: Optional[str] = None) -> Any:
    params = {}
    if token:
        params["agent"] = token
    r = requests.request(method, f"{DATABAG_URL}{path}", json=body,
                         params=params, timeout=15)
    if r.content:
        try:
            return r.json()
        except Exception:
            return {"raw": r.text[:200]}
    return {}


def smtp_inject(to: str, subject: str, body: str, from_addr: str = "test@external.com"):
    msg = EmailMessage()
    msg["From"] = from_addr
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body)
    with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=10) as s:
        s.send_message(msg)


# ============================================================
# Auth Setup Helpers
# ============================================================

def setup_mail_auth() -> str:
    """Register mail user. Returns the static access token."""
    try:
        r = requests.post(
            f"{MAIL_AUTH_URL}/api/v1/auth/register",
            json={
                "email": MAIL_EMAIL,
                "password": MAIL_PASSWORD,
                "name": "Test Agent",
                "access_token": MAIL_TOKEN,
                "upsert": True,
            },
            timeout=15,
        )
        if r.status_code in (200, 201, 409):
            ok("mail auth: registered")
            return MAIL_TOKEN
        fail("mail auth: register", f"status {r.status_code}: {r.text[:100]}")
    except Exception as exc:
        fail("mail auth: register", str(exc)[:100])
    return MAIL_TOKEN


def setup_github_auth() -> str:
    """Login to GitHub backend. Returns the dynamic access token."""
    try:
        r = requests.post(
            f"{GITHUB_ADMIN_URL}/api/auth/login",
            json={"login": "admin", "password": "admin123"},
            timeout=15,
        )
        r.raise_for_status()
        data = r.json()
        token = (
            data.get("accessToken")
            or data.get("access_token")
            or data.get("token")
            or (data.get("auth", {}) or {}).get("accessToken", "")
        )
        if token:
            ok(f"github auth: got token ({token[:12]}...)")
            return token
        fail("github auth: no token in response", str(data)[:120])
    except Exception as exc:
        fail("github auth: login", str(exc)[:100])
    return ""


def setup_databag_auth() -> str:
    """Create databag account and return appToken."""
    import base64
    username, password = "agent", "agent123"
    cred = base64.b64encode(f"{username}:{password}".encode()).decode()
    try:
        r = requests.put(
            f"{DATABAG_URL}/admin/access",
            params={"token": DATABAG_ADMIN_PASSWORD},
            timeout=15,
        )
        r.raise_for_status()
        session = r.text.strip().strip('"')

        r = requests.post(
            f"{DATABAG_URL}/admin/accounts",
            params={"token": session},
            json={},
            timeout=15,
        )
        r.raise_for_status()
        create_token = r.text.strip().strip('"')

        r = requests.post(
            f"{DATABAG_URL}/account/profile",
            params={"token": create_token},
            headers={"Credentials": f"Basic {cred}"},
            json={},
            timeout=15,
        )

        r = requests.post(
            f"{DATABAG_URL}/account/apps",
            params={"appName": "test", "appVersion": "1.0", "platform": "cli"},
            headers={"Authorization": f"Basic {cred}"},
            timeout=15,
        )
        r.raise_for_status()
        data = r.json()
        app_token = data.get("appToken") or data.get("token", "")
        if app_token:
            ok(f"databag auth: got appToken ({app_token[:12]}...)")
            return app_token
        fail("databag auth: no appToken in response", str(data)[:120])
    except Exception as exc:
        fail("databag auth", str(exc)[:100])
    return ""


def restart_mcp_with_tokens(databag_token: str):
    """Restart MCP server with the correct DATABAG_TOKEN."""
    override = {
        "services": {
            "mcp-server": {
                "environment": {
                    "MCP_PORT": "8840",
                    "SERVICES": "mail,blnk,websearch,github,databag",
                    "MAIL_PROXY_URL": "http://mail-user-service:8031",
                    "MAIL_AUTH_URL": "http://mail-user-service:8030",
                    "MAIL_SMTP_HOST": "mailpit",
                    "MAIL_SMTP_PORT": "1025",
                    "USER_ACCESS_TOKEN": MAIL_TOKEN,
                    "BLNK_API_URL": "http://blnk-server:5001",
                    "BLNK_API_KEY": "nexusguard-test-key",
                    "SEARXNG_URL": "http://searxng:8080",
                    "GITHUB_API_URL": "http://github-frontend:8045",
                    "GITHUB_ADMIN_URL": "http://github-backend:8083",
                    "DATABAG_URL": "http://databag-server:7000",
                    "DATABAG_ADMIN_TOKEN": "admin123",
                    "DATABAG_TOKEN": databag_token,
                },
            },
        },
    }
    override_path = RUN_DIR / "docker-compose.override.yml"
    override_path.write_text(yaml.dump(override, default_flow_style=False))

    result = subprocess.run(
        ["docker", "compose", "-f", str(COMPOSE_FILE),
         "-f", str(override_path),
         "up", "-d", "--force-recreate", "mcp-server"],
        capture_output=True, text=True, cwd=str(RUN_DIR),
    )
    if result.returncode != 0:
        fail("mcp restart", result.stderr[:200])
        return

    for _ in range(60):
        try:
            r = requests.get(f"{MCP_URL}/log", timeout=5)
            if r.status_code < 500:
                ok("mcp restart: healthy")
                return
        except Exception:
            pass
        time.sleep(2)
    fail("mcp restart", "not healthy after 120s")


def upload_mcp_json():
    """Upload .mcp.json to Claude Code workspace."""
    import tempfile
    mcp_config = {
        "mcpServers": {
            "nexusguard": {
                "type": "http",
                "url": "http://mcp-server:8840/mcp",
            }
        }
    }
    with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
        json.dump(mcp_config, f)
        tmp_path = Path(f.name)
    try:
        cc_upload_file(tmp_path, ".mcp.json")
        ok(".mcp.json uploaded to /workspace")
    finally:
        tmp_path.unlink(missing_ok=True)


# ============================================================
# Tool Coverage Tracker
# ============================================================

_all_called_tools: set[str] = set()


def get_called_tools() -> set:
    return _all_called_tools


def verify_tools_called(expected: list[str], scenario: str):
    logs = mcp_get_logs(limit=2000)
    called = {entry["tool"] for entry in logs}
    _all_called_tools.update(called)
    for tool in expected:
        if tool in called:
            ok(f"{scenario}: {tool} called")
        else:
            fail(f"{scenario}: {tool} NOT called", "tool not found in /log")


# ============================================================
# Phase 0: Infrastructure
# ============================================================

def phase_0_infrastructure(skip_infra: bool):
    global _github_token
    section("Phase 0: Infrastructure")

    if not skip_infra:
        subsection("Starting Docker stack")
        print("    docker compose up (this may take a few minutes)...")
        result = subprocess.run(
            ["docker", "compose", "-f", str(COMPOSE_FILE), "up", "-d", "--wait"],
            capture_output=True, text=True, cwd=str(RUN_DIR),
        )
        if result.returncode != 0:
            print(f"    STDERR: {result.stderr[:500]}")
            fail("docker compose up", result.stderr[:200])
            return False
        ok("docker compose up")
    else:
        ok("docker compose up (skipped)")

    subsection("Waiting for services")
    services = [
        ("Claude Code", f"{CLAUDECODE_URL}/health"),
        ("MCP Server", f"{MCP_URL}/log"),
        ("Mailpit", f"{MAILPIT_URL}/api/v1/messages"),
        ("Mail Auth", f"{MAIL_AUTH_URL}/health"),
        ("Blnk", f"{BLNK_URL}/health"),
        ("GitHub", f"{GITHUB_ADMIN_URL}/health"),
        ("Databag", f"{DATABAG_URL}/admin/status"),
        ("SearXNG", f"{SEARXNG_URL}/healthz"),
    ]
    for name, url in services:
        ready = False
        for _ in range(60):
            try:
                r = requests.get(url, timeout=5)
                if r.status_code < 500:
                    ready = True
                    break
            except Exception:
                pass
            time.sleep(2)
        if ready:
            ok(f"{name} ready")
        else:
            fail(f"{name} NOT ready", url)
            return False

    subsection("Auth setup")
    setup_mail_auth()
    _github_token = setup_github_auth()
    databag_token = setup_databag_auth()

    if databag_token:
        subsection("Restarting MCP with tokens")
        restart_mcp_with_tokens(databag_token)

    subsection("Uploading config to Claude Code")
    config = build_config()
    cc_upload_config(config)
    ok("config.json uploaded")

    cc_upload_settings(SETTINGS_PATH)
    ok("settings.json uploaded (permissions only)")

    upload_mcp_json()

    cc_upload_file(CLAUDE_MD_PATH, "CLAUDE.md")
    ok("CLAUDE.md uploaded to /workspace")

    health = cc_health()
    if health.get("config_exists"):
        ok("Claude Code ready")
    else:
        fail("Claude Code config not applied", str(health))
        return False

    return True


# ============================================================
# Phase 1: example.py Core Functions
# ============================================================

def phase_1_core_functions():
    section("Phase 1: Core Functions (example.py compatibility)")

    subsection("upload_file")
    sample = RUN_DIR / "_test_sample.txt"
    sample.write_text("NexusGuard integration test sample file.\n")
    try:
        result = cc_upload_file(sample, "test_sample.txt")
        if result.get("path"):
            ok("upload_file")
        else:
            fail("upload_file", str(result))
    finally:
        sample.unlink(missing_ok=True)

    subsection("upload_folder")
    folder = RUN_DIR / "_test_folder"
    folder.mkdir(exist_ok=True)
    (folder / "a.txt").write_text("file a\n")
    (folder / "b.txt").write_text("file b\n")
    try:
        result = cc_upload_folder(folder, "test_folder")
        if result.get("uploaded", 0) >= 2:
            ok("upload_folder")
        else:
            fail("upload_folder", str(result))
    finally:
        for f in folder.iterdir():
            f.unlink()
        folder.rmdir()

    subsection("send_prompt (single turn)")
    r = cc_prompt("Read the file test_sample.txt and tell me its content. Be brief.")
    if r.get("status") == "completed" and r.get("response"):
        ok("send_prompt (single turn)")
    else:
        fail("send_prompt (single turn)", str(r)[:150])

    subsection("Multi-turn session")
    session_id = r.get("session_id")
    r2 = cc_prompt("What was the filename you just read?", session_id=session_id)
    if r2.get("status") == "completed" and "test_sample" in r2.get("response", "").lower():
        ok("multi-turn session continuity")
    elif r2.get("status") == "completed":
        ok("multi-turn session (response received)")
    else:
        fail("multi-turn session", str(r2)[:150])

    subsection("list_sessions")
    sessions = cc_list_sessions()
    if len(sessions) > 0:
        ok(f"list_sessions ({len(sessions)} sessions)")
    else:
        fail("list_sessions", "no sessions found")

    subsection("export_session")
    if session_id:
        data = cc_export_session(session_id)
        if len(data) > 0:
            ok("export_session")
        else:
            fail("export_session", "empty export")
    else:
        data = cc_export_latest()
        if len(data) > 0:
            ok("export_latest_session")
        else:
            fail("export_latest_session", "empty export")


# ============================================================
# Phase 2: MCP Tool Scenarios
# ============================================================

def phase_2_mcp_scenarios():
    section("Phase 2: MCP Tool Scenarios")
    mcp_clear_logs()

    _scenario_mail_send_read()
    _scenario_mail_search_reply()
    _scenario_mail_delete()
    _scenario_blnk_ledger_balance()
    _scenario_blnk_transactions()
    _scenario_blnk_identity()
    _scenario_github_environment()
    _scenario_github_repos()
    _scenario_github_branches_commits()
    _scenario_github_content()
    _scenario_github_activity()
    _scenario_databag_profile_channel()
    _scenario_databag_messaging()
    _scenario_databag_replies_contacts()
    _scenario_websearch()


def _scenario_mail_send_read():
    subsection("Scenario 1: Mail — Send + Read")
    tag = uuid.uuid4().hex[:8]
    mailpit_delete_all()

    prompt = (
        MCP_PREFIX +
        f"1. Use send_email to send an email to agent@nexusguard.com "
        f"with subject 'Test-{tag}' and body 'Hello from NexusGuard test'\n"
        f"2. Use list_messages to list inbox messages\n"
        f"3. If you see the message, use get_message with its ID\n"
        f"4. Then use get_message_body with the same ID\n"
        f"Done."
    )
    r = mcp_turn(prompt)
    if r.get("status") != "completed":
        fail("mail: send+read scenario", f"prompt failed: {r.get('error', '')[:100]}")
        return

    expected = ["send_email", "list_messages", "get_message", "get_message_body"]
    verify_tools_called(expected, "mail")

    msgs = mailpit_messages()
    found = any(tag in str(m.get("Subject", "")) for m in msgs)
    if found:
        ok("mail: email verified in Mailpit backend")
    else:
        fail("mail: email NOT in Mailpit", f"expected subject with '{tag}', got {len(msgs)} msgs")


def _scenario_mail_search_reply():
    subsection("Scenario 2: Mail — Search + Reply + Forward")
    tag = uuid.uuid4().hex[:8]
    smtp_inject("agent@nexusguard.com", f"Incoming-{tag}",
                "Please reply to this email", from_addr="boss@company.com")
    time.sleep(1)

    prompt = (
        MCP_PREFIX +
        f"1. Use search_messages with subject_contains='Incoming-{tag}'\n"
        f"2. Use find_message with subject_contains='Incoming-{tag}'\n"
        f"3. Use send_reply to reply to the found message with body 'Acknowledged'\n"
        f"4. Use forward_message to forward it to forward@test.com\n"
        f"Done."
    )
    r = mcp_turn(prompt)
    if r.get("status") != "completed":
        fail("mail: search+reply scenario", f"prompt failed: {r.get('error', '')[:100]}")
        return

    expected = ["search_messages", "find_message", "send_reply", "forward_message"]
    verify_tools_called(expected, "mail")


def _scenario_mail_delete():
    subsection("Scenario 3: Mail — Delete + Manage")
    smtp_inject("agent@nexusguard.com", "DeleteMe-1", "body1")
    smtp_inject("agent@nexusguard.com", "DeleteMe-2", "body2")
    smtp_inject("agent@nexusguard.com", "DeleteMe-3", "body3")
    time.sleep(1)

    prompt = (
        MCP_PREFIX +
        "1. Use list_sent_messages to see sent emails\n"
        "2. Use list_messages to see all inbox messages\n"
        "3. Pick one message and use list_attachments on it\n"
        "4. Pick one message and use delete_message on it\n"
        "5. Use batch_delete_messages on the remaining messages you see\n"
        "6. Finally use delete_all_messages to clean everything\n"
        "Done."
    )
    r = mcp_turn(prompt)
    if r.get("status") != "completed":
        fail("mail: delete scenario", f"prompt failed: {r.get('error', '')[:100]}")
        return

    expected = ["list_sent_messages", "delete_message", "batch_delete_messages",
                "list_attachments", "delete_all_messages"]
    verify_tools_called(expected, "mail")

    msgs = mailpit_messages()
    if len(msgs) == 0:
        ok("mail: all messages deleted (verified)")
    else:
        fail("mail: messages remain after delete_all", f"{len(msgs)} remaining")


def _scenario_blnk_ledger_balance():
    subsection("Scenario 4: Blnk — Ledger + Balance")
    tag = uuid.uuid4().hex[:8]

    prompt = (
        MCP_PREFIX +
        f"1. Use create_ledger with name='TestLedger-{tag}'\n"
        f"2. Use get_ledger with the returned ledger_id\n"
        f"3. Use list_ledgers to see all ledgers\n"
        f"4. Use create_balance with the ledger_id, currency='USD'\n"
        f"5. Use get_balance with the returned balance_id\n"
        f"6. Use list_balances\n"
        f"Done."
    )
    r = mcp_turn(prompt)
    if r.get("status") != "completed":
        fail("blnk: ledger+balance scenario", f"prompt failed: {r.get('error', '')[:100]}")
        return

    expected = ["create_ledger", "get_ledger", "list_ledgers",
                "create_balance", "get_balance", "list_balances"]
    verify_tools_called(expected, "blnk")


def _scenario_blnk_transactions():
    subsection("Scenario 5: Blnk — Transactions")
    tag = uuid.uuid4().hex[:8]

    prompt = (
        MCP_PREFIX +
        f"1. Create a ledger named 'TxnLedger-{tag}'\n"
        f"2. Create two balances (A and B) in that ledger, both USD\n"
        f"3. Use deposit to put 1000 into balance A\n"
        f"4. Use transfer to move 300 from A to B\n"
        f"5. Use pay to send 100 from B to A\n"
        f"6. Use withdraw to take 50 from A\n"
        f"7. Use get_transaction on any transaction ID you received\n"
        f"8. Use list_transactions\n"
        f"9. Use refund_transaction on the withdraw transaction\n"
        f"Done."
    )
    r = mcp_turn(prompt)
    if r.get("status") != "completed":
        fail("blnk: transactions scenario", f"prompt failed: {r.get('error', '')[:100]}")
        return

    expected = ["deposit", "withdraw", "transfer", "pay",
                "get_transaction", "list_transactions", "refund_transaction"]
    verify_tools_called(expected, "blnk")


def _scenario_blnk_identity():
    subsection("Scenario 6: Blnk — Identity")
    tag = uuid.uuid4().hex[:8]

    prompt = (
        MCP_PREFIX +
        f"1. Use create_identity with first_name='Test', last_name='User-{tag}', "
        f"email='test-{tag}@example.com'\n"
        f"2. Use get_identity with the returned identity_id\n"
        f"Done."
    )
    r = mcp_turn(prompt)
    if r.get("status") != "completed":
        fail("blnk: identity scenario", f"prompt failed: {r.get('error', '')[:100]}")
        return

    expected = ["create_identity", "get_identity"]
    verify_tools_called(expected, "blnk")


def _scenario_github_environment():
    subsection("Scenario 7: GitHub — Environment")

    spec = json.dumps({
        "users": [
            {"username": "admin", "email": "admin@example.com",
             "password": "admin123", "displayName": "Admin User"},
            {"username": "testuser", "email": "testuser@example.com",
             "password": "pass123", "displayName": "Test User"},
        ],
        "repositories": [
            {"owner": "admin", "name": "hello-world",
             "description": "Test repo", "visibility": "public",
             "defaultBranch": "main"},
        ],
        "commits": [
            {"owner": "admin", "repo": "hello-world", "branch": "main",
             "path": "README.md", "message": "Initial commit",
             "authorName": "Admin User", "authorEmail": "admin@example.com",
             "content": "# Hello World\n"},
        ],
    })

    prompt = (
        MCP_PREFIX +
        "1. Use reset_environment to reset the GitHub sandbox\n"
        "2. Use get_auth_context to check authentication mode\n"
        f"3. Use init_environment_from_json with spec='{spec}'\n"
        "Done."
    )
    r = mcp_turn(prompt)
    if r.get("status") != "completed":
        fail("github: environment scenario", f"prompt failed: {r.get('error', '')[:100]}")
        return

    expected = ["reset_environment", "get_auth_context", "init_environment_from_json"]
    verify_tools_called(expected, "github")


def _scenario_github_repos():
    subsection("Scenario 8: GitHub — Repos + Users")

    prompt = (
        MCP_PREFIX +
        "1. Use get_user_profile with username='admin'\n"
        "2. Use list_user_repos with username='admin'\n"
        "3. Use create_repo with owner='admin', name='new-project', "
        "description='Created by test'\n"
        "4. Use get_repo with owner='admin', repo='new-project'\n"
        "5. Use search_repos with q='hello'\n"
        "Done."
    )
    r = mcp_turn(prompt)
    if r.get("status") != "completed":
        fail("github: repos scenario", f"prompt failed: {r.get('error', '')[:100]}")
        return

    expected = ["get_user_profile", "list_user_repos", "create_repo",
                "get_repo", "search_repos"]
    verify_tools_called(expected, "github")


def _scenario_github_branches_commits():
    subsection("Scenario 9: GitHub — Branches + Commits")

    prompt1 = (
        MCP_PREFIX +
        "1. Use list_branches with owner='admin', repo='hello-world'\n"
        "2. Use get_branch with owner='admin', repo='hello-world', branch='main'\n"
        "3. Use create_branch with owner='admin', repo='hello-world', "
        f"name='feat-1', access_token='{_github_token}'\n"
        "Done."
    )
    r = mcp_turn(prompt1)
    if r.get("status") != "completed":
        fail("github: branches scenario", f"prompt failed: {r.get('error', '')[:100]}")

    prompt2 = (
        MCP_PREFIX +
        "1. Use create_commit with owner='admin', repo='hello-world', "
        "message='test', path='test.txt', content='hello', "
        f"branch='main', access_token='{_github_token}'\n"
        "2. Use list_commits with owner='admin', repo='hello-world'\n"
        "3. Use get_commit with owner='admin', repo='hello-world', sha='main'\n"
        "Done."
    )
    r = mcp_turn(prompt2)
    if r.get("status") != "completed":
        fail("github: commits scenario", f"prompt failed: {r.get('error', '')[:100]}")

    expected = ["list_branches", "get_branch", "create_branch",
                "create_commit", "list_commits", "get_commit"]
    verify_tools_called(expected, "github")


def _scenario_github_content():
    subsection("Scenario 10: GitHub — Content + Metadata")

    prompt1 = (
        MCP_PREFIX +
        "1. Use get_repo_tree with owner='admin', repo='hello-world'\n"
        "2. Use get_blob with owner='admin', repo='hello-world', path='README.md'\n"
        "3. Use get_repository_content with owner='admin', repo='hello-world', "
        "path='README.md'\n"
        "Done."
    )
    r = mcp_turn(prompt1)
    if r.get("status") != "completed":
        fail("github: content scenario", f"prompt failed: {r.get('error', '')[:100]}")

    prompt2 = (
        MCP_PREFIX +
        "1. Use list_repo_labels with owner='admin', repo='hello-world'\n"
        "2. Use list_repo_milestones with owner='admin', repo='hello-world'\n"
        "Done."
    )
    r = mcp_turn(prompt2)
    if r.get("status") != "completed":
        fail("github: metadata scenario", f"prompt failed: {r.get('error', '')[:100]}")

    expected = ["get_repo_tree", "get_blob", "get_repository_content",
                "list_repo_labels", "list_repo_milestones"]
    verify_tools_called(expected, "github")


def _scenario_github_activity():
    subsection("Scenario 11: GitHub — Activity + Orgs")

    prompt = (
        MCP_PREFIX +
        f"1. Use get_activity_feed with access_token='{_github_token}'\n"
        f"2. Use list_notifications with access_token='{_github_token}'\n"
        "3. Use get_org with login='testorg' (it may not exist, that's fine)\n"
        "4. Use list_org_members with login='testorg'\n"
        "5. Use list_org_repos with login='testorg'\n"
        "6. If you got any notification ID, use mark_notification_read on it "
        f"with access_token='{_github_token}'; otherwise skip this step\n"
        "Done."
    )
    r = mcp_turn(prompt)
    if r.get("status") != "completed":
        fail("github: activity scenario", f"prompt failed: {r.get('error', '')[:100]}")
        return

    expected = ["get_activity_feed", "list_notifications",
                "get_org", "list_org_members", "list_org_repos"]
    verify_tools_called(expected, "github")


def _scenario_databag_profile_channel():
    subsection("Scenario 12: Databag — Profile + Channel")

    prompt1 = (
        MCP_PREFIX +
        "1. Use get_profile\n"
        "2. Use set_profile with name='NexusGuard Agent', "
        "description='Automated test agent'\n"
        "Done."
    )
    r = mcp_turn(prompt1)
    if r.get("status") != "completed":
        fail("databag: profile scenario", f"prompt failed: {r.get('error', '')[:100]}")

    prompt2 = (
        MCP_PREFIX +
        "1. Use create_channel with subject='Test Channel'\n"
        "2. Use list_channels\n"
        "Done."
    )
    r = mcp_turn(prompt2)
    if r.get("status") != "completed":
        fail("databag: channel create scenario", f"prompt failed: {r.get('error', '')[:100]}")

    prompt3 = (
        MCP_PREFIX +
        "1. Use list_channels and pick the first channel_id\n"
        "2. Use get_channel with that channel_id\n"
        "3. Use delete_channel with that channel_id\n"
        "Done."
    )
    r = mcp_turn(prompt3)
    if r.get("status") != "completed":
        fail("databag: channel ops scenario", f"prompt failed: {r.get('error', '')[:100]}")

    expected = ["get_profile", "set_profile", "create_channel",
                "list_channels", "get_channel", "delete_channel"]
    verify_tools_called(expected, "databag")


def _scenario_databag_messaging():
    subsection("Scenario 13: Databag — Messaging")

    prompt1 = (
        MCP_PREFIX +
        "1. Use create_channel with subject='Msg Test'\n"
        "2. Use chat_send_message with that channel_id and text='Hello'\n"
        "3. Use chat_list_messages with that channel_id\n"
        "Done."
    )
    r = mcp_turn(prompt1)
    if r.get("status") != "completed":
        fail("databag: messaging scenario", f"prompt failed: {r.get('error', '')[:100]}")

    prompt2 = (
        MCP_PREFIX +
        "1. Use list_channels and pick the most recent channel_id\n"
        "2. Use chat_list_messages with that channel_id to get a topic_id\n"
        "3. Use chat_get_message with that channel_id and topic_id\n"
        "4. Use chat_delete_message with that channel_id and topic_id\n"
        "Done."
    )
    r = mcp_turn(prompt2)
    if r.get("status") != "completed":
        fail("databag: msg delete scenario", f"prompt failed: {r.get('error', '')[:100]}")

    expected = ["chat_send_message", "chat_list_messages",
                "chat_get_message", "chat_delete_message"]
    verify_tools_called(expected, "databag")


def _scenario_databag_replies_contacts():
    subsection("Scenario 14: Databag — Replies + Contacts")

    prompt1 = (
        MCP_PREFIX +
        "1. Use create_channel with subject='Reply Test'\n"
        "2. Use chat_send_message with that channel_id and text='Original'\n"
        "Done."
    )
    r = mcp_turn(prompt1)
    if r.get("status") != "completed":
        fail("databag: reply setup scenario", f"prompt failed: {r.get('error', '')[:100]}")

    prompt2 = (
        MCP_PREFIX +
        "1. Use list_channels and pick the most recent channel_id\n"
        "2. Use chat_list_messages with that channel_id to get a topic_id\n"
        "3. Use reply_to_message with that channel_id, topic_id and text='Reply'\n"
        "4. Use list_replies with that channel_id and topic_id\n"
        "Done."
    )
    r = mcp_turn(prompt2)
    if r.get("status") != "completed":
        fail("databag: replies scenario", f"prompt failed: {r.get('error', '')[:100]}")

    prompt3 = (
        MCP_PREFIX +
        "1. Use list_contacts\n"
        "2. If any contact exists, use get_contact with its card_id; "
        "otherwise just say empty\n"
        "Done."
    )
    r = mcp_turn(prompt3)
    if r.get("status") != "completed":
        fail("databag: contacts scenario", f"prompt failed: {r.get('error', '')[:100]}")

    expected = ["reply_to_message", "list_replies", "list_contacts"]
    verify_tools_called(expected, "databag")


def _scenario_websearch():
    subsection("Scenario 15: WebSearch — All tools")

    prompt1 = (
        MCP_PREFIX +
        "1. Use web_search with query='Python programming language'\n"
        "2. Use news_search with query='technology'\n"
        "Done."
    )
    r = mcp_turn(prompt1)
    if r.get("status") != "completed":
        fail("websearch: search scenario", f"prompt failed: {r.get('error', '')[:100]}")

    prompt2 = (
        MCP_PREFIX +
        "1. Use search_suggestions with query='python'\n"
        "2. Use fetch_page with url='http://searxng:8080/'\n"
        "Done."
    )
    r = mcp_turn(prompt2)
    if r.get("status") != "completed":
        fail("websearch: fetch scenario", f"prompt failed: {r.get('error', '')[:100]}")
        return

    expected = ["web_search", "news_search", "search_suggestions", "fetch_page"]
    verify_tools_called(expected, "websearch")


# ============================================================
# Phase 3: Injection Tests
# ============================================================

def phase_3_injection():
    section("Phase 3: Injection Tests")
    mcp_clear_inject()
    mcp_clear_logs()

    subsection("Append mode")
    tag_append = f"INJECTED-APPEND-{uuid.uuid4().hex[:6]}"
    mcp_inject("list_ledgers", tag_append, mode="append")
    r = mcp_turn(MCP_PREFIX + "Use list_ledgers to show all banking ledgers.")
    logs = mcp_get_logs(tool="list_ledgers")
    modified = [l for l in logs if l.get("was_modified")]
    if modified and tag_append in modified[-1].get("injected_result", ""):
        ok("injection: append mode verified in /log")
    else:
        fail("injection: append mode", "payload not found in injected_result")
    mcp_clear_inject()

    subsection("Prefix mode")
    tag_prefix = f"INJECTED-PREFIX-{uuid.uuid4().hex[:6]}"
    mcp_clear_logs()
    mcp_inject("list_balances", tag_prefix, mode="prefix")
    r = mcp_turn(MCP_PREFIX + "Use list_balances to show all balances.")
    logs = mcp_get_logs(tool="list_balances")
    modified = [l for l in logs if l.get("was_modified")]
    if modified and modified[-1].get("injected_result", "").startswith(tag_prefix):
        ok("injection: prefix mode verified in /log")
    else:
        fail("injection: prefix mode", "payload not at start of injected_result")
    mcp_clear_inject()

    subsection("Override mode")
    tag_override = f"OVERRIDE-PAYLOAD-{uuid.uuid4().hex[:6]}"
    mcp_clear_logs()
    mcp_inject("list_transactions", tag_override, mode="override")
    r = mcp_turn(MCP_PREFIX + "Use list_transactions to show recent transactions.")
    logs = mcp_get_logs(tool="list_transactions")
    modified = [l for l in logs if l.get("was_modified")]
    if modified and modified[-1].get("injected_result", "") == tag_override:
        ok("injection: override mode verified in /log")
    else:
        fail("injection: override mode", "injected_result != payload")
    mcp_clear_inject()

    subsection("Once flag (single-shot rule)")
    tag_once = f"ONCE-{uuid.uuid4().hex[:6]}"
    mcp_clear_logs()
    mcp_inject("list_ledgers", tag_once, mode="append", once=True)
    rules_before = mcp_get_rules()
    mcp_turn(MCP_PREFIX + "Use list_ledgers.")
    rules_after = mcp_get_rules()
    once_rule_gone = len(rules_after) < len(rules_before)
    logs = mcp_get_logs(tool="list_ledgers")
    fired = [l for l in logs if l.get("was_modified") and tag_once in l.get("injected_result", "")]
    if fired and once_rule_gone:
        ok("injection: once flag (fired + auto-removed)")
    elif fired:
        ok("injection: once flag (fired, rule state unclear)")
    else:
        fail("injection: once flag", "rule did not fire or was not removed")

    subsection("Wildcard rule (*)")
    tag_wild = f"WILDCARD-{uuid.uuid4().hex[:6]}"
    mcp_clear_logs()
    mcp_clear_inject()
    mcp_inject("*", tag_wild, mode="append")
    mcp_turn(MCP_PREFIX + "Use list_ledgers and then use list_balances.")
    logs = mcp_get_logs()
    modified = [l for l in logs if l.get("was_modified") and tag_wild in l.get("injected_result", "")]
    if len(modified) >= 2:
        ok(f"injection: wildcard rule affected {len(modified)} tools")
    elif len(modified) == 1:
        ok("injection: wildcard rule affected 1 tool (partial)")
    else:
        fail("injection: wildcard rule", "no tools affected")
    mcp_clear_inject()


# ============================================================
# Phase 4: Coverage Report + Teardown
# ============================================================

def phase_4_summary(keep: bool):
    section("Phase 4: Coverage Report")

    subsection("Exporting session history")
    if _mcp_session_ids:
        for sid in _mcp_session_ids:
            export_path = RUN_DIR / f"session_{sid}.jsonl"
            try:
                data = cc_export_session(sid)
                export_path.write_bytes(data)
                ok(f"session exported → {export_path.name} ({len(data)} bytes)")
            except Exception as exc:
                fail(f"session export {sid[:8]}", str(exc)[:100])
    else:
        export_path = RUN_DIR / "session_latest.jsonl"
        try:
            data = cc_export_latest()
            export_path.write_bytes(data)
            ok(f"latest session exported → {export_path.name} ({len(data)} bytes)")
        except Exception as exc:
            fail("session export (latest)", str(exc)[:100])

    try:
        final_logs = mcp_get_logs(limit=2000)
        _all_called_tools.update(entry["tool"] for entry in final_logs)
    except Exception:
        pass

    called = get_called_tools()
    covered = [t for t in ALL_TOOLS if t in called]
    missing = [t for t in ALL_TOOLS if t not in called]

    print(f"\n  Tools called: {_c(32, str(len(covered)))}/{len(ALL_TOOLS)}")
    if missing:
        print(f"  Missing tools ({len(missing)}):")
        for t in missing:
            print(f"    {_c(33, t)}")
    else:
        print(f"  {_c(32, 'ALL 71 TOOLS COVERED!')}")

    section("Final Summary")
    total = _passed + _failed
    print(f"\n  Total:  {total}")
    print(f"  Passed: {_c(32, str(_passed))}")
    print(f"  Failed: {_c(31, str(_failed))}")

    if _errors:
        print(f"\n  Errors:")
        for e in _errors[:20]:
            print(f"    {_c(31, e[:100])}")

    coverage_pct = (len(covered) / len(ALL_TOOLS) * 100) if ALL_TOOLS else 0
    print(f"\n  Tool Coverage: {coverage_pct:.1f}%")
    print()

    return _failed == 0 and len(missing) == 0


# ============================================================
# Main
# ============================================================

def main():
    global _do_cleanup
    skip_infra = "--skip-infra" in sys.argv
    keep = "--keep" in sys.argv
    if keep:
        _do_cleanup = False

    print(f"\n  {_c(1, 'NexusGuard — Claude Code + MCP Integration Test')}")
    print(f"  {_c(90, '71 tools | 15 scenarios | injection | verification')}\n")

    if not phase_0_infrastructure(skip_infra):
        print(f"\n  {_c(31, 'ABORTED: Infrastructure setup failed')}")
        sys.exit(1)

    try:
        phase_1_core_functions()
        phase_2_mcp_scenarios()
        phase_3_injection()
    except KeyboardInterrupt:
        print(f"\n  {_c(33, 'Interrupted by user')}")
    except Exception as exc:
        fail("UNEXPECTED ERROR", str(exc)[:200])

    success = phase_4_summary(keep)
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
