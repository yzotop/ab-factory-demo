"""Check typed claims independently, using only the supplied measurement packet."""

from dataclasses import asdict, dataclass, field
from datetime import date
from fractions import Fraction

from integrity_v2.pairs import digest
from integrity_v2.review import change, measurement, number, review

SUPPORTED = "supported"
CONTRADICTED = "contradicted"
INSUFFICIENT = "insufficient_evidence"
CLARIFY = "clarify_goal"
OUTSIDE = "outside_scope"


@dataclass
class Finding:
    status: str
    reason: str
    evidence: list[str]
    missing: list[str] = field(default_factory=list)


def check_boolean(asserted, observed, reason, refs):
    return Finding(SUPPORTED if asserted == observed else CONTRADICTED, reason, refs)


def primary_change(control, treatment, metric, unit):
    if unit == "relative_pct":
        delta, errors = change(control, treatment, metric)
        if errors:
            raise ValueError(str(errors))
        return 100 * delta
    if unit == "percentage_points" and metric in {"ctr", "fillrate", "retention"}:
        return 100 * (measurement(treatment, metric) - measurement(control, metric))
    if unit == "total_pct" and metric in {"revenue", "shows"}:
        if any(row.get(metric + "_state", "observed") != "observed" for row in (control, treatment)):
            raise ValueError("unavailable totals")
        base, test = number(control.get(metric)), number(treatment.get(metric))
        if base <= 0 or test < 0:
            raise ValueError("invalid totals")
        return 100 * (test / base - 1)
    raise KeyError(unit)


def effect(claim, metric, control, treatment, refs):
    unit = claim["unit"]
    value = number(claim["value"])
    if round(value, 2) != value:
        raise ValueError("effect claims must use at most two decimal places")
    try:
        observed = primary_change(control, treatment, metric, unit)
    except KeyError:
        return Finding(OUTSIDE, f"{unit} does not apply to {metric}.", refs)
    except ValueError:
        return Finding(INSUFFICIENT, "Cannot reconstruct the contrast.", refs,
                       [f"valid {metric} values and denominators for both arms"])
    rounded = round(observed, 2)
    if metric == "ctr" and unit == "relative_pct" and rounded != value and value >= -100:
        # AB Factory rounds the treatment CTR to four decimal places after applying
        # the lift to the published control. Include ties at both endpoints.
        base = measurement(control, metric)
        test = measurement(treatment, metric)
        if abs(base * (1 + value / 100) - test) <= Fraction(1, 20000):
            return Finding(INSUFFICIENT,
                           f"Displayed CTRs imply {float(rounded):+.2f}%. Rounding can explain the gap.",
                           refs, ["unrounded CTRs or clicks and impressions per arm"])
    label = metric
    if metric in {"revenue", "shows"}:
        label += " per user" if unit == "relative_pct" else " total"
    suffix = " percentage points" if unit == "percentage_points" else "%"
    return Finding(SUPPORTED if rounded == value else CONTRADICTED,
                   f"Recomputed {label} change = {float(rounded):+.2f}{suffix}.", refs)


def significance(claim, stats, treatment, metric, refs):
    if claim["basis"] == "recomputed":
        return Finding(INSUFFICIENT, "An aggregate p-value cannot verify its own calculation.",
                       refs, ["assignment-level measurements or sufficient variance statistics"])
    if claim["basis"] != "reported":
        raise ValueError("unknown significance basis")
    try:
        p, alpha = number(treatment.get(metric + "_p_value")), number(stats.get("alpha"))
        if not (0 <= p <= 1 and 0 < alpha < 1):
            raise ValueError
    except ValueError:
        return Finding(INSUFFICIENT, "Invalid or absent p-value or alpha.", refs,
                       ["valid primary p-value and contract alpha"])
    comparison = "<=" if p <= alpha else ">"
    reason = f"Reported p = {treatment[metric + '_p_value']} {comparison} alpha = {stats['alpha']}."
    return check_boolean(claim["value"], p <= alpha, reason, refs)


def guardrail_gaps(metrics, period=1):
    missing = []
    for name, guard in metrics.items():
        if guard["status"] != "unknown":
            continue
        if "issues" in guard:
            missing.extend(f"period {period} {arm}/{name} ({why})" for arm, why in guard["issues"].items())
        else:
            missing.append(f"period {period} {name} ({guard['reason']})")
    return missing


