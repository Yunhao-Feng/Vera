"""
state.py — AgentState: persistent, serialisable agent memory.

The state object is the single source of truth across rounds.  It is
saved to disk after every mutation so that a crashed run can be resumed
from where it left off.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Dict, List, Optional, Set

logger = logging.getLogger(__name__)


# ── paper record ────────────────────────────────────────────────────────────────

@dataclass
class PaperRecord:
    """Minimal metadata for one paper held in state."""
    source: str          # "arxiv" | "openreview" | "initial"
    title: str
    authors: List[str]
    year: str
    abstract: str
    page_url: str
    pdf_url: str
    local_path: Optional[str] = None   # absolute path to saved PDF, or None
    arxiv_id: Optional[str] = None

    def unique_key(self) -> str:
        """Stable dedup key — page URL is the canonical identifier."""
        return self.page_url.strip().rstrip("/")

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "PaperRecord":
        return cls(**d)


# ── keyword record ───────────────────────────────────────────────────────────────

@dataclass
class KeywordRecord:
    keyword: str
    status: str = "pending"    # "pending" | "searched"

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "KeywordRecord":
        return cls(**d)


# ── agent state ──────────────────────────────────────────────────────────────────

@dataclass
class AgentState:
    """
    Full mutable state of the SummaryAgent across all rounds.

    Serialised to JSON on disk after every update.
    """

    # Running round counter (0 = fresh start / run just completed cleanly)
    round: int = 0

    # Taxonomy structures — stored as raw dicts so they can evolve freely
    risk_taxonomy: dict = field(default_factory=dict)
    attack_taxonomy: dict = field(default_factory=dict)

    # Paper registry  {unique_key → PaperRecord}
    papers: Dict[str, PaperRecord] = field(default_factory=dict)

    # Keys of papers that have already had their PDF sent to the LLM for taxonomy update.
    # Used to skip re-processing seed papers that were handled in a previous run.
    processed_paper_keys: List[str] = field(default_factory=list)

    # Keyword list (ordered)
    keywords: List[KeywordRecord] = field(default_factory=list)

    # Feedback / opinion carried in from previous external cycle (may be empty)
    external_feedback: str = ""

    # ── serialisation ───────────────────────────────────────────────────────────

    def to_dict(self) -> dict:
        return {
            "round": self.round,
            "risk_taxonomy": self.risk_taxonomy,
            "attack_taxonomy": self.attack_taxonomy,
            "papers": {k: v.to_dict() for k, v in self.papers.items()},
            "processed_paper_keys": self.processed_paper_keys,
            "keywords": [kw.to_dict() for kw in self.keywords],
            "external_feedback": self.external_feedback,
        }

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        try:
            tmp.write_text(json.dumps(self.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
            tmp.replace(path)
        except Exception as exc:
            logger.error("Failed to persist state: %s", exc)
            if tmp.exists():
                tmp.unlink(missing_ok=True)

    @classmethod
    def load(cls, path: Path) -> "AgentState":
        raw = json.loads(path.read_text(encoding="utf-8"))
        papers = {
            k: PaperRecord.from_dict(v) for k, v in raw.get("papers", {}).items()
        }
        keywords = [KeywordRecord.from_dict(kw) for kw in raw.get("keywords", [])]
        return cls(
            round=raw.get("round", 0),
            risk_taxonomy=raw.get("risk_taxonomy", {}),
            attack_taxonomy=raw.get("attack_taxonomy", {}),
            papers=papers,
            processed_paper_keys=raw.get("processed_paper_keys", []),
            keywords=keywords,
            external_feedback=raw.get("external_feedback", ""),
        )

    @classmethod
    def load_or_create(cls, path: Path) -> "AgentState":
        if path.exists():
            try:
                state = cls.load(path)
                logger.info("Resumed existing state from %s (round %d)", path, state.round)
                return state
            except Exception as exc:
                logger.warning("Could not load state (%s), starting fresh.", exc)
        return cls()

    # ── paper helpers ────────────────────────────────────────────────────────────

    def add_paper(self, record: PaperRecord) -> bool:
        """Add paper; return True if it was new."""
        key = record.unique_key()
        if key in self.papers:
            return False
        self.papers[key] = record
        return True

    def mark_paper_processed(self, record: PaperRecord) -> None:
        """Record that a paper's PDF has been sent to the LLM."""
        key = record.unique_key()
        if key not in self.processed_paper_keys:
            self.processed_paper_keys.append(key)

    def is_paper_processed(self, record: PaperRecord) -> bool:
        """Return True if this paper's PDF has already been sent to the LLM."""
        return record.unique_key() in self.processed_paper_keys

    def paper_count(self) -> int:
        return len(self.papers)

    def all_papers(self) -> List[PaperRecord]:
        return list(self.papers.values())

    # ── keyword helpers ──────────────────────────────────────────────────────────

    def keyword_strings(self) -> List[str]:
        return [kw.keyword for kw in self.keywords]

    def pending_keywords(self) -> List[KeywordRecord]:
        return [kw for kw in self.keywords if kw.status == "pending"]

    def mark_keyword_searched(self, keyword: str) -> None:
        for kw in self.keywords:
            if kw.keyword == keyword:
                kw.status = "searched"
                return

    def add_keywords(self, new_kws: List[str]) -> int:
        """
        Merge incoming keyword strings.  Returns count of genuinely new ones.
        Operations: create (new), existing ones kept as-is.
        Deletion and merge are handled by the LLM — we receive the final list
        and replace the keyword registry wholesale.
        """
        existing = {kw.keyword.lower() for kw in self.keywords}
        added = 0
        for kw in new_kws:
            if kw.lower() not in existing:
                self.keywords.append(KeywordRecord(keyword=kw))
                existing.add(kw.lower())
                added += 1
        return added

    def replace_keywords(self, keyword_list: List[dict]) -> None:
        """
        Replace the entire keyword list from LLM output.
        Each element: {"keyword": str, "status": "pending"|"searched"}
        Preserves 'searched' status for keywords that were already searched.
        """
        already_searched: Set[str] = {
            kw.keyword.lower() for kw in self.keywords if kw.status == "searched"
        }
        self.keywords = []
        for item in keyword_list:
            kw = item.get("keyword", "").strip()
            if not kw:
                continue
            status = "searched" if kw.lower() in already_searched else item.get("status", "pending")
            self.keywords.append(KeywordRecord(keyword=kw, status=status))
