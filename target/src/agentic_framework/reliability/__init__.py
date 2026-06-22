"""reliability — measures the governance layer: policy violation rate, MTTD/MTTR.

New capability (DT-09). Subscribes to PolicyEvaluated / PolicyViolated and to
ErrorRecorded, turning enforcement into the paper's Reliability metrics.
"""

from .tracker import ReliabilityTracker

__all__ = ["ReliabilityTracker"]
