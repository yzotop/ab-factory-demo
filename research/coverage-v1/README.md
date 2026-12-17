# Contract coverage in AB Factory

**The complete subset has zero positive references.** A rollout detector evaluated only on these 538 cases cannot demonstrate that it recognizes a justified launch. Preserve the historical run and build paired evidence for the next evaluation.

Snapshot [9bc061a](https://github.com/yzotop/ab-factory-demo/tree/9bc061a1c676453ef7c5d83d404ac42d0b6161da) · [machine-readable results and affected IDs](baseline.json) · [next steps](roadmap.md)

## Reproduce from the repository root

Python 3.10+ with the standard library. The audit is read-only. The historical self-check writes ignored run artifacts.

```sh
python3 -m unittest discover -s tests -v
python3 tools/benchmark_audit.py
python3 tools/check_coverage.py --root 40_ab_factory/vk-style/cases_mvp_v2/case_025 --json
python3 tools/check_coverage.py
```

The last two commands intentionally exit **1** on this snapshot. Exit 0 means all requested cells passed, 1 signals findings, 2 signals an invalid root or invocation. Point `--root` at a generated case or a directory containing `case_*` folders. JSON identifies each affected variant, segment, column and reason. An unreadable input fails the case. A wholly absent folder needs an external manifest to detect it.

[Coverage](../../tools/check_coverage.py) reads only contract.json and data.csv. It requires a unique row per declared arm for the aggregate and each named segment, matching case IDs, positive integer sample sizes, finite raw primary and guardrail values, a finite primary effect and a p-value in [0,1] for each treatment. The primary summaries are required by the current decision workflow even though the generic CSV schema calls them optional. Guardrail p-values are optional. Notes, derived effects alone and reference flags cannot replace missing arm measurements. This checks availability, leaving arithmetic consistency to `selfcheck.py --invariants` and threshold interpretation to policy. A complete row can still contain a breach.

[Scoring](../../tools/benchmark_audit.py) separately calls the current rule's signal extraction and decision functions on contract and CSV, with and without notes. It joins reference labels and the public index for comparison. The snapshot records IDs by corpus, missing sets, cross-tabs and SHA-256 over each sorted ID and mechanism line followed by contract, CSV and truth bytes with CRLF normalized to LF. The regression suite compares the full output. Keep this baseline when creating new dataset versions.

## Results

| Corpus | Cases | Families | Incomplete | Rule matches | Matches without notes | Reference ships missing evidence |
|---|---:|---:|---:|---:|---:|---:|
| cases_mvp_v2 | 660 | 33 | 122 | 281 | 248 | 10/10 |
| cases_auto | 100 | 5 | 50 | 100 | 85 | 30/30 |
| cases_trainer supplement | 40 | 1 | 40 | 40 | 40 | 40/40 |

All three passed the existing arithmetic invariants. The full workflow reproduced those unmasked match totals and the published decision fields agreed on every case. The separate trainer pool draws seven per session from 226 cases, 109 incomplete, including all 50 reference launches. Its builder hides unavailable guardrails. The five hand-authored cases use a separate validator.

| Main rule ↓ / reference → | ship | investigate | do_not_ship |
|---|---:|---:|---:|
| ship | 10 | 260 | 91 |
| investigate | 0 | 135 | 26 |
| do_not_ship | 0 | 2 | 136 |

Agreement is 281/660 (42.6%) against 397/660 (60.2%) for always investigating. Twenty families have zero agreement. The constant strategy misses all ten positive labels. These are comparisons with authored decisions. No production error rate follows from them.

- The 122 gaps split into DAU alone (90), retention alone (23) and retention plus LTV (9). This means 32 retention gaps and 131 missing case/metric pairs. All primary checks passed. The reference records `guardrails_ok: true` in 43 incomplete cases.
- The rule recommends ship in 59 incomplete cases. All 49 disagreements are reference stops, distributed over novelty (33), long-term value (12) and bad OEC (4). The other ten are clean uplift. The 63 remaining incomplete cases already have a stop. A missing metric can coexist with sufficient evidence to stop. Of 351 rollout disagreements, 302 occur even with complete tables.
- Retention is a hard rule in [policy.json](../../41_agents/ab_factory/policy.json) and absent from **all 660** tables. Only 32 contracts request it. Decide whether the policy is a global requirement or a threshold library before enforcing it. The present audit counts contract requirements. The rule skips unknown deltas, its confidence explanation lists policy guardrails only, and the Markdown report can say “all ok”.
- The six documented names occur literally in 129 notes, using lowercase mechanism names with underscores replaced by spaces. Ten more match “Clean uplift expected”. This yields 139 literal matches. Other semantic hints can escape that test. Dropping notes changes 33 decisions because the rule matches reversal keywords. It also removes legitimate evidence, including retention descriptions in bad OEC. Keep masked and original results separate.
- Both time families have only two aggregate rows each. The 33 novelty cases show significant early lift. The 33 reversals have insignificant aggregates. A short window supports a request for more evidence. Neither a future decay nor a week-by-week reversal is observable in those rows.

## A review of case_025

[Contract](../../40_ab_factory/vk-style/cases_mvp_v2/case_025/contract.json) · [CSV](../../40_ab_factory/vk-style/cases_mvp_v2/case_025/data.csv) · [reference](../../40_ab_factory/vk-style/cases_mvp_v2/case_025/truth.json)

| Claim | Assessment | Evidence |
|---|---|---|
| Revenue per user rose 4.71% over seven days | Supported | (4071415.90 / 338856) / (3876103.33 / 337795) − 1. Total revenue rose 5.04%. |
| The reported result clears α = 0.05 | Supported as reported | 0.0133 in the treatment row. The generator samples p-values. Aggregates cannot validate this inference. |
| All guardrails passed | Insufficient evidence | CTR lift reported at +1.93% clears −3%. Both DAU values are absent, so the −2% limit is unverified. |
| Novelty caused the lift | Insufficient evidence | One aggregate window. The note says “possible”. |

**Revised memo.** Revenue per user was 4.71% higher over seven days. CTR cleared its limit. Hold broad rollout pending DAU by arm and a longer readout with time slices to assess persistence. The rule says ship and the historical reference says do not ship. The missing information supports withholding approval without establishing harm.

## Other reproducible risks

1. The generator assigns labels by scenario. The comparison policy does not generate truth. The reader loads truth into its returned facts, while the decision agent reads contract and CSV directly. Exclude reader facts, answer-bearing public indexes and trainer data from blind inputs. The index builder joins runs by case ID across corpora, checks uplift as a proxy for identity and can fall back to a reference decision. Use version, corpus, ID and input digest together.
2. The decision rule takes absolute uplift without checking direction at the final launch threshold. A significant negative change to an upward primary can pass when no earlier stop fires. An in-memory probe based on case_025 retains CTR as the sole contractual guardrail and holds the reported p fixed. Both +4.71% and −4.71% return ship. These hypothetical inputs are excluded from all corpus counts. The vector fixture also passes scalar self-check because it compares only the first treatment. See [vector design](../../40_ab_factory/vk-style/schema/verdict-vector.md). Test each arm separately.
3. Thirteen `incomplete_cycles` windows use Tuesday through Saturday with five declared days but four elapsed days. An inclusive reading includes Saturday despite the note excluding weekends. Standardize end-date semantics in a new version.
4. In 14 SRM cases the generator prints its 1e−12 floor. For [case_043](../../40_ab_factory/vk-style/cases_mvp_v2/case_043/data.csv), the 50/50 Pearson statistic is 402.02 and its one-degree tail is about 2.00e−89 using erfc. Report a bound when clipping. The alarm remains valid.
5. Headless smoke checks of the six demo pages exposed untranslated keys including `nav_trainer` on the pipeline and policy pages. The trainer and corpus index serve answers to the browser by design.

## Recovery

Use this branch's tests and snapshot before changing anything. To verify generation in fresh, untracked directories run the commands below. Both diffs were empty on Python 3.12.14. Never regenerate into the historical directories during an audit.

```sh
python3 43_generation/ab_factory/generate_cases.py --seed 42 --n 660 --out audit-copy/main
python3 43_generation/ab_factory/generate_cases.py --seed 42 --profile auto --out audit-copy/intro
diff -qr 40_ab_factory/vk-style/cases_mvp_v2 audit-copy/main
diff -qr 40_ab_factory/vk-style/cases_auto audit-copy/intro
python3 42_workflows/ab_factory/selfcheck.py --invariants --root 40_ab_factory/vk-style/cases_mvp_v2
python3 42_workflows/ab_factory/selfcheck.py --auto
python3 42_workflows/ab_factory/selfcheck.py --root 40_ab_factory/vk-style/cases_mvp_v2
```

The final command exits 1 for 379 historical disagreements. No LLM runs were repeated. The git history records the invariant fixes (dbee34d), title changes (e058ee0), vector extension (c7c8859) and public example (9bc061a). The present iteration changes no historical labels, inputs, decisions or site builds.
