"""Separate inference from scoring so external readers can use the same inputs."""

import argparse
import json
import sys

from .corpus import ROOT, compact, load_inputs, load_gold, read_predictions
from .score import evaluate


def run():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("predict", help="write baseline predictions to stdout without reading gold")
    score = sub.add_parser("score", help="read JSONL predictions from stdin")
    score.add_argument("--errors", action="store_true", help="emit only disagreements as JSONL")
    sub.add_parser("verify", help="reproduce all baseline snapshots without modifying files")
    args = parser.parse_args()
    try:
        inputs = load_inputs()
        if args.command == "score":
            predictions = read_predictions(sys.stdin, inputs)
        else:
            from .baseline import predict
            output = "".join(predict(inputs))
            if args.command == "predict":
                sys.stdout.write(output)
                return
            if output != (ROOT / "baseline.jsonl").read_text(encoding="utf-8"):
                raise ValueError("baseline predictions changed")
            predictions = read_predictions(output.splitlines(), inputs)
        report, failures = evaluate(inputs, load_gold(inputs), predictions)
        summary = json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
        errors = "".join(compact(item) + "\n" for item in failures)
        if args.command == "score":
            sys.stdout.write(errors if args.errors else summary)
        else:
            for name, contents in (("summary.json", summary), ("errors.jsonl", errors)):
                if contents != (ROOT / name).read_text(encoding="utf-8"):
                    raise ValueError(f"{name} changed")
            print("Memo benchmark v1 matches the frozen predictions, scores and errors.")
    except (ValueError, KeyError, TypeError, AttributeError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    run()
