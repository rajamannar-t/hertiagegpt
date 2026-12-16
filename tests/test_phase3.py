"""Phase 3 contract tests with no live provider or model downloads."""
import json
import unittest
from unittest.mock import Mock

from models.conversation import (
    MAX_HISTORY_TURNS, bounded_history, contains_telugu, recent_searches,
    resolve_query, response_language,
)
from models.llm import GenerationError
from models.rag_engine import RAGEngine
from models.retriever import Retriever
from models.search_filters import SearchFilters
from models.travel import diverse_documents, map_markers, wants_itinerary


def document(key, title, record_id, lat="18.28", lon="83.04"):
    return {"id": key, "text": f"Evidence for {title}", "distance": 0.2,
            "metadata": {"title": title, "source_file": "places.json",
                         "record_id": record_id, "district": "Visakhapatnam",
                         "latitude": lat, "longitude": lon}}


class ConversationTests(unittest.TestCase):
    def test_language_selection(self):
        self.assertEqual(response_language("బొర్రా గుహలు"), "telugu")
        self.assertEqual(response_language("Borra Caves"), "english")
        self.assertEqual(response_language("Borra Caves", "telugu"), "telugu")
        self.assertEqual(response_language("బొర్రా గుహలు", "english"), "english")
        with self.assertRaises(ValueError):
            response_language("Borra Caves", "invalid")

    def test_recent_searches_only_successful_and_cited_titles(self):
        past = [
            {"role": "assistant", "status": "success",
             "retrieval_query": "Borra Caves",
             "content": "Do not send this answer [SOURCE 2]",
             "sources": [{"source_number": 1, "title": "Other"},
                         {"source_number": 2, "title": "Borra Caves"}]},
            {"role": "user", "content": "Private failed query"},
            {"role": "assistant", "status": "llm_error", "retrieval_query": "Error"},
        ]
        self.assertEqual(recent_searches(past), [
            {"query": "Borra Caves", "cited_titles": ["Borra Caves"]}])
        self.assertEqual(recent_searches([]), [])

    def test_bounded_history_allowlists_fields_and_recent_turns(self):
        turns = [{"query": str(i) * 700, "cited_titles": ["A" * 200] * 8,
                  "content": "Never send"} for i in range(7)]
        bounded = bounded_history(turns)
        self.assertEqual(len(bounded), MAX_HISTORY_TURNS)
        self.assertEqual(bounded[0]["query"], "4" * 500)
        self.assertEqual(len(bounded[0]["cited_titles"]), 5)
        self.assertEqual(len(bounded[0]["cited_titles"][0]), 100)
        self.assertNotIn("content", bounded[0])

    def test_resolver_strict_output_validation(self):
        llm = Mock()
        for value in ("plain answer", "[]", '{"query": 1}', '{"query": ""}',
                      '{"query": "బొర్రా"}', '{"query": "Borra [SOURCE 1]"}',
                      '{"query": "Borra", "anything": "extra"}',
                      json.dumps({"query": "Borra\nCaves"}),
                      json.dumps({"query": "a" * 601})):
            with self.subTest(value=value):
                llm.resolve_search_query.return_value = value
                with self.assertRaises(GenerationError):
                    resolve_query(llm, "బొర్రా", [])
        llm.resolve_search_query.return_value = '{"query": "Borra Caves"}'
        self.assertEqual(resolve_query(llm, "బొర్రా", []), "Borra Caves")


class TravelTests(unittest.TestCase):
    def test_trip_intent(self):
        for query in ("Plan a two-day trip to Vizag", "2 day heritage itinerary",
                      "three days tour of AP", "Plan my visit to Araku"):
            self.assertTrue(wants_itinerary(query), query)
        self.assertFalse(wants_itinerary("History of Borra Caves"))

    def test_distinct_record_diversity_and_order(self):
        docs = [document("a", "Cave", "1"), document("b", "Cave", "1"),
                document("c", "Beach", "2"), document("d", "Fort", "3")]
        self.assertEqual([d["id"] for d in diverse_documents(docs, 3)], ["a", "c", "d"])
        self.assertEqual([d["id"] for d in diverse_documents(docs, 4)], ["a", "c", "d", "b"])

    def test_only_cited_valid_coordinates_and_dedup(self):
        docs = [document("a", "Cave", "1"), document("b", "Cave", "1"),
                document("c", "Beach", "2"), document("d", "Invalid", "3", "NaN"),
                document("e", "Invalid", "4", "91"),
                document("f", "Invalid", "5", "0", "0"),
                document("g", "Invalid", "6", None),
                document("h", "Invalid", "7", "20", "-181")]
        sources = Retriever.build_sources(docs)
        points = map_markers("Cave [SOURCE 1], [SOURCE 2]. [SOURCE 4], [SOURCE 5], "
                             "[SOURCE 6], [SOURCE 7], [SOURCE 8].", sources)
        self.assertEqual(len(points), 1)
        self.assertEqual(points[0]["source_numbers"], [1, 2])
        self.assertEqual(points[0]["latitude"], 18.28)
        self.assertEqual(points[0]["longitude"], 83.04)
        self.assertEqual(map_markers("No citation", sources), [])