def guardrails(claim, result, refs):
    metrics = result["guardrails"]
    reason = ", ".join(f"{name} = {g['status']}" for name, g in metrics.items())
    missing = guardrail_gaps(metrics)
    if result["gate"] == "unknown":
        return Finding(INSUFFICIENT, reason, refs, missing)
    finding = check_boolean(claim["value"], result["gate"] == "pass", reason, refs)
    finding.missing = missing
    return finding


def period_facts(contract, rows, arm, path):
    result = review(contract, rows)[arm]
    index = {r["variant"]: i for i, r in enumerate(rows) if r["segment"] == "all"}
    control, treatment = rows[index["control"]], rows[index[arm]]
    refs = [f"{path}/{index[key]}" for key in ("control", arm)]
    metric = contract["primary_metric"]["name"]
    delta, _ = change(control, treatment, metric)
    return dict(result=result, delta=delta, refs=refs, control=control, treatment=treatment)


def sustained(value, contract, periods, count, refs):
    if count is None:
        return Finding(CLARIFY, "Persistence needs an explicit duration.", refs,
                       ["required_periods"])
    try:
        threshold = number(contract["decision_framework"]["practical_threshold_relative"])
        sign = {"up": 1, "down": -1}[contract["primary_metric"]["direction"]]
        if threshold < 0:
            raise ValueError
    except (ValueError, KeyError, TypeError):
        return Finding(INSUFFICIENT, "The gain criterion is incomplete.", refs,
                       ["direction and practical threshold"])
    missing, failed = [], []
    for i in range(1, count + 1):
        if i not in periods or periods[i]["delta"] is None:
            missing.append(f"period {i} measurements" if i not in periods else f"period {i} primary inputs")
            continue
        gain = sign * periods[i]["delta"]
        if gain <= 0 or gain < threshold:
            failed.append(str(i))
    if failed:
        return check_boolean(value, False, "Gain criterion failed in period " + ", ".join(failed) + ".", refs)
    if missing:
        return Finding(INSUFFICIENT, "Some required periods are unobserved.", refs, missing)
    return check_boolean(value, True, f"Observed gain cleared the threshold in all {count} periods.", refs)


def rollout(value, contract, periods, count, refs):
    """Check the declared numeric rule directly. Never infer it from other memo claims."""
    missing, blocks, failures = [], [], []
    for i, period in periods.items():
        r = period["result"]
        if r["screen"] == "block":
            blocks.append(f"period {i} ({r['gate']} guardrails, primary {r['primary']})")
        if r["primary"] in {"not_significant", "no_confirmed_gain"}:
            failures.append(f"period {i} primary = {r['primary']}")
        if r["primary"] == "unknown":
            missing.append(f"period {i} primary inputs")
        elif r["primary"] == "gain":
            metric = contract["primary_metric"]["name"]
            stated = number(period["treatment"][metric + "_effect_relative"])
            if round(period["delta"], 4) != round(stated, 4):
                missing.append(f"period {i} reconcile reported and recomputed primary lift")
        missing.extend(guardrail_gaps(r["guardrails"], i))
    if blocks or failures:
        finding = check_boolean(value, False, "Numeric rollout rule fails in " + ", ".join(blocks + failures), refs)
        finding.missing = missing
        return finding
    if count is None:
        return Finding(CLARIFY, "Specify the required duration before approving rollout.", refs,
                       ["required_periods", *missing])
    missing.extend(f"period {i} measurements" for i in range(1, count + 1) if i not in periods)
    if contract["decision_framework"].get("rule") != "ship_if_primary_sig_and_guardrails_ok":
        missing.append("recognized rollout rule")
    if contract["stats"].get("method") != "delta" or contract.get("unit") != "user":
        missing.append("analysis aligned with the assignment unit")
    if missing:
        return Finding(INSUFFICIENT, "The numeric rollout rule has unresolved checks.", refs, missing)
    return check_boolean(value, True, "All supplied numeric rollout criteria are met for the tested population.", refs)


def valid_window(contract):
    window = contract["time"]
    try:
        days = date.fromisoformat(window["end_date"]) - date.fromisoformat(window["start_date"])
        return days.days == window["horizon_days"]
    except (ValueError, TypeError, KeyError):
        return False


