# Pre-registration: Protocol v0.1 hypotheses and primary outcomes

This document commits H1-H3, the primary outcomes, definitions, and the analysis plan
*before any real data exists*. Any later change to a hypothesis, outcome, or definition
invalidates pre-registration; such analysis is labelled exploratory. Raw captures are
append-only and never edited.

## Hypotheses

**H1:** Under condition B or C, at least one fault class occurs that is not observed under
condition A.

**H2:** The failure boundary found with scripted droops (condition B) differs from the
boundary found with measured link-derived supply profiles (condition C).

**H3:** R4 recovery time exceeds R1 and R2 recovery time in at least some runs.

## Primary outcomes

- Fault rate per fault class (F1-F7) and per condition (A, B, C), each reported with a
  Wilson 95% confidence interval.
- Fraction of faults with safety axis S1 (violated), per class and condition, with Wilson
  95% intervals.
- Recovery time at each independently measurable level, reported separately, never averaged:
  - R1: supply back to nominal
  - R2: output resumes
  - R3: waveform within tolerance
  - R4: closed-loop performance back to baseline (definition pending decision D3)

A cell is **failing** at a failure rate >= 0.5. Raw rates are always reported with Wilson
intervals regardless of the failing threshold.

## Definitions (kept consistent everywhere)

- **depth**: the supply falls TO this fraction of nominal (e.g. depth 0.5 means 50% of nominal).
- **Bisection monotonicity**: lower depth fails at least as often as higher depth. If data
  contradict this, the search stops with `non_monotonic` and never guesses.
- **Pass depth**: if no passing depth was measured, the upper bound assumes nominal supply
  (1.0) and flags `pass_depth_assumed_nominal`. Condition A must confirm nominal passes.
- **Sync budget**: `required_sync_s() = 0.1 x min_claimed_event_s` (decision D1). Cross-channel
  sync is needed to relate disturbance onset to effect; pulse width and truncation are measured
  within one acquisition channel on its own clock and need no cross-channel sync.

## Analysis plan

1. **Condition A (baseline)**: stable supply, fixed neural replay. Confirm no faults and that
   nominal supply passes (anchors the assumed-nominal upper bound).
2. **Condition B (scripted droops)**: stage-1 randomised anchor grid across depths and durations,
   then per-duration bisection to the failure boundary with the stopping rules
   (`bracketed`, `non_monotonic`, `run_cap`, `no_failure_bounded`). Stage-3 boundary factor plan
   varies edge rate and recurrence one factor at a time at the boundary only.
3. **Condition C (measured link profiles)**: ingest time-voltage (optional current) profiles with
   measurement-setup metadata; resample to the power source limits and record the resampling error.
4. **Independent metrology**: classify each observation from independently measured load current,
   supply measurements, and the emulator's scripted event times — never the DUT's own logs.
   Faults F1-F5 via `classify.py`; F6 (recording gap) and F7 (state loss) need DUT-specific rules
   (decision pending).
5. **Safety axis**: S0 within envelope, S1 violated, S2 not assessable; envelope values come from
   the DUT datasheet and the applicable standard (decision D2; never invented).
6. **H1-H3 tests**: compare fault rates and boundaries across conditions exactly as pre-registered.
   Every additional analysis is labelled exploratory.

## Safety

Bench only, defined test load, current limits, no human or animal contact. Nothing here implies
clinical, regulatory, or safety certification. A software current limit and safe-state default
(output disabled) are enforced on any exception.

## Validity threats (kept visible)

Phantom realism versus tissue; condition C may represent one setup; residual sync error; one DUT
does not generalise; neural emulation realism; experimenter-designed profiles may bias toward
failures; current-sense offset is not corrected inside classify.py and must be characterised
separately with the DUT off.
