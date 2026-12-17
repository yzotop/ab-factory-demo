"""Keep the author's assertions separate from independently computed evidence."""

import hashlib
import operator
from collections import Counter

from evidence.reviewer import (CLARIFY, CONTRADICTED, INSUFFICIENT, OUTSIDE, SUPPORTED,
                               assess, effect, period_facts, primary_change, valid_window)
from integrity_v2.review import number
from .extract import extract
from .context import contextual_extract, rollout_source_ok

LABELS = {SUPPORTED: "Подтверждено", CONTRADICTED: "Противоречит данным",
          CLARIFY: "Нужно уточнение", OUTSIDE: "За границами эксперимента",
          INSUFFICIENT: "Мало данных", "unparsed": "Проверить вручную"}
METRICS = {"ctr": "CTR", "dau": "DAU", "revenue": "Выручка на пользователя",
           "ltv": "LTV", "retention": "Удержание", "fillrate": "Доля заполнения",
           "shows": "Показы на пользователя"}
OPS = {"=": operator.eq, "<": operator.lt, ">": operator.gt, "<=": operator.le,
       "≤": operator.le, ">=": operator.ge, "≥": operator.ge}
GATES = {"pass": "порог соблюдён", "breach": "нарушен порог"}


def pct(value, pp=False, signed=True):
    rounded = float(round(value, 2))
    number_text = f"{rounded:+.2f}" if signed else f"{rounded:.2f}"
    return number_text.replace(".", ",") + (" п. п." if pp else "%")


def metric_name(name, unit="relative_pct"):
    if unit == "total_pct":
        return {"revenue": "Суммарная выручка", "shows": "Всего показов"}.get(name, name)
    return METRICS.get(name, name)


def describe_guard(name, item):
    label = metric_name(name)
    if item.get("issues"):
        arms = ["контрольной" if a == "control" else "тестовой" for a in item["issues"]]
        group = "обеих группах" if len(arms) == 2 else arms[0] + " группе"
        if set(item["issues"].values()) <= {"missing_column", "missing", "missing_value"}:
            return f"Данных по {label} нет в {group}."
        return f"Проверьте значения и знаменатели для {label} в {group}."
    if item["status"] == "unknown":
        if item["reason"] in {"invalid_effect", "conflicting_effect"}:
            return f"{label} — сверьте заявленный эффект с данными групп."
        return f"{label} — уточните границы допустимого изменения."
    bounds = [word + pct(item[key] * 100) for key, word in (("lower", "от "), ("upper", "до "))
              if item[key] is not None]
    return (f"{label} — {GATES[item['status']]} "
            f"(по таблице {pct(100 * item['relative_change'])}, допустимо {' '.join(bounds)}).")


def conclusion(status, explanation, refs=()):
    return dict(status=status, label=LABELS[status], explanation=explanation, evidence=list(refs))


def check_effect(claim, contract, facts):
    metric, unit = claim["metric"], claim["unit"]
    source = "/contract/primary_metric"
    if metric != contract["primary_metric"]["name"]:
        if metric not in facts["result"]["guardrails"]:
            return conclusion(OUTSIDE, "В контракте нет этой метрики.", [source, "/contract/guardrails"])
        source = "/contract/guardrails"
    refs = [source, *facts["refs"]]
    arms = facts["control"], facts["treatment"]
    if unit == "unspecified":
        message = "Уточните, идёт ли речь о сумме или выручке на пользователя."
        for kind in ("relative_pct", "total_pct"):
            try:
                message += f" {metric_name(metric, kind)} {pct(primary_change(*arms, metric, kind))}."
            except ValueError:
                continue
        return conclusion(CLARIFY, message, refs)
    result = effect(claim, metric, *arms, refs)
    if result.status == OUTSIDE:
        reason = "Выбранная единица измерения неприменима к этой метрике."
    elif result.status == INSUFFICIENT:
        if "Rounding" in result.reason:
            reason = "Расхождение объяснимо округлением CTR. Нужны клики и показы по группам."
        else:
            reason = "Для пересчёта нужны значения обеих групп и корректные знаменатели."
    else:
        raw = primary_change(*arms, metric, unit)
        reason = f"{metric_name(metric, unit)} {pct(raw, unit == 'percentage_points')} по таблице."
    return conclusion(result.status, reason, refs)


def checks(packet, arm):
    contract = packet["contract"]
    primary = contract["primary_metric"]["name"]
    claims = [dict(id=k, kind=k, value=True) for k in ("guardrails", "sustained", "rollout")]
    claims.append(dict(id="significance", kind="significance", basis="reported", value=True))
    verified = assess(packet, dict(variant=arm, metric=primary, claims=claims))
    first = period_facts(contract, packet["rows"], arm, "/rows")
    return verified, first


