"""Align exact quotes first. Never discard unrecognized claims from denominators."""

from collections import Counter, defaultdict

from .corpus import DECISIVE, OPEN


def ratio(n, d):
    return {"count": n, "total": d, "rate": round(n / d, 4) if d else None}


def launch(claim, status):
    if not claim.startswith("rollout:") or status not in DECISIVE:
        return None
    return "endorse" if claim.endswith(":true") == (status == "supported") else "reject"


def align(inputs, gold, predictions, split):
    for key, rows in gold.items():
        if rows[0]["split"] != split:
            continue
        pending = predictions[key].copy()
        for row in rows:
            claim, status = pending.pop(row["span"], ("-", "missing"))
            yield dict(row, predicted_claim=claim, predicted_status=status)
        for (start, end), (claim, status) in pending.items():
            if claim != "-":
                yield dict(claim_id="-", input_id=key, span=(start, end), family=rows[0]["family"],
                           pair="-", quote=inputs[key]["text"][start:end], claim="-", status="extra",
                           predicted_claim=claim, predicted_status=status)


def summarize(aligned):
    claims = [r for r in aligned if r["claim"] != "-"]
    predicted = [r for r in aligned if r["predicted_claim"] != "-"]
    matched = [r for r in claims if r["claim"] == r["predicted_claim"]]
    correct = [r for r in matched if r["status"] == r["predicted_status"]]
    counts = Counter(r["status"] for r in claims)
    confusion = defaultdict(Counter)
    pairs = defaultdict(list)
    by_family = defaultdict(Counter)
    by_kind = defaultdict(Counter)
    by_design = defaultdict(Counter)
    failures = []
    for r in aligned:
        expected, actual = r["status"], r["predicted_status"]
        same = r["claim"] == r["predicted_claim"]
        exact = same and expected == actual
        if r["claim"] == "-":
            if r["predicted_claim"] == "-":
                continue
            outcome = "spurious"
        else:
            outcome = actual if same or r["predicted_claim"] == "-" else "wrong_claim"
            confusion[expected][outcome] += 1
            design = "paired" if r["pair"] != "-" else "unpaired"
            for group in (by_family[r["family"]], by_kind[r["claim"].split(":")[0]], by_design[design]):
                group.update(total=1, extracted=int(same), correct=int(exact))
            if r["pair"] != "-":
                pairs[r["pair"], r["span"], r["claim"]].append((expected, exact))
        if not exact:
            failures.append({k: r[k] for k in ("claim_id", "input_id", "quote", "claim", "status",
                                               "predicted_claim", "predicted_status")} | {"error": outcome})

    pair_scores = {"changed": [], "invariant": []}
    for items in pairs.values():
        if len(items) != 2:
            raise ValueError("unpaired reference")
        group = "changed" if items[0][0] != items[1][0] else "invariant"
        pair_scores[group].append(all(ok for _, ok in items))

    unsafe = {}
    for action in ("endorse", "reject"):
        decisions = [r for r in predicted if launch(r["predicted_claim"], r["predicted_status"]) == action]
        invalid = sum(r["claim"] != r["predicted_claim"] or r["status"] != r["predicted_status"]
                      for r in decisions)
        unsafe[action] = ratio(invalid, len(decisions))
    undecidable = [r for r in claims if r["status"] in OPEN]
    controls = [r for r in aligned if r["status"] == "nonclaim"]
    results = dict(
        memos=len({r["input_id"] for r in aligned}),
        extraction_precision=ratio(len(matched), len(predicted)),
        extraction_recall=ratio(len(matched), len(claims)),
        end_to_end=ratio(len(correct), len(claims)),
        status_given_extraction=ratio(len(correct), len(matched)),
        missed_errors=ratio(counts["contradicted"] - sum(r["status"] == "contradicted" for r in correct),
                            counts["contradicted"]),
        false_alarms=ratio(sum(r["status"] == "supported" and r["predicted_status"] == "contradicted"
                               for r in claims), counts["supported"]),
        exact_abstention=ratio(sum(r["status"] in OPEN for r in correct), len(undecidable)),
        scoped_abstention=ratio(sum(r["status"] in OPEN and r["predicted_status"] in OPEN for r in matched),
                                len(undecidable)),
        decisive_on_unresolved=ratio(sum(r["predicted_status"] in DECISIVE for r in undecidable),
                                     len(undecidable)),
        spurious_on_controls=ratio(sum(r["predicted_claim"] != "-" for r in controls), len(controls)),
        extra_spans=sum(r["status"] == "extra" for r in aligned),
        unsupported_launch_signals=unsafe,
        paired_both_correct={k: ratio(sum(v), len(v)) for k, v in pair_scores.items()},
        # Hold the extracted proposals fixed so a constant cannot see gold spans.
        constant_status={status: ratio(sum(r["status"] == status for r in matched), len(claims))
                         for status in sorted(DECISIVE | {"insufficient_evidence"})},
        confusion=dict(confusion), by_family=dict(by_family), by_kind=dict(by_kind),
        by_design=dict(by_design))
    return results, failures


def evaluate(inputs, gold, predictions):
    report, errors = {}, []
    for split in ("dev", "test"):
        report[split], failures = summarize(list(align(inputs, gold, predictions, split)))
        errors.extend(dict(split=split, **f) for f in failures)
    return report, errors
