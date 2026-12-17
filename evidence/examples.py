"""Deterministic experiments for the claim checker, separate from historical labels."""

import json
from collections import Counter, defaultdict
from copy import deepcopy
from pathlib import Path

from integrity_v2.pairs import ARTIFACTS, FIELDS, SOURCE, digest
from integrity_v2.review import load_case, number
from .reviewer import assess

HERE = Path(__file__).resolve().parents[1] / "research/evidence-v1"


def from_folder(folder, count=None):
    contract, rows = load_case(folder)
    packet = dict(contract={k: contract[k] for k in FIELDS}, rows=rows)
    if count is not None:
        packet["required_periods"] = count
    return packet


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def examples():
    # Find the existing counterfactual by its provenance, outside the reviewer.
    groups = (json.loads(line) for line in (ARTIFACTS / "manifest.jsonl").read_text().splitlines())
    group = next(g for g in groups if g["parent"] == "case_025" and g["metric"] == "dau")
    variants = {}
    for line in (ARTIFACTS / "packets.jsonl").read_text().splitlines():
        packet = json.loads(line)
        key = packet.pop("id")
        if digest(packet) != key:
            raise ValueError("packet checksum failed")
        if key in (group["complete"], group["breached"]):
            variants[key] = dict(packet, required_periods=4)
    complete = variants[group["complete"]]
    timeline = deepcopy(complete)
    timeline["followup"] = {}
    for i, gain in enumerate((3, 2, 1), start=2):
        # Synthetic equal-sized arms, revenue per user 10 in control.
        control = dict(variant="control", segment="all", n_users=300000,
                       revenue=3000000, ctr="0.05", dau=100000)
        test = dict(control, variant="test", revenue=3000000 + 30000 * gain,
                    revenue_effect_relative=gain / 100, revenue_p_value=0.02, dau=99000)
        timeline["followup"][str(i)] = dict(start_day=7 * (i - 1) + 1, end_day=7 * i,
                                            rows=[control, test])
    reversal = deepcopy(timeline)
    reversal["followup"]["4"]["rows"][1].update(revenue=2970000, revenue_effect_relative=-0.01)
    return {"original": from_folder(SOURCE / "case_025", 4), "complete": complete,
            "breach": variants[group["breached"]], "four_periods": timeline, "reversal": reversal}


def audit():
    """Stress-test fixed assertions. Frequencies measure the inputs, never accuracy."""
    counts = defaultdict(Counter)
    total = 0
    effects = defaultdict(Counter)
    template = read_json(HERE / "memo.json")
    for folder in sorted(SOURCE.glob("case_*")):
        packet = from_folder(folder, 2)
        memo = deepcopy(template)
        memo["metric"] = packet["contract"]["primary_metric"]["name"]
        # Treat each published effect as a claim. The checker uses the arm values.
        treatment = next(r for r in packet["rows"] if r["variant"] == "test" and r["segment"] == "all")
        memo["claims"][0]["value"] = float(100 * number(treatment[memo["metric"] + "_effect_relative"]))
        out = assess(packet, memo)
        effects[memo["metric"]][out["findings"]["lift"]["status"]] += 1
        for finding in out["findings"].values():
            counts[finding["claim"]["kind"]][finding["status"]] += 1
        total += 1
    return dict(cases=total, required_periods=2, effects_by_metric=effects, counts=counts)
