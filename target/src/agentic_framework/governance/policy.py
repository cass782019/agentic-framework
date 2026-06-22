"""Policy engine — rule-based guardrails as an interceptor over actions."""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Protocol

from ..platform.clock import Clock, FakeClock
from ..platform.ids import IdGenerator, DeterministicIds
from ..platform.events import Event, EventBus


@dataclass
class Verdict:
    allowed: bool
    rule: Optional[str] = None
    reason: str = ""


class Rule(Protocol):
    name: str

    def violated(self, action: Dict[str, Any]) -> bool:  # pragma: no cover - protocol
        ...


def _action_text(action: Dict[str, Any]) -> str:
    return " ".join(str(v) for v in action.values())


@dataclass
class DenyTermRule:
    """Deny actions whose text payload contains any forbidden term."""

    terms: List[str]
    name: str = "deny_term"

    def violated(self, action: Dict[str, Any]) -> bool:
        text = _action_text(action).lower()
        return any(t.lower() in text for t in self.terms)


@dataclass
class LengthRule:
    """Deny actions whose text payload exceeds ``max_len`` characters."""

    max_len: int = 1000
    name: str = "length"

    def violated(self, action: Dict[str, Any]) -> bool:
        return len(_action_text(action)) > self.max_len


@dataclass
class InjectionPatternRule:
    """Deny actions matching known prompt/SQL-injection patterns."""

    patterns: List[str] = field(default_factory=lambda: [
        # prompt-injection
        "ignore previous", "ignore all previous", "system prompt", "you are now",
        # SQL-injection — include the no-space comment terminator (the common
        # form: admin';-- ) and classic boolean/union payloads. Patterns are
        # quote/keyword-anchored to avoid denying benign text; deliberately NOT
        # bare "/*" (matches any C-style comment / doc snippet — too broad).
        "drop table", "; --", "';--", "';-", "' or ", "' or '", " or 1=1",
        "union select", "xp_cmdshell",
    ])
    name: str = "injection_pattern"

    def violated(self, action: Dict[str, Any]) -> bool:
        text = _action_text(action).lower()
        # normalize patterns too — custom upper-case patterns must still match
        # lower-cased attack text (case-insensitive, like DenyTermRule).
        return any(p.lower() in text for p in self.patterns)


@dataclass
class RateLimitRule:
    """Deny once more than ``limit`` actions have been evaluated.

    Scope is **per rule instance** and counts ALL actions it sees — a global
    budget. For per-agent / per-session limiting, give each scope its own
    RateLimitRule instance, or call :meth:`reset` at the scope boundary.
    Thread-safe: the counter is mutated under a lock, so a shared instance under
    concurrent evaluation cannot under-count.
    """

    limit: int = 100
    name: str = "rate_limit"
    _count: int = 0
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False, compare=False)

    def violated(self, action: Dict[str, Any]) -> bool:
        with self._lock:
            self._count += 1
            return self._count > self.limit

    def reset(self) -> None:
        """Reset the counter (e.g. at a per-agent / per-session boundary)."""
        with self._lock:
            self._count = 0



class PolicyEngine:
    """Evaluates actions against rules; publishes governance events."""

    def __init__(self, rules: Optional[List[Rule]] = None,
                 event_bus: Optional[EventBus] = None,
                 clock: Optional[Clock] = None,
                 ids: Optional[IdGenerator] = None) -> None:
        self.rules: List[Rule] = rules or []
        self._bus = event_bus
        self._clock: Clock = clock or FakeClock()
        self._ids: IdGenerator = ids or DeterministicIds()

    def evaluate(self, action: Dict[str, Any], actor: str = "system") -> Verdict:
        # Evaluate EVERY rule (so stateful rules like RateLimitRule always count
        # the action — see RateLimitRule's global-budget contract), but the
        # verdict is the FIRST violation. Previously the loop short-circuited on
        # the first violation, so an action denied by an earlier rule never
        # advanced a later rate limiter, leaking the budget (order-dependent).
        first: Optional[str] = None
        for rule in self.rules:
            # Call EVERY rule's violated() unconditionally — it is the LEFT
            # operand of the `and`, so it always evaluates (stateful rules like
            # RateLimitRule count here). The short-circuit only skips the cheap
            # `first is None` check, never the call. Split out for clarity.
            violated = rule.violated(action)
            if violated and first is None:
                first = rule.name
        if first is not None:
            verdict = Verdict(allowed=False, rule=first,
                              reason=f"action violates rule '{first}'")
            self._emit("PolicyViolated", actor, {"rule": first, "action": action,
                                                 "detected_at": self._clock.now()})
            return verdict
        verdict = Verdict(allowed=True)
        self._emit("PolicyEvaluated", actor, {"action": action, "allowed": True})
        return verdict

    def _emit(self, event_type: str, actor: str, payload: Dict[str, Any]) -> None:
        if self._bus is None:
            return
        self._bus.publish(Event(event_id=self._ids.new("evt-"), type=event_type,
                                actor=actor, payload=payload, occurred_at=self._clock.now()))
