"""Regression tests for empty/truncated Groq completions and bounded retries."""
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from config import Config
from models.llm import LLM, GenerationError
from models.rag_engine import RAGEngine
from models.retriever import Retriever


def completion(content, finish="stop", used=100):
    return SimpleNamespace(
        choices=[SimpleNamespace(finish_reason=finish,
                                 message=SimpleNamespace(content=content,
                                                         reasoning="Never display this reasoning"))],
        usage=SimpleNamespace(completion_tokens=used),
    )


class CompletionRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.client = Mock()
        self.create = self.client.chat.completions.create
        self.llm = LLM(self.client)
        self.retriever = Mock(spec=Retriever)
        self.retriever.retrieve.return_value = [
            {"id": "cave", "text": "Borra Caves evidence.", "distance": 0.1,
             "metadata": {"title": "Borra Caves", "source_file": "places.json",
                          "record_id": "3"}}]
        self.retriever.build_sources.side_effect = Retriever.build_sources
        self.retriever.build_context_from_documents.side_effect = Retriever.build_context_from_documents
        self.engine = RAGEngine(self.retriever, self.llm)
        self.addCleanup(patch.stopall)
        patch.object(Config, "MODEL_NAME", "openai/gpt-oss-120b").start()
        patch.object(Config, "MAX_TOKENS", 3072).start()
        patch.object(Config, "RETRY_MAX_TOKENS", 6144).start()
        patch.object(Config, "QUERY_MAX_TOKENS", 2048).start()

    def test_telugu_empty_length_completion_retries_with_fresh_budget(self):
        self.create.side_effect = [
            completion('{"query":"Borra Caves"}'),
            completion(None, "length", 3072),
            completion("బొర్రా గుహలు [SOURCE 1]"),
        ]
        result = self.engine.answer_question("బొర్రా గుహలు")
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["generation_attempts"], 2)
        self.assertEqual(result["query_resolution_attempts"], 1)
        self.retriever.retrieve.assert_called_once()
        requests = [call.kwargs for call in self.create.call_args_list]
        self.assertEqual([r["max_completion_tokens"] for r in requests], [2048, 3072, 6144])
        self.assertTrue(all(r["extra_body"]["reasoning_effort"] == "low" for r in requests))
        self.assertTrue(all("max_tokens" not in r for r in requests))
        self.assertNotIn("Never display", result["answer"])

    def test_truncated_cited_answer_never_accepted(self):
        self.create.side_effect = [
            completion("Partial [SOURCE 1]", "length", 3072),
            completion("Still partial [SOURCE 1]", "length", 6144),
        ]
        result = self.engine.answer_question("Borra Caves")
        self.assertEqual(result["status"], "llm_error")
        self.assertEqual(result["generation_error"], "completion_limit")
        self.assertEqual(result["generation_attempts"], 2)
        self.assertFalse(result["sources"])
        self.assertFalse(result["map_markers"])
        self.assertNotIn("Partial", result["answer"])

    def test_empty_stop_retries_once(self):
        self.create.side_effect = [completion(" "), completion("Caves [SOURCE 1]")]
        result = self.engine.answer_question("Borra Caves")
        self.assertEqual(result["status"], "success")
        self.assertEqual(self.create.call_count, 2)

    def test_empty_query_resolution_retries_before_retrieving(self):
        self.create.side_effect = [
            completion(None, "length", 2048),
            completion('{"query":"Borra Caves"}'),
            completion("బొర్రా గుహలు [SOURCE 1]"),
        ]
        result = self.engine.answer_question("బొర్రా గుహలు")
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["query_resolution_attempts"], 2)
        self.assertEqual(result["generation_attempts"], 1)
        self.retriever.retrieve.assert_called_once_with("Borra Caves", top_k=5)
        self.assertEqual([r.kwargs["max_completion_tokens"] for r in self.create.call_args_list],
                         [2048, 4096, 3072])

    def test_unresolved_query_never_retrieves(self):
        self.create.side_effect = [completion(None), completion(None, "length")]
        result = self.engine.answer_question("బొర్రా గుహలు")
        self.assertEqual(result["status"], "query_resolution_error")
        self.assertEqual(result["query_resolution_attempts"], 2)
        self.assertEqual(result["query_resolution_error"], "completion_limit")
        self.retriever.retrieve.assert_not_called()

    def test_provider_error_does_not_trigger_application_retry(self):
        self.create.side_effect = RuntimeError("private provider detail")
        with self.assertLogs("models.llm", level="WARNING") as logs:
            result = self.engine.answer_question("Borra Caves")
        self.assertEqual(result["status"], "llm_error")
        self.assertEqual(result["generation_attempts"], 1)
        self.create.assert_called_once()
        self.assertNotIn("private provider detail", str(logs.output))

    def test_no_model_specific_options_for_other_models(self):
        with patch.object(Config, "MODEL_NAME", "another-model"):
            self.create.return_value = completion("Answer")
            self.llm.generate("prompt", language="telugu")
        self.assertNotIn("extra_body", self.create.call_args.kwargs)

    def test_normal_english_does_not_change_reasoning_effort(self):
        self.create.return_value = completion("Answer")
        self.llm.generate("prompt")
        self.assertNotIn("extra_body", self.create.call_args.kwargs)

    def test_content_filter_is_not_retried(self):
        self.create.return_value = completion("Caves [SOURCE 1]", "content_filter")
        result = self.engine.answer_question("Borra Caves")
        self.assertEqual(result["status"], "llm_error")
        self.assertEqual(result["generation_error"], "unsupported_completion")
        self.create.assert_called_once()

    def test_diagnostic_does_not_expose_model_reasoning(self):
        self.create.return_value = completion(None, "length", 3072)
        with self.assertLogs("models.llm", level="WARNING") as logs:
            with self.assertRaises(GenerationError) as error:
                self.llm.generate("prompt")
        self.assertTrue(error.exception.retryable)
        self.assertIn("finish_reason=length", str(logs.output))
        self.assertIn("completion_tokens=3072", str(logs.output))
        self.assertNotIn("Never display", str(logs.output))

    def test_invalid_budget_rejected_before_call(self):
        with patch.object(Config, "MAX_TOKENS", 0):
            with self.assertRaises(GenerationError) as error:
                self.llm.generate("prompt")
        self.assertEqual(error.exception.code, "invalid_token_budget")
        self.create.assert_not_called()


if __name__ == "__main__":
    unittest.main()
