"""No API key, model downloads, or persistent databases required."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from config import Config
from models.database import VectorDatabase
from models.llm import GenerationError
from models.retriever import Retriever
from models.rag_engine import RAGEngine
from preprocessing import ingest_knowledge_base as ingestion
from test.evaluate import calculate_retrieval_metrics, evaluate


class IngestionTests(unittest.TestCase):
    def test_split_terminates_and_respects_size(self):
        chunks = ingestion.split_text("word " * 100, size=50, overlap=10)
        self.assertGreater(len(chunks), 1)
        self.assertTrue(all(0 < len(c) <= 50 for c in chunks))
        with self.assertRaises(ValueError):
            ingestion.split_text("text", size=10, overlap=10)

    def test_json_stable_ids_and_metadata(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "places.json"
            path.write_text(json.dumps([{"id": 5, "name": "Beach",
                                        "overview": "<p>Sand &amp; sea</p>",
                                        "source_url": "https://example.org/",
                                        "url": "/beach"}]), encoding="utf-8")
            first = ingestion.load_file(path, path.name)
            self.assertEqual(first, ingestion.load_file(path, path.name))
            text, meta = first[0]
            self.assertIn("Sand & sea", text)
            self.assertEqual(meta["record_id"], "5")
            self.assertEqual(meta["source_url"], "https://example.org/beach")

    def test_duplicate_ids_cannot_write(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            path = root / "places.json"
            path.write_text('[{"id": 5, "name": "A"}, {"id": 5, "name": "B"}]')
            db = Mock()
            with patch.object(ingestion, "DATA_DIR", root):
                with self.assertRaises(ValueError):
                    ingestion.ingest_one(path, db, {})
            db.upsert_documents.assert_not_called()
            db.delete_chunks_for_source_except.assert_not_called()

    def test_failed_upsert_never_deletes_old_chunks(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            path = root / "source.txt"
            path.write_text("First record")
            db = Mock()
            db.upsert_documents.side_effect = RuntimeError("write failed")
            with patch.object(ingestion, "DATA_DIR", root):
                with self.assertRaises(RuntimeError):
                    ingestion.ingest_one(path, db, {})
            db.delete_chunks_for_source_except.assert_not_called()

    def test_successful_ingestion_upserts_before_cleanup(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            path = root / "source.txt"
            path.write_text("First record")
            db = Mock()
            db.delete_chunks_for_source_except.return_value = 0
            manifest = {}
            with patch.object(ingestion, "DATA_DIR", root):
                self.assertEqual(ingestion.ingest_one(path, db, manifest), (1, 0))
            self.assertEqual([call[0] for call in db.method_calls],
                             ["upsert_documents", "delete_chunks_for_source_except"])
            self.assertEqual(manifest["files"]["source.txt"]["status"], "success")

    def test_repository_files_and_benchmark_labels(self):
        tourism = Path(Config.KNOWLEDGE_FILE)
        chunks = ingestion.load_file(tourism, tourism.name)
        ids = [meta["chunk_id"] for _, meta in chunks]
        self.assertEqual(len(ids), len(set(ids)))
        keys = {(meta["source_file"], meta["record_id"]) for _, meta in chunks}
        questions = json.loads((tourism.parent.parent / "test/test_questions.json").read_text())
        for row in questions:
            self.assertTrue({(r["source_file"], r["record_id"])
                             for r in row["relevant_records"]} <= keys)
        text_file = tourism.parent / "politica.txt"
        self.assertTrue(ingestion.load_file(text_file, text_file.name))

    def test_csv_parsing(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "places.csv"
            path.write_text("id,name,description\n7,Fort,Historic site\n")
            chunks = ingestion.load_file(path, path.name)
            self.assertEqual(chunks[0][1]["record_id"], "7")
            self.assertIn("Historic site", chunks[0][0])


class RetrievalTests(unittest.TestCase):
    def setUp(self):
        self.db = Mock()
        self.db.search.return_value = {
            "ids": [["one", "two"]],
            "documents": [["First passage", "Second passage"]],
            "metadatas": [[{"record_id": "5", "title": "Beach", "source_file": "places.json"}] * 2],
            "distances": [[0.12, 0.38]],
        }
        self.retriever = Retriever(self.db)

    def test_distance_and_source_order(self):
        docs = self.retriever.retrieve("beach")
        self.assertEqual([d["distance"] for d in docs], [0.12, 0.38])
        self.assertNotIn("score", docs[0])
        context = self.retriever.build_context_from_documents(docs)
        self.assertIn("Source 2", context)
        sources = self.retriever.build_sources(docs)
        self.assertEqual([s["source_number"] for s in sources], [1, 2])
        self.assertEqual(sources[1]["excerpt"], "Second passage")
        self.assertEqual(sources[1]["chunk_id"], "two")

    def test_empty_query(self):
        self.assertEqual(self.retriever.retrieve(" "), [])
        self.db.search.assert_not_called()

    def test_inconsistent_vector_result(self):
        self.db.search.return_value["distances"] = [[0.12]]
        with self.assertRaises(ValueError):
            self.retriever.retrieve("beach")

    def test_rag_uses_one_retrieval(self):
        llm = Mock()
        llm.generate.return_value = "Beach [SOURCE 2]"
        result = RAGEngine(self.retriever, llm).answer_question("beach")
        self.db.search.assert_called_once()
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["sources"][1]["source_number"], 2)
        self.assertIn("Second passage", llm.generate.call_args.args[0])

    def test_missing_citation_retries_once_with_same_sources(self):
        llm = Mock()
        llm.generate.side_effect = ["Uncited response.", "Beach [SOURCE 2]"]
        result = RAGEngine(self.retriever, llm).answer_question("beach")
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["generation_attempts"], 2)
        self.db.search.assert_called_once()
        self.assertEqual(llm.generate.call_count, 2)
        for call in llm.generate.call_args_list:
            self.assertIn("Second passage", call.args[0])
        self.assertIn("previous attempt", llm.generate.call_args.args[0])

    def test_out_of_range_reference_retries_and_never_exposes_bad_answer(self):
        llm = Mock()
        llm.generate.side_effect = ["Wrong [SOURCE 8]", "Still uncited"]
        result = RAGEngine(self.retriever, llm).answer_question("beach")
        self.assertEqual(result["status"], "citation_error")
        self.assertEqual(result["generation_attempts"], 2)
        self.assertEqual(result["sources"], [])
        self.assertNotIn("Still uncited", result["answer"])
        self.assertIn("No numbered", result["citation_error"])
        self.db.search.assert_called_once()

    def test_insufficient_evidence_is_not_a_citation_failure(self):
        llm = Mock()
        llm.generate.return_value = "INSUFFICIENT_EVIDENCE"
        result = RAGEngine(self.retriever, llm).answer_question("beach")
        self.assertEqual(result["status"], "insufficient_evidence")
        self.assertEqual(result["sources"], [])
        llm.generate.assert_called_once()

    def test_valid_plain_reference_succeeds_without_retry(self):
        llm = Mock()
        llm.generate.return_value = "Beach. Source\u202f2."
        result = RAGEngine(self.retriever, llm).answer_question("beach")
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["generation_attempts"], 1)
        llm.generate.assert_called_once()

    def test_no_context_does_not_call_llm(self):
        self.db.search.return_value = {"ids": [[]], "documents": [[]],
                                       "metadatas": [[]], "distances": [[]]}
        llm = Mock()
        result = RAGEngine(self.retriever, llm).answer_question("beach")
        self.assertEqual(result["status"], "no_context")
        llm.generate.assert_not_called()

    def test_provider_error_has_no_sources(self):
        llm = Mock()
        llm.generate.side_effect = GenerationError("private provider detail")
        result = RAGEngine(self.retriever, llm).answer_question("beach")
        self.assertEqual(result["status"], "llm_error")
        self.assertEqual(result["sources"], [])
        self.assertNotIn("private", result["answer"])

    def test_empty_generation(self):
        llm = Mock()
        llm.generate.return_value = " "
        self.assertEqual(RAGEngine(self.retriever, llm).answer_question("beach")["status"],
                         "llm_error")


class DatabaseTests(unittest.TestCase):
    def setUp(self):
        self.client = Mock()
        self.collection = self.client.get_or_create_collection.return_value
        self.collection.metadata = {"embedding_model": Config.EMBEDDING_MODEL}
        self.collection.configuration = {"hnsw": {"space": "cosine"}}

    def test_explicit_cosine_and_empty_index(self):
        db = VectorDatabase(self.client)
        self.assertEqual(self.client.get_or_create_collection.call_args.kwargs["configuration"],
                         {"hnsw": {"space": "cosine"}})
        self.collection.count.return_value = 0
        self.assertEqual(db.search("beach")["ids"], [[]])
        self.collection.query.assert_not_called()

    def test_reject_mismatched_index(self):
        self.collection.configuration = {"hnsw": {"space": "l2"}}
        with self.assertRaises(RuntimeError):
            VectorDatabase(self.client)

    def test_top_k_clamped(self):
        self.collection.count.return_value = 2
        db = VectorDatabase(self.client)
        with patch("models.database.EmbeddingModel.get_embedding") as embedding:
            embedding.return_value.tolist.return_value = [1, 0]
            db.search("beach", 5)
            self.assertEqual(self.collection.query.call_args.kwargs["n_results"], 2)
        with self.assertRaises(ValueError):
            db.search("beach", 0)


class EvaluationTests(unittest.TestCase):
    def test_metrics(self):
        a, b = ("file", "1"), ("file", "2")
        self.assertEqual(calculate_retrieval_metrics([b, a, a], {a}, 3),
                         {"hit": 1, "record_recall": 1.0, "mrr": 0.5})

    def test_failure_included(self):
        retriever = Mock()
        retriever.retrieve.side_effect = RuntimeError("unavailable")
        results = evaluate(retriever, [{"question": "q", "relevant_records":
                                       [{"source_file": "file", "record_id": "1"}]}], 5)
        self.assertEqual(results[0]["status"], "retrieval_error")
        self.assertEqual(results[0]["hit"], 0)


if __name__ == "__main__":
    unittest.main()
