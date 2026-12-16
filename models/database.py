"""Single vector storage layer used by both ingestion and retrieval."""
import logging
from config import Config
from models.embedding_model import EmbeddingModel

logger = logging.getLogger(__name__)


class VectorDatabase:
    def __init__(self, client=None):
        if client is None:
            from chromadb import PersistentClient
            client = PersistentClient(path=Config.CHROMA_DB_PATH)
        self.client = client
        self.collection = client.get_or_create_collection(
            name=Config.COLLECTION_NAME,
            configuration={"hnsw": {"space": Config.DISTANCE_METRIC}},
            metadata={"embedding_model": Config.EMBEDDING_MODEL,
                      "description": "HeritageGPT Knowledge Base"},
            embedding_function=None,
        )
        metadata = self.collection.metadata or {}
        if metadata.get("embedding_model") != Config.EMBEDDING_MODEL:
            raise RuntimeError("Embedding model mismatch. Create a new collection and re-ingest.")
        if self.collection.configuration.get("hnsw", {}).get("space") != Config.DISTANCE_METRIC:
            raise RuntimeError("Distance metric mismatch. Create a new collection and re-ingest.")
        logger.info("Connected to collection %s", Config.COLLECTION_NAME)

    def add_document(self, doc_id, text, metadata):
        self.upsert_documents([doc_id], [text], [metadata])

    def add_documents(self, ids, texts, metadatas):
        self.upsert_documents(ids, texts, metadatas)

    def upsert_documents(self, ids, texts, metadatas, batch_size=64):
        if not (len(ids) == len(texts) == len(metadatas)):
            raise ValueError("ids, texts and metadata must have equal lengths.")
        if batch_size < 1:
            raise ValueError("batch_size must be positive.")
        ids = [str(value) for value in ids]
        if len(set(ids)) != len(ids):
            raise ValueError("Duplicate chunk IDs; check the source record IDs.")
        for start in range(0, len(ids), batch_size):
            stop = start + batch_size
            batch = texts[start:stop]
            vectors = EmbeddingModel.get_embeddings(batch)
            self.collection.upsert(ids=ids[start:stop], documents=batch,
                                   embeddings=vectors.tolist(), metadatas=metadatas[start:stop])

    def delete_chunks_for_source_except(self, source_file, keep_ids):
        existing = self.collection.get(where={"source_file": source_file}, include=[])
        stale = [item_id for item_id in existing["ids"] if item_id not in keep_ids]
        if stale:
            self.collection.delete(ids=stale)
        return len(stale)

    def search(self, query, top_k=Config.TOP_K, where=None):
        if top_k < 1:
            raise ValueError("top_k must be positive.")
        count = len(self.collection.get(where=where, include=[])["ids"]) if where else self.count()
        if count == 0:
            return {"ids": [[]], "documents": [[]], "metadatas": [[]], "distances": [[]]}
        vector = EmbeddingModel.get_embedding(query)
        options = {"where": where} if where else {}
        return self.collection.query(query_embeddings=[vector.tolist()],
                                     n_results=min(top_k, count),
                                     include=["documents", "metadatas", "distances"], **options)

    def fetch_corpus(self):
        """Small local index snapshot: no embedding arrays or model calls."""
        result = self.collection.get(include=["documents", "metadatas"])
        ids, texts, metadata = result["ids"], result["documents"], result["metadatas"]
        if len(ids) != len(texts) or len(ids) != len(metadata):
            raise ValueError("Inconsistent Chroma corpus result.")
        return [{"id": key, "text": text or "", "metadata": meta or {}}
                for key, text, meta in zip(ids, texts, metadata)]

    def count(self):
        return self.collection.count()

    def peek(self, limit=5):
        return self.collection.peek(limit=limit)
