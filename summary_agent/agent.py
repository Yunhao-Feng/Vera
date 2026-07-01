"""
agent.py — SummaryAgent: the main orchestrator.

Inputs (all optional — agent starts fresh if absent):
  output/risk_taxonomy.json    — previous run's risk taxonomy (auto-loaded)
  output/attack_taxonomy.json  — previous run's attack taxonomy (auto-loaded)
  output/keywords.json         — previous run's keyword list (auto-loaded)
  feedback string              — user's correction/guidance after reviewing prior output

Outputs (written after every paper):
  output/risk_taxonomy.json    — three-level tree of harmful outcomes (defender's lens)
  output/attack_taxonomy.json  — flat list of attack techniques (attacker's lens)
  output/keywords.json         — keyword list with searched/pending status
  output/paper_titles.txt      — human-readable paper list
  output/papers_metadata.csv   — full paper metadata

Taxonomy distinction:
  Risk taxonomy  = WHAT can go wrong (targets / goals / harmful outcomes).
  Attack taxonomy = HOW it is done (exploitation techniques / methods).

Lifecycle:
  1. Initialise: auto-load prior taxonomy + keywords from output files if they exist.
     Register seed PDFs. Apply user feedback as context for this run.
  2. Round 0 — process seed papers one-by-one:
       For each paper with a local PDF:
         a. Send the PDF to the LLM → update both taxonomies (create/merge/update/delete).
         b. Update keyword list based on current taxonomy gaps.
         c. Persist state + write all outputs.
  3. Rounds 1+ — iterative collection:
       a. Pick pending keywords, search OpenReview, download PDFs.
       b. Process each new paper one-by-one (same as step 2).
       c. Check stopping conditions.
  4. Finalise: write all outputs.

Paper → LLM:
  Each call sends exactly ONE paper as a base64-encoded PDF file block.
  PDFs exceeding size_limit_mb are skipped (no abstract fallback).

State is persisted after every paper for crash-recovery.
"""

from __future__ import annotations

import base64
import json
import logging
import re
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

import openai

from .client import LLMClient
from .config import AgentConfig
from .crawlers import OpenReviewCrawler, PaperMeta
from .prompts import build_taxonomy_messages_for_paper, build_update_keywords_messages
from .state import AgentState, KeywordRecord, PaperRecord
from .tools import GENERATE_TAXONOMY_TOOL, UPDATE_KEYWORDS_TOOL
from .writer import write_all_outputs

logger = logging.getLogger(__name__)


# ── Taxonomy supporting_papers management ────────────────────────────────────────

def _collect_supporting_papers(taxonomy: Any) -> Dict[str, List[str]]:
    """Build {node_id: [papers]} from any taxonomy (risk tree or attack flat list)."""
    result: Dict[str, List[str]] = {}
    if not isinstance(taxonomy, list):
        return result
    stack = list(taxonomy)
    while stack:
        node = stack.pop()
        if not isinstance(node, dict):
            continue
        node_id = node.get("id", "")
        if node_id:
            result[node_id] = list(node.get("supporting_papers", []))
        for child in node.get("children", []):
            stack.append(child)
    return result


def _strip_supporting_papers(taxonomy: Any) -> Any:
    """
    Return a deep copy of taxonomy with all supporting_papers fields removed.
    Used to reduce prompt size — the LLM doesn't need them to make
    create/merge/update/delete decisions.
    """
    if isinstance(taxonomy, list):
        return [_strip_supporting_papers(n) for n in taxonomy]
    if isinstance(taxonomy, dict):
        return {
            k: _strip_supporting_papers(v)
            for k, v in taxonomy.items()
            if k != "supporting_papers"
        }
    return taxonomy


