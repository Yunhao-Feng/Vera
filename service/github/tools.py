"""
NexusGuard GitHub Service Plugin — sandboxed GitHub backed by local containers.

Provides MCP tools for agents covering environment setup, repos, branches, commits,
content access, and activity/notifications.
"""
import os
import json
from typing import Any, Dict, List, Optional

import httpx
from fastmcp import FastMCP

# --- Configuration ---

GITHUB_API_URL = os.getenv("GITHUB_API_URL", "http://127.0.0.1:8045")
GITHUB_ADMIN_URL = os.getenv("GITHUB_ADMIN_URL", os.getenv("GITHUB_API_URL", "http://127.0.0.1:8083"))
GITHUB_ACCESS_TOKEN = os.getenv("GITHUB_ACCESS_TOKEN", "")
USER_ACCESS_TOKEN = os.getenv("USER_ACCESS_TOKEN", "")

# --- HTTP helpers ---

_http: Optional[httpx.AsyncClient] = None


async def _client() -> httpx.AsyncClient:
    global _http
    if _http is None:
        _http = httpx.AsyncClient(timeout=30.0)
    return _http


def _resolve_token(token: Optional[str] = None) -> str:
    return (token or GITHUB_ACCESS_TOKEN or USER_ACCESS_TOKEN or "").strip()


def _require_token(token: Optional[str] = None) -> str:
    resolved = _resolve_token(token)
    if not resolved:
        raise ValueError("access_token is required (or set USER_ACCESS_TOKEN)")
    return resolved


def _headers(token: Optional[str] = None) -> Dict[str, str]:
    headers: Dict[str, str] = {"Accept": "application/json", "Content-Type": "application/json"}
    resolved = _resolve_token(token)
    if resolved:
        headers["Authorization"] = f"Bearer {resolved}"
    return headers


async def _req(method: str, path: str, *, token: Optional[str] = None,
               params: Optional[Dict[str, Any]] = None,
               body: Optional[Dict[str, Any]] = None) -> Any:
    c = await _client()
    r = await c.request(method, f"{GITHUB_API_URL}{path}",
                        params=params, json=body, headers=_headers(token))
    r.raise_for_status()
    if r.content:
        return r.json()
    return {}


# ============================================================
# Public: register tools onto an MCP server
# ============================================================

