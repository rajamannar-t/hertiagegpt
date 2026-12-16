"""Opt-in multilingual conversation/itinerary smoke test with real Groq calls.

Run locally after indexing: python -m integration_tests.live_phase3
Uses the configured Groq model and retrieval mode. No keys are printed.
"""
import argparse

from config import Config
from integration_tests.live_groq import validate_result
from models.conversation import contains_telugu, recent_searches
from models.rag_engine import RAGEngine
from models.search_filters import SearchFilters


def run(engine, *, telugu_only=False):
    history = []

    def check(label, question, **kwargs):
        result = engine.answer_question(question, **kwargs)
        error = validate_result(result)
        if error:
            print(f"FAIL: {label}: {error}")
            print(f"Query attempts: {result.get('query_resolution_attempts', 0)}; "
                  f"answer attempts: {result.get('generation_attempts', 0)}")
            diagnostic = result.get("generation_error") or result.get("query_resolution_error")
            if diagnostic:
                print(f"Completion diagnostic: {diagnostic}")
            return None
        print(f"PASS: {label}; resolution calls={result['query_resolution_attempts']}, "
              f"generation attempts={result['generation_attempts']}, "
              f"map pins={len(result['map_markers'])}")
        print(f"Search: {result['retrieval_query']}\nAnswer: {result['answer']}\n")
        return result

    if not telugu_only:
        initial = check("English question", "Tell me about Borra Caves.")
        if not initial:
            return 1
        history.append({"role": "assistant", "content": initial["answer"], **initial})
        followup = check("Contextual follow-up", "How were they formed?",
                         history=recent_searches(history))
        if not followup or "borra" not in followup["retrieval_query"].casefold():
            print("FAIL: follow-up did not resolve to Borra Caves.")
            return 1

    telugu = check("Telugu question", "బొర్రా గుహల గురించి చెప్పండి")
    if (not telugu or not contains_telugu(telugu["answer"])
            or not telugu["query_resolution_attempts"]
            or "borra" not in telugu["retrieval_query"].casefold()):
        print("FAIL: Telugu translation or answer-language check.")
        return 1

    if telugu_only:
        print("PASS: Telugu live smoke check. Review translation and factual citation support manually.")
        return 0

    trip = check("Grounded itinerary", "Plan a two-day heritage trip in Visakhapatnam.",
                 filters=SearchFilters("Visakhapatnam"))
    if not trip or not trip["itinerary"] or not trip["map_markers"]:
        print("FAIL: itinerary or cited map markers missing.")
        return 1
    print("PASS: Phase 3 live smoke checks. Review translation, contextual intent, "
          "factual and citation support, itinerary feasibility and map coordinates manually.")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--telugu-only", action="store_true", help="Run only the Telugu smoke check.")
    args = parser.parse_args()
    if not Config.GROQ_API_KEY:
        print("BLOCKED: GROQ_API_KEY is missing. Configure it locally in .env.")
        return 2
    try:
        print(f"Model: {Config.MODEL_NAME}; retrieval mode: {Config.RETRIEVAL_MODE}")
        print(f"Completion budgets: query={Config.QUERY_MAX_TOKENS}, "
              f"answer={Config.MAX_TOKENS}, retry={Config.RETRY_MAX_TOKENS}")
        return run(RAGEngine(), telugu_only=args.telugu_only)
    except Exception as exc:
        print(f"FAIL: startup or retrieval error ({type(exc).__name__}).")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