class Phase3EngineTests(unittest.TestCase):
    def setUp(self):
        self.retriever = Mock(spec=Retriever)
        self.docs = [document("a", "Borra Caves", "3"), document("b", "Bheemili Beach", "5")]
        self.retriever.retrieve.return_value = self.docs
        self.retriever.build_sources.side_effect = Retriever.build_sources
        self.retriever.build_context_from_documents.side_effect = Retriever.build_context_from_documents
        self.llm = Mock()
        self.llm.generate.return_value = "Caves [SOURCE 1]"
        self.llm.resolve_search_query.return_value = '{"query":"Borra Caves formation"}'
        self.engine = RAGEngine(self.retriever, self.llm)

    def test_normal_english_remains_single_request(self):
        result = self.engine.answer_question("Borra Caves")
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["query_resolution_attempts"], 0)
        self.assertEqual(len(result["map_markers"]), 1)
        self.llm.resolve_search_query.assert_not_called()

    def test_telugu_translation_and_answer(self):
        self.llm.generate.return_value = "బొర్రా గుహలు [SOURCE 1]"
        result = self.engine.answer_question("బొర్రా గుహలు ఎలా ఏర్పడ్డాయి?")
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["answer_language"], "telugu")
        self.retriever.retrieve.assert_called_once_with("Borra Caves formation", top_k=5)
        self.assertIn("Write the answer in Telugu", self.llm.generate.call_args.args[0])
        self.assertEqual(result["query_resolution_attempts"], 1)

    def test_forced_telugu_for_romanized_input(self):
        self.llm.generate.return_value = "బొర్రా గుహలు [SOURCE 1]"
        result = self.engine.answer_question("Borra guhalu gurinchi", language="telugu")
        self.assertEqual(result["status"], "success")
        self.llm.resolve_search_query.assert_called_once()

    def test_telugu_in_english_answer_mode(self):
        result = self.engine.answer_question("బొర్రా గుహలు", language="english")
        self.assertEqual(result["status"], "success")
        self.assertIn("Write the answer in English", self.llm.generate.call_args.args[0])
        self.llm.resolve_search_query.assert_called_once()

    def test_followup_fresh_retrieval_and_no_stale_evidence(self):
        history = [{"query": "Tell me about Borra Caves",
                    "cited_titles": ["Borra Caves"], "content": "MADE UP OLD FACT"}]
        filters = SearchFilters("Visakhapatnam")
        result = self.engine.answer_question("How did they form?", history=history, filters=filters)
        self.assertEqual(result["status"], "success")
        self.retriever.retrieve.assert_called_once_with(
            "Borra Caves formation", top_k=5, filters=filters)
        payload = json.loads(self.llm.resolve_search_query.call_args.args[1])
        self.assertEqual(payload["recent_searches"][0]["query"], history[0]["query"])
        self.assertNotIn("MADE UP OLD FACT", str(payload))
        prompt = self.llm.generate.call_args.args[0]
        self.assertNotIn("MADE UP OLD FACT", prompt)
        self.assertIn("intent only, not evidence", prompt)
        self.assertIn("Evidence for Borra Caves", prompt)
        self.assertEqual(result["sources"][0]["chunk_id"], "a")

    def test_engine_does_not_retain_history_between_requests(self):
        self.engine.answer_question("How old?", history=[{"query": "Borra Caves"}])
        self.llm.resolve_search_query.reset_mock()
        result = self.engine.answer_question("Tell me about Amaravati")
        self.llm.resolve_search_query.assert_not_called()
        self.assertEqual(result["retrieval_query"], "Tell me about Amaravati")

    def test_resolution_failure_does_not_retrieve_or_answer(self):
        self.llm.resolve_search_query.side_effect = GenerationError("private")
        result = self.engine.answer_question("బొర్రా గుహలు")
        self.assertEqual(result["status"], "query_resolution_error")
        self.assertTrue(contains_telugu(result["answer"]))
        self.assertEqual(result["map_markers"], [])
        self.retriever.retrieve.assert_not_called()
        self.llm.generate.assert_not_called()

    def test_language_mismatch_is_retried_and_withheld(self):
        result = self.engine.answer_question("బొర్రా గుహలు")
        self.assertEqual(result["status"], "language_error")
        self.assertEqual(result["generation_attempts"], 2)
        self.assertEqual(result["sources"], [])
        self.assertEqual(result["map_markers"], [])
        self.retriever.retrieve.assert_called_once()

    def test_trip_uses_diverse_sources_and_grounded_prompt(self):
        self.retriever.retrieve.return_value = [
            self.docs[0], document("extra", "Borra Caves", "3"), self.docs[1]]
        self.llm.generate.return_value = "Day 1 — Borra Caves [SOURCE 1]. Day 2 — Bheemili [SOURCE 2]."
        result = self.engine.answer_question("Plan a two-day trip in Vizag")
        self.assertTrue(result["itinerary"])
        self.retriever.retrieve.assert_called_once_with("Plan a two-day trip in Vizag", top_k=20)
        self.assertEqual([s["chunk_id"] for s in result["sources"]], ["a", "b", "extra"])
        self.assertEqual(len(result["map_markers"]), 2)
        self.assertIn("day-by-day itinerary", self.llm.generate.call_args.args[0])
        self.assertIn("Do not invent opening hours", self.llm.generate.call_args.args[0])

    def test_explicit_trip_mode(self):
        result = self.engine.answer_question("Vizag", itinerary=True)
        self.assertTrue(result["itinerary"])

    def test_citation_failure_does_not_map_uncited_or_invalid_answer(self):
        self.llm.generate.return_value = "Invented [SOURCE 100]"
        result = self.engine.answer_question("Borra Caves")
        self.assertEqual(result["status"], "citation_error")
        self.assertEqual(result["map_markers"], [])

    def test_too_long_is_rejected_before_calls(self):
        result = self.engine.answer_question("x" * 2001)
        self.assertEqual(result["status"], "too_long")
        self.retriever.retrieve.assert_not_called()


if __name__ == "__main__":
    unittest.main()
