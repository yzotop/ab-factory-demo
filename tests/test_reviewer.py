"""Text-to-evidence regression tests, with no network or model dependency."""

import json
import subprocess
import sys
import unittest
from collections import Counter, defaultdict
from copy import deepcopy
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from threading import Thread

from evidence.examples import HERE, SOURCE, examples, from_folder, read_json
from evidence.reviewer import assess
from integrity_v2.review import number
from reviewer.__main__ import SAMPLE
from reviewer.extract import extract
from reviewer.report import review_text
from reviewer.server import Handler, evaluate

DATA = examples()
ORIGINAL = DATA["original"]
MEETING = SAMPLE.read_text(encoding="utf-8")


def statuses(text, packet=ORIGINAL):
    return [f["status"] for f in review_text(packet, text)["findings"]]


class MemoTests(unittest.TestCase):
    def test_frozen_example(self):
        report = review_text(ORIGINAL, MEETING)
        self.assertEqual(report, read_json(SAMPLE.with_name("example.json")))
        self.assertEqual(statuses(MEETING), ["clarify_goal", "supported", "insufficient_evidence",
                                             "insufficient_evidence", "outside_scope"])
        self.assertIn("DAU", report["next_step"])
        self.assertIn("три недели", report["next_step"])

    def test_source_offsets_unicode_and_conjunction(self):
        text = " 🧮 итог.\n ARPU +4,71% и p < 0.05; CTR вырос на 0,09 п. п.  DAU в норме!"
        findings = review_text(ORIGINAL, text)["findings"]
        self.assertEqual([f["status"] for f in findings],
                         ["unparsed", "supported", "supported", "supported", "insufficient_evidence"])
        for f in findings:
            self.assertEqual(text[f["start"]:f["end"]], f["quote"])

    def test_denominators_and_units(self):
        self.assertEqual(statuses("Выручка выросла на 4,71%. ARPU +4,71%. "
                                  "Общая выручка +4,71%. Суммарная выручка +5,04%. "
                                  "Выручка на пользователя выросла на 4,71 п.п."),
                         ["clarify_goal", "supported", "contradicted", "supported", "outside_scope"])

    def test_ctr_relative_and_points(self):
        packet = from_folder(SOURCE / "case_015")
        self.assertEqual(statuses("CTR +5,63%. CTR +5,60%. CTR +0,32 п.п. CTR +0,32%.", packet),
                         ["insufficient_evidence", "supported", "supported", "contradicted"])

    def test_sign_and_negation(self):
        text = ("ARPU упал на 4,71%. ARPU −4.71%. Эффект статистически незначим. "
                "Не все защитные метрики соблюдены. Эффект не устойчив.")
        self.assertEqual(statuses(text), ["contradicted"] * 3 + ["insufficient_evidence"] * 2)
        self.assertEqual(statuses(text, DATA["reversal"]), ["contradicted"] * 4 + ["supported"])

    def test_exact_reported_p_and_recomputation(self):
        self.assertEqual(statuses("p = 0,0133. p < 0.0133. p ≤ 0,0133. p >= 0.05. Пересчитали значимость."),
                         ["supported", "contradicted", "supported", "contradicted", "insufficient_evidence"])
        packet = deepcopy(ORIGINAL)
        packet["contract"]["stats"]["alpha"] = None
        self.assertEqual(statuses("p < 0.05. Результат статистически значим.", packet),
                         ["supported", "insufficient_evidence"])

    def test_individual_guardrails(self):
        text = "CTR в норме. DAU нарушает порог. LTV в норме."
        for name, expected in [("original", "insufficient_evidence"), ("complete", "contradicted"),
                               ("breach", "supported")]:
            self.assertEqual(statuses(text, DATA[name]), ["supported", expected, "outside_scope"])

    def test_paired_readouts_and_resolvable_evidence(self):
        yes, no, unknown = "supported", "contradicted", "insufficient_evidence"
        expected = {"original": [unknown] * 3, "complete": [yes, unknown, unknown],
                    "breach": [no, unknown, no], "four_periods": [yes] * 3,
                    "reversal": [yes, no, no]}
        text = ("Все защитные метрики соблюдены. Эффект устойчив. Можно запустить в изученной группе. "
                "Можно запустить на всех пользователей.")
        for key, packet in DATA.items():
            output = review_text(packet, text)
            self.assertEqual(statuses(text, packet), expected[key] + ["outside_scope"], key)
            for f in output["findings"]:
                self.assertTrue(f["evidence"])
                for path in f["evidence"]:
                    value = packet
                    for part in path.split("/")[1:]:
                        value = value[int(part)] if isinstance(value, list) else value[part]

    def test_timeline_respects_requested_duration(self):
        packet = deepcopy(DATA["reversal"])
        self.assertIn("→ -1,00%", review_text(packet, MEETING)["revised_memo"])
        packet["required_periods"] = 3
        result = review_text(packet, MEETING)
        self.assertNotIn("→ -1,00%", result["revised_memo"])
        self.assertEqual(result["findings"][3]["status"], "supported")

    def test_no_invented_duration(self):
        self.assertEqual(statuses("Эффект устойчив. Можно запустить.", from_folder(SOURCE / "case_025")),
                         ["clarify_goal", "clarify_goal"])

    def test_manual_review(self):
        for text in ("Эффект устойчив?", "Если DAU в норме, можно запустить.",
                     "Можно запустить, если эффект устойчив.", "ARPU вырос на −4,71%.",
                     "p = 5", "Прирост вызван новизной.", "Не рекомендую раскатить."):
            self.assertEqual(statuses(text), ["unparsed"], text)

    def test_wrong_claim_cannot_change_evidence_or_rewrite(self):
        original = review_text(ORIGINAL, MEETING)
        changed = review_text(ORIGINAL, MEETING.replace("Выручка выросла на 4,71%", "ARPU +888%"))
        self.assertEqual(changed["findings"][0]["status"], "contradicted")
        self.assertNotEqual(original["text_sha256"], changed["text_sha256"])
        for field in ("packet_sha256", "revised_memo", "next_step", "rollout_check"):
            self.assertEqual(original[field], changed[field])
        for left, right in zip(original["findings"][1:], changed["findings"][1:]):
            for field in ("status", "explanation", "evidence"):
                self.assertEqual(left[field], right[field])

    def test_bounds_and_variant_selection(self):
        for invalid in ("", " . ", "a" * 16001, "p < 0.05. " * 101):
            with self.assertRaises(ValueError):
                extract(invalid)
        packet = deepcopy(ORIGINAL)
        packet["contract"]["variants"].append("alt")
        packet["rows"].append(dict(packet["rows"][1], variant="alt"))
        with self.assertRaises(ValueError):
            review_text(packet, MEETING)
        self.assertEqual(review_text(packet, MEETING, "alt")["variant"], "alt")

    def test_cli_stdin(self):
        cmd = [sys.executable, "-m", "reviewer", "check", str(SOURCE / "case_025"), "-",
               "--periods", "4", "--json"]
        result = subprocess.run(cmd, input=MEETING, capture_output=True, text=True, check=True)
        self.assertEqual(json.loads(result.stdout), review_text(ORIGINAL, MEETING))

    def test_660_cases_against_structured_check_and_frozen_counts(self):
        baseline = read_json(HERE / "audit.json")
        template = read_json(HERE / "memo.json")
        counters = defaultdict(Counter)
        folders = sorted(SOURCE.glob("case_*"))
        self.assertEqual(len(folders), 660)
        for folder in folders:
            packet = from_folder(folder, baseline["required_periods"])
            memo = deepcopy(template)
            metric = memo["metric"] = packet["contract"]["primary_metric"]["name"]
            row = next(r for r in packet["rows"] if r["variant"] == "test" and r["segment"] == "all")
            lift = 100 * number(row[metric + "_effect_relative"])
            memo["claims"][0]["value"] = float(lift)
            title = {"revenue": "ARPU", "ctr": "CTR"}[metric]
            text = (f"{title} {float(lift):+.2f}%. Результат статистически значим. "
                    "Все защитные метрики соблюдены. Эффект устойчив. Рекомендую раскатить изменение.")
            expected = assess(packet, memo)["findings"]
            actual = review_text(packet, text)["findings"]
            self.assertEqual(len(actual), 5, folder.name)
            for structured, parsed in zip(expected.values(), actual):
                kind = structured["claim"]["kind"]
                self.assertEqual(parsed["claim"]["kind"], kind, folder.name)
                self.assertEqual(parsed["status"], structured["status"], (folder.name, kind))
                counters[kind][parsed["status"]] += 1
        self.assertEqual(counters, baseline["counts"])


