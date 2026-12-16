
import json
import csv
import sys
from pathlib import Path
from unittest import result
from datetime import datetime

# Add project root to Python path
PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from models.rag_engine import RAGEngine

timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

TEST_FILE = PROJECT_ROOT / "test" / "test_questions.json"
OUTPUT_FILE = (
    PROJECT_ROOT / "test" /
    f"evaluation_results_{timestamp}.csv"
)
TOP_K = 5


def calculate_retrieval_metrics(retrieved_ids, relevant_ids, k=5):
    retrieved = retrieved_ids[:k]
    relevant = set(relevant_ids)

    if not relevant:
        return None

    retrieved_set = set(retrieved)

    relevant_retrieved = len(retrieved_set & relevant)

    precision = relevant_retrieved / k
    recall = relevant_retrieved / len(relevant)

    if precision + recall:
        f1 = 2 * precision * recall / (precision + recall)
    else:
        f1 = 0.0

    reciprocal_rank = 0.0

    for rank, chunk_id in enumerate(retrieved, start=1):
        if chunk_id in relevant:
            reciprocal_rank = 1 / rank
            break

    return {
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "mrr": reciprocal_rank,
    }


def main():
    with open(TEST_FILE, "r", encoding="utf-8") as file:
        test_questions = json.load(file)

    rag = RAGEngine()

    results = []
    metric_values = []

    print("\n========== HeritageGPT Evaluation ==========\n")

    for index, test in enumerate(test_questions, start=1):
        question = test["question"]
        relevant_ids = test.get("relevant_chunk_ids", [])

        print(f"[{index}/{len(test_questions)}] {question}")

        try:
            result = rag.answer_question(question, top_k=TOP_K)

            retrieved_ids = [
                chunk["id"]
                for chunk in result.get("retrieved_chunks", [])
                if chunk.get("id") is not None
            ]
            print("\nRetrieved Chunk IDs:")
            print(retrieved_ids)

            print("\nExpected Relevant Chunk IDs:")
            print(relevant_ids)

            print("\nGenerated Answer:")
            print(result["answer"])

            print("-" * 60)

            metrics = calculate_retrieval_metrics(
                retrieved_ids,
                relevant_ids,
                TOP_K
            )

            if metrics is not None:
                metric_values.append(metrics)

            results.append({
                "question": question,
                "expected_answer": test.get("expected_answer", ""),
                "expected_facts": " | ".join(
                    test.get("expected_facts", [])
                ),
                "answerable": test.get("answerable", True),
                "retrieved_chunk_ids": " | ".join(retrieved_ids),
                "relevant_chunk_ids": " | ".join(relevant_ids),
                "precision_at_5": (
                    metrics["precision"] if metrics else ""
                ),
                "recall_at_5": (
                    metrics["recall"] if metrics else ""
                ),
                "f1_at_5": metrics["f1"] if metrics else "",
                "mrr": metrics["mrr"] if metrics else "",
                "generated_answer": result.get("answer", ""),
                "status": result.get("status", ""),
                # Fill these columns manually after reviewing answers.
                "answer_correct": "",
                "supported_claims": "",
                "total_claims": "",
                "expected_facts_covered": "",
                "expected_facts_count": "",
                "review_notes": "",
            })

        except Exception as error:
            print(f"Error: {error}")

    if not results:
        print("No evaluation results were generated.")
        return

    fieldnames = list(results[0].keys())

    with open(OUTPUT_FILE, "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(results)

    print("\n========== Retrieval Results ==========")

    if metric_values:
        count = len(metric_values)

        avg_precision = sum(
            item["precision"] for item in metric_values
        ) / count

        avg_recall = sum(
            item["recall"] for item in metric_values
        ) / count

        avg_f1 = sum(
            item["f1"] for item in metric_values
        ) / count

        avg_mrr = sum(
            item["mrr"] for item in metric_values
        ) / count

        print(f"Precision@{TOP_K}: {avg_precision:.4f}")
        print(f"Recall@{TOP_K}:    {avg_recall:.4f}")
        print(f"F1@{TOP_K}:        {avg_f1:.4f}")
        print(f"MRR:               {avg_mrr:.4f}")

        print(f"\nEvaluated questions: {count}")
    else:
        print("No questions had relevant chunk IDs labelled.")

    print(f"\nDetailed results saved to: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
