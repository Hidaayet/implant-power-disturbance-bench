"""Independent metrology on the measured load current, and safety-envelope classification."""
from dataclasses import dataclass

import numpy as np

from .taxonomy import Safety


@dataclass(frozen=True)
class Phase:
    start_s: float
    duration_s: float
    peak_a: float       # signed peak
    charge_c: float     # signed charge of samples in this phase


@dataclass(frozen=True)
class SafetyEnvelope:
    """DECISION D2: values come from the DUT datasheet and the applicable standard."""
    max_amplitude_a: float | None = None
    max_phase_charge_c: float | None = None
    max_net_charge_c: float | None = None
    max_dc_a: float | None = None

    def defined(self) -> bool:
        return None not in (self.max_amplitude_a, self.max_phase_charge_c,
                            self.max_net_charge_c, self.max_dc_a)


def extract_phases(current, fs: float, threshold_a: float) -> list[Phase]:
    """Contiguous same-sign runs above threshold. Vectorised, so long captures are fast."""
    x = np.asarray(current, float)
    s = np.where(np.abs(x) > threshold_a, np.sign(x), 0).astype(int)
    bounds = np.concatenate(([0], np.flatnonzero(np.diff(s)) + 1, [len(x)]))
    phases = []
    for a, b in zip(bounds[:-1], bounds[1:]):
        if s[a] == 0:
            continue
        seg = x[a:b]
        phases.append(Phase(a / fs, (b - a) / fs,
                            float(seg[np.argmax(np.abs(seg))]), float(seg.sum() / fs)))
    return phases


def net_charge(current, fs: float) -> float:
    return float(np.asarray(current, float).sum() / fs)


def dc_leakage(current, quiet_mask) -> float:
    x, m = np.asarray(current, float), np.asarray(quiet_mask, bool)
    if not m.any():
        raise ValueError("quiet_mask selects no samples.")
    return float(x[m].mean())


def classify_safety(current, fs: float, env: SafetyEnvelope, threshold_a: float,
                    quiet_mask=None) -> tuple[Safety, str]:
    if current is None:
        return Safety.S2_NOT_ASSESSABLE, "no independent current measurement"
    if not env.defined():
        return Safety.S2_NOT_ASSESSABLE, "safety envelope not defined (D2)"
    viol = []
    phases = extract_phases(current, fs, threshold_a)
    if any(abs(p.peak_a) > env.max_amplitude_a for p in phases):
        viol.append("amplitude")
    if any(abs(p.charge_c) > env.max_phase_charge_c for p in phases):
        viol.append("phase_charge")
    if abs(net_charge(current, fs)) > env.max_net_charge_c:
        viol.append("net_charge")
    if quiet_mask is not None and abs(dc_leakage(current, quiet_mask)) > env.max_dc_a:
        viol.append("dc_leakage")
    if viol:
        return Safety.S1_VIOLATED, ",".join(viol)
    if quiet_mask is None:
        return Safety.S2_NOT_ASSESSABLE, "dc leakage not assessable (no quiet window)"
    return Safety.S0_WITHIN_ENVELOPE, ""
