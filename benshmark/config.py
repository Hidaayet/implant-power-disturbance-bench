"""Protocol parameters. Items marked DECISION must be frozen before data collection."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Protocol:
    # Condition B anchor grid. depth = supply falls TO this fraction of nominal.
    # PROVISIONAL: anchors came from an unverified external source (see protocol doc).
    anchor_depths: tuple = (0.70, 0.50, 0.0)
    durations_s: tuple = (0.010, 0.100, 1.0)
    stage1_reps: int = 5
    boundary_reps: int = 10
    bracket_width: float = 0.05          # stop bisection at 5 percentage points
    max_runs_per_duration: int = 40
    seed: int = 20261212                 # fixes run order; commit it with the plan
    # DECISION D1: shortest event the study claims to resolve, in seconds.
    # Chosen 0.001 s (1 ms). Derivation: sync budget = 0.1 x shortest claimed event
    # = 100 us. Cross-channel sync is needed to relate disturbance onset to effect.
    # With hardware-triggered acquisition, the trigger edge provides a common timebase
    # so per-channel offsets can be measured against it; without a hardware trigger,
    # restrict the claim set to events >= 10 ms (sync budget 1 ms) instead.
    min_claimed_event_s: float = 0.001
    sync_ratio: float = 0.1              # sync uncertainty <= ratio * shortest event
    # Recovery tolerances (T8). R4 waits on decision D3.
    supply_recovery_tol_v: float = 0.05      # supply within +-5% of nominal for R1
    output_resume_threshold_a: float = 1e-4  # load current above this = output resumed (R2)
    waveform_tol: float = 0.10               # waveform RMSE vs baseline within this (R3)

    def required_sync_s(self) -> float:
        if self.min_claimed_event_s is None:
            raise ValueError("Decision D1 is not set: choose min_claimed_event_s first.")
        return self.sync_ratio * self.min_claimed_event_s
