"""Run with python3 -m integrity_v2 from the repository root."""

import argparse
import csv
import json
from pathlib import Path

from .review import load_case, review


def main():
    parser = argparse.ArgumentParser(description="AB Factory contract checks v2")
    commands = parser.add_subparsers(dest="command", required=True)
    case = commands.add_parser("check", help="inspect one Factory case directory")
    case.add_argument("folder", type=Path)
    pair = commands.add_parser("pair", help="show one group of three counterfactuals")
    pair.add_argument("parent")
    pair.add_argument("metric")
    batch = commands.add_parser("review", help="review blind packets as JSON Lines")
    batch.add_argument("packets", type=Path)
    commands.add_parser("verify", help="rebuild in memory and compare with the published snapshot")
    build = commands.add_parser("build", help="write a fresh snapshot into a new directory")
    build.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "check":
            print(json.dumps(review(*load_case(args.folder)), indent=2, allow_nan=False))
        elif args.command == "pair":
            from .benchmark import show_pair
            print(json.dumps(show_pair(args.parent, args.metric), indent=2, allow_nan=False))
        elif args.command == "review":
            from .pairs import digest
            seen = set()
            with args.packets.open(encoding="utf-8") as src:
                for line in src:
                    packet = json.loads(line)
                    key = packet.pop("id")
                    if key in seen or key != digest(packet):
                        raise ValueError("duplicate ID or packet hash mismatch")
                    seen.add(key)
                    result = review(**packet)
                    print(json.dumps(dict(id=key, variants=result), allow_nan=False))
        else:
            from .benchmark import artifacts, verify
            if args.command == "verify":
                verify()
                print("Benchmark Integrity v2 matches the frozen snapshot.")
            else:
                files = artifacts()
                args.output.mkdir(parents=True, exist_ok=False)
                for name, data in files.items():
                    (args.output / name).write_text(data, encoding="utf-8", newline="\n")
                print(files["summary.json"])
    except (ValueError, KeyError, TypeError, csv.Error, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
