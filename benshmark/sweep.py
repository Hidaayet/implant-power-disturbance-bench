"""Condition B planning: anchor grid, bisection to the failure boundary, boundary factors.

Monotonicity assumption: more severe disturbance (lower depth) fails at least as often.
A cell is 'failing' when its failure rate >= 0.5. If the data contradict monotonicity
the search stops and says so; it never guesses.
"""
import random
from dataclasses import dataclass

from .config import Protocol


@dataclass(frozen=True)
class Run:
    run_id: int
    stage: int
    duration_s: float
    depth: float
    rep: int
    edge_s: float | None = None
    recurrence: int | None = None


def stage1_plan(p: Protocol) -> list[Run]:
    cells = [(d, depth, rep) for d in p.durations_s
             for depth in p.anchor_depths for rep in range(p.stage1_reps)]
    random.Random(p.seed).shuffle(cells)
    return [Run(i, 1, d, depth, rep) for i, (d, depth, rep) in enumerate(cells)]


class BoundarySearch:
    """Coarse-to-fine search for one duration. Feed results with record(), ask next_step()."""

    def __init__(self, duration_s: float, p: Protocol):
        self.duration_s = duration_s
        self.p = p
        self.results: dict[float, list[bool]] = {}

    def record(self, depth: float, failed: bool) -> None:
        self.results.setdefault(round(depth, 6), []).append(bool(failed))

    def n_runs(self) -> int:
        return sum(len(v) for v in self.results.values())

    def _fails(self, depth: float) -> bool:
        v = self.results[depth]
        return sum(v) / len(v) >= 0.5

    def next_step(self) -> dict:
        p = self.p
        if not self.results:
            return {"action": "run_stage1"}
        fail = [d for d in self.results if self._fails(d)]
        ok = [d for d in self.results if not self._fails(d)]
        if not fail:
            return {"action": "done", "reason": "no_failure_bounded",
                    "margin_bound_depth": min(self.results)}
        if ok and min(ok) < max(fail):
            return {"action": "done", "reason": "non_monotonic"}
        lo, assumed = max(fail), not ok
        hi = 1.0 if assumed else min(ok)      # 1.0 assumes nominal supply passed (condition A)
        if hi - lo <= p.bracket_width + 1e-9:
            for end in (lo, hi):
                if end in self.results and len(self.results[end]) < p.boundary_reps:
                    return {"action": "run", "depth": end,
                            "reps": p.boundary_reps - len(self.results[end])}
            return {"action": "done", "reason": "bracketed", "fail_depth": lo,
                    "pass_depth": hi, "pass_depth_assumed_nominal": assumed}
        if self.n_runs() >= p.max_runs_per_duration:
            return {"action": "done", "reason": "run_cap", "fail_depth": lo, "pass_depth": hi}
        return {"action": "run", "depth": round((lo + hi) / 2, 4), "reps": p.stage1_reps}


def boundary_factor_plan(p: Protocol, duration_s: float, depth: float,
                         edge_levels_s: tuple, recurrence_levels: tuple,
                         start_id: int = 0) -> list[Run]:
    """Stage 3: vary edge rate and recurrence one factor at a time, at the boundary only.
    Levels are DUT/profile specific, so they are explicit arguments."""
    if len(edge_levels_s) != 2 or len(recurrence_levels) != 2:
        raise ValueError("Protocol uses two levels per factor.")
    cells = ([(e, None) for e in edge_levels_s] + [(None, r) for r in recurrence_levels])
    runs = [(e, r, rep) for e, r in cells for rep in range(p.boundary_reps)]
    random.Random(p.seed + 3).shuffle(runs)
    return [Run(start_id + i, 3, duration_s, depth, rep, e, r)
            for i, (e, r, rep) in enumerate(runs)]
