"""Retrieve once and preserve the same numbered chunks for prompt and citations."""
from config import Config
from models.retriever import Retriever
from models.prompts import PromptBuilder
from models.llm import LLM, GenerationError


class RAGEngine:
    def __init__(self, retriever=None, llm=None):
        self.retriever = retriever if retriever is not None else Retriever()
        self.llm = llm if llm is not None else LLM()

    def answer_question(self, question, top_k=Config.TOP_K):
        question = (question or "").strip()
        result = {"question": question, "answer": "", "sources": [],
                  "retrieved_chunks": [], "status": "empty", "retrieved_count": 0}
        if not question:
            return {**result, "answer": "Please enter a question."}

        documents = self.retriever.retrieve(question, top_k=top_k)
        result.update(retrieved_chunks=documents, retrieved_count=len(documents))
        if not documents:
            return {**result, "status": "no_context",
                    "answer": "No source material was found. Ensure the knowledge base has been indexed."}

        context = self.retriever.build_context_from_documents(documents)
        prompt = PromptBuilder.build_prompt(context, question)
        try:
            answer = self.llm.generate(prompt).strip()
            if not answer:
                raise GenerationError("Empty answer")
        except GenerationError:
            return {**result, "status": "llm_error",
                    "answer": "The language-model service could not generate an answer. Please try again."}

        return {**result, "answer": answer, "status": "success",
                "sources": self.retriever.build_sources(documents)}
