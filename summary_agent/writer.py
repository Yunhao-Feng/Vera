"""
writer.py — Output file writers for all agent artifacts.

Outputs:
  output/risk_taxonomy.json    — three-level risk/goal taxonomy (defender's view)
  output/attack_taxonomy.json  — flat attack-method taxonomy (attacker's view)
  output/keywords.json         — current keyword list with searched/pending status
  output/paper_titles.txt      — human-readable paper list
  output/papers_metadata.csv   — full paper metadata table
"""

from __future__ import annotations

import csv
import json
import logging
from pathlib import Path
from typing import List

from .config import AgentConfig
from .state import AgentState

logger = logging.getLogger(__name__)


def _ensure_parent(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)


def write_risk_taxonomy(cfg: AgentConfig, risk_taxonomy: list) -> None:
    """
    Write the risk taxonomy — a three-level tree of harmful outcomes
    from the defender's perspective (what can go wrong / what is the target).

    Structure: Domain → Category → Leaf (concrete risk with description).
    """
    path = cfg.output_path("risk_taxonomy")
    _ensure_parent(path)
    data = {
        "version": "1.0",
        "description": (
            "Risk taxonomy for LLM-based AI agent security (defender's lens). "
            "Each entry describes a harmful OUTCOME — what gets compromised, what the victim suffers. "
            "Three levels: Level 1 = broad security domain, "
            "Level 2 = risk category, Level 3 = concrete risk leaf with description."
        ),
        "taxonomy": risk_taxonomy,
    }
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    logger.info("Wrote risk taxonomy (%d top-level domains) → %s", len(risk_taxonomy), path)


def write_attack_taxonomy(cfg: AgentConfig, attack_taxonomy: list) -> None:
    """
    Write the attack taxonomy — a flat list of named attack methods/techniques
    from the attacker's perspective (how attacks are executed).

    Each entry describes a distinct exploitation technique, links to risk leaf IDs
    via 'targets', and cites supporting papers.
    """
    path = cfg.output_path("attack_taxonomy")
    _ensure_parent(path)
    data = {
        "version": "1.0",
        "description": (
            "Attack taxonomy for LLM-based AI agent security (attacker's lens). "
            "Each entry describes an exploitation TECHNIQUE — the mechanism, attacker steps, "
            "and exploited surface. 'targets' links to risk taxonomy leaf IDs."
        ),
        "taxonomy": attack_taxonomy,
    }
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    logger.info("Wrote attack taxonomy (%d methods) → %s", len(attack_taxonomy), path)


def write_keywords(cfg: AgentConfig, state: AgentState) -> None:
    """
    Write the keyword list as JSON so it can be read back on the next run.
    Each entry: {"keyword": str, "status": "pending"|"searched"}.
    """
    path = cfg.output_path("keywords")
    _ensure_parent(path)

    searched = sum(1 for kw in state.keywords if kw.status == "searched")
    data = {
        "total": len(state.keywords),
        "searched": searched,
        "pending": len(state.keywords) - searched,
        "keywords": [{"keyword": kw.keyword, "status": kw.status} for kw in state.keywords],
    }
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    logger.info(
        "Wrote keywords (%d total, %d pending) → %s",
        len(state.keywords), len(state.keywords) - searched, path,
    )


def write_paper_titles(cfg: AgentConfig, state: AgentState) -> None:
    path = cfg.output_path("paper_titles")
    _ensure_parent(path)

    papers = state.all_papers()
    lines = [f"Surveyed Papers ({len(papers)} total)", "=" * 72, ""]
    for i, p in enumerate(papers, 1):
        authors_str = ", ".join(p.authors[:4])
        if len(p.authors) > 4:
            authors_str += " et al."
        lines.append(f"[{i}] {p.title}")
        lines.append(f"    Authors: {authors_str or 'Unknown'}")
        lines.append(f"    Year: {p.year or 'N/A'}  Source: {p.source.capitalize()}")
        lines.append(f"    URL: {p.page_url}")
        lines.append("")

    path.write_text("\n".join(lines), encoding="utf-8")
    logger.info("Wrote paper titles → %s", path)


def write_papers_metadata_csv(cfg: AgentConfig, state: AgentState) -> None:
    path = cfg.output_path("papers_metadata")
    _ensure_parent(path)

    fieldnames = ["source", "title", "authors", "year", "abstract", "page_url", "pdf_url", "local_path"]
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for p in state.all_papers():
            writer.writerow({
                "source": p.source,
                "title": p.title,
                "authors": "; ".join(p.authors),
                "year": p.year,
                "abstract": p.abstract,
                "page_url": p.page_url,
                "pdf_url": p.pdf_url,
                "local_path": p.local_path or "",
            })
    logger.info("Wrote papers metadata CSV → %s", path)


def write_all_outputs(cfg: AgentConfig, state: AgentState) -> None:
    """Write all output artefacts in one call."""
    if isinstance(state.risk_taxonomy, list) and state.risk_taxonomy:
        write_risk_taxonomy(cfg, state.risk_taxonomy)
    if isinstance(state.attack_taxonomy, list) and state.attack_taxonomy:
        write_attack_taxonomy(cfg, state.attack_taxonomy)
    write_keywords(cfg, state)
    write_paper_titles(cfg, state)
    write_papers_metadata_csv(cfg, state)
