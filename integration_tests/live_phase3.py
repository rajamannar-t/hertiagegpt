"""Opt-in multilingual conversation/itinerary smoke test with real Groq calls.

Run locally after indexing: python -m integration_tests.live_phase3
Uses the configured Groq model and retrieval mode. No keys are printed.
"""
from config import Config
from integration_tests.live_groq import validate_result
from models.conversation import contains_telugu, recent_searches
from models.rag_engine import RAGEngine
from models.search_filters import SearchFilters


def run(engine):
    history = []

    def check(label, question, **kwargs):
        result = engine.answer_question(question, **kwargs)
        error = validate_result(result)
        if error:
            print(f"FAIL: {label}: {error}")
            return None
        print(f"PASS: {label}; resolution calls={result['query_resolution_attempts']}, "
              f"generation attempts={result['generation_attempts']}, "
              f"map pins={len(result['map_markers'])}")
        print(f"Search: {result['retrieval_query']}\nAnswer: {result['answer']}\n")
        return result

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

    trip = check("Grounded itinerary", "Plan a two-day heritage trip in Visakhapatnam.",
                 filters=SearchFilters("Visakhapatnam"))
    if not trip or not trip["itinerary"] or not trip["map_markers"]:
        print("FAIL: itinerary or cited map markers missing.")
        return 1
    print("PASS: Phase 3 live smoke checks. Review translation, contextual intent, "
          "factual and citation support, itinerary feasibility and map coordinates manually.")
    return 0


def main():
    if not Config.GROQ_API_KEY:
        print("BLOCKED: GROQ_API_KEY is missing. Configure it locally in .env.")
        return 2
    try:
        print(f"Retrieval mode: {Config.RETRIEVAL_MODE}")
        return run(RAGEngine())
    except Exception as exc:
        print(f"FAIL: startup or retrieval error ({type(exc).__name__}).")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
