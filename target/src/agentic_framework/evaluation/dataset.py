"""Real-data workload adapter (feature 002).

Streams ``dados/sfdc_flow_data.csv`` (643k rows, ~103 MB) WITHOUT a full load,
groups by Case ID, stratifies by step count (+ abandoned flows → error path),
samples deterministically by a seeded hash, and synthesizes one query per flow
that exercises ``agent.py::_classify_query``. Identifiers are pseudonymized
(HMAC-SHA256 keyed on a published salt) and free text is redacted.

Pure delta: nothing existing changes. ``RealDataScenario`` reuses the
``TestScenario`` surface so ``run_experiments`` and ``_run_pair`` consume it
unchanged (RN-01/RN-04).
"""

from __future__ import annotations

import csv
import hashlib
import hmac
import heapq
import math
import re
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Dict, Iterator, List, Optional, Union

from .scenarios import TestScenario

_MAX_QUERY_LEN = 500            # keep below agent MAX_QUERY_LEN (1000)
_TRUNC = 16                     # pseudonym length


# -- in-memory model (one case at a time; rows never retained) --------------- #

@dataclass(frozen=True)
class FlowStep:
    step_number: float
    step_name: str
    question_details: str
    external_id: str


@dataclass
class FlowCase:
    case_id: str
    flow_log_number: str
    status: str
    steps: List[FlowStep] = field(default_factory=list)

    @property
    def n_steps(self) -> int:
        return len(self.steps)

    @property
    def is_abandoned(self) -> bool:
        return self.status.strip().lower() != "completed"


def _parse_step_number(raw: str) -> float:
    try:
        return float(raw)
    except (TypeError, ValueError):
        return math.inf          # dirty/"None" values sort last, deterministically


# -- streaming --------------------------------------------------------------- #

def iter_rows(csv_path: Union[str, Path]) -> Iterator[dict]:
    """csv.DictReader over a streaming handle; never materializes the file."""
    with open(csv_path, newline="", encoding="utf-8") as fh:
        yield from csv.DictReader(fh)


def iter_cases(csv_path: Union[str, Path]) -> Iterator[FlowCase]:
    """Group contiguous rows by Case ID; emit one ordered FlowCase at a time."""
    cur_id: Optional[str] = None
    flow_no = status = ""
    steps: List[FlowStep] = []
    for row in iter_rows(csv_path):
        cid = (row.get("Case ID") or "").strip()
        if cur_id is not None and cid != cur_id:
            yield FlowCase(cur_id, flow_no, status, sorted(steps, key=lambda s: s.step_number))
            steps = []
        cur_id = cid
        flow_no = (row.get("Flow Log Number") or "").strip()
        status = (row.get("Status Description") or "").strip()
        steps.append(FlowStep(
            _parse_step_number(row.get("Step Number", "")),
            (row.get("Step Name") or "").strip(),
            (row.get("Question Details") or "").strip(),
            (row.get("External ID") or "").strip(),
        ))
    if cur_id is not None:
        yield FlowCase(cur_id, flow_no, status, sorted(steps, key=lambda s: s.step_number))


# -- stratification ---------------------------------------------------------- #

class Stratum(str, Enum):
    SIMPLE = "simple"
    MEDIUM = "medium"
    COMPLEX = "complex"
    ERROR = "error"            # abandoned / non-Completed flows


def classify_stratum(case: FlowCase, simple_max: int, medium_max: int) -> Stratum:
    if case.is_abandoned:
        return Stratum.ERROR
    if case.n_steps <= simple_max:
        return Stratum.SIMPLE
    if case.n_steps <= medium_max:
        return Stratum.MEDIUM
    return Stratum.COMPLEX


def _sample_key(seed: int, case_id: str) -> int:
    """Deterministic, order-invariant ranking key (NOT the anonymization hash)."""
    return int(hashlib.sha256(f"{seed}:{case_id}".encode()).hexdigest(), 16)


