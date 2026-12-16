"""Regression tests for citation syntax observed in actual Groq responses."""
import unittest

from integration_tests.live_groq import reference_numbers, validate_result


class TestLiveCitationValidation(unittest.TestCase):
    def result(self, answer, status="success"):
        return {"status": status, "answer": answer,
                "sources": [{"source_number": n} for n in range(1, 6)]}

    def test_preferred_bracketed_format(self):
        self.assertEqual(reference_numbers("Caves [SOURCE 1] and [Source 2]."), {1, 2})

    def test_observed_groq_response(self):
        answer = (
            "General description, formations, and cultural aspects: Source\u202f1.\n"
            "Discovery by William King, age, geological formation, and anthropological findings: Source\u202f4.\n"
            "Mention of the cave’s name origin and approach road details: Source\u202f2."
        )
        self.assertEqual(reference_numbers(answer), {1, 2, 4})
        self.assertIsNone(validate_result(self.result(answer)))

    def test_markdown_source_labels(self):
        self.assertEqual(reference_numbers("**Source:** 1, and Source #2."), {1, 2})

    def test_numerical_facts_not_citations(self):
        self.assertEqual(reference_numbers("Discovered in 1807. The source describes caves."), set())
        self.assertIsNotNone(validate_result(self.result("Discovered in 1807.")))

    def test_list_and_range_formats(self):
        self.assertEqual(reference_numbers("Sources 1, 3 and 5. [Sources 2–4]"), {1, 2, 3, 4, 5})

    def test_reject_out_of_range_numbers(self):
        for answer in ("[SOURCE 6]", "Source\u202f99.", "Sources 1, 99", "Sources 1–99"):
            with self.subTest(answer=answer):
                self.assertIn("Invalid source numbers", validate_result(self.result(answer)))

    def test_reject_generation_error_or_empty_answer(self):
        self.assertIsNotNone(validate_result(self.result("[SOURCE 1]", "llm_error")))
        self.assertIsNotNone(validate_result(self.result("")))
