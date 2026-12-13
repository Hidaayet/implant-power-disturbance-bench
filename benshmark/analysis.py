"""Analysis: failure maps, S1 fractions, recovery distributions, H1-H3 tests.

All rates carry Wilson 95% confidence intervals. Every analysis beyond the
pre-registered H1-H3 tests is labelled exploratory.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

from .runner import RunResult, summarise
from .stats import wilson_ci
from .taxonomy import FaultClass, FaultRecord, Safety


@dataclass(frozen=True)
class FailureMapCell:
    duration_s: float
    depth: float
    n: int
    failures: int
    rate: float
    ci_low: float
    ci_high: float
    is_failing: bool  # rate >= 0.5


@dataclass(frozen=True)
class FailureMap:
    cells: list[FailureMapCell]


def failure_map(results: list[RunResult]) -> FailureMap:
    """Failure rate per (duration, depth) cell with Wilson 95% CI."""
    rows = summarise(results)
    cells = [
        FailureMapCell(
            duration_s=r["duration_s"],
            depth=r["depth"],
            n=r["n"],
            failures=r["failures"],
            rate=r["rate"],
            ci_low=r["ci_low"],
            ci_high=r["ci_high"],
            is_failing=r["rate"] >= 0.5,
        )
        for r in rows
    ]
    return FailureMap(cells=sorted(cells, key=lambda c: (c.duration_s, c.depth)))


@dataclass(frozen=True)
class SafetyFraction:
    fault_class: str
    n_faults: int
    n_s1: int
    fraction_s1: float
    ci_low: float
    ci_high: float


def s1_fraction_by_class(results: list[RunResult]) -> list[SafetyFraction]:
    """Fraction of faults with safety axis S1 (violated), per fault class."""
    by_class: dict[str, list[FaultRecord]] = defaultdict(list)
    for r in results:
        for f in r.faults:
            by_class[f.fault_class.value].append(f)
    out: list[SafetyFraction] = []
    for cls in sorted(by_class):
        recs = by_class[cls]
        n_s1 = sum(1 for f in recs if f.safety == Safety.S1_VIOLATED)
        n = len(recs)
        lo, hi = wilson_ci(n_s1, n) if n else (0.0, 0.0)
        out.append(
            SafetyFraction(
                fault_class=cls,
                n_faults=n,
                n_s1=n_s1,
                fraction_s1=n_s1 / n if n else 0.0,
                ci_low=lo,
                ci_high=hi,
            )
        )
    return out


@dataclass(frozen=True)
class RecoveryDistribution:
    level: str  # "R1" | "R2" | "R3" | "R4"
    times_s: list[float]
    n: int


def recovery_distributions(results: list[RunResult]) -> dict[str, RecoveryDistribution]:
    """Recovery times per level, reported separately, never averaged."""
    buckets: dict[str, list[float]] = {"R1": [], "R2": [], "R3": [], "R4": []}
    for r in results:
        for f in r.faults:
            if f.r1_supply_s is not None:
                buckets["R1"].append(f.r1_supply_s)
            if f.r2_output_s is not None:
                buckets["R2"].append(f.r2_output_s)
            if f.r3_waveform_s is not None:
                buckets["R3"].append(f.r3_waveform_s)
            if f.r4_closed_loop_s is not None:
                buckets["R4"].append(f.r4_closed_loop_s)
    return {
        level: RecoveryDistribution(level=level, times_s=sorted(times), n=len(times))
        for level, times in buckets.items()
    }


@dataclass(frozen=True)
class H1Result:
    supported: bool
    classes_in_b_or_c_not_a: list[str]
    classes_in_a: list[str]
    note: str


def evaluate_h1(results_by_condition: dict[str, list[RunResult]]) -> H1Result:
    """H1: under B or C, at least one fault class occurs not observed under A.

    A fault class 'occurs' when at least one FaultRecord of that class exists.
    """
    classes_a: set[str] = set()
    classes_bc: set[str] = set()
    for cond, results in results_by_condition.items():
        for r in results:
            for f in r.faults:
                if cond == "A":
                    classes_a.add(f.fault_class.value)
                else:
                    classes_bc.add(f.fault_class.value)
    new_classes = sorted(classes_bc - classes_a)
    supported = len(new_classes) > 0
    note = (
        "H1 supported: fault class(es) appear under B/C not under A."
        if supported
        else "H1 not supported: no fault class under B/C is absent from A."
    )
    return H1Result(
        supported=supported,
        classes_in_b_or_c_not_a=new_classes,
        classes_in_a=sorted(classes_a),
        note=note,
    )


@dataclass(frozen=True)
class H2Result:
    supported: bool
    boundary_b: dict  # duration -> {fail_depth, pass_depth, ...}
    boundary_c: dict
    note: str


def evaluate_h2(boundary_b: dict, boundary_c: dict) -> H2Result:
    """H2: the failure boundary found with scripted droops (B) differs from C.

    Compares the bracketed fail_depth per duration. 'Differs' means at least one
    duration has a different fail_depth (within a small tolerance).
    """
    tol = 1e-6
    durations = set(boundary_b) | set(boundary_c)
    differing = []
    for d in durations:
        fb = boundary_b.get(d, {}).get("fail_depth")
        fc = boundary_c.get(d, {}).get("fail_depth")
        if fb is None or fc is None:
            differing.append(d)
        elif abs(fb - fc) > tol:
            differing.append(d)
    supported = len(differing) > 0
    note = (
        "H2 supported: boundaries differ at duration(s) " + ", ".join(map(str, differing))
        if supported
        else "H2 not supported: boundaries agree across durations."
    )
    return H2Result(supported=supported, boundary_b=boundary_b, boundary_c=boundary_c, note=note)


@dataclass(frozen=True)
class H3Result:
    supported: bool
    n_r4_exceeds_r1: int
    n_r4_exceeds_r2: int
    n_r4_available: int
    note: str


def evaluate_h3(results: list[RunResult]) -> H3Result:
    """H3: R4 recovery time exceeds R1 and R2 in at least some runs.

    R4 awaits decision D3 (metric not yet implemented), so with current data
    R4 is never available and H3 is not assessable.
    """
    n_r4_exceeds_r1 = 0
    n_r4_exceeds_r2 = 0
    n_r4_available = 0
    for r in results:
        for f in r.faults:
            if f.r4_closed_loop_s is None:
                continue
            n_r4_available += 1
            if f.r1_supply_s is not None and f.r4_closed_loop_s > f.r1_supply_s:
                n_r4_exceeds_r1 += 1
            if f.r2_output_s is not None and f.r4_closed_loop_s > f.r2_output_s:
                n_r4_exceeds_r2 += 1
    supported = n_r4_available > 0 and (n_r4_exceeds_r1 > 0 or n_r4_exceeds_r2 > 0)
    if n_r4_available == 0:
        note = "H3 not assessable: R4 metric not implemented (awaits decision D3)."
    elif supported:
        note = "H3 supported: R4 exceeds R1 and/or R2 in at least some runs."
    else:
        note = "H3 not supported: R4 available but does not exceed R1/R2."
    return H3Result(
        supported=supported,
        n_r4_exceeds_r1=n_r4_exceeds_r1,
        n_r4_exceeds_r2=n_r4_exceeds_r2,
        n_r4_available=n_r4_available,
        note=note,
    )
