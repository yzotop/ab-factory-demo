# Context-aware review · P1.3

The local demo, browser and CLI now use [source context](../../reviewer/context.py) by default. The [original benchmark](../memo-benchmark-v1/README.md) continues to run the legacy path. Its predictions and references are unchanged.

## Try the two regressions

Run from the repository root with Python 3.10+ and the standard library.

```sh
printf 'Уберите из записки фразу ниже.\nМожно запустить в изученной группе.\nМоя рекомендация — включить на 100%% аудитории.\n' | python3 -m reviewer check research/context-v1/packet.json -
printf 'По защитной метрике CTR получили:\np = 0,11.\n' | python3 -m reviewer check research/context-v1/packet.json - --json
python3 -m memo_benchmark.context_eval verify
python3 -m memo_benchmark verify
python3 -m unittest -q
```

The first example leaves the discarded sentence visible for manual review and marks the live proposal outside scope. The second checks CTR p = 0.11. The primary revenue p is 0.012. The fixture assumes two passing weeks, with a 4% increase in revenue per user each week. A numeric rollout screen still describes the evidence for the tested population independently of the memo.

## Matched comparison

[Results](comparison.json) · [Runner](../../memo_benchmark/context_eval.py) · [Tests](../../tests/test_context.py)

| Frozen v1 test measure | Original | Context |
| --- | ---: | ---: |
| Exact span, meaning and status | 53/68 | 55/68 |
| Missed incorrect assertions | 9/24 | 9/24 |
| False alarms | 1/27 | 0/27 |
| Correct abstention reason | 14/17 | 15/17 |
| Unsupported affirmative launch signals | 1/5 | 0/4 |
| Unsupported negative launch signals | 0/5 | 0/5 |
| Changed pairs correct on both sides | 14/14 | 14/14 |
| Invariant pairs correct on both sides | 4/4 | 4/4 |

The new path excludes the discarded sentence m21.2, recognizes the broader scope of m21.3 and binds m22.1 to CTR. Removing a spurious proposal reduces the affirmative denominator by one. The two extra correct claims do not resolve any of the nine missed contradictions. Both readers score 16/16 on development claims.

[Targeted probes](probes.tsv) use a [new packet](packet.json) and 18 target spans in 16 short memos. Both were pinned at [ae9d19c](https://github.com/yzotop/ab-factory-demo/commit/ae9d19c) before implementation. The original reader passed 3/18, the context reader 18/18. Each row scores only its target. A nonclaim control, including ambiguous attribution in probe 14, passes when no recognized claim overlaps it. Other targets require the exact span, normalized key and status. These probes were visible during development and v1 was used for diagnosis. Neither result estimates performance on unseen text.

## Decisions and limits

- Keep the original quote and offsets. Suppressions have an explicit reason and remain visible as manual referrals. A correction replaces a preceding recognized assertion of the same kind and metric. Corrections with unrelated metrics leave both checks intact.
- A nearby metric name can bind a p-value across a line break. A blank line resets the binding. Multiple recognized names trigger manual review. A secondary metric requires a matching guardrail and its own reported p. The primary threshold cannot independently establish significance for a guardrail.
- Before checking a proposed launch, a separate deterministic veto compares the original source span, sentence context, polarity and audience with the parsed proposal. It shares vocabulary with the reader. It cannot guarantee correct attribution. The numerical rule still has to pass for a positive finding.
- These are local Russian language rules. Nested quotations, arbitrary paraphrases, remote references, unknown metric aliases and multi-sentence conditions can still fail. The meeting note remains a fresh summary of the packet. Its quality is outside this evaluation.

Next, collect independently worded contradictions and corrections with external annotation. Keep this fixture for regression. Evaluate whether extra extraction coverage reduces missed errors without increasing spurious launches. For practice, remove the CTR heading from the second example and explain why the same p-value changes status.
