# Experiment Reviewer · AB Factory

**Which claims in an A/B test memo can you defend?** Experiment Reviewer checks the wording against the experiment contract and the measurements. AB Factory supplies 660 synthetic experiments for testing rollout rules.

[**Try the interactive review →**](https://davydov.my/engineering/experiment-reviewer/) · [Python source](https://github.com/yzotop/ab-factory-demo/tree/69fd876029b1d142186504224b61c499882efd68/reviewer) · [Benchmark](https://github.com/yzotop/ab-factory-demo/blob/69fd876029b1d142186504224b61c499882efd68/research/memo-benchmark-v1/README.md) · [На русском](#корпус)

## A 4.71% lift. Ready to ship?

A product manager wants to roll out a new ad rotation after seven days. The original rollout rule says **ship**. Here's what the reviewer can establish from [case 025](40_ab_factory/vk-style/cases_mvp_v2/case_025).

| Claim in the memo | Finding | Evidence |
| --- | --- | --- |
| Revenue rose 4.71%. | Clarify the metric | Revenue per user rose 4.71%. Total revenue rose 5.04%. |
| The result is significant. | Supported | The reported *p* = 0.0133 is below 0.05. The reviewer checks the threshold without recomputing *p*. |
| All guardrails passed. | Missing data | Click-through rate cleared its limit. Daily active users (DAU) are missing for both groups. |
| The lift lasted. | Missing data | The exercise asks for four weeks of evidence. The table covers one. |
| Roll it out to everyone. | Out of scope | The test provides no evidence about other populations. |

[Change the evidence](https://davydov.my/engineering/experiment-reviewer/#review) to see what happens if DAU falls 3% against a 2% limit, or if the gain reverses in week four. The four alternatives are hypothetical. The English demo replays recorded checks.

[Contract](40_ab_factory/vk-style/cases_mvp_v2/case_025/contract.json) · [Measurements](40_ab_factory/vk-style/cases_mvp_v2/case_025/data.csv) · [Russian memo](https://github.com/yzotop/ab-factory-demo/blob/69fd876029b1d142186504224b61c499882efd68/research/memo-v1/meeting.txt) · [Full report](https://github.com/yzotop/ab-factory-demo/blob/69fd876029b1d142186504224b61c499882efd68/research/memo-v1/example.json)

## Run the reviewer locally

The [parser](https://github.com/yzotop/ab-factory-demo/blob/69fd876029b1d142186504224b61c499882efd68/reviewer/extract.py) extracts claims from short **Russian** memos. The [checker](https://github.com/yzotop/ab-factory-demo/blob/69fd876029b1d142186504224b61c499882efd68/reviewer/report.py) maps them to evidence and drafts a revised note. Unrecognized text stays visible for manual review. Both steps use deterministic Python rules and run offline.

Use Python 3.10+ and Git. The reviewer and its benchmark live in a [separate, pinned revision](https://github.com/yzotop/ab-factory-demo/tree/69fd876029b1d142186504224b61c499882efd68). The commands below create a fresh checkout of that version.

```sh
git clone --no-checkout https://github.com/yzotop/ab-factory-demo.git experiment-reviewer
cd experiment-reviewer
git switch --detach 69fd876029b1d142186504224b61c499882efd68
python3 -m reviewer demo
python3 -m memo_benchmark verify
python3 -m reviewer serve
```

Open the local editor at `http://127.0.0.1:8765/` and change “Выручка выросла на 4,71%” to “Выручка на пользователя выросла на 4,71%”. Naming the denominator changes the verdict. Stop the server with Ctrl+C. [Local usage and limitations](https://github.com/yzotop/ab-factory-demo/blob/69fd876029b1d142186504224b61c499882efd68/research/memo-v1/README.md)

## Where the reviewer fails

> Remove the sentence below from the memo.<br>
> We can launch in the tested group.

The reviewer endorsed the sentence marked for removal. It also missed the author's actual proposal to launch for everyone. [Read the original Russian input](https://github.com/yzotop/ab-factory-demo/blob/69fd876029b1d142186504224b61c499882efd68/research/memo-benchmark-v1/inputs.jsonl#L21).

The test split contains 24 synthetic memos across six experiment families. Six additional memos were used for development.

| Test measure | Result |
| --- | ---: |
| Correctly extracted claims with the right verdict | **53 / 68** |
| Incorrect claims the reviewer missed | 9 / 24 |
| Correct claims flagged as wrong | 1 / 27 |
| Correct verdicts when the claim was extracted exactly | 53 / 53 |

Each row has its own denominator. The last row excludes extraction failures. These results describe one rule-based reviewer on synthetic inputs. Performance on independently written memos remains unknown.

[Scoring protocol](https://github.com/yzotop/ab-factory-demo/blob/69fd876029b1d142186504224b61c499882efd68/research/memo-benchmark-v1/protocol.md) · [All scores](https://github.com/yzotop/ab-factory-demo/blob/69fd876029b1d142186504224b61c499882efd68/research/memo-benchmark-v1/summary.json) · [Disagreements](https://github.com/yzotop/ab-factory-demo/blob/69fd876029b1d142186504224b61c499882efd68/research/memo-benchmark-v1/errors.jsonl)

## What the rule missed

The [original rollout rule](41_agents/ab_factory/decision_agent.py) evaluates a whole experiment. It matched 100 of 100 introductory labels and **281 of 660** labels in the larger corpus. Always choosing `investigate` would match 397 of 660. The distribution matters.

| Reference decision for the 361 proposed launches | Cases |
| --- | ---: |
| Ship | 10 |
| Investigate | 260 |
| Do not ship | 91 |

The labels encode decisions assigned to synthetic scenarios. In 122 cases at least one required guardrail is missing, including **all ten** reference launches. Dropping incomplete cases would remove every positive example. In case 025 the reference flags a possible novelty effect, yet its [guardrail flag](40_ab_factory/vk-style/cases_mvp_v2/case_025/truth.json) cannot be verified from the table.

[Coverage audit](https://github.com/yzotop/ab-factory-demo/blob/69fd876029b1d142186504224b61c499882efd68/research/coverage-v1/README.md) · [Paired guardrail checks](https://github.com/yzotop/ab-factory-demo/blob/69fd876029b1d142186504224b61c499882efd68/research/integrity-v2/README.md) · [Evidence checks](https://github.com/yzotop/ab-factory-demo/blob/69fd876029b1d142186504224b61c499882efd68/research/evidence-v1/README.md)

[Browse the corpus](https://yzotop.github.io/ab-factory-demo/corpus.html) · [Try the trainer](https://yzotop.github.io/ab-factory-demo/trainer.html) · [Explore AB Factory](https://yzotop.github.io/ab-factory-demo/) · [More engineering projects](https://davydov.my/engineering/)

## Reproduce the result

Run the original rollout rule from the repository root using Python 3.10+.

```sh
python3 42_workflows/ab_factory/selfcheck.py --auto
python3 42_workflows/ab_factory/selfcheck.py --root 40_ab_factory/vk-style/cases_mvp_v2
```

The second command **exits with code 1** because the rule disagrees with 379 reference labels. The [evaluation loop](42_workflows/ab_factory/selfcheck.py) compares decisions with labels. [Policy thresholds](41_agents/ab_factory/policy.json)

**Using the corpus for model evaluation?** Notes name six trap types in 129 cases. Ten more notes say “Clean uplift expected”. Report these hints separately. Some notes also contain evidence that the table omits.

---

## Корпус

[Проверить записку в браузере (EN)](https://davydov.my/engineering/experiment-reviewer/) · [Локальный редактор для русских записок](https://github.com/yzotop/ab-factory-demo/blob/69fd876029b1d142186504224b61c499882efd68/research/memo-v1/README.md) · [Атлас опубликованных экспериментов](https://davydov.my/ai-first/workshop/projects/ab-atlas/)

**Как знаменатель меняет вывод?** В кейсе 025 фраза «Выручка выросла на 4,71%» требует уточнения. На пользователя выручка выросла на 4,71%, в сумме — на 5,04%. После уточнения знаменателя Reviewer подтверждает первое число. Чтобы проверить рекомендацию о запуске, ещё нужны данные об активных пользователях и длительности эффекта.

Для запуска локального редактора используй [команды выше](#run-the-reviewer-locally). Демо на сайте показывает пять сохранённых сценариев. На своём компьютере можно менять текст записки и смотреть, какие утверждения распознал алгоритм.

### Как работает исходное правило

В основном наборе AB Factory 660 синтетических экспериментов из 33 семейств. Среди них есть контрольные примеры и ловушки интерпретации, включая перекос распределения трафика, подглядывание, парадокс Симпсона и дефекты логирования.

Исходное правило принимает решение по эксперименту целиком. На учебном наборе оно совпало с эталоном в 100 случаях из 100. На основном — в **281 из 660 (42,6%)**. В 20 из 33 семейств совпадений нет. Эталон задаёт автор сценария. Иногда одной таблицы недостаточно, чтобы обосновать его выбор.

| Решение правила | Всего | Совпало с эталоном | Разошлось |
|---|---:|---:|---:|
| `ship` — запускать | 361 | **10** | **351** |
| `investigate` — проверить дополнительно | 161 | 135 | 26 |
| `do_not_ship` — отказаться от запуска | 138 | **136** | **2** |

Из 351 спорной рекомендации запустить изменение в 260 случаях эталон предписывает дополнительную проверку, в 91 — отказ. В 122 экспериментах нет данных хотя бы по одной обязательной защитной метрике. В их числе все десять экспериментов, для которых эталон разрешает запуск.

Механизмы ошибок и способы их обнаружения описаны в [TRAPS.md](TRAPS.md).

Проверить себя на тех же кейсах можно в
**[тренажёре](https://yzotop.github.io/ab-factory-demo/trainer.html)**. В сессии семь
экспериментов из пула в 226 кейсов. Тренажёр скрывает отсутствующие
колонки защитных метрик. После ответа доступен разбор. Там же рядом —
[обозреватель корпуса](https://yzotop.github.io/ab-factory-demo/corpus.html)
со всеми 660 кейсами.

## Что корпус говорит о себе

При оценке модели важно различать подсказки в тексте, недостающие наблюдения и ошибки в самих данных.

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

Для оценки способности восстановить динамику по числам выделяйте эти 66 кейсов в отдельную группу. Результат по ним зависит от доступности текстового описания.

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
эталоны. В [аудите](https://github.com/yzotop/ab-factory-demo/blob/69fd876029b1d142186504224b61c499882efd68/research/coverage-v1/README.md) разобраны границы их проверки.

## Воспроизведение

Проверка на 660 кейсах вернёт код выхода 1 из-за 379 расхождений с эталоном. Это ожидаемый результат для исходного правила.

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
