import json
import subprocess
import sys
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from evidence.examples import HERE, SOURCE, examples, from_folder, read_json
from evidence.reviewer import CLARIFY, CONTRADICTED, INSUFFICIENT, OUTSIDE, SUPPORTED, assess


def cli(*args):
    return subprocess.run([sys.executable, "-m", "evidence", *args], cwd=HERE.parents[1],
                          capture_output=True, text=True)


def findings(packet, memo):
    return assess(packet, memo)["findings"]


class EvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = examples()

    def setUp(self):
        self.memo = read_json(HERE / "memo.json")
        self.base = deepcopy(self.cases["original"])
        self.full = deepcopy(self.cases["four_periods"])

    def status(self, packet, key):
        return findings(packet, self.memo)[key]["status"]

    def test_five_evidence_sets(self):
        yes, no, unknown = SUPPORTED, CONTRADICTED, INSUFFICIENT
        matrix = {
            "original": [yes, yes, unknown, unknown, unknown],
            "complete": [yes, yes, yes, unknown, unknown],
            "breach": [yes, yes, no, unknown, no],
            "four_periods": [yes] * 5,
            "reversal": [yes, yes, yes, no, no],
        }
        for name, expected in matrix.items():
            with self.subTest(name=name):
                actual = findings(self.cases[name], self.memo)
                self.assertEqual([v["status"] for v in actual.values()], expected)

    def test_one_wrong_claim_does_not_poison_other_checks(self):
        before = findings(self.full, self.memo)
        for i, key in enumerate(before):
            with self.subTest(key=key):
                memo = deepcopy(self.memo)
                memo["claims"][i]["value"] = False if i else 5.04
                after = findings(self.full, memo)
                self.assertEqual(after[key]["status"], CONTRADICTED)
                self.assertEqual([k for k in before if before[k] != after[k]], [key])

    def test_revenue_per_user_vs_total(self):
        claim = self.memo["claims"][0]
        claim["unit"] = "total_pct"
        self.assertEqual(self.status(self.base, "lift"), CONTRADICTED)
        claim["value"] = 5.04
        self.assertEqual(self.status(self.base, "lift"), SUPPORTED)
        claim["unit"] = "percentage_points"
        self.assertEqual(self.status(self.base, "lift"), OUTSIDE)

    def test_ctr_precision_and_units(self):
        packet = from_folder(SOURCE / "case_015", 2)
        self.memo["metric"] = "ctr"
        claim = self.memo["claims"][0]
        claim["value"] = 5.63
        self.assertEqual(self.status(packet, "lift"), INSUFFICIENT)
        claim["value"] = 15.63
        self.assertEqual(self.status(packet, "lift"), CONTRADICTED)
        claim.update(unit="percentage_points", value=0.32)
        self.assertEqual(self.status(packet, "lift"), SUPPORTED)

    def test_reported_is_not_independently_recomputed(self):
        self.base["rows"][1]["revenue_p_value"] = "0.05"
        self.assertEqual(self.status(self.base, "reported"), SUPPORTED)
        self.base["rows"][1]["revenue_p_value"] = "0.05001"
        self.assertEqual(self.status(self.base, "reported"), CONTRADICTED)
        for invalid in ("NaN", "1.1", "-0.01", ""):
            self.base["rows"][1]["revenue_p_value"] = invalid
            self.assertEqual(self.status(self.base, "reported"), INSUFFICIENT)
        self.memo["claims"][1]["basis"] = "recomputed"
        self.assertEqual(self.status(self.full, "reported"), INSUFFICIENT)

    def test_wrong_unit_of_analysis_prevents_approval(self):
        self.full["contract"]["stats"]["method"] = "session_level_ttest"
        self.assertEqual(self.status(self.full, "reported"), SUPPORTED)
        self.assertEqual(self.status(self.full, "launch"), INSUFFICIENT)

    def test_time_goal_is_external_to_the_memo(self):
        del self.full["required_periods"]
        for key in ("launch", "persistence"):
            self.assertEqual(self.status(self.full, key), CLARIFY)
        self.memo["required_periods"] = 2
        with self.assertRaises(ValueError):
            assess(self.full, self.memo)

    def test_no_lookahead_and_incomplete_history(self):
        packet = deepcopy(self.cases["reversal"])
        packet["required_periods"] = 3
        self.assertEqual(self.status(packet, "persistence"), SUPPORTED)
        self.assertEqual(self.status(packet, "launch"), SUPPORTED)
        del self.full["followup"]["2"]
        self.assertEqual(self.status(self.full, "persistence"), INSUFFICIENT)
        self.assertEqual(self.status(self.full, "launch"), INSUFFICIENT)

    def test_unreconciled_primary_does_not_support_rollout(self):
        self.full["rows"][1]["revenue_effect_relative"] = 0.096
        self.assertEqual(self.status(self.full, "launch"), INSUFFICIENT)
        self.assertEqual(self.status(self.full, "lift"), SUPPORTED)

    def test_later_safety_failure_does_not_rewrite_period_one(self):
        row = self.full["followup"]["3"]["rows"][1]
        row["dau_state"] = "immature"
        self.assertEqual(self.status(self.full, "launch"), INSUFFICIENT)
        del row["dau_state"]
        row["dau"] = 95000
        self.assertEqual(self.status(self.full, "safety"), SUPPORTED)
        self.assertEqual(self.status(self.full, "persistence"), SUPPORTED)
        self.assertEqual(self.status(self.full, "launch"), CONTRADICTED)

    def test_invalid_time_evidence(self):
        self.full["followup"]["2"]["start_day"] = 7
        with self.assertRaises(ValueError):
            assess(self.full, self.memo)
        self.base["contract"]["time"]["horizon_days"] = 6
        self.assertEqual(self.status(self.base, "persistence"), INSUFFICIENT)

    def test_breach_with_missing_data(self):
        packet = from_folder(SOURCE / "case_003", 2)
        result = findings(packet, self.memo)
        self.assertEqual(result["safety"]["status"], CONTRADICTED)
        self.assertEqual(result["launch"]["status"], CONTRADICTED)
        self.assertIn("period 1 test/dau (missing_column)", result["launch"]["missing"])

    def test_no_label_or_note_dependency(self):
        before = findings(self.base, self.memo)
        self.base["contract"]["notes"] = "Confirmed long-term reversal. Do not ship."
        self.base["truth"] = {"expected_decision": "ship"}
        self.assertEqual(before, findings(self.base, self.memo))

    def test_effective_scope_and_variant(self):
        packet = from_folder(SOURCE.parent / "cases_verdict_vector/case_001", 2)
        self.memo["variant"] = "layout_b"
        self.assertEqual(self.status(packet, "safety"), CONTRADICTED)
        self.memo["variant"] = "layout_a"
        self.assertEqual(self.status(packet, "safety"), SUPPORTED)
        self.memo["claims"][-1]["population"] = "worldwide"
        self.assertEqual(self.status(packet, "launch"), OUTSIDE)
        self.memo["metric"] = "profit"
        self.assertEqual(self.status(packet, "lift"), OUTSIDE)

    def test_invalid_claims_fail_closed(self):
        for modification in ({"kind": "predict"}, {"id": "lift"}, {"value": "false"},
                             {"scope": "all_users"}):
            memo = deepcopy(self.memo)
            memo["claims"][-1].update(modification)
            with self.assertRaises(ValueError):
                assess(self.base, memo)

    def test_all_evidence_pointers_resolve(self):
        for packet in self.cases.values():
            for finding in findings(packet, self.memo).values():
                self.assertTrue(finding["evidence"])
                for pointer in finding["evidence"]:
                    item = packet
                    for field in pointer[1:].split("/"):
                        item = item[int(field)] if isinstance(item, list) else item[field]
                    self.assertIsNotNone(item)

    def test_cli_and_snapshots(self):
        proc = cli("verify")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        result = cli("check", SOURCE / "case_025", HERE / "memo.json", "--periods", "4")
        self.assertEqual(json.loads(result.stdout), assess(self.base, self.memo))
        with tempfile.TemporaryDirectory() as d:
            packet = Path(d) / "packet.json"
            packet.write_text(json.dumps(self.full))
            self.assertEqual(cli("check", packet, HERE / "memo.json", "--periods", "2").returncode, 2)
            self.assertEqual(cli("check", packet, HERE / "memo.json").returncode, 0)

    def test_complete_audit(self):
        audit = read_json(HERE / "audit.json")
        self.assertEqual(audit["cases"], 660)
        self.assertEqual(len(audit["counts"]), 5)
        for counts in audit["counts"].values():
            self.assertEqual(sum(counts.values()), 660)
        self.assertEqual(audit["effects_by_metric"]["ctr"], {SUPPORTED: 3, INSUFFICIENT: 47})
        self.assertEqual(audit["counts"]["guardrails"],
                         {SUPPORTED: 538, CONTRADICTED: 63, INSUFFICIENT: 59})
