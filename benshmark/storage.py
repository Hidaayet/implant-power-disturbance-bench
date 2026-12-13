"""Run storage: append-only JSONL metadata plus raw numpy arrays.

Every run is persisted append-only with metadata: git commit hash, config
snapshot, seed, timestamps, instrument calibration IDs. Supports resuming
run_condition_b after interruption. Raw captures are never edited.
"""
from __future__ import annotations

import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from .classify import FaultRecord
from .config import Protocol
from .runner import Run, RunResult, _do
from .sweep import BoundarySearch, stage1_plan
from .taxonomy import FaultClass, Safety


class RunStore:
    """Append-only run store: one JSONL record per run, raw arrays as .npy."""

    def __init__(self, run_dir: str | Path):
        self.run_dir = Path(run_dir)
        self.run_dir.mkdir(parents=True, exist_ok=True)
        self.metadata_path = self.run_dir / "runs.jsonl"
        self.arrays_dir = self.run_dir / "arrays"
        self.arrays_dir.mkdir(exist_ok=True)
        self._records: list[dict] = self._load()

    @classmethod
    def open(cls, run_dir: str | Path) -> "RunStore":
        return cls(Path(run_dir))

    def _load(self) -> list[dict]:
        records: list[dict] = []
        if self.metadata_path.exists():
            with open(self.metadata_path) as f:
                for line in f:
                    line = line.strip()
                    if line:
                        records.append(json.loads(line))
        return records

    def _git_commit(self) -> str | None:
        try:
            result = subprocess.run(
                ["git", "rev-parse", "HEAD"],
                capture_output=True, text=True,
            )
            if result.returncode == 0:
                return result.stdout.strip()
        except (FileNotFoundError, OSError, subprocess.SubprocessError):
            pass
        return None

    def completed_run_ids(self) -> set[int]:
        return {r["run_id"] for r in self._records}

    def records(self) -> list[dict]:
        return list(self._records)

    def load_results(self, condition: str | None = None) -> list[RunResult]:
        """Reconstruct RunResult objects from stored records.

        Optionally filter by condition ("A" | "B" | "C").
        """
        results: list[RunResult] = []
        for rec in self._records:
            if condition is not None and rec["condition"] != condition:
                continue
            run = Run(
                rec["run_id"], rec["stage"], rec["duration_s"], rec["depth"], rec["rep"],
                rec.get("edge_s"), rec.get("recurrence"),
            )
            faults = [
                FaultRecord(
                    run_id=rec["run_id"], condition=rec["condition"],
                    fault_class=FaultClass(fr["fault_class"]), safety=Safety(fr["safety"]),
                    safety_detail=fr.get("safety_detail", ""),
                    onset_s=fr.get("onset_s"), r1_supply_s=fr.get("r1_supply_s"),
                    r2_output_s=fr.get("r2_output_s"), r3_waveform_s=fr.get("r3_waveform_s"),
                    r4_closed_loop_s=fr.get("r4_closed_loop_s"),
                )
                for fr in rec.get("faults", [])
            ]
            results.append(RunResult(run, rec["condition"], faults))
        return results

    def append(self, result: RunResult, condition: str, p: Protocol,
               calibration_ids: dict | None = None,
               raw_arrays: dict[str, np.ndarray] | None = None) -> None:
        """Append one run result. Raises if the run_id is already stored."""
        run_id = result.run.run_id
        if run_id in self.completed_run_ids():
            raise ValueError(f"Run {run_id} already recorded (append-only store).")

        record = {
            "run_id": run_id,
            "condition": condition,
            "stage": result.run.stage,
            "duration_s": result.run.duration_s,
            "depth": result.run.depth,
            "rep": result.run.rep,
            "edge_s": result.run.edge_s,
            "recurrence": result.run.recurrence,
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "config_snapshot": _config_snapshot(p),
            "seed": p.seed,
            "git_commit": self._git_commit(),
            "instrument_calibration_ids": calibration_ids,
            "failed": result.failed,
            "faults": [_fault_record_dict(f) for f in result.faults],
            "raw_arrays": {},
        }

        if raw_arrays:
            for name, arr in raw_arrays.items():
                array_path = self.arrays_dir / f"run_{run_id}_{name}.npy"
                np.save(array_path, np.asarray(arr))
                record["raw_arrays"][name] = str(array_path.relative_to(self.run_dir))

        with open(self.metadata_path, "a") as f:
            f.write(json.dumps(record) + "\n")
        self._records.append(record)


