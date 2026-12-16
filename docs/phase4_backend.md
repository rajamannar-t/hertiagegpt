# Phase 4.1–4.2: local hybrid-language architecture

## Responsibilities

- Spring Boot (Java 21): typed REST endpoints, bounded input, request IDs,
  upstream timeout/error handling and the OpenAPI/Swagger UI.
- Internal FastAPI: schema validation, corpus/index readiness, lazy initialization,
  and a single in-flight RAG generation per Python process.
- Existing Python RAGEngine: query resolution, multilingual answers, optional
  metadata filters, retrieval/reranking, citation checks and map markers.
- Existing ChromaDB remains the knowledge index. The existing Groq key is only
  needed by Python. Streamlit still calls the RAG engine directly.

## Public-facing (local) HTTP contract

| Method | Path | Result |
|---|---|---|
| GET | /api/health | 200, Java process running |
| GET | /api/ready | 200 UP or 503 NOT_READY / transport error |
| POST | /api/chat | 200 typed RAG response; 400 invalid input; 502 invalid upstream response; 503 unavailable/busy; 504 upstream timeout |
| GET | /v3/api-docs | OpenAPI JSON |
| GET | /swagger-ui/index.html | Interactive API explorer |

FastAPI provides the corresponding /internal/v1/health, /internal/v1/ready
and /internal/v1/chat paths (invalid input is 422). Both services use a
shared camelCase JSON contract and correlate a chat request with X-Request-ID.

Example request:

```json
{
  "question": "Who was Kubja Vishnuvardhana?",
  "language": "english",
  "topK": 5,
  "filters": {"district": "", "category": ""},
  "history": [{"query": "Tell me about the Eastern Chalukyas", "citedTitles": ["Vengi"]}],
  "itinerary": false
}
```

Only question is required. It must be nonblank and at most 2,000 characters.
Language: auto, english, telugu; topK: 1–10 (default 5). History: at most three
turns, query at most 500 characters, at most five cited titles per turn (100
characters each). District/category are optional and max 100 characters.
Itinerary mode can select more than topK as in the original engine. Java
normalizes optional null values to defaults; direct internal callers should
omit absent fields. Java counts UTF-16 units; Python counts Unicode code points.

Chat responses include requestId, question, answer, status, retrievalQuery,
answerLanguage, retrievedCount, generationAttempts, queryResolutionAttempts,
itinerary, sources and mapMarkers. Sources preserve prompt sourceNumber,
recordId, chunkId, excerpt, publisher, locator and other existing provenance.
No raw retrievedChunks, provider payload or internal diagnostics are exposed.
Non-success engine outcomes (including insufficient_evidence, no_context,
query_resolution_error, llm_error, citation_error, language_error) are normal
200 results with an explanatory answer and empty sources/markers. Transport
errors use an error object with code, message and requestId.

## Configuration and operation

Spring defaults to loopback (127.0.0.1), port 8080; internal Python defaults to
port 8001 in the documented launch command. Java environment variables:

- HERITAGE_API_PORT (8080)
- HERITAGE_RAG_URL (http://127.0.0.1:8001)
- HERITAGE_RAG_CONNECT_TIMEOUT (3s)
- HERITAGE_RAG_READ_TIMEOUT (180s)

Java deliberately uses HTTP/1.1 for the internal FastAPI connection to avoid
unsupported cleartext HTTP/2 (h2c) upgrade requests on Uvicorn. A 502 gateway
response is deliberately generic; the Java console records the request ID and
upstream HTTP status or exception class (never prompts, keys, or upstream bodies).
Check the matching FastAPI console entry by request ID if the issue persists.

No automatic Java application retry is performed for chat. The existing
Python SDK and RAG retry behavior is unchanged. The Java timeout is a transport
deadline, not guaranteed cancellation of Groq work; another chat may receive
503 while previous generation finishes. Long queries may exceed this deadline.

Readiness checks for a nonempty Chroma collection, validated curated dataset
files, and every curated (source_file, record_id) identity. It reports
INDEX_INCOMPLETE, CORPUS_INVALID, INDEX_UNAVAILABLE or GROQ_NOT_CONFIGURED
when applicable. Zero indexed/missing counts on early failures mean no index
check was completed, not proof of readiness. This check detects missing records,
not stale text for an existing ID, embedding incompatibility or key validity.
Stop both services before ingestion, then restart them to reload corpus state.

## Verification

- Python API unit tests use a deterministic fixture and a fake metadata snapshot.
- Existing real Python integration suite also exercises FastAPI -> actual
  RAGEngine/Chroma/embeddings with a substituted Groq HTTP response.
- Maven tests use a local HTTP stub to verify gateway validation and failures.
- GitHub Actions starts an actual Spring Boot jar and FastAPI network server
  with the test-only fixture and checks Unicode, sources, 400/503, readiness and
  OpenAPI. This proves the wire contract, not factual accuracy or Groq access.
- Run live Groq and manually inspect answers/citation support using real
  credentials, from both Python and the Java endpoint before merging.

## Deferred

React, database-backed user sessions, login/JWT, feedback, rate limiting at
the edge, production metrics, streaming, container deployment and public
hosting are later phases. Do not expose the current local-only services.
