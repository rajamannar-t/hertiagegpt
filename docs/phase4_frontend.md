# Phase 4.3 – React frontend

The frontend uses React, JavaScript/JSX, CSS, and Vite. No TypeScript, React
framework, UI component library, or external font service is required. The
markdown parser and GFM table support render the existing model answer safely
with raw HTML disabled, remote images disabled, and HTTP(S)-only external links.

## Integration boundary

Browser requests use relative `/api/ready` and `/api/chat` URLs. Vite proxies
these paths to `http://127.0.0.1:8080` in development. An optional
`HERITAGE_API_URL` in the Vite process environment overrides the local Java
origin, not the browser API URL. Production assets can be bundled into the
Spring Boot jar by running the frontend build before Maven's clean package
phase. There is no Java CORS expansion, no Groq key in client code, and no
direct browser access to FastAPI.

The existing Java API contract is unchanged. Chat sends the question,
language, topK, optional district/category filters, itinerary flag and up
to three previous successful search queries with at most five cited record
titles each. Earlier generated answers are not forwarded as history. The UI
preserves all source numbers, identifies actually cited versus retrieved
evidence, expands inline bracketed single citations to their source card, and
shows search diagnostics without leaking raw provider payloads. Related place
coordinates (where present) can be opened in a separate map link.

The readiness indicator reflects Java's readiness check of the RAG service
and index. It does not establish live Groq connectivity or factual accuracy.
Refresh it after reingestion or restarting a service. A cancelled UI request
may still leave a Python generation running; the UI reports this instead of
claiming to cancel the provider operation.

## Local storage and limits

Conversations are stored only in localStorage, isolated by browser origin;
Vite and packaged Java have separate browser histories. At most 12
conversations and 30 turns per conversation are retained; the oldest items
are evicted when a limit is reached. Completed answers and excerpts remain
on this device until deleted or the browser's storage is cleared. There is
no login, server persistence, or syncing. Individual and all-conversation
deletion are provided. If browser storage is blocked or full, chat works
in memory and the UI warns that persistence may fail.

## Run and test

Use the README's three-terminal instructions. From `frontend/`:

```bash
npm ci
npm test
npm run build
```

The end-to-end browser tests deliberately target the deterministic fixture,
not a real Groq account. They verify readiness, English/Telugu, source
citation expansion, bounded history, local persistence, error states,
filters, and mobile navigation. The CI workflow launches actual Java and
Python HTTP processes and checks both dev proxy and packaged static modes.

The local-only service binds to loopback. Authentication, authorization,
rate limits at the public edge, persistent user accounts, streaming and
public hosting are deferred. Do not expose these services publicly without
the planned production hardening. Automated fixture tests do not measure
the factual quality or relevance of generated answers.
