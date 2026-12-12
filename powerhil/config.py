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
    min_claimed_event_s: float | None = None
    sync_ratio: float = 0.1              # sync uncertainty <= ratio * shortest event

    def required_sync_s(self) -> float:
        if self.min_claimed_event_s is None:
            raise ValueError("Decision D1 is not set: choose min_claimed_event_s first.")
        return self.sync_ratio * self.min_claimed_event_s