def check_fragment(claim, packet, facts, results, duration):
    if claim is None:
        return conclusion("unparsed", "Нет однозначного разбора. Фрагмент не вошёл в исправленную записку.")
    kind = claim["kind"]
    contract = packet["contract"]
    metric = contract["primary_metric"]["name"]
    if kind == "effect":
        return check_effect(claim, contract, facts)
    if claim.get("population") == "all":
        return conclusion(OUTSIDE, "Нет данных о переносимости результата на всю аудиторию.",
                          ["/contract/unit", "/contract/variants"])
    if kind in ("p_value", "significance"):
        refs = results["significance"]["evidence"]
        if claim.get("basis") == "recomputed":
            return conclusion(INSUFFICIENT, "Для независимой проверки нужны данные о дисперсии.", refs)
        secondary = claim.get("metric", metric) != metric
        if secondary:
            metric = claim["metric"]
            refs = ["/contract/guardrails", *facts["refs"]]
            if metric not in facts["result"]["guardrails"]:
                return conclusion(OUTSIDE, "Метрика не указана в контракте.", refs)
            if kind == "significance":
                return conclusion(INSUFFICIENT, "Для защитной метрики нужен отдельный критерий значимости.", refs)
        raw = facts["treatment"].get(metric + "_p_value")
        try:
            p = number(raw)
            if not 0 <= p <= 1:
                raise ValueError
        except ValueError:
            return conclusion(INSUFFICIENT, "Нет корректного p-значения.", refs)
        role = "защитной" if secondary else "основной"
        reason = f"По {role} метрике ({metric_name(metric)}) p = {raw}".replace(".", ",")
        if kind == "p_value":
            agrees = OPS[claim["operator"]](p, number(claim["value"]))
            return conclusion(SUPPORTED if agrees else CONTRADICTED, reason + ".", refs)
        if results["significance"]["status"] == INSUFFICIENT:
            return conclusion(INSUFFICIENT, reason + ". Нужен корректный уровень значимости.", refs)
        reason += ", α = " + str(contract["stats"].get("alpha")).replace(".", ",")
        reason += ". Проверено сравнение с порогом. Сам тест не пересчитывался."
    guards = facts["result"]["guardrails"]
    if kind == "guardrail":
        name = claim["metric"]
        refs = results["guardrails"]["evidence"]
        if name not in guards:
            return conclusion(OUTSIDE, "Метрика не указана среди защитных.", refs)
        gate = guards[name]["status"]
        status = INSUFFICIENT if gate == "unknown" else (
            SUPPORTED if (gate == "pass") == claim["value"] else CONTRADICTED)
        return conclusion(status, describe_guard(name, guards[name]), refs)
    result = results[kind]
    status = result["status"]
    if kind == "guardrails":
        reason = " ".join(describe_guard(k, v) for k, v in guards.items())
    if kind in ("sustained", "rollout"):
        if not valid_window(contract):
            reason = "Даты и длительность в контракте расходятся."
        elif status == CLARIFY:
            reason = "Команде нужно определить, сколько периодов должен сохраняться рост."
        elif kind == "sustained":
            reason = {SUPPORTED: "Рост достиг практического порога в каждом периоде.",
                      INSUFFICIENT: "Не хватает наблюдений для проверки устойчивости.",
                      CONTRADICTED: "Хотя бы в одном периоде нет требуемого роста."}[status]
        else:
            reason = {SUPPORTED: "В изученной группе выполнены численные критерии запуска.",
                      INSUFFICIENT: "Не все необходимые условия запуска проверены.",
                      CONTRADICTED: "Нарушено хотя бы одно обязательное условие запуска."}[status]
        if duration:
            reason += " " + duration
    if not claim["value"]:
        status = {SUPPORTED: CONTRADICTED, CONTRADICTED: SUPPORTED}.get(status, status)
    return conclusion(status, reason, result["evidence"])


def trajectory(packet, verified, facts):
    """Show the actual sequence behind persistence and reversal in short examples."""
    count = verified["required_periods"]
    if not count or count > 8 or not valid_window(packet["contract"]) or not packet.get("followup"):
        return ""
    changes = [facts["delta"]]
    for i in range(2, count + 1):
        period = packet["followup"].get(str(i))
        if not period:
            changes.append(None)
            continue
        data = period_facts(packet["contract"], period["rows"], verified["variant"], f"/followup/{i}/rows")
        changes.append(data["delta"])
    values = [pct(d * 100) if d is not None else "нет данных" for d in changes]
    return "Изменение основной метрики по периодам — " + " → ".join(values) + "."


