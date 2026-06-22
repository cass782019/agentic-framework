"""Reproducibility package: build an anonymized versioned subset of the SFDC
flow dataset, verify it bit-for-bit, and reproduce the publication metrics from a
fixed seed. Pure stdlib for build/verify; the campaign reuses ``evaluation``.
"""

from .build_subset import build_subset
from .verify import verify_subset, verify_metrics

__all__ = ["build_subset", "verify_subset", "verify_metrics"]