def _config_snapshot(p: Protocol) -> dict:
    return {
        "anchor_depths": p.anchor_depths,
        "durations_s": p.durations_s,
        "stage1_reps": p.stage1_reps,
        "boundary_reps": p.boundary_reps,
        "bracket_width": p.bracket_width,
        "max_runs_per_duration": p.max_runs_per_duration,
        "seed": p.seed,
        "min_claimed_event_s": p.min_claimed_event_s,
        "sync_ratio": p.sync_ratio,
        "supply_recovery_tol_v": p.supply_recovery_tol_v,
        "output_resume_threshold_a": p.output_resume_threshold_a,
        "waveform_tol": p.waveform_tol,
    }


def _fault_record_dict(f: FaultRecord) -> dict:
    return {
        "fault_class": f.fault_class.value,
        "safety": f.safety.value,
        "safety_detail": f.safety_detail,
        "onset_s": f.onset_s,
        "r1_supply_s": f.r1_supply_s,
        "r2_output_s": f.r2_output_s,
        "r3_waveform_s": f.r3_waveform_s,
        "r4_closed_loop_s": f.r4_closed_loop_s,
    }


def run_condition_b_resumable(rig, p: Protocol, cfg, store: RunStore,
                              calibration_ids: dict | None = None):
    """Run condition B, resuming from an existing store if present.

    Skips runs already recorded. Rebuilds BoundarySearch state from stored
    results so bisection continues correctly after interruption. Returns
    (results, outcomes) like `run_condition_b`.
    """
    results: list[RunResult] = []
    searches = {d: BoundarySearch(d, p) for d in p.durations_s}

    # Replay stored results to rebuild search state
    for rec in store.records():
        if rec["condition"] != "B":
            continue
        run = Run(
            rec["run_id"], rec["stage"], rec["duration_s"], rec["depth"], rec["rep"],
            rec.get("edge_s"), rec.get("recurrence"),
        )
        faults = [
            FaultRecord(
                run_id=rec["run_id"], condition=rec["condition"],
                fault_class=FaultClass(fr["fault_class"]), safety=Safety(fr["safety"]),
                safety_detail=fr.get("safety_detail", ""),
                onset_s=fr.get("onset_s"), r1_supply_s=fr.get("r1_supply_s"),
                r2_output_s=fr.get("r2_output_s"), r3_waveform_s=fr.get("r3_waveform_s"),
                r4_closed_loop_s=fr.get("r4_closed_loop_s"),
            )
            for fr in rec.get("faults", [])
        ]
        results.append(RunResult(run, rec["condition"], faults))
        searches[run.duration_s].record(run.depth, results[-1].failed)

    completed = store.completed_run_ids()

    # Stage 1: randomised anchor grid, skipping completed runs
    for run in stage1_plan(p):
        if run.run_id in completed:
            continue
        r = _do(rig, run, "B", cfg)
        searches[run.duration_s].record(run.depth, r.failed)
        results.append(r)
        store.append(r, "B", p, calibration_ids=calibration_ids)

    # Stage 2: per-duration bisection, resumable
    next_id = max([r.run.run_id for r in results], default=-1) + 1
    outcomes: dict = {}
    for d, s in searches.items():
        while True:
            step = s.next_step()
            if step["action"] == "done":
                outcomes[d] = step
                break
            for rep in range(step["reps"]):
                run = Run(next_id, 2, d, step["depth"], rep)
                next_id += 1
                if run.run_id in completed:
                    continue
                r = _do(rig, run, "B", cfg)
                s.record(run.depth, r.failed)
                results.append(r)
                store.append(r, "B", p, calibration_ids=calibration_ids)

    return results, outcomes
