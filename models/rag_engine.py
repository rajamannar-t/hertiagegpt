"""Retrieve once, preserve numbered source chunks, and validate citations."""
from config import Config
from models.hybrid_retriever import make_retriever
from models.prompts import PromptBuilder
from models.llm import LLM, GenerationError
from models.citations import citation_error


class RAGEngine:
    def __init__(self, retriever=None, llm=None):
        self.retriever = retriever if retriever is not None else make_retriever()
        self.llm = llm if llm is not None else LLM()

    def answer_question(self, question, top_k=Config.TOP_K, filters=None):
        question = (question or "").strip()
        result = {"question": question, "answer": "", "sources": [],
                  "retrieved_chunks": [], "status": "empty", "retrieved_count": 0,
                  "generation_attempts": 0}
        if not question:
            return {**result, "answer": "Please enter a question."}

        documents = self.retriever.retrieve(question, top_k=top_k, **({"filters": filters} if filters else {}))
        result.update(retrieved_chunks=documents, retrieved_count=len(documents))
        if not documents:
            return {**result, "status": "no_context",
                    "answer": "No matching source material was found. Check your filters or ask a more specific question; ensure the knowledge base is indexed."}

        context = self.retriever.build_context_from_documents(documents)
        sources = self.retriever.build_sources(documents)
        valid_numbers = {source["source_number"] for source in sources}

        # Bound the extra latency/API usage: at most one citation-repair request.
        # Do not expose an unsupported answer, fabricate citations, or fetch again.
        for attempt in (1, 2):
            result["generation_attempts"] = attempt
            prompt = PromptBuilder.build_prompt(context, question, retry=(attempt == 2))
            try:
                answer = self.llm.generate(prompt).strip()
                if not answer:
                    raise GenerationError("Empty answer")
            except GenerationError:
                return {**result, "status": "llm_error",
                        "answer": "The language-model service could not generate an answer. Please try again."}
            if answer == PromptBuilder.INSUFFICIENT_EVIDENCE:
                return {**result, "status": "insufficient_evidence",
                        "answer": "The retrieved knowledge-base sources do not provide enough information to answer this question."}
            error = citation_error(answer, valid_numbers)
            if error is None:
                return {**result, "answer": answer, "status": "success", "sources": sources}

        return {**result, "status": "citation_error",
                "citation_error": error,
                "answer": "I could not generate an answer with valid source references. Please try asking a more specific question."}
