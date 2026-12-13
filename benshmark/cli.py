"""Command-line entry point for loopback sync analysis.

Reads a loopback capture (JSON: channel name -> list of edge timestamps in seconds),
prints the analyze_loopback report, and exits non-zero if any channel is outside the
timing budget. The budget normally comes from config.Protocol.required_sync_s()
(decision D1); pass --budget-s explicitly when D1 is not yet frozen.
"""
import argparse
import json
import sys

from .sync import analyze_loopback


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="benshmark-sync",
        description="Loopback sync analysis: per-channel offset/jitter vs a timing budget.",
    )
    parser.add_argument("--capture", required=True, help="Path to JSON loopback capture.")
    parser.add_argument("--reference", required=True, help="Reference channel name.")
    parser.add_argument("--budget-s", type=float, required=True, help="Timing budget in seconds.")
    args = parser.parse_args(argv)

    with open(args.capture) as f:
        edges = json.load(f)

    report = analyze_loopback(edges, args.reference, args.budget_s)

    print(json.dumps(report, indent=2))
    return 0 if report["all_within_budget"] else 1


if __name__ == "__main__":
    sys.exit(main())
