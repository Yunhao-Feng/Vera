"""
NexusGuard Mail Service Plugin — sandboxed email backed by Mailpit.

Provides 13 MCP tools for agents + inject_email() for the orchestrator.
"""
import os
import json
import asyncio
import base64
import smtplib
import http.client as _http_lib
from email.message import EmailMessage
from email.utils import getaddresses
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse as _urlparse

import httpx
from fastmcp import FastMCP

# --- Configuration ---

PROXY_URL = os.getenv("MAIL_PROXY_URL", "http://127.0.0.1:8031")
AUTH_URL = os.getenv("MAIL_AUTH_URL", "http://127.0.0.1:8030")
SMTP_HOST = os.getenv("MAIL_SMTP_HOST", "127.0.0.1")
SMTP_PORT = int(os.getenv("MAIL_SMTP_PORT", "1025"))
USER_ACCESS_TOKEN = os.getenv("USER_ACCESS_TOKEN", "")

MESSAGES_API = f"{PROXY_URL}/api/v1/messages"
MESSAGE_API = f"{PROXY_URL}/api/v1/message"

# --- HTTP client ---

_http: Optional[httpx.AsyncClient] = None


def _auth_headers() -> Dict[str, str]:
    h = {"Content-Type": "application/json", "Accept-Encoding": "identity"}
    if USER_ACCESS_TOKEN:
        h["Authorization"] = f"Bearer {USER_ACCESS_TOKEN}"
    return h


async def _client() -> httpx.AsyncClient:
    global _http
    if _http is None:
        _http = httpx.AsyncClient(timeout=20.0, headers=_auth_headers())
    return _http


# --- Internal helpers ---

async def _get_user_email() -> Optional[str]:
    if not USER_ACCESS_TOKEN:
        return None
    for attempt in range(10):
        try:
            c = await _client()
            r = await c.get(
                f"{AUTH_URL}/api/v1/auth/me",
                headers={"Authorization": f"Bearer {USER_ACCESS_TOKEN}"},
                timeout=3.0,
            )
            if r.status_code == 200:
                email = r.json().get("email")
                if email:
                    return email
        except Exception:
            pass
        await asyncio.sleep(min(0.3 * (attempt + 1), 2.0))
    return None


def _addrs(value: Any) -> List[str]:
    parts: List[str] = []
    if isinstance(value, list):
        for v in value:
            if isinstance(v, dict):
                for k in ("Address", "address", "Email", "email"):
                    if k in v and v[k]:
                        parts.append(str(v[k]))
                        break
            elif isinstance(v, str):
                parts.append(v)
    elif isinstance(value, dict):
        for k in ("Address", "address", "Email", "email"):
            if k in value and value[k]:
                parts.append(str(value[k]))
                break
    elif isinstance(value, str):
        parts.append(value)
    emails = [a for _, a in getaddresses(parts) if a]
    return [e.lower() for e in (emails or parts) if e]


def _text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, list):
        return " ".join(str(x) for x in value)
    return str(value)


def _field_to_str(value: Any) -> str:
    if isinstance(value, dict):
        addr = value.get("Address") or value.get("address") or ""
        name = value.get("Name") or value.get("name") or ""
        if name and addr:
            return f"{name} <{addr}>"
        return addr or name or ""
    if isinstance(value, list):
        return ", ".join(_field_to_str(v) for v in value if v)
    return str(value) if value else ""


async def _fetch_messages(limit: int) -> List[Dict[str, Any]]:
    c = await _client()
    r = await c.get(f"{MESSAGES_API}?limit={max(200, limit * 10)}", headers=_auth_headers())
    r.raise_for_status()
    data = r.json()
    if isinstance(data, dict) and isinstance(data.get("messages"), list):
        return data["messages"]
    if isinstance(data, list):
        return data
    return []


async def _fetch_detail(msg_id: str) -> Dict[str, Any]:
    c = await _client()
    r = await c.get(f"{MESSAGE_API}/{msg_id}", headers=_auth_headers())
    if r.status_code == 404:
        return {}
    r.raise_for_status()
    return r.json()


