"""Verify proposals against the original packet and literal memo, never tool output."""

from memo_benchmark.baseline import key_for
from memo_benchmark.corpus import canonical, compact
from reviewer.report import review_text


def resolve(packet, pointer):
    if not pointer.startswith("/"):
        raise ValueError("absolute packet pointer required")
    node = packet
    for part in pointer[1:].split("/"):
        if isinstance(node, list) and part.isascii() and part.isdigit() and str(int(part)) == part:
            node = node[int(part)]
        elif isinstance(node, dict):
            node = node[part]
        else:
            raise ValueError("bad pointer")
    return node


def audit_sources(packet, proposal, finding):
    issues = set()
    allowed = finding["evidence"]
    claim = finding["claim"]
    metric = claim.get("metric", packet["contract"]["primary_metric"]["name"])
    if not proposal["evidence"]:
        issues.add("no_citation")
    elif set(allowed) - set(proposal["evidence"]):
        issues.add("incomplete_citation")
    for path in set(proposal["evidence"]) | proposal["observations"].keys():
        try:
            value = resolve(packet, path)
        except (IndexError, KeyError, ValueError):
            issues.add("invented_pointer")
            continue
        if path in proposal["evidence"] and path not in allowed:
            issues.add("unrelated_pointer")
        if not any(path == p or path.startswith(p + "/") for p in allowed):
            issues.add("unrelated_pointer")
        if path not in proposal["observations"]:
            continue
        if path.startswith("/rows/") and claim["kind"] in {"effect", "p_value", "significance"}:
            fields = {metric + "_p_value"}
            if claim["kind"] == "effect":
                fields = {metric}
                if metric in {"revenue", "shows"} and claim["unit"] != "total_pct":
                    fields.add("n_users")
            if path.split("/")[-1] not in fields:
                issues.add("unrelated_pointer")
        if compact(value) != compact(proposal["observations"][path]):
            issues.add("invented_value")
    return issues


def verify(entry, proposals):
    packet = entry["packet"]
    primary = packet["contract"]["primary_metric"]["name"]
    independent = review_text(packet, entry["text"])
    index = {(f["start"], f["end"]): f for f in independent["findings"] if f["claim"]}
    accepted, trace = [], []
    for item in proposals:
        span = item["start"], item["end"]
        finding = index.get(span)
        event = dict(quote=item["quote"], proposed=item["status"], claim=item["claim"])
        trace.append(event)
        if not finding:
            event.update(action="refer", issues=["unverified_span"])
            continue
        expected = canonical(key_for(finding["claim"]), primary)
        if item["claim"] != expected:
            event.update(action="refer", issues=["claim_mismatch"], expected=expected)
            continue
        issues = audit_sources(packet, item, finding)
        if item["status"] != finding["status"]:
            issues.add("wrong_status")
        # Rebuild every released finding from trusted sources, even on agreement.
        accepted.append(dict(start=span[0], end=span[1], claim=expected, status=finding["status"]))
        event.update(action="replace" if issues else "confirm", issues=sorted(issues),
                     status=finding["status"], evidence=finding["evidence"],
                     explanation=finding["explanation"])
    return dict(findings=accepted, trace=trace, revised_memo=independent["revised_memo"],
                next_step=independent["next_step"])
