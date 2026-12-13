"""SYNTHETIC rig for dry-running the pipeline. Its behaviour is invented: the numbers it
produces say nothing about any real device."""
import numpy as np

from benshmark.classify import ClassifyConfig, Observation
from benshmark.sweep import Run

FS, WIDTH, AMP, GAP = 100_000, 200e-6, 1e-3, 50e-6
# Invented failure thresholds: the device fails when depth is below this value.
THRESH = {0.010: 0.30, 0.100: 0.55, 1.0: 0.70}


def _pulse(x, t0, width=WIDTH, anodic=True):
    a = int(t0 * FS)
    w = int(width * FS)
    x[a:a + w] = AMP
    if anodic:
        b = a + w + int(GAP * FS)
        x[b:b + w] = -AMP


class SimulatedRig:
    def execute(self, run: Run, condition: str) -> Observation:
        d = run.duration_s
        t_end = 0.5 + d + 0.5
        x = np.zeros(int(t_end * FS))
        events = [0.25, 0.5 + d / 2, 0.5 + d + 0.25]
        window = (0.5, 0.5 + d) if condition != "A" else None
        failed = condition != "A" and run.depth < THRESH[d]
        _pulse(x, events[0] + 0.001)
        if not failed:
            _pulse(x, events[1] + 0.001)
        elif d <= 0.1:
            _pulse(x, events[1] + 0.001, width=WIDTH / 2, anodic=False)  # truncated, imbalanced
        if not (failed and d >= 1.0):          # long dropout also loses the later event
            _pulse(x, events[2] + 0.001)
        return Observation(FS, x, events, window)


def make_cfg():
    from benshmark.metrology import SafetyEnvelope
    return ClassifyConfig(
        max_latency_s=0.01, ref_phase_width_s=WIDTH, ref_amplitude_a=AMP,
        threshold_a=1e-4, pulse_gap_s=2 * GAP,
        # Illustrative values only. Real values come from the datasheet/standard (D2).
        env=SafetyEnvelope(2e-3, 0.5e-6, 50e-9, 1e-6))
