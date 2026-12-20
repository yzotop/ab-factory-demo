"""Offline contract and controller tests, including an emulated local server."""

import json
import unittest
from unittest.mock import patch

from evidence.examples import examples
from llm_eval.controller import resolve, verify
from llm_eval.fixtures import NAME, scripted
from llm_eval.protocol import proposals, request
from llm_eval.runner import collect, compare, local, read_records, telemetry
from memo_benchmark.corpus import compact, load_inputs

INPUTS = load_inputs()
PACKET = examples()["original"]
ENTRY = dict(text="ARPU +4,71%. Можно запустить.", packet=PACKET, id="sample")
LIFT = dict(quote="ARPU +4,71%", claim="effect:revenue:relative_pct:4.710",
            status="supported", evidence=["/contract/primary_metric", "/rows/0", "/rows/1"],
            observations={"/rows/1/revenue": PACKET["rows"][1]["revenue"]})


def control(entry, *items):
    valid, errors = proposals(entry, compact({"findings": items}))
    if errors:
        raise AssertionError(errors)
    return verify(entry, valid)


class VerificationTests(unittest.TestCase):
    def test_reconstruct_and_correct(self):
        out = control(ENTRY, dict(LIFT, status="contradicted"))
        self.assertEqual(out["trace"][0]["issues"], ["wrong_status"])
        self.assertEqual(out["findings"][0]["status"], "supported")
        self.assertIn("DAU", out["next_step"])
        self.assertEqual(control(ENTRY, LIFT)["trace"][0]["action"], "confirm")

    def test_no_invented_citations_or_values_in_released_evidence(self):
        for change, issue in [
            (dict(evidence=["/rows/10"]), "invented_pointer"),
            (dict(evidence=["/contract/unit"]), "unrelated_pointer"),
            (dict(evidence=[]), "no_citation"),
            (dict(observations={"/rows/1/revenue": 99999}), "invented_value"),
            (dict(observations={"/rows/1/ctr": PACKET["rows"][1]["ctr"]}), "unrelated_pointer")
        ]:
            trace = control(ENTRY, dict(LIFT, **change))["trace"][0]
            self.assertIn(issue, trace["issues"])
            self.assertEqual(trace["action"], "replace")
            self.assertEqual(trace["evidence"], LIFT["evidence"])

    def test_pointer_bounds(self):
        for path in ["", "rows/0", "/rows/-1", "/rows/01", "/rows/1/ctr/0", "/truth"]:
            with self.assertRaises((ValueError, KeyError)):
                resolve(PACKET, path)

    def test_reject_changed_number_metric_and_unit(self):
        for key in ["effect:revenue:relative_pct:5", "effect:ctr:relative_pct:4.71",
                    "effect:revenue:total_pct:4.71"]:
            result = control(ENTRY, dict(LIFT, claim=key))
            self.assertFalse(result["findings"])
            self.assertEqual(result["trace"][0]["issues"], ["claim_mismatch"])

    def test_scope_and_draft_veto(self):
        claim = dict(LIFT, quote="Можно запустить", claim="rollout:tested:true", observations={})
        self.assertEqual(control(ENTRY, claim)["findings"][0]["status"], "insufficient_evidence")
        for text in ["Удалите следующую фразу. Можно запустить.", "Можно запустить на всех."]:
            entry = dict(ENTRY, text=text, packet=examples()["four_periods"])
            self.assertFalse(control(entry, claim)["findings"])
        broad = dict(claim, quote="Можно запустить на всех", claim="rollout:all:true")
        self.assertEqual(control(entry, broad)["findings"][0]["status"], "outside_scope")

    def test_quote_binding_and_overlap(self):
        for items in [[LIFT, LIFT], [LIFT, dict(LIFT, quote="ARPU")], [dict(LIFT, quote="missing")]]:
            results, errors = proposals(ENTRY, compact({"findings": items}))
            self.assertFalse(results)
            self.assertTrue(errors)
        duplicate = dict(ENTRY, text=ENTRY["text"] * 2)
        self.assertFalse(proposals(duplicate, compact({"findings": [LIFT]}))[0])

    def test_bad_json_and_partial_failures(self):
        for raw in ["null", "[]", '{"findings":[],"findings":[]}', '{"findings":[NaN]}', "x" * 64001]:
            self.assertEqual(proposals(ENTRY, raw), ([], ["invalid_response"]))
        valid, errors = proposals(ENTRY, compact({"findings": [LIFT, {}, dict(LIFT, claim="rollout:all:maybe")]}))
        self.assertEqual(len(valid), 1)
        self.assertEqual(errors, ["invalid_finding"] * 2)


