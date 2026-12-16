# HeritageGPT

A source-grounded retrieval-augmented generation (RAG) assistant for Andhra
Pradesh heritage and tourism, built by Raja Mannar (B.Tech, Artificial Intelligence).

The chat uses SentenceTransformers embeddings, ChromaDB, and a Groq-hosted
language model. Answers include numbered references to the exact retrieved chunks.
The repository currently ships 108 AP tourism records and a text reference file.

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
- Source citations identify evidence candidates, not independently verified facts.
- Each question is retrieved independently; chat history is display-only.
- Review original source licensing, duplicated attractions, current district names,
  and out-of-date tourism information before public distribution.
- No live prices, timings, travel routes or current government data are guaranteed.
- Dependency ranges are not a fully reproducible lockfile.

Author: **Raja Mannar**
