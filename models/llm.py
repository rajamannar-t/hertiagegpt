"""Groq-compatible OpenAI client wrapper."""
import logging
from openai import OpenAI
from config import Config

logger = logging.getLogger(__name__)

class LLM:
    def __init__(self):
        api_key = getattr(Config, "GROQ_API_KEY", None)
        if not api_key:
            raise RuntimeError("GROQ_API_KEY is missing. Add it to your .env file.")
        self.client = OpenAI(api_key=api_key, base_url="https://api.groq.com/openai/v1", timeout=60.0, max_retries=2)

    def generate(self, prompt: str) -> str:
        try:
            response = self.client.chat.completions.create(
                model=Config.MODEL_NAME,
                messages=[
                    {"role": "system", "content": "You are HeritageGPT. Follow the user's grounded-source instructions."},
                    {"role": "user", "content": prompt},
                ],
                temperature=getattr(Config, "TEMPERATURE", 0.2),
                max_tokens=getattr(Config, "MAX_TOKENS", 1024),
            )
            return (response.choices[0].message.content or "").strip()
        except Exception as exc:
            logger.exception("LLM generation failed")
            return f"I couldn't generate an answer because the language-model service returned an error: {type(exc).__name__}. Please try again."
