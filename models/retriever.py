"""
models/retriever.py
Retrieval and citation metadata formatting for HeritageGPT.
"""

import logging
from models.database import VectorDatabase
from config import Config

logger = logging.getLogger(__name__)


class Retriever:
    def __init__(self, db=None):
        self.db = db if db is not None else VectorDatabase()

    def retrieve(self, query: str, top_k: int = Config.TOP_K) -> list[dict]:
        if not query or not query.strip():
            return []

        results = self.db.search(query=query.strip(), top_k=top_k)
        ids = (results.get("ids") or [[]])[0] or []
        documents = (results.get("documents") or [[]])[0] or []
        metadatas = (results.get("metadatas") or [[]])[0] or []
        distances = (results.get("distances") or [[]])[0] or []

        if len({len(ids), len(documents), len(metadatas), len(distances)}) != 1:
            raise ValueError("Vector database returned inconsistent result lengths.")

        retrieved = []
        for chunk_id, text, metadata, distance in zip(ids, documents, metadatas, distances):
            metadata = metadata or {}
            retrieved.append({
                "id": chunk_id,
                "text": text or "",
                "metadata": metadata,
                # Chroma returns a distance (lower is closer), not a similarity score.
                "distance": float(distance) if distance is not None else None,
            })

        logger.info("Retrieved %d chunks for query", len(retrieved))
        return retrieved

    @staticmethod
    def build_context_from_documents(documents: list[dict]) -> str:
        blocks = []
        for index, item in enumerate(documents, start=1):
            meta = item.get("metadata") or {}
            blocks.append(
                f"""Source {index}
Title: {meta.get('title') or 'Unknown'}
Category: {meta.get('category') or 'Unknown'}
District: {meta.get('district') or 'Unknown'}
Source file: {meta.get('source_file') or meta.get('source') or 'Unknown'}
Source URL: {meta.get('source_url') or meta.get('url') or 'Not provided'}
Chunk ID: {item.get('id') or meta.get('chunk_id') or 'Unknown'}
Page: {meta.get('page_number', 'Not applicable')}
Content:
{item.get('text', '')}
"""
            )
        return "\n\n---\n\n".join(blocks).strip()

    def build_context(self, query: str, top_k: int = Config.TOP_K) -> str:
        return self.build_context_from_documents(self.retrieve(query, top_k))

    @staticmethod
    def build_sources(documents: list[dict]) -> list[dict]:
        """Keep each chunk numbered exactly as in the generated prompt."""
        sources = []
        for index, item in enumerate(documents, start=1):
            meta = item.get("metadata") or {}
            source_file = meta.get("source_file") or meta.get("source") or "Unknown source"
            source_url = meta.get("source_url") or meta.get("url") or ""
            title = meta.get("title") or source_file
            sources.append({
                "source_number": index,
                "title": title,
                "source_file": source_file,
                "source_url": source_url,
                "district": meta.get("district") or "",
                "category": meta.get("category") or "",
                "chunk_id": item.get("id") or meta.get("chunk_id") or "",
                "distance": item.get("distance"),
                "page_number": meta.get("page_number"),
                "excerpt": item.get("text", ""),
            })
        return sources

    def print_results(self, query: str, top_k: int = Config.TOP_K):
        for index, item in enumerate(self.retrieve(query, top_k), start=1):
            meta = item["metadata"]
            print("=" * 60)
            print(f"Result {index}")
            print("Title:", meta.get("title", "Unknown"))
            print("Source:", meta.get("source_file", meta.get("source", "Unknown")))
            print("Distance:", item["distance"])
            print(item["text"])