def rewrite(packet, verified, facts, series):
    """Compose only from the packet, even if every sentence in the memo was wrong."""
    results = verified["findings"]
    metric = verified["metric"]
    days = verified["period_days"]
    text = []
    if facts["delta"] is not None:
        change = facts["delta"] * 100
        if metric == "revenue" and round(change, 2):
            verb = "выросла" if change > 0 else "снизилась"
            period = "первую неделю" if days == 7 else f"первый период ({days} дн.)"
            text.append(f"За {period} выручка на пользователя {verb} на "
                        f"{pct(abs(change), signed=False)} относительно контроля.")
        else:
            text.append(f"{metric_name(metric)} за первый период ({days} дн.) "
                        f"{pct(change)} относительно контроля по таблице.")
    else:
        text.append("Изменение основной метрики нельзя пересчитать.")
    sig = results["significance"]["status"]
    if sig != INSUFFICIENT:
        p = str(facts["treatment"][metric + "_p_value"]).replace(".", ",")
        alpha = str(packet["contract"]["stats"]["alpha"]).replace(".", ",")
        text.append(f"По таблице p = {p} при α = {alpha}.")
    else:
        text.append("Значимость основной метрики проверить нельзя.")
    guards = facts["result"]["guardrails"]
    text.extend(describe_guard(k, v) for k, v in guards.items())
    trend = results["sustained"]["status"]
    action = results["rollout"]["status"]
    count = verified["required_periods"]
    if series:
        text.append(series)
    if trend == SUPPORTED:
        text.append(f"Порог роста достигнут в каждом из {count} периодов.")
    elif trend == CONTRADICTED:
        text.append("Хотя бы в одном периоде рост не достиг требуемого уровня.")
    else:
        text.append("Устойчивость эффекта установить нельзя.")
    steps = []
    if action == CONTRADICTED:
        steps.append("Отложить запуск и разобрать невыполненные условия.")
    elif action == SUPPORTED:
        steps.append("Передать на проверку дизайна и границ применимости перед запуском.")
    else:
        steps.append("Отложить решение о запуске.")
    missing = [metric_name(k) for k, v in guards.items() if v.get("issues")]
    if missing:
        steps.append("Запросить " + ", ".join(missing) + " по группам.")
    if not valid_window(packet["contract"]):
        steps.append("Согласовать даты и длительность эксперимента.")
    elif not count:
        steps.append("Уточнить требуемый горизонт наблюдения.")
    else:
        gaps = [str(i) for i in range(2, count + 1) if str(i) not in packet.get("followup", {})]
        if days == 7 and gaps == ["2", "3", "4"]:
            steps.append("Получить результаты ещё за три недели с разбивкой по неделям.")
        elif gaps:
            noun = "период" if len(gaps) == 1 else "периоды"
            steps.append(f"Получить данные за {noun} {', '.join(gaps)} (по {days} дн.).")
    if packet["contract"]["stats"].get("method") != "delta":
        steps.append("Проверить единицу статистического анализа.")
    if action == INSUFFICIENT and len(steps) == 1:
        steps.append("Сверить полноту измерений и расчётов в каждом периоде.")
    return " ".join(text), " ".join(steps)


def review_text(packet, text, variant=None, *, legacy=False):
    fragments = extract(text) if legacy else contextual_extract(text, packet["contract"]["primary_metric"]["name"])
    treatments = [v for v in packet["contract"]["variants"] if v != "control"]
    if not variant:
        if len(treatments) != 1:
            raise ValueError("Укажите один вариант для проверки.")
        variant = treatments[0]
    verified, facts = checks(packet, variant)
    results = verified["findings"]
    count, days = verified["required_periods"], verified["period_days"]
    duration = f"Горизонт проверки — {count} × {days} дн." if count else ""
    series = trajectory(packet, verified, facts)
    if series:
        duration += " " + series
    for item in fragments:
        claim = item["claim"]
        if not legacy and claim and claim["kind"] == "rollout" and not rollout_source_ok(text, item):
            item.update(claim=None, context_reason="Проверьте авторство, условия и аудиторию рекомендации.")
        if "context_reason" in item:
            item.update(conclusion("unparsed", item["context_reason"]))
        else:
            item.update(check_fragment(claim, packet, facts, results, duration))
    revised, next_step = rewrite(packet, verified, facts, series)
    return dict(version=1, packet_sha256=verified["packet_sha256"],
                text_sha256=hashlib.sha256(text.encode()).hexdigest(), variant=variant,
                counts=dict(Counter(item["status"] for item in fragments)), findings=fragments,
                revised_memo=revised, next_step=next_step,
                evidence_requests=verified["evidence_requests"],
                rollout_check=results["rollout"], period_days=days, required_periods=count)
