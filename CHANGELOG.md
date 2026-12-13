# Changelog for benshmark (package renamed from powerhil to benshmark)

## [unreleased]

### Added
- Package renamed from `powerhil` to `benshmark` (T0): directory, imports, `pyproject.toml` name/entry-point/ruff config, README, CHANGELOG, tests, examples.
- `.gitignore` (T0).
- `CHANGELOG.md` (T0).
- GitHub Actions workflow running `pytest` on push and pull requests (T0).
- ruff lint/format configuration in `pyproject.toml` (T0).
- `benshmark-sync` console script (`benshmark.cli`) for loopback sync analysis; exits non-zero when outside budget (T3).
- `docs/protocol.md` and `docs/PREREGISTRATION.md` scaffold (T1) — committed before any real data.
- `benshmark.recovery` module with R1-R3 recovery metrics (R4 awaits D3) plus `supply_recovery_tol_v`,
  `output_resume_threshold_a`, `waveform_tol` fields in `config.Protocol` (T8). CHANGELOG required
  because these are protocol parameters.
- `benshmark.storage` module: append-only JSONL run store with raw `.npy` arrays, metadata (git commit,
  config snapshot, seed, timestamps, instrument calibration IDs), and `run_condition_b_resumable`
  for resuming condition B after interruption (T6).
- `benshmark.profile` module: condition C link-derived supply profile loader and resampler;
  JSON profile format (time_s, voltage_v, optional current_a, metadata); resampling to power
  source limits records max/mean abs error (T7).
- `benshmark.analysis` module: failure map (duration x depth with Wilson CI), S1 fraction per
  class, recovery distributions per level, and H1-H3 pre-registered tests (T10).
- `benshmark.figures` module + `benshmark-figures` CLI: regenerates failure map, S1 fraction,
  recovery distribution figures and CSV summaries from a run store (T11). `matplotlib` added
  as a dependency for figure generation.
- `docs/data-schema.md` and `docs/dataset-card.md` (T11) — dataset card template pending owner
  input on setup, phantom recipe, calibration, uncertainties.
- `docs/report-skeleton.md` (T12) — question, method, timing budget, conditions, taxonomy,
  results, validity threats, limitations; follows rule 1 method-claim phrasing.
- `docs/protocol.md` drafted (T1): conditions A/B/C, sweep grid, stopping rule, taxonomy,
  sync derivation, recovery metrics, pre-registered hypotheses/outcomes, blocking decisions,
  validity threats, safety. D1 frozen (0.001 s); D2/D3/D4 marked as open placeholders.
- `benshmark.capture` module + `capture_spec.yaml`: spec-first CaptureLoader that validates
  sample rate, channel names, units, and scale on load, raising on mismatch (T4). Spec is
  declarative; owner fills in values from one real capture file.
- `benshmark.hardware` module: abstract driver interfaces `PowerSource`, `NeuralEmulator`,
  `Recorder` — all instrument access lives behind these interfaces; analysis code never
  imports a driver (T5).
- `examples/fake_rig.py`: FakePowerSource, FakeNeuralEmulator, FakeRecorder, and FakeRig
  composing them; safe-state default (output disabled) on any exception; software current
  limit enforced (T5).

### Changed
- Package is now named `benshmark` (renamed from `powerhil`).
- `min_claimed_event_s` frozen to 0.001 s (decision D1). Sync budget = 100 us
  (0.1 x 1 ms). Hardware-triggered acquisition provides the common timebase for
  per-channel offset measurement; without a hardware trigger, restrict the claim
  set to events >= 10 ms (sync budget 1 ms) instead. Logged per parameter-change
  rule: 2026-12-12.

## [0.2.0] - 2026-12-12

### Current state (project notes v0.2)
- `config.py`: protocol parameters; `min_claimed_event_s` (decision D1) frozen to 0.001 s (100 us sync budget).
- `sweep.py`: seeded stage-1 grid, bisection with stopping rules, stage-3 factor plan. Done and tested.
- `sync.py`: loopback offset/jitter analysis. Done and tested.
- `metrology.py`: phase extraction, charge per phase, net charge, DC leakage, S0/S1/S2 classification. Done.
- `classify.py`: fault classes F1-F5 with the safety axis. F6 and F7 not implemented.
- `runner.py`: condition B end to end against any `Rig`; Wilson CI summaries. Simulator only.
- `taxonomy.py`, `stats.py`: Done.
- `examples/`: synthetic rig and dry run; validates logic only.
- 17 tests pass.
