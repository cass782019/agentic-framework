"""improvement — learning/improvement loop (event stream consumer).

New capability (DT-09). Turns the legacy one-shot metrics into a continuous
feedback stream: ingests ExperimentCompleted / PolicyViolated and proposes
adjustments. Idempotent by event_id.
"""

from .loop import ImprovementLoop

__all__ = ["ImprovementLoop"]
