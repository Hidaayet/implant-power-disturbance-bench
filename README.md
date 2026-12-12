# powerhil

DUT-agnostic core for **Protocol v0.1: Power-Disturbance Fault Characterisation for
Closed-Loop Neural Devices**. Status: software scaffold with a synthetic dry-run. No hardware drivers, no real results.

## Modules
| Module | Purpose |
|---|---|
| `config.py` | Protocol parameters. D1 (shortest claimed event) is unset on purpose and raises until chosen. |
| `sweep.py` | Seeded, randomised stage-1 anchor grid; bisection to the failure boundary with the stopping rules; stage-3 boundary factor plan. |
| `sync.py` | Loopback analysis: per-channel offset, jitter and a pass/fail against the timing budget. |
| `metrology.py` | Phase extraction, charge per phase, net charge, DC leakage, and S0/S1/S2 classification against a safety envelope. |
| `taxonomy.py` | Fault classes F1-F7, safety axis, record type, CSV writer. |
| `stats.py` | Wilson confidence intervals for failure rates. |
| `classify.py` | One independent observation -> fault records F1-F5 with the safety axis. F6 and F7 need DUT-specific rules and are not implemented. |
| `runner.py` | Runs condition B end to end against any `Rig` and summarises failure rates with Wilson CIs. |

## Dry run (synthetic)
    python examples/dry_run.py
`examples/simulated_rig.py` is an invented device. Its output validates the pipeline logic only.
To use real hardware, implement `Rig.execute(run, condition) -> Observation`.

## Run the tests
    pip install numpy pytest
    pytest

## Blocking decisions (code refuses to guess these)
- **D1** `Protocol.min_claimed_event_s` sets the sync budget (`required_sync_s()`).
- **D2** `SafetyEnvelope` values: without them every classification is S2 (not assessable).
- **D3** R4 recovery metric is not implemented yet because its definition is not frozen.

## Known limits
- DC leakage is measured from inter-pulse samples inside the fault window; current-sense offset is not corrected (characterise it with the DUT off).
- Stage-2 runs are sequential and not randomised, because each depth depends on earlier outcomes.
- Bisection assumes monotonicity (lower depth fails at least as often). If data contradict it, the search stops with `non_monotonic`.
- A cell is failing at a rate >= 0.5. Report raw rates with Wilson intervals regardless.
- When no passing depth has been measured, the upper bound uses nominal supply (1.0) and flags `pass_depth_assumed_nominal`. Condition A must confirm that.
- Anchor depths and durations are provisional until their source is verified.
- Metrology integrates only samples above the threshold, so choose the threshold relative to your current-sense noise floor.
