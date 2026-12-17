"""Conservative discourse rules over original source spans, independent of numbers."""

import re

from .extract import extract, parse_clause

CORRECTION = re.compile(r"(?:поправка|исправление|уточнение|исправляю)\s*[:—-]\s*", re.I)
SPEECH = re.compile(r"\b(?:уберите|удалите|исключите|вычеркните|черновик|цитата|"
                    r"в старой версии|пример ошибочного вывода|не пишите|не включайте)\b", re.I)
CONDITION = re.compile(r"\b(?:если|при условии|когда|только после)\b", re.I)
METRICS = re.compile(r"\b(?:ctr|кликабельност\w*|arpu|выручк\w*|dau|ltv|retention|fillrate)\b", re.I)
DECISION = re.compile(r"(?:(?:мо[её] решение|моя рекомендация)\s*[—:-]\s*|предлагаю )?"
                      r"(?:включить|внедрить|запустить|раскатить)(?: вариант| изменение)?"
                      r"( на 100% аудитории| для всей аудитории| на всю аудиторию| в изученной группе)", re.I)


def suppress(item, reason):
    item.update(claim=None, context_reason=reason)


def metrics_in(text):
    names = set()
    for token in METRICS.findall(text.casefold()):
        if token.startswith("кликабельност"):
            token = "ctr"
        if token == "arpu" or token.startswith("выручк"):
            token = "revenue"
        names.add(token)
    return names


def bind_metric(item, previous, text, primary):
    claim = item["claim"]
    if not previous or not claim or claim["kind"] not in {"p_value", "significance"}:
        return
    if re.search(r"\n\s*\n", text[previous["end"]:item["start"]]):
        return
    names = metrics_in(previous["quote"])
    prior = previous["claim"]
    if prior and prior["kind"] == "p_value" and "metric" in prior:
        names.add(prior["metric"])
    if len(names) > 1:
        suppress(item, "Уточните метрику для статистической проверки.")
    elif names and "context_reason" not in previous:
        metric = names.pop()
        if metric == primary and claim["kind"] == "significance":
            return
        claim["metric"] = metric
        item["metric_source"] = previous["quote"]


def contextual_extract(text, primary):
    fragments = extract(text)
    previous = None
    for index, item in enumerate(fragments):
        quote = item["quote"]
        marker = CORRECTION.match(quote)
        if marker is None and previous and CORRECTION.fullmatch(previous["quote"]):
            # A correction header can occupy its own line.
            marker = CORRECTION.match(previous["quote"])
            previous = fragments[index - 2] if index >= 2 else None
            inline = False
        else:
            inline = True
        if inline and marker and marker.end() < len(quote):
            item["start"] += marker.end()
            item["quote"] = quote = quote[marker.end():]
            item["claim"] = parse_clause(quote)
        decision = DECISION.fullmatch(quote)
        if decision:
            audience = "tested" if decision[1].startswith(" в ") else "all"
            item["claim"] = dict(kind="rollout", population=audience, value=True)
        before = text[:item["start"]]
        prior = previous["quote"] if previous else ""
        quoted = (before.count("«") > before.count("»") or before.count('"') % 2
                  or before.count("“") > before.count("”"))
        if quoted or (SPEECH.search(prior) and not marker):
            suppress(item, "Цитата или фрагмент черновика. Не считаю его выводом автора.")
        elif CONDITION.search(prior) and not re.search(r"[.!?]", before[previous["end"]:]):
            suppress(item, "Условная формулировка. Нужна проверка условия.")
        else:
            bind_metric(item, previous, text, primary)
            if marker and previous and previous["claim"] and item["claim"]:
                old, new = previous["claim"], item["claim"]
                if (old["kind"], old.get("metric")) == (new["kind"], new.get("metric")):
                    suppress(previous, "Автор заменил этот вывод следующей формулировкой.")
        previous = item
    return fragments


def rollout_source_ok(text, item):
    """Independently veto a decision whose literal source cannot justify its scope."""
    start, end = item["start"], item["end"]
    raw = text[start:end]
    if raw != item["quote"] or "?" in raw or not 0 <= start < end <= len(text):
        return False
    positive = re.search(r"\b(?:включить|внедрить|запустить|раскатить|выкатить|распространить)\b", raw, re.I)
    negative = re.fullmatch(r"(?:критерии запуска не выполнены|условия запуска не соблюдены)[! ]*", raw, re.I)
    if item["claim"]["value"] and (not positive or re.search(r"\bне\b", raw, re.I)):
        return False
    if not item["claim"]["value"] and not negative:
        return False
    # Inspect the source sentence as a whole, including clauses split by the reader.
    sentence = re.split(r"[.!?]", text[:start])[-1] + raw + re.split(r"[.!?]", text[end:])[0]
    if CONDITION.search(sentence) or SPEECH.search(sentence) or re.search(r"\b(?:цитирует|писал|сказал)\b", sentence, re.I):
        return False
    broad = re.search(r"\b(?:все[хй]|всю|100%)", raw, re.I)
    return bool(broad) == (item["claim"].get("population") == "all")