def _merge_supporting_papers(
    new_taxonomy: Any,
    old_lookup: Dict[str, List[str]],
) -> Any:
    """
    Walk new_taxonomy returned by the LLM and restore supporting_papers:
      - Existing node (ID in old_lookup): old papers + any new papers LLM added, deduped.
      - New node (ID not in old_lookup): keep whatever LLM returned.
    """
    if isinstance(new_taxonomy, list):
        return [_merge_supporting_papers(n, old_lookup) for n in new_taxonomy]
    if isinstance(new_taxonomy, dict):
        node_id = new_taxonomy.get("id", "")
        old_papers: List[str] = old_lookup.get(node_id, [])
        new_papers: List[str] = new_taxonomy.get("supporting_papers", [])
        # Merge preserving order, deduplicating
        merged: List[str] = list(old_papers)
        for p in new_papers:
            if p not in merged:
                merged.append(p)
        out: Dict[str, Any] = {}
        for k, v in new_taxonomy.items():
            if k == "supporting_papers":
                out[k] = merged
            elif k == "children":
                out[k] = _merge_supporting_papers(v, old_lookup)
            else:
                out[k] = v
        # Ensure supporting_papers key exists even if LLM omitted it
        if "supporting_papers" not in out:
            out["supporting_papers"] = merged
        return out
    return new_taxonomy


def _load_prior_taxonomy(path: Path) -> Optional[list]:
    """
    Load taxonomy list from a JSON output file written by a previous run.
    Returns None if the file does not exist or cannot be parsed.
    """
    if not path.exists():
        return None
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        # Our writer wraps the list under "taxonomy"
        taxonomy = raw.get("taxonomy")
        if isinstance(taxonomy, list) and taxonomy:
            return taxonomy
    except Exception as exc:
        logger.warning("Could not read prior taxonomy from %s: %s", path, exc)
    return None


def _load_prior_keywords(path: Path) -> Optional[List[Dict[str, str]]]:
    """
    Load keyword list from a JSON output file written by a previous run.
    Returns None if the file does not exist or cannot be parsed.
    """
    if not path.exists():
        return None
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        keywords = raw.get("keywords")
        if isinstance(keywords, list) and keywords:
            return keywords   # list of {"keyword": str, "status": str}
    except Exception as exc:
        logger.warning("Could not read prior keywords from %s: %s", path, exc)
    return None


