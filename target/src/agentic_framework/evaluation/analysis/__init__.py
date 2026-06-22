"""Statistical analysis layer (inferential) for the publication campaign.

Kept apart from ``metrics.py`` (measurement/aggregation) so the optional
``scipy`` accelerator and the inference logic live in one place. Pure stdlib;
``scipy`` is an optional, verifiable accelerator only.
"""

from .stats import (
    wilcoxon_signed_rank_exact,
    bootstrap_ci,
    verdict,
)

__all__ = ["wilcoxon_signed_rank_exact", "bootstrap_ci", "verdict"]
