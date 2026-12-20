"""The pilot must replay without a server or model weights."""

import json
from hashlib import sha256
import unittest
from unittest.mock import patch

from llm_eval.pilot import HERE, MODEL, diagnose, summarize
from llm_eval.runner import read_records
from llm_eval.protocol import PROMPT
from memo_benchmark.corpus import compact, load_inputs


class PilotTests(unittest.TestCase):
    def test_empty_and_broken_outputs_remain_counted(self):
        entry = next(iter(load_inputs().values()))
        for record, reason in [
            (dict(error="TimeoutError"), "failed"),
            (dict(response='{"findings":[', finish_reason="length"), "invalid_envelope"),
            (dict(response='{"findings":[]}', finish_reason="stop"), "valid_envelope"),
            (dict(response='{"findings":[{}]}'), "malformed_items"),
        ]:
            counts = diagnose(entry, record)
            self.assertEqual(counts["calls"], 1)
            self.assertEqual(counts[reason], 1)
            self.assertEqual(counts["usable_responses"], 0)

    def test_invented_quote_does_not_count_as_usable(self):
        entry = next(iter(load_inputs().values()))
        finding = dict(quote="Absent from every memo", claim="sustained:true", status="supported",
                       evidence=[], observations={})
        counts = diagnose(entry, dict(response=compact(dict(findings=[finding]))))
        self.assertEqual(counts["typed_items"], 1)
        self.assertEqual(counts["absent_quotes"], 1)
        self.assertEqual(counts["usable_items"], 0)

    def test_full_prompt_echo_requires_verbatim_match(self):
        template = PROMPT[PROMPT.index('{"findings"'):PROMPT.index(". This example")]
        entry = next(iter(load_inputs().values()))
        counts = diagnose(entry, dict(response=template))
        self.assertEqual(counts["verbatim_example"], 1)
        self.assertEqual(counts["example_with_absent_quote"], 1)
        changed = diagnose(entry, dict(response=template.replace("ARPU", "CTR")))
        self.assertEqual(changed["verbatim_example"], 0)

    @patch("llm_eval.runner.HTTPConnection", side_effect=AssertionError("unexpected inference"))
    def test_frozen_run(self, _):
        inputs = load_inputs()
        with (HERE / "responses.jsonl").open(encoding="utf-8") as stream:
            records = read_records(stream, inputs)
        self.assertEqual(len(records), 60)
        self.assertEqual({row["model"] for row in records.values()}, {MODEL})
        result = summarize(inputs, records)
        result["responses_sha256"] = sha256((HERE / "responses.jsonl").read_bytes()).hexdigest()
        self.assertEqual(result, json.loads((HERE / "summary.json").read_text(encoding="utf-8")))
        for mode in ("direct", "tools"):
            self.assertEqual(result["diagnostics"][mode]["calls"], 30)
        for arm in result["test"].values():
            self.assertEqual(arm["end_to_end"]["total"], 68)
            self.assertEqual(arm["missed_errors"]["total"], 24)
