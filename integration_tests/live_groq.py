"""Explicit live Groq smoke test after indexing; uses the user's local .env."""
import re
from config import Config
from models.rag_engine import RAGEngine


def main():
    if not Config.GROQ_API_KEY:
        print("BLOCKED: GROQ_API_KEY is missing. Configure it locally in .env.")
        return 2
    try:
        result = RAGEngine().answer_question("Tell me about Borra Caves.")
    except Exception as exc:
        print(f"FAIL: startup or retrieval error ({type(exc).__name__}).")
        return 1
    refs = {int(num) for num in re.findall(r"\[SOURCE\s+(\d+)\]", result["answer"], re.I)}
    valid = {s["source_number"] for s in result["sources"]}
    if result["status"] != "success" or not refs or not refs <= valid:
        print("FAIL: live answer missing, failed, or has invalid source numbers.")
        return 1
    print(f"PASS: live Groq response; {len(refs)} source number(s) present and in range.")
    print("Manual review of factual accuracy and citation support is still required.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
