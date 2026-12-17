# Benchmark Integrity v2

**When evidence disappears, does the reviewer withhold approval?** In 68 controlled comparisons, hiding a guardrail removes the only evidence needed to clear that check. The historical policy still returns `ship` on all 68 masked inputs. The v2 screen returns `hold` on those inputs. In 63 additional comparisons another metric already breaches its limit. The screen preserves all 63 blocks.

[Summary](summary.json) · [Affected historical cases](incomplete.json) · [Blind inputs](packets.jsonl) · [Scoring manifest](manifest.jsonl) · [Tests](../../tests/test_integrity_v2.py)

## Run locally

Python 3.10+ and the standard library, from the repository root. No API calls.

```sh
python3 -m integrity_v2 check 40_ab_factory/vk-style/cases_mvp_v2/case_025
python3 -m integrity_v2 pair case_025 dau
python3 -m integrity_v2 pair case_003 dau
python3 -m integrity_v2 check 40_ab_factory/vk-style/cases_verdict_vector/case_001
python3 -m integrity_v2 review research/integrity-v2/packets.jsonl > reviews.jsonl
python3 -m integrity_v2 verify
python3 -m unittest discover -s tests -v
```

To reconstruct the four artifacts in a **new** directory use `python3 -m integrity_v2 build audit-copy/v2`. Existing output directories are refused. Verification regenerates all four artifacts in memory and compares them with the committed snapshot. Successful checks exit 0, including valid reviews that report a breach or unknown. Malformed input, hash failures and snapshot drift exit 2. Use the JSON status for the evidence decision.

## Worked example

[case_025](../../40_ab_factory/vk-style/cases_mvp_v2/case_025) reports revenue per user up 4.71% in seven days. The contract allows a DAU decline of at most 2%. The original table has no DAU measurements. The following are interventions on a copy.

| DAU control | DAU test | DAU change | DAU status | Numeric screen |
|---:|---:|---:|---|---|
| 100,000 | 99,000 | −1% | pass | eligible |
| missing | missing | unknown | unknown | hold |
| 100,000 | 97,000 | −3% | breach | block |

All three keep the same CTR and revenue evidence. None can establish that the gain will persist. Compare [case_003](../../40_ab_factory/vk-style/cases_mvp_v2/case_003), whose CTR already breaches its limit. Its DAU status changes in exactly the same sequence while the combined gate remains `breach`.

## Status contract

[Review code](../../integrity_v2/review.py) consumes the experiment contract and CSV measurements. The contract defines applicable guardrails. The legacy policy's retention default is excluded unless the case explicitly requires it. This choice keeps the question scoped to published requirements. The old decision agent, truth labels and public pages are unchanged.

- Each declared treatment gets its own comparison against control on the `all` rows. The JSON keys are treatment and metric name. The two source cells are `all/control/<name>` and `all/<treatment>/<name>`. Bounds come from the corresponding guardrail object. Duplicate, absent or unexpected aggregate rows and invalid metric identities reject the input. Segment completeness remains a [separate check](../coverage-v1/README.md).
- `pass` means the observed relative change is inside the inclusive limits. `breach` means it lies outside. An exact −2% at a 2% maximum drop passes. Up requires a drop limit, down requires a rise limit, and neutral accepts either. Both limits apply if supplied.
- `unknown` covers absent, invalid or immature observations, a zero control denominator, missing or invalid limits, and reported effects that disagree with the raw comparison about a breach. Where relevant, `issues` maps arm names to reasons. Optional `<metric>_state` values are `observed`, `missing` and `immature`. Free text is never interpreted as a measurement. Missing historical columns carry no assumed maturity classification.
- Recompute treatment/control − 1 from published values with exact rational arithmetic before display. Revenue and shows use per-user means. CTR, fill rate and retention are proportions. Synthetic LTV is an arm mean and DAU is a comparable daily count per arm. Unequal traffic exposure could make DAU counts inappropriate in another design. Rounded rates can yield slightly different deltas from reported effects.
- The combined guardrail `gate` takes precedence in this order: breach, unknown, pass. Every individual result survives aggregation. The separate numeric `screen` blocks on a breach or statistically significant adverse primary movement confirmed by both reported and recomputed signs. Eligibility requires all guardrails to pass, valid sample sizes, reported p ≤ contract α, and both primary estimates to improve in the required direction by at least the practical threshold. All remaining cases are held.
- `eligible` means ready for further review. This screen does not establish causal validity, horizon adequacy, acceptable uncertainty on guardrails, or a rollout recommendation. It uses reported synthetic p-values. It does not verify the statistical procedure.