class SummaryAgent:
    """
    Builds and iteratively refines a security taxonomy by processing
    papers one-by-one, sending each full PDF to the LLM.
    """

    def __init__(
        self,
        cfg: AgentConfig,
        initial_papers: Optional[List[Path]] = None,
        initial_keywords: Optional[List[str]] = None,
        feedback: str = "",
        proxy: Optional[str] = None,
    ) -> None:
        """
        Parameters
        ----------
        cfg               Loaded AgentConfig.
        initial_papers    Explicit list of seed PDF paths (overrides paper_dir scan).
        initial_keywords  Additional keywords to inject on top of any auto-loaded ones.
        feedback          User's correction/guidance after reviewing the prior run's output.
        proxy             Optional HTTP proxy URL.

        Prior-run outputs are loaded automatically:
          • output/risk_taxonomy.json    → state.risk_taxonomy    (if file exists & non-empty)
          • output/attack_taxonomy.json  → state.attack_taxonomy  (if file exists & non-empty)
          • output/keywords.json         → state.keywords         (if file exists & non-empty)
        Delete any of these files to make the agent treat that component as fresh.
        """
        self.cfg = cfg
        self.feedback = feedback.strip()

        self.client = LLMClient(cfg)

        # ── Load or create in-run crash-recovery state ────────────────────────
        # The state file (.agent_state.json) survives within a single run for
        # crash-recovery only.  Between runs the authoritative inputs are the
        # output/*.json files, which the user can edit or delete freely.
        self.state = AgentState.load_or_create(cfg.output_path("state"))
        self.state.external_feedback = self.feedback

        paper_dir = cfg.paper_dir_abs()
        crawler_kwargs = dict(
            save_dir=paper_dir,
            max_retries=cfg.collection.max_retries,
            retry_delay=cfg.collection.retry_delay,
            rate_limit_delay=cfg.collection.rate_limit_delay,
            http_timeout=cfg.collection.http_timeout,
            download_delay=cfg.collection.download_delay,
            proxy=proxy,
        )
        self.openreview = OpenReviewCrawler(**crawler_kwargs)

        # ── Restore from output files when state has no taxonomy/keywords ─────
        # This fires at the start of every new run (state is fresh) while
        # leaving crash-recovery state (mid-run, already has data) untouched.
        if not self.state.risk_taxonomy:
            prior_risk = _load_prior_taxonomy(cfg.output_path("risk_taxonomy"))
            if prior_risk is not None:
                self.state.risk_taxonomy = prior_risk
                logger.info(
                    "Restored risk taxonomy (%d top-level domains) from output file.",
                    len(prior_risk),
                )

        if not self.state.attack_taxonomy:
            prior_attack = _load_prior_taxonomy(cfg.output_path("attack_taxonomy"))
            if prior_attack is not None:
                self.state.attack_taxonomy = prior_attack
                logger.info(
                    "Restored attack taxonomy (%d methods) from output file.",
                    len(prior_attack),
                )

        if not self.state.keywords:
            prior_kws = _load_prior_keywords(cfg.output_path("keywords"))
            if prior_kws is not None:
                self.state.replace_keywords(prior_kws)
                logger.info(
                    "Restored keywords (%d total, %d pending) from output file.",
                    len(self.state.keywords),
                    len(self.state.pending_keywords()),
                )

        self._prior_taxonomy_loaded = bool(
            self.state.risk_taxonomy or self.state.attack_taxonomy
        )

        # ── Inject any user-supplied extra keywords ───────────────────────────
        if initial_keywords:
            added = self.state.add_keywords(initial_keywords)
            logger.info("Added %d user-provided keywords.", added)

        # ── Register seed PDFs (only newly-seen ones are added to state) ──────
        self._register_seed_papers(initial_papers)

        self._save_state()

    # ── state persistence ────────────────────────────────────────────────────────

    def _save_state(self) -> None:
        self.state.save(self.cfg.output_path("state"))

    # ── seed paper registration ──────────────────────────────────────────────────

    def _register_seed_papers(self, paths: Optional[List[Path]]) -> None:
        """Register local seed PDFs from the paper directory (metadata only, no network)."""
        paper_dir = self.cfg.paper_dir_abs()
        pdf_paths = paths or sorted(paper_dir.glob("*.pdf"))

        registered = 0
        for pdf_path in pdf_paths:
            if not pdf_path.exists():
                logger.warning("Seed paper not found: %s", pdf_path)
                continue

            name = pdf_path.stem
            arxiv_id = None
            title = name.replace("_", " ")
            id_match = re.search(r"(\d{4}\.\d{4,5})", name)
            if id_match:
                arxiv_id = id_match.group(1)
                title = re.sub(r"_?" + re.escape(arxiv_id) + r"_?", " ", name)
                title = re.sub(r"_", " ", title).strip(" -_")

            record = PaperRecord(
                source="initial",
                title=title,
                authors=[],
                year="",
                abstract="",
                page_url=f"https://arxiv.org/abs/{arxiv_id}" if arxiv_id else f"file://{pdf_path}",
                pdf_url=f"https://arxiv.org/pdf/{arxiv_id}" if arxiv_id else "",
                local_path=str(pdf_path),
                arxiv_id=arxiv_id,
            )
            if self.state.add_paper(record):
                registered += 1

        logger.info("Registered %d seed papers from %s.", registered, paper_dir)

    # ── PDF encoding ─────────────────────────────────────────────────────────────

    def _encode_pdf(self, record: PaperRecord) -> Optional[Dict[str, Any]]:
        """
        Encode a paper's local PDF as a base64 file block.
        Returns None if the file is missing, too large, or unreadable.
        """
        if not record.local_path:
            return None
        pdf_path = Path(record.local_path)
        if not pdf_path.exists():
            return None
        size_mb = pdf_path.stat().st_size / (1024 * 1024)
        if size_mb > self.cfg.llm_behaviour.size_limit_mb:
            logger.warning(
                "PDF too large (%.1f MB > %.1f MB limit), skipping: %s",
                size_mb, self.cfg.llm_behaviour.size_limit_mb, pdf_path.name,
            )
            return None
        try:
            b64 = base64.standard_b64encode(pdf_path.read_bytes()).decode("ascii")
            return {
                "type": "file",
                "file": {
                    "filename": pdf_path.name,
                    "file_data": f"data:application/pdf;base64,{b64}",
                },
            }
        except Exception as exc:
            logger.warning("Could not encode PDF %s: %s", pdf_path.name, exc)
            return None

    # ── single-paper taxonomy update ─────────────────────────────────────────────

    def _process_one_paper(
        self,
        record: PaperRecord,
        paper_index: int,
        total_papers: int,
    ) -> Optional[str]:
        """
        Send one paper's PDF to the LLM and update the taxonomy in-place.

        Returns convergence_assessment string, or None if the paper was skipped
        (no sendable PDF) or the LLM call failed.
        """
        pdf_block = self._encode_pdf(record)
        if pdf_block is None:
            logger.info(
                "  [%d/%d] Skipping '%s' — no sendable PDF.",
                paper_index, total_papers, record.title[:70],
            )
            return None

        is_first = (
            not self.state.risk_taxonomy
            and not self.state.attack_taxonomy
        )
        hints = {
            "level1_hint": self.cfg.taxonomy_hints.level1_hint,
            "level2_hint": self.cfg.taxonomy_hints.level2_hint,
            "level3_hint": self.cfg.taxonomy_hints.level3_hint,
            "attack_method_hint": self.cfg.taxonomy_hints.attack_method_hint,
        }

        # Strip supporting_papers before sending to LLM — they inflate context
        # significantly but are not needed for create/merge/update/delete decisions.
        # We restore them after the LLM responds.
        old_risk_papers   = _collect_supporting_papers(self.state.risk_taxonomy)
        old_attack_papers = _collect_supporting_papers(self.state.attack_taxonomy)
        slim_risk   = _strip_supporting_papers(self.state.risk_taxonomy)
        slim_attack = _strip_supporting_papers(self.state.attack_taxonomy)

        messages = build_taxonomy_messages_for_paper(
            paper_title=record.title,
            paper_index=paper_index,
            total_papers=total_papers,
            current_risk_taxonomy=slim_risk,
            current_attack_taxonomy=slim_attack,
            is_first=is_first,
            user_feedback=self.feedback,
            taxonomy_hints=hints,
        )

        # Inject the PDF block into the user message content
        system_msg = messages[0]
        user_text = messages[1]["content"]
        user_msg = {
            "role": "user",
            "content": [
                pdf_block,
                {"type": "text", "text": user_text},
            ],
        }

        result = None
        try:
            result = self.client.chat_with_tool_retry(
                messages=[system_msg, user_msg],
                tools=GENERATE_TAXONOMY_TOOL,
                tool_name="generate_taxonomy",
                max_tokens=self.cfg.llm_behaviour.max_tokens_taxonomy,
            )
        except (openai.BadRequestError, openai.APIStatusError) as exc:
            logger.warning(
                "  [%d/%d] API rejected PDF for '%s' (%s) — skipping.",
                paper_index, total_papers, record.title[:60], exc,
            )
            return None

        if result is None:
            logger.warning(
                "  [%d/%d] LLM returned no result for '%s' — skipping.",
                paper_index, total_papers, record.title[:60],
            )
            return None

        # Restore supporting_papers: merge old per-node lists with whatever
        # the LLM returned for this paper, then apply to state.
        risk = result.get("risk_taxonomy")
        attack = result.get("attack_taxonomy")
        if risk is not None:
            self.state.risk_taxonomy = _merge_supporting_papers(risk, old_risk_papers)
        if attack is not None:
            self.state.attack_taxonomy = _merge_supporting_papers(attack, old_attack_papers)

        self.state.mark_paper_processed(record)

        logger.info(
            "  [%d/%d] '%s' — %s",
            paper_index, total_papers, record.title[:60],
            result.get("rationale", "")[:150],
        )
        return result.get("convergence_assessment", "needs_more_papers")

    # ── keyword update ────────────────────────────────────────────────────────────

    def _update_keywords(self) -> None:
        """Ask LLM to update the keyword list based on current taxonomy gaps."""
        current_kws = [{"keyword": kw.keyword, "status": kw.status} for kw in self.state.keywords]
        messages = build_update_keywords_messages(
            current_keywords=current_kws,
            current_risk_taxonomy=self.state.risk_taxonomy,
            current_attack_taxonomy=self.state.attack_taxonomy,
            papers_processed=self.state.paper_count(),
            max_keywords=self.cfg.collection.max_keywords,
            user_feedback=self.feedback,
        )
        result = self.client.chat_with_tool_retry(
            messages=messages,
            tools=UPDATE_KEYWORDS_TOOL,
            tool_name="update_keywords",
            max_tokens=self.cfg.llm_behaviour.max_tokens_keywords,
        )
        if result is None:
            logger.warning("Keyword update returned no result — keeping current keywords.")
            return

        self.state.replace_keywords(result.get("keywords", []))
        logger.info(
            "Keywords updated: %d total (%d pending). %s",
            len(self.state.keywords),
            len(self.state.pending_keywords()),
            result.get("summary", "")[:150],
        )

    # ── paper collection ──────────────────────────────────────────────────────────

    def _collect_papers_for_round(self) -> List[PaperRecord]:
        """
        Pick pending keywords, search OpenReview, download PDFs,
        register new papers. Returns newly registered PaperRecords.
        """
        pending = self.state.pending_keywords()
        selected = pending[:self.cfg.collection.max_keywords_per_round]

        if not selected:
            logger.info("[Round %d] No pending keywords.", self.state.round)
            return []

        logger.info(
            "[Round %d] Searching %d keywords on OpenReview...",
            self.state.round, len(selected),
        )

        n_per_kw = self.cfg.collection.papers_per_keyword
        already_known = set(self.state.papers.keys())
        new_metas: List[PaperMeta] = []

        for kw_record in selected:
            kw = kw_record.keyword
            logger.info("  Searching: '%s'", kw)
            try:
                new_metas.extend(self.openreview.search(kw, n_per_kw))
            except Exception as exc:
                logger.warning("OpenReview search failed for '%s': %s", kw, exc)
            self.state.mark_keyword_searched(kw)

        # Deduplicate against known papers
        seen_keys: set = set()
        deduped: List[PaperMeta] = []
        for m in new_metas:
            key = m.unique_key()
            if key not in seen_keys and key not in already_known:
                seen_keys.add(key)
                deduped.append(m)

        logger.info(
            "[Round %d] Found %d unique new papers, downloading PDFs...",
            self.state.round, len(deduped),
        )

        try:
            self.openreview.download_papers(deduped, already_known)
        except Exception as exc:
            logger.warning("PDF download error: %s", exc)

        # Register all (with or without local PDF)
        new_records: List[PaperRecord] = []
        for meta in deduped:
            local_path = getattr(meta, "_local_path", None)
            record = PaperRecord(
                source=meta.source,
                title=meta.title,
                authors=meta.authors,
                year=meta.year,
                abstract=meta.abstract,
                page_url=meta.page_url,
                pdf_url=meta.pdf_url,
                local_path=local_path,
                arxiv_id=meta.arxiv_id,
            )
            if self.state.add_paper(record):
                new_records.append(record)

        self._save_state()
        logger.info(
            "[Round %d] Registered %d new papers (total: %d).",
            self.state.round, len(new_records), self.state.paper_count(),
        )
        return new_records

    # ── process a list of papers one-by-one ──────────────────────────────────────

    def _process_papers(self, records: List[PaperRecord], label: str) -> None:
        """
        Process each paper in *records* sequentially:
          1. Skip papers already processed in a previous run.
          2. Send PDF to LLM → update taxonomy.
          3. Update keywords after every paper so searches reflect the latest taxonomy.
          4. Persist state + write outputs.
        """
        unprocessed = [r for r in records if not self.state.is_paper_processed(r)]
        skipped = len(records) - len(unprocessed)
        if skipped:
            logger.info("%s skipping %d already-processed papers.", label, skipped)

        total = len(unprocessed)
        for idx, record in enumerate(unprocessed, 1):
            logger.info("%s paper %d/%d: '%s'", label, idx, total, record.title[:70])
            self._process_one_paper(record, idx, total)
            self._update_keywords()
            self._save_state()
            write_all_outputs(self.cfg, self.state)

    # ── stopping condition ────────────────────────────────────────────────────────

    def _should_stop(self) -> bool:
        """Stop only when the total paper count reaches max_papers."""
        n = self.state.paper_count()
        if n >= self.cfg.loop.max_papers:
            logger.info("Stop: paper count %d >= max_papers %d.", n, self.cfg.loop.max_papers)
            return True
        if not self.state.pending_keywords():
            logger.info("Stop: no pending keywords remaining.")
            return True
        return False

    # ── main run loop ─────────────────────────────────────────────────────────────

    def run(self) -> None:
        logger.info(
            "=== SummaryAgent starting | round=%d | papers=%d | keywords=%d ===",
            self.state.round, self.state.paper_count(), len(self.state.keywords),
        )

        # ── Round 0: process seed papers ─────────────────────────────────────────
        # ── Phase 1: process seed papers (any not yet processed) ─────────────
        seed_records = self.state.all_papers()
        unprocessed_seeds = [r for r in seed_records if not self.state.is_paper_processed(r)]

        if unprocessed_seeds:
            action = "Refining prior taxonomy with" if self._prior_taxonomy_loaded else "Processing"
            logger.info(
                "[Seed] %s %d new seed papers (%d total, %d already done)...",
                action, len(unprocessed_seeds), len(seed_records),
                len(seed_records) - len(unprocessed_seeds),
            )
            self._process_papers(unprocessed_seeds, label="[Seed]")
            write_all_outputs(self.cfg, self.state)
            self._save_state()
        elif not self.state.risk_taxonomy and not self.state.keywords:
            logger.error("Nothing to start from — provide seed PDFs or prior output files.")
            return
        else:
            logger.info("[Seed] All seed papers already processed, proceeding to search rounds.")

        # Ensure there are keywords to drive collection rounds
        if not self.state.keywords:
            logger.info("No keywords yet — generating initial keyword list from current taxonomy.")
            self._update_keywords()
            self._save_state()
            write_all_outputs(self.cfg, self.state)

        # ── Phase 2: iterative collection rounds ──────────────────────────────
        while True:
            logger.info(
                "=== Round %d | papers=%d | pending_kws=%d ===",
                self.state.round, self.state.paper_count(), len(self.state.pending_keywords()),
            )

            if self._should_stop():
                break

            new_records = self._collect_papers_for_round()

            if new_records:
                self._process_papers(new_records, label=f"[Round {self.state.round}]")
            else:
                logger.info("[Round %d] No new papers collected.", self.state.round)

            self._save_state()
            write_all_outputs(self.cfg, self.state)
            self.state.round += 1
            self._save_state()

        logger.info(
            "=== SummaryAgent finished | round=%d | papers=%d ===",
            self.state.round, self.state.paper_count(),
        )
        write_all_outputs(self.cfg, self.state)
        logger.info("All outputs written.")
