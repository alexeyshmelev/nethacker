"""Run as python -m evaluation summary export.json, or compare base.json new.json."""

import argparse
import json
from pathlib import Path
import sys

from .analysis import PanelError, Run, compare, summarize


def main(argv=None):
    parser = argparse.ArgumentParser(description="Analyze complete, paired NetHackers result panels")
    commands = parser.add_subparsers(dest="command", required=True)
    summary = commands.add_parser("summary")
    summary.add_argument("run", type=Path)
    comparison = commands.add_parser("compare")
    comparison.add_argument("baseline", type=Path)
    comparison.add_argument("candidate", type=Path)
    comparison.add_argument("--bootstrap-samples", type=int, default=10000)
    comparison.add_argument("--random-seed", type=int, default=0)
    comparison.add_argument("--alpha", type=float, default=0.05)
    comparison.add_argument("--noninferiority-margin", type=float, default=0.0)
    args = parser.parse_args(argv)

    def load(path):
        return Run.from_dict(json.loads(path.read_text(encoding="utf-8")))

    try:
        if args.command == "summary":
            result = summarize(load(args.run))
        else:
            result = compare(load(args.baseline), load(args.candidate),
                             bootstrap_samples=args.bootstrap_samples, random_seed=args.random_seed,
                             alpha=args.alpha, noninferiority_margin=args.noninferiority_margin)
    except (PanelError, OSError, json.JSONDecodeError) as error:
        print(f"evaluation refused: {error}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
