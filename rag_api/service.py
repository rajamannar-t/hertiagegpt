"""Lazy, process-local adapter; only existing RAGEngine performs generation."""
import json
import logging
from pathlib import Path
from threading import BoundedSemaphore, RLock

from rag_api.schemas import ChatRequest, Readiness

logger = logging.getLogger(__name__)


class ServiceUnavailable(RuntimeError):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


class RagService:
    def __init__(self, *, engine=None, db=None, dataset_directory=None):
        self._engine = engine
        self._db = db
        self._dataset_directory = dataset_directory
        self._expected = None
        self._lock = RLock()
        # One in-flight generation per process, including initial model loading.
        self._slot = BoundedSemaphore(1)

    def _database(self):
        with self._lock:
            if self._db is None:
                from models.database import VectorDatabase
                self._db = VectorDatabase()
            return self._db

    def _expected_records(self):
        with self._lock:
            if self._expected is None:
                from config import Config
                from preprocessing.validate_corpus import CORPUS_FILES, audit
                root = Path(self._dataset_directory or Config.DATASET_FOLDER)
                report = audit(root)
                if report["errors"]:
                    raise ServiceUnavailable("CORPUS_INVALID")
                self._expected = {
                    (name, str(record["id"]))
                    for name in CORPUS_FILES
                    for record in json.loads((root / name).read_text(encoding="utf-8"))
                }
            return self._expected

    def readiness(self):
        # Verify indexed identities, not just a nonempty database. This detects
        # a local Phase 3.5 index after switching to Phase 3.6+.
        try:
            from config import Config
            if self._engine is None and not Config.GROQ_API_KEY:
                return Readiness(status="NOT_READY", indexed_chunks=0,
                                 missing_curated_records=0, reason="GROQ_NOT_CONFIGURED")
            expected = self._expected_records()
            snapshot = self._database().collection.get(include=["metadatas"])
            ids = snapshot.get("ids") or []
            found = {(meta.get("source_file"), str(meta.get("record_id")))
                     for meta in (snapshot.get("metadatas") or []) if meta}
            missing = len(expected - found)
            ready = bool(ids) and not missing
            return Readiness(status="UP" if ready else "NOT_READY",
                             indexed_chunks=len(ids), missing_curated_records=missing,
                             reason=None if ready else "INDEX_INCOMPLETE")
        except ServiceUnavailable as exc:
            return Readiness(status="NOT_READY", indexed_chunks=0,
                             missing_curated_records=0, reason=exc.code)
        except Exception as exc:
            logger.warning("Readiness failed: %s", type(exc).__name__)
            return Readiness(status="NOT_READY", indexed_chunks=0,
                             missing_curated_records=0, reason="INDEX_UNAVAILABLE")

    def _get_engine(self):
        with self._lock:
            if self._engine is None:
                from models.hybrid_retriever import make_retriever
                from models.rag_engine import RAGEngine
                self._engine = RAGEngine(retriever=make_retriever(db=self._database()))
            return self._engine

    def chat(self, request: ChatRequest):
        if not self._slot.acquire(blocking=False):
            raise ServiceUnavailable("RAG_BUSY")
        try:
            health = self.readiness()
            if health.status != "UP":
                raise ServiceUnavailable(health.reason or "RAG_NOT_READY")
            from models.search_filters import SearchFilters
            return self._get_engine().answer_question(
                request.question, top_k=request.top_k,
                filters=SearchFilters(**request.filters.model_dump()),
                history=[turn.model_dump() for turn in request.history],
                language=request.language, itinerary=request.itinerary,
            )
        finally:
            self._slot.release()
