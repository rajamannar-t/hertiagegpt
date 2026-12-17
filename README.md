# HeritageGPT

A source-grounded retrieval-augmented generation (RAG) assistant for Andhra
Pradesh heritage and tourism, built by Raja Mannar (B.Tech, Artificial Intelligence).

The chat uses SentenceTransformers embeddings, ChromaDB, and a Groq-hosted
language model. Answers include numbered references to the exact retrieved chunks.
The repository ships 108 original AP tourism records, 188 additional curated evidence records and a text reference file.

## Setup

Python 3.11 is recommended. Run the commands from the repository root.

```bash
git clone https://github.com/rajamannar-t/hertiagegpt.git
cd hertiagegpt
python -m venv .venv
```

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
Copy-Item .env.example .env
```

macOS/Linux:

```bash
source .venv/bin/activate
cp .env.example .env
```

Install dependencies and enter a valid Groq API key in `.env`. The default model
is `openai/gpt-oss-20b`; change `GROQ_MODEL` if needed, using a model supported
by your Groq account.

```bash
python -m pip install -r requirements.txt
python -m preprocessing.ingest_knowledge_base
streamlit run app.py
```

The first ingestion downloads the embedding model. A Groq key is not needed
for indexing or retrieval evaluation; internet access is needed for the initial
model download and for live generation.

### CLI

```bash
python main.py
```

## Data ingestion (single authoritative pipeline)

Add JSON, TXT, CSV, selectable-text PDF or DOCX to `datasets/`. Then run:

```bash
python -m preprocessing.ingest_knowledge_base
```

The pipeline cleans and chunks source text, produces deterministic chunk IDs,
stores record IDs, file names, URL and PDF page metadata, embeds and upserts
into ChromaDB. Re-running replaces matching IDs and removes stale chunks for
a successfully processed source. Failed sources are logged. Missing source files
are retained in the index for safety and logged; removing them requires an
explicit index rebuild. Do not run ingestion concurrently with other writers.

The older `chunk_data` and `generate_embeddings` commands now invoke this
same pipeline. Legacy checked-in chunk and cleaned files are not input to it.
The optional `python -m preprocessing.validate_data` command creates a data
quality report (including existing dataset inconsistencies); the optional
cleaning script outputs copies, not the canonical input.

### Migrating an existing local installation

Phase 1 uses a new collection, `heritage_v2_cosine`, to separate old L2 and
legacy-ID embeddings from the repaired cosine-distance index. Existing vector
collections are not deleted. Run ingestion before opening the app.
If changing the embedding model or distance metric, use a new collection name
and re-index the complete source dataset.

## Evaluation and tests

```bash
python -m unittest discover -s tests -v
python -m test.evaluate --k 5
```

Unit tests cover ingestion, ID stability, retrieval, citations and failure paths
without external AI calls. The evaluation requires an indexed collection and
measures Hit@K, record Recall@K, and MRR@K over 19 labelled questions, with K
counting raw retrieved chunks. Labels identify primary records in the tourism
JSON; they do not exhaustively label all relevant chunks or every possible
supporting record. Evaluation failures contribute zero and cause a nonzero exit.
CSV results are written to `test/`. Retrieval metrics do not measure factual
answer accuracy or citation entailment. Review those manually before making
accuracy claims.

### Phase 1 integration and merge gate

Install all dependencies, then execute the real integration checks (initial model
download requires internet):

```bash
python -m unittest discover -s tests -v
python -m unittest discover -s integration_tests -v
python -m preprocessing.ingest_knowledge_base
python -m integration_tests.live_groq
```

The dependency-backed suite uses a temporary Chroma database, the actual MiniLM
model, the repository datasets, and the real Streamlit and OpenAI SDK packages.
Only the Groq HTTP response is stubbed in that suite. GitHub Actions runs the
suite without needing credentials. The last command is a separate opt-in live
Groq check; it requires a valid local `.env` and an indexed collection. Never
commit your API key. Treat missing dependencies, model downloads, failing
checks, or an unexecuted live check as blockers to merging Phase 1. Review
answer correctness and citation support manually; the smoke test only validates
presence and range of source numbers, not entailment.

## Architecture

```text
datasets/ → ingestion → VectorDatabase → ChromaDB
                                      ↑
