# Qwen CPU pilot · 60 valid JSON envelopes, zero exact claims

Qwen2.5-0.5B-Instruct Q4_K_M returned all 60 responses within the timeout. **40 responses reproduced the complete formatting example verbatim.** The example's quote “ARPU +5%” was absent from the corresponding memo in all 40 cases. Keep the rule-based reviewer as the default.

[Pre-run plan](plan.md) · [Actual responses](responses.jsonl) · [Machine-readable scores](summary.json) · [Replay and inference instructions](reproduce.md) · [Prompt](../../llm_eval/protocol.py)

## What was measured

Each of 30 frozen synthetic Russian memos was submitted twice, once with the measurement packet alone and once with the same packet and precomputed checks. The controlled arm reused the second answer. We kept the [v1 scoring protocol](../memo-benchmark-v1/protocol.md), including exact source spans, normalized claim keys and statuses. No retries, output repair, gold prompts or paid inference. Six development memos and 24 test memos are scored separately.

| Arm | Dev exact | Test exact | Missed incorrect claims on test | Unsupported affirmative launch signals on test |
| --- | ---: | ---: | ---: | ---: |
| Constant supported on rule spans | 5/16 | 25/68 | 24/24 | 11/14 |
| Context rules | 16/16 | 55/68 | 9/24 | 0/4 |
| Qwen direct | 0/16 | 0/68 | 24/24 | Undefined (no proposals) |
| Qwen with checks | 0/16 | 0/68 | 24/24 | Undefined (no proposals) |
| Same answer after control | 0/16 | 0/68 | 24/24 | Undefined (no proposals) |

All three model paths also missed all 17 required abstention reasons on test. Missing output receives no credit. Zero proposed launches cannot establish safety. The controlled arm had only one structurally usable finding to review across both splits. This run cannot establish whether the controller generally improves model decisions.

## Where the responses failed

| Diagnostic across both splits | Direct | With checks |
| --- | ---: | ---: |
| Valid findings envelope | 30/30 | 30/30 |
| Verbatim copy of the prompt example | 15/30 | 25/30 |
| Proposed items | 31 | 31 |
| Rejected at field or claim validation | 7 | 1 |
| Typed items with absent quote | 24 | 27 |
| Rejected for overlapping source spans | 0 | 2 |
| Usable before semantic checks | 0 | 1 |

The copy diagnostic was added after inspecting the first outputs. It compares the entire decoded response string, including whitespace, against the JSON example in the system prompt. Fifteen memos elicited a copy in both modes, ten only with checks and five in neither mode. This is descriptive. The pilot did not randomize prompt examples or test their removal.

[Compare the last two responses](responses.jsonl#L59). The source said “CTR снизился на 5%”. The direct response reproduced both observed rates, 0.040 and 0.038, and the correct quote, but its claim key lacked the required unit. The second response encoded **+5 percentage points** and reported a treatment CTR of 10000. The actual change was **−5% relative**, or **−0.2 percentage points**. The controller referred the claim because the meaning differed. It stopped before auditing the claimed measurement. Strict zero credit on this example coexists with some correct text and numbers.

## Runtime

Capture took 418.2 seconds with six concurrent workers. All 60 calls finished with stop, without timeout or length truncation. The CPU-only llama.cpp server ran on loopback. API spend was zero. Hardware cost is unmeasured.

| Mode | Prompt tokens | Completion tokens | Median latency | p95 latency |
| --- | ---: | ---: | ---: | ---: |
| Direct | 20,765 | 2,442 | 37.403 s | 93.379 s |
| With checks | 29,849 | 2,218 | 36.382 s | 66.604 s |

These are request times under load. Each worker called direct first. Caching and batching confound timing comparisons.

## Next experiment

Test the failure at the extraction boundary before changing model size. On fresh development memos, compare the current example with a schema-only prompt under the same decoding settings. Then separately test selecting numbered clauses instead of regenerating Russian quotes. Score exact binding, schema failures and wrong units before launching another full run. Retain these public cases for regression. This one small model, quantization and English prompt cannot represent other model configurations or general Russian reasoning ability.

**Exercise.** For the last memo, score the direct answer separately for quote fidelity, numeric evidence, claim representation and final status. Which errors could an adapter safely correct without guessing the author's intended unit?
