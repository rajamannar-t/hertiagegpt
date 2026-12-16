# Current architecture

Raw JSON, TXT, CSV, PDF and DOCX files in datasets/ are parsed by the canonical
ingestion pipeline, chunked and upserted via VectorDatabase into ChromaDB.
SentenceTransformers produces normalized embeddings for indexing and search.

Phase 1 baseline: query → dense cosine retrieval → numbered context → Groq →
validated citations, with a single repair attempt when source numbers are
missing or out of range.

Phase 2 selectable modes:

```text
question + optional explicit district/category filters
    → conservative query expansion
    → Chroma dense candidate list + BM25 lexical candidate list
    → Reciprocal Rank Fusion
    → optional cross-encoder reranking
    → Top K chunks → numbered context → Groq → citation validation
```

Dense-only remains the default control pending benchmark review. The optional
query-level distance gate is disabled by default; calibration is evaluated on
development and held-out queries separately. Cosine distance, BM25, fused rank
score and cross-encoder score are different signals and are never treated as
confidence percentages.

Streamlit and CLI show answer and source references. Retrieval comparison uses
labelled records; a separate opt-in answer worksheet supports human review of
factual support. Authentication, MongoDB, REST APIs and trip planning are future
proposals, not implemented.
