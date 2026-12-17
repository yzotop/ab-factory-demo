"""Build the v2 evidence report independently of the v1 decision agent."""

import json
import sys
from collections import Counter

from tools.check_coverage import BASE
from .pairs import ARTIFACTS, SOURCE, build, digest, encode
from .review import load_case, review


def historical():
    by_corpus = {}
    unknown_cases = {}
    for corpus in ("cases_mvp_v2", "cases_auto", "cases_trainer"):
        gates, metrics, screens = Counter(), Counter(), Counter()
        for folder in sorted((BASE / corpus).glob("case_*")):
            result = review(*load_case(folder))["test"]
            gates[result["gate"]] += 1
            screens[result["screen"]] += 1
            missing = []
            for name, guard in result["guardrails"].items():
                metrics[guard["status"]] += 1
                if guard["status"] == "unknown":
                    missing.append(name)
            if missing and corpus == SOURCE.name:
                unknown_cases[folder.name] = dict(unknown=sorted(missing), gate=result["gate"])
        by_corpus[corpus] = dict(cases=gates.total(), metrics=metrics, gates=gates, screens=screens)
    # Outcome comparisons are post hoc. They never enter review() or the pair generator.
    index = BASE.parents[1] / "docs/data/corpus_660.json"
    old = {r["case_id"]: r["decision"] for r in json.loads(index.read_text(encoding="utf-8"))}
    previous = Counter((old[cid] + "/" + v["gate"]) for cid, v in unknown_cases.items())
    return by_corpus, previous, unknown_cases


def compare_legacy(packets, results):
    """Re-run the historical policy on exactly the same blind input view."""
    agents = BASE.parents[1] / "41_agents" / "ab_factory"
    sys.path.insert(0, str(agents))
    try:
        import decision_agent as legacy
    finally:
        sys.path.pop(0)
    policy = legacy._load_policy(agents / "policy.json")
    comparison = Counter()
    for key, packet in packets.items():
        contract, rows = packet["contract"], packet["rows"]
        signals = legacy._extract_signals(contract, rows, policy)
        decision, _ = legacy._make_decision(signals, contract, policy)
        comparison[decision + "/" + results[key]["screen"]] += 1
    return comparison


def score(packets, pairs):
    results = {key: review(**packet)["test"] for key, packet in packets.items()}
    transitions, counts, splits = Counter(), Counter(), Counter()
    matched = 0
    for group in pairs:
        metric = group["metric"]
        counts[metric] += 1
        splits[group["split"]] += 1
        base = results[group["complete"]]
        for role, target in (("masked", "unknown"), ("breached", "breach")):
            other = results[group[role]]
            if (base["guardrails"][metric]["status"] == "pass"
                    and other["guardrails"][metric]["status"] == target):
                matched += 1
            transitions[f"{role}/{base['gate']}/{other['gate']}"] += 1
    return dict(parents=len({p["parent"] for p in pairs}), packets=len(packets),
                groups=len(pairs), comparisons=2 * len(pairs), matched_target_transitions=matched,
                groups_by_metric=counts, groups_by_split=splits, gate_transitions=transitions,
                packet_screens=Counter(r["screen"] for r in results.values()),
                legacy_decision_by_screen=compare_legacy(packets, results),
                packet_set_sha256=digest(packets), manifest_sha256=digest(pairs))


def artifacts():
    packets, pairs = build()
    corpora, previous, unknown = historical()
    summary = dict(version=2, source="9bc061a1c676453ef7c5d83d404ac42d0b6161da",
                   historical=corpora, previous_decision_by_gate_on_incomplete=previous,
                   interventions=score(packets, pairs))
    return {
        "packets.jsonl": "".join(encode(dict(id=k, **packets[k])) + "\n" for k in sorted(packets)),
        "manifest.jsonl": "".join(encode(group) + "\n" for group in pairs),
        "incomplete.json": json.dumps(unknown, indent=2, sort_keys=True) + "\n",
        "summary.json": json.dumps(summary, indent=2, sort_keys=True) + "\n",
    }


def verify():
    for name, expected in artifacts().items():
        if (ARTIFACTS / name).read_text(encoding="utf-8") != expected:
            raise ValueError(f"v2 artifact differs: {name}")


def show_pair(parent, metric):
    packets, groups = build()
    for group in groups:
        if group["parent"] == parent and group["metric"] == metric:
            comparison = {}
            for role in ("complete", "masked", "breached"):
                packet = packets[group[role]]
                result = review(**packet)["test"]
                comparison[role] = dict(
                    values={r["variant"]: r.get(metric) for r in packet["rows"]},
                    status=result["guardrails"][metric]["status"],
                    gate=result["gate"], screen=result["screen"])
            return comparison
    raise ValueError(f"no group for {parent}/{metric}")
