"""Feature 002: inferential statistics layer (Wilcoxon exact + bootstrap CI)."""

from agentic_framework.evaluation.analysis.stats import (
    wilcoxon_signed_rank_exact, bootstrap_ci, verdict, is_noise,
)


def test_wilcoxon_exact_detects_consistent_shift():
    # all-positive deltas: W_minus = 0, exact p = 2 * 1 / 2**6 = 0.03125
    p, n_eff = wilcoxon_signed_rank_exact([1.0, 2.0, 3.0, 4.0, 5.0, 6.0])
    assert n_eff == 6
    assert p is not None and abs(p - 0.03125) < 1e-9


def test_wilcoxon_symmetric_is_not_significant():
    p, n_eff = wilcoxon_signed_rank_exact([1.0, -2.0, 3.0, -4.0])
    assert n_eff == 4 and p is not None and p > 0.05


def test_wilcoxon_all_zero_or_empty_returns_none():
    assert wilcoxon_signed_rank_exact([]) == (None, 0)
    assert wilcoxon_signed_rank_exact([0.0, 0.0, 0.0]) == (None, 0)


def test_bootstrap_ci_is_deterministic_with_seed():
    deltas = [0.01, 0.012, 0.009, 0.011, 0.013, 0.008]
    a = bootstrap_ci(deltas, iters=2000, seed=42)
    b = bootstrap_ci(deltas, iters=2000, seed=42)
    assert a == b
    lo, hi = a
    assert lo is not None and lo <= hi


def test_bootstrap_ci_too_few_pairs_returns_none():
    assert bootstrap_ci([0.01]) == (None, None)


def test_verdict_indistinguishable_from_noise():
    v = verdict(0.1, 0.5, (-1e-4, 1e-4))
    assert "indistinguível do ruído" in v
    assert is_noise(0.1, 0.5, (-1e-4, 1e-4)) is True


def test_verdict_significant_overhead():
    v = verdict(5.0, 0.001, (0.001, 0.003))
    assert "Sobrecarga" in v and "indistinguível" not in v
    assert is_noise(5.0, 0.001, (0.001, 0.003)) is False


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
    print("test_stats OK")
