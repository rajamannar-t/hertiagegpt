"""Deterministic test-only HTTP fixture; never use as a production service."""
from rag_api.main import create_app
from rag_api.schemas import Readiness
from rag_api.service import ServiceUnavailable


class FixtureService:
    def readiness(self):
        return Readiness(status="UP", indexed_chunks=188, missing_curated_records=0)

    def chat(self, request):
        if request.question == "fixture-busy":
            raise ServiceUnavailable("RAG_BUSY")
        insufficient = request.question == "fixture-insufficient"
        telugu = request.language == "telugu"
        return {
            "question": request.question,
            "answer": ("Not enough evidence." if insufficient else
                       "ఇది పరీక్ష సమాధానం. [SOURCE 1]" if telugu else
                       "Fixture answer. [SOURCE 1]"),
            "status": "insufficient_evidence" if insufficient else "success",
            "retrieval_query": request.question,
            "answer_language": "telugu" if telugu else "english",
            "retrieved_count": 1,
            "generation_attempts": 1,
            "query_resolution_attempts": 0,
            "itinerary": request.itinerary,
            "sources": [] if insufficient else [{
                "source_number": 1, "title": "Fixture record",
                "source_file": "fixture.json", "source_url": "https://example.org/",
                "record_id": "test-only", "chunk_id": "test-only_0",
                "excerpt": "Fixture evidence.", "source_publisher": "Fixture publisher",
                "latitude": "", "longitude": "", "distance": 0.1,
            }],
            "map_markers": [], "retrieved_chunks": ["must not leak"],
        }


app = create_app(FixtureService())
