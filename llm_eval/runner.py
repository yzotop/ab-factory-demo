"""Two model calls per input, with the tool-assisted response reused for control."""

import json
import time
from math import ceil, isfinite
from statistics import median
from collections import Counter
from http.client import HTTPConnection, HTTPException

from memo_benchmark.baseline import predict
from memo_benchmark.corpus import compact, load_gold, read_predictions
from memo_benchmark.score import evaluate

from .controller import verify
from .protocol import proposals, request, unique


def local(req, model):
    """OpenAI-compatible llama.cpp server, fixed loopback endpoint. No redirects."""
    conn = HTTPConnection("127.0.0.1", 8080, timeout=120)
    body = compact(dict(model=model, messages=req["messages"], temperature=0,
                        max_tokens=2048, response_format={"type": "json_object"}))
    start = time.monotonic()
    try:
        conn.request("POST", "/v1/chat/completions", body.encode(), {"Content-Type": "application/json"})
        response = conn.getresponse()
        if response.status != 200:
            raise ValueError(f"local HTTP {response.status}")
        data = json.loads(response.read(1000000))
        raw = data["choices"][0]["message"]["content"]
        if not isinstance(raw, str):
            raise ValueError("missing model content")
        return dict(response=raw, usage=data.get("usage"), error=None,
                    finish_reason=data["choices"][0].get("finish_reason"),
                    elapsed_ms=round(1000 * (time.monotonic() - start)))
    finally:
        conn.close()


def collect(inputs, model, adapter=local):
    for entry in inputs.values():
        for mode in ("direct", "tools"):
            req = request(entry, mode)
            try:
                result = adapter(req, model)
            except (OSError, HTTPException, ValueError, IndexError, TypeError, KeyError) as exc:
                result = dict(response="", error=type(exc).__name__, elapsed_ms=None, usage=None)
            yield dict(id=req["id"], mode=mode, request_sha256=req["request_sha256"], model=model, **result)


def read_records(lines, inputs):
    records = {}
    models = set()
    for line in lines:
        row = json.loads(line, object_pairs_hook=unique)
        key, mode = row["id"], row["mode"]
        if key not in inputs or (key, mode) in records:
            raise ValueError("unknown or repeated response")
        if row["request_sha256"] != request(inputs[key], mode)["request_sha256"]:
            raise ValueError("stale or swapped response")
        if not isinstance(row["model"], str) or not row["model"] or not isinstance(row["response"], str):
            raise ValueError("invalid model or response")
        models.add(row["model"])
        records[key, mode] = row
    if len(models) != 1 or len(records) != 2 * len(inputs):
        raise ValueError("need both modes for every input from the same model")
    return records


def telemetry(records, mode):
    rows = [row for (_, arm), row in records.items() if arm == mode]
    times = sorted(row["elapsed_ms"] for row in rows if not row.get("error")
                   and type(row.get("elapsed_ms")) in (int, float)
                   and isfinite(row["elapsed_ms"]) and row["elapsed_ms"] >= 0)
    return dict(calls=len(rows), failures=sum(bool(r.get("error")) for r in rows),
                timed_successes=len(times), median_ms=median(times) if times else None,
                p95_ms=times[ceil(.95 * len(times)) - 1] if times else None,
                cost_usd=None)


def compare(inputs, records):
    arms = {name: [] for name in ("constant", "rules", "direct", "tools", "controlled")}
    logs, issues = [], Counter()
    for entry, line in zip(inputs.values(), predict(inputs, legacy=False)):
        key = entry["id"]
        arms["rules"].append(line)
        rules = json.loads(line)
        for item in rules["findings"]:
            if item["claim"] != "-":
                item["status"] = "supported"
        arms["constant"].append(compact(rules))
        for mode in ("direct", "tools"):
            row = records[key, mode]
            items, errors = proposals(entry, row["response"]) if not row.get("error") else ([], ["adapter_error"])
            issues.update(mode + "/" + e for e in errors)
            raw = [{k: f[k] for k in ("start", "end", "claim", "status")} for f in items]
            arms[mode].append(compact(dict(id=key, findings=raw)))
            log = dict(id=key, mode=mode, errors=errors, findings=raw)
            if mode == "tools":
                controlled = verify(entry, items)
                arms["controlled"].append(compact(dict(id=key, findings=controlled["findings"])))
                issues.update(issue for event in controlled["trace"] for issue in event["issues"])
                log["controller"] = controlled
            logs.append(log)
    # Join references only after all five sets of predictions have been materialized.
    predictions = {k: read_predictions(v, inputs) for k, v in arms.items()}
    gold = load_gold(inputs)
    scores = {k: evaluate(inputs, gold, p)[0] for k, p in predictions.items()}
    return dict(model=next(iter(records.values()))["model"], inputs=len(inputs),
                issues=dict(issues), scores=scores, logs=logs,
                telemetry={m: telemetry(records, m) for m in ("direct", "tools")})
