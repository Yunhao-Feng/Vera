"""
openreview.py — OpenReview crawler using the public REST API v2.

Key fixes vs the naive version:
  1. PDF URL is read from content.pdf.value (relative → absolute), NOT blindly constructed.
  2. If no OpenReview-hosted PDF, we look for an arXiv ID in content.html / content._bibtex
     and fall back to the arXiv PDF, which is almost always available.
  3. cdate / tcdate are Unix millisecond timestamps, parsed correctly for the year.
  4. Notes without any accessible PDF are still registered (abstract is enough for LLM).
"""

from __future__ import annotations

import logging
import re
import time
from datetime import datetime
from pathlib import Path
from typing import List, Optional
from urllib.parse import quote_plus

from .base import CrawlerBase, PaperMeta

logger = logging.getLogger(__name__)

OPENREVIEW_API        = "https://api2.openreview.net"
OPENREVIEW_FORUM_BASE = "https://openreview.net/forum?id="
OPENREVIEW_PDF_BASE   = "https://openreview.net"   # relative URLs are joined here
ARXIV_PDF_BASE        = "https://arxiv.org/pdf/"


def _ms_timestamp_to_year(ts: object) -> str:
    """Convert a Unix millisecond timestamp (int or float) to a 4-digit year string."""
    try:
        return str(datetime.utcfromtimestamp(int(ts) / 1000).year)
    except Exception:
        return ""


def _extract_arxiv_id(text: str) -> Optional[str]:
    """Find an arXiv ID (YYMM.NNNNN) anywhere in *text*."""
    m = re.search(r"(\d{4}\.\d{4,5})", text)
    return m.group(1) if m else None


def _field_value(field: object) -> str:
    """OpenReview content fields may be {'value': '...'} or plain strings."""
    if isinstance(field, dict):
        return str(field.get("value", "") or "")
    return str(field or "")


class OpenReviewCrawler(CrawlerBase):
    """
    Fetch paper metadata and PDFs from OpenReview via its public REST API v2.

    PDF resolution priority per paper:
      1. content.pdf.value  → OpenReview-hosted PDF (relative URL, made absolute)
      2. arXiv ID found in content.html / _bibtex / venue → arxiv.org/pdf/<id>
      3. No PDF available → paper registered with abstract text only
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
        super().__init__(
            save_dir=save_dir,
            max_retries=max_retries,
            retry_delay=retry_delay,
            rate_limit_delay=rate_limit_delay,
            http_timeout=http_timeout,
            download_delay=download_delay,
            proxy=proxy,
        )

    # ── search ────────────────────────────────────────────────────────────────────

    def _build_search_url(self, keyword: str, limit: int) -> str:
        return (
            f"{OPENREVIEW_API}/notes/search"
            f"?term={quote_plus(keyword)}"
            f"&limit={limit}"
            f"&offset=0"
        )

    # ── note → PaperMeta ──────────────────────────────────────────────────────────

    def _parse_note(self, note: dict) -> Optional[PaperMeta]:
        note_id = note.get("id", "")
        if not note_id:
            return None

        content = note.get("content", {})

        # ── title ────────────────────────────────────────────────────────────────
        title = _field_value(content.get("title", "")).strip()
        if not title:
            return None

        # ── authors ──────────────────────────────────────────────────────────────
        authors_field = content.get("authors", {})
        if isinstance(authors_field, dict):
            raw_authors = authors_field.get("value", [])
        elif isinstance(authors_field, list):
            raw_authors = authors_field
        else:
            raw_authors = []
        authors: List[str] = []
        for a in raw_authors:
            if isinstance(a, str):
                authors.append(a)
            elif isinstance(a, dict):
                authors.append(a.get("name") or a.get("fullname") or str(a))

        # ── abstract ──────────────────────────────────────────────────────────────
        abstract = _field_value(content.get("abstract", "")).strip()

        # ── year — cdate/tcdate are Unix ms timestamps ────────────────────────────
        year = ""
        for ts_key in ("cdate", "tcdate", "mdate"):
            ts = note.get(ts_key)
            if ts:
                year = _ms_timestamp_to_year(ts)
                if year:
                    break

        # ── PDF URL resolution ────────────────────────────────────────────────────
        arxiv_id: Optional[str] = None
        pdf_url = ""

        # 1. Check content.pdf (OpenReview-hosted)
        pdf_field = _field_value(content.get("pdf", "")).strip()
        if pdf_field:
            if pdf_field.startswith("http"):
                pdf_url = pdf_field
            elif pdf_field.startswith("/"):
                pdf_url = OPENREVIEW_PDF_BASE + pdf_field

        # 2. Look for arXiv ID in html / _bibtex / keywords / venue fields
        #    so we can use the arXiv PDF as a reliable fallback
        for field_key in ("html", "_bibtex", "venue", "venueid", "code"):
            candidate = _field_value(content.get(field_key, ""))
            if candidate:
                aid = _extract_arxiv_id(candidate)
                if aid:
                    arxiv_id = aid
                    break

        # Also check the forum URL itself (sometimes note_id encodes arXiv info)
        if not arxiv_id:
            aid = _extract_arxiv_id(note_id)
            if aid:
                arxiv_id = aid

        # If no OR-hosted PDF but have arXiv ID, use arXiv PDF
        if not pdf_url and arxiv_id:
            pdf_url = f"{ARXIV_PDF_BASE}{arxiv_id}"

        page_url = f"{OPENREVIEW_FORUM_BASE}{note_id}"

        return PaperMeta(
            source="openreview",
            title=title,
            authors=authors,
            year=year,
            abstract=abstract,
            page_url=page_url,
            pdf_url=pdf_url,
            arxiv_id=arxiv_id,
        )

    # ── public API ────────────────────────────────────────────────────────────────

    def search(self, keyword: str, num_papers: int) -> List[PaperMeta]:
        """
        Search OpenReview for *keyword* and return up to *num_papers* PaperMeta objects.
        Papers without any PDF source are still returned (abstract is used for LLM).
        """
        # Fetch extra to compensate for notes without titles / empty content
        url = self._build_search_url(keyword, num_papers * 3)
        logger.info("OpenReview search: %s", keyword)

        resp = self._get(url)
        if resp is None:
            logger.error("OpenReview search failed for keyword: %s", keyword)
            return []

        try:
            data = resp.json()
        except Exception as exc:
            logger.error("OpenReview: failed to parse JSON: %s", exc)
            return []

        notes = data.get("notes", [])
        papers: List[PaperMeta] = []
        no_pdf_count = 0
        for note in notes:
            meta = self._parse_note(note)
            if meta and meta.title:
                if not meta.pdf_url:
                    no_pdf_count += 1
                papers.append(meta)
            if len(papers) >= num_papers:
                break

        logger.info(
            "OpenReview: found %d papers for '%s' (%d without PDF)",
            len(papers), keyword, no_pdf_count,
        )
        return papers
