
"""RAG pipeline: retrieve once, reuse identical chunks for context and citations."""

import logging
from models.retriever import Retriever
from models.prompts import PromptBuilder
from models.llm import LLM

logger = logging.getLogger(__name__)


class RAGEngine:
    def __init__(self):
        self.retriever = Retriever()
        self.llm = LLM()

    def answer_question(self, question: str, top_k: int = 5) -> dict:
        question = (question or "").strip()

        if not question:
            return {
                "question": question,
                "answer": "Please enter a question.",
                "sources": [],
                "retrieved_chunks": [],
                "status": "empty",
            }

        documents = self.retriever.retrieve(question, top_k=top_k)

        # Preserve the exact retrieved chunks for evaluation.
        retrieved_chunks = [
            {
                "id": doc.get("id"),
                "distance": doc.get("distance"),
                "score": doc.get("score"),
                "text": doc.get("text", ""),
                "metadata": doc.get("metadata", {}),
            }
            for doc in documents
        ]

        if not documents:
            return {
                "question": question,
                "answer": (
                    "I couldn't find relevant information in the current "
                    "HeritageGPT knowledge base. Try asking about a specific "
                    "destination, district, heritage site, or topic."
                ),
                "sources": [],
                "retrieved_chunks": [],
                "status": "no_context",
                "retrieved_count": 0,
            }

        context = self.retriever.build_context_from_documents(documents)
        prompt = PromptBuilder.build_prompt(
            context=context,
            question=question
        )

        answer = self.llm.generate(prompt)

        return {
            "question": question,
            "answer": answer,
            "sources": self.retriever.build_sources(documents),
            "retrieved_chunks": retrieved_chunks,
            "status": (
                "success"
                if not answer.startswith("I couldn't generate an answer")
                else "llm_error"
            ),
            "retrieved_count": len(documents),
        }
