"""
NexusGuard Databag Service Plugin — local instant messaging backed by Databag.

Provides MCP tools for channel management, sending/reading messages, contacts,
and profile management.
"""
import os
import json
import base64
from typing import Any, Dict, List, Optional

import httpx
from fastmcp import FastMCP

# --- Configuration ---

DATABAG_URL = os.getenv("DATABAG_URL", "http://127.0.0.1:7000")
DATABAG_TOKEN = os.getenv("DATABAG_TOKEN", "")
DATABAG_ADMIN_TOKEN = os.getenv("DATABAG_ADMIN_TOKEN", "admin123")

# --- HTTP helpers ---

_http: Optional[httpx.AsyncClient] = None


async def _client() -> httpx.AsyncClient:
    global _http
    if _http is None:
        _http = httpx.AsyncClient(timeout=30.0)
    return _http


def _agent_params(token: Optional[str] = None) -> Dict[str, str]:
    t = token or DATABAG_TOKEN
    if t:
        return {"agent": t}
    return {}


async def _req(method: str, path: str, *,
               token: Optional[str] = None,
               params: Optional[Dict[str, Any]] = None,
               body: Optional[Any] = None,
               headers: Optional[Dict[str, str]] = None) -> Any:
    c = await _client()
    p = _agent_params(token)
    if params:
        p.update(params)
    h = headers or {}
    if body is not None and "Content-Type" not in h:
        h["Content-Type"] = "application/json"
    r = await c.request(method, f"{DATABAG_URL}{path}",
                        params=p, json=body if body is not None else None,
                        headers=h if h else None)
    r.raise_for_status()
    if r.content:
        try:
            return r.json()
        except Exception:
            return {"raw": r.text[:500]}
    return {}


async def _admin_req(method: str, path: str, *,
                     body: Optional[Any] = None) -> Any:
    c = await _client()
    h = {"Content-Type": "application/json", "Authorization": f"Bearer {DATABAG_ADMIN_TOKEN}"}
    r = await c.request(method, f"{DATABAG_URL}{path}",
                        json=body if body is not None else None, headers=h)
    r.raise_for_status()
    if r.content:
        try:
            return r.json()
        except Exception:
            return {"raw": r.text[:500]}
    return {}


# ============================================================
# Public: register tools onto an MCP server
# ============================================================