Streamlit / CLI → RAGEngine → Retriever → numbered context
                            → PromptBuilder → Groq LLM → answer + sources
```

- `app.py`: primary chat UI, example prompts, chat history and source excerpts.
- `models/`: shared storage, embedding, retrieval and generation logic.
- `preprocessing/`: ingestion and optional dataset inspection tools.
- `test/`: labelled retrieval benchmark.
- `tests/`: automated unit tests.

## Known limitations

- Cosine distance is lower-is-closer, not a confidence percentage. No calibrated
  relevance threshold is enforced; nearest chunks can be unrelated.
- Citation numbers are checked against the retrieved sources. If a response lacks valid
  citations, the engine retries once, then withholds the unsupported answer. A
  model-declared insufficient-evidence response is shown separately.
- Source citations identify evidence candidates, not independently verified facts.
- Each answer retrieves fresh evidence; optional session-local conversational
  context is used only for search-query interpretation, never as evidence.
- Review original source licensing, duplicated attractions, current district names,
  and out-of-date tourism information before public distribution.
- No live prices, timings, travel routes or current government data are guaranteed.
- Dependency ranges are not a fully reproducible lockfile.

Author: **Raja Mannar**

## Phase 2: Advanced RAG

The existing Phase 1 dense-only retriever remains the default and benchmark
control. Set one of these values in your existing local `.env` (keep the API
key and embedding model unchanged):

```dotenv
RAG_RETRIEVAL_MODE=hybrid
# dense | hybrid | reranked
```

- **dense:** original cosine-distance retrieval.
- **hybrid:** conservative place-name query expansion, semantic search and
  BM25 keyword search, combined using reciprocal rank fusion (RRF).
- **reranked:** hybrid candidate pool scored by a CPU cross-encoder
  `cross-encoder/ms-marco-MiniLM-L-6-v2`. First use downloads another model.
  Its scores are ranking signals, not confidence percentages; failures are not
  silently replaced with a different retrieval mode in the evaluation.

The optional district and category controls use the recorded dataset metadata,
not current administrative-boundary claims. Categories can contain several
values per record. Filters apply to both dense and lexical retrieval. The chat
stays the primary interface. The same existing cosine index is used: no
re-embedding is needed to switch retrieval modes. The lexical index is built
from a fresh text snapshot of the small local corpus; at larger scales replace
this with a persistent lexical index.

### Reproducible comparison

```bash
python -m unittest discover -s tests -v
python -m unittest discover -s integration_tests -v
python -m test.compare_retrieval --modes dense hybrid reranked --k 5
```

The expanded small benchmark includes 19 original labelled queries, 12 new
answerable queries (paraphrases and explicit filters), and 8 out-of-domain
queries. Report Hit@K, record Recall@K, MRR@K and median retrieval time for the
same queries; the initial model load affects latency. The labels identify
primary records, not every relevant passage. No Groq key is needed.
A development-only cosine-distance threshold is evaluated on separate holdout
queries. It is intentionally not enabled by default; the tiny development and
holdout sets do not justify production confidence claims. For an experiment,
set `RAG_MAX_DISTANCE` based on the candidate in the JSON report; it applies
only to hybrid/reranked retrieval, not the dense control.

### Answer review (opt-in live calls)

```bash
python -m test.answer_review --mode hybrid --split holdout --limit 3
```

The worksheet contains the answer, status, cited source numbers, source excerpts
and empty human-review fields. Count factual claims, supported claims, answer
correctness and relevance independently. Do not treat citation-number validity
as faithfulness; review the exact evidence against each claim. This command
uses live Groq requests and may consume API quota.


## Phase 3: Conversational, bilingual heritage assistant

Phase 3 keeps the single chat interface, existing vector index, and Phase 2
retrieval modes. No new API key or embedding model is required. For day-to-day
use, choose `RAG_RETRIEVAL_MODE=hybrid` in your existing `.env`.

Open **Chat settings and search filters** in the chat interface:

- **Answer language:** Auto detects Telugu-script input; select English or Telugu
  explicitly to override. Select Telugu for romanized Telugu input. Groq translates
  Telugu and resolves contextual questions into a standalone English search query,
  so the same English-oriented MiniLM index can be used. The original question and
  interpreted query are passed to grounded answer generation. Telugu output must
  contain Telugu script; this is only a minimal language check, not translation
  quality evaluation. Citations retain the English `[SOURCE n]` labels.
- **Remember recent questions:** On by default. Up to three recent successful
  search queries and titles of cited sources are sent to Groq with the current
  question, never previous answer text or source-number labels. A new independent
  question is intended to remain independent. Disable this option for one-turn
  queries; **Start a new conversation** clears session history. History stays in
  the Streamlit session, not the shared cached engine or a persistent database.
  This option does not disable Groq processing of the current question.
- **Itinerary:** Ask for a trip (e.g. "Plan a two-day heritage trip in
  Visakhapatnam") or enable the explicit itinerary setting. The retriever gets
  one larger candidate pool and prefers distinct records when selecting up to
  eight chunks by default. Explicit district/category filters still apply.
  Suggested stops must have citations. The model is instructed not to invent
  routing, opening hours, costs, availability or travel times.
- **Map:** A collapsed map appears when cited source records have valid
  coordinates. Only indexed metadata is used; duplicate named locations are
  combined and missing, non-finite, out-of-range or null-island coordinates are
  skipped. The map lists matching source labels; it is not a navigation service.
  Map tiles require browser connectivity. Coordinates and recorded districts
  have not been independently verified.

### Try it

1. "Tell me about Borra Caves."
2. "How were they formed?" (the interpreted query should mention Borra Caves).
3. "బొర్రా గుహల గురించి చెప్పండి" (Auto or Telugu response mode).
4. Start a new conversation, select a district if desired, and ask for a
   two-day itinerary. Expand the cited-place map and compare pins to sources.

### Verification

```bash
python -m unittest discover -s tests -v
python -m unittest discover -s integration_tests -v
python -m integration_tests.live_groq
python -m integration_tests.live_phase3
```

The dependency-backed tests cover real storage, embedding, retrieval, the OpenAI
SDK with stubbed Groq HTTP responses, and Streamlit session state. The two
explicit live scripts use your local key and indexed dataset and may consume API
quota. Phase 3 requires one additional Groq request for Telugu-script input,
explicit Telugu mode or a question with recent history. Translation/rewrite
errors are shown explicitly instead of silently retrieving an unresolved query.
For an empty or token-limited rewrite/answer, there is at most one application
retry per stage with a larger completion budget. Answer retries for citation or
language checks share the same two-attempt limit. SDK transport retries are
separate. Extra model calls mean possible additional latency and token usage.

#### Telugu completion troubleshooting

A reasoning model may consume its completion budget before generating visible
text. The default query, answer and answer-retry token budgets are 2048, 3072 and
6144 respectively, configurable in your existing local `.env` using
`GROQ_QUERY_COMPLETION_TOKENS`, `GROQ_MAX_COMPLETION_TOKENS` and
`GROQ_RETRY_COMPLETION_TOKENS`. GPT-OSS 20B and 120B use low reasoning effort for
query resolution, Telugu answers and answer retries. Other models do not receive
this model-specific parameter. Higher token budgets allow more output but can
increase API consumption; lower reasoning effort can affect answer quality.

A response with finish reason `length` is withheld, even if it contains a
citation, and an empty answer is retried once. Diagnostics report the stage,
finish reason, completion token count and budget, without exposing prompts,
provider error bodies, API keys or model reasoning. To test only Telugu:

```bash
python -m integration_tests.live_phase3 --telugu-only
```

Phase 3 is not a verified trip optimizer, native multilingual embedding benchmark,
or factual-entailment validator. Review Telugu terminology, follow-up resolution,
individual claims and citation support, itinerary logistics, and dataset map
coordinates manually before merging. The existing retrieval benchmark remains
unchanged and measures retrieval only, not these new user-facing capabilities.


## Phase 3.5 — AP-Heritage Corpus pilot

The first curated expansion adds 44 selected monument records, 20 dated GI
registration records, 18 cultural/literary/festival/food records and six
history records, each with source publisher, URL, locator, date where known,
verification date and original factual summary. Historical districts and
current administrative names are separated; unverified current districts and
coordinates remain blank. Some entities overlap the legacy tourism dataset
with distinct source evidence. See [corpus card and source register](docs/ap_heritage_corpus_v1.md)
for methodology, attribution, rights limitations, and collection scope.

```bash
python -m preprocessing.validate_corpus
python -m preprocessing.ingest_knowledge_base
python -m test.evaluate_corpus --modes dense hybrid reranked --k 5
streamlit run app.py
```

Reuse the current collection and Groq key: the normal idempotent ingestion
updates existing source metadata and adds the curated files without deleting the
old dataset. The new benchmark contains 24 source-labelled English pilot
questions with manually reviewable expected facts. It is deliberately separate
from the original Phase 2 benchmark. Retrieval scores do not establish factual
answer accuracy or independently benchmark generalization. Use the corpus
validator and source-review workflow for future batches; do not scrape or
redistribute restricted publisher material.


## Phase 3.6 — Andhra historical evidence expansion (v1.3.3)

Adds 100 history evidence records (including 18 catalogue-based archaeological
records) from 60 distinct source URLs. The structured corpus now contains 296
records: 108 legacy tourism and 188 curated, plus the existing text file.
They are evidence items, not 296 unique places. Historical summaries distinguish
documented events, source attributions, contested interpretations and historical
geography. The new dataset does not assert present-day district or coordinates.

```bash
python -m preprocessing.validate_corpus
python -m preprocessing.ingest_knowledge_base
python -m test.evaluate_corpus --suite phase36 --modes dense hybrid reranked --k 5
```

The separate 24-question English development pilot does not alter the Phase 3.5
suite; run `--suite phase35` for the original 24 questions. Neither measures
answer accuracy, independent generalization or multilingual generation.
See [history corpus card and source register](docs/ap_heritage_history_v1.md).

## Phase 4.1–4.2 — Java Spring Boot backend (v1.4.0)

**Current checkout:** Phase 4.4 adds required MySQL/JWT configuration and
authentication. Follow [the Phase 4.4 setup](docs/phase4_auth.md) before
starting Java. The historical unauthenticated chat example below requires an
authenticated session and CSRF header in Phase 4.4.

HeritageGPT can now run as a local two-service application. Spring Boot owns
the public-facing REST contract; FastAPI adapts the existing Python RAG engine.
The Streamlit interface, datasets, ingestion, retrieval and evaluation remain
available without Java.

```text
Client / future React UI -> Spring Boot :8080 -> FastAPI :8001
                                              -> RAGEngine -> Chroma + Groq
