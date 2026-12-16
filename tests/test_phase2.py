"""Pure-Python Phase 2 regression checks."""
import unittest
from unittest.mock import Mock

from models.hybrid_retriever import HybridRetriever, make_retriever
from models.lexical import BM25Index, reciprocal_rank_fusion, tokenize
from models.query_rewrite import rewrite_query
from models.reranker import CrossEncoderReranker
from models.search_filters import SearchFilters, where_for, filter_options
from models.retriever import Retriever
from test.compare_retrieval import calibrate, gate_metrics, load_questions
from preprocessing.ingest_knowledge_base import load_file, DATA_DIR
from test.evaluate import record_key


def chunk(key, text, title, district="Visakhapatnam", category="Religious"):
    return {"id": key, "text": text, "metadata": {"title": title, "district": district,
                                                   "category": category}}


CORPUS = [chunk("cave", "Ancient limestone and stalactite formations", "Borra Caves",
                category="Nature and Wildlife"),
          chunk("beach", "Coastal beaches and water sports", "Rushikonda Beach",
                category="Beaches, Adventure"),
          chunk("fort", "A historic fort and palace", "Chandragiri Fort",
                district="Chittoor", category="Heritage and Architecture")]


class TestLexical(unittest.TestCase):
    def test_unicode_and_case(self):
        self.assertEqual(tokenize("Borra CAVES తెలుగు"), ["borra", "caves", "తెలుగు"])

    def test_bm25_name_match(self):
        results = BM25Index(CORPUS).search("Borra Caves", 3)
        self.assertEqual(results[0][0], "cave")
        self.assertTrue(all(score > 0 for _, score in results))
        self.assertEqual(BM25Index(CORPUS).search("nonexistent", 3), [])

    def test_fusion_combines_rank_not_scores(self):
        fused = reciprocal_rank_fusion([["a", "b"], ["c", "b"]])
        self.assertEqual(fused[0][0], "b")
        self.assertEqual(len(fused), 3)

    def test_filter_case_and_multivalue(self):
        filters = SearchFilters("VISAKHAPATNAM", "adventure")
        eligible = [c for c in CORPUS if filters.matches(c["metadata"])]
        self.assertEqual([c["id"] for c in eligible], ["beach"])
        self.assertEqual(where_for(eligible, filters),
                         {"$and": [{"district": {"$in": ["Visakhapatnam"]}},
                                   {"category": {"$in": ["Beaches, Adventure"]}}]})
        self.assertIn("Adventure", filter_options(CORPUS)[1])

    def test_conservative_query_rewriting(self):
        result = rewrite_query("Borra Guhalu in AP")
        self.assertIn("Borra Guhalu", result)
        self.assertIn("Borra Caves", result)
        self.assertIn("Andhra Pradesh", result)
        self.assertEqual(rewrite_query("Tell me about temples"), "Tell me about temples")

    def test_rerank_order(self):
        model = Mock()
        model.predict.return_value = [-4.0, 2.0, -1.0]
        ranked = CrossEncoderReranker(model=model).rerank("beaches", CORPUS)
        self.assertEqual([r["id"] for r in ranked], ["beach", "fort", "cave"])


class TestHybrid(unittest.TestCase):
    def setUp(self):
        self.db = Mock()
        self.db.fetch_corpus.return_value = CORPUS
        items = [CORPUS[1], CORPUS[0], CORPUS[2]]
        self.db.search.return_value = {"ids": [[i["id"] for i in items]],
            "documents": [[i["text"] for i in items]], "metadatas": [[i["metadata"] for i in items]],
            "distances": [[0.4, 0.5, 0.8]]}

    def test_dense_baseline_selectable(self):
        self.assertIsInstance(make_retriever("dense", db=self.db), Retriever)
        with self.assertRaises(ValueError):
            make_retriever("unknown", db=self.db)

    def test_hybrid_improves_keyword_match_in_fixture(self):
        result = HybridRetriever(self.db).retrieve("Borra Caves", 3)
        self.assertEqual(result[0]["id"], "cave")
        self.assertIn("rrf_score", result[0])
        self.assertEqual(result[0]["distance"], 0.5)
        self.assertTrue(result[0]["bm25_score"] > 0)

    def test_no_filter_matches_does_not_search(self):
        result = HybridRetriever(self.db).retrieve("beach", filters=SearchFilters("Nonexistent"))
        self.assertEqual(result, [])
        self.db.search.assert_not_called()

    def test_filtered_retrieval_uses_where(self):
        self.db.search.return_value = {"ids": [["beach"]], "documents": [[CORPUS[1]["text"]]],
                                       "metadatas": [[CORPUS[1]["metadata"]]], "distances": [[0.2]]}
        results = HybridRetriever(self.db).retrieve("beach", filters=SearchFilters(category="Adventure"))
        self.assertEqual([doc["id"] for doc in results], ["beach"])
        self.assertEqual(self.db.search.call_args.kwargs["where"], {"category": {"$in": ["Beaches, Adventure"]}})

    def test_distance_threshold_is_optional(self):
        self.assertTrue(HybridRetriever(self.db).retrieve("unknown query"))
        self.assertEqual(HybridRetriever(self.db, max_distance=0.3).retrieve("unknown query"), [])

    def test_source_order_is_fused_order(self):
        retriever = HybridRetriever(self.db)
        docs = retriever.retrieve("Borra Caves", 3)
        self.assertEqual([s["chunk_id"] for s in retriever.build_sources(docs)], [d["id"] for d in docs])

    def test_lexical_only_result_has_no_fake_distance(self):
        self.db.search.return_value = {"ids": [["beach"]], "documents": [[CORPUS[1]["text"]]],
                                       "metadatas": [[CORPUS[1]["metadata"]]], "distances": [[0.2]]}
        result = HybridRetriever(self.db).retrieve("Borra Caves", 3)
        cave = next(doc for doc in result if doc["id"] == "cave")
        self.assertIsNone(cave["distance"])


class TestCalibration(unittest.TestCase):
    def test_no_holdout_leak(self):
        rows = [
            {"split": "development", "answerable": True, "nearest_distance": 0.2, "status": "ok"},
            {"split": "development", "answerable": False, "nearest_distance": 0.8, "status": "ok"},
            {"split": "holdout", "answerable": True, "nearest_distance": 0.6, "status": "ok"},
            {"split": "holdout", "answerable": False, "nearest_distance": 0.1, "status": "ok"},
        ]
        calibrated = calibrate(rows)
        self.assertEqual(calibrated["candidate_max_distance"], 0.2)
        self.assertEqual(calibrated["development"]["balanced_accuracy"], 1.0)
        self.assertEqual(calibrated["holdout"]["balanced_accuracy"], 0.0)

    def test_actual_benchmark_labels_and_filter_consistency(self):
        corpus = [{"metadata": m} for path in DATA_DIR.iterdir() if path.suffix in {".txt", ".json"}
                  for _, m in load_file(path, path.name)]
        for question in load_questions():
            if question["answerable"]:
                filters = SearchFilters(**question.get("filters", {}))
                actual = {record_key(row["metadata"]) for row in corpus if filters.matches(row["metadata"])}
                expected = {record_key(relevant) for relevant in question["relevant_records"]}
                self.assertTrue(expected <= actual, question["question"])
