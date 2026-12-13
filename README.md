# benshmark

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
| `recovery.py` | Recovery metrics R1-R3 (supply back to nominal, output resumes, waveform within baseline tolerance) from independent traces. R4 awaits decision D3. |
| `runner.py` | Runs condition B end to end against any `Rig` and summarises failure rates with Wilson CIs. |
| `storage.py` | Append-only JSONL run store with raw `.npy` arrays, metadata (git commit, config snapshot, seed, timestamps, calibration IDs), and resumable `run_condition_b`. |
| `capture.py` | Spec-first CaptureLoader (reads capture_spec.yaml; validates sample rate, channels, units, scale; raises on mismatch). |
| `hardware.py` | Abstract driver interfaces `PowerSource`, `NeuralEmulator`, `Recorder` — all instrument access behind these; analysis never imports a driver. |
| `profile.py` | Condition C link-derived supply profile loader and resampler (JSON format; records resampling error). |
| `analysis.py` | Failure map (duration x depth with Wilson CI), S1 fraction per class, recovery distributions per level, H1-H3 pre-registered tests. |
| `figures.py` | Regenerates figures + CSV summaries from a run store; `benshmark-figures` CLI (T11). |

## Dry run (synthetic)
    python examples/dry_run.py
`examples/simulated_rig.py` is an invented device. Its output validates the pipeline logic only.
`examples/fake_rig.py` provides fake hardware drivers (PowerSource, NeuralEmulator, Recorder)
and a FakeRig composing them — safe-state default output disabled, software current limit.
To use real hardware, implement `Rig.execute(run, condition) -> Observation` against the
vendor driver APIs.

## Sync CLI
    benshmark-sync --capture capture.json --reference ref --budget-s 100e-6
Reads a loopback capture (JSON: channel name -> list of edge timestamps in seconds), prints
the `analyze_loopback` report, and exits non-zero if any channel is outside the timing budget.
The budget normally comes from `config.Protocol.required_sync_s()` (decision D1); pass
`--budget-s` explicitly while D1 is unset.

## Run the tests
    pip install numpy pytest matplotlib
    pytest

## Docs
- `docs/protocol.md` — Protocol v0.1 (drafted; D1 frozen, D2/D3/D4 open placeholders)
- `docs/PREREGISTRATION.md` — H1-H3, primary outcomes, analysis plan (committed before any real data)
- `docs/data-schema.md` — run store schema (JSONL + raw .npy arrays)
- `docs/dataset-card.md` — dataset card template (setup, phantom recipe, calibration, uncertainties)
- `docs/report-skeleton.md` — report skeleton (question, method, timing budget, conditions, taxonomy, results, validity threats, limitations)

## Blocking decisions (code refuses to guess these)
- **D1** `Protocol.min_claimed_event_s` frozen to 0.001 s (1 ms); sync budget = 100 us.
- **D2** `SafetyEnvelope` values: without them every classification is S2 (not assessable).
- **D3** R4 recovery metric is not implemented yet because its definition is not frozen.
- **D4** DUT identity (must not be designed by the experimenter) — open.

## Known limits
- DC leakage is measured from inter-pulse samples inside the fault window; current-sense offset is not corrected (characterise it with the DUT off).
- Stage-2 runs are sequential and not randomised, because each depth depends on earlier outcomes.
- Bisection assumes monotonicity (lower depth fails at least as often). If data contradict it, the search stops with `non_monotonic`.
- A cell is failing at a rate >= 0.5. Report raw rates with Wilson intervals regardless.
- When no passing depth has been measured, the upper bound uses nominal supply (1.0) and flags `pass_depth_assumed_nominal`. Condition A must confirm that.
- Anchor depths and durations are provisional until their source is verified.
- Metrology integrates only samples above the threshold, so choose the threshold relative to your current-sense noise floor.
