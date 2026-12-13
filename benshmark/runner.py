"""Executes condition B end to end against any Rig, and summarises failure rates."""
from collections import defaultdict
from dataclasses import dataclass
from typing import Protocol as TypingProtocol

from .classify import ClassifyConfig, Observation, classify_observation
from .config import Protocol
from .stats import wilson_ci
from .sweep import BoundarySearch, Run, stage1_plan
from .taxonomy import FaultRecord


class Rig(TypingProtocol):
    """Hardware (or simulator) boundary. Implement execute() for a real setup."""
    def execute(self, run: Run, condition: str) -> Observation: ...


@dataclass
class RunResult:
    run: Run
    condition: str
    faults: list[FaultRecord]

    @property
    def failed(self) -> bool:
        return bool(self.faults)


def _do(rig: Rig, run: Run, condition: str, cfg: ClassifyConfig) -> RunResult:
    obs = rig.execute(run, condition)
    return RunResult(run, condition, classify_observation(obs, cfg, run.run_id, condition))


def run_condition_b(rig: Rig, p: Protocol, cfg: ClassifyConfig):
    """Stage 1 grid (randomised), then per-duration bisection. Stage-2 runs are sequential
    by necessity: each depth depends on earlier outcomes. Returns (results, outcomes)."""
    results: list[RunResult] = []
    searches = {d: BoundarySearch(d, p) for d in p.durations_s}
    for run in stage1_plan(p):
        r = _do(rig, run, "B", cfg)
        searches[run.duration_s].record(run.depth, r.failed)
        results.append(r)
    next_id, outcomes = len(results), {}
    for d, s in searches.items():
        while True:
            step = s.next_step()
            if step["action"] == "done":
                outcomes[d] = step
                break
            for rep in range(step["reps"]):
                run = Run(next_id, 2, d, step["depth"], rep)
                next_id += 1
                r = _do(rig, run, "B", cfg)
                s.record(run.depth, r.failed)
                results.append(r)
    return results, outcomes


def summarise(results: list[RunResult]) -> list[dict]:
    """Failure rate per (duration, depth) with Wilson 95% CI."""
    cells = defaultdict(list)
    for r in results:
        cells[(r.run.duration_s, r.run.depth)].append(r.failed)
    rows = []
    for (d, depth), v in sorted(cells.items()):
        k, n = sum(v), len(v)
        lo, hi = wilson_ci(k, n)
        rows.append({"duration_s": d, "depth": depth, "n": n, "failures": k,
                     "rate": k / n, "ci_low": lo, "ci_high": hi})
    return rows
