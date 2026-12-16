# Current architecture

Raw JSON, TXT, CSV, PDF and DOCX files in datasets/ are parsed by the canonical
ingestion pipeline, chunked and upserted via VectorDatabase into ChromaDB.
SentenceTransformers produces normalized embeddings for indexing and search.
The retriever returns cosine distances (lower is closer); RAGEngine numbers
the exact retrieved chunks, builds context and calls the Groq-compatible LLM.
Streamlit and the CLI display the answer and source references. Authentication,
MongoDB, REST APIs and trip planning are future proposals, not implemented.
