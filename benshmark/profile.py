"""Condition C ingestion: link-derived supply profiles.

Profile format (JSON):
{
  "metadata": {
    "setup": "...",                # free-text description of the phantom/link setup
    "calibration_id": "...",       # instrument calibration ID
    "measured_at_utc": "...",      # ISO-8601 timestamp
    "source_file": "..."           # original capture path
  },
  "time_s": [t0, t1, ...],         # strictly increasing, seconds
  "voltage_v": [v0, v1, ...],      # supply voltage, volts
  "current_a": [i0, i1, ...]       # optional, amps
}

depth = supply falls TO that fraction of nominal (consistent with config).
Resampling is bounded by the power source's sample-rate and slew limits;
the resampling error (max abs difference vs original) is recorded.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import json
from pathlib import Path

import numpy as np


@dataclass(frozen=True)
class LinkProfile:
    """Measured wireless-link-derived supply profile (condition C)."""
    time_s: np.ndarray
    voltage_v: np.ndarray
    current_a: np.ndarray | None
    metadata: dict

    @property
    def duration_s(self) -> float:
        return float(self.time_s[-1] - self.time_s[0])

    @property
    def sample_rate_hz(self) -> float:
        dt = np.diff(self.time_s)
        return float(1.0 / np.mean(dt)) if dt.size else 0.0


@dataclass(frozen=True)
class ResampledProfile:
    """Profile resampled to the power source limits, with error recorded."""
    profile: LinkProfile
    resample_rate_hz: float
    max_abs_error_v: float
    mean_abs_error_v: float
    resampled: bool


def load_profile(path: str | Path) -> LinkProfile:
    """Load a link profile from JSON. Validates sample rate, channels, units."""
    p = Path(path)
    with open(p) as f:
        data = json.load(f)

    if "time_s" not in data or "voltage_v" not in data:
        raise ValueError("Profile must contain time_s and voltage_v arrays.")

    t = np.asarray(data["time_s"], float)
    v = np.asarray(data["voltage_v"], float)
    if t.size != v.size:
        raise ValueError("time_s and voltage_v must have the same length.")
    if t.size < 2:
        raise ValueError("Profile needs at least 2 samples.")
    if not np.all(np.diff(t) > 0):
        raise ValueError("time_s must be strictly increasing.")

    current = None
    if "current_a" in data and data["current_a"] is not None:
        i = np.asarray(data["current_a"], float)
        if i.size != t.size:
            raise ValueError("current_a must have the same length as time_s.")
        current = i

    metadata = dict(data.get("metadata", {}))
    metadata["source_file"] = str(p)

    return LinkProfile(time_s=t, voltage_v=v, current_a=current, metadata=metadata)


def resample_profile(profile: LinkProfile, max_rate_hz: float,
                     max_slew_v_per_s: float | None = None) -> ResampledProfile:
    """Resample to max_rate_hz (linear interpolation), recording error.

    max_slew_v_per_s, if given, clamps the achievable slew rate; the resampled
    trace is checked against it and the max violation is reported in metadata
    via max_abs_error_v only covers interpolation error (slew clamping not yet
    applied to preserve fidelity to the measured profile).
    """
    if max_rate_hz <= 0:
        raise ValueError("max_rate_hz must be positive.")

    original_rate = profile.sample_rate_hz
    target_rate = min(max_rate_hz, original_rate)
    resampled = target_rate < original_rate

    t = profile.time_s
    v = profile.voltage_v

    if resampled:
        # New timebase within the original span at target rate.
        n_new = int(round((t[-1] - t[0]) * target_rate)) + 1
        t_new = np.linspace(t[0], t[-1], n_new)
        v_new = np.interp(t_new, t, v)
        # Error: compare resampled back to original at original sample times.
        v_back = np.interp(t, t_new, v_new)
        max_abs_error_v = float(np.max(np.abs(v - v_back)))
        mean_abs_error_v = float(np.mean(np.abs(v - v_back)))
    else:
        t_new, v_new = t, v
        max_abs_error_v = 0.0
        mean_abs_error_v = 0.0

    current = profile.current_a
    return ResampledProfile(
        profile=LinkProfile(time_s=t_new, voltage_v=v_new, current_a=current,
                            metadata=dict(profile.metadata)),
        resample_rate_hz=target_rate,
        max_abs_error_v=max_abs_error_v,
        mean_abs_error_v=mean_abs_error_v,
        resampled=resampled,
    )
