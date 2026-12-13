import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from benshmark.sync import analyze_loopback


def _write_capture(tmp_path, edges):
    p = Path(tmp_path) / "capture.json"
    p.write_text(json.dumps(edges))
    return str(p)


def _run_cli(tmp_path, edges, budget_s, reference="ref"):
    p = _write_capture(tmp_path, edges)
    return subprocess.run(
        [sys.executable, "-m", "benshmark.cli", "--capture", p,
         "--reference", reference, "--budget-s", str(budget_s)],
        capture_output=True, text=True,
    )


def test_cli_exits_zero_within_budget(tmp_path):
    rng = np.random.default_rng(3)
    ref = np.cumsum(rng.uniform(0.01, 0.02, 50))
    good = ref + 1e-6 + rng.normal(0, 0.5e-6, 50)
    res = _run_cli(tmp_path, {"ref": ref.tolist(), "good": good.tolist()}, 20e-6)
    assert res.returncode == 0
    report = json.loads(res.stdout)
    assert report["all_within_budget"]


def test_cli_exits_nonzero_outside_budget(tmp_path):
    rng = np.random.default_rng(4)
    ref = np.cumsum(rng.uniform(0.01, 0.02, 50))
    bad = ref + rng.normal(0, 100e-6, 50)
    res = _run_cli(tmp_path, {"ref": ref.tolist(), "bad": bad.tolist()}, 10e-6)
    assert res.returncode != 0
    report = json.loads(res.stdout)
    assert not report["all_within_budget"]


def test_cli_missing_reference_raises(tmp_path):
    rng = np.random.default_rng(5)
    ref = np.cumsum(rng.uniform(0.01, 0.02, 50))
    p = _write_capture(tmp_path, {"ref": ref.tolist()})
    res = _run_cli(tmp_path, {"ref": ref.tolist()}, 10e-6, reference="missing")
    assert res.returncode != 0
    assert "missing" in res.stderr or res.returncode != 0


def test_analyze_loopback_known_values():
    rng = np.random.default_rng(6)
    ref = np.cumsum(rng.uniform(0.01, 0.02, 200))
    good = ref + 5e-6 + rng.normal(0, 1e-6, 200)
    out = analyze_loopback({"ref": ref, "good": good}, "ref", 10e-6)
    assert out["channels"]["good"]["within_budget"]
    assert out["all_within_budget"]
