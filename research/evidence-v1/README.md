# Evidence sufficiency · claim checks v1

**Adding DAU resolves one claim in case_025. It still leaves the duration and rollout claims open.** This deterministic Python module reviews a structured memo one claim at a time. Each finding includes its status, explanation, source pointers and missing evidence. It does not extract claims from free text or call a model.

[Reviewer](../../evidence/reviewer.py) · [Tests](../../tests/test_evidence.py) · [Memo](memo.json) · [Input packets](examples.json) · [Findings](demo.json) · [Corpus audit](audit.json)

## Run

Use Python 3.10+ from the repository root. No packages or credentials are required.

```sh
python3 -m evidence demo
python3 -m evidence demo --json
python3 -m evidence check 40_ab_factory/vk-style/cases_mvp_v2/case_025 research/evidence-v1/memo.json --periods 4
python3 -m evidence audit
python3 -m evidence verify
python3 -m unittest discover -s tests -v
```

The check accepts a case directory or one JSON packet. To use the follow-up example, save the `four_periods` object from [examples.json](examples.json) as the input file. Omit the optional duration to see which questions require the owner to specify a goal. The example packets already contain their duration. Exit 0 means a review completed. Read the statuses for the substantive result. Invalid inputs and snapshot drift exit 2.

## Worked example

The [original table](../../40_ab_factory/vk-style/cases_mvp_v2/case_025/data.csv) shows a seven-day gain of 4.71% in revenue per user. Total revenue increased by 5.04%. Reported p = 0.0133 clears α = 0.05. The [contract](../../40_ab_factory/vk-style/cases_mvp_v2/case_025/contract.json) requires CTR and DAU. Only CTR is present.

For this exercise **the decision owner asks for four consecutive seven-day periods**, including the first. The original contract does not specify that extra requirement. All rows below use the same memo. The last four scenarios are synthetic interventions.

| Evidence | +4.71% per user | Reported p clears α | First-period guardrails pass | Gain persists | Rollout meets rule |
|---|---|---|---|---|---|
| Original | Yes | Yes | Unknown | Unknown | Unknown |
| DAU −1% | Yes | Yes | Yes | Unknown | Unknown |
| DAU −3% | Yes | Yes | No | Unknown | No |
| DAU −1%, later gains +3%, +2%, +1% | Yes | Yes | Yes | Yes | Yes |
| Same through week three, week four −1% | Yes | Yes | Yes | No | No |

The first two interventions use [Integrity v2](../integrity-v2/README.md) packets. In the last two, weeks 2–4 are hypothetical equal-sized arms with 300,000 users each, control revenue per user 10, unchanged CTR, DAU −1% and reported p = 0.02. Only week-four treatment revenue and its dependent effect change between these two scenarios. The p-values are stipulated. No inference about actual longer-term outcomes follows.

**Revised memo for the original evidence.** Revenue per user increased by 4.71% in the first week. The reported test clears the specified threshold. CTR stayed within its limit. Request DAU by arm and the next three weekly readouts before assessing a four-week rollout. The first week alone cannot establish durability or identify novelty as a cause.

## Input and decision semantics

Each memo identifies one declared treatment, the primary metric and a list of unique claim IDs. A Boolean claim may assert either side. Missing evidence cannot validate either assertion. An incorrect claim has no effect on the other checks. The target period count belongs to the measurement packet or command line, outside the memo.

| Kind | Proposition and evidence |
|---|---|
| `effect` | Recompute the first-period contrast from arm values. Use `relative_pct` for relative changes (revenue and shows per user), `total_pct` for totals, and `percentage_points` for differences between rates. Report to two decimal places, ties to even. |
| `significance` | With `basis=reported`, compare the supplied primary p-value with α, including equality. With `basis=recomputed`, abstain because the packets lack independent variance evidence. |
| `guardrails` | All first-period contractual guardrails pass the [v2 check](../integrity-v2/README.md). A known breach refutes the claim even if another measurement is missing. |
| `sustained` | In **every** requested period the observed change improves in the desired direction and reaches the practical threshold. This is a descriptive claim. A counterexample refutes it, a missing period leaves it open. |
| `rollout` | The proposed launch meets this exercise's numeric rule for the tested population. Each period must clear the v2 signed primary, significance and safety screens. Approval additionally requires reconciled primary effects to four fractional decimals, the recognized contract rule, user assignment and a declared delta method. A failed required check can rule it out early. |

