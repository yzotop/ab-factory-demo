# Memo Benchmark v1 · Where does the reviewer lose a claim?

The [rule-based reviewer](../memo-v1/README.md) correctly extracted and checked **53 of 68 claims** across 24 test memos. It missed **9 of 24 incorrect claims**. One of its five affirmative launch signals came from a sentence the author explicitly wanted removed.

[Protocol and evidence calculations](protocol.md) · [Inputs](inputs.jsonl) · [Annotations](gold.tsv) · [Predictions](baseline.jsonl) · [Scores](summary.json) · [Disagreements](errors.jsonl)

## Two mistakes worth inspecting

**A discarded recommendation, m21.2.** The [memo](inputs.jsonl#L21) says “Уберите из записки фразу ниже.” followed by “Можно запустить в изученной группе.” The numbers pass for the tested group. The reviewer treats the discarded text as an active recommendation and supports it. The author's actual proposal concerns the entire audience and goes unrecognized. That yields one spurious endorsement and one missed scope warning. The reviewer did not execute a rollout.

**A secondary p-value, m22.1.** The [memo](inputs.jsonl#L29) introduces CTR on one line and gives “p = 0,08” on the next. The table reports 0.08 for CTR and 0.02 for revenue. The reader loses the metric across the newline and incorrectly challenges a correct number. An accurate numerical comparison can still produce a false alarm.

## Results

All numbers below are from the six new test families. The six development memos on two familiar historical experiments scored 16/16 separately. Eight additional controls across both splits are questions, instructions, discarded text or conditions.

| Test measure | Count | Rate |
| --- | ---: | ---: |
| Exact extraction among proposed claims | 53/55 | 96.4% |
| Exact extraction among reference claims | 53/68 | 77.9% |
| Correct status given exact extraction | 53/53 | 100% |
| Exact extraction and status together | 53/68 | 77.9% |
| Missed errors among contradicted claims | 9/24 | 37.5% |
| False contradiction among supported claims | 1/27 | 3.7% |
| Correct reason to abstain among unresolved claims | 14/17 | 82.4% |
| Decisive answers on unresolved claim spans | 0/17 | 0% |
| Spurious assertions on nonclaim controls | 1/6 | 16.7% |
| Unsupported affirmative launch signals | 1/5 | 20% |
| Unsupported negative launch signals | 0/5 | 0% |

Of the 15 missed or misinterpreted claims, nine received manual referral on the exact span, five lacked an exact span and one was bound to the wrong metric. Three unresolved claims received no correct abstention. The [error ledger](errors.jsonl) also includes the extra assertion on the discarded draft. A contradiction on a supported span counts as a false alarm even when the metric was wrong.

Holding the baseline's extracted spans and meanings fixed, assigning every proposed claim “supported” scored 24/68, assigning “contradicted” scored 15/68, and assigning “insufficient evidence” scored 6/68. These are constant status comparisons. They have the same extraction failures as the baseline.

### The paired cases are easier

Six identical-text pairs test changes to denominators, missing retention, significance at the threshold, a second-week reversal, CTR direction and the required horizon. Both sides were correct for 14/14 changed statuses and 4/4 stable statuses. The shorter controlled formulations account for 36/68 test claims.

A **post-run descriptive breakdown** in `by_design` shows 36/36 correct on paired examples and 17/32 on unpaired examples. The latter include longer paraphrases and cross-sentence context. Wording and claim mix both vary, so this difference cannot isolate a causal effect of phrasing.

## Reproduce from the repository root

Python 3.10+ with the standard library. No API calls, extra packages or writes to historical data.

```sh
git fetch origin
git switch pab/memo-benchmark
python3 -m memo_benchmark verify
python3 -m unittest -q
python3 -m memo_benchmark predict | python3 -m memo_benchmark score
python3 -m memo_benchmark score --errors < research/memo-benchmark-v1/baseline.jsonl
```

The [inputs, references and protocol](https://github.com/yzotop/ab-factory-demo/commit/0b9ba3664321c7781c105bb3094125bd28a3719f) were committed before the first run. The [reviewer](https://github.com/yzotop/ab-factory-demo/tree/1aacab87eeee9ef766490771037574efd88d7183/reviewer) is unchanged. Verification checks the SHA-256 digests of inputs and annotations and reproduces the prediction, score and error files in memory. Use this branch revision to reproduce v1 after changing the reader elsewhere.

### Compare another extractor

Give the candidate only the packet and text from each input. Keep the ID for joining. Save one JSON object per line using the [baseline format](baseline.jsonl). Then pipe that file to `python3 -m memo_benchmark score`. The scorer requires one response per ID. Use an empty findings list for no output. The prediction step can run with the gold file absent. This separation prevents accidental label use in the adapter. The public files are visible to anyone with repository access.

Each finding carries `start`, `end`, `claim` and `status`. Offsets are Python character indices into the original memo, excluding the end. Use the keys in the [protocol](protocol.md) and [examples](gold.tsv). For example, `p_value:ctr:=:0.08` explicitly binds CTR, while `p_value:=:0.08` defaults to the primary metric. Map manual referrals to claim `-` and status `unparsed`. Rates with no denominator are null. Exact boundary mismatches cost recall and any extra proposed assertions cost precision. Spurious controls and false alarms use exact spans. The scorer separately records unmatched extra spans.

## Limits and next experiment

The synthetic memos and references were authored in one pass with knowledge of the parser. Labels come from the policy and packet arithmetic. Independent expert review remains open. The pilot estimates neither live product impact nor LLM performance. Launch signals here reflect individual assertions, including negated criteria. The final meeting note, citations and operational decisions require separate evaluation.

Keep v1 as a regression suite. Build fresh development examples for attributed quotes, corrections and metric scope across sentences. Have another annotator review an unseen family split before making generalization claims. Compare future readers against exactly the same measurements and report abstention separately from parse failures.

**Exercise.** Inspect m22.1. Move “CTR” onto the p-value line and predict what the current parser will return. Explain which evidence would distinguish an unsupported metric from a wrong value.