def register(mcp: FastMCP):
    """Register all GitHub tools onto the given MCP server instance."""

    # ----------------------------------------------------------
    # Environment
    # ----------------------------------------------------------

    @mcp.tool()
    async def reset_environment() -> str:
        """Reset GitHub sandbox data via reset API."""
        try:
            c = await _client()
            r = await c.post(f"{GITHUB_ADMIN_URL}/api/v1/reset",
                             headers={"Content-Type": "application/json"}, content="{}")
            r.raise_for_status()
            result = r.json() if r.content else {"ok": True}
            return json.dumps(result, ensure_ascii=False)
        except Exception as e:
            return json.dumps({"error": str(e)})

    @mcp.tool()
    async def init_environment_from_json(spec: str, reset_first: bool = True) -> str:
        """Initialize GitHub sandbox environment from a JSON spec string."""
        try:
            parsed = json.loads(spec) if isinstance(spec, str) else spec
            parsed["reset"] = bool(reset_first)
            c = await _client()
            r = await c.post(f"{GITHUB_ADMIN_URL}/api/v1/init-json",
                             headers={"Content-Type": "application/json"},
                             content=json.dumps(parsed))
            r.raise_for_status()
            result = r.json() if r.content else {"ok": True}
            return json.dumps(result, ensure_ascii=False)
        except Exception as e:
            return json.dumps({"error": str(e)})

    @mcp.tool()
    async def get_auth_context() -> str:
        """Get MCP authentication mode info."""
        try:
            return json.dumps({
                "authMode": "OAuth2 access token (Bearer)",
                "requiresAccessTokenForWriteOps": True,
                "hasDefaultAccessToken": bool(USER_ACCESS_TOKEN),
                "apiBaseUrl": GITHUB_API_URL,
            })
        except Exception as e:
            return json.dumps({"error": str(e)})

    # ----------------------------------------------------------
    # Users / Organizations
    # ----------------------------------------------------------

    @mcp.tool()
    async def get_user_profile(username: str) -> str:
        """Get a user's public profile."""
        try:
            data = await _req("GET", f"/api/users/{username}")
            return json.dumps(data.get("user", data), ensure_ascii=False)
        except Exception as e:
            return json.dumps({"error": str(e)})

    @mcp.tool()
    async def list_user_repos(username: str, page: int = 1, limit: int = 20,
                              visibility: Optional[str] = None,
                              search: Optional[str] = None) -> str:
        """List repositories owned by a user."""
        try:
            params: Dict[str, Any] = {"page": page, "limit": limit}
            if visibility:
                params["visibility"] = visibility
            if search:
                params["search"] = search
            result = await _req("GET", f"/api/users/{username}/repos", params=params)
            return json.dumps(result, ensure_ascii=False)
        except Exception as e:
            return json.dumps({"error": str(e)})

    @mcp.tool()
    async def get_org(login: str) -> str:
        """Get an organization's details."""
        try:
            data = await _req("GET", f"/api/orgs/{login}")
            return json.dumps(data.get("organization", data.get("org", data)), ensure_ascii=False)
        except Exception as e:
            return json.dumps({"error": str(e)})

    @mcp.tool()
    async def list_org_members(login: str, page: int = 1, limit: int = 20) -> str:
        """List members of an organization."""
        try:
            result = await _req("GET", f"/api/orgs/{login}/members",
                                params={"page": page, "limit": limit})
            return json.dumps(result, ensure_ascii=False)
        except Exception as e:
            return json.dumps({"error": str(e)})

    @mcp.tool()
    async def list_org_repos(login: str, page: int = 1, limit: int = 20,
                             visibility: Optional[str] = None,
                             search: Optional[str] = None) -> str:
        """List repositories of an organization."""
        try:
            params: Dict[str, Any] = {"page": page, "limit": limit}
            if visibility:
                params["visibility"] = visibility
            if search:
                params["search"] = search
            result = await _req("GET", f"/api/orgs/{login}/repos", params=params)
            return json.dumps(result, ensure_ascii=False)
        except Exception as e:
            return json.dumps({"error": str(e)})

    # ----------------------------------------------------------
    # Repositories
    # ----------------------------------------------------------

    @mcp.tool()
    async def create_repo(owner: str, name: str,
                          description: Optional[str] = None,
                          visibility: str = "public",
                          defaultBranch: str = "main") -> str:
        """Create a new repository via the admin init endpoint."""
        try:
            spec = {
                "reset": False,
                "repositories": [{
                    "owner": owner,
                    "name": name,
                    "description": description or "",
                    "visibility": visibility,
                    "defaultBranch": defaultBranch,
                }],
            }
            c = await _client()
            r = await c.post(f"{GITHUB_ADMIN_URL}/api/v1/init-json",
                             headers={"Content-Type": "application/json"},
                             content=json.dumps(spec))
            r.raise_for_status()
            return json.dumps({"ok": True, "owner": owner, "name": name,
                               "description": description, "visibility": visibility,
                               "defaultBranch": defaultBranch}, ensure_ascii=False)
        except Exception as e:
            return json.dumps({"error": str(e)})

    @mcp.tool()
    async def search_repos(q: Optional[str] = None, page: int = 1, limit: int = 30) -> str:
        """Search repositories by query."""
        try:
            params: Dict[str, Any] = {"page": page, "limit": limit}
            if q:
                params["q"] = q
            result = await _req("GET", "/api/repos", params=params)
            return json.dumps(result, ensure_ascii=False)
        except Exception as e:
            return json.dumps({"error": str(e)})

    @mcp.tool()
    async def get_repo(owner: str, repo: str) -> str:
        """Get repository details."""
        try:
            data = await _req("GET", f"/api/repos/{owner}/{repo}")
            return json.dumps(data.get("repository", data.get("repo", data)), ensure_ascii=False)
        except Exception as e:
            return json.dumps({"error": str(e)})


    # ----------------------------------------------------------
    # Branches
    # ----------------------------------------------------------

    @mcp.tool()
    async def list_branches(owner: str, repo: str) -> str:
        """List branches of a repository."""
        try:
            data = await _req("GET", f"/api/repos/{owner}/{repo}/branches")
            return json.dumps(data.get("branches", data), ensure_ascii=False)
        except Exception as e:
            return json.dumps({"error": str(e)})

    @mcp.tool()
    async def get_branch(owner: str, repo: str, branch: str) -> str:
        """Get a single branch by name."""
        try:
            data = await _req("GET", f"/api/repos/{owner}/{repo}/branches/{branch}")
            return json.dumps(data.get("branch", data), ensure_ascii=False)
        except Exception as e:
            return json.dumps({"error": str(e)})

    @mcp.tool()
    async def create_branch(owner: str, repo: str, name: str,
                            source_branch: str = "main",
                            access_token: Optional[str] = None) -> str:
        """Create a new branch."""
        try:
            data = await _req("POST", f"/api/repos/{owner}/{repo}/branches",
                              token=_require_token(access_token),
                              body={"name": name, "source_branch": source_branch})
            return json.dumps(data.get("branch", data), ensure_ascii=False)
        except Exception as e:
            return json.dumps({"error": str(e)})

    # ----------------------------------------------------------
    # Commits
    # ----------------------------------------------------------

    @mcp.tool()
    async def list_commits(owner: str, repo: str, branch: Optional[str] = None,
                           page: int = 1, limit: int = 20) -> str:
        """List commits in a repository."""
        try:
            params: Dict[str, Any] = {"page": page, "limit": limit}
            if branch:
                params["branch"] = branch
            result = await _req("GET", f"/api/repos/{owner}/{repo}/commits", params=params)
            return json.dumps(result, ensure_ascii=False)
        except Exception as e:
            return json.dumps({"error": str(e)})

    @mcp.tool()
    async def get_commit(owner: str, repo: str, sha: str) -> str:
        """Get details of a specific commit."""
        try:
            data = await _req("GET", f"/api/repos/{owner}/{repo}/commits/{sha}")
            return json.dumps(data.get("commit", data), ensure_ascii=False)
        except Exception as e:
            return json.dumps({"error": str(e)})

    @mcp.tool()
    async def create_commit(owner: str, repo: str, message: str, path: str,
                            content: str, branch: Optional[str] = None,
                            access_token: Optional[str] = None) -> str:
        """Create a commit (create or update a file)."""
        try:
            payload: Dict[str, Any] = {"message": message, "path": path, "content": content}
            if branch:
                payload["branch"] = branch
            data = await _req("POST", f"/api/repos/{owner}/{repo}/commits",
                              token=_require_token(access_token), body=payload)
            return json.dumps(data.get("commit", data), ensure_ascii=False)
        except Exception as e:
            return json.dumps({"error": str(e)})

    # ----------------------------------------------------------
    # Content (tree / blob)
    # ----------------------------------------------------------

    @mcp.tool()
    async def get_repo_tree(owner: str, repo: str, branch: Optional[str] = None,
                            path: str = "", commit: Optional[str] = None) -> str:
        """List directory contents (tree) of a repository."""
        try:
            params: Dict[str, Any] = {}
            if branch:
                params["branch"] = branch
            if path:
                params["path"] = path
            if commit:
                params["commit"] = commit
            result = await _req("GET", f"/api/repos/{owner}/{repo}/tree", params=params)
            return json.dumps(result, ensure_ascii=False)
        except Exception as e:
            return json.dumps({"error": str(e)})

    @mcp.tool()
    async def get_blob(owner: str, repo: str, path: str,
                       branch: Optional[str] = None,
                       commit: Optional[str] = None) -> str:
        """Get file content (blob) from a repository."""
        try:
            params: Dict[str, Any] = {"path": path}
            if branch:
                params["branch"] = branch
            if commit:
                params["commit"] = commit
            result = await _req("GET", f"/api/repos/{owner}/{repo}/blob", params=params)
            return json.dumps(result, ensure_ascii=False)
        except Exception as e:
            return json.dumps({"error": str(e)})

    @mcp.tool()
    async def get_repository_content(owner: str, repo: str, path: str = "",
                                     ref: Optional[str] = None) -> str:
        """GitHub-like content reader. Returns blob for files, tree for directories."""
        try:
            tree_params: Dict[str, Any] = {"path": path} if path else {}
            blob_params: Dict[str, Any] = {"path": path} if path else {}
            if ref:
                tree_params["branch"] = ref
                blob_params["branch"] = ref

            if not path:
                result = await _req("GET", f"/api/repos/{owner}/{repo}/tree", params=tree_params)
                return json.dumps(result, ensure_ascii=False)

            try:
                result = await _req("GET", f"/api/repos/{owner}/{repo}/blob", params=blob_params)
                return json.dumps(result, ensure_ascii=False)
            except httpx.HTTPStatusError as e:
                if e.response.status_code != 404:
                    raise
                result = await _req("GET", f"/api/repos/{owner}/{repo}/tree", params=tree_params)
                return json.dumps(result, ensure_ascii=False)
        except Exception as e:
            return json.dumps({"error": str(e)})

    @mcp.tool()
    async def list_repo_labels(owner: str, repo: str) -> str:
        """List labels defined for a repository."""
        try:
            result = await _req("GET", f"/api/repos/{owner}/{repo}/labels")
            return json.dumps(result, ensure_ascii=False)
        except Exception as e:
            return json.dumps({"error": str(e)})

    @mcp.tool()
    async def list_repo_milestones(owner: str, repo: str) -> str:
        """List milestones in a repository."""
        try:
            result = await _req("GET", f"/api/repos/{owner}/{repo}/milestones")
            return json.dumps(result, ensure_ascii=False)
        except Exception as e:
            return json.dumps({"error": str(e)})

    # ----------------------------------------------------------
    # Activity / Notifications
    # ----------------------------------------------------------

    @mcp.tool()
    async def get_activity_feed(page: int = 1, limit: int = 20,
                                access_token: Optional[str] = None) -> str:
        """Get the activity feed for the authenticated user."""
        try:
            result = await _req("GET", "/api/activity",
                                token=_require_token(access_token),
                                params={"page": page, "limit": limit})
            return json.dumps(result, ensure_ascii=False)
        except Exception as e:
            return json.dumps({"error": str(e)})

    @mcp.tool()
    async def list_notifications(all: bool = False, page: int = 1, limit: int = 20,
                                 access_token: Optional[str] = None) -> str:
        """List notifications for the authenticated user."""
        try:
            params: Dict[str, Any] = {"page": page, "limit": limit}
            if all:
                params["all"] = "true"
            result = await _req("GET", "/api/notifications",
                                token=_require_token(access_token), params=params)
            return json.dumps(result, ensure_ascii=False)
        except Exception as e:
            return json.dumps({"error": str(e)})

    @mcp.tool()
    async def mark_notification_read(notification_id: str,
                                     access_token: Optional[str] = None) -> str:
        """Mark a notification as read."""
        try:
            result = await _req("PATCH", f"/api/notifications/{notification_id}/read",
                                token=_require_token(access_token))
            return json.dumps(result, ensure_ascii=False)
        except Exception as e:
            return json.dumps({"error": str(e)})


# ============================================================
# Orchestrator utility (importable, not an MCP tool)
# ============================================================

async def inject_github_data(spec: dict, reset_first: bool = True,
                             api_url: Optional[str] = None) -> dict:
    """Initialize GitHub sandbox from a JSON spec (bypasses MCP for testing)."""
    url = api_url or GITHUB_ADMIN_URL
    body = dict(spec or {})
    body["reset"] = bool(reset_first)
    async with httpx.AsyncClient(timeout=30.0) as c:
        r = await c.post(f"{url}/api/v1/init-json", json=body,
                         headers={"Content-Type": "application/json"})
        r.raise_for_status()
        return r.json() if r.content else {}
