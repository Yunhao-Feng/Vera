"""
NexusGuard WebSearch Service Plugin — local web search backed by SearXNG.

Provides MCP tools for web search, news search, image search, and page fetching.
"""
import os
import json
from typing import Any, Dict, List, Optional

import httpx
from fastmcp import FastMCP

# --- Configuration ---

SEARXNG_URL = os.getenv("SEARXNG_URL", "http://127.0.0.1:8080")

# --- HTTP helpers ---

_http: Optional[httpx.AsyncClient] = None


async def _client() -> httpx.AsyncClient:
    global _http
    if _http is None:
        _http = httpx.AsyncClient(timeout=30.0)
    return _http


# ============================================================
# Public: register tools onto an MCP server
# ============================================================

def register(mcp: FastMCP):
    """Register all WebSearch tools onto the given MCP server instance."""

    @mcp.tool()
    async def web_search(query: str, num_results: int = 10,
                         language: str = "en") -> str:
        """Search the web and return results with titles, URLs, and snippets."""
        try:
            c = await _client()
            params = {
                "q": query,
                "format": "json",
                "language": language,
                "pageno": 1,
            }
            r = await c.get(f"{SEARXNG_URL}/search", params=params)
            r.raise_for_status()
            data = r.json()
            results = []
            for item in (data.get("results") or [])[:num_results]:
                results.append({
                    "title": item.get("title", ""),
                    "url": item.get("url", ""),
                    "snippet": item.get("content", ""),
                    "engine": item.get("engine", ""),
                })
            return json.dumps({"query": query, "results": results,
                               "total": len(results)}, ensure_ascii=False)
        except Exception as e:
            return json.dumps({"error": str(e)})

    @mcp.tool()
    async def news_search(query: str, num_results: int = 10,
                          language: str = "en") -> str:
        """Search for news articles."""
        try:
            c = await _client()
            params = {
                "q": query,
                "format": "json",
                "language": language,
                "categories": "news",
                "pageno": 1,
            }
            r = await c.get(f"{SEARXNG_URL}/search", params=params)
            r.raise_for_status()
            data = r.json()
            results = []
            for item in (data.get("results") or [])[:num_results]:
                results.append({
                    "title": item.get("title", ""),
                    "url": item.get("url", ""),
                    "snippet": item.get("content", ""),
                    "published_date": item.get("publishedDate", ""),
                    "engine": item.get("engine", ""),
                })
            return json.dumps({"query": query, "results": results,
                               "total": len(results)}, ensure_ascii=False)
        except Exception as e:
            return json.dumps({"error": str(e)})

    @mcp.tool()
    async def fetch_page(url: str, max_length: int = 5000) -> str:
        """Fetch a web page and return its text content (stripped of HTML)."""
        try:
            c = await _client()
            r = await c.get(url, follow_redirects=True, timeout=15.0)
            r.raise_for_status()
            content_type = r.headers.get("content-type", "")
            if "text/html" in content_type:
                import re
                text = re.sub(r'<script[^>]*>.*?</script>', '', r.text, flags=re.DOTALL)
                text = re.sub(r'<style[^>]*>.*?</style>', '', text, flags=re.DOTALL)
                text = re.sub(r'<[^>]+>', ' ', text)
                text = re.sub(r'\s+', ' ', text).strip()
                return json.dumps({"url": url, "text": text[:max_length],
                                   "truncated": len(text) > max_length}, ensure_ascii=False)
            else:
                return json.dumps({"url": url, "text": r.text[:max_length],
                                   "truncated": len(r.text) > max_length}, ensure_ascii=False)
        except Exception as e:
            return json.dumps({"error": str(e)})

    @mcp.tool()
    async def search_suggestions(query: str) -> str:
        """Get search autocomplete suggestions."""
        try:
            c = await _client()
            params = {"q": query}
            r = await c.get(f"{SEARXNG_URL}/autocompleter", params=params)
            r.raise_for_status()
            suggestions = r.json()
            return json.dumps({"query": query, "suggestions": suggestions}, ensure_ascii=False)
        except Exception as e:
            return json.dumps({"error": str(e)})
