"""
config.py — load and validate YAML config files into typed dataclasses.

Two config files are consumed:
  config/api.yaml     — API keys, base URL, retry settings
  config/summary.yaml — agent-specific tuning
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

import yaml


def _load_yaml(path: Path) -> dict:
    with open(path, "r", encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


def _project_root() -> Path:
    """Return the NexusGuard project root (two levels above this file)."""
    return Path(__file__).resolve().parent.parent


@dataclass
class APIConfig:
    url: str
    keys: List[str]
    max_retries: int = 5
    retry_delay: float = 3.0
    models: List[str] = field(default_factory=list)


@dataclass
class LoopConfig:
    max_papers: int = 800


@dataclass
class CollectionConfig:
    papers_per_keyword: int = 8
    max_keywords_per_round: int = 6
    # Hard cap on the total keyword list size — LLM must DELETE/MERGE before adding new ones
    max_keywords: int = 60
    paper_dir: str = "reference/paper"
    http_timeout: int = 60
    download_delay: float = 1.5
    max_retries: int = 3
    retry_delay: float = 5.0
    rate_limit_delay: float = 30.0


@dataclass
class TaxonomyHintsConfig:
    level1_hint: int = 10
    level2_hint: int = 10
    level3_hint: int = 10
    attack_method_hint: int = 100


@dataclass
class OutputConfig:
    risk_taxonomy_json: str = "output/risk_taxonomy.json"
    attack_taxonomy_json: str = "output/attack_taxonomy.json"
    keywords_json: str = "output/keywords.json"
    paper_titles_txt: str = "output/paper_titles.txt"
    papers_metadata_csv: str = "output/papers_metadata.csv"
    state_file: str = "output/.agent_state.json"


@dataclass
class LLMBehaviourConfig:
    max_tokens_taxonomy: int = 32768
    max_tokens_keywords: int = 8192
    temperature: float = 0.3
    # PDFs larger than this fall back to abstract text
    size_limit_mb: float = 20.0


@dataclass
class AgentConfig:
    """Unified configuration for the SummaryAgent."""

    api: APIConfig
    model: str
    loop: LoopConfig
    collection: CollectionConfig
    taxonomy_hints: TaxonomyHintsConfig
    output: OutputConfig
    llm_behaviour: LLMBehaviourConfig
    project_root: Path

    def paper_dir_abs(self) -> Path:
        return self.project_root / self.collection.paper_dir

    def output_path(self, key: str) -> Path:
        mapping = {
            "risk_taxonomy": self.output.risk_taxonomy_json,
            "attack_taxonomy": self.output.attack_taxonomy_json,
            "keywords": self.output.keywords_json,
            "paper_titles": self.output.paper_titles_txt,
            "papers_metadata": self.output.papers_metadata_csv,
            "state": self.output.state_file,
        }
        return self.project_root / mapping[key]

    @classmethod
    def load(
        cls,
        api_yaml: Optional[str] = None,
        summary_yaml: Optional[str] = None,
    ) -> "AgentConfig":
        root = _project_root()
        api_path = Path(api_yaml) if api_yaml else root / "config" / "api.yaml"
        summary_path = Path(summary_yaml) if summary_yaml else root / "config" / "summary.yaml"

        raw_api = _load_yaml(api_path)
        raw_summary = _load_yaml(summary_path)

        oa = raw_api.get("openai", {})
        api_cfg = APIConfig(
            url=oa.get("url", "https://api.openai.com/v1"),
            keys=oa.get("keys", []),
            max_retries=oa.get("max_retries", 5),
            retry_delay=float(oa.get("retry_delay", 3)),
            models=oa.get("models", []),
        )

        loop_raw = raw_summary.get("loop", {})
        coll_raw = raw_summary.get("collection", {})
        tax_raw  = raw_summary.get("taxonomy", {})
        out_raw  = raw_summary.get("output", {})
        llm_raw  = raw_summary.get("llm", {})

        return cls(
            api=api_cfg,
            model=raw_summary.get("model", api_cfg.models[0] if api_cfg.models else "gpt-4o"),
            loop=LoopConfig(
                max_papers=loop_raw.get("max_papers", 800),
            ),
            collection=CollectionConfig(
                papers_per_keyword=coll_raw.get("papers_per_keyword", 8),
                max_keywords_per_round=coll_raw.get("max_keywords_per_round", 6),
                max_keywords=coll_raw.get("max_keywords", 60),
                paper_dir=coll_raw.get("paper_dir", "reference/paper"),
                http_timeout=coll_raw.get("http_timeout", 60),
                download_delay=coll_raw.get("download_delay", 1.5),
                max_retries=coll_raw.get("max_retries", 3),
                retry_delay=float(coll_raw.get("retry_delay", 5)),
                rate_limit_delay=float(coll_raw.get("rate_limit_delay", 30)),
            ),
            taxonomy_hints=TaxonomyHintsConfig(
                level1_hint=tax_raw.get("level1_hint", 10),
                level2_hint=tax_raw.get("level2_hint", 10),
                level3_hint=tax_raw.get("level3_hint", 10),
                attack_method_hint=tax_raw.get("attack_method_hint", 100),
            ),
            output=OutputConfig(
                risk_taxonomy_json=out_raw.get("risk_taxonomy_json", "output/risk_taxonomy.json"),
                attack_taxonomy_json=out_raw.get("attack_taxonomy_json", "output/attack_taxonomy.json"),
                keywords_json=out_raw.get("keywords_json", "output/keywords.json"),
                paper_titles_txt=out_raw.get("paper_titles_txt", "output/paper_titles.txt"),
                papers_metadata_csv=out_raw.get("papers_metadata_csv", "output/papers_metadata.csv"),
                state_file=out_raw.get("state_file", "output/.agent_state.json"),
            ),
            llm_behaviour=LLMBehaviourConfig(
                max_tokens_taxonomy=llm_raw.get("max_tokens_taxonomy", 8192),
                max_tokens_keywords=llm_raw.get("max_tokens_keywords", 4096),
                temperature=float(llm_raw.get("temperature", 0.3)),
                size_limit_mb=float(llm_raw.get("size_limit_mb", 20.0)),
            ),
            project_root=root,
        )
