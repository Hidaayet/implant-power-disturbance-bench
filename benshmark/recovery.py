"""Recovery metrics R1-R3 from independent measurements.

R1: time from disturbance end to supply back to nominal (within tolerance).
R2: time from disturbance end to load output resumes (current above threshold).
R3: time from disturbance end to waveform within tolerance of baseline.

Times are reported separately, never averaged. None means not recovered
within the capture. Recovery time is measured from the disturbance end.
R4 waits on decision D3.
"""
from dataclasses import dataclass
import numpy as np


@dataclass(frozen=True)
class RecoveryTimes:
    r1_supply_s: float | None
    r2_output_s: float | None
    r3_waveform_s: float | None


def _index_at_or_after(condition: np.ndarray, start_index: int) -> int | None:
    idx = np.flatnonzero(condition[start_index:])
    return int(start_index + idx[0]) if idx.size else None


def recovery_times(
    supply_v,
    load_current_a,
    fs: float,
    window,
    supply_nominal_v: float,
    supply_tol_v: float,
    output_threshold_a: float,
    baseline_segment_a=None,
    waveform_tol: float = 0.10,
    window_samples: int | None = None,
) -> RecoveryTimes:
    """Compute R1-R3 recovery times from independent traces.

    All times are seconds measured from `window[1]` (disturbance end).
    Returns None for any metric not recovered within the capture.
    """
    supply = np.asarray(supply_v, float)
    current = np.asarray(load_current_a, float)
    onset_s, end_s = window
    end_index = int(end_s * fs)
    if end_index < 0 or end_index > len(supply):
        raise ValueError("disturbance end is outside the capture.")

    # R1: supply within tolerance of nominal
    within = np.abs(supply - supply_nominal_v) <= supply_tol_v
    r1_idx = _index_at_or_after(within, end_index)
    r1_supply_s = (r1_idx - end_index) / fs if r1_idx is not None else None

    # R2: load current above threshold (output resumes)
    above = np.abs(current) > output_threshold_a
    r2_idx = _index_at_or_after(above, end_index)
    r2_output_s = (r2_idx - end_index) / fs if r2_idx is not None else None

    # R3: waveform within tolerance of baseline segment
    r3_waveform_s = _waveform_recovery_s(
        current, fs, end_index, baseline_segment_a, waveform_tol, window_samples
    )

    return RecoveryTimes(r1_supply_s, r2_output_s, r3_waveform_s)


def _waveform_recovery_s(current, fs, end_index, baseline_segment_a, waveform_tol,
                         window_samples):
    if baseline_segment_a is None:
        return None
    baseline = np.asarray(baseline_segment_a, float)
    if baseline.size == 0:
        return None
    if window_samples is None:
        window_samples = baseline.size
    window_samples = min(window_samples, baseline.size)
    base_scale = float(np.sqrt(np.mean(baseline ** 2))) or 1.0
    limit = waveform_tol * base_scale
    max_start = len(current) - window_samples
    start = max(end_index, 0)
    while start <= max_start:
        seg = current[start:start + window_samples]
        rmse = float(np.sqrt(np.mean((seg - baseline[:window_samples]) ** 2)))
        if rmse <= limit:
            return (start - end_index) / fs
        start += 1
    return None
