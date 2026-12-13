import pytest

from benshmark.analysis import (
    FailureMapCell,
    H1Result,
    H2Result,
    H3Result,
    RecoveryDistribution,
    SafetyFraction,
    evaluate_h1,
    evaluate_h2,
    evaluate_h3,
    failure_map,
    recovery_distributions,
    s1_fraction_by_class,
)
from benshmark.config import Protocol
from benshmark.runner import Run, RunResult
from benshmark.taxonomy import FaultClass, FaultRecord, Safety


def _run_result(run_id, condition, faults, duration_s=0.1, depth=0.5):
    run = Run(run_id, 1, duration_s, depth, 0)
    return RunResult(run, condition, faults)


def _fault(fault_class, safety, r1=None, r2=None, r3=None, r4=None):
    return FaultRecord(
        run_id=0, condition="B", fault_class=fault_class, safety=safety,
        r1_supply_s=r1, r2_output_s=r2, r3_waveform_s=r3, r4_closed_loop_s=r4,
    )


def test_failure_map_known_cells():
    results = [
        _run_result(0, "B", [_fault(FaultClass.F1_MISSED_DETECTION, Safety.S0_WITHIN_ENVELOPE)], 0.1, 0.7),
        _run_result(1, "B", [], 0.1, 0.7),
        _run_result(2, "B", [], 0.1, 0.7),
        _run_result(3, "B", [_fault(FaultClass.F3_TRUNCATED_OR_WRONG_PULSE, Safety.S1_VIOLATED)], 0.1, 0.2),
        _run_result(4, "B", [_fault(FaultClass.F3_TRUNCATED_OR_WRONG_PULSE, Safety.S1_VIOLATED)], 0.1, 0.2),
    ]

    fmap = failure_map(results)
    cells = {c.depth: c for c in fmap.cells}
    assert cells[0.7].n == 3 and cells[0.7].failures == 1
    assert cells[0.7].rate == pytest.approx(1 / 3)
    assert cells[0.7].is_failing is False
    assert cells[0.2].n == 2 and cells[0.2].failures == 2
    assert cells[0.2].rate == 1.0
    assert cells[0.2].is_failing is True
    # Wilson CI for 1/3 (lower bound > 0 since k>0)
    lo, hi = cells[0.7].ci_low, cells[0.7].ci_high
    assert 0.0 < lo < hi < 1.0
    # Wilson CI for 2/2
    lo2, hi2 = cells[0.2].ci_low, cells[0.2].ci_high
    assert hi2 == 1.0 and 0.0 < lo2 < 1.0


def test_s1_fraction_by_class_known():
    results = [
        _run_result(0, "B", [
            _fault(FaultClass.F1_MISSED_DETECTION, Safety.S1_VIOLATED),
            _fault(FaultClass.F1_MISSED_DETECTION, Safety.S0_WITHIN_ENVELOPE),
            _fault(FaultClass.F1_MISSED_DETECTION, Safety.S2_NOT_ASSESSABLE),
        ]),
        _run_result(1, "B", [
            _fault(FaultClass.F3_TRUNCATED_OR_WRONG_PULSE, Safety.S1_VIOLATED),
            _fault(FaultClass.F3_TRUNCATED_OR_WRONG_PULSE, Safety.S1_VIOLATED),
        ]),
    ]
    out = {sf.fault_class: sf for sf in s1_fraction_by_class(results)}
    f1 = out["F1"]
    assert f1.n_faults == 3 and f1.n_s1 == 1
    assert f1.fraction_s1 == pytest.approx(1 / 3)
    f3 = out["F3"]
    assert f3.n_faults == 2 and f3.n_s1 == 2
    assert f3.fraction_s1 == 1.0


def test_recovery_distributions_separate_levels():
    results = [
        _run_result(0, "B", [
            _fault(FaultClass.F5_THERAPY_INTERRUPTION, Safety.S0_WITHIN_ENVELOPE, r1=0.1, r2=0.2),
            _fault(FaultClass.F1_MISSED_DETECTION, Safety.S0_WITHIN_ENVELOPE, r1=0.3, r4=0.5),
        ]),
        _run_result(1, "B", [
            _fault(FaultClass.F4_UNINTENDED_OUTPUT, Safety.S1_VIOLATED, r2=0.05, r3=0.15),
        ]),
    ]
    dist = recovery_distributions(results)
    assert dist["R1"].times_s == [0.1, 0.3]
    assert dist["R1"].n == 2
    assert dist["R2"].times_s == [0.05, 0.2]
    assert dist["R2"].n == 2
    assert dist["R3"].times_s == [0.15]
    assert dist["R3"].n == 1
    assert dist["R4"].times_s == [0.5]
    assert dist["R4"].n == 1


def test_h1_supported():
    results_a = [_run_result(0, "A", [])]
    results_b = [_run_result(0, "B", [_fault(FaultClass.F5_THERAPY_INTERRUPTION, Safety.S0_WITHIN_ENVELOPE)])]
    res = evaluate_h1({"A": results_a, "B": results_b})
    assert res.supported is True
    assert res.classes_in_b_or_c_not_a == ["F5"]
    assert res.classes_in_a == []


def test_h1_not_supported():
    results_a = [_run_result(0, "A", [_fault(FaultClass.F1_MISSED_DETECTION, Safety.S0_WITHIN_ENVELOPE)])]
    results_b = [_run_result(0, "B", [_fault(FaultClass.F1_MISSED_DETECTION, Safety.S0_WITHIN_ENVELOPE)])]
    res = evaluate_h1({"A": results_a, "B": results_b})
    assert res.supported is False
    assert res.classes_in_b_or_c_not_a == []


def test_h2_boundaries_differ():
    boundary_b = {0.1: {"fail_depth": 0.6, "pass_depth": 0.7}}
    boundary_c = {0.1: {"fail_depth": 0.4, "pass_depth": 0.5}}
    res = evaluate_h2(boundary_b, boundary_c)
    assert res.supported is True


def test_h2_boundaries_agree():
    boundary_b = {0.1: {"fail_depth": 0.6, "pass_depth": 0.7}}
    boundary_c = {0.1: {"fail_depth": 0.6, "pass_depth": 0.7}}
    res = evaluate_h2(boundary_b, boundary_c)
    assert res.supported is False


def test_h3_not_assessable_without_r4():
    results = [_run_result(0, "B", [_fault(FaultClass.F5_THERAPY_INTERRUPTION, Safety.S0_WITHIN_ENVELOPE, r1=0.1, r2=0.2)])]
    res = evaluate_h3(results)
    assert res.supported is False
    assert res.n_r4_available == 0
    assert "not assessable" in res.note


def test_h3_supported_when_r4_exceeds():
    results = [_run_result(0, "B", [_fault(FaultClass.F5_THERAPY_INTERRUPTION, Safety.S0_WITHIN_ENVELOPE, r1=0.1, r2=0.2, r4=0.5)])]
    res = evaluate_h3(results)
    assert res.supported is True
    assert res.n_r4_available == 1
    assert res.n_r4_exceeds_r1 == 1
    assert res.n_r4_exceeds_r2 == 1


def test_h3_not_supported_when_r4_does_not_exceed():
    results = [_run_result(0, "B", [_fault(FaultClass.F5_THERAPY_INTERRUPTION, Safety.S0_WITHIN_ENVELOPE, r1=0.5, r2=0.5, r4=0.3)])]
    res = evaluate_h3(results)
    assert res.supported is False
    assert res.n_r4_available == 1
