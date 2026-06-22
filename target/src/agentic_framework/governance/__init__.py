"""governance — guardrails / policy enforcement (interceptor).

New capability (DT-09; legacy had none). Evaluates actions against rules and
publishes PolicyEvaluated / PolicyViolated to the event bus. Reliability metrics
(policy violation rate, MTTD/MTTR) live in the sibling ``reliability`` package.
"""

from .policy import (
    PolicyEngine, Rule, Verdict,
    DenyTermRule, LengthRule, InjectionPatternRule, RateLimitRule,
)

__all__ = [
    "PolicyEngine", "Rule", "Verdict",
    "DenyTermRule", "LengthRule", "InjectionPatternRule", "RateLimitRule",
]
