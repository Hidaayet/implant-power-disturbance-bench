import json
import math
from pathlib import Path

import numpy as np
import pytest

from benshmark.profile import LinkProfile, ResampledProfile, load_profile, resample_profile


def _write_profile(tmp_path, data):
    p = Path(tmp_path) / "profile.json"
    p.write_text(json.dumps(data))
    return str(p)


def test_load_profile_valid(tmp_path):
    data = {
        "metadata": {"setup": "tank phantom", "calibration_id": "CAL-1"},
        "time_s": [0.0, 0.001, 0.002],
        "voltage_v": [3.7, 3.7, 1.85],
        "current_a": [0.0, 0.0, 0.5],
    }
    path = _write_profile(tmp_path, data)
    prof = load_profile(path)
    assert np.array_equal(prof.time_s, np.array([0.0, 0.001, 0.002]))
    assert np.array_equal(prof.voltage_v, np.array([3.7, 3.7, 1.85]))
    assert np.array_equal(prof.current_a, np.array([0.0, 0.0, 0.5]))
    assert prof.metadata["setup"] == "tank phantom"
    assert prof.metadata["source_file"] == path
    assert prof.duration_s == pytest.approx(0.002)
    assert prof.sample_rate_hz == pytest.approx(1000.0)


def test_load_profile_no_current(tmp_path):
    data = {"time_s": [0.0, 0.01], "voltage_v": [3.7, 3.7]}
    path = _write_profile(tmp_path, data)
    prof = load_profile(path)
    assert prof.current_a is None


def test_load_profile_missing_fields_raises(tmp_path):
    with pytest.raises(ValueError):
        load_profile(_write_profile(tmp_path, {"time_s": [0.0, 0.01]}))


def test_load_profile_length_mismatch_raises(tmp_path):
    data = {"time_s": [0.0, 0.01, 0.02], "voltage_v": [3.7, 3.7]}
    with pytest.raises(ValueError):
        load_profile(_write_profile(tmp_path, data))


def test_load_profile_non_monotonic_time_raises(tmp_path):
    data = {"time_s": [0.0, 0.02, 0.01], "voltage_v": [3.7, 3.7, 3.7]}
    with pytest.raises(ValueError):
        load_profile(_write_profile(tmp_path, data))


def test_resample_no_change_when_below_limit():
    t = np.linspace(0, 0.1, 1000)
    v = 3.7 * np.ones_like(t)
    prof = LinkProfile(time_s=t, voltage_v=v, current_a=None, metadata={})
    out = resample_profile(prof, max_rate_hz=20000.0)
    assert not out.resampled
    # original rate = 1 / mean(dt) = 9990 Hz (linspace endpoints inclusive)
    assert out.resample_rate_hz == pytest.approx(9990.0, abs=1.0)
    assert out.max_abs_error_v == 0.0


def test_resample_downsample_records_error():
    # A known sine wave downsampled: interpolation error is bounded and > 0.
    t = np.linspace(0, 0.01, 10000)          # 1 MHz
    v = 3.7 + 1.0 * np.sin(2 * np.pi * 10000 * t)  # 10 kHz ripple
    prof = LinkProfile(time_s=t, voltage_v=v, current_a=None, metadata={})
    out = resample_profile(prof, max_rate_hz=100000.0)  # 100 kHz -> 10x down
    assert out.resampled
    assert out.resample_rate_hz == pytest.approx(100000.0)
    assert out.max_abs_error_v > 0.0
    assert out.max_abs_error_v < 2.0  # bounded by amplitude
    assert out.profile.time_s.size == pytest.approx(1001, abs=2)


def test_resample_invalid_rate_raises():
    t = np.linspace(0, 0.1, 100)
    prof = LinkProfile(time_s=t, voltage_v=np.ones_like(t), current_a=None,
                       metadata={})
    with pytest.raises(ValueError):
        resample_profile(prof, max_rate_hz=0.0)


def test_resampled_profile_dataclass_fields():
    t = np.linspace(0, 0.1, 100)
    prof = LinkProfile(time_s=t, voltage_v=np.ones_like(t), current_a=None,
                       metadata={})
    out = ResampledProfile(
        profile=prof, resample_rate_hz=1000.0, max_abs_error_v=1e-3,
        mean_abs_error_v=5e-4, resampled=True,
    )
    assert out.resample_rate_hz == 1000.0
    assert out.max_abs_error_v == 1e-3
    assert out.resampled
