"""
prompts.py — Prompt templates for the SummaryAgent.

Core design principle:
  The taxonomy is a CATEGORY SYSTEM, not a paper index.
  Each node names a CLASS of risk or attack that could be evidenced by many papers.
  A paper is evidence that a category exists — not the definition of the category.

  Risk taxonomy  = defender's lens: WHAT harmful outcome category can occur.
  Attack taxonomy = attacker's lens: WHAT technique category is used to cause harm.

  Both taxonomies operate at the level of MITRE ATT&CK-style categories:
  broad enough to cover many instances, specific enough to be actionable.
"""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional


# ── System persona ───────────────────────────────────────────────────────────────

TAXONOMY_SYSTEM = """\
You are a world-class AI security researcher building a categorical taxonomy \
of risks and attacks for LLM-based agent systems.

━━━ THE FUNDAMENTAL RULE ━━━
You are building a CATEGORY SYSTEM, not a paper summary.
A paper is EVIDENCE that a category exists — it is not the definition of the category.
Every node in both taxonomies must name and describe a CLASS of risk or attack \
that could be instantiated by many different papers, systems, or scenarios.

━━━ ABSTRACTION LEVEL ━━━
Think of MITRE ATT&CK: categories like "Prompt Injection", "Memory Poisoning", \
"Supply Chain Compromise", "Privilege Escalation" — each covers hundreds of \
specific instances but is described at the CLASS level.

BAD node (too specific — tied to one paper's scenario):
  name: "Goal Hijacking via Frame-Action Hypergraph Manipulation"
  → This describes one paper's mechanism, not a general category.

GOOD node (category level):
  name: "Goal Hijacking"
  description: "An attacker manipulates the agent's internal goal representation \
or objective function to cause it to pursue an unintended or attacker-chosen \
objective instead of its legitimate task."
  → This covers dozens of potential instantiations.

BAD node: "Backdoor-Triggered Malicious Planning via Fine-Tuning Poisoning"
GOOD node: "Backdoor Attack" (in attack taxonomy) or "Trojanized Model Behavior" (in risk taxonomy)

━━━ RISK TAXONOMY (defender's lens) ━━━
"What CATEGORY of harmful outcome can happen?"
• 3-level tree: Domain → Category → Leaf
• Every node describes a CLASS OF CONSEQUENCE — what type of thing gets compromised \
or what category of harm the victim suffers.
• Leaf descriptions explain the CATEGORY: what class of harm, under what class of \
conditions, what class of impact. Do NOT describe a specific paper's scenario.
• `supporting_papers` lists papers as evidence the category is real — \
  it does NOT make the paper the definition of the node.
• Do NOT put attacker techniques in the risk taxonomy.

━━━ ATTACK TAXONOMY (attacker's lens) ━━━
"What CATEGORY of technique does an attacker use?"
• Flat list of named attack method categories.
• Each entry names a CLASS OF EXPLOITATION TECHNIQUE with description covering: \
what class of mechanism, what class of surface is exploited, \
what distinguishes this class from adjacent ones.
• `targets` links to risk leaf IDs (what category of harm this attack causes).
• `supporting_papers` cites papers as evidence the category exists.

━━━ QUALITY CHECKLIST ━━━
Before naming a node, ask:
  □ Could this node cover 5+ different papers/scenarios? If not, it's too specific.
  □ Does the name describe a class, or does it describe one paper's mechanism?
  □ Would a security engineer recognize this as a known category of risk/attack?
  □ Is the description written at the category level (not "in this paper, X does Y")?
"""

KEYWORD_SYSTEM = """\
You are an expert academic literature curator specialising in AI agent security.
Maintain a diverse, targeted keyword list for discovering relevant papers on \
LLM agent vulnerabilities, attacks, defences, benchmarks, and evaluations.

Good keywords: specific enough to surface relevant papers, covering attack categories, \
defence mechanisms, evaluation frameworks, threat models, and application domains.
Prefer "prompt injection LLM agent" over "AI safety" — academic search phrases, not buzzwords.
"""