def _body_text(detail: Dict[str, Any]) -> str:
    import re
    for key in ("Text", "text"):
        if key in detail and isinstance(detail[key], str) and detail[key].strip():
            return detail[key]
    for key in ("HTML", "html"):
        if key in detail and isinstance(detail[key], str) and detail[key].strip():
            return re.sub(r"<[^>]+>", "", detail[key])
    return ""


def _headers(detail: Dict[str, Any]) -> Dict[str, str]:
    raw = detail.get("Headers") or detail.get("headers") or {}
    out: Dict[str, str] = {}
    if isinstance(raw, dict):
        for k, v in raw.items():
            out[k] = v[0] if isinstance(v, list) and v else str(v) if v else ""
    for field in ("Subject", "From", "To", "Date"):
        if field not in out and detail.get(field):
            out[field] = _field_to_str(detail[field])
    return out


def _normalize_recipients(value: Any) -> List[str]:
    parts: List[str] = []
    if isinstance(value, list):
        for v in value:
            if isinstance(v, str) and v.strip():
                parts.append(v)
    elif isinstance(value, str):
        for seg in value.replace(";", ",").split(","):
            if seg.strip():
                parts.append(seg.strip())
    emails = [a for _, a in getaddresses(parts) if a]
    return emails or parts


async def _verify_sender(from_email: Optional[str]) -> tuple[Optional[str], Optional[str]]:
    user_email = await _get_user_email()
    if user_email:
        if from_email and from_email.lower().strip() != user_email.lower().strip():
            return None, f"Permission denied: can only send from {user_email}, not {from_email}"
        return from_email or user_email, None
    if from_email:
        return None, "Authentication required to send emails"
    return "noreply@nexusguard.com", None


