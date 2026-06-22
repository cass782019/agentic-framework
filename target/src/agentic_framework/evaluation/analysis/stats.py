"""Inferential statistics over the PAIRED deltas already computed in metrics.py.

- ``wilcoxon_signed_rank_exact`` — paired non-parametric test; EXACT two-sided
  p-value via sign enumeration for the small n of the experiment (Pratt zeros),
  normal approximation with continuity correction above a threshold.
- ``bootstrap_ci`` — percentile bootstrap CI of the mean paired delta (stdlib,
  seeded → reproducible).
- ``verdict`` — the clarify decision rule: p>=alpha AND |overhead|<band AND CI
  crosses zero  =>  "indistinguishable from noise".

Input is the SAME ``deltas = framework_time - baseline_time`` vector that
``metrics.calculate_comparison`` builds (do NOT recompute from pools). Pure
stdlib; ``scipy`` may validate/accelerate but the stdlib result is the source of
truth.
"""

from __future__ import annotations

import math
import random
from typing import List, Optional, Tuple

EXACT_MAX = 25          # n_eff above which we fall back to the normal approximation


def _avg_ranks(values: List[float]) -> List[float]:
    """Average ranks (1-based) of ``values``; ties share the mean of their slots."""
    order = sorted(range(len(values)), key=lambda i: values[i])
    ranks = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        avg = (i + j) / 2.0 + 1.0          # mean of slots i..j, 1-based
        for k in range(i, j + 1):
            ranks[order[k]] = avg
        i = j + 1
    return ranks


def _phi(z: float) -> float:
    """Standard-normal CDF via erf (stdlib)."""
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))


def wilcoxon_signed_rank_exact(
    deltas: List[float], *, correction: str = "pratt"
) -> Tuple[Optional[float], int]:
    """Paired Wilcoxon signed-rank, two-sided.

    Returns ``(p_value, n_eff)`` where ``n_eff`` is the number of non-zero pairs
    actually contributing to the statistic. ``p_value`` is ``None`` when no
    inference is possible (no non-zero deltas). ``correction="pratt"`` keeps
    zeros while ranking (safe for the deterministic mode where exact ties to 0
    are common); ``"wilcox"`` discards them before ranking.
    """
    if not deltas:
        return None, 0
    if correction == "wilcox":
        work = [d for d in deltas if d != 0.0]
    else:  # pratt: rank everything, drop zeros only from the signed sums
        work = list(deltas)
    if not work or all(d == 0.0 for d in work):
        return None, 0

    abs_ranks = _avg_ranks([abs(d) for d in work])
    w_plus = sum(r for d, r in zip(work, abs_ranks) if d > 0)
    w_minus = sum(r for d, r in zip(work, abs_ranks) if d < 0)
    nonzero_ranks = [r for d, r in zip(work, abs_ranks) if d != 0.0]
    n_eff = len(nonzero_ranks)
    if n_eff == 0:
        return None, 0
    w = min(w_plus, w_minus)

    ranks_are_integer = all(float(r).is_integer() for r in nonzero_ranks)
    if n_eff <= EXACT_MAX and ranks_are_integer:
        int_ranks = [int(round(r)) for r in nonzero_ranks]
        total = sum(int_ranks)
        # dp[s] = number of +/- sign assignments whose W+ equals s
        dp = [0] * (total + 1)
        dp[0] = 1
        for r in int_ranks:
            for s in range(total, r - 1, -1):
                dp[s] += dp[s - r]
        w_int = int(round(w))
        tail = sum(dp[s] for s in range(0, min(w_int, total) + 1))
        p = 2.0 * tail / (2 ** n_eff)
        return min(1.0, p), n_eff

    # normal approximation with continuity correction (large n / tied ranks)
    mu = n_eff * (n_eff + 1) / 4.0
    sigma = math.sqrt(n_eff * (n_eff + 1) * (2 * n_eff + 1) / 24.0)
    if sigma == 0.0:
        return 1.0, n_eff
    z = (abs(w - mu) - 0.5) / sigma
    p = 2.0 * (1.0 - _phi(z))
    return max(0.0, min(1.0, p)), n_eff


def bootstrap_ci(
    deltas: List[float], iters: int = 10_000, alpha: float = 0.05,
    *, seed: Optional[int] = 12345, statistic: str = "mean",
) -> Tuple[Optional[float], Optional[float]]:
    """Percentile bootstrap (1-alpha) CI of the mean (or median) paired delta.

    Resamples the deltas themselves with replacement (the correct paired
    bootstrap, since each delta is already an intra-pair difference). Seeded for
    reproducibility — the runner is a deterministic oracle.
    """
    n = len(deltas)
    if n < 2:
        return None, None
    rng = random.Random(seed)
    stat = (lambda xs: sum(xs) / len(xs)) if statistic == "mean" else _median
    boots = []
    for _ in range(iters):
        sample = [deltas[rng.randrange(n)] for _ in range(n)]
        boots.append(stat(sample))
    boots.sort()
    lo = boots[max(0, int((alpha / 2.0) * iters))]
    hi = boots[min(iters - 1, int((1.0 - alpha / 2.0) * iters))]
    return lo, hi


def _median(xs: List[float]) -> float:
    s = sorted(xs)
    m = len(s) // 2
    return s[m] if len(s) % 2 else (s[m - 1] + s[m]) / 2.0


def is_noise(overhead_pct: float, p_value: Optional[float],
             ci: Tuple[Optional[float], Optional[float]],
             *, alpha: float = 0.05, overhead_band_pct: float = 1.0) -> bool:
    """The clarify decision rule: p>=alpha AND |overhead|<band AND CI crosses 0."""
    if p_value is None:
        return False
    lo, hi = ci
    ci_crosses_zero = lo is not None and hi is not None and lo <= 0.0 <= hi
    return p_value >= alpha and abs(overhead_pct) < overhead_band_pct and ci_crosses_zero


def verdict(overhead_pct: float, p_value: Optional[float],
            ci: Tuple[Optional[float], Optional[float]],
            *, alpha: float = 0.05, overhead_band_pct: float = 1.0) -> str:
    """Textual pt-BR verdict from the same rule that drives ``significant``."""
    if p_value is None:
        return "Amostra insuficiente para inferência."
    lo, hi = ci
    ci_txt = f"IC95 [{lo:.2e}, {hi:.2e}]" if lo is not None else "IC indefinido"
    if is_noise(overhead_pct, p_value, ci, alpha=alpha, overhead_band_pct=overhead_band_pct):
        return (f"Sobrecarga indistinguível do ruído "
                f"(p={p_value:.3f} >= {alpha}; |{overhead_pct:.2f}%| < {overhead_band_pct}%; {ci_txt} cruza zero).")
    if p_value < alpha and abs(overhead_pct) < overhead_band_pct:
        return (f"Diferença significativa porém < {overhead_band_pct}% "
                f"(p={p_value:.3f}; {overhead_pct:.2f}%) — irrelevante na prática.")
    direction = "Sobrecarga" if overhead_pct > 0 else "Aceleração"
    sig = "significativa" if (p_value < alpha) else "não significativa"
    return f"{direction} {sig} de {overhead_pct:.2f}% (p={p_value:.3f}; {ci_txt})."