class LocalAppTests(unittest.TestCase):
    def test_known_inputs_only(self):
        base = dict(case="case_025", scenario="original", periods=4, text=MEETING)
        response = evaluate(base)
        self.assertEqual(response["report"], review_text(ORIGINAL, MEETING))
        self.assertNotIn("notes", response["packet"]["contract"])
        for change in [dict(case="../case_025"), dict(scenario="nope"), dict(periods=True),
                       dict(case="case_001", scenario="complete"), dict(scenario="breach", periods=2)]:
            with self.assertRaises(ValueError):
                evaluate({**base, **change})

    def test_local_http(self):
        with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
            thread = Thread(target=server.serve_forever, args=(0.01,), daemon=True)
            thread.start()
            conn = HTTPConnection(*server.server_address, timeout=5)
            try:
                conn.request("GET", "/")
                page = conn.getresponse()
                self.assertEqual(page.headers["Cache-Control"], "no-store")
                self.assertIn(MEETING.strip(), page.read().decode())
                body = json.dumps(dict(case="case_025", scenario="four_periods", periods=4, text=MEETING))
                headers = {"Content-Type": "application/json"}
                for extra, status in [({"Origin": "https://example.org"}, 403), ({}, 200)]:
                    conn.request("POST", "/review", body, {**headers, **extra})
                    res = conn.getresponse()
                    self.assertEqual(res.status, status)
                    data = res.read()
                    if status == 200:
                        self.assertEqual(json.loads(data)["report"]["rollout_check"]["status"], "supported")
            finally:
                conn.close()
                server.shutdown()
                thread.join()
