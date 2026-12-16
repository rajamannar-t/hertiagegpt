"""
models/retriever.py
Retrieval and citation metadata formatting for HeritageGPT.
"""

import logging
from models.database import VectorDatabase
from config import Config
from models.search_filters import filtered_corpus, where_for

logger = logging.getLogger(__name__)


class Retriever:
    def __init__(self, db=None):
        self.db = db if db is not None else VectorDatabase()

    def retrieve(self, query: str, top_k: int = Config.TOP_K, filters=None) -> list[dict]:
        if not query or not query.strip():
            return []

        if top_k < 1:
            raise ValueError("top_k must be positive.")
        options = {}
        if filters and filters.active:
            corpus = filtered_corpus(self.db, filters)
            if not corpus:
                return []
            options["where"] = where_for(corpus, filters)
        results = self.db.search(query=query.strip(), top_k=top_k, **options)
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
            provenance = "\n".join(
                f"{label}: {meta[field]}" for field, label in (
                    ("record_type", "Record type"), ("history_period", "Historical period"),
                    ("source_publisher", "Publisher"),
                    ("source_locator", "Source locator"), ("source_date", "Source date"),
                    ("last_verified", "Source reviewed"), ("district_as_reported", "Historical district as reported by source"),
                    ("locality", "Locality"),
                ) if meta.get(field)
            )
            blocks.append(
                f"""Source {index}
Title: {meta.get('title') or 'Unknown'}
Category: {meta.get('category') or 'Unknown'}
District: {meta.get('district') or 'Unknown'}
Source file: {meta.get('source_file') or meta.get('source') or 'Unknown'}
Source URL: {meta.get('source_url') or meta.get('url') or 'Not provided'}
Chunk ID: {item.get('id') or meta.get('chunk_id') or 'Unknown'}
Page: {meta.get('page_number', 'Not applicable')}
{provenance}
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
                "record_id": meta.get("record_id") or "",
                "latitude": meta.get("latitude"),
                "longitude": meta.get("longitude"),
                "excerpt": item.get("text", ""),
                **{field: meta[field] for field in (
                    "record_type", "source_publisher", "source_locator", "source_date",
                    "last_verified", "reuse_note", "district_as_reported", "locality",
                    "district_verified_source_url", "history_period",
                ) if meta.get(field)},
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
