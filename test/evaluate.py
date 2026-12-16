"""Offline retrieval evaluation: no Groq key required.

Labels are primary destination records, not unstable chunk identifiers. Hit@K
and MRR use the first K retrieved chunks; duplicate chunks do not inflate
record coverage. This measures retrieval only, not answer correctness.
"""
import argparse
import csv
import json
from datetime import datetime
from pathlib import Path
from statistics import mean

from config import Config
from models.retriever import Retriever

ROOT = Path(__file__).resolve().parents[1]
TEST_FILE = ROOT / "test" / "test_questions.json"


def record_key(metadata):
    return str(metadata.get("source_file", "")), str(metadata.get("record_id", ""))


def calculate_retrieval_metrics(retrieved, relevant, k):
    if not relevant or k < 1:
        raise ValueError("Evaluation requires labels and a positive k.")
    ranked = list(retrieved)[:k]
    found = set(ranked) & set(relevant)
    return {
        "hit": int(bool(found)),
        "record_recall": len(found) / len(set(relevant)),
        "mrr": next((1 / rank for rank, key in enumerate(ranked, 1)
                     if key in relevant), 0.0),
    }


def evaluate(retriever, questions, k):
    rows = []
    for question in questions:
        relevant = {record_key(m) for m in question["relevant_records"]}
        try:
            chunks = retriever.retrieve(question["question"], top_k=k)
            ranked = [record_key(chunk["metadata"]) for chunk in chunks]
            metrics = calculate_retrieval_metrics(ranked, relevant, k)
            status = "ok"
        except Exception:
            # Failed retrievals count as zero, rather than disappearing from the mean.
            ranked = []
            metrics = calculate_retrieval_metrics([], relevant, k)
            status = "retrieval_error"
        rows.append({"question": question["question"],
                     "relevant_records": json.dumps(sorted(relevant)),
                     "retrieved_records": json.dumps(ranked),
                     "status": status, **metrics})
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--k", type=int, default=Config.TOP_K)
    args = parser.parse_args()
    if args.k < 1:
        parser.error("--k must be positive")
    questions = json.loads(TEST_FILE.read_text(encoding="utf-8"))
    if not questions or any(not q.get("relevant_records") for q in questions):
        parser.error("Every retrieval question needs labelled records.")
    retriever = Retriever()
    if not retriever.db.count():
        parser.error("Vector collection is empty. Run the ingestion command first.")
    rows = evaluate(retriever, questions, args.k)
    output = ROOT / "test" / f"evaluation_results_{datetime.now():%Y%m%d_%H%M%S}.csv"
    with output.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"Hit@{args.k}: {mean(r['hit'] for r in rows):.4f}")
    print(f"Record Recall@{args.k}: {mean(r['record_recall'] for r in rows):.4f}")
    print(f"MRR@{args.k}: {mean(r['mrr'] for r in rows):.4f}")
    errors = sum(r["status"] != "ok" for r in rows)
    print(f"Questions: {len(rows)} | retrieval errors: {errors} | CSV: {output}")
    return int(errors > 0)


if __name__ == "__main__":
    raise SystemExit(main())
