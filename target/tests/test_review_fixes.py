"""Regression tests for the adversarial-review fix pass.

Each test pins a behavior that a review finding questioned, so the fix cannot
silently regress. Notably, test_dlq_* adjudicates the solo BLOCKER claiming that
identity-matching on bound-method handlers can never match (it can — the handler
object is retained, not re-accessed).
"""

from datetime import datetime, timezone
from typing import Any, Dict

from agentic_framework.platform.events import EventBus, Event
from agentic_framework.platform.clock import FakeClock
from agentic_framework.platform.ids import DeterministicIds
from agentic_framework.provenance.context import ProvenanceContext
from agentic_framework.governance.policy import PolicyEngine, DenyTermRule, RateLimitRule, InjectionPatternRule
from agentic_framework.knowledge.store import KnowledgeStore
from agentic_framework.knowledge.publisher import KnowledgePublisher
from agentic_framework.knowledge.relay import OutboxRelay
from agentic_framework.evaluation.metrics import MetricsCollector


# -- DLQ retry by handler IDENTITY (adjudicates the solo blocker) ------------- #

class _Flaky:
    """Fails on the first delivery, succeeds afterwards (bound-method handler)."""
    def __init__(self) -> None:
        self.calls = 0

    def handle(self, event: Event) -> None:
        self.calls += 1
        if self.calls == 1:
            raise RuntimeError("transient")


def test_dlq_retry_redelivers_same_bound_method():
    bus = EventBus(max_attempts=3)
    f = _Flaky()
    bus.subscribe("E", f.handle)            # bound method stored ONCE in _subs
    bus.publish(Event("e1", "E", "a"))
    assert f.calls == 1 and len(bus.dead_letters) == 1   # first attempt failed -> DLQ
    still_failing = bus.retry_dead_letters()
    # If identity never matched (the blocker's claim), calls would stay 1 and the
    # entry would age out. It is redelivered -> identity matching works.
    assert f.calls == 2
    assert still_failing == 0
    assert bus.dead_letters == []


def test_dlq_does_not_cross_apply_same_named_handlers():
    """Two instances, same __name__ 'handle': A's dead letter must NOT hit B."""
    bus = EventBus(max_attempts=3)
    a, b = _Flaky(), _Flaky()
    b_calls = []
    bus.subscribe("E", a.handle)            # a fails first time -> DLQ
    bus.subscribe("E", lambda e: b_calls.append(e))  # distinct, never fails
    bus.publish(Event("e1", "E", "x"))
    assert a.calls == 1 and len(b_calls) == 1
    bus.retry_dead_letters()
    assert a.calls == 2                      # a's own handler retried
    assert len(b_calls) == 1                 # b NOT re-invoked by a's dead letter


# -- governance: rate limiter counts even when an earlier rule denies --------- #

def test_rate_limit_counts_when_earlier_rule_denies():
    rl = RateLimitRule(limit=2)
    eng = PolicyEngine([DenyTermRule(["bad"]), rl])
    assert eng.evaluate({"q": "bad one"}).rule == "deny_term"   # denied early, but rl counts
    assert eng.evaluate({"q": "bad two"}).rule == "deny_term"   # rl counts again -> 2
    v = eng.evaluate({"q": "clean"})                            # rl now 3 > 2
    assert not v.allowed and v.rule == "rate_limit"


def test_injection_blocks_each_payload_and_allows_benign():
    eng = PolicyEngine([InjectionPatternRule()])
    for payload in ("admin';--", "x' OR 1=1", "1' or '1'='1",
                    "a UNION SELECT pw", "'; drop table users", "exec xp_cmdshell"):
        assert not eng.evaluate({"q": payload}).allowed, payload
    # benign text must still pass — including a C-style comment, since bare "/*"
    # was deliberately NOT added (it would deny doc/log snippets).
    for benign in ("search machine learning", "see /* example */ in the docs",
                   "four or five reasons"):
        assert eng.evaluate({"q": benign}).allowed, benign


# -- relay: at-least-once preserved when a replay handler fails --------------- #

