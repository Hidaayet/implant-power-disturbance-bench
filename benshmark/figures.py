"""Figure regeneration from a run store.

Reads append-only JSONL run data plus raw arrays, computes the pre-registered
analyses (failure map, S1 fraction per class, recovery distributions, H1-H3
tests), and writes CSV summaries and PNG figures to an output directory.

Single command: `benshmark-figures --run-dir <store> --out-dir <output>`.
Every extra figure beyond the pre-registered analyses is labelled exploratory
in its filename and caption.
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from .analysis import (
    evaluate_h1, evaluate_h2, evaluate_h3, failure_map,
    recovery_distributions, s1_fraction_by_class,
)
from .runner import RunResult, summarise
from .storage import RunStore
from .taxonomy import FaultClass


def _load_results_by_condition(store: RunStore) -> dict[str, list[RunResult]]:
    out: dict[str, list[RunResult]] = {"A": [], "B": [], "C": []}
    for cond in ("A", "B", "C"):
        out[cond] = store.load_results(condition=cond)
    return out


def _write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        path.write_text("")
        return
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def _failure_map_figure(fmap, out_dir: Path) -> Path:
    """Failure map: duration x depth failure rate heatmap with Wilson CI."""
    durations = sorted({c.duration_s for c in fmap.cells})
    depths = sorted({c.depth for c in fmap.cells})
    rate = np.full((len(durations), len(depths)), np.nan)
    ci_lo = np.full((len(durations), len(depths)), np.nan)
    ci_hi = np.full((len(durations), len(depths)), np.nan)
    d_index = {d: i for i, d in enumerate(durations)}
    p_index = {p: i for i, p in enumerate(depths)}
    for c in fmap.cells:
        i, j = d_index[c.duration_s], p_index[c.depth]
        rate[i, j] = c.rate
        ci_lo[i, j] = c.ci_low
        ci_hi[i, j] = c.ci_high

    fig, ax = plt.subplots(figsize=(6, 4))
    im = ax.imshow(rate, aspect="auto", cmap="Reds", vmin=0, vmax=1,
                   origin="lower")
    ax.set_xticks(range(len(depths)))
    ax.set_xticklabels([f"{p:.2f}" for p in depths])
    ax.set_yticks(range(len(durations)))
    ax.set_yticklabels([f"{d*1000:.0f} ms" for d in durations])
    ax.set_xlabel("depth (supply falls TO fraction of nominal)")
    ax.set_ylabel("duration")
    ax.set_title("Failure map (rate per cell, Wilson 95% CI)")
    fig.colorbar(im, ax=ax, label="failure rate")

    for c in fmap.cells:
        i, j = d_index[c.duration_s], p_index[c.depth]
        ax.text(j, i, f"{c.rate:.2f}\n[{c.ci_low:.2f},{c.ci_high:.2f}]",
                ha="center", va="center", fontsize=7,
                color="white" if c.rate > 0.5 else "black")

    path = out_dir / "failure_map.png"
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path


def _s1_figure(s1_fractions: list, out_dir: Path) -> Path:
    """S1 fraction per fault class bar chart with Wilson CI."""
    classes = [s.fault_class for s in s1_fractions]
    fracs = [s.fraction_s1 for s in s1_fractions]
    lows = [s.ci_low for s in s1_fractions]
    highs = [s.ci_high for s in s1_fractions]
    errs = [[f - l for f, l in zip(fracs, lows)],
            [h - f for h, f in zip(highs, fracs)]]

    fig, ax = plt.subplots(figsize=(6, 4))
    ax.bar(classes, fracs, yerr=errs, capsize=4, color="steelblue", edgecolor="black")
    ax.set_ylabel("fraction of faults with S1 (violated)")
    ax.set_xlabel("fault class")
    ax.set_title("S1 fraction per fault class (Wilson 95% CI)")
    ax.set_ylim(0, 1)
    for i, s in enumerate(s1_fractions):
        ax.text(i, s.fraction_s1 + 0.03, f"{s.n_s1}/{s.n_faults}",
                ha="center", fontsize=8)

    path = out_dir / "s1_fraction.png"
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path


def _recovery_figure(recovery: dict, out_dir: Path) -> Path:
    """Recovery distributions: per level, sorted times as a step plot."""
    fig, axes = plt.subplots(2, 2, figsize=(8, 6))
    axes = axes.ravel()
    level_colors = {"R1": "tab:blue", "R2": "tab:green", "R3": "tab:orange", "R4": "tab:red"}
    for ax, (level, dist) in zip(axes, recovery.items()):
        times = dist.times_s
        if times:
            ax.plot(times, range(1, len(times) + 1), drawstyle="steps-post",
                    color=level_colors.get(level, "black"))
            ax.set_xlabel("recovery time (s)")
            ax.set_ylabel("cumulative runs")
        else:
            ax.text(0.5, 0.5, "no data", ha="center", va="center", transform=ax.transAxes)
        ax.set_title(f"{level} (n={dist.n})")
    fig.suptitle("Recovery distributions per level (reported separately, never averaged)")
    fig.tight_layout(rect=[0, 0.03, 1, 0.95])
    path = out_dir / "recovery_distributions.png"
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path


def regenerate_figures(run_dir: str | Path, out_dir: str | Path) -> dict:
    """Regenerate all figures and CSV summaries from a run store.

    Returns a dict of written file paths.
    """
    store = RunStore.open(run_dir)
    out_path = Path(out_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    results_by_condition = _load_results_by_condition(store)
    all_results = [r for cond in results_by_condition.values() for r in cond]

    written: dict[str, str] = {}

    # Failure map (exploratory figure of pre-registered primary outcome)
    fmap = failure_map(all_results)
    _write_csv(out_path / "failure_map.csv", [
        {"duration_s": c.duration_s, "depth": c.depth, "n": c.n, "failures": c.failures,
         "rate": c.rate, "ci_low": c.ci_low, "ci_high": c.ci_high, "is_failing": c.is_failing}
        for c in fmap.cells
    ])
    written["failure_map_png"] = str(_failure_map_figure(fmap, out_path))

    # S1 fraction per class
    s1 = s1_fraction_by_class(all_results)
    _write_csv(out_path / "s1_fraction.csv", [
        {"fault_class": s.fault_class, "n_faults": s.n_faults, "n_s1": s.n_s1,
         "fraction_s1": s.fraction_s1, "ci_low": s.ci_low, "ci_high": s.ci_high}
        for s in s1
    ])
    written["s1_fraction_png"] = str(_s1_figure(s1, out_path))

    # Recovery distributions
    rec = recovery_distributions(all_results)
    _write_csv(out_path / "recovery_distributions.csv", [
        {"level": dist.level, "n": dist.n,
         "times_s": json.dumps(dist.times_s)}
        for dist in rec.values()
    ])
    written["recovery_png"] = str(_recovery_figure(rec, out_path))

    # H2 needs boundary data; read it from run metadata if present
    boundaries_b = {}
    boundaries_c = {}
    for rec in store.records():
        if rec.get("boundary_fail_depth") is not None:
            (boundaries_b if rec["condition"] == "B" else boundaries_c)[rec["duration_s"]] = {
                "fail_depth": rec["boundary_fail_depth"],
                "pass_depth": rec.get("boundary_pass_depth"),
            }
    h1 = evaluate_h1(results_by_condition)
    h2 = evaluate_h2(boundaries_b, boundaries_c)
    h3 = evaluate_h3(all_results)

    _write_csv(out_path / "h_tests.csv", [
        {"hypothesis": "H1", "supported": h1.supported, "note": h1.note},
        {"hypothesis": "H2", "supported": h2.supported, "note": h2.note},
        {"hypothesis": "H3", "supported": h3.supported, "note": h3.note},
    ])
    written["h_tests_csv"] = str(out_path / "h_tests.csv")

    # Write a run manifest (metadata snapshot)
    manifest = {
        "run_dir": str(run_dir),
        "n_runs": len(all_results),
        "conditions": {c: len(v) for c, v in results_by_condition.items()},
        "figures": written,
        "note": "All figures regenerated from raw run data; extra figures labelled exploratory.",
    }
    manifest_path = out_path / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2))
    written["manifest"] = str(manifest_path)

    return written


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="benshmark-figures",
        description="Regenerate all figures and CSV summaries from a run store.",
    )
    parser.add_argument("--run-dir", required=True, help="Path to the run store directory.")
    parser.add_argument("--out-dir", required=True, help="Output directory for figures and CSVs.")
    args = parser.parse_args(argv)
    written = regenerate_figures(args.run_dir, args.out_dir)
    for name, path in written.items():
        print(f"{name}: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
