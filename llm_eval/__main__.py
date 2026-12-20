"""Offline by default. Only the explicit local command opens a loopback connection."""

import argparse
import json
import sys
from pathlib import Path

from memo_benchmark.corpus import compact, load_inputs
from .fixtures import NAME, scripted
from .protocol import request
from .runner import collect, compare, read_records

HERE = Path(__file__).resolve().parents[1] / "research/llm-eval-v1"


def brief(run):
    fields = ("end_to_end", "missed_errors", "false_alarms", "exact_abstention",
              "unsupported_launch_signals")
    return dict(model=run["model"], inputs=run["inputs"], issues=run["issues"],
                telemetry=run["telemetry"],
                test={arm: {k: split["test"][k] for k in fields} for arm, split in run["scores"].items()})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("export", help="emit blind requests with messages for a model adapter")
    commands.add_parser("fixtures", help="emit scripted responses for offline replay")
    local = commands.add_parser("local", help="call local llama.cpp on 127.0.0.1:8080")
    local.add_argument("--model", required=True)
    replay = commands.add_parser("replay", help="score captured JSONL on stdin")
    replay.add_argument("--full", action="store_true")
    commands.add_parser("demo", help="score synthetic faults only")
    commands.add_parser("verify", help="check synthetic regression snapshot")
    args = parser.parse_args()
    inputs = load_inputs()
    try:
        if args.command == "export":
            for entry in inputs.values():
                for mode in ("direct", "tools"):
                    print(compact(request(entry, mode)))
            return
        if args.command in {"fixtures", "local"}:
            rows = collect(inputs, args.model) if args.command == "local" else collect(inputs, NAME, scripted)
            failures = 0
            for row in rows:
                print(compact(row), flush=True)
                failures += int(bool(row["error"]))
            if failures:
                parser.exit(1, f"{failures} failed calls recorded\n")
            return
        lines = sys.stdin if args.command == "replay" else (compact(r) for r in collect(inputs, NAME, scripted))
        run = compare(inputs, read_records(lines, inputs))
        result = run if getattr(args, "full", False) else brief(run)
        output = json.dumps(result, sort_keys=True, ensure_ascii=False, indent=2) + "\n"
        if args.command == "verify":
            if output != (HERE / "synthetic.json").read_text(encoding="utf-8"):
                parser.error("synthetic results changed")
            print("Synthetic pipeline snapshot matches.")
        else:
            sys.stdout.write(output)
    except (KeyError, TypeError, ValueError, OSError, RecursionError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
