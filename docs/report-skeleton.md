# Report skeleton

**Status:** skeleton. Results sections are placeholders pending real data collection.
Nothing here implies clinical, regulatory, or safety certification. Bench only.

The claim is a **method claim**: a benchtop method for power-disturbance fault
characterisation of closed-loop neural devices. Novelty is unasserted; the prior-art
comparison (NeuroTest, Shepherd Nova, published battery-free implant studies) is not
finished (decision D5 open). No "first", "novel", or "no one has" wording is used.

## 1. Question

Under conditions B (scripted supply droops/dropouts) and C (measured wireless-link-derived
supply profiles from a tissue phantom), do fault classes occur that are not observed under
condition A (stable supply, fixed neural replay)? How do the failure boundaries compare
across conditions? How do recovery times compare across levels R1-R4?

## 2. Method

The device under test (DUT) senses, decides and stimulates into a defined test load while
the neural input is held identical and only the power condition changes. Everything is
measured independently of the DUT: load current, supply, and the emulator's scripted event
times. The DUT's own logs are never ground truth.

Conditions:
- A: stable supply, fixed neural replay (baseline)
- B: scripted supply droops and dropouts, swept with a stopping rule
- C: measured wireless-link-derived supply profiles (from a tissue phantom)

depth = supply falls TO that fraction of nominal. A cell is failing at failure rate >= 0.5.
Bisection assumes monotonicity and stops with `non_monotonic` if contradicted. If no
passing depth was measured, the upper bound assumes nominal and flags it.

Faults F1-F5 are classified from independent metrology; F6 (recording gap) and F7 (state
loss) need DUT-specific rules (decision pending). Safety axis S0/S1/S2 is judged against a
safety envelope (decision D2; values come from the DUT datasheet and applicable standard,
never invented).

## 3. Timing budget derivation

The sync budget = 0.1 x shortest claimed event (decision D1). Cross-channel sync is needed
to relate disturbance onset to effect; pulse width and truncation are measured within one
acquisition channel on its own clock and need no cross-channel sync. Loopback analysis
reports per-channel offset, jitter and pass/fail against the budget; exits non-zero if any
channel is outside budget.

Shortest claimed event: pending owner confirmation (D1, recommended 1 ms -> 100 us sync).

## 4. Conditions

Condition A: baseline. Confirms no faults and that nominal supply passes (anchors the
assumed-nominal upper bound for bisection).

Condition B: stage-1 randomised anchor grid across depths and durations, then per-duration
bisection to the failure boundary with stopping rules. Stage-3 boundary factor plan varies
edge rate and recurrence one factor at a time at the boundary only.

Condition C: link profile ingestion (time, voltage, optional current, metadata), resampled
to the power source limits with resampling error recorded.

## 5. Taxonomy

Fault classes F1-F7 with safety axis S0/S1/S2. F6 and F7 are not implemented pending
DUT-specific rules.

## 6. Results

Pending real data. All failure rates carry Wilson 95% confidence intervals. Synthetic dry-run
outputs are labelled SYNTHETIC and validate logic only.

- Fault rate per class and condition (with Wilson 95% CI)
- Fraction of faults with S1 per class and condition (with Wilson 95% CI)
- Recovery times R1-R4, reported separately, never averaged
- H1-H3 test outcomes (exactly as pre-registered in docs/PREREGISTRATION.md)

## 7. Validity threats

- Phantom realism versus tissue; condition C may represent one setup
- Residual sync error
- One DUT does not generalise
- Neural emulation realism
- Experimenter-designed profiles may bias toward failures
- Current-sense offset is not corrected inside classify.py; characterised separately with
  the DUT off

## 8. Limitations

- Bench only; no clinical, regulatory, or safety certification implied
- R4 metric not implemented (awaits decision D3)
- F6/F7 not implemented (awaits DUT-specific rules)
- D1, D2, D4 decisions pending owner confirmation
- Prior-art comparison not finished; novelty unasserted
