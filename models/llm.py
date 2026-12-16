"""Groq-compatible OpenAI client wrapper with safe completion diagnostics."""
import logging
from config import Config
from models.prompts import PromptBuilder

logger = logging.getLogger(__name__)

_GPT_OSS_MODELS = {"openai/gpt-oss-20b", "openai/gpt-oss-120b"}
_SAFE_FINISH_REASONS = {"stop", "length", "content_filter", "tool_calls", "function_call"}


class GenerationError(RuntimeError):
    """Provider failure or unusable completion; expose only a safe diagnostic code."""

    def __init__(self, message, *, code="provider_error", retryable=False):
        super().__init__(message)
        self.code = code
        self.retryable = retryable


class LLM:
    def __init__(self, client=None):
        if client is not None:
            self.client = client
            return
        if not Config.GROQ_API_KEY:
            raise RuntimeError("GROQ_API_KEY is missing. Add it to your .env file.")
        from openai import OpenAI
        self.client = OpenAI(api_key=Config.GROQ_API_KEY,
                             base_url="https://api.groq.com/openai/v1",
                             timeout=60.0, max_retries=2)

    def generate(self, prompt, *, retry=False, language="english"):
        budget = max(Config.MAX_TOKENS, Config.RETRY_MAX_TOKENS) if retry else Config.MAX_TOKENS
        return self._complete(
            PromptBuilder.SYSTEM_INSTRUCTIONS, prompt, budget=budget,
            stage="answer", low_reasoning=(language == "telugu" or retry),
        )

    def resolve_search_query(self, system, payload, *, retry=False):
        """Keep small translation/rewrite tasks separate from answer generation."""
        budget = Config.QUERY_MAX_TOKENS
        if retry:
            budget = max(budget, min(budget * 2, Config.RETRY_MAX_TOKENS))
        return self._complete(system, payload, budget=budget, stage="query", low_reasoning=True)

    def _complete(self, system, prompt, *, budget, stage, low_reasoning=False):
        if not 1 <= budget <= 65536:
            raise GenerationError("Invalid completion token configuration", code="invalid_token_budget")
        # Groq documents low/medium/high reasoning effort for these exact models.
        # Do not send model-specific options to arbitrary alternative models.
        options = {"extra_body": {"reasoning_effort": "low"}} if (
            low_reasoning and Config.MODEL_NAME in _GPT_OSS_MODELS
        ) else {}
        try:
            result = self.client.chat.completions.create(
                model=Config.MODEL_NAME,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": prompt},
                ],
                temperature=Config.TEMPERATURE,
                max_completion_tokens=budget,
                **options,
            )
        except Exception as exc:
            # Do not log provider error payloads, prompts, keys or reasoning text.
            logger.warning("Groq %s request failed: %s", stage, type(exc).__name__)
            raise GenerationError("Language-model service could not generate an answer.") from exc

        choice = result.choices[0] if result.choices else None
        finish_reason = getattr(choice, "finish_reason", None)
        finish_reason = finish_reason if finish_reason in _SAFE_FINISH_REASONS else "unknown"
        answer = (getattr(getattr(choice, "message", None), "content", None) or "").strip()
        if finish_reason == "length" or not answer:
            # Never return a truncated answer even if it happens to contain citations.
            code = "completion_limit" if finish_reason == "length" else "empty_completion"
            used = getattr(getattr(result, "usage", None), "completion_tokens", None)
            logger.warning("Groq %s %s: finish_reason=%s completion_tokens=%s budget=%d",
                           stage, code, finish_reason, used if isinstance(used, int) else "unknown", budget)
            raise GenerationError(
                "Incomplete language-model response", code=code,
                retryable=finish_reason not in {"content_filter", "tool_calls", "function_call"},
            )
        if finish_reason in {"content_filter", "tool_calls", "function_call"}:
            logger.warning("Groq %s unsupported completion: finish_reason=%s", stage, finish_reason)
            raise GenerationError("Unsupported language-model response", code="unsupported_completion")
        return answer
