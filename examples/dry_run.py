"""Run the full pipeline against the synthetic rig and print the failure map."""
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent.parent))

from simulated_rig import SimulatedRig, make_cfg  # noqa: E402

from benshmark.config import Protocol  # noqa: E402
from benshmark.runner import run_condition_b, summarise  # noqa: E402
from benshmark.taxonomy import write_csv  # noqa: E402

p = Protocol()
results, outcomes = run_condition_b(SimulatedRig(), p, make_cfg())
print(f"{len(results)} runs (SYNTHETIC DATA)\n")
for d, o in outcomes.items():
    print(f"duration {d*1000:>6.0f} ms -> {o}")
rows = summarise(results)
with open("dry_run_summary.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=rows[0].keys())
    w.writeheader()
    w.writerows(rows)
write_csv("dry_run_faults.csv", [fr for r in results for fr in r.faults])
print("\nwrote dry_run_summary.csv and dry_run_faults.csv")