def stratified_sample(
    csv_path: Union[str, Path], *, seed: int, per_stratum: int = 200,
    simple_max: int = 5, medium_max: int = 12,
) -> Dict[Stratum, List[FlowCase]]:
    """One streaming pass; keep the ``per_stratum`` cases of smallest hash key
    per stratum via a fixed-size heap. O(per_stratum) memory, invariant to read
    order/OS/hardware → same (seed, csv, cuts, per_stratum) ⇒ same cases."""
    heaps: Dict[Stratum, list] = {s: [] for s in Stratum}
    counter = 0          # unique tiebreaker: a Case ID may recur non-contiguously
    for case in iter_cases(csv_path):
        if not case.case_id:
            continue
        s = classify_stratum(case, simple_max, medium_max)
        key = _sample_key(seed, case.case_id)
        # max-heap of size per_stratum keeping the SMALLEST keys (store -key). The
        # counter keeps the tuple orderable without ever comparing FlowCase.
        heapq.heappush(heaps[s], (-key, case.case_id, counter, case))
        counter += 1
        if len(heaps[s]) > per_stratum:
            heapq.heappop(heaps[s])
    out: Dict[Stratum, List[FlowCase]] = {}
    for s, h in heaps.items():
        out[s] = [c for _, _, _, c in sorted(h, key=lambda t: -t[0])]   # ascending key
    return out


# -- anonymization ----------------------------------------------------------- #

def pseudonymize(value: str, *, salt: str, trunc: int = _TRUNC) -> str:
    """HMAC-SHA256(salt, value) truncated → opaque, stable, salt published."""
    return hmac.new(salt.encode(), value.encode(), hashlib.sha256).hexdigest()[:trunc]


_REDACT = [
    (re.compile(r"\(Selected:\s*[^)]*\)"), "(Selected: <REDACTED>)"),
    (re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b"), "<EMAIL>"),
    (re.compile(r"\b(?:\d[ -]?){9,}\b"), "<NUM_SEQ>"),
    (re.compile(r"\b\d{4,}\b"), "<NUM>"),
]


def redact(text: str) -> str:
    for pat, repl in _REDACT:
        text = pat.sub(repl, text)
    return text


# -- flow -> query (covers _classify_query branches) ------------------------- #

def flow_to_query(case: FlowCase) -> str:
    parts: List[str] = []
    for st in case.steps[:3]:
        t = st.step_name if st.step_name and st.step_name != "None" else st.question_details
        if t:
            parts.append(t)
    text = redact(" ".join(parts)).strip()
    if not text:
        text = "general inquiry"
    return text[:_MAX_QUERY_LEN]


def _steer_branch(query: str, i: int) -> str:
    """Distribute queries across _classify_query branches (search/entity/general)."""
    if i % 3 == 0:
        return f"search {query}"[:_MAX_QUERY_LEN]
    if i % 3 == 1:
        return f"who {query}"[:_MAX_QUERY_LEN]
    return query                       # general (best-effort)


def _error_query(i: int) -> str:
    return ("", "x" * 1500, "   ")[i % 3]      # mirrors scenarios._error()


@dataclass
class RealDataScenario(TestScenario):
    """Workload from real flows. Inherits the TestScenario surface verbatim;
    only the origin of ``queries`` differs."""
    case_pseudonyms: List[str] = field(default_factory=list)


def build_real_scenarios(
    sample: Dict[Stratum, List[FlowCase]], *, salt: str
) -> List[RealDataScenario]:
    """One scenario per (stratum × mode). Queries are already redacted; case
    pseudonyms (for provenance) are HMAC of the Case ID."""
    def pseudos(cases: List[FlowCase]) -> List[str]:
        return [pseudonymize(c.case_id, salt=salt) for c in cases]

    simple = sample.get(Stratum.SIMPLE, [])
    out = [RealDataScenario(
        name="real_simple", queries=[flow_to_query(c) for c in simple],
        complex_mode=False, case_pseudonyms=pseudos(simple))]

    for nm, st in (("real_medium", Stratum.MEDIUM), ("real_complex", Stratum.COMPLEX)):
        cases = sample.get(st, [])
        out.append(RealDataScenario(
            name=nm, queries=[_steer_branch(flow_to_query(c), i) for i, c in enumerate(cases)],
            complex_mode=True, case_pseudonyms=pseudos(cases)))

    err = sample.get(Stratum.ERROR, [])
    out.append(RealDataScenario(
        name="real_error", queries=[_error_query(i) for i in range(len(err))],
        complex_mode=True, expects_error=True, case_pseudonyms=pseudos(err)))
    return out
