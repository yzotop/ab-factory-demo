"""Check frozen data, blind inference, hostile predictions and denominator accounting."""

import json
import subprocess
import sys
import unittest
from collections import defaultdict
from copy import deepcopy
from decimal import Decimal
from unittest.mock import patch

from evidence.examples import SOURCE, from_folder
from memo_benchmark.baseline import predict
from memo_benchmark.corpus import ROOT, canonical, compact, load_gold, load_inputs, read_predictions
from memo_benchmark.score import evaluate, ratio


class CorpusTests(unittest.TestCase):
    def setUp(self):
        self.inputs = load_inputs()
        self.gold = load_gold(self.inputs)

    def test_split_and_spans(self):
        families, packets = defaultdict(set), defaultdict(set)
        self.assertEqual(len(self.inputs), 30)
        for key, rows in self.gold.items():
            entry = self.inputs[key]
            split = rows[0]["split"]
            family = rows[0]["family"]
            families[split].add(family)
            packets[split].add(compact(entry["packet"]))
            last = 0
            for row in rows:
                self.assertEqual((row["family"], row["split"]), (family, split))
                self.assertGreaterEqual(row["span"][0], last)
                last = row["span"][1]
                self.assertTrue(row["basis"])
            if split == "dev":
                self.assertEqual(entry["packet"], from_folder(SOURCE / family, 2))
        self.assertEqual((len(families["dev"]), len(families["test"])), (2, 6))
        self.assertFalse(families["dev"] & families["test"])
        self.assertFalse(packets["dev"] & packets["test"])

    def test_interventions_are_isolated(self):
        pairs = defaultdict(list)
        for key, rows in self.gold.items():
            if rows[0]["pair"] != "-":
                pairs[rows[0]["pair"]].append(key)
        changes = {
            "size": ["rows/1/n_users", "rows/1/revenue_effect_relative"],
            "missing": ["rows/1/retention"],
            "alpha": ["rows/1/revenue_p_value"],
            "week": ["followup/2/rows/1/revenue", "followup/2/rows/1/revenue_effect_relative"],
            "sign": ["rows/1/ctr", "rows/1/ctr_effect_relative"],
            "goal": ["required_periods"],
        }
        self.assertEqual(set(changes), set(pairs))
        for name, (left, right) in pairs.items():
            a, b = deepcopy(self.inputs[left]), deepcopy(self.inputs[right])
            self.assertEqual(a["text"], b["text"])
            self.assertNotEqual([r["status"] for r in self.gold[left]],
                                [r["status"] for r in self.gold[right]])
            for path in changes[name]:
                removed = []
                for entry in (a, b):
                    node = entry["packet"]
                    *parts, field = path.split("/")
                    for part in parts:
                        node = node[int(part)] if isinstance(node, list) else node[part]
                    removed.append(node.pop(field, None))
                self.assertNotEqual(*removed)
            self.assertEqual(a["packet"], b["packet"])

    def test_new_packets_arithmetic_independent_of_reviewer(self):
        for key, rows in self.gold.items():
            if rows[0]["split"] == "dev":
                continue
            packet = self.inputs[key]["packet"]
            metric = packet["contract"]["primary_metric"]["name"]
            for period in [packet, *packet.get("followup", {}).values()]:
                control, treatment = period["rows"]
                self.assertEqual((control["variant"], treatment["variant"]), ("control", "test"))

                def arm_value(row):
                    value = Decimal(str(row[metric]))
                    return value / row["n_users"] if metric == "revenue" else value

                observed = arm_value(treatment) / arm_value(control) - 1
                self.assertEqual(observed, Decimal(str(treatment[metric + "_effect_relative"])))
                self.assertTrue(0 <= treatment[metric + "_p_value"] <= 1)

    def test_prediction_phase_has_no_gold_dependency(self):
        with patch("memo_benchmark.corpus.ROOT", ROOT / "absent"), \
                patch("memo_benchmark.baseline.review_text", return_value={"findings": []}) as model:
            self.assertEqual(len(list(predict(self.inputs))), 30)
        for call, entry in zip(model.call_args_list, self.inputs.values()):
            self.assertEqual(call.args, (entry["packet"], entry["text"]))
            self.assertEqual(call.kwargs, {"legacy": True})
            self.assertNotIn("notes", entry["packet"]["contract"])
            self.assertLessEqual(set(entry["packet"]), {"contract", "rows", "required_periods", "followup"})

    def test_prediction_contract(self):
        key, entry = next(iter(self.inputs.items()))
        item = dict(start=0, end=2, claim="rollout:tested:true", status="supported")

        def record(*items):
            return compact(dict(id=key, findings=items))

        for invalid in ([], [record(), record()], [record(item, item)], [record(dict(item, start=-1))],
                        [record(dict(item, end=9999))], [record(dict(item, status="maybe"))],
                        [record(dict(item, claim="-"))], [record(dict(item, claim="p_value:=:NaN"))],
                        [record(dict(item, claim="rollout:unknown:true"))]):
            with self.assertRaises(ValueError):
                read_predictions(invalid, {key: entry})

    def test_value_operator_and_metric(self):
        self.assertEqual(canonical("p_value:≤:0.050", "ctr"), "p_value:ctr:<=:0.05")
        self.assertNotEqual(canonical("p_value:=:0.08", "revenue"), canonical("p_value:ctr:=:0.08", "revenue"))
        self.assertEqual(canonical("effect:ctr:relative_pct:+5.00", "ctr"), "effect:ctr:relative_pct:5")

    def test_reproduce_snapshot(self):
        subprocess.run([sys.executable, "-m", "memo_benchmark", "verify"], check=True, capture_output=True)
        report = json.loads((ROOT / "summary.json").read_text())["test"]
        self.assertEqual(report["missed_errors"], ratio(9, 24))
        self.assertEqual(report["false_alarms"], ratio(1, 27))
        self.assertEqual(report["exact_abstention"], ratio(14, 17))
        self.assertEqual(report["unsupported_launch_signals"]["endorse"], ratio(1, 5))
        self.assertEqual(report["by_design"]["unpaired"]["correct"], 17)