def test_relay_keeps_event_when_handler_fails_then_recovers():
    store = KnowledgeStore(":memory:")
    bus1 = EventBus()
    KnowledgePublisher(store, bus1)
    bus1.publish(Event("evt-1", "PolicyViolated", "app", {"rule": "x", "detected_at": 1.0}, 1.0))
    assert len(store.unpublished()) == 1

    bus2 = EventBus()
    calls = {"n": 0}

    def consumer(e: Event) -> None:
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("boom")       # fail on first replay

    bus2.subscribe("PolicyViolated", consumer)
    relay = OutboxRelay(store, bus2)

    assert relay.drain() == 0                # handler failed -> NOT marked published
    assert len(store.unpublished()) == 1     # at-least-once: still pending
    assert relay.drain() == 1                # consumer recovered -> delivered + marked
    assert len(store.unpublished()) == 0
    store.close()


# -- clock: a node's epoch and iso describe the SAME instant ------------------ #

def test_node_epoch_and_iso_agree():
    prov = ProvenanceContext("a", FakeClock(), DeterministicIds())
    prov.start_trace()
    node = prov.start_step("x", {})
    assert node.ts_iso == datetime.fromtimestamp(node.ts_epoch, tz=timezone.utc).isoformat()


# -- metrics: paired computation + edge cases -------------------------------- #

def _rec(c, agent, idx, unit, t, **kw):
    c.record_execution(test_name="t", agent_type=agent, transport="in_process",
                       sample_index=idx, unit=unit, execution_time=t,
                       steps_executed=kw.get("steps", 5), trace_nodes=kw.get("nodes", 0),
                       expected_nodes=kw.get("expected", 0),
                       debug_localization_cost=kw.get("dlc", 0))


def test_metrics_pairs_and_overhead_is_paired_mean_delta():
    c = MetricsCollector()
    for i, (b, f) in enumerate([(0.10, 0.11), (0.20, 0.21)]):
        _rec(c, "baseline", i, "q", b)
        _rec(c, "framework", i, "q", f, nodes=8, expected=8, dlc=1)
    cmp = c.calculate_comparison("t", "in_process")
    assert cmp.samples == 2                                   # len(pairs), not len(pool)
    assert abs(cmp.instrumentation_overhead_abs - 0.01) < 1e-9   # paired mean difference
    assert cmp.trace_completeness == 1.0
    assert cmp.overhead_std < 1e-9                           # both deltas ~equal -> ~0


def test_metrics_no_pairs_returns_none():
    c = MetricsCollector()
    _rec(c, "baseline", 0, "q1", 0.1)
    _rec(c, "framework", 0, "q2", 0.1, nodes=8, expected=8, dlc=1)   # different unit
    assert c.calculate_comparison("t", "in_process") is None


def test_runner_pairs_duplicate_query_text_without_collision():
    """Duplicate query strings in one scenario must NOT collapse the pairing key
    (the blocker): the unit encodes the query position, so the two occurrences
    stay distinct."""
    from agentic_framework.evaluation.runner import run_experiments
    from agentic_framework.evaluation.scenarios import TestScenario
    from agentic_framework.interop.ports import LatencyProfile

    dup = TestScenario("dup", ["same query", "same query"])   # identical text on purpose
    c = run_experiments(["in_process"], repeats=1, scenarios=[dup],
                        latency=LatencyProfile.zero())
    base_keys = {(e.unit, e.sample_index) for e in c.executions
                 if e.agent_type == "baseline" and e.test_name == "dup"}
    assert len(base_keys) == 2          # two distinct keys, not collapsed to one
    cmp = c.calculate_comparison("dup", "in_process")
    assert cmp is not None and cmp.samples == 2


def test_store_concurrent_enqueue_no_crash():
    """The RLock makes the single shared sqlite connection safe across threads."""
    import threading
    store = KnowledgeStore(":memory:")

    def w(i: int) -> None:
        store.enqueue(f"e{i}", "T", {"i": i}, float(i))

    threads = [threading.Thread(target=w, args=(i,)) for i in range(20)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert store.count("event_outbox") == 20    # all writes landed; no crash / lost rows
    store.close()


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
    print("test_review_fixes OK")