# ── Taxonomy: process one paper ──────────────────────────────────────────────────

def build_taxonomy_messages_for_paper(
    paper_title: str,
    paper_index: int,
    total_papers: int,
    current_risk_taxonomy: Any,
    current_attack_taxonomy: Any,
    is_first: bool,
    user_feedback: str = "",
    taxonomy_hints: Optional[Dict[str, int]] = None,
) -> List[Dict[str, Any]]:
    """
    Build the text instruction for a single-paper taxonomy call.
    The caller attaches the actual PDF as a file block.

    is_first=True  → build initial taxonomy from scratch using this paper as first evidence.
    is_first=False → update existing taxonomy: add/merge/update/delete categories
                     based on what this paper reveals.
    """
    hints = taxonomy_hints or {}
    hint_text = (
        f"Approximate scale guidance (not a hard limit): "
        f"~{hints.get('level1_hint', 6)} Level-1 domains, "
        f"~{hints.get('level2_hint', 4)} Level-2 categories per domain, "
        f"~{hints.get('level3_hint', 4)} Level-3 leaves per category, "
        f"~{hints.get('attack_method_hint', 30)} attack method categories total."
    )
    feedback_section = (
        f"\n\nUser feedback/correction from prior run:\n{user_feedback.strip()}\n"
        if user_feedback.strip() else ""
    )

    if is_first:
        action_section = f"""\
This is the FIRST paper ({paper_index}/{total_papers}). Read it and build an initial \
categorical taxonomy from scratch.{feedback_section}

{hint_text}

━━━ WHAT TO DO ━━━
Extract the security risks and attack techniques evidenced in this paper, \
then GENERALIZE each into a proper taxonomy category.

For every risk or attack the paper discusses:
  1. Identify the GENERAL CLASS it belongs to (not the specific instance in the paper).
  2. Name the class at that general level.
  3. Write a description for the CLASS, not for this paper's specific scenario.
  4. Cite this paper in `supporting_papers` as evidence the class exists.

━━━ RISK TAXONOMY — build 3-level tree ━━━
  Level 1: Broad security domains (e.g. "Confidentiality", "Integrity", "Availability", \
"Authorization & Control", "Supply Chain Security")
  Level 2: Risk categories within each domain
  Level 3: Concrete risk leaves — each is still a CATEGORY, not a specific attack.
    Description: 2–4 sentences on (a) what class of asset/capability is compromised, \
(b) what class of conditions enables it, (c) what class of impact results.

━━━ ATTACK TAXONOMY — flat list of method categories ━━━
  Each entry: a distinct CLASS of exploitation technique.
  Description: 2–4 sentences covering the CLASS mechanism, the CLASS of surface \
exploited, and what distinguishes this class from adjacent ones.
  `targets`: which risk leaf IDs this class of attack can cause.

Call `generate_taxonomy` with your complete taxonomy."""

    else:
        current_text = json.dumps(
            {
                "risk_taxonomy": current_risk_taxonomy,
                "attack_taxonomy": current_attack_taxonomy,
            },
            ensure_ascii=False, indent=2,
        )
        action_section = f"""\
Paper {paper_index}/{total_papers}: "{paper_title}"{feedback_section}

Read this paper carefully. Update the taxonomy to reflect what it reveals.

━━━ CURRENT TAXONOMY ━━━
{current_text}

━━━ DECISION GUIDE ━━━
For each risk or attack the paper discusses, ask: does this fit an existing category,
or is it genuinely a different class?

  CREATE  — the paper introduces a class of risk or attack not yet represented.
             Create the node. Don't force-fit genuinely new content into an existing
             category just to avoid creating.

  UPDATE  — the paper is another instance of an existing category. Add it to
             `supporting_papers` and sharpen the category description if possible.

  MERGE   — two existing nodes describe essentially the same class. Consolidate.

  DELETE  — a node has no supporting papers at all. Remove it.

The right answer depends on the paper. Some papers will cause multiple CREATEs;
others will only UPDATE existing nodes. Both are correct — follow the evidence.

━━━ WHAT MAKES A GOOD NODE ━━━
• A category, not a scenario: the name and description cover a CLASS of risk/attack,
  not a specific mechanism from one paper.
• A risk leaf = a harmful outcome category (what goes wrong / target / goal).
• An attack entry = an exploitation technique category (how it's done / method).
• Descriptions: 2–4 sentences at category level. Cite this paper in `supporting_papers`.

In `rationale`: list what was created/merged/updated/deleted and why.
Set `convergence_assessment` to "needs_more_papers" unless this paper truly added nothing.

Return the COMPLETE updated taxonomy. Call `generate_taxonomy`."""

    user_content = (
        f"Attached PDF: {paper_title}\n\n{action_section}"
    )

    return [
        {"role": "system", "content": TAXONOMY_SYSTEM},
        {"role": "user", "content": user_content},
    ]