```

**Requirements:** Python 3.11 recommended, Java 21, Maven 3.9+, a configured
`.env` with your existing Groq API key, and an up-to-date Chroma index.

From the repository root, in the activated Python environment:

```powershell
python -m pip install -r requirements.txt
python -m preprocessing.validate_corpus
python -m preprocessing.ingest_knowledge_base
python -m uvicorn rag_api.main:app --host 127.0.0.1 --port 8001
```

Keep that terminal running. Open a second terminal at the repository root:

```powershell
cd backend
mvn spring-boot:run
```

In a third terminal:

```powershell
Invoke-RestMethod http://127.0.0.1:8080/api/health
Invoke-RestMethod http://127.0.0.1:8080/api/ready
$body = @{question="Who was Kubja Vishnuvardhana?";language="english";topK=5} | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8080/api/chat -ContentType "application/json" -Body $body
```

Open Swagger UI: http://127.0.0.1:8080/swagger-ui/index.html

`/api/health` confirms Java is running; `/api/ready` checks that the internal
service can see all curated record identities in the index and has a Groq key
configured. Readiness does not contact Groq or guarantee answer accuracy.
Test before merging with `python -m unittest discover -s tests -v`,
`python -m unittest discover -s integration_tests -v`, and
`mvn -f backend/pom.xml verify`. Run the existing live check separately:
`python -m integration_tests.live_groq`. Then manually check grounded,
English and Telugu answers via the Java endpoint.

See [Phase 4 API contract and verification](docs/phase4_backend.md).
These development services bind to loopback by default; do not expose them
to the internet until authentication, authorization and deployment hardening
are implemented.

## Phase 4.3 — React frontend (v1.4.1)

**Current checkout:** configure MySQL and the JWT signing key as described in
[Phase 4.4](docs/phase4_auth.md) before starting the Java service or packaged jar.

A plain JavaScript React application in `frontend/` connects to the existing
Spring Boot endpoints, not directly to FastAPI or Groq. It offers English and
Telugu chat, source citations and expandable supporting excerpts, optional
district/category filters, itinerary mode, and browser-local conversation
history. The existing Streamlit application is still available.

### Development — three terminals (Windows PowerShell)

Prerequisites: Node.js 22.12+ (or Node 24), Java 21, Maven, the existing Python
environment, a configured Groq key and the current indexed knowledge base.
From the repository root in terminal 1:

```powershell
.\.venv\Scripts\Activate.ps1
python -m uvicorn rag_api.main:app --host 127.0.0.1 --port 8001
```

From the repository root in terminal 2:

```powershell
cd backend
mvn spring-boot:run
```

From the repository root in terminal 3:

```powershell
cd frontend
npm ci
npm run dev
```

Open http://127.0.0.1:5173. Check that the connection indicator says
**AI service ready**, then submit English and Telugu questions. Vite proxies
relative `/api` requests to the Java server on port 8080. Neither a frontend API
key nor permissive CORS is required.

### Optional — package React inside Spring Boot

Build React first, then package Java from the repository root:

```powershell
cd frontend
npm ci
npm run build
cd ..
mvn -f backend/pom.xml clean package
java -jar backend/target/heritagegpt-backend-1.4.0.jar
```

Stop any previous Spring Boot process before starting the jar. Keep FastAPI
running. Open http://127.0.0.1:8080. The Java-only build and Swagger continue to
work even without the frontend build. Use `clean` when rebuilding to avoid
including outdated static assets.

For verification, `npm test` and `npm run build` in `frontend/` check the client.
GitHub Actions runs browser tests through the real Spring Boot → FastAPI
fixture connection, in both Vite development and packaged static modes.
A live Groq test and human citation review remain necessary before merging.
See [frontend contract and testing](docs/phase4_frontend.md).

## Phase 4.4 — User accounts with MySQL (v1.4.2)

React registration, sign-in and sign-out now connect to Spring Security.
MySQL stores unique users, BCrypt password hashes and revocable JWT sessions.
SQL schema migrations are versioned with Flyway, and chat requires a signed-in
user and a valid CSRF token. ChromaDB remains the vector database.
The existing browser history is scoped to an account; server-stored chat
history and feedback are planned for Phase 4.5.

See [MySQL and authentication setup, API contract and verification](docs/phase4_auth.md)
for Windows PowerShell, the SQL commands, and local testing instructions.
