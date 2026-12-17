"""Compare both readers on the pinned corpus and targeted context probes."""

import csv
import json
import sys
from pathlib import Path

from reviewer.report import review_text
from .baseline import key_for, predict
from .corpus import ROOT, canonical, load_gold, load_inputs, read_predictions
from .score import evaluate, ratio

HERE = ROOT.parent / "context-v1"


def probe(row, packet, legacy):
    text = row["text"].replace("\\n", "\n")
    target = row["target"]
    if text.count(target) != 1:
        raise ValueError("probe requires one target")
    start = text.index(target)
    end = start + len(target)
    report = review_text(packet, text, legacy=legacy)
    hits = [f for f in report["findings"] if f["claim"] and f["start"] < end and f["end"] > start]
    if row["claim"] == "-":
        return not hits
    if len(hits) != 1:
        return False
    f = hits[0]
    primary = packet["contract"]["primary_metric"]["name"]
    return (f["start"] == start and f["end"] == end and f["status"] == row["status"]
            and canonical(key_for(f["claim"]), primary) == canonical(row["claim"], primary))


def compare():
    inputs = load_inputs()
    packet = json.loads((HERE / "packet.json").read_text(encoding="utf-8"))
    with (HERE / "probes.tsv").open(encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle, delimiter="\t"))
    result = {}
    for name, legacy in [("baseline", True), ("context", False)]:
        predictions = read_predictions(predict(inputs, legacy=legacy), inputs)
        summary, errors = evaluate(inputs, load_gold(inputs), predictions)
        checks = {r["id"]: probe(r, packet, legacy) for r in rows}
        fields = ("end_to_end", "missed_errors", "false_alarms", "exact_abstention",
                  "unsupported_launch_signals", "paired_both_correct")
        result[name] = dict(test={k: summary["test"][k] for k in fields},
                            dev=summary["dev"]["end_to_end"],
                            errors=[e["claim_id"] for e in errors], probes=checks,
                            targets=ratio(sum(checks.values()), len(checks)))
    return result


if __name__ == "__main__":
    output = json.dumps(compare(), indent=2, sort_keys=True) + "\n"
    if sys.argv[1:] == ["verify"]:
        if output != (HERE / "comparison.json").read_text(encoding="utf-8"):
            sys.exit("Context comparison changed")
        print("Context comparison reproduced.")
    else:
        sys.stdout.write(output)
