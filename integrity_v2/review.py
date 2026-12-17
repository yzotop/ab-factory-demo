"""Assess each treatment against control on the aggregate (all) rows."""

import csv
import json
from decimal import Decimal, InvalidOperation
from fractions import Fraction

from tools.check_coverage import names


def number(raw):
    """Read CSV or JSON numbers without floating-point threshold drift."""
    if raw is None or not str(raw).strip():
        raise ValueError("missing_value")
    try:
        value = Decimal(str(raw))
    except InvalidOperation:
        raise ValueError("invalid_number") from None
    if not value.is_finite() or not -100 <= value.adjusted() <= 100:
        raise ValueError("invalid_number")
    return Fraction(value)


def load_case(folder):
    contract = json.loads((folder / "contract.json").read_text(encoding="utf-8"))
    if contract["case_id"] != folder.name:
        raise ValueError("contract case_id differs from directory")
    with (folder / "data.csv").open(encoding="utf-8-sig", newline="") as src:
        reader = csv.DictReader(src, strict=True)
        headers = names(reader.fieldnames, "headers")
        if not {"case_id", "segment", "variant"} <= set(headers):
            raise ValueError("missing row identifiers")
        rows = list(reader)
    for row in rows:
        if None in row or None in row.values() or row.pop("case_id") != folder.name:
            raise ValueError("invalid CSV width or case_id")
    return contract, rows


def measurement(row, metric):
    state = row.get(metric + "_state", "observed")
    if state in ("immature", "missing"):
        raise ValueError(state)
    if state != "observed":
        raise ValueError("invalid_state")
    if metric not in row:
        raise ValueError("missing_column")
    value = number(row[metric])
    if value < 0 or (metric in {"ctr", "fillrate", "retention"} and value > 1):
        raise ValueError("out_of_range")
    if metric == "dau" and row.get("n_users") is not None and value > number(row["n_users"]):
        raise ValueError("out_of_range")
    if metric in {"revenue", "shows"}:
        n = number(row.get("n_users"))
        if n <= 0 or n.denominator != 1:
            raise ValueError("invalid_sample")
        return value / n
    return value


def change(control, treatment, metric):
    values = []
    errors = {}
    for row in (control, treatment):
        try:
            values.append(measurement(row, metric))
        except ValueError as exc:
            errors[row["variant"]] = str(exc)
    if errors:
        return None, errors
    if values[0] == 0:
        return None, {"control": "zero_baseline"}
    return values[1] / values[0] - 1, {}


def limits(spec):
    # The maximum allowed change is inclusive. Neutral can have either or both bounds.
    direction = spec.get("direction")
    drop, rise = spec.get("max_drop_relative"), spec.get("max_rise_relative")
    if (direction not in {"up", "down", "neutral"} or (drop is None and rise is None)
            or (direction == "up" and drop is None) or (direction == "down" and rise is None)):
        raise ValueError("missing_or_incompatible_limit")
    low = -number(drop) if drop is not None else None
    high = number(rise) if rise is not None else None
    if (low is not None and not -1 <= low <= 0) or (high is not None and high < 0):
        raise ValueError("invalid_limit")
    return low, high


def guardrail(spec, control, treatment):
    metric = spec["name"]
    delta, errors = change(control, treatment, metric)
    if errors:
        return dict(status="unknown", reason="unavailable_measurement", issues=errors)
    try:
        low, high = limits(spec)
    except ValueError as exc:
        return dict(status="unknown", reason=str(exc))

    def outside(value):
        return (low is not None and value < low) or (high is not None and value > high)

    result = dict(relative_change=float(delta), lower=float(low) if low is not None else None,
                  upper=float(high) if high is not None else None)
    reported = treatment.get(metric + "_effect_relative")
    if reported is not None and str(reported).strip():
        try:
            if outside(number(reported)) != outside(delta):
                return dict(result, status="unknown", reason="conflicting_effect")
        except ValueError:
            return dict(result, status="unknown", reason="invalid_effect")
    if outside(delta):
        return dict(result, status="breach", reason="outside_limit")
    return dict(result, status="pass", reason="within_limit")


def primary_signal(contract, control, treatment):
    """A separate, narrow screen using reported significance and a signed effect."""
    spec = contract["primary_metric"]
    metric = spec["name"]
    raw, errors = change(control, treatment, metric)
    if errors or spec.get("direction") not in ("up", "down"):
        return "unknown"
    try:
        for row in (control, treatment):
            sample = number(row.get("n_users"))
            if sample <= 0 or sample.denominator != 1:
                return "unknown"
        threshold = number(contract["decision_framework"]["practical_threshold_relative"])
        alpha = number(contract["stats"]["alpha"])
        p = number(treatment.get(metric + "_p_value"))
        effect = number(treatment.get(metric + "_effect_relative"))
    except (ValueError, KeyError, TypeError):
        return "unknown"
    if not (0 < alpha < 1 and 0 <= p <= 1 and threshold >= 0):
        return "unknown"
    if p > alpha:
        return "not_significant"
    sign = 1 if spec["direction"] == "up" else -1
    if effect * sign < 0 and raw * sign < 0:
        return "harm"
    if effect * sign <= 0 or raw * sign <= 0 or min(effect * sign, raw * sign) < threshold:
        return "no_confirmed_gain"
    return "gain"


def review(contract, rows):
    variants = names(contract["variants"], "variants")
    if "control" not in variants or len(variants) < 2:
        raise ValueError("expected control and treatments")
    specs = contract["guardrails"]
    if not isinstance(specs, list) or not specs:
        raise ValueError("no guardrails specified")
    names([contract["primary_metric"]["name"], *(s["name"] for s in specs)], "metrics")
    aggregate = {}
    for row in rows:
        if row["segment"] != "all":
            continue
        arm = row["variant"]
        if arm not in variants or arm in aggregate:
            raise ValueError(f"unexpected or duplicate all row: {arm}")
        aggregate[arm] = row
    if set(aggregate) != set(variants):
        raise ValueError("missing aggregate row")

    control = aggregate["control"]
    results = {}
    for arm in variants:
        if arm == "control":
            continue
        treatment = aggregate[arm]
        metrics = {s["name"]: guardrail(s, control, treatment) for s in specs}
        statuses = {result["status"] for result in metrics.values()}
        gate = next(s for s in ("breach", "unknown", "pass") if s in statuses)
        primary = primary_signal(contract, control, treatment)
        if gate == "breach" or primary == "harm":
            screen = "block"
        elif gate == "pass" and primary == "gain":
            screen = "eligible"
        else:
            screen = "hold"
        results[arm] = dict(guardrails=metrics, gate=gate, primary=primary, screen=screen)
    return results
