"""Compare retrieval modes on identical labelled queries; no Groq key required."""
import argparse
import json
import math
from datetime import datetime
from pathlib import Path
from statistics import mean, median
from time import perf_counter

from config import Config
from models.database import VectorDatabase
from models.hybrid_retriever import make_retriever
from models.query_rewrite import rewrite_query
from models.search_filters import SearchFilters
from test.evaluate import TEST_FILE, calculate_retrieval_metrics, record_key

ROOT = Path(__file__).resolve().parents[1]
EXTENDED = ROOT / "test" / "phase2_questions.json"


def load_questions():
    baseline = json.loads(TEST_FILE.read_text(encoding="utf-8"))
    return [{**q, "split": "baseline", "answerable": True, "filters": {}} for q in baseline] + json.loads(
        EXTENDED.read_text(encoding="utf-8")
    )


def evaluate_mode(retriever, questions, k, query_transform=None):
    rows = []
    for q in questions:
        filters = SearchFilters(**q.get("filters", {}))
        start = perf_counter()
        try:
            query = query_transform(q["question"]) if query_transform else q["question"]
            docs = retriever.retrieve(query, top_k=k, filters=filters)
            ranked = [record_key(doc["metadata"]) for doc in docs]
            distances = [doc["distance"] for doc in docs if doc.get("distance") is not None]
            status = "ok"
        except Exception as exc:
            ranked, distances = [], []
            status = f"error:{type(exc).__name__}"
        metrics = (calculate_retrieval_metrics(ranked, {record_key(m) for m in q["relevant_records"]}, k)
                   if q["answerable"] else {"hit": None, "record_recall": None, "mrr": None})
        rows.append({"question": q["question"], "split": q["split"], "answerable": q["answerable"],
                     "retrieved_records": ranked, "nearest_distance": min(distances) if distances else None,
                     "status": status, "seconds": perf_counter() - start, **metrics})
    return rows


def summarize(rows, split=None):
    cohort = [r for r in rows if r["answerable"] and (split is None or r["split"] == split)]
    if not cohort:
        return {}
    return {"n": len(cohort), "hit": mean(r["hit"] for r in cohort),
            "record_recall": mean(r["record_recall"] for r in cohort),
            "mrr": mean(r["mrr"] for r in cohort),
            "median_seconds": median(r["seconds"] for r in cohort),
            "errors": sum(r["status"] != "ok" for r in cohort)}


def gate_metrics(rows, threshold):
    """Query-level answerability classification, not citation or answer quality."""
    if any(r["status"] != "ok" for r in rows):
        raise ValueError("Do not calibrate on failed retrievals.")
    positive = [r for r in rows if r["answerable"]]
    negative = [r for r in rows if not r["answerable"]]
    if not positive or not negative:
        raise ValueError("Both answerable and unanswerable queries are required.")

    def accepted(row):
        d = row["nearest_distance"]
        return d is not None and math.isfinite(d) and d <= threshold

    sensitivity = mean(accepted(r) for r in positive)
    specificity = mean(not accepted(r) for r in negative)
    return {"answerable_accept_rate": sensitivity, "unanswerable_reject_rate": specificity,
            "balanced_accuracy": (sensitivity + specificity) / 2,
            "answerable_n": len(positive), "unanswerable_n": len(negative)}


def calibrate(rows):
    development = [r for r in rows if r["split"] == "development"]
    holdout = [r for r in rows if r["split"] == "holdout"]
    thresholds = sorted({0.0, 2.0} | {max(0.0, min(2.0, r["nearest_distance"]))
                        for r in development if r["nearest_distance"] is not None
                        and math.isfinite(r["nearest_distance"])})
    # Select on development only; prefer more conservative threshold on ties.
    threshold = max(thresholds, key=lambda t: (gate_metrics(development, t)["balanced_accuracy"], -t))
    return {"candidate_max_distance": threshold, "development": gate_metrics(development, threshold),
            "holdout": gate_metrics(holdout, threshold)}


def compare(db, questions, modes, k):
    output = {}
    for mode in modes:
        # Benchmark each mode without a cutoff (including user-configured one).
        retriever = make_retriever(mode, db=db, max_distance=2.0 if mode != "dense" else None)
        # "2" is the cosine upper bound; disable the gate for pure rank comparison.
        if hasattr(retriever, "max_distance"):
            retriever.max_distance = None
        rows = evaluate_mode(retriever, questions, k)
        output[mode] = {"rows": rows, "all_answerable": summarize(rows),
                        "baseline": summarize(rows, "baseline"),
                        "holdout": summarize(rows, "holdout"),
                        "errors": sum(r["status"] != "ok" for r in rows)}
        print(f"PHASE2_BENCHMARK {mode}: {json.dumps({key: value for key, value in output[mode].items() if key != 'rows'})}",
              flush=True)
    # The optional gate in HybridRetriever uses rewritten queries and the
    # nearest dense distance (not the final fused ranking's distances).
    calibration_rows = evaluate_mode(make_retriever("dense", db=db),
                                     [q for q in questions if q["split"] != "baseline"],
                                     1, query_transform=rewrite_query)
    if all(row["status"] == "ok" for row in calibration_rows):
        output["calibration"] = calibrate(calibration_rows)
        output["calibration"]["signal"] = "nearest cosine distance after query rewriting"
        print(f"PHASE2_CALIBRATION {json.dumps(output['calibration'])}", flush=True)
    else:
        output["calibration"] = {"errors": sum(row["status"] != "ok" for row in calibration_rows)}
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--modes", nargs="+", choices=["dense", "hybrid", "reranked"],
                        default=["dense", "hybrid", "reranked"])
    parser.add_argument("--k", type=int, default=Config.TOP_K)
    args = parser.parse_args()
    if args.k < 1:
        parser.error("--k must be positive")
    db = VectorDatabase()
    if not db.count():
        parser.error("Run the existing ingestion command before benchmarking.")
    output = compare(db, load_questions(), list(dict.fromkeys(args.modes)), args.k)
    path = ROOT / "test" / f"phase2_results_{datetime.now():%Y%m%d_%H%M%S}.json"
    path.write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Results saved: {path}")
    return int(any(result.get("errors", 0) for result in output.values()))


if __name__ == "__main__":
    raise SystemExit(main())
