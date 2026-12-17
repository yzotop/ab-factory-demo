import csv
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from tools.check_coverage import BASE, audit, check_case

ROOT = Path(__file__).resolve().parents[1]


class CoverageTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.case = self.root / "case_001"
        self.case.mkdir()
        self.contract = dict(case_id=self.case.name, variants=["control", "test"],
                             primary_metric={"name": "revenue"}, guardrails=[{"name": "ctr"}])
        self.rows = [
            ["case_id", "segment", "variant", "n_users", "revenue", "ctr",
             "revenue_effect_relative", "revenue_p_value"],
            ["case_001", "all", "control", "10", "100", "0.05", "", ""],
            ["case_001", "all", "test", "10", "110", "0", "0.1", "0.01"],
        ]

    def write(self):
        (self.case / "contract.json").write_text(json.dumps(self.contract))
        with (self.case / "data.csv").open("w", newline="") as f:
            csv.writer(f).writerows(self.rows)

    def issues(self):
        self.write()
        return {i["issue"] for i in check_case(self.case)}

    def test_no_truth_or_guardrail_p_value_needed(self):
        self.assertEqual(self.issues(), set())

    def test_summary_cannot_replace_raw_observations(self):
        self.contract["guardrails"].extend([{"name": "ltv"}, {"name": "dau"}])
        for row, value in zip(self.rows, ["dau_effect_relative", "", "0.03"]):
            row.append(value)
        self.assertEqual(self.issues(), {"missing_column"})
        result = audit(self.root)
        self.assertEqual(result["incomplete"], 1)
        self.assertEqual(result["guardrail_cases"], {"dau": 1, "ltv": 1})
        self.assertEqual(len(result["findings"]["case_001"]), 4)

    def test_missing_or_bad_measurements(self):
        for index, value, issue in [(3, "0", "invalid_sample"), (3, "1.5", "invalid_sample"),
                                    (4, " ", "empty_value"), (5, "NaN", "invalid_number"),
                                    (5, "inf", "invalid_number"), (5, "x", "invalid_number"),
                                    (6, "", "empty_value"), (7, "1.01", "invalid_probability")]:
            with self.subTest(index=index, value=value):
                old = self.rows[2][index]
                self.rows[2][index] = value
                self.assertEqual(self.issues(), {issue})
                self.rows[2][index] = old

    def test_declared_segments_and_all_variants(self):
        self.contract.update(segments=["mobile"], variants=["control", "test", "test2"])
        self.assertEqual(self.issues(), {"missing_row"})
        self.assertEqual(len(check_case(self.case)), 4)
        self.rows.append([*self.rows[2][:2], "test2", *self.rows[2][3:]])
        self.rows.extend([[r[0], "mobile", *r[2:]] for r in self.rows[1:]])
        self.assertEqual(self.issues(), set())
        self.rows[-1][5] = ""
        self.assertEqual(self.issues(), {"empty_value"})
        self.assertEqual(check_case(self.case)[0]["variant"], "test2")

    def test_wrong_case_duplicate_and_unexpected_variant(self):
        self.rows[1][0] = "case_002"
        self.rows += [self.rows[2].copy(), self.rows[2].copy()]
        self.rows[-1][2] = "extra"
        self.assertEqual(self.issues(), {"wrong_case_id", "duplicate_row", "unexpected_row"})

    def test_truncated_row_is_incomplete(self):
        self.rows[2].pop()
        self.assertEqual(self.issues(), {"row_width", "empty_value"})

    def test_missing_files_and_malformed_inputs(self):
        self.assertEqual(audit(self.root)["incomplete"], 1)
        self.write()
        (self.case / "contract.json").write_text("{")
        self.assertEqual(check_case(self.case)[0]["issue"], "invalid_input")
        self.rows[0][4] = "ctr"
        self.assertEqual(self.issues(), {"invalid_input"})

    def test_cli_and_empty_root(self):
        def run():
            return subprocess.run([sys.executable, ROOT / "tools/check_coverage.py",
                                   "--root", self.root, "--json"], capture_output=True, text=True)
        self.write()
        self.assertEqual(run().returncode, 0)
        self.rows.pop()
        self.write()
        result = run()
        self.assertEqual(result.returncode, 1)
        self.assertEqual(json.loads(result.stdout)["incomplete"], 1)
        self.case.rename(self.root / "other")
        self.assertEqual(run().returncode, 2)


class FrozenBenchmarkTest(unittest.TestCase):
    def test_public_case(self):
        result = audit(BASE / "cases_mvp_v2/case_025")
        self.assertEqual(result["guardrail_cases"], {"dau": 1})
        self.assertEqual({f["variant"] for f in result["findings"]["case_025"]}, {"control", "test"})

    def test_frozen_corpora_and_decisions(self):
        output = subprocess.check_output([sys.executable, ROOT / "tools/benchmark_audit.py"])
        baseline = ROOT / "research/coverage-v1/baseline.json"
        self.assertEqual(json.loads(output), json.loads(baseline.read_text()))


if __name__ == "__main__":
    unittest.main()
