"""Capture paired local requests or verify the published CPU pilot without inference."""

from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from hashlib import sha256
import argparse
import json
import sys

from memo_benchmark.corpus import compact, load_inputs
from .protocol import PROMPT, parse, proposals, validate
from .runner import collect, compare, read_records

HERE = Path(__file__).resolve().parents[1] / "research/qwen-pilot"
MODEL = "qwen2.5-0.5b-instruct-q4_k_m"
EXAMPLE = PROMPT[PROMPT.index('{"findings"'):PROMPT.index(". This example")]


def capture():
    entries = list(load_inputs().values())

    def pair(entry):
        return list(collect({entry["id"]: entry}, MODEL))

    with ThreadPoolExecutor(max_workers=6) as pool:
        failures = 0
        for batch in pool.map(pair, entries):
            for row in batch:
                print(compact(row), flush=True)
                failures += int(bool(row["error"]))
    if failures:
        sys.exit(f"{failures} failed requests recorded")


def diagnose(entry, record):
    """Post-hoc response diagnostics, independent of reference labels."""
    counts = Counter(calls=1)
    if record.get("error"):
        counts["failed"] += 1
        return counts
    usage = record.get("usage") or {}
    counts["prompt_tokens"] += usage.get("prompt_tokens", 0)
    counts["completion_tokens"] += usage.get("completion_tokens", 0)
    counts["finish_" + str(record.get("finish_reason"))] += 1
    raw = record["response"]
    try:
        items = parse(raw)
    except (ValueError, RecursionError):
        counts["invalid_envelope"] += 1
        return counts
    counts["valid_envelope"] += 1
    # Exploratory diagnostic. Require the entire response verbatim, including whitespace.
    if raw == EXAMPLE:
        counts["verbatim_example"] += 1
        if all(isinstance(item, dict) and item.get("quote", "") not in entry["text"] for item in items):
            counts["example_with_absent_quote"] += 1
    counts["items"] += len(items)
    primary = entry["packet"]["contract"]["primary_metric"]["name"]
    for item in items:
        try:
            validate(item, primary)
        except (ValueError, TypeError):
            counts["malformed_items"] += 1
            continue
        counts["typed_items"] += 1
        if item["quote"] not in entry["text"]:
            counts["absent_quotes"] += 1
    usable, errors = proposals(entry, raw)
    counts["overlapping_items"] += errors.count("overlap")
    counts["unbound_items"] += errors.count("unbound_quote")
    counts["usable_items"] += len(usable)
    counts["usable_responses"] += int(bool(usable))
    counts["clean_nonempty_responses"] += int(bool(usable) and not errors)
    return counts


def summarize(inputs, records):
    run = compare(inputs, records)
    diagnostics = {"direct": Counter(), "tools": Counter()}
    paired = Counter()
    for key in inputs:
        flags = []
        for mode in ("direct", "tools"):
            record = records[key, mode]
            counts = diagnose(inputs[key], record)
            diagnostics[mode].update(counts)
            flags.append(bool(counts["verbatim_example"]))
        paired[{(True, True): "both", (False, False): "neither",
                (True, False): "direct_only", (False, True): "tools_only"}[tuple(flags)]] += 1
    actions = Counter(event["action"] for log in run["logs"] if log["mode"] == "tools"
                      for event in log["controller"]["trace"])
    fields = ("end_to_end", "extraction_precision", "extraction_recall", "missed_errors",
              "false_alarms", "exact_abstention", "scoped_abstention", "decisive_on_unresolved",
              "unsupported_launch_signals", "paired_both_correct")
    scores = {split: {arm: {field: data[split][field] for field in fields}
                      for arm, data in run["scores"].items()} for split in ("dev", "test")}
    return dict(model=run["model"], diagnostics=diagnostics, telemetry=run["telemetry"],
                issues=run["issues"], controller_actions=actions, paired_echo=paired, **scores)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["capture", "score", "verify"])
    args = parser.parse_args()
    if args.command == "capture":
        capture()
        return
    inputs = load_inputs()
    with (HERE / "responses.jsonl").open(encoding="utf-8") as stream:
        records = read_records(stream, inputs)
    report = summarize(inputs, records)
    report["responses_sha256"] = sha256((HERE / "responses.jsonl").read_bytes()).hexdigest()
    result = json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    if args.command == "score":
        sys.stdout.write(result)
    elif (HERE / "summary.json").read_text(encoding="utf-8") != result:
        sys.exit("Pilot results changed")
    else:
        print("Pilot replay matches the published scores.")


if __name__ == "__main__":
    main()
