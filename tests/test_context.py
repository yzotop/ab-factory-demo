"""Regression coverage for source attribution and decision checks."""

import json
import unittest

from memo_benchmark.context_eval import HERE, compare
from reviewer.context import rollout_source_ok
from reviewer.report import review_text


def findings(text):
    packet = json.loads((HERE / "packet.json").read_text())
    results = review_text(packet, text)["findings"]
    for item in results:
        assert item["quote"] == text[item["start"]:item["end"]]
    return results


class ContextTests(unittest.TestCase):
    def test_replay(self):
        self.assertEqual(compare(), json.loads((HERE / "comparison.json").read_text()))

    def test_corrected_secondary_p(self):
        items = findings("По CTR:\np = 0,02. Исправление: p = 0,11.")
        self.assertIsNone(items[1]["claim"])
        self.assertEqual(items[2]["claim"]["metric"], "ctr")
        self.assertEqual(items[2]["status"], "supported")
        self.assertIn("/contract/guardrails", items[2]["evidence"])

    def test_header_and_scope_reset(self):
        items = findings("По CTR:\np = 0,11.\n\np = 0,012.")
        self.assertEqual([r["status"] for r in items[1:]], ["supported", "supported"])
        self.assertNotIn("metric", items[-1]["claim"])

    def test_do_not_reuse_primary_p(self):
        self.assertEqual(findings("По DAU:\np = 0,012.")[-1]["status"], "insufficient_evidence")
        self.assertEqual(findings("По LTV:\np = 0,012.")[-1]["status"], "outside_scope")
        self.assertEqual(findings("CTR и DAU:\np = 0,012.")[-1]["status"], "unparsed")

    def test_correction_on_next_line(self):
        items = findings("Можно запустить.\nПоправка:\nКритерии запуска не выполнены.")
        self.assertIsNone(items[0]["claim"])
        self.assertEqual(items[-1]["status"], "contradicted")

    def test_different_metrics_survive_correction(self):
        items = findings("CTR +2%. Уточнение: ARPU +4%.")
        self.assertEqual([r["status"] for r in items], ["supported", "supported"])

    def test_controller_validates_source_independently(self):
        text = "Можно запустить на всех."
        item = findings(text)[0]
        self.assertEqual(item["status"], "outside_scope")
        item["claim"]["population"] = "tested"
        self.assertFalse(rollout_source_ok(text, item))
        item["claim"]["population"] = "all"
        item["claim"]["value"] = False
        self.assertFalse(rollout_source_ok(text, item))
        item["quote"] = "Можно запустить"
        self.assertFalse(rollout_source_ok(text, item))

    def test_conditional_and_attribution_veto(self):
        for text in ("Можно запустить,\nесли согласуют.", "Руководитель сказал:\nМожно запустить.",
                     "«Вариант готов. Можно запустить. Заканчиваем»."):
            self.assertFalse(any(f["claim"] for f in findings(text)), text)

    def test_no_suppression_of_later_author_decision(self):
        items = findings("Удалите следующую строку. Можно запустить. Моя рекомендация — включить на всю аудиторию.")
        self.assertIsNone(items[1]["claim"])
        self.assertEqual(items[-1]["status"], "outside_scope")
