"""The prediction phase only needs the immutable input file."""

import csv
import hashlib
import json
from collections import defaultdict
from decimal import Decimal, InvalidOperation
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "research/memo-benchmark-v1"
INPUT_SHA = "d202556feb8461000cc014fd5d77fb085969e44e5c1341e44f47dd49692d59b5"
GOLD_SHA = "0b66a87772527ee080b386c1121ba1ced1a8f337e11b68fdb5b46dd0bcdad07a"
OPEN = {"insufficient_evidence", "outside_scope", "clarify_goal"}
DECISIVE = {"supported", "contradicted"}


def frozen(path, expected):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError(f"frozen content changed: {path.name}")
    return raw.decode("utf-8")


def compact(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def load_inputs():
    inputs = {}
    for line in frozen(ROOT / "inputs.jsonl", INPUT_SHA).splitlines():
        entry = json.loads(line)
        raw = compact([entry["packet"], entry["text"]]).encode()
        key = hashlib.sha256(raw).hexdigest()[:12]
        if entry["id"] != key or key in inputs or set(entry) != {"id", "packet", "text"}:
            raise ValueError("invalid input or duplicate ID")
        inputs[key] = entry
    return inputs


def canonical(key, primary):
    """Expand implicit p scope and normalize decimals without using the parser."""
    if key == "-":
        return key
    parts = key.split(":")
    kind = parts[0]
    if kind == "p_value" and len(parts) == 3:
        parts.insert(1, primary)
    lengths = {"p_value": 4, "effect": 4, "significance": 3, "guardrail": 3, "guardrails": 2,
               "sustained": 2, "rollout": 3}
    if len(parts) != lengths.get(kind) or not all(parts):
        raise ValueError(f"invalid claim key {key}")
    if kind in {"p_value", "effect"}:
        try:
            value = Decimal(parts[-1])
        except InvalidOperation as exc:
            raise ValueError("invalid number") from exc
        if not value.is_finite() or not -100 <= value.adjusted() <= 100 or len(value.as_tuple().digits) > 28:
            raise ValueError("invalid magnitude or precision")
        parts[-1] = format(value.normalize(), "f") if value else "0"
        if kind == "p_value":
            parts[2] = {"≤": "<=", "≥": ">="}.get(parts[2], parts[2])
            if parts[2] not in {"<", ">", ">=", "<=", "="} or not 0 <= value <= 1:
                raise ValueError("invalid p comparison")
    elif parts[-1] not in {"true", "false"}:
        raise ValueError("invalid polarity")
    if kind == "rollout" and parts[1] not in {"all", "tested"}:
        raise ValueError("invalid scope")
    return ":".join(parts)


def read_predictions(lines, inputs):
    """One response per input. Empty findings are allowed and score as misses."""
    predictions = {}
    for line in lines:
        record = json.loads(line)
        key = record["id"]
        if key not in inputs or key in predictions or not isinstance(record["findings"], list):
            raise ValueError("unknown or duplicate prediction, or invalid findings")
        entry = inputs[key]
        primary = entry["packet"]["contract"]["primary_metric"]["name"]
        spans = predictions[key] = {}
        for item in record["findings"]:
            start, end = item["start"], item["end"]
            if (type(start) is not int or type(end) is not int or not 0 <= start < end <= len(entry["text"])
                    or (start, end) in spans):
                raise ValueError("invalid or duplicate prediction span")
            claim = canonical(item["claim"], primary)
            status = item["status"]
            if status not in ({"unparsed"} if claim == "-" else OPEN | DECISIVE):
                raise ValueError("invalid prediction status")
            spans[start, end] = (claim, status)
    if predictions.keys() != inputs.keys():
        raise ValueError("incomplete prediction set")
    return predictions


def load_gold(inputs):
    gold = defaultdict(list)
    rows = frozen(ROOT / "gold.tsv", GOLD_SHA).splitlines()
    seen = set()
    for row in csv.DictReader(rows, delimiter="\t"):
        entry = inputs[row["input_id"]]
        start, end = int(row["start"]), int(row["end"])
        if row["claim_id"] in seen or not row["quote"] or entry["text"][start:end] != row["quote"]:
            raise ValueError("invalid reference ID or quote")
        seen.add(row["claim_id"])
        row["span"] = start, end
        row["claim"] = canonical(row["claim"], entry["packet"]["contract"]["primary_metric"]["name"])
        if row["status"] not in ({"nonclaim"} if row["claim"] == "-" else OPEN | DECISIVE):
            raise ValueError("invalid reference")
        gold[row["input_id"]].append(row)
    if gold.keys() != inputs.keys():
        raise ValueError("incomplete references")
    return gold
