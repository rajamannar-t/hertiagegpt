"""Optional lazy cross-encoder. Scores are rankings, not probabilities."""
import math
from config import Config


class CrossEncoderReranker:
    def __init__(self, model_name=Config.RERANK_MODEL, model=None):
        self.model_name = model_name
        self.model = model

    def rerank(self, query, documents):
        if not documents:
            return []
        if self.model is None:
            from sentence_transformers import CrossEncoder
            self.model = CrossEncoder(self.model_name, device="cpu")
        pairs = [(query, f"{doc['metadata'].get('title', '')}\n{doc['text']}")
                 for doc in documents]
        scores = self.model.predict(pairs, show_progress_bar=False)
        if len(scores) != len(documents):
            raise ValueError("Reranker returned unexpected number of scores.")
        ranked = [{**doc, "rerank_score": float(score)} for doc, score in zip(documents, scores)]
        if any(not math.isfinite(doc["rerank_score"]) for doc in ranked):
            raise ValueError("Reranker returned a non-finite score.")
        return sorted(ranked, key=lambda doc: -doc["rerank_score"])
