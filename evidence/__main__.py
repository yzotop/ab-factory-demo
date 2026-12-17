"""CLI for structured claim verification. No model calls or reference decisions."""

import argparse
import csv
import json
from pathlib import Path

from .examples import HERE, audit, examples, from_folder, read_json
from .reviewer import assess


def demo():
    memo = read_json(HERE / "memo.json")
    return {key: assess(packet, memo) for key, packet in examples().items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser("check", help="review a case folder or a JSON packet against a memo")
    check.add_argument("source", type=Path)
    check.add_argument("memo", type=Path)
    check.add_argument("--periods", type=int, help="required duration, in case-length periods")
    compare = commands.add_parser("demo", help="compare five evidence sets for case_025")
    compare.add_argument("--json", action="store_true")
    commands.add_parser("audit", help="check five assertions for each of the 660 historical experiments")
    commands.add_parser("verify", help="compare the generated reports with their snapshots")
    args = parser.parse_args()
    try:
        if args.command == "check":
            packet = from_folder(args.source) if args.source.is_dir() else read_json(args.source)
            if args.periods is not None:
                if packet.get("required_periods", args.periods) != args.periods:
                    raise ValueError("period count conflicts with packet")
                packet["required_periods"] = args.periods
            result = assess(packet, read_json(args.memo))
        elif args.command == "verify":
            for name, output in (("demo", demo()), ("audit", audit()), ("examples", examples())):
                if output != read_json(HERE / (name + ".json")):
                    raise ValueError(f"snapshot mismatch in {name}")
            print("All evidence snapshots match.")
            return
        elif args.command == "demo":
            result = demo()
            if not args.json:
                headers = list(result["original"]["findings"])
                print("case_025   4 x 7 days   (+ supported, - contradicted, ? insufficient evidence)")
                print(f"{'packet':<16}", *(f"{h:>12}" for h in headers))
                symbols = {"supported": "+", "contradicted": "-", "insufficient_evidence": "?"}
                for name, report in result.items():
                    print(f"{name:<16}", *(f"{symbols[f['status']]:>12}" for f in report["findings"].values()))
                print("Original evidence requests:", ", ".join(result["original"]["evidence_requests"]))
                return
        else:
            result = audit()
        print(json.dumps(result, indent=2, allow_nan=False))
    except (OSError, csv.Error, ValueError, TypeError, KeyError, AttributeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
