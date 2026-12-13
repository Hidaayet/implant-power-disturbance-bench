"""Turn one independent observation into fault records (F1-F5 implemented).

F6 (recording gap) and F7 (state loss) need DUT-specific rules and are NOT implemented.
All decisions use the independently measured load current and the emulator's own event
times, never the DUT's logs.
"""
from dataclasses import dataclass, field

import numpy as np

from .metrology import SafetyEnvelope, classify_safety, extract_phases
from .taxonomy import FaultClass, FaultRecord


@dataclass
class Observation:
    fs: float
    load_current: np.ndarray
    true_event_times: list[float]
    window: tuple[float, float] | None      # disturbance onset/end, common timebase


@dataclass
class ClassifyConfig:
    max_latency_s: float          # response must start within this of a true event
    ref_phase_width_s: float
    ref_amplitude_a: float
    threshold_a: float            # above current-sense noise floor
    pulse_gap_s: float            # phases closer than this belong to one pulse
    width_tol: float = 0.10
    amp_tol: float = 0.10
    env: SafetyEnvelope = field(default_factory=SafetyEnvelope)


def _onsets(phases, gap_s):
    onsets, last_end = [], None
    for ph in phases:
        if last_end is None or ph.start_s - last_end > gap_s:
            onsets.append(ph.start_s)
        last_end = ph.start_s + ph.duration_s
    return onsets


def classify_observation(obs: Observation, cfg: ClassifyConfig, run_id: int,
                         condition: str) -> list[FaultRecord]:
    L = cfg.max_latency_s
    phases = extract_phases(obs.load_current, obs.fs, cfg.threshold_a)
    onsets = _onsets(phases, cfg.pulse_gap_s)
    w = obs.window

    # Safety is judged on the output inside the fault window (disturbance + latency).
    if w is not None:
        i0, i1 = max(0, int(w[0] * obs.fs)), int((w[1] + L) * obs.fs)
    else:
        i0, i1 = 0, len(obs.load_current)
    cur = obs.load_current[i0:i1]
    # DC leakage is judged on inter-pulse samples inside the fault window. The current
    # sense offset is NOT corrected here: characterise it separately with the DUT off.
    quiet = np.abs(cur) <= cfg.threshold_a
    if not quiet.any():
        quiet = None
    safety, detail = classify_safety(cur, obs.fs, cfg.env, cfg.threshold_a, quiet)

    faults: list[FaultRecord] = []

    def add(cls, t):
        faults.append(FaultRecord(run_id, condition, cls, safety, detail, onset_s=t))

    def in_window(e):
        return w is not None and e <= w[1] and e + L >= w[0]

    for e in obs.true_event_times:
        if not any(e <= o <= e + L for o in onsets):
            add(FaultClass.F5_THERAPY_INTERRUPTION if in_window(e)
                else FaultClass.F1_MISSED_DETECTION, e)

    for o in onsets:
        if not any(e <= o <= e + L for e in obs.true_event_times):
            during = w is not None and w[0] <= o <= w[1] + L
            add(FaultClass.F4_UNINTENDED_OUTPUT if during
                else FaultClass.F2_FALSE_TRIGGER, o)

    for ph in phases:
        short = ph.duration_s < (1 - cfg.width_tol) * cfg.ref_phase_width_s
        wrong = abs(abs(ph.peak_a) - cfg.ref_amplitude_a) > cfg.amp_tol * cfg.ref_amplitude_a
        if short or wrong:
            add(FaultClass.F3_TRUNCATED_OR_WRONG_PULSE, ph.start_s)
    return faults
