"""coordination — multi-agent coordination, actor-isolated state.

New capability (DT-09). Each agent owns its ProvenanceContext, so a concurrent
round cannot corrupt traces (closes DT-05 / RISK-002). Event-driven over the bus.
"""

from .coordinator import MultiAgentCoordinator

__all__ = ["MultiAgentCoordinator"]
