import numpy as np
import pytest

from benshmark.config import Protocol
from benshmark.recovery import RecoveryTimes, recovery_times


FS = 100_000.0
NOMINAL = 3.7
TOL_V = 0.05
THRESH_A = 1e-4
WTOL = 0.10


def _flat(v, n):
    return np.full(n, v)


def test_r1_supply_returns_to_nominal():
    # Supply at nominal, droops during disturbance, returns at t=0.25 after end.
    end_index = int(0.5 * FS)
    supply = _flat(NOMINAL, int(1.0 * FS))
    supply[end_index:end_index + int(0.25 * FS)] = NOMINAL * 0.5
    supply[end_index + int(0.25 * FS):] = NOMINAL
    current = _flat(0.0, int(1.0 * FS))
    rt = recovery_times(supply, current, FS, (0.25, 0.5), NOMINAL, TOL_V, THRESH_A)
    assert rt.r1_supply_s == pytest.approx(0.25)


def test_r2_output_resumes():
    end_index = int(0.5 * FS)
    supply = _flat(NOMINAL, int(1.0 * FS))
    current = _flat(0.0, int(1.0 * FS))
    current[end_index + int(0.10 * FS):] = 1e-3
    rt = recovery_times(supply, current, FS, (0.25, 0.5), NOMINAL, TOL_V, THRESH_A)
    assert rt.r2_output_s == pytest.approx(0.10)


def test_r3_waveform_matches_baseline():
    end_index = int(0.5 * FS)
    supply = _flat(NOMINAL, int(1.0 * FS))
    current = _flat(1e-3, int(1.0 * FS))          # baseline: constant non-zero output
    baseline = _flat(1e-3, int(0.01 * FS))
    # distorted current (flat zero) for 0.15 s after end, then returns to baseline
    current[end_index:end_index + int(0.15 * FS)] = 0.0
    current[end_index + int(0.15 * FS):] = 1e-3
    rt = recovery_times(
        supply, current, FS, (0.25, 0.5), NOMINAL, TOL_V, THRESH_A,
        baseline_segment_a=baseline, waveform_tol=WTOL, window_samples=1,
    )
    assert rt.r3_waveform_s == pytest.approx(0.15)


def test_all_none_when_not_recovered():
    end_index = int(0.5 * FS)
    supply = _flat(NOMINAL * 0.5, int(1.0 * FS))   # never returns
    current = _flat(0.0, int(1.0 * FS))              # never resumes
    rt = recovery_times(supply, current, FS, (0.25, 0.5), NOMINAL, TOL_V, THRESH_A)
    assert rt.r1_supply_s is None
    assert rt.r2_output_s is None
    assert rt.r3_waveform_s is None


def test_r3_none_without_baseline():
    end_index = int(0.5 * FS)
    supply = _flat(NOMINAL, int(1.0 * FS))
    current = _flat(0.0, int(1.0 * FS))
    rt = recovery_times(supply, current, FS, (0.25, 0.5), NOMINAL, TOL_V, THRESH_A)
    assert rt.r3_waveform_s is None


def test_disturbance_end_outside_capture_raises():
    supply = _flat(NOMINAL, int(0.5 * FS))
    current = _flat(0.0, int(0.5 * FS))
    with pytest.raises(ValueError):
        recovery_times(supply, current, FS, (0.25, 1.0), NOMINAL, TOL_V, THRESH_A)


def test_recovery_times_from_config_defaults():
    p = Protocol()
    end_index = int(0.5 * FS)
    supply = _flat(NOMINAL, int(1.0 * FS))
    supply[end_index:end_index + int(0.07 * FS)] = NOMINAL * 0.5
    supply[end_index + int(0.07 * FS):] = NOMINAL
    current = _flat(0.0, int(1.0 * FS))
    current[end_index + int(0.03 * FS):] = 1e-3
    rt = recovery_times(
        supply, current, FS, (0.25, 0.5), NOMINAL,
        p.supply_recovery_tol_v, p.output_resume_threshold_a,
        waveform_tol=p.waveform_tol,
    )
    assert rt.r1_supply_s == pytest.approx(0.07)
    assert rt.r2_output_s == pytest.approx(0.03)


def test_recovery_times_dataclass_fields():
    rt = RecoveryTimes(0.1, 0.2, None)
    assert rt.r1_supply_s == 0.1
    assert rt.r2_output_s == 0.2
    assert rt.r3_waveform_s is None