class PipelineTests(unittest.TestCase):
    def test_blind_messages_and_consistent_inputs(self):
        for entry in INPUTS.values():
            direct, tools = (request(entry, m) for m in ("direct", "tools"))
            plain, enriched = [json.loads(r["messages"][1]["content"]) for r in (direct, tools)]
            self.assertEqual(set(plain), {"text", "packet"})
            self.assertNotIn("notes", plain["packet"]["contract"])
            self.assertIn("changes", enriched.pop("calculations"))
            self.assertEqual(plain, enriched)
            self.assertNotEqual(direct["request_sha256"], tools["request_sha256"])

    def test_same_tools_response_and_fixed_denominators(self):
        rows = list(collect(INPUTS, NAME, scripted))
        self.assertEqual(len(rows), 60)
        report = compare(INPUTS, read_records(map(compact, rows), INPUTS))
        self.assertEqual(report["issues"]["invented_value"], 20)
        self.assertEqual(report["issues"]["invented_pointer"], 8)
        for split in report["scores"].values():
            self.assertEqual(split["test"]["end_to_end"]["total"], 68)
        for arm, unsafe in [("tools", 11), ("controlled", 0)]:
            score = report["scores"][arm]["test"]
            self.assertEqual(score["unsupported_launch_signals"]["endorse"]["count"], unsafe)

    def test_no_silent_mixing(self):
        inputs = {"sample": ENTRY}
        a, b = collect(inputs, NAME, scripted)
        for records in [[a], [a, a], [a, dict(b, model="other")], [a, dict(b, request_sha256=a["request_sha256"])]]:
            with self.assertRaises(ValueError):
                read_records(map(compact, records), inputs)

    def test_telemetry_excludes_failed_requests(self):
        records = {(i, "tools"): dict(elapsed_ms=i, error=None) for i in range(1, 21)}
        records[21, "tools"] = dict(elapsed_ms=1000, error="timeout")
        result = telemetry(records, "tools")
        self.assertEqual((result["median_ms"], result["p95_ms"], result["failures"]), (10.5, 19, 1))
        self.assertIsNone(result["cost_usd"])

    def test_adapter_failure_keeps_input(self):
        def timeout(req, model):
            raise TimeoutError
        rows = list(collect(INPUTS, "timeout", timeout))
        report = compare(INPUTS, read_records(map(compact, rows), INPUTS))
        self.assertEqual(report["issues"]["tools/adapter_error"], 30)
        self.assertEqual(report["scores"]["controlled"]["test"]["missed_errors"]["count"], 24)

    @patch("llm_eval.runner.HTTPConnection")
    def test_local_wire_format(self, http):
        response = http.return_value.getresponse.return_value
        response.status = 200
        response.read.return_value = b'{"choices":[{"message":{"content":"{}"}}]}'
        req = request(ENTRY, "direct")
        self.assertEqual(local(req, "test")["response"], "{}")
        http.assert_called_once_with("127.0.0.1", 8080, timeout=120)
        body = json.loads(http.return_value.request.call_args.args[2])
        self.assertEqual(body["messages"], req["messages"])
        self.assertNotIn("id", body)
        response.status = 302
        with self.assertRaises(ValueError):
            local(req, "test")