class ScoringTests(unittest.TestCase):
    def setUp(self):
        self.inputs = load_inputs()
        self.gold = load_gold(self.inputs)
        self.references = {r["claim_id"]: r for rows in self.gold.values() for r in rows}
        self.pred = {key: {r["span"]: (r["claim"], r["status"]) for r in rows if r["claim"] != "-"}
                     for key, rows in self.gold.items()}

    def change(self, claim_id, status, claim=None):
        row = self.references[claim_id]
        self.pred[row["input_id"]][row["span"]] = (claim or row["claim"], status)

    def result(self):
        return evaluate(self.inputs, self.gold, self.pred)[0]["test"]

    def test_oracle_and_empty(self):
        self.assertEqual(self.result()["end_to_end"], ratio(68, 68))
        self.pred = {key: {} for key in self.pred}
        r = self.result()
        self.assertEqual(r["missed_errors"], ratio(24, 24))
        self.assertEqual(r["exact_abstention"], ratio(0, 17))
        self.assertIsNone(r["status_given_extraction"]["rate"])
        self.assertIsNone(r["unsupported_launch_signals"]["endorse"]["rate"])

    def test_wrong_metric_and_manual_review(self):
        self.change("m22.1", "contradicted", "p_value:revenue:=:0.08")
        self.change("m09.1", "unparsed", "-")
        r = self.result()
        self.assertEqual(r["false_alarms"], ratio(1, 27))
        self.assertEqual(r["missed_errors"], ratio(1, 24))
        self.assertEqual(r["extraction_recall"], ratio(66, 68))
        self.assertEqual(r["status_given_extraction"], ratio(66, 66))

    def test_abstention_reason_and_pair_credit(self):
        self.change("m27.1", "insufficient_evidence")
        self.change("m27.3", "supported")
        self.change("m11.1", "unparsed", "-")
        r = self.result()
        self.assertEqual(r["scoped_abstention"], ratio(15, 17))
        self.assertEqual(r["exact_abstention"], ratio(14, 17))
        self.assertEqual(r["decisive_on_unresolved"], ratio(1, 17))
        self.assertEqual(r["paired_both_correct"], {"changed": ratio(12, 14), "invariant": ratio(3, 4)})

    def test_rollout_polarity_and_spurious_signals(self):
        self.change("m17.4", "supported")  # Negative claim now endorsed, a false stop.
        self.change("m21.2", "supported", "rollout:tested:true")  # Discarded draft.
        self.change("m28.2", "supported", "rollout:all:true")  # Wrong scope.
        r = self.result()
        self.assertEqual(r["unsupported_launch_signals"]["reject"]["count"], 1)
        self.assertEqual(r["unsupported_launch_signals"]["endorse"]["count"], 2)
        self.assertEqual(r["spurious_on_controls"], ratio(1, 6))

    def test_off_by_one_span_is_extra_and_missing(self):
        row = self.references["m09.1"]
        predictions = self.pred[row["input_id"]]
        start, end = row["span"]
        predictions[start, end - 1] = predictions.pop(row["span"])
        r = self.result()
        self.assertEqual(r["extra_spans"], 1)
        self.assertEqual(r["missed_errors"], ratio(1, 24))
        self.assertEqual(r["extraction_precision"], ratio(67, 68))
