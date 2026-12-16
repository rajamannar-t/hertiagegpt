"""Explicit live Groq smoke test after indexing; uses the user's local .env."""
import re

from config import Config
from models.rag_engine import RAGEngine

# Accept the preferred [SOURCE 1] as well as plain Source 1, Unicode whitespace,
# and common lists/ranges such as Sources 1, 2 and 3 or Sources 1–3.
# Use Unicode-aware regex matching rather than requiring literal square brackets.
_SOURCE_REFERENCES = re.compile(
    r"\bsources?\s+(\d+(?:\s*(?:[,;&/–—-]|\band\b)\s*(?:sources?\s+)?\d+)*)\b",
    re.IGNORECASE,
)


def reference_numbers(answer):
    """Extract numbered source references; not a factual-entailment check."""
    return {
        int(number)
        for match in _SOURCE_REFERENCES.finditer(answer or "")
        for number in re.findall(r"\d+", match.group(1))
    }


def validate_result(result):
    """Return a diagnostic error string, or None for a successful smoke check."""
    if result.get("status") != "success":
        return f"RAG status: {result.get('status', 'unknown')}"
    if not (result.get("answer") or "").strip():
        return "The answer is empty."
    valid = {source["source_number"] for source in result.get("sources", [])}
    refs = reference_numbers(result["answer"])
    if not refs:
        return "No numbered source references found in the answer."
    invalid = refs - valid
    if invalid:
        return f"Invalid source numbers: {sorted(invalid)}; available: {sorted(valid)}."
    return None


def main():
    if not Config.GROQ_API_KEY:
        print("BLOCKED: GROQ_API_KEY is missing. Configure it locally in .env.")
        return 2
    try:
        result = RAGEngine().answer_question("Tell me about Borra Caves.")
    except Exception as exc:
        print(f"FAIL: startup or retrieval error ({type(exc).__name__}).")
        return 1
    error = validate_result(result)
    if error:
        print(f"FAIL: {error}")
        return 1
    refs = reference_numbers(result["answer"])
    print(f"PASS: live Groq response; source numbers {sorted(refs)} present and in range.")
    print("Manual review of factual accuracy and citation support is still required.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
