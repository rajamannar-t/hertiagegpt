"""Create an opt-in answer review worksheet; live Groq requests are charged/limited."""
import argparse
import json
from datetime import datetime
from pathlib import Path

from config import Config
from models.citations import reference_numbers
from models.hybrid_retriever import make_retriever
from models.rag_engine import RAGEngine
from models.search_filters import SearchFilters
from test.compare_retrieval import load_questions


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=["dense", "hybrid", "reranked"], default="hybrid")
    parser.add_argument("--limit", type=int, default=3)
    parser.add_argument("--split", choices=["baseline", "development", "holdout", "all"], default="holdout")
    args = parser.parse_args()
    if args.limit < 1:
        parser.error("--limit must be positive")
    if not Config.GROQ_API_KEY:
        parser.error("Configure GROQ_API_KEY locally first.")
    engine = RAGEngine(retriever=make_retriever(args.mode))
    rows = []
    questions = [q for q in load_questions() if args.split == "all" or q["split"] == args.split]
    for q in questions[:args.limit]:
        try:
            response = engine.answer_question(q["question"], filters=SearchFilters(**q.get("filters", {})))
        except Exception as exc:
            response = {"status": f"error:{type(exc).__name__}", "answer": "", "sources": []}
        refs = reference_numbers(response["answer"])
        rows.append({"question": q["question"], "answerable": q["answerable"],
                     "expected_facts": q.get("expected_facts", []), "label_note": q.get("label_note", ""),
                     "answer": response["answer"], "status": response["status"],
                     "cited_sources": sorted(refs), "source_evidence": response["sources"],
                     "review": {"total_factual_claims": None, "supported_claims": None,
                                "answer_correct": None, "relevant": None, "notes": ""}})
    path = Path(__file__).parent / f"answer_review_{datetime.now():%Y%m%d_%H%M%S}.json"
    path.write_text(json.dumps({"model": Config.MODEL_NAME, "mode": args.mode, "rows": rows},
                               ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Review worksheet: {path}. Rate factual claims against the cited excerpts; do not infer accuracy from citation syntax.")
    return int(any(r["status"].startswith("error:") or r["status"] in {"llm_error", "citation_error"} for r in rows))


if __name__ == "__main__":
    raise SystemExit(main())
