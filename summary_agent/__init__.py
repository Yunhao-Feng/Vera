"""
summary_agent — NexusGuard taxonomy-building agent package.

Public surface:
    SummaryAgent   main orchestrator
    AgentConfig    configuration dataclass
"""

from .agent import SummaryAgent
from .config import AgentConfig

__all__ = ["SummaryAgent", "AgentConfig"]
