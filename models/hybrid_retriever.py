"""Dense + BM25 + RRF with optional cross-encoder and relevance gating."""
import logging

from config import Config
from models.lexical import BM25Index, reciprocal_rank_fusion
from models.query_rewrite import rewrite_query
from models.reranker import CrossEncoderReranker
from models.retriever import Retriever
from models.search_filters import filtered_corpus, filter_options

logger = logging.getLogger(__name__)


class HybridRetriever(Retriever):
    def __init__(self, db=None, reranker=None, candidate_k=Config.CANDIDATE_K,
                 max_distance=None, rewrite=True):
        super().__init__(db)
        if candidate_k < 1:
            raise ValueError("candidate_k must be positive.")
        if max_distance is not None and not 0 <= max_distance <= 2:
            raise ValueError("max_distance must be between 0 and 2.")
        self.candidate_k = candidate_k
        self.reranker = reranker
        self.max_distance = max_distance
        self.rewrite = rewrite

    def retrieve(self, query, top_k=Config.TOP_K, filters=None):
        if not query or not query.strip():
            return []
        if top_k < 1:
            raise ValueError("top_k must be positive.")
        query = rewrite_query(query) if self.rewrite else query.strip()
        corpus = filtered_corpus(self.db, filters)
        if not corpus:
            return []
        pool = max(top_k, self.candidate_k)
        dense = super().retrieve(query, pool, filters=filters)
        # Only a calibrated query-level gate; BM25-only hits need not have
        # individual cosine distances. Never conflate scores.
        distances = [doc["distance"] for doc in dense if doc["distance"] is not None]
        if self.max_distance is not None and (
            not distances or min(distances) > self.max_distance
        ):
            logger.info("Rejected query at optional calibrated cosine gate")
            return []
        lexical = BM25Index(corpus).search(query, pool)
        fused = reciprocal_rank_fusion(
            [[doc["id"] for doc in dense], [key for key, _ in lexical]],
            constant=Config.RRF_CONSTANT,
        )
        by_id = {doc["id"]: doc for doc in corpus}
        dense_by_id = {doc["id"]: doc for doc in dense}
        bm25_scores = dict(lexical)
        ranked = []
        for key, score in fused:
            if key not in by_id:
                continue  # index was changed since the corpus snapshot
            doc = dense_by_id.get(key, {**by_id[key], "distance": None})
            ranked.append({**doc, "bm25_score": bm25_scores.get(key), "rrf_score": score})
        if self.reranker is not None:
            ranked = self.reranker.rerank(query, ranked[:pool])
        return ranked[:top_k]


def make_retriever(mode=None, db=None, max_distance=None):
    mode = (mode if mode is not None else Config.RETRIEVAL_MODE).lower()
    if mode not in {"dense", "hybrid", "reranked"}:
        raise ValueError("RAG_RETRIEVAL_MODE must be dense, hybrid or reranked.")
    if mode == "dense":
        return Retriever(db)
    if max_distance is None and Config.MAX_DISTANCE:
        max_distance = float(Config.MAX_DISTANCE)
    return HybridRetriever(db, reranker=CrossEncoderReranker() if mode == "reranked" else None,
                           max_distance=max_distance)
