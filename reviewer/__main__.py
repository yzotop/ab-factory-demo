"""Command-line access to the same local reviewer used by the demo."""

import argparse
import csv
import json
import sys
from pathlib import Path

from evidence.examples import from_folder, read_json
from .report import review_text

SAMPLE = Path(__file__).resolve().parents[1] / "research/memo-v1/meeting.txt"


def render(result):
    for i, item in enumerate(result["findings"], 1):
        print(f"{i}. «{item['quote']}» — {item['label']}")
        print("  ", item["explanation"])
        if item["evidence"]:
            print("  ", " · ".join(item["evidence"]))
    print("\nИсправленная записка\n" + result["revised_memo"])
    print("\nСледующий шаг\n" + result["next_step"])


def main():
    parser = argparse.ArgumentParser(description="Проверка русскоязычной записки об A/B-тесте")
    commands = parser.add_subparsers(dest="command", required=True)
    demo = commands.add_parser("demo")
    demo.add_argument("--json", action="store_true")
    check = commands.add_parser("check", help="Case directory or packet JSON and UTF-8 memo (- for stdin)")
    check.add_argument("source", type=Path)
    check.add_argument("memo")
    check.add_argument("--periods", type=int)
    check.add_argument("--variant")
    check.add_argument("--json", action="store_true")
    web = commands.add_parser("serve", help="Local browser interface on loopback only")
    web.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    try:
        if args.command == "serve":
            from .server import serve
            serve(args.port)
            return
        if args.command == "demo":
            from evidence.examples import SOURCE
            packet = from_folder(SOURCE / "case_025", 4)
            text = SAMPLE.read_text(encoding="utf-8")
            variant = "test"
        else:
            packet = from_folder(args.source) if args.source.is_dir() else read_json(args.source)
            if args.periods is not None:
                if packet.get("required_periods", args.periods) != args.periods:
                    raise ValueError("Длительность расходится с заданной в пакете.")
                packet["required_periods"] = args.periods
            text = sys.stdin.read() if args.memo == "-" else Path(args.memo).read_text(encoding="utf-8-sig")
            variant = args.variant
        result = review_text(packet, text, variant)
        if args.json:
            print(json.dumps(result, ensure_ascii=False, allow_nan=False, indent=2))
        else:
            render(result)
    except (ValueError, TypeError, KeyError, csv.Error, OSError, AttributeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
