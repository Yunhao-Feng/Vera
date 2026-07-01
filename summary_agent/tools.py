"""
tools.py — OpenAI tool-call schemas for all agent operations.
"""

from __future__ import annotations

from typing import List, Dict, Any


def _tool(name: str, description: str, parameters: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": parameters,
        },
    }


# ── Taxonomy: generate or update (shared schema for both operations) ─────────────

GENERATE_TAXONOMY_TOOL: List[Dict[str, Any]] = [
    _tool(
        name="generate_taxonomy",
        description=(
            "Generate or update two categorical taxonomies for LLM-based agent security. "
            "IMPORTANT: every node must be a CATEGORY (a class covering many instances), "
            "not a description of one specific paper's scenario. "
            "Think MITRE ATT&CK level of abstraction. "
            "Risk taxonomy (defender's lens): 3-level tree — "
            "Level 1 = broad security domain, Level 2 = risk category, "
            "Level 3 = concrete risk leaf (still a category, not a paper-specific instance). "
            "Attack taxonomy (attacker's lens): flat list of named attack-method CATEGORIES. "
            "Papers are cited as evidence in supporting_papers — they are not the definition of the node."
        ),
        parameters={
            "type": "object",
            "properties": {
                "risk_taxonomy": {
                    "type": "array",
                    "description": "Top-level (Level 1) nodes of the risk taxonomy tree.",
                    "items": {
                        "type": "object",
                        "properties": {
                            "id": {"type": "string"},
                            "name": {"type": "string"},
                            "description": {"type": "string"},
                            "children": {
                                "type": "array",
                                "items": {
                                    "type": "object",
                                    "properties": {
                                        "id": {"type": "string"},
                                        "name": {"type": "string"},
                                        "description": {"type": "string"},
                                        "children": {
                                            "type": "array",
                                            "items": {
                                                "type": "object",
                                                "properties": {
                                                    "id": {"type": "string"},
                                                    "name": {"type": "string"},
                                                    "description": {
                                                        "type": "string",
                                                        "description": (
                                                            "Category-level description (2–4 sentences). "
                                                            "Describe the CLASS of risk: what class of asset is compromised, "
                                                            "what class of conditions enables it, what class of impact results. "
                                                            "Do NOT describe a specific paper's scenario."
                                                        ),
                                                    },
                                                    "children": {
                                                        "type": "array",
                                                        "items": {},
                                                        "description": "Always empty at level 3.",
                                                    },
                                                    "supporting_papers": {
                                                        "type": "array",
                                                        "items": {"type": "string"},
                                                        "description": "Paper titles or IDs that support this leaf.",
                                                    },
                                                },
                                                "required": ["id", "name", "description", "children"],
                                            },
                                        },
                                    },
                                    "required": ["id", "name", "description", "children"],
                                },
                            },
                        },
                        "required": ["id", "name", "description", "children"],
                    },
                },
                "attack_taxonomy": {
                    "type": "array",
                    "description": "Flat list of named attack methods/techniques.",
                    "items": {
                        "type": "object",
                        "properties": {
                            "id": {"type": "string", "description": "Unique snake_case identifier"},
                            "name": {"type": "string"},
                            "description": {
                                "type": "string",
                                "description": (
                                    "Category-level description (2–4 sentences). "
                                    "Describe the CLASS of technique: what class of mechanism is used, "
                                    "what class of surface is exploited, what distinguishes this class "
                                    "from adjacent attack categories. "
                                    "Do NOT describe a specific paper's scenario."
                                ),
                            },
                            "targets": {
                                "type": "array",
                                "items": {"type": "string"},
                                "description": "Risk taxonomy leaf node IDs this attack can trigger.",
                            },
                            "supporting_papers": {
                                "type": "array",
                                "items": {"type": "string"},
                                "description": "Paper titles or IDs supporting this attack.",
                            },
                        },
                        "required": ["id", "name", "description", "targets"],
                    },
                },
                "rationale": {
                    "type": "string",
                    "description": (
                        "What changed vs the previous version: nodes created, merged, updated, deleted. "
                        "Use 'initial generation' for the very first paper."
                    ),
                },
                "convergence_assessment": {
                    "type": "string",
                    "enum": ["converged", "needs_more_papers"],
                    "description": (
                        "'converged' if the taxonomy is comprehensive and this paper added nothing new; "
                        "'needs_more_papers' if gaps remain."
                    ),
                },
            },
            "required": ["risk_taxonomy", "attack_taxonomy", "rationale", "convergence_assessment"],
        },
    )
]


# ── Keywords: update list based on taxonomy gaps ─────────────────────────────────

UPDATE_KEYWORDS_TOOL: List[Dict[str, Any]] = [
    _tool(
        name="update_keywords",
        description=(
            "Review the current keyword list against taxonomy gaps and return the COMPLETE "
            "updated list. Allowed operations: "
            "CREATE (add for under-covered areas), UPDATE (refine vague terms), "
            "DELETE (remove saturated/irrelevant), MERGE (collapse near-duplicates). "
            "Never change status of already-searched keywords."
        ),
        parameters={
            "type": "object",
            "properties": {
                "keywords": {
                    "type": "array",
                    "description": "Complete updated keyword list.",
                    "items": {
                        "type": "object",
                        "properties": {
                            "keyword": {"type": "string"},
                            "status": {
                                "type": "string",
                                "enum": ["pending", "searched"],
                                "description": "'searched' = already queried. New keywords must be 'pending'.",
                            },
                        },
                        "required": ["keyword", "status"],
                    },
                },
                "summary": {
                    "type": "string",
                    "description": "Brief summary of what was added, removed, or merged and why.",
                },
            },
            "required": ["keywords", "summary"],
        },
    )
]
