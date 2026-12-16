"""Curated-corpus pilot retrieval benchmark (no Groq key required)."""
import argparse
import json
from datetime import datetime
from pathlib import Path

from config import Config
from models.database import VectorDatabase
from models.hybrid_retriever import make_retriever
from test.compare_retrieval import evaluate_mode, summarize

ROOT = Path(__file__).resolve().parents[1]
QUESTION_FILE = ROOT / "test" / "phase35_questions.json"
QUESTION_FILES = {"phase35": QUESTION_FILE, "phase36": ROOT / "test" / "phase36_questions.json"}


def load_questions(suite="phase35"):
    if suite not in QUESTION_FILES:
        raise ValueError(f"Unknown corpus suite: {suite}")
    return json.loads(QUESTION_FILES[suite].read_text(encoding="utf-8"))


def evaluate_corpus(db, modes=("dense", "hybrid", "reranked"), k=5, suite="phase35"):
    if k < 1:
        raise ValueError("k must be positive")
    questions = load_questions(suite)
    report = {"scope": "development pilot; not a held-out answer-accuracy benchmark",
              "suite": suite, "k": k, "question_count": len(questions), "modes": {}}
    for mode in modes:
        retriever = make_retriever(mode, db=db, max_distance=2.0 if mode != "dense" else None)
        if hasattr(retriever, "max_distance"):
            retriever.max_distance = None
        rows = evaluate_mode(retriever, questions, k)
        report["modes"][mode] = {"summary": summarize(rows), "rows": rows}
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--modes", nargs="+", choices=("dense", "hybrid", "reranked"),
                        default=("dense", "hybrid", "reranked"))
    parser.add_argument("--suite", choices=tuple(QUESTION_FILES), default="phase35")
    parser.add_argument("--k", type=int, default=Config.TOP_K)
    args = parser.parse_args()
    if args.k < 1:
        parser.error("--k must be positive")
    db = VectorDatabase()
    # A nonempty old Phase 3 collection is not sufficient; require the new corpus labels.
    available = {(m["metadata"].get("source_file"), str(m["metadata"].get("record_id")))
                 for m in db.fetch_corpus()}
    expected = {(r["source_file"], r["record_id"]) for q in load_questions(args.suite)
                for r in q["relevant_records"]}
    if not expected <= available:
        parser.error("New labelled corpus records are missing. Run ingestion first.")
    result = evaluate_corpus(db, args.modes, args.k, suite=args.suite)
    path = ROOT / "test" / f"{args.suite}_results_{datetime.now():%Y%m%d_%H%M%S}.json"
    path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({mode: value["summary"] for mode, value in result["modes"].items()}, indent=2))
    print(f"Detailed pilot retrieval report: {path}")
    print("Retrieval metrics are not a measure of factual accuracy; expected facts support manual answer review.")
    return int(any(m["summary"]["errors"] for m in result["modes"].values()))


if __name__ == "__main__":
    raise SystemExit(main())
