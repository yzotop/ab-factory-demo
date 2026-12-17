# Memo benchmark v1 · scoring protocol

Freeze these synthetic inputs and annotations before running the baseline at
[1aacab8](https://github.com/yzotop/ab-factory-demo/tree/1aacab87eeee9ef766490771037574efd88d7183).
The author knew the existing parser. References were specified manually from the evidence and policy, without calling the reviewer to generate them. There is no independent human adjudication. This is a public challenge set for finding failure modes.

## Data

[Inputs](inputs.jsonl) contain only an opaque ID, memo and normalized measurement packet. IDs use the first 12 hex digits of SHA-256 over compact, sorted-key UTF-8 JSON for [packet, text], with literal non-ASCII characters. Do not pass IDs, split, family, pair, labels or rationales to the reviewer. Produce predictions before joining [annotations](gold.tsv). One tab-separated row identifies one proposition or nonclaim control. Offsets are half-open Python Unicode character positions. Sentence delimiters are excluded from assertions. Claim keys encode kind and applicable metric, unit, operator, basis, population, value or polarity. Compare decimal values numerically. Unqualified significance and p refer to the primary metric. Explicitly scoped secondary p uses a metric after the kind. Unqualified launches refer to the tested population.

- **Development** includes six new memos on two previously seen [historical packets](../evidence-v1/README.md), cases 025 and 015 with a two-period goal.
- **Test** includes 24 memos in six new experiment families, 68 claims and six nonclaim controls. Each family has four memos including one identical-text pair with different evidence. Hold out entire families. Score development and test separately. No tuning on test. The two splits can share ordinary phrases.
- Counts are fixed probes with repeated evidence. Avoid estimates of population accuracy or significance tests treating them as independent samples.

## Evidence policy

Apply the [structured policy](../evidence-v1/README.md) to literal assertions. First period unless stated otherwise. A reported p-value at alpha passes. A claim about independently computing significance needs variance information. Negative safety assertions require evidence of a breach. Broad launch claims exceed the evidence even if a launch in the tested segment passes. A question, instruction, discarded draft or conditional launch does not assert an unconditional recommendation.

New packets use a weekly user-level contract, 1% practical gain, inclusive 2% guardrail drop limit and alpha 0.05. Significance values are stipulated. Two periods are required unless unspecified. The pair interventions and arithmetic are as follows.

| Family | Evidence contrast |
| --- | --- |
| denominator | Control 100000 / 10000. Test 115500 / 11000 vs 115500 / 10000. ARPU gains 5% vs 15.5%, total gain fixed at 15.5%. |
| retention | Control 50%, treatment missing vs 48%. A two-point fall is a 4% relative breach. |
| threshold | First p changes from .05 to .051, second stays .05. DAU sits exactly at the limit. Both periods gain 5%. |
| reversal | Second-week per-user gain changes from +5% to −2%. The first week's CTR p is .08, revenue p is .02. |
| units | CTR 4% to 4.2% vs 3.8%, or ±0.2 percentage points and ±5% relative. |
| scope | Same two passing weeks. The required duration is absent vs explicitly two weeks. Availability alone does not set the goal. |

## Locked metrics

Align by exact span, then by semantic key. Unmatched, unparsed and misinterpreted claims earn no end-to-end credit. Count extra predictions separately. Report extraction precision and recall, exact status over all claims and conditional on correct extraction, plus confusion counts and per-family results. Report both-correct pairs for changed and invariant reference statuses.

A missed error is any contradicted reference without the correct typed contradiction. A false alarm is an explicit contradiction on a supported span, even when the parser chose the wrong metric. On unresolved references report exact reason, any correctly scoped abstention, and decisive answers separately. Manual referral alone earns no abstention credit. For each affirmative launch prediction require a matching supported launch with the same scope. Count unsupported endorsements per endorsement. Apply the symmetric rule to negative decisions. These are claim-level signals, separate from the final rewritten note. Report counts with denominators. An empty denominator is undefined.
