import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "examples"))
from simulated_rig import SimulatedRig, make_cfg  # noqa: E402

from benshmark.classify import FaultRecord, classify_observation
from benshmark.config import Protocol
from benshmark.runner import Run, RunResult
from benshmark.storage import RunStore, run_condition_b_resumable
from benshmark.taxonomy import FaultClass, Safety


def _tmp_store(tmp_path):
    return RunStore(tmp_path / "runs")


def test_store_append_and_read(tmp_path):
    store = _tmp_store(tmp_path)
    p = Protocol(min_claimed_event_s=1e-3)
    cfg = make_cfg()
    rig = SimulatedRig()
    run = Run(0, 1, 0.1, 0.5, 0)
    obs = rig.execute(run, "B")
    result = RunResult(run, "B", classify_observation(obs, cfg, 0, "B"))
    store.append(result, "B", p)
    records = store.records()
    assert len(records) == 1
    assert records[0]["run_id"] == 0
    assert records[0]["condition"] == "B"
    assert records[0]["seed"] == p.seed
    assert "config_snapshot" in records[0]
    assert "git_commit" in records[0]
    assert "timestamp_utc" in records[0]
    assert "instrument_calibration_ids" in records[0]


def test_store_append_only_no_duplicates(tmp_path):
    store = _tmp_store(tmp_path)
    p = Protocol()
    cfg = make_cfg()
    rig = SimulatedRig()
    run = Run(0, 1, 0.1, 0.5, 0)
    obs = rig.execute(run, "B")
    result = RunResult(run, "B", classify_observation(obs, cfg, 0, "B"))
    store.append(result, "B", p)
    with pytest.raises(ValueError, match="already recorded"):
        store.append(result, "B", p)


def test_store_raw_arrays(tmp_path):
    store = _tmp_store(tmp_path)
    p = Protocol()
    run = Run(0, 1, 0.1, 0.5, 0)
    result = RunResult(run, "B", [])
    store.append(result, "B", p, raw_arrays={"current": np.array([1.0, 2.0, 3.0])})
    rec = store.records()[0]
    assert "current" in rec["raw_arrays"]
    loaded = np.load(store.run_dir / rec["raw_arrays"]["current"])
    assert np.array_equal(loaded, np.array([1.0, 2.0, 3.0]))


def test_store_git_commit_none_when_no_git(tmp_path, monkeypatch):
    store = _tmp_store(tmp_path)

    def fake_run(*args, **kwargs):
        class FakeResult:
            returncode = 1
            stdout = ""
        return FakeResult()

    monkeypatch.setattr(subprocess, "run", fake_run)
    assert store._git_commit() is None


def test_resumable_runs_full_pipeline(tmp_path):
    store = _tmp_store(tmp_path)
    p = Protocol(stage1_reps=2, boundary_reps=3, max_runs_per_duration=20)
    cfg = make_cfg()
    results, outcomes = run_condition_b_resumable(SimulatedRig(), p, cfg, store)
    assert len(results) > 0
    assert len(outcomes) == len(p.durations_s)
    records = store.records()
    assert len(records) == len(results)
    for d, o in outcomes.items():
        assert o["reason"] == "bracketed", (d, o)


def test_resumable_no_reexecution_on_full_resume(tmp_path):
    """Run full pipeline, store all results, then resume: zero re-executions."""
    store = _tmp_store(tmp_path)
    p = Protocol(stage1_reps=2, boundary_reps=3, max_runs_per_duration=20)
    cfg = make_cfg()

    call_count = {"n": 0}

    class CountingRig:
        def execute(self, run, condition):
            call_count["n"] += 1
            return SimulatedRig().execute(run, condition)

    # First run: full pipeline
    rig1 = CountingRig()
    results1, outcomes1 = run_condition_b_resumable(rig1, p, cfg, store)
    first_calls = call_count["n"]
    first_records = len(store.records())
    assert first_calls == first_records

    # Resume: all runs already stored, so zero new executions
    rig2 = CountingRig()
    results2, outcomes2 = run_condition_b_resumable(rig2, p, cfg, store)
    assert call_count["n"] == first_calls, "re-executed already-stored runs"
    assert len(store.records()) == first_records
    for d in p.durations_s:
        assert outcomes1[d] == outcomes2[d], d


def test_resumable_replay_reconstructs_faults(tmp_path):
    store = _tmp_store(tmp_path)
    p = Protocol(stage1_reps=1, boundary_reps=2, max_runs_per_duration=10)
    cfg = make_cfg()
    results1, _ = run_condition_b_resumable(SimulatedRig(), p, cfg, store)

    # Resume and check fault classes are reconstructed correctly
    results2, _ = run_condition_b_resumable(SimulatedRig(), p, cfg, store)
    assert len(results1) == len(results2)
    for r1, r2 in zip(results1, results2):
        classes1 = {f.fault_class for f in r1.faults}
        classes2 = {f.fault_class for f in r2.faults}
        assert classes1 == classes2
