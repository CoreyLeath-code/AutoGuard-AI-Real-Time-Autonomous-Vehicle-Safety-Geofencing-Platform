"""Write measured synthetic experiment evidence, never a deployed model."""

import argparse
import json
from pathlib import Path

from libs.models.research_baseline import run_experiment


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--count", type=int, default=2000)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.seed < 0 or args.count < 8:
        parser.error("seed must be non-negative and count must be at least 8")
    report = run_experiment(seed=args.seed, count=args.count)
    report["source_commit"] = args.commit
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
