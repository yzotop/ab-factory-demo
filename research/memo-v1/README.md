# Experiment Reviewer · Russian memo baseline

A local, deterministic first pass over a short Russian A/B test memo. The reviewer quotes each clause, checks the evidence and drafts a meeting note. It works offline with Python 3.10+ and the standard library. The [worked memo](meeting.txt) and [expected JSON](example.json) use case_025. All examples are synthetic.

## Run from the repository root

```sh
git fetch origin
git switch pab/experiment-reviewer
python3 -m reviewer demo
python3 -m reviewer serve
```

Open http://127.0.0.1:8765/ on the same machine. Stop with Ctrl+C. The case selector covers the 660 historical examples. Only case_025 has the four additional hypothetical scenarios. Edit the text or the required number of periods, run the check again and expand a finding to inspect the rows and contract. Clear the period count on an original case to leave the goal open.

The server binds to loopback and serves fixed assets and an in-memory JSON response. It does not write memos or access a model. Do not expose it publicly. Reports contain the submitted quotes. Keep private inputs and exported reports out of version control.

```sh
python3 -m reviewer demo --json
python3 -m reviewer check 40_ab_factory/vk-style/cases_mvp_v2/case_025 research/memo-v1/meeting.txt --periods 4
echo 'CTR +5,63%. CTR +0,32 п.п.' | python3 -m reviewer check 40_ab_factory/vk-style/cases_mvp_v2/case_015 - --json
```

The CLI also accepts one normalized [evidence packet](../evidence-v1/README.md) as a JSON file and a UTF-8 memo. Use `--variant` for a multi-arm test. The optional period count must agree with any supplied packet value. A completed review exits 0 even when it finds an error in a memo. Invalid input exits 2.

## What changes the verdict?

The demo requests four consecutive seven-day periods. This extra decision criterion is an assumption in the exercise. The historical table covers the first week only.

| Memo excerpt | Original finding | A useful edit or intervention |
| --- | --- | --- |
| Выручка выросла на 4,71% | Clarify the denominator. Total revenue rose 5.04%. | Specify revenue per user to support 4.71%. |
| Результат статистически значим | Reported primary p = 0.0133 clears α = 0.05. | Claiming an independent recalculation requires additional evidence. |
| Все защитные метрики соблюдены | CTR passes. DAU is unavailable. | Add DAU at −1% to pass or −3% to breach the −2% limit. |
| Эффект устойчив | Three weeks are missing. | With +3%, +2%, +1% follow-ups the observed gain persists. A fourth week at −1% refutes it. |
| Рекомендую раскатить изменение на всю аудиторию | Population extrapolation is outside scope in every scenario. | Restrict the claim to the tested segment to check the numeric rollout rule. |

A positive numeric screen leaves randomization, stopping, statistical validity and external validity open. Each period is assessed against the same descriptive criteria. This exercise does not establish joint error control or predict production impact.

## Boundaries of the implementation

1. The [extractor](../../reviewer/extract.py) sees only text. It recognizes a limited Russian grammar for ARPU, total revenue, CTR, p comparisons, significance, individual or collective guardrails, persistence and launch. It preserves half-open character offsets in the decoded Python string. Clause separators and surrounding whitespace are excluded. The limits are 16,000 characters and 100 fragments.
2. The [checker](../../reviewer/report.py) compares those claims with the normalized packet. The case loader omits truth, notes and trap labels. Evidence paths are JSON pointers into that packet. Digests identify the packet and decoded memo. Unqualified significance and p refer to the primary metric in the initial period. An unqualified launch refers to the tested population. Explicit extrapolation to everyone is checked separately.
3. The [evidence rules](../evidence-v1/README.md) handle signed changes, rounded CTR, missing data, contradictory measurements and required duration. The composite guardrail check concerns the first period. Rollout covers every required period. The JSON field `rollout_check` always covers the tested population. The field `evidence_requests` lists gaps from the standard structured checks. Additional claim-specific needs appear in individual explanations.
4. The meeting note is generated from the measurements alone. Unsupported wording receives `unparsed` for manual review. This is an extraction outcome, separate from the five evidence statuses. The parser does not reliably resolve references across clauses, complex conditions, quoted speech, or arbitrary metric names. Always inspect the extracted claims before reusing the note.

## Regression checks and handoff

```sh
python3 -m unittest -q
python3 -m evidence verify
python3 -m integrity_v2 verify
python3 tools/benchmark_audit.py | diff -u research/coverage-v1/baseline.json -
```

The [text regression](../../tests/test_reviewer.py) formats five fixed claims per historical case using the published primary lift and a two-period goal. It compares each parsed kind and status against the typed checker and checks totals against the [frozen audit](../evidence-v1/audit.json). All **3,300** statuses matched across **660** cases. The guardrail claim was supported in 538, contradicted in 63 and unresolved in 59. Both paths share the evidence engine. Agreement checks integration only. Free-text accuracy, usefulness and model performance remain unmeasured.

The optional browser check uses Playwright for Python and an installed Chromium browser. Run `python3 -m tools.check_reviewer_ui` to check layout at five widths, evidence disclosure, stale results, scenario changes, escaping and reset. Normal tests and application startup have no Playwright dependency.

This iteration starts from [ea3db32](https://github.com/yzotop/ab-factory-demo/tree/ea3db32861d307d4c01acdbded3b52a517ed65c7). Reproduce the saved example with `python3 -m reviewer demo --json | diff -u research/memo-v1/example.json -`. Keep the original corpora and prior snapshots fixed. Next, collect independently written and annotated memos, freeze a held-out set by experiment family, and score extraction separately from verification. Include negation, conditional launches, changed denominators and statements that require abstention.
