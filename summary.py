#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
summary.py — Entry point for the NexusGuard Summary Agent.

The agent automatically picks up prior-run output files if they exist:
  output/risk_taxonomy.json    → continue refining the risk taxonomy
  output/attack_taxonomy.json  → continue refining the attack taxonomy
  output/keywords.json         → resume with the same keyword list

Delete any of these files to make the agent treat that component as fresh.

Usage examples:
  # First run — process seed PDFs in reference/paper/, build taxonomy from scratch
  python summary.py

  # Continue a prior run — auto-loads existing output/*.json
  python summary.py

  # With user feedback after reviewing the last run's output
  python summary.py --feedback "The attack taxonomy lacks supply-chain attacks. Focus there."

  # Inject extra initial keywords
  python summary.py --keywords "adversarial prompt multi-agent" "tool poisoning LLM"

  # Custom paper directory
  python summary.py --paper-dir /path/to/papers

Options:
  --paper-dir    DIR      Directory containing seed PDF papers
                          (default: reference/paper from config)
  --keywords     KW...    Extra initial keywords to add (space-separated)
  --feedback     TEXT     Correction/guidance after reviewing prior output
  --feedback-file FILE    Read feedback from a file instead
  --proxy        URL      HTTP proxy (e.g. http://127.0.0.1:7890)
  --api-config   FILE     Path to api.yaml (default: config/api.yaml)
  --summary-config FILE   Path to summary.yaml (default: config/summary.yaml)
  --log-level    LEVEL    DEBUG | INFO | WARNING (default: INFO)
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path


def _setup_logging(level: str) -> None:
    numeric = getattr(logging, level.upper(), logging.INFO)
    logging.basicConfig(
        level=numeric,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        stream=sys.stdout,
    )
    for noisy in ("urllib3", "requests", "openai", "httpx"):
        logging.getLogger(noisy).setLevel(logging.WARNING)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="NexusGuard Summary Agent — builds a security taxonomy from papers",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument(
        "--paper-dir", default=None,
        help="Directory containing seed PDF papers (overrides config default)",
    )
    parser.add_argument(
        "--keywords", nargs="*", default=None,
        help="Extra initial keywords to inject (space-separated, quote multi-word)",
    )
    parser.add_argument(
        "--feedback", default="",
        help="User correction/guidance after reviewing prior output",
    )
    parser.add_argument(
        "--feedback-file", default=None,
        help="Read feedback from this file (overrides --feedback)",
    )
    parser.add_argument("--proxy", default=None, help="HTTP proxy URL")
    parser.add_argument("--api-config", default=None, help="Path to api.yaml")
    parser.add_argument("--summary-config", default=None, help="Path to summary.yaml")
    parser.add_argument(
        "--log-level", default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
    )
    return parser.parse_args()


def _check_dependencies() -> None:
    missing = []
    for pkg, import_name in [("openai", "openai"), ("pyyaml", "yaml"), ("requests", "requests")]:
        try:
            __import__(import_name)
        except ImportError:
            missing.append(pkg)
    if missing:
        print(f"❌ Missing: {', '.join(missing)}\n   Run: pip install {' '.join(missing)}")
        sys.exit(1)


def main() -> None:
    args = parse_args()
    _setup_logging(args.log_level)
    _check_dependencies()

    log = logging.getLogger("summary")

    try:
        from summary_agent.config import AgentConfig
        cfg = AgentConfig.load(api_yaml=args.api_config, summary_yaml=args.summary_config)
        log.info("Config loaded: model=%s, max_papers=%d", cfg.model, cfg.loop.max_papers)
    except Exception as exc:
        log.error("Failed to load configuration: %s", exc)
        sys.exit(1)

    # Resolve paper directory
    initial_papers = None
    if args.paper_dir:
        paper_dir = Path(args.paper_dir)
        if not paper_dir.is_dir():
            log.error("--paper-dir does not exist: %s", paper_dir)
            sys.exit(1)
        initial_papers = sorted(paper_dir.glob("*.pdf"))
        if not initial_papers:
            log.warning("No PDF files found in %s", paper_dir)

    # Resolve feedback
    feedback = args.feedback or ""
    if args.feedback_file:
        fp = Path(args.feedback_file)
        if not fp.is_file():
            log.error("--feedback-file not found: %s", fp)
            sys.exit(1)
        feedback = fp.read_text(encoding="utf-8").strip()

    from summary_agent import SummaryAgent
    try:
        agent = SummaryAgent(
            cfg=cfg,
            initial_papers=initial_papers,
            initial_keywords=args.keywords or None,
            feedback=feedback,
            proxy=args.proxy,
        )
        agent.run()
    except KeyboardInterrupt:
        log.info("Interrupted. Partial state saved.")
        sys.exit(0)
    except Exception as exc:
        log.exception("Agent failed: %s", exc)
        sys.exit(1)


if __name__ == "__main__":
    main()
