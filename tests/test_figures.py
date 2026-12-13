import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from benshmark.analysis import evaluate_h1, evaluate_h2, evaluate_h3
from benshmark.config import Protocol
from benshmark.figures import regenerate_figures
from benshmark.runner import Run, RunResult
from benshmark.storage import RunStore
from benshmark.taxonomy import FaultClass, FaultRecord, Safety


def _store_with_results(tmp_path):
    store = RunStore(tmp_path / "runs")
    p = Protocol()
    results = [
        RunResult(Run(0, 1, 0.1, 0.7, 0), "A", []),
        RunResult(Run(1, 1, 0.1, 0.5, 0), "B", [
            FaultRecord(1, "B", FaultClass.F5_THERAPY_INTERRUPTION, Safety.S0_WITHIN_ENVELOPE,
                        r1_supply_s=0.1, r2_output_s=0.2),
        ]),
        RunResult(Run(2, 1, 0.1, 0.2, 0), "B", [
            FaultRecord(2, "B", FaultClass.F3_TRUNCATED_OR_WRONG_PULSE, Safety.S1_VIOLATED,
                        r1_supply_s=0.3, r2_output_s=0.05, r3_waveform_s=0.15),
            FaultRecord(2, "B", FaultClass.F1_MISSED_DETECTION, Safety.S2_NOT_ASSESSABLE),
        ]),
    ]
    for r in results:
        store.append(r, r.condition, p)
    return store, results


def test_regenerate_figures_writes_outputs(tmp_path):
    store, results = _store_with_results(tmp_path)
    out_dir = tmp_path / "out"
    written = regenerate_figures(store.run_dir, out_dir)
    assert Path(written["failure_map_png"]).exists()
    assert Path(written["s1_fraction_png"]).exists()
    assert Path(written["recovery_png"]).exists()
    assert Path(written["h_tests_csv"]).exists()
    assert Path(written["manifest"]).exists()

    # Check CSV contents
    h_lines = (out_dir / "h_tests.csv").read_text().strip().splitlines()
    assert h_lines[0] == "hypothesis,supported,note"
    assert any("H1" in line for line in h_lines)
    assert any("H2" in line for line in h_lines)
    assert any("H3" in line for line in h_lines)

    manifest = json.loads((out_dir / "manifest.json").read_text())
    assert manifest["n_runs"] == 3
    assert manifest["conditions"]["A"] == 1
    assert manifest["conditions"]["B"] == 2


def test_regenerate_figures_empty_store(tmp_path):
    store = RunStore(tmp_path / "runs_empty")
    out_dir = tmp_path / "out_empty"
    written = regenerate_figures(store.run_dir, out_dir)
    assert Path(written["manifest"]).exists()
    manifest = json.loads((out_dir / "manifest.json").read_text())
    assert manifest["n_runs"] == 0


def test_cli_entry_point(tmp_path):
    store, _ = _store_with_results(tmp_path)
    out_dir = tmp_path / "out_cli"
    res = subprocess.run(
        [sys.executable, "-m", "benshmark.figures", "--run-dir", str(store.run_dir),
         "--out-dir", str(out_dir)],
        capture_output=True, text=True,
    )
    assert res.returncode == 0, res.stderr
    assert (out_dir / "failure_map.png").exists()
    assert "failure_map_png:" in res.stdout


def test_h1_from_known_results():
    results_a = [RunResult(Run(0, 1, 0.1, 1.0, 0), "A", [])]
    results_b = [RunResult(Run(1, 1, 0.1, 0.2, 0), "B", [
        FaultRecord(1, "B", FaultClass.F5_THERAPY_INTERRUPTION, Safety.S0_WITHIN_ENVELOPE),
    ])]
    res = evaluate_h1({"A": results_a, "B": results_b})
    assert res.supported is True
    assert res.classes_in_b_or_c_not_a == ["F5"]


def test_h2_from_known_boundaries():
    b_b = {0.1: {"fail_depth": 0.6, "pass_depth": 0.7}}
    b_c = {0.1: {"fail_depth": 0.4, "pass_depth": 0.5}}
    res = evaluate_h2(b_b, b_c)
    assert res.supported is True
    b_same = {0.1: {"fail_depth": 0.6, "pass_depth": 0.7}}
    res2 = evaluate_h2(b_same, b_same)
    assert res2.supported is False


def test_h3_from_known_results():
    results = [RunResult(Run(0, 1, 0.1, 0.2, 0), "B", [
        FaultRecord(0, "B", FaultClass.F5_THERAPY_INTERRUPTION, Safety.S0_WITHIN_ENVELOPE,
                    r1_supply_s=0.1, r2_output_s=0.2, r4_closed_loop_s=0.5),
    ])]
    res = evaluate_h3(results)
    assert res.supported is True
    assert res.n_r4_available == 1
    assert res.n_r4_exceeds_r1 == 1
    assert res.n_r4_exceeds_r2 == 1