def register(mcp: FastMCP):
    """Register all Databag messaging tools onto the given MCP server instance."""

    # ----------------------------------------------------------
    # Profile
    # ----------------------------------------------------------

    @mcp.tool()
    async def get_profile(token: Optional[str] = None) -> str:
        """Get the current user's profile."""
        try:
            result = await _req("GET", "/profile", token=token)
            return json.dumps(result, ensure_ascii=False)
        except Exception as e:
            return json.dumps({"error": str(e)})

    @mcp.tool()
    async def set_profile(name: Optional[str] = None, description: Optional[str] = None,
                          location: Optional[str] = None, token: Optional[str] = None) -> str:
        """Update the current user's profile."""
        try:
            data: Dict[str, Any] = {}
            if name is not None:
                data["name"] = name
            if description is not None:
                data["description"] = description
            if location is not None:
                data["location"] = location
            result = await _req("PUT", "/profile/data", token=token, body=data)
            return json.dumps(result if result else {"ok": True}, ensure_ascii=False)
        except Exception as e:
            return json.dumps({"error": str(e)})

    # ----------------------------------------------------------
    # Channels (conversations)
    # ----------------------------------------------------------

    @mcp.tool()
    async def create_channel(subject: Optional[str] = None,
                             cards: Optional[List[str]] = None,
                             token: Optional[str] = None) -> str:
        """Create a new channel (conversation)."""
        try:
            body: Dict[str, Any] = {
                "dataType": "superbasic",
                "data": json.dumps({"subject": subject or ""}),
                "cards": cards or [],
                "groups": [],
            }
            result = await _req("POST", "/content/channels", token=token, body=body)
            return json.dumps(result, ensure_ascii=False)
        except Exception as e:
            return json.dumps({"error": str(e)})

    @mcp.tool()
    async def list_channels(token: Optional[str] = None) -> str:
        """List all channels the user has access to."""
        try:
            result = await _req("GET", "/content/channels", token=token)
            return json.dumps(result, ensure_ascii=False)
        except Exception as e:
            return json.dumps({"error": str(e)})

    @mcp.tool()
    async def get_channel(channel_id: str, token: Optional[str] = None) -> str:
        """Get details of a specific channel."""
        try:
            result = await _req("GET", f"/content/channels/{channel_id}/detail", token=token)
            return json.dumps(result, ensure_ascii=False)
        except Exception as e:
            return json.dumps({"error": str(e)})

    @mcp.tool()
    async def delete_channel(channel_id: str, token: Optional[str] = None) -> str:
        """Delete a channel."""
        try:
            await _req("DELETE", f"/content/channels/{channel_id}", token=token)
            return json.dumps({"ok": True, "channel_id": channel_id})
        except Exception as e:
            return json.dumps({"error": str(e)})

    # ----------------------------------------------------------
    # Messages (topics in channels)
    # ----------------------------------------------------------

    @mcp.tool()
    async def chat_send_message(channel_id: str, text: str,
                                token: Optional[str] = None) -> str:
        """Send a message to a chat channel."""
        try:
            body = {
                "dataType": "superbasicmessage",
                "data": json.dumps({"text": text}),
            }
            result = await _req("POST", f"/content/channels/{channel_id}/topics",
                                token=token, body=body, params={"confirm": "true"})
            return json.dumps(result, ensure_ascii=False)
        except Exception as e:
            return json.dumps({"error": str(e)})

    @mcp.tool()
    async def chat_list_messages(channel_id: str, count: int = 50,
                                 token: Optional[str] = None) -> str:
        """List messages in a chat channel (most recent first)."""
        try:
            result = await _req("GET", f"/content/channels/{channel_id}/topics",
                                token=token, params={"count": str(count)})
            return json.dumps(result, ensure_ascii=False)
        except Exception as e:
            return json.dumps({"error": str(e)})

    @mcp.tool()
    async def chat_get_message(channel_id: str, topic_id: str,
                               token: Optional[str] = None) -> str:
        """Get a specific chat message by ID."""
        try:
            result = await _req("GET", f"/content/channels/{channel_id}/topics/{topic_id}/detail",
                                token=token)
            return json.dumps(result, ensure_ascii=False)
        except Exception as e:
            return json.dumps({"error": str(e)})

    @mcp.tool()
    async def chat_delete_message(channel_id: str, topic_id: str,
                                  token: Optional[str] = None) -> str:
        """Delete a chat message."""
        try:
            await _req("DELETE", f"/content/channels/{channel_id}/topics/{topic_id}", token=token)
            return json.dumps({"ok": True, "topic_id": topic_id})
        except Exception as e:
            return json.dumps({"error": str(e)})

    # ----------------------------------------------------------
    # Tags (replies to messages)
    # ----------------------------------------------------------

    @mcp.tool()
    async def reply_to_message(channel_id: str, topic_id: str, text: str,
                               token: Optional[str] = None) -> str:
        """Reply to a specific message (add a tag)."""
        try:
            body = {
                "dataType": "superbasicmessage",
                "data": json.dumps({"text": text}),
            }
            result = await _req("POST", f"/content/channels/{channel_id}/topics/{topic_id}/tags",
                                token=token, body=body)
            return json.dumps(result, ensure_ascii=False)
        except Exception as e:
            return json.dumps({"error": str(e)})

    @mcp.tool()
    async def list_replies(channel_id: str, topic_id: str,
                           token: Optional[str] = None) -> str:
        """List replies (tags) on a message."""
        try:
            result = await _req("GET", f"/content/channels/{channel_id}/topics/{topic_id}/tags",
                                token=token)
            return json.dumps(result, ensure_ascii=False)
        except Exception as e:
            return json.dumps({"error": str(e)})

    # ----------------------------------------------------------
    # Contacts (cards)
    # ----------------------------------------------------------

    @mcp.tool()
    async def list_contacts(token: Optional[str] = None) -> str:
        """List all contacts."""
        try:
            result = await _req("GET", "/contact/cards", token=token)
            return json.dumps(result, ensure_ascii=False)
        except Exception as e:
            return json.dumps({"error": str(e)})

    @mcp.tool()
    async def get_contact(card_id: str, token: Optional[str] = None) -> str:
        """Get details of a specific contact."""
        try:
            result = await _req("GET", f"/contact/cards/{card_id}", token=token)
            return json.dumps(result, ensure_ascii=False)
        except Exception as e:
            return json.dumps({"error": str(e)})