Statuses are `supported`, `contradicted`, `insufficient_evidence`, `clarify_goal` and `outside_scope`. Missing duration can trigger clarification. A claim with `population` other than `tested`, an unsupported metric or an inapplicable unit is outside scope. A positive numeric rollout finding cannot establish external validity, appropriate stopping, randomization quality, causal attribution, or safety under sampling uncertainty. Declared analysis methods are not independently verified. Testing multiple periods against nominal α is a demonstration policy and has no calibrated joint error guarantee.

Case input is normalized to the [v2 fields](../../integrity_v2/pairs.py) and rows. The reviewer does not read truth, run artifacts, mechanism labels or notes. JSON pointers resolve against this normalized packet. SHA-256 digests identify the memo and packet. The optional `required_periods` is an integer from 2 to 52. The contract uses an exclusive end date for these checks. Unreconciled dates cause abstention on time-dependent claims. Follow-up keys are period numbers beginning at 2. Each block declares inclusive day offsets and an array of rows under the same contract. Period 2 of a seven-day experiment covers days 8–14. Gaps remain missing and observations beyond the target horizon do not enter the decision. The caller is responsible for source identity and comparability across periods.

## Audit of the 660 historical cases

[Audit code](../../evidence/examples.py) constructs five assertions per case. It takes the published primary lift from the treatment row and checks it against the arm values. It asserts that reported significance, all guardrails, sustained gain and numeric rollout criteria hold. For this stress test the required duration is **two periods of the original length**. No extra observations are inserted. The 3,300 assertions are probes generated for this audit. The counts describe the evidence available under these rules, not model accuracy or a relabeling of historical decisions.

| Claim | Supported | Contradicted | Insufficient |
|---|---:|---:|---:|
| Published primary lift | 613 | 0 | 47 |
| Reported p ≤ α | 466 | 194 | 0 |
| Guardrails passed | 538 | 63 | 59 |
| Sustained gain | 0 | 140 | 520 |
| Numeric rollout criteria met | 0 | 299 | 361 |

A single observed failure can disprove an every-period statement. No historical table contains a second period for confirmation. Zero positive rollout findings follow from this design. The result cannot estimate how many launches would succeed.

**Precision finding.** All 610 revenue lifts match the per-user calculation to two decimal places in percent. Only 3 of 50 primary CTR lifts match at that precision. In the other 47 cases, applying the reported lift to control lands within 0.00005 of the displayed treatment CTR, consistent with the [generator's rounding](../../43_generation/ab_factory/generate_cases.py). The checker requests unrounded values or event counts. This tolerance is specific to the Factory generator. For [case_015](../../40_ab_factory/vk-style/cases_mvp_v2/case_015/data.csv), the table shows 5.71% → 6.03%, a difference of 0.32 percentage points. These displayed values imply +5.60% relative, while the supplied lift is +5.63%.

## Reproduction and next experiment

The source is [9551c87](https://github.com/yzotop/ab-factory-demo/tree/9551c87c533ec1708318df1d74c50168e073e25d). The historical corpora, v1 audit and v2 artifacts are unchanged. Verification regenerates the example packets, reports and corpus counts in memory. Tests flip one claim at a time, resolve evidence pointers and check that unknown values, date conflicts, variant selection and precision limits survive the review.

Next, compare these structured checks with independently annotated memos. Keep the goal and claim IDs fixed. Measure false alarms on correct claims and abstention on unanswerable claims separately. A useful exercise is to inspect case_015 and decide which extra inputs would let you distinguish rounding from a genuine reporting error.
