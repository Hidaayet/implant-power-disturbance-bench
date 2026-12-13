"""Failure taxonomy with the safe-state axis, and CSV output for the dataset."""
import csv
from dataclasses import dataclass, asdict
from enum import Enum


class FaultClass(str, Enum):
    F1_MISSED_DETECTION = "F1"
    F2_FALSE_TRIGGER = "F2"
    F3_TRUNCATED_OR_WRONG_PULSE = "F3"
    F4_UNINTENDED_OUTPUT = "F4"
    F5_THERAPY_INTERRUPTION = "F5"
    F6_RECORDING_GAP = "F6"
    F7_STATE_LOSS = "F7"


class Safety(str, Enum):
    S0_WITHIN_ENVELOPE = "S0"
    S1_VIOLATED = "S1"
    S2_NOT_ASSESSABLE = "S2"


@dataclass
class FaultRecord:
    run_id: int
    condition: str                 # "A" | "B" | "C"
    fault_class: FaultClass
    safety: Safety
    safety_detail: str = ""
    onset_s: float | None = None
    r1_supply_s: float | None = None
    r2_output_s: float | None = None
    r3_waveform_s: float | None = None
    r4_closed_loop_s: float | None = None


def write_csv(path: str, records: list[FaultRecord]) -> None:
    cols = list(asdict(records[0]).keys()) if records else []
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for r in records:
            row = asdict(r)
            row["fault_class"] = r.fault_class.value
            row["safety"] = r.safety.value
            w.writerow(row)
