"""Explicit live Groq smoke test after indexing; uses the user's local .env."""
from config import Config
from models.rag_engine import RAGEngine

from models.citations import reference_numbers, citation_error


def validate_result(result):
    """Return a diagnostic error string, or None for a successful smoke check."""
    if result.get("status") != "success":
        return f"RAG status: {result.get('status', 'unknown')}"
    if not (result.get("answer") or "").strip():
        return "The answer is empty."
    valid = {source["source_number"] for source in result.get("sources", [])}
    return citation_error(result["answer"], valid)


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
        print(f"Retrieved chunks: {result.get('retrieved_count', 0)}; generation attempts: {result.get('generation_attempts', 0)}")
        if result.get("citation_error"):
            print(f"Citation validation: {result['citation_error']}")
        return 1
    refs = reference_numbers(result["answer"])
    print(f"PASS: live Groq response; source numbers {sorted(refs)} present and in range.")
    print(f"Generation attempts: {result.get('generation_attempts', 0)}")
    print("Manual review of factual accuracy and citation support is still required.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
