"""Translate the frozen reviewer response into the public prediction format."""

from reviewer.report import review_text
from .corpus import compact


def key_for(claim):
    if claim is None:
        return "-"
    kind = claim["kind"]
    fields = {"effect": ("metric", "unit"), "significance": ("basis",), "p_value": ("operator",),
              "guardrail": ("metric",), "rollout": ("population",)}
    scope = [claim.get(k, "tested") if k == "population" else claim[k] for k in fields.get(kind, ())]
    if kind == "p_value" and "metric" in claim:
        scope.insert(0, claim["metric"])
    return ":".join([kind, *scope, str(claim["value"]).lower()])


def predict(inputs, *, legacy=True):
    for entry in inputs.values():
        report = review_text(entry["packet"], entry["text"], legacy=legacy)
        findings = [dict(start=f["start"], end=f["end"], claim=key_for(f["claim"]), status=f["status"])
                    for f in report["findings"]]
        yield compact(dict(id=entry["id"], findings=findings)) + "\n"
