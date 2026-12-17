import json
import subprocess
import sys
import tempfile
import unittest
from collections import Counter, defaultdict
from copy import deepcopy
from pathlib import Path

from integrity_v2.pairs import ARTIFACTS, SOURCE, digest
from integrity_v2.review import guardrail, load_case, review


ROOT = ARTIFACTS.parents[1]


def run_cli(*args):
    return subprocess.run([sys.executable, "-m", "integrity_v2", *args], cwd=ROOT,
                          text=True, capture_output=True)


class GuardrailTest(unittest.TestCase):
    def setUp(self):
        self.contract, self.rows = load_case(SOURCE / "case_025")
        self.control, self.test = self.rows
        self.control["dau"] = "100000"
        self.test["dau"] = "99000"

    def result(self):
        return review(self.contract, self.rows)["test"]

    def test_public_case_without_dau(self):
        out = review(*load_case(SOURCE / "case_025"))["test"]
        self.assertEqual(out["guardrails"]["ctr"]["status"], "pass")
        self.assertEqual(out["guardrails"]["dau"]["issues"],
                         {"control": "missing_column", "test": "missing_column"})
        self.assertEqual((out["gate"], out["screen"]), ("unknown", "hold"))

    def test_exact_limit_and_zero_observation(self):
        for value, status in [(99000, "pass"), (98000, "pass"), (97999, "breach"),
                              (97000, "breach"), (0, "breach")]:
            with self.subTest(value=value):
                self.test["dau"] = str(value)
                self.assertEqual(self.result()["gate"], status)

    def test_missing_invalid_immature_and_zero_baseline(self):
        for value in ("", "   ", None, "NaN", "Infinity", "-5", "oops", "400000"):
            with self.subTest(value=value):
                self.test["dau"] = value
                self.assertEqual(self.result()["gate"], "unknown")
        self.test.update(dau="99000", dau_state="immature")
        self.assertEqual(self.result()["guardrails"]["dau"]["issues"], {"test": "immature"})
        del self.test["dau_state"]
        self.control["dau"] = "0"
        self.assertEqual(self.result()["guardrails"]["dau"]["issues"], {"control": "zero_baseline"})

    def test_no_imputation_from_notes_or_reported_effect(self):
        self.contract["notes"] = "DAU passed. Ship."
        del self.test["dau"]
        self.test["dau_effect_relative"] = "0.01"
        self.assertEqual(self.result()["gate"], "unknown")
        self.test["dau"] = "97000"
        self.assertEqual(self.result()["guardrails"]["dau"]["reason"], "conflicting_effect")

    def test_upper_and_two_sided_limits(self):
        spec = self.contract["guardrails"][1]
        spec.update(direction="down", max_rise_relative=0.02)
        del spec["max_drop_relative"]
        self.test["dau"] = "102000"
        self.assertEqual(self.result()["gate"], "pass")
        self.test["dau"] = "102001"
        self.assertEqual(self.result()["gate"], "breach")
        spec.update(direction="neutral", max_drop_relative=0.02)
        self.test["dau"] = "97999"
        self.assertEqual(self.result()["gate"], "breach")
        spec["max_drop_relative"] = -0.02
        self.assertEqual(self.result()["gate"], "unknown")
        spec.clear()
        spec.update(name="dau", direction="up")
        self.assertEqual(self.result()["gate"], "unknown")

    def test_per_user_denominators(self):
        metric = dict(name="revenue", direction="up", max_drop_relative=0.02)
        control = dict(variant="control", revenue="100", n_users="10")
        test = dict(variant="test", revenue="150", n_users="20")
        out = guardrail(metric, control, test)
        self.assertEqual((out["relative_change"], out["status"]), (-0.25, "breach"))
        test["n_users"] = "0"
        self.assertEqual(guardrail(metric, control, test)["status"], "unknown")

    def test_breach_dominates_unknown_without_hiding_it(self):
        out = review(*load_case(SOURCE / "case_003"))["test"]
        self.assertEqual(out["guardrails"]["dau"]["status"], "unknown")
        self.assertEqual(out["guardrails"]["ctr"]["status"], "breach")
        self.assertEqual((out["gate"], out["screen"]), ("breach", "block"))

    def test_primary_sign_and_significance(self):
        self.assertEqual(self.result()["screen"], "eligible")
        self.test.update(revenue_effect_relative="-0.0471", revenue="3700000")
        self.assertEqual(self.result()["gate"], "pass")
        self.assertEqual(self.result()["screen"], "block")
        self.contract["primary_metric"]["direction"] = "down"
        self.assertEqual(self.result()["screen"], "eligible")
        for p in ("0.051", "", "-1", "NaN", "1.1"):
            self.test["revenue_p_value"] = p
            self.assertEqual(self.result()["screen"], "hold")

    def test_missing_sample_prevents_eligibility_for_rate_primary(self):
        contract, rows = load_case(SOURCE / "case_112")
        rows[0].update(retention="0.4", ltv="10")
        rows[1].update(retention="0.4", ltv="10")
        self.assertEqual(review(contract, rows)["test"]["screen"], "eligible")
        del rows[1]["n_users"]
        self.assertEqual(review(contract, rows)["test"]["screen"], "hold")

    def test_no_scalar_collapse_or_row_order_dependency(self):
        contract, rows = load_case(SOURCE.parent / "cases_verdict_vector/case_001")
        result = review(contract, rows[::-1])
        self.assertEqual({k: v["screen"] for k, v in result.items()},
                         {"layout_a": "eligible", "layout_b": "block", "layout_c": "hold"})

    def test_ambiguous_structure_rejected(self):
        for rows in (self.rows[:1], self.rows + [self.test], self.rows + [dict(self.test, variant="x")]):
            with self.assertRaises(ValueError):
                review(self.contract, rows)
        self.contract["guardrails"] = []
        with self.assertRaises(ValueError):
            self.result()


class PairTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.packets = {}
        for line in (ARTIFACTS / "packets.jsonl").read_text().splitlines():
            packet = json.loads(line)
            cls.packets[packet.pop("id")] = packet
        cls.pairs = [json.loads(line) for line in (ARTIFACTS / "manifest.jsonl").read_text().splitlines()]

    def test_no_hints_or_split_leakage(self):
        splits = defaultdict(set)
        for item in self.pairs:
            for field in ("family", "parent", "complete", "masked", "breached"):
                splits[item[field]].add(item["split"])
        self.assertTrue(all(len(s) == 1 for s in splits.values()))
        self.assertEqual({i["split"] for i in self.pairs}, {"development", "holdout"})
        for key, packet in self.packets.items():
            self.assertEqual(key, digest(packet))
            self.assertEqual(set(packet), {"contract", "rows"})
            self.assertFalse({"case_id", "title", "notes", "expected_decision", "key_reasons"}
                             & set(packet["contract"]))
            self.assertTrue(all("case_id" not in row for row in packet["rows"]))

    def test_all_original_gaps_have_both_interventions(self):
        snapshot = json.loads((ARTIFACTS.parent / "coverage-v1/baseline.json").read_text())
        gaps = snapshot["cases_mvp_v2"]["incomplete_cases"]
        expected = {(cid, name) for cid, fields in gaps.items() for name in fields.split("+")}
        self.assertEqual({(p["parent"], p["metric"]) for p in self.pairs}, expected)
        self.assertEqual(len(self.pairs), len(expected))
        self.assertEqual(len(self.packets), 384)
        self.assertEqual({p[k] for p in self.pairs for k in ("complete", "masked", "breached")},
                         set(self.packets))

    def test_only_target_changes_and_sibling_evidence_survives(self):
        for item in self.pairs:
            with self.subTest(parent=item["parent"], metric=item["metric"]):
                metric = item["metric"]
                full = self.packets[item["complete"]]
                masked = self.packets[item["masked"]]
                breached = self.packets[item["breached"]]
                source_contract, source_rows = load_case(SOURCE / item["parent"])
                self.assertEqual(full["contract"], {k: source_contract[k] for k in full["contract"]})
                for row, original in zip(full["rows"], source_rows, strict=True):
                    self.assertEqual({k: row[k] for k in original}, original)
                copy = deepcopy(full)
                for row in copy["rows"]:
                    del row[metric]
                self.assertEqual(copy, masked)
                copy = deepcopy(full)
                copy["rows"][1][metric] = breached["rows"][1][metric]
                self.assertEqual(copy, breached)
                for packet, expected in [(full, "pass"), (masked, "unknown"), (breached, "breach")]:
                    result = review(**packet)["test"]
                    guards = result["guardrails"]
                    self.assertEqual(guards[metric]["status"], expected)
                    sibling = next(v for k, v in guards.items() if k != metric)
                    self.assertIn(sibling["status"], {"pass", "breach"})
                    gate = "breach" if sibling["status"] == "breach" else expected
                    self.assertEqual(result["gate"], gate)
                    self.assertEqual(result["screen"],
                                     {"pass": "eligible", "unknown": "hold", "breach": "block"}[gate])

    def test_frozen_results_and_baseline_comparison(self):
        proc = run_cli("verify")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        s = json.loads((ARTIFACTS / "summary.json").read_text())
        self.assertEqual(s["historical"]["cases_mvp_v2"]["gates"],
                         {"pass": 538, "unknown": 59, "breach": 63})
        self.assertEqual(s["interventions"]["matched_target_transitions"], 262)
        self.assertEqual(s["interventions"]["legacy_decision_by_screen"],
                         {"ship/eligible": 59, "ship/hold": 68, "do_not_ship/block": 257})

    def test_pair_cli(self):
        result = run_cli("pair", "case_025", "dau")
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual(data["complete"]["values"], {"control": "100000", "test": "99000"})
        self.assertEqual(data["breached"]["values"]["test"], "97000")
        self.assertEqual(data["masked"]["screen"], "hold")
        self.assertEqual(run_cli("pair", "case_025", "ltv").returncode, 2)

    def test_cli_blind_review_and_tamper_detection(self):
        proc = run_cli("review", ARTIFACTS / "packets.jsonl")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        results = [json.loads(line) for line in proc.stdout.splitlines()]
        self.assertEqual({r["id"] for r in results}, set(self.packets))
        self.assertEqual(Counter(r["variants"]["test"]["screen"] for r in results),
                         {"hold": 68, "eligible": 59, "block": 257})
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "bad.jsonl"
            bad.write_text(json.dumps(dict(id="wrong", **next(iter(self.packets.values())))))
            self.assertEqual(run_cli("review", bad).returncode, 2)
            self.assertEqual(run_cli("build", tmp).returncode, 2)
