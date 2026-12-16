"""Real Chroma, MiniLM, dataset, OpenAI SDK and Streamlit integration.

Only the external Groq HTTP endpoint is substituted with a deterministic
response. No API key is required; run integration_tests.live_groq separately.
All database writes go to a temporary directory.
"""
import json
import tempfile
import unittest
from pathlib import Path
from statistics import mean
from unittest.mock import patch

# Missing dependencies deliberately fail the suite rather than silently skip.
import chromadb
import httpx
import numpy as np
import streamlit as st
from openai import OpenAI
from streamlit.testing.v1 import AppTest

from config import Config
from models.database import VectorDatabase
from models.embedding_model import EmbeddingModel
from models.llm import LLM, GenerationError
from models.rag_engine import RAGEngine
from models.retriever import Retriever
from preprocessing import ingest_knowledge_base as ingestion
from test.evaluate import TEST_FILE, evaluate
from test.compare_retrieval import compare, load_questions
from models.search_filters import SearchFilters
from models.hybrid_retriever import HybridRetriever
from models.conversation import contains_telugu
from test.evaluate_corpus import evaluate_corpus

ROOT = Path(__file__).resolve().parents[1]
QUESTION = "Tell me about Borra Caves."


class TestPipeline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.path = str(Path(cls.temp.name) / "chroma")
        cls.client = chromadb.PersistentClient(path=cls.path)
        cls.db = VectorDatabase(client=cls.client)
        manifest = {}
        source_files = sorted(p for p in ingestion.DATA_DIR.iterdir()
                              if p.is_file() and p.suffix.lower() in ingestion.SUPPORTED)
        cls.expected_count = sum(len(ingestion.load_file(p, p.name)) for p in source_files)
        # Real parsing, real model inference, real vector writes.
        for path in source_files:
            ingestion.ingest_one(path, cls.db, manifest)
        cls.initial_count = cls.db.count()
        # Same deterministic IDs should upsert, not duplicate.
        for path in source_files:
            ingestion.ingest_one(path, cls.db, manifest)
        cls.retriever = Retriever(cls.db)

    def test_real_embedding_shape_and_normalization(self):
        embeddings = EmbeddingModel.get_embeddings(["Borra Caves", "Bheemili Beach"])
        self.assertEqual(embeddings.shape, (2, 384))
        self.assertTrue(np.isfinite(embeddings).all())
        np.testing.assert_allclose(np.linalg.norm(embeddings, axis=1), [1, 1], atol=1e-5)

    def test_ingestion_idempotency_and_persistence(self):
        self.assertGreater(self.expected_count, 0)
        self.assertEqual(self.initial_count, self.expected_count)
        self.assertEqual(self.db.count(), self.expected_count)
        reopened = VectorDatabase(client=chromadb.PersistentClient(path=self.path))
        self.assertEqual(reopened.count(), self.expected_count)

    def test_cosine_retrieval_and_citation_identity(self):
        documents = self.retriever.retrieve(QUESTION, top_k=5)
        self.assertEqual(len(documents), 5)
        self.assertEqual(len({d["id"] for d in documents}), 5)
        distances = [d["distance"] for d in documents]
        self.assertTrue(all(-1e-5 <= d <= 2.00001 for d in distances))
        self.assertEqual(distances, sorted(distances))
        self.assertTrue(any("borra" in d["metadata"]["title"].casefold() for d in documents))
        sources = self.retriever.build_sources(documents)
        self.assertEqual([s["chunk_id"] for s in sources], [d["id"] for d in documents])
        self.assertEqual([s["source_number"] for s in sources], list(range(1, 6)))

    def test_real_source_scoped_deletion(self):
        # Different collection, so this test cannot mutate the evaluated corpus.
        with patch.object(Config, "COLLECTION_NAME", "integration_cleanup"):
            db = VectorDatabase(client=self.client)
            db.upsert_documents(["keep", "stale", "other"], ["Cave", "Temple", "Beach"],
                                [{"source_file": "one.txt"}, {"source_file": "one.txt"},
                                 {"source_file": "two.txt"}])
            self.assertEqual(db.delete_chunks_for_source_except("one.txt", {"keep"}), 1)
            self.assertEqual(set(db.collection.get(include=[])["ids"]), {"keep", "other"})

    def test_real_benchmark(self):
        questions = json.loads(TEST_FILE.read_text(encoding="utf-8"))
        rows = evaluate(self.retriever, questions, 5)
        self.assertEqual(len(rows), len(questions))
        self.assertTrue(all(r["status"] == "ok" for r in rows))
        hit = mean(r["hit"] for r in rows)
        recall = mean(r["record_recall"] for r in rows)
        mrr = mean(r["mrr"] for r in rows)
        print(f"\nREAL BENCHMARK: questions={len(rows)} hit@5={hit:.4f} "
              f"record_recall@5={recall:.4f} mrr@5={mrr:.4f}", flush=True)
        # A nonzero hit is a minimal smoke-test assertion, not a quality target.
        self.assertGreater(hit, 0)

    def test_phase2_real_filtered_hybrid(self):
        retriever = HybridRetriever(self.db)
        docs = retriever.retrieve("Suryalanka Beach", top_k=5,
                                  filters=SearchFilters("Bapatla", "Beaches"))
        self.assertTrue(docs)
        self.assertTrue(all(d["metadata"]["district"] == "Bapatla" for d in docs))
        self.assertTrue(all(d["metadata"]["record_id"] == "115" for d in docs))
        self.assertFalse(retriever.retrieve("beach", filters=SearchFilters("Not a district")))

    def test_phase2_real_mode_comparison(self):
        results = compare(self.db, load_questions(), ["dense", "hybrid", "reranked"], 5)
        for mode in ("dense", "hybrid", "reranked"):
            self.assertEqual(results[mode]["errors"], 0, f"{mode}: retrieval errors")
            self.assertGreater(results[mode]["all_answerable"]["hit"], 0)
            self.assertEqual(results[mode]["all_answerable"]["n"], 31)
        self.assertIn("holdout", results["calibration"])

    def make_llm(self, status=200, responses=None):
        requests = []
        responses = iter(responses) if responses is not None else None

        def handle(request):
            requests.append(json.loads(request.content))
            if status != 200:
                return httpx.Response(status, json={"error": {"message": "test failure"}})
            response = next(responses) if responses is not None else "Sample grounded response. [SOURCE 1]"
            finish, content = response if isinstance(response, tuple) else ("stop", response)
            return httpx.Response(200, json={
                "id": "test-completion", "object": "chat.completion",
                "created": 0, "model": Config.MODEL_NAME,
                "choices": [{"index": 0, "finish_reason": finish,
                             "message": {"role": "assistant", "content": content}}],
            })

        client = OpenAI(api_key="integration-test-only", max_retries=0,
                        base_url="https://api.groq.com/openai/v1",
                        http_client=httpx.Client(transport=httpx.MockTransport(handle)))
        self.addCleanup(client.close)
        return LLM(client=client), requests

    def test_rag_with_real_sdk_and_stubbed_http(self):
        llm, requests = self.make_llm()
        result = RAGEngine(self.retriever, llm).answer_question(QUESTION)
        self.assertEqual(result["status"], "success")
        self.assertIn("[SOURCE 1]", result["answer"])
        self.assertEqual(len(requests), 1)
        prompt = requests[0]["messages"][1]["content"]
        self.assertIn(result["sources"][0]["excerpt"], prompt)
        self.assertIn(result["sources"][0]["chunk_id"], prompt)

    def test_phase4_http_real_rag_adapter(self):
        from fastapi.testclient import TestClient
        from rag_api.main import create_app
        from rag_api.service import RagService

        llm, requests = self.make_llm()
        engine = RAGEngine(self.retriever, llm)
        client = TestClient(create_app(RagService(engine=engine, db=self.db)))
        ready = client.get("/internal/v1/ready")
        self.assertEqual(ready.status_code, 200, ready.text)
        self.assertEqual(ready.json()["missingCuratedRecords"], 0)
        response = client.post("/internal/v1/chat", json={"question": QUESTION, "topK": 5})
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertEqual(body["status"], "success")
        self.assertEqual(body["sources"][0]["sourceNumber"], 1)
        self.assertIn(body["sources"][0]["chunkId"], requests[0]["messages"][1]["content"])
        self.assertNotIn("retrievedChunks", body)

    def test_llm_provider_failure(self):
        llm, _ = self.make_llm(status=401)
        with self.assertRaises(GenerationError):
            llm.generate("example")
        result = RAGEngine(self.retriever, llm).answer_question(QUESTION)
        self.assertEqual(result["status"], "llm_error")
        self.assertEqual(result["sources"], [])

    def test_streamlit_chat_and_reset(self):
        llm, requests = self.make_llm()
        engine = RAGEngine(self.retriever, llm)
        st.cache_resource.clear()
        self.addCleanup(st.cache_resource.clear)
        with patch("models.rag_engine.RAGEngine", return_value=engine):
            app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=90).run()
            self.assertFalse(app.exception)
            self.assertFalse(app.error)
            app.chat_input[0].set_value(QUESTION).run()
            self.assertFalse(app.exception)
            self.assertFalse(app.error)
            messages = app.session_state["messages"]
            self.assertEqual(len(messages), 2)
            self.assertIn("[SOURCE 1]", messages[-1]["content"])
            self.assertEqual(len(messages[-1]["sources"]), 5)
            self.assertEqual(len(requests), 1)
            self.assertTrue(any("[SOURCE 1]" in str(element.value) for element in app.text))
            reset = next(button for button in app.button if "Start a new conversation" in button.label)
            reset.click().run()
            self.assertFalse(app.exception)
            self.assertEqual(app.session_state["messages"], [])


    def test_phase3_telugu_translation_and_real_retrieval(self):
        llm, requests = self.make_llm(responses=[
            '{"query": "Tell me about Borra Caves."}',
            "బొర్రా గుహలు [SOURCE 1]",
        ])
        engine = RAGEngine(HybridRetriever(self.db), llm)
        result = engine.answer_question("బొర్రా గుహల గురించి చెప్పండి")
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["answer_language"], "telugu")
        self.assertTrue(contains_telugu(result["answer"]))
        self.assertTrue(any("borra" in source["title"].casefold() for source in result["sources"]))
        self.assertEqual(len(requests), 2)
        self.assertIn("standalone English search query", requests[0]["messages"][0]["content"])
        self.assertIn("Write the answer in Telugu", requests[1]["messages"][1]["content"])
        self.assertTrue(result["map_markers"])
        self.assertEqual(result["map_markers"][0]["source_numbers"], [1])

    def test_phase3_itinerary_real_filtered_retrieval(self):
        llm, requests = self.make_llm(responses=[
            "Day 1: Suggested place [SOURCE 1]. Day 2: Suggested place [SOURCE 2].",
        ])
        engine = RAGEngine(HybridRetriever(self.db), llm)
        result = engine.answer_question("Plan a two-day trip in Visakhapatnam",
                                        filters=SearchFilters("Visakhapatnam"))
        self.assertEqual(result["status"], "success")
        self.assertTrue(result["itinerary"])
        self.assertGreater(len({source["record_id"] for source in result["sources"]}), 1)
        self.assertTrue(all(source["district"] == "Visakhapatnam" for source in result["sources"]))
        self.assertTrue(result["map_markers"])
        self.assertIn("day-by-day itinerary", requests[0]["messages"][1]["content"])

    def test_phase3_streamlit_followup_memory_opt_out_and_reset(self):
        llm, requests = self.make_llm(responses=[
            "Borra Caves [SOURCE 1]",
            '{"query": "Borra Caves geological formation"}',
            "Cave formation [SOURCE 1]",
            "Bheemili Beach [SOURCE 1]",
            "Amaravati [SOURCE 1]",
        ])
        engine = RAGEngine(HybridRetriever(self.db), llm)
        st.cache_resource.clear()
        self.addCleanup(st.cache_resource.clear)
        with patch("models.rag_engine.RAGEngine", return_value=engine):
            app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=90).run()
            self.assertFalse(app.exception)
            app.chat_input[0].set_value(QUESTION).run()
            self.assertFalse(app.exception)
            self.assertTrue(app.session_state["messages"][-1]["map_markers"])
            app.chat_input[0].set_value("How did they form?").run()
            self.assertFalse(app.exception)
            messages = app.session_state["messages"]
            self.assertEqual(len(messages), 4)
            self.assertEqual(messages[-1]["retrieval_query"], "Borra Caves geological formation")
            self.assertEqual(messages[-1]["query_resolution_attempts"], 1)
            payload = json.loads(requests[1]["messages"][1]["content"])
            self.assertEqual(payload["recent_searches"][0]["query"], QUESTION)
            self.assertNotIn("[SOURCE 1]", str(payload))
            self.assertEqual(len(requests), 3)
            memory = next(c for c in app.checkbox if "Remember recent" in c.label)
            memory.set_value(False).run()
            app.chat_input[0].set_value("Tell me about Bheemili Beach.").run()
            self.assertFalse(app.exception)
            self.assertEqual(len(requests), 4)
            self.assertEqual(app.session_state["messages"][-1]["query_resolution_attempts"], 0)
            # A separate session reuses the cached engine but has no previous search.
            other = AppTest.from_file(str(ROOT / "app.py"), default_timeout=90).run()
            other.chat_input[0].set_value("Tell me about Amaravati.").run()
            self.assertFalse(other.exception)
            self.assertEqual(len(other.session_state["messages"]), 2)
            self.assertEqual(len(requests), 5)
            reset = next(button for button in app.button if "Start a new conversation" in button.label)
            reset.click().run()
            self.assertFalse(app.exception)
            self.assertEqual(app.session_state["messages"], [])


    def test_phase3_telugu_completion_recovery_with_real_sdk(self):
        llm, requests = self.make_llm(responses=[
            ('length', None),
            '{"query": "Tell me about Borra Caves."}',
            ('length', None),
            "బొర్రా గుహలు [SOURCE 1]",
        ])
        with patch.object(Config, "MODEL_NAME", "openai/gpt-oss-120b"), \
             patch.object(Config, "MAX_TOKENS", 3072), \
             patch.object(Config, "RETRY_MAX_TOKENS", 6144), \
             patch.object(Config, "QUERY_MAX_TOKENS", 2048):
            result = RAGEngine(HybridRetriever(self.db), llm).answer_question("బొర్రా గుహల గురించి చెప్పండి")
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["query_resolution_attempts"], 2)
        self.assertEqual(result["generation_attempts"], 2)
        self.assertTrue(result["map_markers"])
        self.assertEqual([r["max_completion_tokens"] for r in requests], [2048, 4096, 3072, 6144])
        self.assertTrue(all(r["reasoning_effort"] == "low" for r in requests))
        self.assertTrue(all("max_tokens" not in r for r in requests))


    def test_phase35_corpus_retrieval_pilot(self):
        report = evaluate_corpus(self.db, ("dense", "hybrid", "reranked"), 5)
        for mode, result in report["modes"].items():
            summary = result["summary"]
            print(f"\nCORPUS PILOT {mode}: {summary}", flush=True)
            self.assertEqual(summary["n"], 24)
            self.assertEqual(summary["errors"], 0)
            # A pilot regression floor, not a production quality guarantee.
            self.assertGreaterEqual(summary["hit"], 0.75)

    def test_phase35_new_record_provenance_from_real_index(self):
        docs = HybridRetriever(self.db).retrieve("Ponduru Khadi GI application number", top_k=5)
        target = next(d for d in docs if d["metadata"]["record_id"] == "AP-GI-1049")
        self.assertEqual(target["metadata"]["source_date"], "2025-12-31")
        self.assertIn("Controller General", target["metadata"]["source_publisher"])
        self.assertEqual(target["metadata"]["source_locator"], "Andhra Pradesh section, application 1049")
        source = Retriever.build_sources([target])[0]
        self.assertEqual(source["source_number"], 1)
        self.assertEqual(source["source_url"], target["metadata"]["source_url"])

    def test_phase36_history_retrieval_pilot(self):
        report = evaluate_corpus(self.db, ("dense", "hybrid", "reranked"), 5, suite="phase36")
        for mode, result in report["modes"].items():
            summary = result["summary"]
            print(f"\nHISTORY PILOT {mode}: {summary}", flush=True)
            self.assertEqual(summary["n"], 24)
            self.assertEqual(summary["errors"], 0)
            # New corpus pilot; allow some semantically plausible alternate retrievals.
            self.assertGreaterEqual(summary["hit"], 0.70)

    def test_phase36_history_provenance_from_real_index(self):
        docs = HybridRetriever(self.db).retrieve(
            "Indian Museum accession 11359 copper plates Kalinga king Umavaraman", top_k=5)
        target = next(d for d in docs if d["metadata"]["record_id"] == "AP-HIST36-DHAVALAPETA-PLATE")
        source = Retriever.build_sources([target])[0]
        self.assertEqual(source["history_period"], "Archaeological evidence")
        self.assertEqual(source["source_publisher"], "Indian Museum, Kolkata")
        self.assertEqual(source["source_locator"], "Accession 11359")
        self.assertEqual(source["source_url"], "https://museumsofindia.gov.in/repository/record/im_kol-11359-52")
        self.assertEqual(source["district"], "")
