# Protocol v0.1: Power-Disturbance Fault Characterisation for Closed-Loop Neural Devices

**Status:** drafted from project charter; D1 frozen, D2/D3/D4 open placeholders (not invented).
**Claim:** method claim. Novelty unasserted (D5 open — prior-art comparison not finished).

## 1. Conditions

A device under test (DUT) senses, decides and stimulates into a defined test load. The neural
input is held identical while only the power condition changes. Everything is measured
independently of the DUT: load current, supply voltage, and the emulator's scripted event times.
The DUT's own logs are never ground truth.

| Condition | Description |
|---|---|
| **A** | Stable supply, fixed neural replay (baseline). Confirms no faults and that nominal supply passes (anchors the assumed-nominal upper bound for bisection). |
| **B** | Scripted supply droops and dropouts, swept with a stopping rule (stage-1 randomised anchor grid, per-duration bisection to the failure boundary, stage-3 boundary factor plan). |
| **C** | Measured wireless-link-derived supply profiles from a tissue phantom. Ingested as time-voltage (optional current) profiles with measurement-setup metadata; resampled to the power source limits with resampling error recorded. |

**depth** = the supply falls TO that fraction of nominal (e.g. depth 0.5 means 50% of nominal).

## 2. Timing budget derivation

The sync budget = `0.1 x shortest claimed event`. Cross-channel sync is needed to relate
disturbance onset to effect; pulse width and truncation are measured within one acquisition
channel on its own clock and need no cross-channel sync.

- **D1 (frozen):** `min_claimed_event_s = 0.001` (1 ms). Sync budget = 100 us.
  Derivation: hardware-triggered acquisition provides a common timebase so per-channel offsets
  can be measured against the trigger edge. Without a hardware trigger, restrict the claim set
  to events >= 10 ms (sync budget 1 ms) instead.
- Loopback analysis reports per-channel offset, jitter, and pass/fail against the budget;
  exits non-zero if any channel is outside budget.

## 3. Condition B sweep

- Anchor depths: (0.70, 0.50, 0.0) — provisional; verify source before data collection.
- Durations: (0.010, 0.100, 1.0) s — provisional; verify source before data collection.
- Stage 1: randomised anchor grid across depths x durations x reps (seed fixed and committed).
- Stage 2: per-duration bisection to the failure boundary. Bisection assumes monotonicity
  (lower depth fails at least as often); stops with `non_monotonic` if contradicted.
  Stopping reasons: `bracketed`, `non_monotonic`, `run_cap`, `no_failure_bounded`.
- Stage 3: boundary factor plan — vary edge rate and recurrence one factor at a time at the
  boundary only. Levels are explicit arguments (DUT/profile specific).
- A cell is **failing** at failure rate >= 0.5. Raw rates always carry Wilson 95% intervals.
- If no passing depth was measured, the upper bound assumes nominal supply (1.0) and flags
  `pass_depth_assumed_nominal`. Condition A must confirm nominal passes.

## 4. Taxonomy

Fault classes with safety axis (S0 within envelope / S1 violated / S2 not assessable):

| Class | Meaning |
|---|---|
| F1 | Missed detection |
| F2 | False trigger |
| F3 | Truncated or wrong pulse |
| F4 | Unintended output |
| F5 | Therapy interruption |
| F6 | Recording gap — DUT-specific rule (open, blocked on D2/D4) |
| F7 | State loss — DUT-specific rule (open, blocked on D2/D4) |

Safety axis: S0_WITHIN_ENVELOPE, S1_VIOLATED, S2_NOT_ASSESSABLE.

**D2 (open):** SafetyEnvelope values (max amplitude, max phase charge, max net charge, max DC)
come from the DUT datasheet and the applicable standard (ISO 14708-3 reference). Do not invent.
Without them, every classification is S2 (not assessable).

## 5. Recovery metrics (R1–R4)

Reported separately, never averaged:

- **R1:** supply back to nominal (within config tolerance).
- **R2:** load output resumes (current above config threshold).
- **R3:** waveform within tolerance of baseline.
- **R4:** closed-loop performance back to baseline — metric, baseline window, tolerance, and
  K consecutive windows are open (D3); not implemented yet.

## 6. Pre-registered hypotheses and outcomes

**H1:** Under condition B or C, at least one fault class occurs that is not observed under A.
**H2:** The failure boundary found with scripted droops (B) differs from C.
**H3:** R4 recovery time exceeds R1 and R2 recovery time in at least some runs.

Primary outcomes: fault rate per class and condition (Wilson 95% CI); fraction of faults with
S1 per class and condition (Wilson 95% CI); recovery time at each independently measurable level
(R1–R4, reported separately, never averaged). Full analysis plan in `docs/PREREGISTRATION.md`.

## 7. Blocking decisions

| ID | Decision | State |
|---|---|---|
| D1 | Shortest event claimed (sets sync budget = 0.1 x event) | Frozen: 0.001 s (100 us sync) |
| D2 | Safety envelope values (datasheet + ISO 14708-3) | Open — do not invent |
| D3 | R4 metric, baseline window, tolerance, K consecutive windows | Open |
| D4 | DUT identity (must not be designed by the experimenter) | Open — owner |
| D5 | Prior-art comparison finished before novelty wording | Open |

## 8. Validity threats

- Phantom realism versus tissue; condition C may represent one setup
- Residual sync error
- One DUT does not generalise
- Neural emulation realism
- Experimenter-designed profiles may bias toward failures
- Current-sense offset is not corrected inside classify.py; characterised separately with DUT off

## 9. Safety

Bench only, defined test load, current limits, no human or animal contact. Software current limit
and safe-state default (output disabled) on any exception. Nothing here implies clinical,
regulatory, or safety certification.
