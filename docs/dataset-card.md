# Dataset card

**Status:** template — owner to fill in setup, phantom recipe, calibration, and uncertainties.

## Setup
- DUT identity: (pending D4 — must not be designed by the experimenter)
- Test load: (pending — defined test load with current limits)
- Programmable power source: (pending — instrument model + driver)
- Neural emulator: (pending — instrument model + driver)
- Recorder / acquisition: (pending — instrument model + driver, capture file format)
- Bench only; no human or animal contact. Current limit enforced in software; safe-state
  default is output disabled.

## Condition A (baseline)
Stable supply at nominal, fixed neural replay. (Pending owner-supplied nominal supply value.)

## Condition B (scripted droops)
Anchor depths: 0.70, 0.50, 0.0 (provisional — verify source).
Durations: 0.010 s, 0.100 s, 1.0 s.
Stage-1 reps: 5; boundary reps: 10; bracket width: 0.05; max runs per duration: 40.
Seed: 20261212.

## Condition C (measured link profiles)
Phantom recipe: (pending owner input)
Link measurement format: (pending owner input — time, voltage, optional current, metadata)
Number of profiles: (pending)
Resampling: to power source limits; resampling error recorded.

## Calibration
Instrument calibration IDs: (pending — recorded per run in `instrument_calibration_ids`)
Current-sense offset: characterised separately with the DUT off (not corrected inside
classify.py).

## Uncertainties
- Sync uncertainty: 2 x std of loopback offset; budget = 0.1 x shortest claimed event (D1 pending).
- Current-sense noise floor sets the metrology threshold.
- Wilson 95% confidence intervals on all failure rates.
- Phantom realism vs tissue: validity threat (see docs/PREREGISTRATION.md).
- Condition C may represent one setup only; one DUT does not generalise.

## Synthetic data
All outputs from `examples/simulated_rig.py` and `examples/dry_run.py` are SYNTHETIC
(invented behaviour; validates logic only). No real measurements.
