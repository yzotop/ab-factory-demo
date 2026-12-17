"""Conservative Russian clause parser. Never looks at experiment data or labels."""

import re
from decimal import Decimal

# Keep decimal points, decimal commas and the first dot in п. п. intact.
BOUNDARY = re.compile(r"[\n;]+|(?<=[!?])\s+|\.(?!\d|\s*[пП]\.)|,(?!\d)")
NUM = r"[+−-]?\s*\d{1,10}(?:[.,]\d{1,2})?"
METRIC = r"выручка на (?:одного )?пользователя|arpu|(?:общая |суммарная )?выручка|ctr|кликабельность"
UP = r"вырос(?:ла)?|увеличил(?:ась|ся)|повысил(?:ась|ся)|рост"
DOWN = r"упал(?:а)?|снизил(?:ась|ся)|уменьшил(?:ась|ся)|снижение"
EFFECT = re.compile(
    rf"({METRIC})\s*(?:(?:({UP}|{DOWN})|изменилась|изменился)\s*(?:на\s*)?|[:=]\s*|(?=[+−-]))"
    rf"({NUM})\s*(%|процент(?:а|ов)?|п\.?\s*п\.?|процентн(?:ых|ого) пункт(?:а|ов))"
)
P_VALUE = re.compile(r"(?:p(?:-value)?|пи-значение)\s*(=|<|>|≤|≥|<=|>=)\s*(\d{1,10}(?:[.,]\d{1,20})?)")
SINGLE = re.compile(r"(dau|ctr|retention|ltv|fillrate) (в норме|в пределах нормы|прош[её]л проверку|"
                    r"не прош[её]л проверку|нарушает порог|выходит за пределы нормы)")
ROLLOUT = re.compile(
    r"(?:(?:рекомендую|предлагаю|можно|нужно|стоит) )?"
    r"(?:раскатить|выкатить|запустить|внедрить|распространить)"
    r"(?: изменение| вариант| фичу| новую версию| тестовый вариант)?"
    r"( на всю аудиторию| на всех(?: пользователей)?| для всех(?: пользователей)?| на 100% трафика"
    r"| в тестируемом сегменте| в изученной группе)?"
)


def parse_clause(text):
    s = " ".join(text.casefold().split()).strip(".! ")
    if not s or "?" in s:
        return None
    match = EFFECT.fullmatch(s)
    if match:
        term, verb, raw, unit = match.groups()
        raw = raw.replace("−", "-").replace(" ", "").replace(",", ".")
        value = Decimal(raw)
        if verb and re.fullmatch(DOWN, verb):
            if raw.startswith("+"):
                return None
            value = -abs(value)
        elif verb and value < 0:
            return None
        metric = "ctr" if term in ("ctr", "кликабельность") else "revenue"
        if unit not in ("%", "процент", "процента", "процентов"):
            unit = "percentage_points"
        elif term == "выручка":
            unit = "unspecified"
        elif term in ("общая выручка", "суммарная выручка"):
            unit = "total_pct"
        else:
            unit = "relative_pct"
        return dict(kind="effect", metric=metric, value=str(value), unit=unit)
    match = P_VALUE.fullmatch(s)
    if match:
        value = match[2].replace(",", ".")
        if Decimal(value) > 1:
            return None
        return dict(kind="p_value", operator=match[1], value=value)
    match = re.fullmatch(r"(?:результат|эффект|рост|разница|изменение) статистически "
                         r"(не ?)?значим(?:ый|а|ая|о|ое)?", s)
    if match:
        return dict(kind="significance", basis="reported", value=not match[1])
    if re.fullmatch(r"(?:мы )?(?:независимо )?пересчитали (?:значимость|p-value)", s):
        return dict(kind="significance", basis="recomputed", value=True)
    if re.fullmatch(r"(?:все )?(?:защитные метрики|ограничения|гарды|guardrails) "
                    r"(?:соблюдены|в норме|в порядке|прошли проверку|не нарушены)", s):
        return dict(kind="guardrails", value=True)
    if re.fullmatch(r"(?:не все защитные метрики (?:соблюдены|в норме)|"
                    r"есть нарушения защитных метрик|нарушен порог защитной метрики)", s):
        return dict(kind="guardrails", value=False)
    match = SINGLE.fullmatch(s)
    if match:
        return dict(kind="guardrail", metric=match[1],
                    value=not match[2].startswith(("не ", "нарушает", "выходит")))
    match = re.fullmatch(r"(?:эффект|рост|результат) (не ?)?(?:устойчив(?:ый)?|стабилен|сохраняется)", s)
    if match:
        return dict(kind="sustained", value=not match[1])
    match = ROLLOUT.fullmatch(s)
    if match:
        broad = match[1] and match[1] not in (" в тестируемом сегменте", " в изученной группе")
        return dict(kind="rollout", population="all" if broad else "tested", value=True)
    if s in ("критерии запуска не выполнены", "условия запуска не соблюдены"):
        return dict(kind="rollout", value=False)
    return None


def extract(text):
    """Preserve exact Python character spans and expose every unsupported clause."""
    if not text.strip() or len(text) > 16000:
        raise ValueError("Нужна непустая записка до 16 000 символов.")
    fragments = []

    def add(start, end):
        part = text[start:end]
        start += len(part) - len(part.lstrip())
        end = start + len(part.strip())
        quote = text[start:end]
        if not quote:
            return
        claim = parse_clause(quote)
        if claim is None:
            for boundary in re.finditer(r"\s+(?:и|но|однако)\s+", quote, re.I):
                if parse_clause(quote[:boundary.start()]) and parse_clause(quote[boundary.end():]):
                    add(start, start + boundary.start())
                    add(start + boundary.end(), end)
                    return
        fragments.append(dict(start=start, end=end, quote=quote, claim=claim))

    start = 0
    for match in BOUNDARY.finditer(text):
        if match[0] == ",":
            condition = r"\b(?:если|когда|при условии)\b"
            if (re.search(condition, text[start:match.start()], re.I)
                    or re.match(r"\s*" + condition, text[match.end():], re.I)):
                continue
        add(start, match.start())
        start = match.end()
    add(start, len(text))
    if not fragments or len(fragments) > 100:
        raise ValueError("Укажите от 1 до 100 фрагментов текста.")
    return fragments
