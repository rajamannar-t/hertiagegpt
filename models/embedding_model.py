"""One consistent SentenceTransformer model for ingestion and retrieval."""
import logging
from config import Config

class EmbeddingModel:
    _model = None
    _loaded_name = None

    @classmethod
    def load_model(cls, model_name=None):
        model_name = model_name or getattr(Config, "EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2")
        if cls._model is None:
            logging.info("Loading embedding model: %s", model_name)
            from sentence_transformers import SentenceTransformer
            cls._model = SentenceTransformer(model_name)
            cls._loaded_name = model_name
        elif cls._loaded_name != model_name:
            raise RuntimeError(
                f"Embedding model already loaded as {cls._loaded_name!r}, but {model_name!r} was requested. "
                "Use the same embedding model for indexing and querying; changing it requires re-embedding."
            )
        return cls._model

    @classmethod
    def get_embedding(cls, text):
        if not isinstance(text,str) or not text.strip():
            raise ValueError("Cannot embed empty text.")
        return cls.load_model().encode(text,convert_to_numpy=True,normalize_embeddings=True)

    @classmethod
    def get_embeddings(cls,texts):
        if not texts or any(not isinstance(t,str) or not t.strip() for t in texts):
            raise ValueError("Embedding input must be a non-empty list of non-empty strings.")
        return cls.load_model().encode(texts,convert_to_numpy=True,normalize_embeddings=True)
