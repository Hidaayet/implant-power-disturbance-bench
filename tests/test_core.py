import numpy as np
import pytest

from powerhil.config import Protocol
from powerhil.metrology import SafetyEnvelope, classify_safety, extract_phases, net_charge
from powerhil.stats import wilson_ci
from powerhil.sweep import BoundarySearch, boundary_factor_plan, stage1_plan
from powerhil.sync import analyze_loopback
from powerhil.taxonomy import Safety


def test_wilson_known_values():
    lo, hi = wilson_ci(0, 10)
    assert lo == 0.0 and 0.25 < hi < 0.32
    lo, hi = wilson_ci(5, 10)
    assert lo < 0.5 < hi
    with pytest.raises(ValueError):
        wilson_ci(11, 10)


def test_d1_must_be_set():
    with pytest.raises(ValueError):
        Protocol().required_sync_s()
    assert Protocol(min_claimed_event_s=100e-6).required_sync_s() == pytest.approx(10e-6)


def test_stage1_plan_size_and_reproducible():
    p = Protocol()
    a, b = stage1_plan(p), stage1_plan(p)
    assert len(a) == 3 * 3 * 5 and a == b
    assert [r.run_id for r in a] == list(range(len(a)))


def _simulate(threshold, p=None):
    p = p or Protocol()
    s = BoundarySearch(0.1, p)
    for depth in p.anchor_depths:
        for _ in range(p.stage1_reps):
            s.record(depth, depth < threshold)
    for _ in range(100):
        step = s.next_step()
        if step["action"] == "done":
            return step, s
        for _ in range(step["reps"]):
            s.record(step["depth"], step["depth"] < threshold)
    raise AssertionError("search did not terminate")


def test_bisection_finds_bracket_and_tops_up():
    step, s = _simulate(0.62)
    assert step["reason"] == "bracketed"
    assert step["pass_depth"] - step["fail_depth"] <= 0.05 + 1e-9
    assert step["fail_depth"] < 0.62 <= step["pass_depth"]
    assert len(s.results[step["fail_depth"]]) >= 10
    assert len(s.results[step["pass_depth"]]) >= 10


def test_no_failure_is_bounded_not_measured():
    step, _ = _simulate(-1.0)
    assert step["reason"] == "no_failure_bounded" and step["margin_bound_depth"] == 0.0


def test_non_monotonic_is_reported():
    p = Protocol()
    s = BoundarySearch(0.1, p)
    for _ in range(5):
        s.record(0.7, True)
        s.record(0.5, False)
    assert s.next_step()["reason"] == "non_monotonic"


def test_fails_everywhere_uses_assumed_nominal():
    step, _ = _simulate(2.0)
    assert step["reason"] == "bracketed" and step["pass_depth_assumed_nominal"]


def test_boundary_factor_plan():
    p = Protocol()
    runs = boundary_factor_plan(p, 0.1, 0.6, (1e-3, 1e-5), (1, 5))
    assert len(runs) == 4 * p.boundary_reps and all(r.stage == 3 for r in runs)
    with pytest.raises(ValueError):
        boundary_factor_plan(p, 0.1, 0.6, (1e-3,), (1, 5))


def test_sync_recovers_known_offset_and_jitter():
    rng = np.random.default_rng(0)
    ref = np.cumsum(rng.uniform(0.01, 0.02, 200))
    good = ref + 5e-6 + rng.normal(0, 1e-6, 200)
    bad = ref + rng.normal(0, 50e-6, 200)
    out = analyze_loopback({"ref": ref, "good": good, "bad": bad}, "ref", 10e-6)
    assert out["channels"]["good"]["mean_offset_s"] == pytest.approx(5e-6, abs=1e-6)
    assert out["channels"]["good"]["within_budget"]
    assert not out["channels"]["bad"]["within_budget"] and not out["all_within_budget"]


def _biphasic(fs=1e6, amp=1e-3, width=200e-6, scale_second=1.0, n=3000):
    x = np.zeros(n)
    w = int(width * fs)
    x[500:500 + w] = amp
    x[500 + w + 50:500 + 2 * w + 50] = -amp * scale_second
    return x, fs


ENV = SafetyEnvelope(2e-3, 0.5e-6, 50e-9, 1e-6)


def test_phases_and_charge_balance():
    x, fs = _biphasic()
    ph = extract_phases(x, fs, 1e-4)
    assert len(ph) == 2 and ph[0].charge_c == pytest.approx(0.2e-6)
    assert net_charge(x, fs) == pytest.approx(0.0, abs=1e-12)


def test_safety_classification():
    x, fs = _biphasic()
    quiet = np.zeros(len(x), bool)
    quiet[:400] = True
    assert classify_safety(x, fs, ENV, 1e-4, quiet)[0] == Safety.S0_WITHIN_ENVELOPE
    y, _ = _biphasic(scale_second=0.5)           # imbalanced
    s, why = classify_safety(y, fs, ENV, 1e-4, quiet)
    assert s == Safety.S1_VIOLATED and "net_charge" in why
    z, _ = _biphasic(amp=3e-3)                   # amplitude too high
    assert "amplitude" in classify_safety(z, fs, ENV, 1e-4, quiet)[1]
    assert classify_safety(x, fs, SafetyEnvelope(), 1e-4, quiet)[0] == Safety.S2_NOT_ASSESSABLE
    assert classify_safety(x, fs, ENV, 1e-4, None)[0] == Safety.S2_NOT_ASSESSABLE
    assert classify_safety(None, fs, ENV, 1e-4, quiet)[0] == Safety.S2_NOT_ASSESSABLE
