"""
models/database.py
ChromaDB operations for HeritageGPT. Uses the collection configured in config.py.
"""

import logging
from typing import Any

from chromadb import PersistentClient

from config import Config
from models.embedding_model import EmbeddingModel

logger = logging.getLogger(__name__)


class VectorDatabase:
    def __init__(self):
        self.client = PersistentClient(path=Config.CHROMA_DB_PATH)
        self.collection = self.client.get_or_create_collection(
            name=Config.COLLECTION_NAME,
            metadata={"description": "HeritageGPT Knowledge Base"},
        )
        logger.info(
            "Connected to ChromaDB collection=%s path=%s",
            Config.COLLECTION_NAME,
            Config.CHROMA_DB_PATH,
        )

    def add_document(self, doc_id: str, text: str, metadata: dict[str, Any]):
        """Backward-compatible single-document method; safe to rerun."""
        vector = EmbeddingModel.get_embedding(text)
        self.collection.upsert(
            ids=[str(doc_id)],
            documents=[text],
            embeddings=[vector.tolist()],
            metadatas=[metadata],
        )

    def add_documents(self, ids, texts, metadatas):
        """Backward-compatible batch method; upserts instead of duplicate-prone add()."""
        self.upsert_documents(ids, texts, metadatas)

    def upsert_documents(self, ids, texts, metadatas, batch_size: int = 64):
        if not (len(ids) == len(texts) == len(metadatas)):
            raise ValueError("ids, texts, and metadatas must have equal lengths.")
        if batch_size < 1:
            raise ValueError("batch_size must be >= 1.")

        for start in range(0, len(ids), batch_size):
            batch_ids = [str(x) for x in ids[start:start + batch_size]]
            batch_texts = texts[start:start + batch_size]
            batch_metadata = metadatas[start:start + batch_size]
            if not batch_ids:
                continue
            embeddings = EmbeddingModel.get_embeddings(batch_texts)
            self.collection.upsert(
                ids=batch_ids,
                documents=batch_texts,
                embeddings=embeddings.tolist(),
                metadatas=batch_metadata,
            )

    def delete_chunks_for_source_except(self, source_file: str, keep_ids: set[str]) -> int:
        """
        Delete stale chunks for one source only. Call only after every new chunk
        for that source was successfully upserted.
        """
        existing = self.collection.get(
            where={"source_file": source_file},
            include=["metadatas"],
        )
        stale = [item_id for item_id in existing.get("ids", []) if item_id not in keep_ids]
        if stale:
            self.collection.delete(ids=stale)
        return len(stale)

    def search(self, query: str, top_k: int = 5):
        count = self.collection.count()
        if count == 0:
            return {"ids": [[]], "documents": [[]], "metadatas": [[]], "distances": [[]]}

        query_vector = EmbeddingModel.get_embedding(query)
        return self.collection.query(
            query_embeddings=[query_vector.tolist()],
            n_results=min(max(1, int(top_k)), count),
            include=["documents", "metadatas", "distances"],
        )

    def count(self) -> int:
        return self.collection.count()

    def peek(self, limit: int = 5):
        return self.collection.peek(limit=limit)

    def delete_all(self):
        """Destructive maintenance method. Do not call during normal ingestion."""
        self.client.delete_collection(Config.COLLECTION_NAME)
        self.collection = self.client.get_or_create_collection(
            name=Config.COLLECTION_NAME,
            metadata={"description": "HeritageGPT Knowledge Base"},
        )
