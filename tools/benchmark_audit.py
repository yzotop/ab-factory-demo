#!/usr/bin/env python3
"""Reproduce the frozen, two-arm benchmark analysis. Labels are for scoring only."""

import csv
import hashlib
import json
import math
import sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

from check_coverage import BASE, check_case

REPO = Path(__file__).resolve().parents[1]
AGENTS = REPO / "41_agents" / "ab_factory"
sys.path.insert(0, str(AGENTS))
import decision_agent as rule  # noqa: E402

HINTS = {"srm", "contamination", "novelty_effect", "multiple_comparisons",
         "ratio_metric", "underpowered"}


def predict(contract, rows, policy):
    signals = rule._extract_signals(contract, rows, policy)
    return rule._make_decision(signals, contract, policy)[0]


def evaluate(root, index, policy):
    labels = json.loads((root / "_trap_labels.json").read_text())
    published = {c["case_id"]: c for c in json.loads(index.read_text())}
    if set(labels) != {d.name for d in root.glob("case_*") if d.is_dir()}:
        raise ValueError(f"{root.name}: mismatch between labels and directories")
    digest = hashlib.sha256()
    matrix = defaultdict(Counter)
    matched = Counter()
    gaps = Counter()
    literal = Counter()
    outcomes = Counter()
    temporal = Counter()
    incomplete = {}
    checks = Counter()
    for cid, mechanism in sorted(labels.items()):
        digest.update(f"{cid} {mechanism}\n".encode())
        folder = root / cid
        for file in ("contract.json", "data.csv", "truth.json"):
            digest.update((folder / file).read_bytes().replace(b"\r\n", b"\n"))
        findings = check_case(folder)
        if any(i["issue"] != "missing_column" or i["role"] != "guardrail" for i in findings):
            raise ValueError(f"{cid}: outside the frozen missing-column analysis: {findings}")
        missing = sorted({i["column"] for i in findings})
        contract = json.loads((folder / "contract.json").read_text())
        with (folder / "data.csv").open(newline="") as f:
            rows = list(csv.DictReader(f))
        if contract["variants"] != ["control", "test"]:
            raise ValueError(f"{cid}: use a vector scorer")
        actual = predict(contract, rows, policy)
        masked = predict(dict(contract, notes=""), rows, policy)
        truth = json.loads((folder / "truth.json").read_text())
        expected = truth["expected_decision"]
        if truth["case_id"] != cid:
            raise ValueError(f"{cid}: wrong reference")
        matrix[actual][expected] += 1
        matched[mechanism] += actual == expected
        checks["matches"] += actual == expected
        checks["always_investigate_matches"] += expected == "investigate"
        checks["masked_notes_matches"] += masked == expected
        checks["masked_notes_changed"] += masked != actual
        checks["index_decision_mismatch"] += published[cid]["decision"] != actual
        checks["missing_policy_retention"] += "retention" not in rows[0]
        notes = contract.get("notes", "").lower()
        if mechanism.replace("_", " ") in notes:
            literal[mechanism] += 1
        if missing:
            gaps["+".join(missing)] += 1
            outcomes[f"{mechanism}/{actual}/{expected}"] += 1
            incomplete[cid] = "+".join(missing)
            checks["incomplete_ships"] += actual == "ship"
            checks["incomplete_ship_disagreements"] += actual == "ship" and actual != expected
            checks["incomplete_reference_ships"] += expected == "ship"
            checks["incomplete_guardrails_true"] += truth["guardrails_ok"] is True
        window = contract["time"]
        days = date.fromisoformat(window["end_date"]) - date.fromisoformat(window["start_date"])
        checks["duration_differs_from_elapsed_days"] += days.days != window["horizon_days"]
        if mechanism in {"novelty_effect", "long_term_reversal"}:
            test = next(r for r in rows if r["segment"] == "all" and r["variant"] == "test")
            significant = float(test["revenue_p_value"]) <= contract["stats"]["alpha"]
            temporal[f"{mechanism}/rows={len(rows)}/significant={significant}"] += 1
        if mechanism == "srm":
            a, b = (int(r["n_users"]) for r in rows if r["segment"] == "all")
            exact = math.erfc(abs(a - b) / math.sqrt(2 * (a + b)))
            checks["srm_clipped_to_floor"] += exact < 1e-12 and "p=1.00e-12" in notes
    return dict(cases=len(labels), mechanisms=len(matched),
                zero_match_mechanisms=sum(n == 0 for n in matched.values()),
                files_sha256=digest.hexdigest(), rule_by_reference=matrix, counts=checks,
                temporal=temporal, literal_notes=literal,
                six_hint_families=sum(literal[k] for k in HINTS),
                incomplete=len(incomplete), missing_sets=gaps, gap_outcomes=outcomes,
                incomplete_cases=incomplete)


def direction_probe(policy):
    """Exercise the launch threshold in memory. These are hypothetical inputs."""
    folder = BASE / "cases_mvp_v2/case_025"
    contract = json.loads((folder / "contract.json").read_text())
    # Keep only observed CTR, so missing contract evidence cannot explain the probe.
    contract["guardrails"] = [g for g in contract["guardrails"] if g["name"] == "ctr"]
    with (folder / "data.csv").open(newline="") as f:
        control, test = csv.DictReader(f)
    original = predict(contract, [control, test], policy)
    effect = -float(test["revenue_effect_relative"])
    revenue = float(control["revenue"]) / int(control["n_users"]) * int(test["n_users"]) * (1 + effect)
    changed = dict(test, revenue=str(revenue), revenue_effect_relative=str(effect),
                   cpm=str(revenue * 1000 / int(test["shows"])))
    return {"positive": original, "negative": predict(contract, [control, changed], policy)}


def main():
    policy = json.loads((AGENTS / "policy.json").read_text())
    results = {}
    for name, suffix in [("cases_mvp_v2", "660"), ("cases_auto", "100"), ("cases_trainer", "trainer")]:
        results[name] = evaluate(BASE / name, REPO / "docs/data" / f"corpus_{suffix}.json", policy)
    pool = json.loads((REPO / "docs/data/trainer_pool.json").read_text())["cases"]
    results["trainer_pool"] = dict(
        size=len(pool), ship=sum(i["expected"] == "ship" for i in pool),
        incomplete=sum(i["case_id"] in results[i["corpus"]]["incomplete_cases"] for i in pool),
        incomplete_ship=sum(i["expected"] == "ship" and
                            i["case_id"] in results[i["corpus"]]["incomplete_cases"] for i in pool))
    results["hypothetical_direction_probe"] = direction_probe(policy)
    print(json.dumps(results, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
