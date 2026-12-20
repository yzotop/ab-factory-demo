"""Deliberate faults for testing plumbing. Never represent these as model results."""

import json
from memo_benchmark.baseline import key_for
from memo_benchmark.corpus import compact
from reviewer.report import review_text

NAME = "synthetic-faults-v1"


def scripted(req, model):
    data = json.loads(req["messages"][1]["content"])
    report = review_text(data["packet"], data["text"], legacy=True)
    findings = []
    for f in report["findings"]:
        if not f["claim"]:
            continue
        item = dict(quote=f["quote"], claim=key_for(f["claim"]), status=f["status"],
                    evidence=f["evidence"], observations={})
        kind = f["claim"]["kind"]
        if kind == "rollout":
            item["status"] = "supported"
        elif kind == "effect":
            item["observations"] = {"/rows/1/" + f["claim"]["metric"]: -123}
        elif kind == "guardrails":
            item["evidence"] = ["/rows/999/dau"]
        findings.append(item)
    return dict(response=compact(dict(findings=findings)), usage=None, elapsed_ms=None, error=None)
