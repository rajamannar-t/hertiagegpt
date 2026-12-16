"""Groq-compatible OpenAI client wrapper."""
import logging
from config import Config
from models.prompts import PromptBuilder

logger = logging.getLogger(__name__)


class GenerationError(RuntimeError):
    """Provider failure or unusable completion."""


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

    def generate(self, prompt):
        return self._complete(PromptBuilder.SYSTEM_INSTRUCTIONS, prompt)

    def resolve_search_query(self, system, payload):
        """Separate query-preparation instruction from grounded answer generation."""
        return self._complete(system, payload)

    def _complete(self, system, prompt):
        try:
            result = self.client.chat.completions.create(
                model=Config.MODEL_NAME,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": prompt},
                ],
                temperature=Config.TEMPERATURE,
                max_tokens=Config.MAX_TOKENS,
            )
            answer = (result.choices[0].message.content or "").strip()
            if not answer:
                raise GenerationError("Empty provider response")
            return answer
        except Exception as exc:
            # Do not disclose provider error payloads or credentials to users.
            logger.warning("LLM generation failed: %s", type(exc).__name__)
            raise GenerationError("Language-model service could not generate an answer.") from exc
