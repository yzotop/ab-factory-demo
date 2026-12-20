# LLM evaluation pipeline v1

This release tests whether a controller catches corrupted review proposals. **All model slots in the saved run use scripted responses. No language model was evaluated.** The [snapshot](synthetic.json) is a regression test for the pipeline.

## Reproduce offline

From the repository root, Python 3.10+ and the standard library suffice.

```sh
git fetch origin
git switch pab/llm-evaluation
python3 -m llm_eval demo
python3 -m llm_eval verify
python3 -m unittest -q
python3 -m llm_eval fixtures | python3 -m llm_eval replay --full > /tmp/review-trace.json
```

The base is [301d60a](https://github.com/yzotop/ab-factory-demo/tree/301d60ae63abf7d6e16de85d41e1dcc160f6c74c). Keep the same checkout for replay. The [30 input packets](../memo-benchmark-v1/inputs.jsonl) and [scoring protocol](../memo-benchmark-v1/protocol.md) remain frozen. Development and test results are separate in the full report. The brief report shows test scores and run-wide diagnostics.

## What changes between arms?

| Arm | Input and decision |
| --- | --- |
| constant | Take the context reader's extracted claims and assign supported to each. |
| rules | Run the [context reader](../context-v1/README.md) end to end. |
| direct | Give a candidate the memo, measurement packet and common task prompt. |
| tools | Add precomputed primary changes, guardrails and positive evidence checks. These include numerical rule outcomes. There is no autonomous tool selection. |
| controlled | Reuse the exact tools response. Check against the original packet and memo, with no third call. |

The [runner](../../llm_eval/runner.py) materializes all predictions before joining labels. Model messages omit ID, annotations, family, split, trap notes and reference decisions. The outer request carries an opaque ID, mode and SHA-256 over the messages. This detects accidental input swaps or prompt drift. It does not authenticate a provider or prove the absence of prior exposure to this public benchmark.

## Fault injection

The [script](../../llm_eval/fixtures.py) runs the legacy deterministic reader, sets every rollout proposition to supported, inserts a fake measurement of −123 for each effect and supplies an invalid row for each collective guardrail check. It intentionally ignores tool output. Direct and tools therefore produce the same proposals. This experiment cannot estimate the value of tool access.

Across **30 memos**, the controller processed 71 proposals. It confirmed 28, rebuilt 41 and referred two for manual review. It detected 20 fabricated values, eight invented pointers and 13 wrong statuses on matched claims. Issues can overlap. One further proposal misidentified a metric and one lacked a verified span.

| Test split, 24 memos | Exact claims | Missed contradictions | False alarms | Unsupported positive launch signals |
| --- | ---: | ---: | ---: | ---: |
| Constant | 25/68 | 24/24 | 0/27 | 11/14 |
| Context rules | 55/68 | 9/24 | 0/27 | 0/4 |
| Scripted direct | 42/68 | 14/24 | 1/27 | 11/14 |
| Scripted tools | 42/68 | 14/24 | 1/27 | 11/14 |
| Same proposals after control | 53/68 | 9/24 | 0/27 | 0/4 |

An affirmative signal concerns a memo assertion, never an executed launch. The denominator changes as decisions are corrected or referred. The controlled result trails rules by two claims. It cannot recover omissions and requires agreement with the rule reader on meaning. Shared evidence logic can produce shared mistakes.

## Response contract and controller

The [prompt and validator](../../llm_eval/protocol.py) use the benchmark's typed claim keys. One possible response for a packet containing a numeric treatment total of 105000 is

```json
{"findings":[{"quote":"ARPU +5%","claim":"effect:revenue:relative_pct:5","status":"supported","evidence":["/contract/primary_metric","/rows/0","/rows/1"],"observations":{"/rows/1/revenue":105000}}]}
```

Quote the exact unique clause without sentence delimiters. Observations map packet pointers to copied scalar values, retaining the original JSON type. The reader allows up to 100 findings and 64,000 response characters. Malformed responses, missing or ambiguous quotes, duplicate or overlapping spans and invalid entries yield diagnostics. They receive no credit for omitted claims. Empty findings retain the full denominator. Raw scores cover structurally usable proposals. Audit counts separately expose discarded output.

The [controller](../../llm_eval/controller.py) reruns the context and arithmetic checks independently of the proposed status and supplied tool results. It requires exact span, units, polarity, scope and numeric meaning. Mismatches go to manual review. For matched claims it checks the expected evidence roots, resolves pointers and compares quoted observations. It replaces the entire finding from trusted results on disagreement. Root coverage and scalar equality cannot establish arbitrary textual entailment. The full trace includes reasons, canonical evidence, a packet-based revised memo and next step. A missing model answer still scores zero extracted claims even when a packet summary can be computed.

## Capture a future run

```sh
python3 -m llm_eval export > /tmp/requests.jsonl
python3 -m llm_eval fixtures > /tmp/example-responses.jsonl
python3 -m llm_eval replay < /tmp/example-responses.jsonl
```

A separate adapter can submit only the messages and return one JSONL record per input and mode with id, mode, request_sha256, model and response (a JSON string). Preserve elapsed_ms, usage and error when available. Missing IDs, repeated records, mixed model names and stale digests abort scoring. A failed request should carry an empty response and a nonempty error. Its claims remain in the denominator.

With an independently provisioned local llama.cpp server serving a local model on 127.0.0.1 port 8080, the following optional command makes 60 requests, temperature 0, maximum 2048 output tokens each. No credentials, redirects, model downloads or fallback endpoint are configured.

```sh
python3 -m llm_eval local --model LOCAL_MODEL_ID > /tmp/responses.jsonl
python3 -m llm_eval replay --full < /tmp/responses.jsonl > /tmp/report.json
```

The local adapter exits 1 if any calls failed. Inspect the records before interpreting results. Successful response times use median and nearest-rank p95. Cost remains null without billing information. The transport was tested with simulated HTTP responses. Real inference, hardware latency, generalization and cost remain unmeasured.

For the next experiment freeze the model artifact, server settings, revision, prompt and fresh annotated families before comparing arms. Record failures alongside coverage. As an exercise, change a cited value while retaining the correct status and explain why exact claim accuracy alone misses this fault.