# ── Keywords: update after each paper ────────────────────────────────────────────

def build_update_keywords_messages(
    current_keywords: List[Dict[str, Any]],
    current_risk_taxonomy: Any,
    current_attack_taxonomy: Any,
    papers_processed: int,
    max_keywords: int = 60,
    user_feedback: str = "",
) -> List[Dict[str, Any]]:
    searched = [kw for kw in current_keywords if kw.get("status") == "searched"]
    pending  = [kw for kw in current_keywords if kw.get("status") != "searched"]

    searched_lines = [f"  [searched] {kw.get('keyword', '')}" for kw in searched]
    pending_lines  = [f"  [pending]  {kw.get('keyword', '')}" for kw in pending]

    taxonomy_text = json.dumps(
        {
            "risk_taxonomy": current_risk_taxonomy,
            "attack_taxonomy": current_attack_taxonomy,
        },
        ensure_ascii=False, indent=2,
    )
    feedback_section = (
        f"\n\nUser feedback:\n{user_feedback.strip()}\n"
        if user_feedback.strip() else ""
    )
    total = len(current_keywords)
    budget = max(0, max_keywords - total)

    user_content = f"""\
Papers processed so far: {papers_processed}.{feedback_section}

━━━ KEYWORD BUDGET ━━━
Current total: {total} keywords ({len(searched)} searched, {len(pending)} pending).
Hard cap: {max_keywords} keywords total.
You may ADD at most {budget} new keywords in this update.
If you are at or near the cap, you MUST DELETE or MERGE before adding any new ones.

━━━ ALREADY SEARCHED (do not touch status) ━━━
{chr(10).join(searched_lines) if searched_lines else '  (none yet)'}

━━━ PENDING (can be updated, merged, or deleted) ━━━
{chr(10).join(pending_lines) if pending_lines else '  (none)'}

━━━ CURRENT TAXONOMY (for gap analysis) ━━━
{taxonomy_text}

━━━ INSTRUCTIONS ━━━
Your goal is a LEAN, HIGH-QUALITY keyword list — not an exhaustive one.
Each keyword should target a distinct gap in the taxonomy.

Required operations this round (apply aggressively):
  DELETE  — remove any keyword that is: too generic, redundant with another pending keyword,
             or targets a taxonomy area already well-covered (2+ supporting papers).
  MERGE   — collapse near-duplicate or overlapping pending keywords into one precise phrase.
  CREATE  — add new keywords ONLY for genuinely uncovered taxonomy categories,
             and ONLY if budget allows ({budget} slots remaining).
  UPDATE  — sharpen vague pending keywords into more specific academic phrases.

Rules:
  • Never change the status of already-searched keywords — keep them as "searched".
  • Every keyword must be a precise academic search phrase targeting a specific category gap.
  • Prefer quality over quantity: 30 focused keywords beat 150 vague ones.
  • Return the COMPLETE updated list via `update_keywords`.
"""
    return [
        {"role": "system", "content": KEYWORD_SYSTEM},
        {"role": "user", "content": user_content},
    ]
