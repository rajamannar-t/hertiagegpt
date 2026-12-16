import json
import unittest
from pathlib import Path
from unittest.mock import Mock
from uuid import UUID, uuid4

from fastapi.testclient import TestClient

from integration_tests.api_fixture import FixtureService
from preprocessing.validate_corpus import CORPUS_FILES
from rag_api.main import create_app
from rag_api.schemas import ChatRequest, Readiness
from rag_api.service import RagService, ServiceUnavailable


class TestRagApi(unittest.TestCase):
    def setUp(self):
        self.service = FixtureService()
        self.client = TestClient(create_app(self.service))

    def post(self, body):
        return self.client.post("/internal/v1/chat", json=body)

    def test_chat_camel_case_and_provenance(self):
        request_id = str(uuid4())
        response = self.client.post("/internal/v1/chat", json={
            "question": "Who was Kubja Vishnuvardhana?", "language": "english",
            "topK": 5, "filters": {"category": "History"},
            "history": [{"query": "Eastern Chalukyas", "citedTitles": ["Vengi"]}],
        }, headers={"X-Request-ID": request_id})
        self.assertEqual(response.status_code, 200, response.text)
        data = response.json()
        self.assertEqual(data["requestId"], request_id)
        self.assertEqual(response.headers["X-Request-ID"], request_id)
        self.assertEqual(data["sources"][0]["sourceNumber"], 1)
        self.assertEqual(data["sources"][0]["sourcePublisher"], "Fixture publisher")
        self.assertIsNone(data["sources"][0]["latitude"])
        self.assertNotIn("retrievedChunks", data)
        self.assertNotIn("retrieved_chunks", data)

    def test_telugu(self):
        response = self.post({"question": "బొర్రా గుహలు", "language": "telugu"})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertIn("పరీక్ష", response.json()["answer"])
        self.assertEqual(response.json()["answerLanguage"], "telugu")

    def test_insufficient_evidence_preserved(self):
        response = self.post({"question": "fixture-insufficient"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "insufficient_evidence")
        self.assertEqual(response.json()["sources"], [])

    def test_invalid_requests(self):
        for body in ({}, {"question": " "}, {"question": "x" * 2001},
                     {"question": "test", "topK": 11},
                     {"question": "test", "topK": "5"},
                     {"question": "test", "language": "hindi"},
                     {"question": "test", "history": [{"query": "test"}] * 4},
                     {"question": "test", "history": [{"query": "test", "citedTitles": ["x"] * 6}]},
                     {"question": "test", "unknown": "secret"},
                     {"question": "test", "filters": {"district": "x" * 101}}):
            with self.subTest(body=str(body)[:100]):
                response = self.post(body)
                self.assertEqual(response.status_code, 422)
                self.assertEqual(response.json()["code"], "INVALID_REQUEST")
                UUID(response.json()["requestId"])

    def test_health_and_readiness(self):
        self.assertEqual(self.client.get("/internal/v1/health").json(), {"status": "UP"})
        self.assertEqual(self.client.get("/internal/v1/ready").status_code, 200)
        self.service.readiness = lambda: Readiness(status="NOT_READY", indexed_chunks=5,
                                                    missing_curated_records=3, reason="INDEX_INCOMPLETE")
        response = self.client.get("/internal/v1/ready")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["missingCuratedRecords"], 3)

    def test_busy(self):
        response = self.post({"question": "fixture-busy"})
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["code"], "RAG_BUSY")

    def test_unexpected_failure_is_redacted(self):
        def fail(_):
            raise RuntimeError("provider-key-PRIVATE")
        self.service.chat = fail
        response = self.post({"question": "secret-question"})
        self.assertEqual(response.status_code, 500)
        self.assertNotIn("provider-key-PRIVATE", response.text)
        self.assertNotIn("secret-question", response.text)

    def test_invalid_source_identity_fails_closed(self):
        original = self.service.chat
        def invalid(request):
            result = original(request)
            result["sources"][0]["source_number"] = 7
            return result
        self.service.chat = invalid
        self.assertEqual(self.post({"question": "test"}).status_code, 500)

    def test_detect_stale_index_and_forward_request(self):
        root = Path(__file__).resolve().parents[1] / "datasets"
        metadata = [{"source_file": filename, "record_id": record["id"]}
                    for filename in CORPUS_FILES
                    for record in json.loads((root / filename).read_text(encoding="utf-8"))]
        db = Mock()
        engine = Mock()
        db.collection.get.return_value = {"ids": ["one"], "metadatas": metadata[:1]}
        adapter = RagService(engine=engine, db=db, dataset_directory=root)
        self.assertEqual(adapter.readiness().missing_curated_records, len(metadata) - 1)
        request = ChatRequest.model_validate({"question": "test", "topK": 3,
             "history": [{"query": "before", "citedTitles": ["Vengi"]}],
             "filters": {"district": "Guntur"}, "language": "telugu", "itinerary": True})
        with self.assertRaises(ServiceUnavailable):
            adapter.chat(request)
        engine.answer_question.assert_not_called()
        db.collection.get.return_value = {"ids": list(map(str, range(len(metadata)))), "metadatas": metadata}
        self.assertEqual(adapter.readiness().status, "UP")
        adapter.chat(request)
        args, kwargs = engine.answer_question.call_args
        self.assertEqual(args, ("test",))
        self.assertEqual(kwargs["top_k"], 3)
        self.assertEqual(kwargs["filters"].district, "Guntur")
        self.assertEqual(kwargs["history"][0]["cited_titles"], ["Vengi"])
        self.assertEqual(kwargs["language"], "telugu")
        self.assertTrue(kwargs["itinerary"])
        adapter._slot.acquire()
        try:
            with self.assertRaisesRegex(ServiceUnavailable, "RAG_BUSY"):
                adapter.chat(request)
        finally:
            adapter._slot.release()
