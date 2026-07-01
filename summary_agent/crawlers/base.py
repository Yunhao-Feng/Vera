"""
base.py — Abstract crawler base and shared PaperMeta dataclass.

All crawlers inherit CrawlerBase which provides:
  - A pre-configured requests.Session with standard headers
  - Fixed-delay retry logic for HTTP requests
  - PDF download with magic-byte validation
"""

from __future__ import annotations

import logging
import os
import re
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

import requests

logger = logging.getLogger(__name__)

BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.5",
}


# ── paper metadata ───────────────────────────────────────────────────────────────

@dataclass
class PaperMeta:
    """Crawler-facing paper metadata (richer than AgentState.PaperRecord)."""
    source: str          # "arxiv" | "openreview"
    title: str
    authors: List[str] = field(default_factory=list)
    year: str = ""
    abstract: str = ""
    page_url: str = ""
    pdf_url: str = ""
    arxiv_id: Optional[str] = None

    def unique_key(self) -> str:
        return self.page_url.strip().rstrip("/")


# ── helpers ──────────────────────────────────────────────────────────────────────

def sanitize_filename(name: str, max_len: int = 120) -> str:
    name = re.sub(r'[<>:"/\\|?*\n\r\t]', "_", name)
    name = re.sub(r"\s+", " ", name).strip()
    return name[:max_len]


# ── base crawler ─────────────────────────────────────────────────────────────────

class CrawlerBase(ABC):
    """
    Abstract base class for paper crawlers.

    Subclasses implement `search(keyword, num_papers)` → List[PaperMeta]
    and optionally override download behaviour.
    """

    def __init__(
        self,
        save_dir: Path,
        max_retries: int = 3,
        retry_delay: float = 5.0,
        rate_limit_delay: float = 30.0,
        http_timeout: int = 30,
        download_delay: float = 1.5,
        proxy: Optional[str] = None,
    ) -> None:
        self.save_dir = save_dir
        self.max_retries = max_retries
        self.retry_delay = retry_delay
        self.rate_limit_delay = rate_limit_delay
        self.http_timeout = http_timeout
        self.download_delay = download_delay
        self.session = self._make_session(proxy)

    # ── session & HTTP helpers ───────────────────────────────────────────────────

    def _make_session(self, proxy: Optional[str]) -> requests.Session:
        s = requests.Session()
        s.headers.update(BROWSER_HEADERS)
        if proxy:
            s.proxies = {"http": proxy, "https": proxy}
        return s

    def _get(self, url: str, **kwargs) -> Optional[requests.Response]:
        """GET with fixed-delay retry. Returns None on persistent failure."""
        timeout = kwargs.pop("timeout", self.http_timeout)
        total = self.max_retries + 1
        for attempt in range(total):
            try:
                resp = self.session.get(url, timeout=timeout, **kwargs)
                resp.raise_for_status()
                return resp
            except requests.exceptions.HTTPError as exc:
                code = exc.response.status_code if exc.response is not None else 0
                logger.warning("HTTP %d fetching %s (attempt %d/%d)", code, url, attempt + 1, total)
                if code in (400, 403, 404):
                    return None          # permanent — don't retry
                if code == 429:
                    # Rate limited — wait longer, then retry
                    if attempt < self.max_retries:
                        logger.info("Rate limited (429), waiting %ds before retry...", self.rate_limit_delay)
                        time.sleep(self.rate_limit_delay)
                    continue
            except (requests.exceptions.ConnectionError, requests.exceptions.Timeout) as exc:
                logger.warning("Network error fetching %s: %s (attempt %d/%d)", url, exc, attempt + 1, total)
            if attempt < self.max_retries:
                time.sleep(self.retry_delay)
        return None

    # ── PDF download ─────────────────────────────────────────────────────────────

    def download_pdf(self, url: str, filepath: Path) -> bool:
        """
        Download a PDF to *filepath*.  Validates PDF magic bytes.
        Returns True on success.
        """
        if filepath.exists() and filepath.stat().st_size > 1024:
            # Validate existing file
            with open(filepath, "rb") as fh:
                if fh.read(4) == b"%PDF":
                    logger.debug("PDF already exists: %s", filepath)
                    return True

        try:
            resp = self.session.get(
                url,
                timeout=max(self.http_timeout, 60),
                stream=True,
                allow_redirects=True,
            )
            if resp.status_code != 200:
                logger.warning("HTTP %d downloading PDF %s", resp.status_code, url)
                return False

            content_type = resp.headers.get("Content-Type", "")
            if "html" in content_type.lower():
                logger.warning("PDF URL %s returned HTML, skipping", url)
                return False

            filepath.parent.mkdir(parents=True, exist_ok=True)
            tmp = filepath.with_suffix(".tmp")
            downloaded = 0
            with open(tmp, "wb") as fh:
                for chunk in resp.iter_content(chunk_size=16384):
                    if chunk:
                        fh.write(chunk)
                        downloaded += len(chunk)

            if downloaded < 1024:
                tmp.unlink(missing_ok=True)
                logger.warning("PDF %s too small (%d bytes)", url, downloaded)
                return False

            with open(tmp, "rb") as fh:
                if fh.read(4) != b"%PDF":
                    tmp.unlink(missing_ok=True)
                    logger.warning("URL %s did not return a valid PDF", url)
                    return False

            tmp.replace(filepath)
            logger.info("Downloaded PDF: %s (%.1f KB)", filepath.name, downloaded / 1024)
            return True

        except Exception as exc:
            logger.error("Exception downloading %s: %s", url, exc)
            if "tmp" in dir() and tmp.exists():
                tmp.unlink(missing_ok=True)
            return False

    def download_papers(
        self,
        papers: List[PaperMeta],
        already_downloaded: set,
    ) -> List[PaperMeta]:
        """
        Download PDFs for a list of PaperMeta objects.
        Returns list of metas whose PDF was successfully downloaded (or already existed).
        Skips papers whose page_url is in already_downloaded.
        """
        self.save_dir.mkdir(parents=True, exist_ok=True)
        downloaded = []
        for i, paper in enumerate(papers):
            if paper.unique_key() in already_downloaded:
                logger.debug("Skipping already-known paper: %s", paper.title[:60])
                continue
            if not paper.pdf_url:
                logger.debug("No PDF URL for: %s", paper.title[:60])
                continue

            safe_title = sanitize_filename(paper.title)
            id_part = paper.arxiv_id or re.sub(r"[^\w]", "_", safe_title[:40])
            filename = f"{id_part}_{safe_title}.pdf"
            filepath = self.save_dir / filename

            ok = self.download_pdf(paper.pdf_url, filepath)
            if ok:
                paper._local_path = str(filepath)
                downloaded.append(paper)

            if i < len(papers) - 1:
                time.sleep(self.download_delay)

        return downloaded

    # ── abstract ────────────────────────────────────────────────────────────────

    @abstractmethod
    def search(self, keyword: str, num_papers: int) -> List[PaperMeta]:
        """Search for papers matching *keyword* and return metadata list."""
        ...
