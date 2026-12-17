# AI Experiment Reviewer · design and four-week plan

Start with a memo and a proposed action. For each material claim, show what the experiment supports, what evidence is missing and what would change the decision. Keep [AB Atlas](https://github.com/yzotop/alexdavydov.github.io/blob/8fd2a5be4b93b0f62a8aca820e1ca0a3c3826d18/scripts/ab_atlas_review.md) and AB Factory in separate repositories. Only the offline coverage check, baseline and audit exist here today.

## Minimal interface

1. Adapters convert a Factory contract and CSV or an Atlas case and source packet to a versioned experiment record. Key it by dataset, revision, case ID and content digest. Carry goal, eligible population, assignment and analysis units, arm, time window, estimator, denominator, comparison, uncertainty, guardrail limits and provenance. Distinguish reported, recomputed, missing and immature observations. Keep reference labels in a separate evaluation store.
2. Extract claims from the input memo and proposed action. Give each a stable ID, exact quote, kind, metric and scope. Let a deterministic checker resolve source locators, recompute deltas in the right units, verify thresholds and detect missing observations. A source ID must resolve to a row and field or an identified passage. Record unsupported tools explicitly.
3. Let the reviewer propose statuses, citations and a revised memo. An independent controller checks every cited value and scope against the frozen evidence. Return supported, contradicted, insufficient evidence, clarify goal or outside experiment, plus explanation, missing inputs and next action. Treat unresolved claims as such. Require all applicable safety checks for a launch, allow an observed breach to stop rollout even if other data are missing, and preserve separate actions for each variant. Review thresholds with the decision owner.
4. Store input hash, source version, tool outputs, prompt, policy and model versions, elapsed time, cost and response. A scorer joins hidden references only after output is frozen. Use local Python functions first. Introduce MCP only if a second client needs the same tools across a process boundary and parity tests justify the maintenance cost.

Example output fragment for the [public case](README.md#a-review-of-case_025), illustrating the proposed schema:

```json
{
  "case": "cases_mvp_v2/case_025",
  "claim": "All guardrails passed",
  "status": "insufficient_evidence",
  "evidence": ["contract.json#/guardrails/1", "data.csv#header"],
  "missing": ["all/control/dau", "all/test/dau"],
  "reason": "Neither arm has DAU for the two percent drop limit.",
  "next_action": "Request both DAU values before authorizing rollout."
}
```

## Implementation order

| Week | Deliverable | Acceptance check |
|---|---|---|
| 1 · P0 | Freeze the current results. Use the coverage CLI, reproduce original runs, review the 59 incomplete launch recommendations and classify evidence availability by claim. Resolve policy scope, endpoint semantics and the distinction between missing and immature. | Original hashes and tests remain stable. Every gap has an ID, affected arms and a documented disposition or an explicit open question. |
| 2 · P0 | Create a separate version with paired complete, masked and breached guardrails. Generate measurements from explicit assumptions independently of labels. Include positive controls, negative uplift and vector cases. Remove direct hints from blind packets and check train/test separation by template and parent ID. | A paired test changes only the intended evidence. Missing DAU prevents approval, observed breaches remain visible, valid launches are possible. Report unresolved cases separately. |
| 3 · P1 | Implement the record, arithmetic tools, per-claim controller and CLI. Run constant strategies and the current rule on identical views. Add a model adapter only for an approved local or budgeted run. | End-to-end examples for case_025, a verified launch and a mixed multi-arm test. Reject invented citations and mismatched units. Preserve tool-only and full traces. |
| 4 · P2/P3 | Independently review the six Atlas memo pairs, then test blind variants. Walk through NextAfter (percent vs points), Wikimedia (activation vs retention) and the subscription goal switch. Prepare a product-review exercise. | Twelve individually scored memos with paired outcomes and source links. Record reviewer disagreements, actionability and time to decide. Keep real and synthetic results separate. |

## Evaluation discipline

Report counts and denominators for unsupported launches per proposed launch, false stops per proposed stop, missed errors per incorrect claim and false alerts per supported claim. Track missing-field precision and recall, valid citation and entailment rates, abstention recall on unanswerable items and coverage on answerable ones. Report class confusion, paired changes and per-family results alongside overall agreement. A missing positive class makes launch recall undefined. A reference disagreement alone cannot establish real-world harm.

Compare constants, frozen rule, model alone, model with tools and model with tools plus controller on the same serialized inputs. Hold model settings fixed across model arms, log unavailable arms, and report tool failures separately. Measure repeated-run consistency, cost per review and median and p95 latency when runs exist. Ask product reviewers whether the proposed next action is feasible and whether they would change the memo. Six pairs support a pilot only.

**Practice exercise.** Write a paired test for case_025 in a temporary copy. Supply hypothetical DAU observations for both arms, first within the limit and then with a 3% decline. Explain why all three versions have identical revenue evidence, why two have complete coverage, and why none alone establishes persistence.
