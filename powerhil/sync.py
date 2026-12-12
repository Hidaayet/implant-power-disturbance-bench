"""Loopback synchronization analysis: one common edge fed to every channel."""
import numpy as np


def analyze_loopback(edges: dict[str, np.ndarray], reference: str, budget_s: float) -> dict:
    """edges[channel] = timestamps (s) of the same N physical edges as seen by that channel.
    Uncertainty is reported as 2 x std of the offset to the reference (offset removed),
    and the mean offset is reported separately so it can be corrected."""
    ref = np.asarray(edges[reference], float)
    if ref.size < 10:
        raise ValueError("Use at least 10 edges for a meaningful estimate.")
    report = {}
    for ch, t in edges.items():
        if ch == reference:
            continue
        t = np.asarray(t, float)
        if t.shape != ref.shape:
            raise ValueError(f"Channel {ch}: edge count differs from reference.")
        off = t - ref
        sd = float(off.std(ddof=1))
        report[ch] = {
            "n": int(off.size),
            "mean_offset_s": float(off.mean()),
            "std_s": sd,
            "p95_abs_dev_s": float(np.percentile(np.abs(off - off.mean()), 95)),
            "uncertainty_s": 2 * sd,
            "within_budget": bool(2 * sd <= budget_s),
        }
    return {"channels": report,
            "all_within_budget": all(c["within_budget"] for c in report.values())}
