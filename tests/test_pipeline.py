import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "examples"))
from simulated_rig import FS, SimulatedRig, THRESH, make_cfg  # noqa: E402

from benshmark.classify import Observation, classify_observation  # noqa: E402
from benshmark.config import Protocol  # noqa: E402
from benshmark.runner import run_condition_b, summarise  # noqa: E402
from benshmark.sweep import Run  # noqa: E402
from benshmark.taxonomy import FaultClass, Safety  # noqa: E402


def _classes(run, cond="B"):
    obs = SimulatedRig().execute(run, cond)
    return {f.fault_class for f in classify_observation(obs, make_cfg(), 0, cond)}


def test_condition_a_has_no_faults():
    assert _classes(Run(0, 1, 0.1, 1.0, 0), "A") == set()


def test_pass_has_no_faults_and_fail_is_detected():
    assert _classes(Run(0, 1, 0.1, 0.9, 0)) == set()
    assert FaultClass.F3_TRUNCATED_OR_WRONG_PULSE in _classes(Run(0, 1, 0.1, 0.2, 0))


def test_long_dropout_gives_interruption_then_missed_detection():
    c = _classes(Run(0, 1, 1.0, 0.0, 0))
    assert FaultClass.F5_THERAPY_INTERRUPTION in c and FaultClass.F1_MISSED_DETECTION in c


def test_safe_interruption_vs_unsafe_transient():
    cfg = make_cfg()
    safe = SimulatedRig().execute(Run(0, 1, 1.0, 0.0, 0), "B")
    f5 = [f for f in classify_observation(safe, cfg, 0, "B")
          if f.fault_class == FaultClass.F5_THERAPY_INTERRUPTION][0]
    assert f5.safety == Safety.S0_WITHIN_ENVELOPE          # zero output is safe
    bad = SimulatedRig().execute(Run(0, 1, 0.1, 0.2, 0), "B")
    f3 = [f for f in classify_observation(bad, cfg, 0, "B")
          if f.fault_class == FaultClass.F3_TRUNCATED_OR_WRONG_PULSE][0]
    assert f3.safety == Safety.S1_VIOLATED                  # unbalanced charge


def test_unintended_output_in_and_out_of_window():
    cfg = make_cfg()
    x = np.zeros(int(2 * FS))
    x[int(0.9 * FS):int(0.9 * FS) + 20] = 1e-3     # inside window, no event
    x[int(1.7 * FS):int(1.7 * FS) + 20] = 1e-3     # outside window, no event
    obs = Observation(FS, x, [], (0.5, 1.0))
    c = [f.fault_class for f in classify_observation(obs, cfg, 0, "B")]
    assert FaultClass.F4_UNINTENDED_OUTPUT in c and FaultClass.F2_FALSE_TRIGGER in c


def test_end_to_end_finds_the_invented_boundaries():
    results, outcomes = run_condition_b(SimulatedRig(), Protocol(), make_cfg())
    for d, o in outcomes.items():
        assert o["reason"] == "bracketed", (d, o)
        assert o["fail_depth"] < THRESH[d] <= o["pass_depth"] + 1e-9
    assert all(r["n"] >= 5 for r in summarise(results))
