# Data schema

Run outputs are stored append-only in a run store directory with two parts:

## `runs.jsonl` (one JSON object per run, append-only)

| Field | Type | Description |
|---|---|---|
| `run_id` | int | Unique run identifier |
| `condition` | string | "A" \| "B" \| "C" |
| `stage` | int | 1 (anchor grid) \| 2 (bisection) \| 3 (boundary factors) |
| `duration_s` | float | Disturbance duration, seconds |
| `depth` | float | Supply falls TO this fraction of nominal |
| `rep` | int | Repetition index within cell |
| `edge_s` | float \| null | Edge rate (stage 3 only) |
| `recurrence` | int \| null | Recurrence level (stage 3 only) |
| `timestamp_utc` | string | ISO-8601 UTC timestamp |
| `config_snapshot` | object | Frozen `Protocol` parameter values at run time |
| `seed` | int | Deterministic seed committed with the plan |
| `git_commit` | string \| null | Git commit hash of the analysis code |
| `instrument_calibration_ids` | object \| null | Calibration IDs of instruments used |
| `failed` | bool | Whether any fault was detected |
| `faults` | array of FaultRecord | Independent-metrology fault records |
| `raw_arrays` | object | Map of array name -> relative path to `.npy` file |

### FaultRecord fields

| Field | Type | Description |
|---|---|---|
| `fault_class` | string | "F1" … "F7" (F6/F7 need DUT-specific rules) |
| `safety` | string | "S0" \| "S1" \| "S2" |
| `safety_detail` | string | Reason for S1/S2 (empty for S0) |
| `onset_s` | float \| null | Fault onset time, seconds |
| `r1_supply_s` | float \| null | Time supply back to nominal |
| `r2_output_s` | float \| null | Time load output resumes |
| `r3_waveform_s` | float \| null | Time waveform within tolerance |
| `r4_closed_loop_s` | float \| null | Time closed-loop back to baseline (awaits D3) |

## `arrays/` (raw captured arrays)

Raw `.npy` files referenced by `raw_arrays` paths. File names: `run_{run_id}_{name}.npy`.
Raw captures are append-only and never edited.

## Units

SI units everywhere, with suffixes in names: `_s` (seconds), `_a` (amps), `_v` (volts),
`_c` (coulombs), `_hz` (hertz).

## Condition C profile (JSON)

| Field | Type | Description |
|---|---|---|
| `time_s` | array[float] | Strictly increasing timestamps, seconds |
| `voltage_v` | array[float] | Supply voltage, volts |
| `current_a` | array[float] \| null | Optional load current, amps |
| `metadata` | object | setup, calibration_id, measured_at_utc, source_file |