## Frozen inputs and pairing

The historical source is [9bc061a](https://github.com/yzotop/ab-factory-demo/tree/9bc061a1c676453ef7c5d83d404ac42d0b6161da). The [v1 audit](../coverage-v1/baseline.json) pins the original corpora and results. The new dataset is an overlay in this directory.

[Generation](../../integrity_v2/pairs.py) covers every missing case/metric combination from the main corpus. It fills the 131 gaps in 122 parent experiments with **hypothetical** values, independent of truth. The v2 values have no claim to reproduce the historical unobserved outcomes. The complete version keeps all other measurements, including any existing breaches.

1. Choose synthetic controls deterministically from the parent ID and metric. DAU ranges from 60,000 to 150,000, retention from 30% to 60%, and LTV from 10 to 99. The complete treatment moves by −200 to +200 basis points relative to control. Each affected bound is −200 basis points. The example above fixes the DAU values for easy reproduction.
2. Mask the target metric in both arms. In the other comparison change only the target treatment value to a relative decline of 201–500 basis points. Compare each version with its complete sibling. The expected target transitions are pass → unknown and pass → breach. Tests verify both transitions and the equality of unrelated fields.
3. Share one complete packet per parent. Nine parents have two gaps. Their two groups reuse the same complete packet. This gives **122 + 131 + 131 = 384** unique packets and **262** comparisons. The masked version for a two-gap parent hides one metric while the other remains available.

Only `packets.jsonl` belongs in a blind run. The ID is SHA-256 over sorted compact JSON for the contract and rows, excluding the ID itself. Titles, case IDs, notes, labels, family and intervention names are omitted. The separate manifest links complete, masked and breached IDs, target, parent and scenario family. Use it only for grouping and scoring. The development split contains 82 groups. The 49 holdout groups contain novelty and bad OEC. No parent or generator family crosses splits. LTV appears in development only. These public fixtures and deterministic values can be memorized. The split tests separation and has already been exercised during development.

## What the counts mean

| Historical corpus | Cases | Gate pass | Gate breach | Gate unknown |
|---|---:|---:|---:|---:|
| Main | 660 | 538 | 63 | 59 |
| Introductory | 100 | 50 | 20 | 30 |
| Trainer supplement | 40 | 0 | 0 | 40 |

Across 815 main guardrails, 621 pass, 63 breach and 131 are unknown. Of the 122 cases with any unknown, 63 have an observed breach and 59 have no breach. The latter are exactly the 59 historical launch recommendations with incomplete data. All ten positive historical references belong to this set. The screen still marks 302 main cases eligible for review. The benchmark cannot establish the quality of real launch decisions.

| Same 384 synthetic inputs | Legacy ship | Legacy do not ship |
|---|---:|---:|
| v2 eligible | 59 | 0 |
| v2 hold | 68 | 0 |
| v2 block | 0 | 257 |

[Scoring code](../../integrity_v2/benchmark.py) reruns the historical rule on the same packets and compares its action with the v2 screen. All 262 target transitions match the construction. This is a deterministic regression result. The 68 masked holds count metric interventions, while the 59 historical holds count parent experiments. No LLM or external reviewer was evaluated.

**Next validation.** Add independently reviewed examples with uncertainty at the safety boundary, partial maturity, and genuine long-horizon outcomes. For a practice exercise, compare case_025 with case_003 and explain when collecting DAU could change the next action.
