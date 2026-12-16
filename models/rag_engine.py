"""Resolve conversational intent, retrieve fresh sources, validate citations."""
from config import Config
from models.hybrid_retriever import make_retriever
from models.prompts import PromptBuilder
from models.llm import LLM, GenerationError
from models.citations import citation_error
from models.conversation import (
    MAX_QUESTION_CHARS, bounded_history, contains_telugu, needs_resolution,
    resolve_query, response_language,
)
from models.travel import diverse_documents, map_markers, wants_itinerary


# Application-generated messages are localized independently of the model.
_MESSAGES = {
    "empty": ("Please enter a question.", "దయచేసి ఒక ప్రశ్న అడగండి."),
    "too_long": ("Please shorten your question to 2,000 characters.",
                 "దయచేసి మీ ప్రశ్నను 2,000 అక్షరాలకు పరిమితం చేయండి."),
    "query_resolution_error": (
        "I could not resolve your question. Please restate it with the place name and topic, or try again.",
        "మీ ప్రశ్నను అర్థం చేసుకోలేకపోయాను. ప్రదేశం పేరు, అంశంతో మళ్లీ అడగండి."),
    "no_context": (
        "No matching source material was found. Check your filters or ask a more specific question; ensure the knowledge base is indexed.",
        "సరిపోలే సమాచారం దొరకలేదు. ఫిల్టర్లను తనిఖీ చేయండి లేదా మరింత నిర్దిష్టంగా అడగండి."),
    "llm_error": (
        "The language-model service could not generate an answer. Please try again.",
        "భాషా నమూనా సమాధానం ఇవ్వలేకపోయింది. దయచేసి మళ్లీ ప్రయత్నించండి."),
    "insufficient_evidence": (
        "The retrieved knowledge-base sources do not provide enough information to answer this question.",
        "సేకరించిన ఆధారాలలో ఈ ప్రశ్నకు సరిపడా సమాచారం లేదు."),
    "citation_error": (
        "I could not generate an answer with valid source references. Please try asking a more specific question.",
        "సరైన ఆధార సూచనలతో సమాధానం ఇవ్వలేకపోయాను. దయచేసి మరింత నిర్దిష్టంగా అడగండి."),
    "language_error": (
        "I could not generate the answer in the selected language. Please try again.",
        "ఎంచుకున్న భాషలో సమాధానం ఇవ్వలేకపోయాను. దయచేసి మళ్లీ ప్రయత్నించండి."),
}


class RAGEngine:
    def __init__(self, retriever=None, llm=None):
        self.retriever = retriever if retriever is not None else make_retriever()
        self.llm = llm if llm is not None else LLM()

    def answer_question(self, question, top_k=Config.TOP_K, filters=None, *,
                        history=None, language="auto", itinerary=False):
        """History is supplied per request; the cached engine stores no session data."""
        question = (question or "").strip()
        selected_language = response_language(question, language)
        result = {"question": question, "answer": "", "sources": [],
                  "retrieved_chunks": [], "status": "empty", "retrieved_count": 0,
                  "generation_attempts": 0, "query_resolution_attempts": 0,
                  "retrieval_query": "", "answer_language": selected_language,
                  "itinerary": False, "map_markers": []}

        def failure(status):
            return {**result, "status": status,
                    "answer": _MESSAGES[status][selected_language == "telugu"]}

        if not question:
            return failure("empty")
        if len(question) > MAX_QUESTION_CHARS:
            return failure("too_long")
        if top_k < 1:
            raise ValueError("top_k must be positive.")

        history = bounded_history(history)
        query = question
        if needs_resolution(question, history, language):
            for attempt in (1, 2):
                result["query_resolution_attempts"] = attempt
                try:
                    query = resolve_query(self.llm, question, history, retry=(attempt == 2))
                    break
                except GenerationError as exc:
                    if exc.retryable and attempt == 1:
                        continue
                    # Do not quietly retrieve with an unresolved Telugu/pronoun query.
                    result["query_resolution_error"] = exc.code
                    return failure("query_resolution_error")

        itinerary = bool(itinerary or wants_itinerary(query))
        result.update(retrieval_query=query, itinerary=itinerary)
        # Ordinary queries retain Phase 2 behavior. Trip queries retrieve a larger
        # pool once, then favor distinct records before assigning source numbers.
        pool = max(top_k, Config.CANDIDATE_K) if itinerary else top_k
        documents = self.retriever.retrieve(
            query, top_k=pool, **({"filters": filters} if filters else {}))
        if itinerary:
            documents = diverse_documents(documents, max(top_k, 8))
        result.update(retrieved_chunks=documents, retrieved_count=len(documents))
        if not documents:
            return failure("no_context")

        context = self.retriever.build_context_from_documents(documents)
        sources = self.retriever.build_sources(documents)
        valid_numbers = {source["source_number"] for source in sources}

        # At most two answer requests, with identical fresh sources.
        for attempt in (1, 2):
            result["generation_attempts"] = attempt
            prompt = PromptBuilder.build_prompt(
                context, question, retry=(attempt == 2), retrieval_query=query,
                language=selected_language, itinerary=itinerary)
            try:
                answer = self.llm.generate(
                    prompt, retry=(attempt == 2), language=selected_language).strip()
                if not answer:
                    raise GenerationError("Empty answer", code="empty_completion", retryable=True)
            except GenerationError as exc:
                if exc.retryable and attempt == 1:
                    continue
                result["generation_error"] = exc.code
                return failure("llm_error")
            if answer == PromptBuilder.INSUFFICIENT_EVIDENCE:
                return failure("insufficient_evidence")
            error = citation_error(answer, valid_numbers)
            if error:
                status = "citation_error"
            elif selected_language == "telugu" and not contains_telugu(answer):
                status = "language_error"
            else:
                return {**result, "answer": answer, "status": "success",
                        "sources": sources, "map_markers": map_markers(answer, sources)}

        failed = failure(status)
        if status == "citation_error":
            failed["citation_error"] = error
        return failed