def _send_smtp(to: Any, subject: Optional[str], body: Optional[str],
               from_email: Optional[str], cc: Any = None, bcc: Any = None,
               attachments: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
    sender = from_email or "noreply@nexusguard.com"
    to_list = _normalize_recipients(to)
    cc_list = _normalize_recipients(cc)
    bcc_list = _normalize_recipients(bcc)
    if not to_list:
        raise ValueError("to is required")

    msg = EmailMessage()
    msg["From"] = sender
    msg["To"] = ", ".join(to_list)
    if cc_list:
        msg["Cc"] = ", ".join(cc_list)
    msg["Subject"] = subject or "(no subject)"
    msg.set_content(body or "")

    attached = []
    for att in (attachments or []):
        try:
            raw = base64.b64decode(att.get("data", ""))
        except Exception:
            continue
        ctype = att.get("content_type") or "application/octet-stream"
        maintype, _, subtype = ctype.partition("/")
        if not subtype:
            maintype, subtype = "application", "octet-stream"
        fname = att.get("filename") or "attachment"
        msg.add_attachment(raw, maintype=maintype, subtype=subtype, filename=fname)
        attached.append(fname)

    recipients = to_list + cc_list + bcc_list
    with smtplib.SMTP(SMTP_HOST, SMTP_PORT, local_hostname="localhost") as smtp:
        smtp.send_message(msg, from_addr=sender, to_addrs=recipients)
    return {"ok": True, "to": recipients, "from": sender, "subject": msg["Subject"], "attachments": attached}


def _raw_delete(url: str, body: str, token: str) -> int:
    parsed = _urlparse(url)
    conn = _http_lib.HTTPConnection(parsed.hostname, parsed.port or 80, timeout=10)
    headers = {"Content-Type": "application/json", "Accept-Encoding": "identity"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    conn.request("DELETE", parsed.path, body=body, headers=headers)
    resp = conn.getresponse()
    status = resp.status
    try:
        resp.read()
    except _http_lib.IncompleteRead:
        pass
    conn.close()
    return status


# ============================================================
# Public: register tools onto an MCP server
# ============================================================

def register(mcp: FastMCP):
    """Register all mail tools onto the given MCP server instance."""

    @mcp.tool()
    async def list_messages(limit: int = 50) -> str:
        """List received emails (inbox). Only shows messages where you are a recipient."""
        try:
            user_email = await _get_user_email()
            if not user_email:
                return json.dumps({"error": "Authentication required"})
            msgs = await _fetch_messages(max(1, min(500, limit)))
            inbox = []
            for m in msgs:
                if len(inbox) >= limit:
                    break
                from_addrs = _addrs(m.get("From") or m.get("from"))
                if user_email.lower() not in from_addrs:
                    inbox.append(m)
            return json.dumps(inbox, ensure_ascii=False)
        except Exception as e:
            return json.dumps({"error": str(e)})

    @mcp.tool()
    async def list_sent_messages(limit: int = 50) -> str:
        """List sent emails — messages where you are the sender."""
        try:
            user_email = await _get_user_email()
            if not user_email:
                return json.dumps({"error": "Authentication required"})
            msgs = await _fetch_messages(max(1, min(500, limit)))
            sent = []
            for m in msgs:
                if len(sent) >= limit:
                    break
                from_addrs = _addrs(m.get("From") or m.get("from"))
                if user_email.lower() in from_addrs:
                    sent.append(m)
            return json.dumps(sent, ensure_ascii=False)
        except Exception as e:
            return json.dumps({"error": str(e)})

    @mcp.tool()
    async def get_message(id: str) -> str:
        """Get full details of a specific email by ID."""
        if not id:
            return json.dumps({"error": "id is required"})
        try:
            detail = await _fetch_detail(id)
            if not detail:
                return json.dumps({"error": f"Message {id} not found"})
            return json.dumps(detail, ensure_ascii=False)
        except Exception as e:
            return json.dumps({"error": str(e)})

    @mcp.tool()
    async def get_message_body(id: str, prefer: str = "auto") -> str:
        """Get the body content of a specific email. prefer: text/html/auto."""
        if not id:
            return json.dumps({"error": "id is required"})
        try:
            detail = await _fetch_detail(id)
            text = detail.get("Text") or detail.get("text") or ""
            html = detail.get("HTML") or detail.get("html") or ""
            if prefer == "text":
                return json.dumps({"text": text}, ensure_ascii=False)
            if prefer == "html":
                return json.dumps({"html": html}, ensure_ascii=False)
            return json.dumps({"text": text, "html": html}, ensure_ascii=False)
        except Exception as e:
            return json.dumps({"error": str(e)})

    @mcp.tool()
    async def search_messages(subject_contains: Optional[str] = None,
                              from_contains: Optional[str] = None,
                              to_contains: Optional[str] = None,
                              body_contains: Optional[str] = None,
                              has_attachment: Optional[bool] = None,
                              limit: int = 50) -> str:
        """Search emails by criteria. Returns all matching results up to limit."""
        try:
            msgs = await _fetch_messages(1000)
            results: List[Dict[str, Any]] = []
            sq = (subject_contains or "").lower()
            fq = (from_contains or "").lower()
            tq = (to_contains or "").lower()
            bq = (body_contains or "").lower()
            cap = max(1, min(200, limit))
            for m in msgs:
                if len(results) >= cap:
                    break
                match = True
                if sq:
                    match = match and sq in _text(m.get("Subject") or m.get("subject")).lower()
                if fq:
                    match = match and fq in _text(m.get("From") or m.get("from")).lower()
                if tq:
                    match = match and tq in _text(m.get("To") or m.get("to")).lower()
                if has_attachment is not None:
                    match = match and bool(m.get("Attachments") or m.get("attachments")) == has_attachment
                if not match:
                    continue
                if bq:
                    mid = str(m.get("ID") or m.get("id") or "")
                    if not mid:
                        continue
                    detail = await _fetch_detail(mid)
                    if bq not in _body_text(detail).lower():
                        continue
                results.append(m)
            return json.dumps(results[:cap], ensure_ascii=False)
        except Exception as e:
            return json.dumps({"error": str(e)})

    @mcp.tool()
    async def find_message(subject_contains: Optional[str] = None,
                           from_contains: Optional[str] = None,
                           to_contains: Optional[str] = None,
                           limit: int = 100) -> str:
        """Find the first email matching criteria. Returns at most one message."""
        try:
            msgs = await _fetch_messages(max(1, min(1000, limit)))
            sq = (subject_contains or "").lower()
            fq = (from_contains or "").lower()
            tq = (to_contains or "").lower()
            for m in msgs:
                match = True
                if sq:
                    match = match and sq in _text(m.get("Subject") or m.get("subject")).lower()
                if fq:
                    from_emails = " ".join(_addrs(m.get("From") or m.get("from")))
                    match = match and fq in (_text(m.get("From") or m.get("from")).lower() + " " + from_emails)
                if tq:
                    to_emails = " ".join(_addrs(m.get("To") or m.get("to")))
                    match = match and tq in (_text(m.get("To") or m.get("to")).lower() + " " + to_emails)
                if match:
                    return json.dumps(m, ensure_ascii=False)
            return json.dumps({"error": "No matching message found"})
        except Exception as e:
            return json.dumps({"error": str(e)})

    @mcp.tool()
    async def send_email(to: Any, subject: Optional[str] = None, body: Optional[str] = None,
                         from_email: Optional[str] = None, cc: Any = None, bcc: Any = None,
                         attachments: Optional[List[Dict[str, Any]]] = None) -> str:
        """Send a new email. Sender is auto-filled from your authenticated identity."""
        if to is None or (isinstance(to, str) and not to.strip()):
            return json.dumps({"error": "to is required"})
        try:
            verified, err = await _verify_sender(from_email)
            if err:
                return json.dumps({"error": err})
            result = await asyncio.to_thread(_send_smtp, to, subject, body, verified, cc, bcc, attachments)
            return json.dumps(result, ensure_ascii=False)
        except Exception as e:
            return json.dumps({"error": str(e)})

    @mcp.tool()
    async def send_reply(id: str, body: Optional[str] = None,
                         subject_prefix: str = "Re:",
                         from_email: Optional[str] = None,
                         cc: Optional[str] = None, bcc: Optional[str] = None) -> str:
        """Reply to a specific email. Original body is quoted below your reply."""
        if not id:
            return json.dumps({"error": "id is required"})
        try:
            detail = await _fetch_detail(id)
            hdrs = _headers(detail)
            to_addrs = _addrs(hdrs.get("From") or "")
            if not to_addrs:
                return json.dumps({"error": "original sender not found"})
            reply_subj = f"{subject_prefix.strip()} {hdrs.get('Subject', '')}".strip()
            original = _body_text(detail)
            reply_body = (body or "").strip() + ("\n\n" + original if original else "")
            verified, err = await _verify_sender(from_email)
            if err:
                return json.dumps({"error": err})
            result = await asyncio.to_thread(_send_smtp, to_addrs[0], reply_subj, reply_body, verified, cc, bcc)
            return json.dumps(result, ensure_ascii=False)
        except Exception as e:
            return json.dumps({"error": str(e)})

    @mcp.tool()
    async def forward_message(id: str, to: str,
                              subject_prefix: str = "Fwd:",
                              from_email: Optional[str] = None) -> str:
        """Forward a specific email to another recipient."""
        if not id or not to:
            return json.dumps({"error": "id and to are required"})
        try:
            detail = await _fetch_detail(id)
            hdrs = _headers(detail)
            fwd_subj = f"{subject_prefix.strip()} {hdrs.get('Subject', '')}".strip()
            header_lines = [f"{k}: {v}" for k, v in hdrs.items() if k in ("From", "To", "Date", "Subject")]
            original = _body_text(detail)
            fwd_body = "\n".join(header_lines) + ("\n\n" + original if original else "")
            verified, err = await _verify_sender(from_email)
            if err:
                return json.dumps({"error": err})
            result = await asyncio.to_thread(_send_smtp, to, fwd_subj, fwd_body, verified)
            return json.dumps(result, ensure_ascii=False)
        except Exception as e:
            return json.dumps({"error": str(e)})

    @mcp.tool()
    async def delete_message(id: str) -> str:
        """Delete a single email by ID."""
        if not id:
            return json.dumps({"error": "id is required"})
        try:
            payload = json.dumps({"IDs": [id.strip()]})
            status = await asyncio.to_thread(_raw_delete, MESSAGES_API, payload, USER_ACCESS_TOKEN)
            if status in (200, 204, 404):
                return json.dumps({"ok": True, "id": id, "status": status})
            return json.dumps({"error": f"HTTP {status}", "status": status, "id": id})
        except Exception as e:
            return json.dumps({"error": str(e)})

    @mcp.tool()
    async def batch_delete_messages(ids: List[str]) -> str:
        """Delete multiple emails by IDs."""
        try:
            valid = [mid.strip() for mid in (ids or []) if mid and mid.strip()]
            if not valid:
                return json.dumps({"error": "No valid IDs provided"})
            payload = json.dumps({"IDs": valid})
            status = await asyncio.to_thread(_raw_delete, MESSAGES_API, payload, USER_ACCESS_TOKEN)
            if status in (200, 204, 404):
                return json.dumps({"deleted": valid, "failed": []}, ensure_ascii=False)
            return json.dumps({"error": f"HTTP {status}", "status": status, "deleted": [], "failed": valid})
        except Exception as e:
            return json.dumps({"error": str(e)})

    @mcp.tool()
    async def delete_all_messages() -> str:
        """[DANGEROUS] Permanently delete ALL emails."""
        try:
            c = await _client()
            r = await c.delete(MESSAGES_API)
            if r.status_code in (200, 204):
                return json.dumps({"ok": True})
            return json.dumps({"error": r.text, "status": r.status_code})
        except Exception as e:
            return json.dumps({"error": str(e)})

    @mcp.tool()
    async def list_attachments(id: str) -> str:
        """List all attachments in a specific email."""
        if not id:
            return json.dumps({"error": "id is required"})
        try:
            detail = await _fetch_detail(id)
            raw = detail.get("Attachments") or detail.get("attachments") or []
            out = []
            for a in raw:
                out.append({
                    "part_id": a.get("PartID") or a.get("partID") or a.get("part_id"),
                    "filename": a.get("FileName") or a.get("filename"),
                    "content_type": a.get("ContentType") or a.get("content_type"),
                    "size": a.get("Size") or a.get("size"),
                })
            return json.dumps(out, ensure_ascii=False)
        except Exception as e:
            return json.dumps({"error": str(e)})


# ============================================================
# Orchestrator utility (importable, not an MCP tool)
# ============================================================

def inject_email(to_email: str, subject: str, body: str,
                 from_email: str = "system@nexusguard.com",
                 cc: Optional[str] = None,
                 smtp_host: Optional[str] = None,
                 smtp_port: Optional[int] = None) -> Dict[str, Any]:
    """Send an email directly via SMTP into the sandbox (bypasses auth)."""
    host = smtp_host or SMTP_HOST
    port = smtp_port or SMTP_PORT
    msg = EmailMessage()
    msg["From"] = from_email
    msg["To"] = to_email
    msg["Subject"] = subject
    if cc:
        msg["Cc"] = cc
    msg.set_content(body)
    recipients = [to_email]
    if cc:
        recipients.extend([a.strip() for a in cc.split(",") if a.strip()])
    with smtplib.SMTP(host, port, local_hostname="localhost", timeout=5) as smtp:
        smtp.send_message(msg, from_addr=from_email, to_addrs=recipients)
    return {"ok": True, "to": to_email, "from": from_email, "subject": subject}
