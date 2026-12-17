"""Deterministic interventions. No historical decisions, truth or review logic."""

import hashlib
import json
from copy import deepcopy
from decimal import Decimal
from pathlib import Path

from tools.check_coverage import BASE
from .review import load_case

SOURCE = BASE / "cases_mvp_v2"
ARTIFACTS = Path(__file__).resolve().parents[1] / "research" / "integrity-v2"
# Hold out whole scenario families, including all siblings of every parent.
HELD_OUT = {"novelty_effect", "bad_oec"}
FIELDS = ("unit", "variants", "time", "primary_metric", "guardrails", "stats", "decision_framework")


def encode(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(obj):
    return hashlib.sha256(encode(obj).encode()).hexdigest()


def levels(parent, metric):
    """Synthetic control level, within-bound test and outside-bound test."""
    seed = int(digest([parent, metric, 2])[:8], 16)
    if parent == "case_025":
        return "100000", "99000", "97000"
    base = {"dau": (6 + seed % 10) * 10000,
            "retention": Decimal(30 + seed % 31) / 100,
            "ltv": 10 + seed % 90}[metric]
    # All affected contracts permit drops up to and including 200 basis points.
    safe = (seed // 100) % 401 - 200
    breach = -201 - (seed // 1000) % 300
    return tuple(str(Decimal(base) * (10000 + bp) / 10000) for bp in (0, safe, breach))


def build():
    families = json.loads((SOURCE / "_trap_labels.json").read_text(encoding="utf-8"))
    packets, pairs = {}, []

    def add(packet):
        key = digest(packet)
        packets[key] = packet
        return key

    for folder in sorted(SOURCE.glob("case_*")):
        parent = folder.name
        contract, rows = load_case(folder)
        gaps = [g for g in contract["guardrails"] if g["name"] not in rows[0]]
        if not gaps:
            continue
        if [r["variant"] for r in rows] != ["control", "test"] or any(
                g.get("max_drop_relative") != 0.02 for g in gaps):
            raise ValueError(f"unexpected source design in {parent}")
        # Build from an allowlist. The observed numbers and other guardrails stay fixed.
        full = dict(contract={k: contract[k] for k in FIELDS}, rows=rows)
        for spec in gaps:
            metric = spec["name"]
            control, treatment, _ = levels(parent, metric)
            rows[0][metric], rows[1][metric] = control, treatment
        reference = add(full)
        for spec in gaps:
            metric = spec["name"]
            masked, breached = deepcopy(full), deepcopy(full)
            for row in masked["rows"]:
                del row[metric]
            breached["rows"][1][metric] = levels(parent, metric)[2]
            family = families[parent]
            pairs.append(dict(parent=parent, family=family, metric=metric,
                              split="holdout" if family in HELD_OUT else "development",
                              complete=reference, masked=add(masked), breached=add(breached)))
    # Hash order avoids exposing the label through line position in each triplet.
    return packets, pairs
