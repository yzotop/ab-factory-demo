# AB Factory · Would you ship this A/B test?

[Try a case](https://yzotop.github.io/ab-factory-demo/) · [Browse 660 experiments](https://yzotop.github.io/ab-factory-demo/corpus.html) · [Read the decision rule](41_agents/ab_factory/decision_agent.py) · [На русском](#корпус)

Revenue per user is up **4.71%** with reported *p* = 0.0133. CTR clears its threshold. The contract also requires DAU, which is missing from the table. Would you roll out the new ad rotation?

<details>
<summary>Compare your answer with the rule and the reference decision</summary>

The rule says **ship**. The reference says **do not ship**. The [test ran for seven days](40_ab_factory/vk-style/cases_mvp_v2/case_025/contract.json). The rule skips missing DAU. The reference flags possible novelty but records `guardrails_ok: true`. We cannot verify that flag. Request DAU for both arms and a longer time series before rollout.

[Inspect the data](40_ab_factory/vk-style/cases_mvp_v2/case_025/data.csv) · [Read the rationale](40_ab_factory/vk-style/cases_mvp_v2/case_025/truth.json)

</details>

## What happened with a local model?

[Qwen CPU pilot](research/qwen-pilot/README.md) ran 60 local requests on 30 synthetic memos. All returned JSON, yet 40 copied the prompt example verbatim. Neither model mode earned an exact claim on the 68 test assertions. The context rules scored 55/68. [Replay the captures](research/qwen-pilot/reproduce.md) without downloading weights.

```sh
python3 -m llm_eval.pilot verify
```

## Can a controller catch fabricated evidence?

[Replay the offline pipeline](research/llm-eval-v1/README.md) on 30 synthetic memos. The scripted fault test catches 20 fabricated values and eight invented pointers. The separate CPU pilot above uses actual responses.

```sh
python3 -m llm_eval demo
python3 -m llm_eval verify
```

## What the rule missed

One deterministic rule matched all 100 introductory cases. On the broader set it matched **281 of 660** reference decisions. The most useful breakdown is what happened when the rule recommended a rollout.

| Reference decision | Of 361 proposed launches |
| --- | ---: |
| Ship | 10 |
| Investigate | 260 |
| Do not ship | 91 |

All cases are synthetic. The reference labels encode a decision policy. These counts measure agreement with that policy. They tell us neither how an LLM would perform nor what would happen in production.

An always-`investigate` baseline agrees with 397/660 labels. In 122 cases at least one contractual guardrail is absent from the CSV. These include **all ten** reference launches. Filtering to complete tables removes the entire positive class.

[Reproduce the coverage audit](research/coverage-v1/README.md) · [Reviewer design and four-week plan](research/coverage-v1/roadmap.md)

## Check a Russian meeting memo locally

[Experiment Reviewer](research/memo-v1/README.md) checks individual claims, shows supporting rows and drafts a revised note. Try changing “Выручка выросла на 4,71%” to “Выручка на пользователя выросла на 4,71%”. The distinction matters because total revenue rose 5.04%.

```sh
python3 -m reviewer demo
python3 -m reviewer serve
```

Open http://127.0.0.1:8765/ locally. The interface uses a limited rule-based parser. Unrecognized clauses remain visible for manual review. [Inspect the sample report](research/memo-v1/example.json).

## Does the recommendation belong to the author?

The [context-aware reader](research/context-v1/README.md) checks draft instructions, corrections and metric references. It resolved the two attribution errors below. The original benchmark remains reproducible with its legacy reader. Compare both paths with `python3 -m memo_benchmark.context_eval verify`.

## How often does the original reviewer miss an error?

On [24 synthetic test memos](research/memo-benchmark-v1/README.md) the reader extracted and checked 53 of 68 claims. It missed 9 of 24 incorrect claims. One false alarm came from checking a CTR p-value against revenue. The test includes six paired scenarios and separate development examples.

```sh
python3 -m memo_benchmark verify
```

## Which claims can we verify?

[Evidence sufficiency](research/evidence-v1/README.md) checks five structured claims against the original case and four hypothetical variants. Restoring DAU resolves the guardrail claim. To assess persistence, the reviewer also needs observations over the requested horizon.

```sh
python3 -m evidence demo
python3 -m evidence verify
```

## Can the rule distinguish missing evidence from a measured breach?

[Benchmark Integrity v2](research/integrity-v2/README.md) adds a separate contract check with three guardrail states. In 63 of 122 incomplete cases another guardrail already breaches its limit. The other 59 require more evidence. Try the same experiment with DAU within bounds, missing and below the limit.

```sh
python3 -m integrity_v2 pair case_025 dau
python3 -m integrity_v2 verify
```

The [262 paired comparisons](research/integrity-v2/summary.json) use synthetic interventions. The historical cases and decision rule remain available unchanged.

## Reproduce the result

Run from the repository root with Python 3.10+ and the standard library. No API key is needed.

```bash
python3 42_workflows/ab_factory/selfcheck.py --auto
python3 42_workflows/ab_factory/selfcheck.py --root 40_ab_factory/vk-style/cases_mvp_v2
```

The second run **exits with code 1** because the rule disagrees with 379 labels. Look for `case_025` in the output to find the example above. The [evaluation loop](42_workflows/ab_factory/selfcheck.py) compares each decision with its label. [See the policy thresholds](41_agents/ab_factory/policy.json).

**Using the cases for AI evaluation?** Six trap names occur in 129 notes. Ten more notes say “Clean uplift expected”. Report hint exposure separately. The Russian analysis below covers label construction and other limitations.

[More engineering projects by Alex Davydov](https://davydov.my/engineering/)

---

## Корпус

660 синтетических кейсов A/B-экспериментов. В наборе есть контрольные примеры без ловушки и кейсы с одной ошибкой интерпретации. Среди ловушек встречаются подглядывание, перекос сплита, парадокс Симпсона, тяжёлые хвосты, боты и дефекты логирования. У каждого кейса есть эталонный вердикт.

Детерминированное решающее правило (guardrails → значимость → практический
порог) даёт **100% верных вердиктов** на учебном наборе из 100 кейсов с пятью
механизмами — и **42.6%** на основном корпусе из 660 кейсов с 33 механизмами.
**20 механизмов из 33 оно не детектирует вообще** — ноль правильных ответов на
их кейсах.

Провал не в арифметике. Правило уверенно ловит ловушки, которые сводятся к
сравнению двух чисел с порогом, и слепо там, где вывод нужно сделать из
обстоятельств эксперимента: тест остановили на третий день; сплит объявлен
50/50, а по факту 51.4/48.6; метрика — отношение, а рандомизация по
пользователю. Это и есть предмет корпуса.

**И главное: ошибка смещена в одну сторону.** Разложите 660 вердиктов по
тому, что правило решило:

| Вердикт правила | Всего | Верных | Ошибочных |
|---|---|---|---|
| `ship` — катить | 361 | **10** | **351** |
| `investigate` — разбираться | 161 | 135 | 26 |
| `do_not_ship` — не катить | 138 | **136** | **2** |

Правило разрешило выкатку 361 раз и было право десять раз — причём эти
десять и есть все кейсы корпуса, где ловушки нет вообще. Когда правило
отказывает, оно почти всегда право: 136 из 138.

То есть это не «правило ошибается в 57% случаев» — это **правило почти
никогда не отказывает там, где нужно**, и весь риск собран в самом дорогом
виде ошибки. Из 351 ложного разрешения 260 требовали разбирательства,
а 91 — прямого запрета.

Полный разбор всех 33 механизмов — что заложено в данные, как это выглядит
аналитику, чем детектируется и чем грозит — в **[TRAPS.md](TRAPS.md)**. Он
читается как справочник, без запуска кода.

Проверить себя на тех же кейсах можно в
**[тренажёре](https://yzotop.github.io/ab-factory-demo/trainer.html)**. В сессии семь
экспериментов из пула в 226 кейсов. Тренажёр скрывает отсутствующие
колонки защитных метрик. После ответа доступен разбор. Там же рядом —
[обозреватель корпуса](https://yzotop.github.io/ab-factory-demo/corpus.html)
со всеми 660 кейсами.

## Что корпус говорит о себе

Три вещи, которые нужно знать **до** того, как на корпусе что-то измерять.
Все три обнаружены на нём же: две меняют интерпретацию результатов, третья —
дефект данных, который чинится.

### В 129 кейсах прямо названа одна из шести ловушек

**Что обнаружено.** В части кейсов механизм назван прямым текстом в поле
`notes` внутри контракта — а `notes` уходит в промпт модели наравне с таблицей
результатов. Решать там нечего: достаточно прочитать предложение.

**Каким экспериментом.** Взяты 60 кейсов, две модели, два прогона. Отличался
ровно один блок промпта: в первом арме `notes` были на месте, во втором блок
убран целиком, весь остальной текст побайтово тот же. Различие зафиксировано
разными `prompt_sha256` в манифестах прогонов. Всего 240 вызовов.

**Какие цифры.**

| | `notes` убраны | `notes` на месте |
|---|---|---|
| Доля «не катить» | 0.50 | **1.00** |
| Ложная уверенность | **0.50** | 0.00 |
| Назвали механизм верно | 0.00 | **0.98** |
| Средняя заявленная уверенность | 0.87 / 0.92 | 0.77 / 0.84 |

Обе модели повели себя одинаково. Без подсказки они катят кейс в половине
случаев и делают это уверенно; с подсказкой — не катят никогда.

**Сколько таких кейсов.** Перепись по всему опубликованному корпусу: механизм
назван в `notes` у **129 кейсов из 660**, и это **шесть механизмов целиком**:

| Механизм | Кейсов |
|---|---|
| `novelty_effect` | 33 из 33 |
| `multiple_comparisons` | 26 из 26 |
| `ratio_metric` | 18 из 18 |
| `srm` | 18 из 18 |
| `contamination` | 18 из 18 |
| `underpowered` | 16 из 16 |

Седьмой механизм, `simpson_paradox`, называл себя в `notes` во всех 26 кейсах
и в перепись выше не попадал — формулировка «aggregate uplift masks negative
segment effects (mix shift)» выдавала разбор готовым. Сейчас `notes` там
описывают только причину сдвига трафика, а вывод из неё читатель делает сам.

Ещё десять положительных примеров содержат «Clean uplift expected».
Прямое совпадение с названием механизма встречается в 139 случаях.
Отключение `notes` удаляет и фактические сведения. Сравнивайте прогоны
с полными и сокращёнными входами отдельно и отмечайте, когда вывод
без текста становится непроверяемым.

Весь эксперимент разобран подробно — с контролем, с проверкой промптов по
хешу и с тем, что половина блока честности не различала вообще ничего, —
в статье [«Проба на честность измеряла чтение
подсказки»](https://davydov.my/workspace/articles/honesty-probe-hint/).

### В 66 кейсах решающей улики нет в таблице результатов

`long_term_reversal` (33 кейса) и `novelty_effect` (33) устроены так, что по
числам их распознать **нельзя**. В `data.csv` там две строки, контроль и тест,
без разбивки по неделям. У `long_term_reversal` агрегат за 28 дней
незначим во всех 33 кейсах.
У `novelty_effect` во всех 33 есть значимый ранний рост. Короткое окно
позволяет поставить вопрос об устойчивости эффекта. По двум строкам нельзя
установить, был ли разворот или исчезнет ли рост. В первом семействе
о развороте сообщают `notes`, во втором новизна остаётся гипотезой.

Практическое следствие: эти 66 кейсов нельзя скорить вместе с остальными. Либо
считайте их отдельной популяцией, либо исключайте. Именно так поступает
companion-бенчмарк — он выделяет их в отдельный набор и не смешивает с общей
точностью.

### Данные согласованы, и это проверяется командой

Сводные и сырые колонки в корпусе связаны определениями, а не совпадают
случайно. Проверяются три тождества:

- строки по сегментам складываются в строку `all` — по выручке и по
  пользователям;
- `<metric>_effect_relative` равен эффекту, пересчитанному из сырых колонок
  на пользователя;
- `revenue` равен `shows × cpm / 1000`.

```bash
cd 42_workflows/ab_factory
python3 selfcheck.py --invariants --root ../../40_ab_factory/vk-style/cases_mvp_v2
```

Сейчас проходят все 660 кейсов и все 100 в учебном наборе. **Считайте
эффекты из сырых колонок, если вам так удобнее** — они сойдутся.

Так было не всегда. В опубликованной ранее версии тождества нарушались
в 638 кейсах из 660: генератор разыгрывал выручку, показы и CPM независимо,
а эффект применял к суммарной выручке, тогда как размер группы дрожал сам
по себе. Проверки не существовало, поэтому дефект никто не видел — self-check
сверял только вердикт агента с эталоном. Проверка написана **до** починки,
чтобы масштаб был виден числом; разбор — в [BACKLOG.md](BACKLOG.md).

## Что внутри

**Три корпуса.** По одному вшитому механизму на кейс:

- `40_ab_factory/vk-style/cases_mvp_v2/` — **660 кейсов, 33 механизма**, основной;
- `40_ab_factory/vk-style/cases_auto/` — **100 кейсов, 5 механизмов**, быстрый
  пример и учебный набор;
- `40_ab_factory/vk-style/cases_trainer/` — **40 кейсов**, дополнение для
  тренажёра. В основной корпус не входят и в его цифры не попадают: это
  чистые выкатки, добавленные, чтобы у тренажёра были все три ответа
  примерно поровну.

**Как устроен кейс.** Папка из трёх файлов:

- `contract.json` — спецификация эксперимента: праймари-метрика и направление,
  guardrails, α, практический порог, окно, единица рандомизации, сегменты и
  текстовое поле `notes`;
- `data.csv` — сводная таблица по вариантам и сегментам с уже вычисленными
  `effect_relative` и `p_value` (это summary, а не сырые события);
- `truth.json` — эталонный вердикт (`ship` / `do_not_ship` / `investigate`),
  метки механизма в `key_reasons` и человекочитаемое обоснование.

**Откуда эталон.** Генератор задаёт решение внутри каждого сценария
и пишет `truth.json` вместе с данными. Правило для сравнения отдельно читает
`41_agents/ab_factory/policy.json`. Изменение порогов этого файла не меняет
эталоны. В [аудите](research/coverage-v1/README.md) разобраны границы их проверки.

## Воспроизведение

Нужен Python 3.10+ и bash. Зависимостей через pip нет.

```bash
cd 42_workflows/ab_factory

# 100 кейсов, 5 механизмов → 100.0%
python3 selfcheck.py --auto

# 660 кейсов, 33 механизма → 42.6% (281 из 660)
python3 selfcheck.py --root ../../40_ab_factory/vk-style/cases_mvp_v2
```

Чтобы пересобрать корпуса с `seed=42`, вернитесь в корень репозитория.

```bash
./43_generation/ab_factory/run.sh --n 660 --out 40_ab_factory/vk-style/cases_mvp_v2
```

```bash
./43_generation/ab_factory/run.sh --profile auto
```

Прогоны языковых моделей проводились отдельно. При оценке `truth.json` и `policy.json` использовались только для подсчёта очков после получения ответа. Команды выше проверяют детерминированное правило и работают без API.

## Ограничения

- **Данные синтетические.** Кейсы сгенерированы, а не собраны из реальных
  экспериментов. Числа правдоподобны и внутренне согласованы, но это не
  наблюдения из прода.
- **Эталон задаёт сценарий.** Совпадение с ним измеряет воспроизведение
  заданного решения. Обоснованность самого решения требует отдельной проверки.
- **Одна метка механизма на кейс.** Возможны дополнительные дефекты данных,
  в том числе отсутствие обязательных защитных метрик.
- **`p_value` заданы, а не пересчитаны.** Значимость лежит в `data.csv` как
  вход. Корпус проверяет интерпретацию, а не арифметику статистических тестов.
- **Домен один.** Все 660 кейсов — рекламная монетизация. Формулировки метрик
  и guardrails за пределами этого домена не проверялись.

**Чего корпус не доказывает.** Он не измеряет качество моделей на реальных
данных, не ранжирует вендоров и не утверждает, что политика в `policy.json`
правильная. Он показывает одно, но воспроизводимо: там, где ошибка
интерпретации вшита в кейс, детерминированное правило проходит мимо —
и проходит уверенно.

## Лицензия

- Код — [MIT](LICENSE).
- Корпус и `TRAPS.md` — [CC BY 4.0](LICENSE-DATA): при переиспользовании
  укажите автора.

## Автор

Александр Давыдов — [davydov.my](https://davydov.my)

Для цитирования — [CITATION.cff](CITATION.cff).