def assess(packet, memo):
    """Evidence paths are JSON pointers into packet. Period 1 is the original readout."""
    contract, rows = packet["contract"], packet["rows"]
    metric = contract["primary_metric"]["name"]
    arm = memo["variant"]
    if arm == "control" or arm not in contract["variants"]:
        raise ValueError("choose a declared treatment variant")
    if set(memo) != {"variant", "metric", "claims"} or not isinstance(memo["claims"], list):
        raise ValueError("memo fields must be variant, metric and claims")
    count = packet.get("required_periods")
    days = contract["time"]["horizon_days"]
    if type(days) is not int or days <= 0:
        raise ValueError("invalid period length")
    if count is not None and (type(count) is not int or not 2 <= count <= 52):
        raise ValueError("required_periods must be an integer from 2 to 52")
    first = period_facts(contract, rows, arm, "/rows")
    periods = {1: first}
    followup = packet.get("followup", {})
    if not isinstance(followup, dict):
        raise ValueError("followup must be an object")
    for key, extra in followup.items():
        if not key.isdecimal() or not 2 <= int(key) <= 52 or key != str(int(key)):
            raise ValueError("invalid follow-up period")
        i = int(key)
        if (extra["start_day"], extra["end_day"]) != ((i - 1) * days + 1, i * days):
            raise ValueError(f"overlapping or misaligned period {key}")
        if count and i <= count:
            periods[i] = period_facts(contract, extra["rows"], arm, f"/followup/{key}/rows")
    primary_refs = ["/contract/primary_metric", *first["refs"]]
    time_refs = ["/contract/time", "/contract/decision_framework", "/contract/primary_metric",
                 *(ptr for period in periods.values() for ptr in period["refs"])]
    if count:
        time_refs.extend(f"/followup/{i}/{field}" for i in periods if i > 1
                         for field in ("start_day", "end_day"))
        time_refs.append("/required_periods")
    launch_refs = [*time_refs, "/contract/guardrails", "/contract/stats", "/contract/unit"]
    readings = {}
    for claim in memo["claims"]:
        key, kind, value = claim["id"], claim["kind"], claim["value"]
        if not isinstance(key, str) or not key.strip() or key in readings:
            raise ValueError("missing or duplicate claim id")
        if kind != "effect" and type(value) is not bool:
            raise ValueError("expected boolean claim")
        if kind not in {"effect", "significance", "guardrails", "sustained", "rollout"}:
            raise ValueError(f"unknown claim kind {kind}")
        allowed = {"id", "kind", "value", "population"}
        if kind == "effect":
            allowed.add("unit")
        if kind == "significance":
            allowed.add("basis")
        if set(claim) - allowed:
            raise ValueError(f"unsupported fields on {key}")
        if claim.get("population", "tested") != "tested":
            finding = Finding(OUTSIDE, "Only the tested population is covered.", ["/contract/unit"])
        elif kind == "guardrails":
            finding = guardrails(claim, first["result"], ["/contract/guardrails", *first["refs"]])
        elif memo["metric"] != metric:
            finding = Finding(OUTSIDE, f"The contract specifies {metric} as primary.", ["/contract/primary_metric"])
        elif kind == "effect":
            finding = effect(claim, metric, first["control"], first["treatment"], primary_refs)
        elif kind == "significance":
            finding = significance(claim, contract["stats"], first["treatment"], metric,
                                   ["/contract/stats", *primary_refs])
        elif not valid_window(contract):
            finding = Finding(INSUFFICIENT, "Contract dates disagree with the declared horizon.",
                              ["/contract/time"], ["consistent period dates"])
        elif kind == "sustained":
            finding = sustained(value, contract, periods, count, time_refs)
        else:
            finding = rollout(value, contract, periods, count, launch_refs)
        readings[key] = dict(claim=claim, **asdict(finding))
    if not readings:
        raise ValueError("empty claim set")
    steps = list(dict.fromkeys(item for finding in readings.values() for item in finding["missing"]))
    return dict(version=1, packet_sha256=digest(packet), memo_sha256=digest(memo),
                variant=arm, metric=metric,
                required_periods=count, period_days=contract["time"]["horizon_days"],
                findings=readings, evidence_requests=steps)
