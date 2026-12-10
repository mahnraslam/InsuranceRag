# IMPLEMENTATION_P2-P12.md - Task-Level Build Spec (remaining phases)

Status: `P2-P12` (companion to `IMPLEMENTATION.md`, which covers P0/P1 and is complete)

Chain of authority: `PLAN.md -> ACCEPTANCE_*.md -> IMPLEMENTATION*.md -> code + tests`

## How to read this file

Task rules (same as `IMPLEMENTATION.md`):

- A task cites at least one requirement or decision ID (`R..`, `B..`, `D..`).
- `Done when` is a runnable command with an observable result. `<measured>` means the command prints a real value that must be recorded in the named artifact; never type a number you did not measure (PLAN §0 rule 4).
- Dependencies are ordered; no task starts before its dependencies are done.
- Each requirement sub-criterion gets a test tagged `@pytest.mark.req("Rxx.y")`. Write the test red, implement, run green, run `python tools/trace_check.py`, commit.
- When reality contradicts the spec: ADR -> PLAN -> ACCEPTANCE -> IMPLEMENTATION -> code (PLAN §0 rule 8).

Level of detail follows D25 (spec precision is just-in-time):

Phases | Detail | Refine at

P2-P4 | Detailed (files, behaviours, commands) | now

P5-P7 | Medium (files, pass criteria) | `T-P4-00` / `T-P6-00` gates

P8-P12 | Coarse (scope, outputs, evidence) | the phase's own `T-Px-00` gate

Tasks marked **[human]** need a person to read the PDFs or judge results; they cannot be delegated to code.

## Conventions (apply to every task below)

**C1 Service skeleton.** Every FastAPI service exposes `create_app(settings=None, deps=None)`, a lifespan that warms dependencies, `GET /health` (200 `ok` / 503 `not_ready`), `GET /metrics`, the `X-Request-ID` middleware, and the error envelope `{code, message, request_id}`. One uvicorn worker per container (D01). `services/embedding/main.py` is the reference implementation; `T-P2-01` extracts the shared parts.

**C2 Naming.** Compose service names double as DNS names: `embedding`, `embedding-batch`, `retrieval`, `generation`, `gateway`, `ingestion-api`, `ingestion-worker`, `mock-llm`, `eval-worker`. Internal port `8000` (mock-llm `8080`). Business routes are `/v1/...`; `/health` and `/metrics` are unversioned.

**C3 Logging.** `structlog` JSON via `configure_logging`. Event names are `snake_case`. Every request-scoped line carries `service`, `request_id`, and `duration_ms` when timed. Retrieved IDs are logged as `doc_ids`. Query text only when `LOG_QUERY_TEXT=true`. Never log keys or auth headers (the redactor is a backstop, not the plan).

**C4 Config.** Environment only. Every new env var is added to `.env.example`, `deploy/compose/.env.example`, and covered by a unit test in `tests/unit/test_config.py`. Secrets are never baked into images.

**C5 Tests.** `tests/unit/` needs no network or Docker. `tests/integration/` is marked `integration` and may need Docker or model weights. Chaos scripts live in `tests/chaos/`.

**C6 Images.** Each service has `services/<name>/Dockerfile` with `COPY libs` and its own folder, pinned dependency versions, and a compose `healthcheck`. Heavy assets (embedding model, tokenizer) are baked at build time.

**C7 Evidence.** Measurements go to committed artifacts: `reports/**`, `eval/results/**`, `loadtest/results/**`. `T-P2-00` fixes `.gitignore` so these are actually committed.

---

## P2 - Embedding service (finish)

State today: `services/embedding` has `/embed`, `/health`, request IDs, online/batch settings, a Dockerfile and unit tests. Missing: metrics, a compose entry, a committed benchmark.

### T-P2-00  Repository hygiene before new work

**IDs:** R20, R44, R45, D20, D24

**Reads:** PLAN §0 rule 4, §11 risk 11; current `.gitignore`, `README.md`, `docs/MEMBER_GUIDE.md`

**Files:** `.gitignore`, `README.md`, `docs/MEMBER_GUIDE.md`, `docs/IMPLEMENTATION.md`

**Depends on:** none

**Done when:**

```
git check-ignore -v eval/results/summary.csv loadtest/results/x.csv reports/load/x.md
python -m ruff check . ; python -m pytest -q
```

Expected:

```
(no output from git check-ignore)
lint/test: PASS
```

Changes:

1. `.gitignore` currently ignores `eval/results/`, `loadtest/results/` and every `reports/` subfolder except `spikes` and `reliability`. That contradicts PLAN §0 rule 4 (figures come from committed artifacts). Stop ignoring those paths; ignore only `**/raw/` and `*.log`.
2. `README.md` still describes the old terminal chatbot (`main.py`, `data/demo_policy.txt`, Qdrant Local, Groq). Neither file exists. Replace the body with a short "work in progress, see docs/" notice; the real rewrite is `T-P11-02`.
3. `MEMBER_GUIDE.md` links `docs/PLAN (1).md`; the file is `docs/PLAN.md`. Fix all references.
4. `IMPLEMENTATION.md` header: replace "P2 and later phases are intentionally omitted" with a pointer to this file.

### T-P2-01  Shared service kit

**IDs:** R11, R25, R26, D01, D12

**Reads:** `services/embedding/main.py`, `libs/ragcommon/*`

**Files:** `libs/ragcommon/service.py`, `libs/ragcommon/metrics.py`, `libs/ragcommon/config.py`, `services/embedding/main.py`, `tests/unit/test_service_kit.py`

**Depends on:** T-P2-00

**Done when:**

```
python -m pytest -q tests/unit/test_service_kit.py tests/unit/test_embedding_service.py
```

Expected:

```
all passed (existing embedding tests unchanged)
```

Extract from the embedding service into `ragcommon`:

- `install_request_id_middleware(app, service_name)` (reads or creates `X-Request-ID`, binds `structlog` contextvars, echoes the header).
- `error_response(status, code, message, request_id)` and an `ErrorResponse` model.
- `health_router(service_name, is_ready)` returning 200/503 using the existing `Health` dataclass.
- `metrics.py`: a `prometheus-client` registry helper, an HTTP middleware recording `rag_http_requests_total{service,route,status}` and `rag_http_request_duration_seconds{service,route}`, and a `/metrics` route. Route labels use the route template, never the raw path (cardinality).
- Extend `Settings` with the service URLs and knobs later tasks need (`embedding_url`, `retrieval_url`, `generation_url`, `redis_url`, `abstain_min_score`, `max_inflight`, `llm_base_url`, `llm_api_key`, `llm_model`). Defaults are safe; secrets come only from env.

The embedding service is refactored to use the kit with no behaviour change.

### T-P2-02  Embedding service metrics

**IDs:** R22, R25, D11

**Files:** `services/embedding/main.py`, `services/embedding/metrics.py`, `tests/unit/test_embedding_metrics.py`

**Depends on:** T-P2-01

**Done when:**

```
python -m pytest -q tests/unit/test_embedding_metrics.py
```

Expected:

```
/metrics exposes: rag_embedding_duration_seconds, rag_embedding_batch_size, rag_embedding_texts_total{input_type}, rag_embedding_errors_total{code}
```

Add the four embedding-specific metrics on top of the generic HTTP ones. `service` label comes from `cfg.service_name` so `embedding` and `embedding-batch` are distinguishable in Prometheus.

### T-P2-03  Root Compose file with embedding tiers

**IDs:** R14, R21, D10, D19

**Reads:** PLAN §3.1, §3.4, D10, D19

**Files:** `docker-compose.yml`, `deploy/compose/app.env.example`, `services/embedding/Dockerfile`

**Depends on:** T-P2-02

**Done when:**

```
docker compose config
docker compose up -d --build --scale embedding=3 embedding embedding-batch
docker compose ps
docker compose exec embedding python -c "import urllib.request as u; print(u.urlopen('http://localhost:8000/health').read())"
```

Expected:

```
3 embedding replicas + 1 embedding-batch healthy
/health returns status ok (the /embed contract is exercised by T-P2-04)
```

Create the root `docker-compose.yml` with `include: [deploy/compose/data.yml]`, a new `rag_app` network (services also join `rag_data` where needed), and two services built from the same image: `embedding` (`EMBEDDING_MODE=online`) and `embedding-batch` (`EMBEDDING_MODE=batch`). Add fixed CPU and memory limits via a shared `x-resources` anchor (D19) and a `healthcheck` on `/health`. Do not publish host ports except through a commented dev override; Traefik takes over in `T-P6-01`.

### T-P2-04  Embedding throughput benchmark

**IDs:** R02, R32, D02

**Files:** `tools/bench_embedding.py`, `reports/benchmarks/embedding.md`

**Depends on:** T-P2-03

**Done when:**

```
python tools/bench_embedding.py --batch-sizes 1,8,16,64 --texts 256 --out reports/benchmarks/embedding.md
```

Expected:

```
texts/sec per batch size: <measured>
p50/p95 per-call latency: <measured>
host CPU / container limits: recorded
```

Use real chunk-length text sampled from `data/policies` (not lorem ipsum). Record the container CPU limit so later load-test results are interpretable. This number seeds the embedding-tier bottleneck hypothesis in P10.

### T-P2-05  P2 embedding milestone

**IDs:** R02, R14, R25

**Depends on:** T-P2-01 through T-P2-04

**Done when:**

```
python -m ruff check . ; python -m pytest -q
python -m pytest -q -m integration tests/integration/test_embedding_model.py
python tools/trace_check.py
```

Expected:

```
lint/test: PASS
integration embedding model: PASS
trace_check: R02.b still COVERED
```

---

## P3 - Offline pipeline (ingestion)

Goal: PDF -> parse -> clean -> chunk -> embed -> index, with dedup, failure handling, versioning, and the queue. Exit gate M1: all 5 PDFs indexed in the 3-node cluster; duplicate and invalid uploads behave.

### T-P3-01  PDF parser with typed failures

**IDs:** R01, R06, R40

**Reads:** `ACCEPTANCE` R01.a, R01.b; PLAN §3.3, §10 F4

**Files:** `services/ingestion/parser.py`, `services/ingestion/errors.py`, `tests/unit/test_parser.py`, `tests/integration/test_parser_real_pdfs.py`

**Depends on:** T-P2-05

**Done when:**

```
python -m pytest -q tests/unit/test_parser.py
python -m pytest -q -m integration tests/integration/test_parser_real_pdfs.py
```

Expected:

```
R01.a, R01.b tagged tests pass
5/5 policy PDFs parsed with per-page text
```

`parse_pdf(path) -> ParsedDocument(pages=[PageText(number, text)])` using `pypdf`. For pages below the configurable text threshold, use RapidOCR on PDFium-rendered page images (D26); if the document remains below the threshold, raise `ScannedNoTextError`. Raise typed, permanent errors: `EncryptedPdfError`, `EmptyPdfError`, `CorruptPdfError`, `ScannedNoTextError`. Unit-test fixtures are generated in code (valid, truncated, non-PDF bytes, encrypted, blank pages); do not commit binary fixtures. Page numbers are 1-based and match the PDF page the reviewer cites in the benchmark.

### T-P3-02  Cleaner and parsing inspection

**IDs:** R01, D14

**Reads:** `ACCEPTANCE` R01.c; PLAN §11 risk 4

**Files:** `services/ingestion/cleaner.py`, `tests/unit/test_cleaner.py`, `reports/notes/parsing.md`

**Depends on:** T-P3-01

**Done when:**

```
python -m pytest -q tests/unit/test_cleaner.py
python tools/inspect_parse.py data/policies --out reports/notes/parsing.md
```

Expected:

```
R01.c test passes
parsing.md lists, per PDF: pages, chars/page, detected header/footer lines, table-like pages
```

Before writing rules, **[human]** read a few pages of each PDF's extracted text and note what breaks (headers/footers, multi-column, tables, hyphenation, schedule pages). Then implement: repeated-line header/footer removal (lines appearing on a configurable fraction of pages), whitespace and hyphenation repair, and Unicode normalisation. Cleaning returns text **with page provenance preserved**; never concatenate pages before chunking.

### T-P3-03  Section detection and token-aware chunker

**IDs:** R02, D03, D14

**Reads:** `ACCEPTANCE` R02.a, R02.c

**Files:** `services/ingestion/sections.py`, `services/ingestion/chunker.py`, `services/ingestion/Dockerfile`, `tests/unit/test_chunker.py`

**Depends on:** T-P3-02

**Done when:**

```
python -m pytest -q tests/unit/test_chunker.py
```

Expected:

```
chunks never cross section boundaries
every chunk <= configured tokens (header included)
sizes {256,512} x overlaps {0,10,20}% produce expected chunk counts on a fixture
```

`chunk_document(parsed, size, overlap, count_tokens)` where `count_tokens` is injected (tests use a whitespace counter; production uses the BGE tokenizer baked into the ingestion image). Sections come from heading heuristics tuned on the real policies (`no_section` label when none is found; the label is an open item in PLAN §13.6). Chunks are sentence-packed. The embedded text is `"{doc_title} > {section}\n{text}"` and the **header counts toward the token budget**; assert `<= 512` on every chunk (D03, risk 12). Each chunk carries `page` (first page of its text), `page_end`, `section`, `chunk_index`.

### T-P3-04  Registry client and versioning

**IDs:** R05, R06, D09, D15, D16

**Reads:** `ACCEPTANCE` R05.a, R06.a; `services/postgres/init/001_registry.sql`

**Files:** `services/postgres/init/002_registry_columns.sql`, `libs/ragcommon/registry.py`, `tests/integration/test_registry_client.py`

**Depends on:** T-P2-05

**Done when:**

```
docker compose -p insurance-rag-p3 -f deploy/compose/data.yml up -d postgres
python -m pytest -q -m integration tests/integration/test_registry_client.py
```

Expected:

```
concurrent double-claim of one SHA-256 -> exactly one winner
status transitions claimed -> processing -> indexed | failed(reason)
new SHA for an existing doc_key -> doc_version+1, old version active=false after indexing
```

Wrap the `claim_document` SQL function and add: `mark_processing`, `mark_indexed(chunk_count, collection)`, `mark_failed(reason)`, `supersede_previous(doc_key, version)`, `list_documents`. Add the columns the worker needs in `002_...sql` (`chunk_count`, `collection`, `attempts`). `doc_key` is derived from a normalised filename stem (renamed copy of the same bytes still dedups on SHA-256, R05.b). The supersede step and the Qdrant `active` flag update must be ordered so retrieval never serves both versions (D16).

### T-P3-05  Collection library and indexer

**IDs:** R03, R04, R05, D04, D14, D15

**Reads:** `services/qdrant-init/main.py`; `ACCEPTANCE` R03.a, R03.b, R04.b

**Files:** `libs/ragcommon/qdrant.py`, `services/qdrant-init/main.py`, `services/qdrant-init/Dockerfile`, `services/ingestion/indexer.py`, `tests/unit/test_indexer.py`, `tests/integration/test_indexer_qdrant.py`

**Depends on:** T-P3-03, T-P3-04

**Done when:**

```
python -m pytest -q tests/unit/test_indexer.py
python -m pytest -q -m integration tests/integration/test_indexer_qdrant.py
```

Expected:

```
payload has doc_id, doc_version, page, section, chunk_index, text, active, sha256, doc_type
point IDs are uuid5(doc_key:sha256:chunk_index); re-upsert leaves point count unchanged
```

1. `ensure_collection(client, size, overlap)` in `ragcommon.qdrant` creates `policies__c{size}_o{overlap}` with the D04 settings (3 shards, RF=2, named `dense` + reserved `sparse`). `qdrant-init` calls it for the default config (its Dockerfile now copies `libs`).
2. `index_chunks(client, collection, chunks, vectors)` upserts in bounded batches with deterministic IDs.
3. `DocumentJob.metadata["target_collection"]` (optional) overrides the destination. This lets `T-P7-09` ingest 20+ load-test documents into a scratch collection without polluting `policies_live`.
4. `set_active(doc_key, version, active)` flips the payload flag for supersede.

### T-P3-06  Ingestion worker

**IDs:** R04, R06, R17, D07, D15

**Reads:** PLAN §3.3; `deploy/rabbitmq/definitions.json`; `ACCEPTANCE` R06.b

**Files:** `services/ingestion/worker.py`, `services/ingestion/embedding_client.py`, `services/ingestion/metrics.py`, `services/ingestion/Dockerfile`, `tests/unit/test_worker_flow.py`, `tests/integration/test_worker_queue.py`

**Depends on:** T-P3-05

**Done when:**

```
python -m pytest -q tests/unit/test_worker_flow.py
python -m pytest -q -m integration tests/integration/test_worker_queue.py
```

Expected:

```
permanent error -> status failed, message acked, worker keeps consuming
transient error x3 -> message routed to ingestion.dlq, worker keeps consuming
redelivered message -> idempotent (no duplicate points)
```

Consumer on `ingestion.jobs` (prefetch 1) running: claim check -> parse -> clean -> chunk -> embed (via `embedding-batch`, batch size from env, bounded retries) -> index -> `mark_indexed` -> supersede -> ack. Permanent errors from `T-P3-01` mark `failed` with a reason and ack. Transient errors republish to `ingestion.retry` with an `attempts` header (max 3, matching the TTL-based retry queue) and then to `ingestion.dlq`. Hide the embedding call behind an `EmbeddingClient` interface; `T-P4-01` swaps in `ResilientClient`. The worker also serves `/health` and `/metrics` on port 8000 (small thread) with `rag_ingestion_documents_total{status}`, `rag_ingestion_chunks_total`, `rag_ingestion_duration_seconds`.

### T-P3-07  Ingestion API

**IDs:** R05, R06, R17, R20, D07, D09

**Files:** `services/ingestion/api.py`, `services/ingestion/Dockerfile`, `tests/unit/test_ingestion_api.py`

**Depends on:** T-P3-04

**Done when:**

```
python -m pytest -q tests/unit/test_ingestion_api.py
```

Expected:

```
POST /v1/documents: new -> 202 queued; same SHA -> 200 duplicate (no publish); missing/wrong X-API-Key -> 401
GET /v1/documents and /v1/documents/{doc_key}: status, version, failure_reason
```

Multipart upload with a size limit. Compute SHA-256 while streaming, save to the `raw_docs` volume, atomically claim, then publish the job. The API accepts any file type under the size limit; whether it is a valid PDF is the **worker's** job so failures are visible as `failed` rows (F4). If RabbitMQ is unreachable, return 503 and release the claim so the upload can be retried.

### T-P3-08  Ingestion services in Compose

**IDs:** R14, R17, R18, D07, D09, D19

**Files:** `docker-compose.yml`, `deploy/compose/app.env.example`

**Depends on:** T-P3-06, T-P3-07

**Done when:**

```
docker compose up -d --build --scale ingestion-worker=2 --scale ingestion-api=2
docker compose ps
```

Expected:

```
2 ingestion-api, 2 ingestion-worker, embedding-batch: healthy
raw_docs volume shared by api and worker
```

Workers consume only from RabbitMQ and call only `embedding-batch`, never `embedding`: this is the workload isolation behind R18.

### T-P3-09  Bulk ingest and reindex tools

**IDs:** R04, R12, B7

**Reads:** `ACCEPTANCE` R04.b, R12.b

**Files:** `tools/ingest_bulk.py`, `tools/reindex.py`, `reports/ingestion/inventory.md`

**Depends on:** T-P3-08

**Done when:**

```
python tools/ingest_bulk.py --manifest data/manifest.json --api http://localhost:8000
python tools/reindex.py --chunk-size 512 --overlap 10 --dry-run
```

Expected:

```
documents: 5 indexed, 0 failed
chunks: <measured>, points in policies_live: <measured>
reindex dry-run prints the collection and alias swap plan
```

`ingest_bulk.py` verifies manifest hashes, uploads each file, and polls until terminal status. `reindex.py` builds `policies__c{size}_o{overlap}` from the registry's raw files, then swaps `policies_live` in a single atomic alias operation (R04.b). It never deletes the previous collection. Write the document inventory (count, size, type, pages, chunks) to `reports/ingestion/inventory.md` (R12.b).

### T-P3-10  Failure and duplicate tests (F4, F5 local)

**IDs:** R05, R06, R40, R41

**Files:** `tests/integration/test_ingestion_failures.py`, `reports/reliability/F4.md`, `reports/reliability/F5.md`

**Depends on:** T-P3-09

**Done when:**

```
python -m pytest -q -m integration tests/integration/test_ingestion_failures.py
```

Expected:

```
truncated, non-PDF, encrypted, empty, scanned-no-text -> status failed + reason; worker not restarted; next valid doc indexes
same file twice / renamed copy / two concurrent uploads -> 1 registry row; Qdrant point count unchanged
```

Write the evidence files from real observed output (timeline, log lines, registry rows). `T-P7-05` re-runs F4/F5 against the full Compose stack.

### T-P3-11  M1 - offline pipeline milestone

**IDs:** R01-R06, R12, R17

**Depends on:** T-P3-01 through T-P3-10

**Done when:**

```
docker compose up -d --build
python tools/ingest_bulk.py --manifest data/manifest.json
python -m pytest -q -m integration
python tools/trace_check.py
```

Expected:

```
dataset indexed in the 3-node cluster
R01.a-R06.b: all COVERED
duplicate and invalid uploads behave
```

Do not start P4 retrieval work against `policies_live` until this is green.

---

## P4 - Online pipeline (query processing)

Goal: `POST /v1/query` returns a cited answer or a correct abstention. Exit gate M2: all 10 sample queries behave correctly, including the spacecraft and Bitcoin abstentions.

### T-P4-00  Acceptance criteria for R14-R28 and strict trace check

**IDs:** R14-R28, D24, D25

**Files:** `docs/ACCEPTANCE_R14-R28.md`, `tools/trace_check.py`, `tests/test_trace_check.py`

**Depends on:** T-P3-11

**Done when:**

```
python tools/trace_check.py --through R13 --strict
```

Expected:

```
exit code 0 only if every R01-R13 sub-criterion is COVERED
```

Write Given/When/Then sub-criteria for scaling, load balancing, persistence, health/timeouts/retries, secrets, Compose bring-up, metrics, dashboards, Loki, structured logs and alerts (the P5/P6 requirements, one phase ahead per D25). Extend `trace_check.py` to read every `docs/ACCEPTANCE_*.md`, report `COVERED / PARTIAL / MISSING` (PLAN §0 rule 6 promises PARTIAL; the current tool only prints COVERED/MISSING), and accept `--through Rxx --strict` (fail on gaps up to a requirement) and `--only R22,R23,...` (check a chosen list) so CI can fail on gaps for finished phases only.

### T-P4-01  S2 spike and `ResilientClient`

**IDs:** R19, R37, D08

**Reads:** PLAN §4.1 D08, §6.1 S2, §10 F1

**Files:** `libs/ragcommon/resilient.py`, `tools/spikes/resilient_client_check.py`, `tests/unit/test_resilient_client.py`, `reports/spikes/S2.md`

**Depends on:** T-P2-05

**Done when:**

```
python -m pytest -q tests/unit/test_resilient_client.py
docker compose up -d --scale embedding=3 embedding
python tools/spikes/resilient_client_check.py --service embedding --kill-one --duration 60
```

Expected:

```
errors beyond in-flight at kill time: 0
killed replica quarantined, then re-admitted after restart
S2.md verdict recorded (PASS or ADR + fallback)
```

`ResilientClient(service_url, timeout, max_attempts, cooldown)`: resolve the service name to all replica IPs (`getaddrinfo`), round-robin across them, put a failing replica on cooldown, retry **on a different replica** with a bounded attempt count and a total deadline, and emit `rag_client_attempts_total{target,outcome}` and `rag_client_replica_cooldowns_total`. Unit-test with in-process fake servers. If the spike fails, write the ADR and fall back to Traefik per tier (PLAN §4.1). Afterwards migrate the ingestion `EmbeddingClient` to it.

### T-P4-02  Retrieval service

**IDs:** R07, R08, R25, D06, D13

**Reads:** `ACCEPTANCE` R07.a, R08.a; PLAN §3.2 steps 3-4

**Files:** `services/retrieval/main.py`, `services/retrieval/qdrant_search.py`, `services/retrieval/Dockerfile`, `tests/unit/test_retrieval.py`, `tests/integration/test_retrieval_live.py`

**Depends on:** T-P3-11, T-P4-01

**Done when:**

```
python -m pytest -q tests/unit/test_retrieval.py
python -m pytest -q -m integration tests/integration/test_retrieval_live.py
```

Expected:

```
POST /v1/retrieve -> chunks with score, doc_id, page, section, text, timings_ms
only active=true chunks returned; top_k bounded
```

`POST /v1/retrieve {query, top_k?}`: embed the query through `ResilientClient` (`input_type="query"`), search the `policies_live` alias with an `active=true` payload filter and a request timeout, return chunks plus timings (`embed_ms`, `search_ms`). Optional `collection` override is honoured only when `ALLOW_EVAL_OPTIONS=true` (needed by `T-P9-01`). Metrics: `rag_retrieval_top_score` (histogram), `rag_retrieval_hits`, `rag_stage_duration_seconds{stage="embed|search"}`. Log `doc_ids` and the top score per request.

### T-P4-03  LLM client and `mock-llm`

**IDs:** R36, R39, D05

**Files:** `libs/ragcommon/llm.py`, `services/mock-llm/main.py`, `services/mock-llm/Dockerfile`, `tests/unit/test_llm_client.py`, `tests/unit/test_mock_llm.py`

**Depends on:** T-P2-01

**Done when:**

```
python -m pytest -q tests/unit/test_llm_client.py tests/unit/test_mock_llm.py
```

Expected:

```
mock modes: ok | slow(latency=...) | error(5xx) | rate_limit(429) | blackhole(no response)
```

`llm.py`: OpenAI-compatible client with base URL, key and model from env (provider-agnostic; default Groq, D05), per-call timeout, token usage extraction, and a price table from env for cost estimates. Add a separate judge-LLM configuration (`JUDGE_*`, must differ from the generator, D05) for P8. `mock-llm` implements `/v1/chat/completions` with a mode switch (env plus an admin endpoint so chaos scripts can flip it) and a configurable latency distribution. In `ok` mode it returns valid JSON `{answerable, answer, citations}` derived deterministically from the numbered context, so the infra load test (P10) exercises the real parsing path. Compose profile: `mock`. Rename the old `GROQ_*` variables in `.env.example` to `LLM_*` (keep a fallback read of `GROQ_*` for one release).

### T-P4-04  Generation service

**IDs:** R09, R10, R19, R39, D05, D13

**Reads:** `ACCEPTANCE` R08.b, R09.a, R09.b, R10.b; PLAN §3.2 steps 5-6

**Files:** `services/generation/main.py`, `services/generation/prompt.py`, `services/generation/Dockerfile`, `tests/unit/test_prompt.py`, `tests/unit/test_generation.py`

**Depends on:** T-P4-03

**Done when:**

```
python -m pytest -q tests/unit/test_prompt.py tests/unit/test_generation.py
```

Expected:

```
prompt: numbered context, bounded by a token budget, lowest-ranked chunks dropped first
answerable=false OR no valid citation -> answerable=false in the response (gate 2)
LLM down -> <= 3 attempts within deadline -> 503 llm_unavailable with request_id
```

`POST /v1/generate {question, chunks}`. Build a prompt with numbered context blocks and a strict instruction to answer only from context and cite block numbers. Parse and validate the JSON; map citation numbers back to `Citation(doc_id, page, section, snippet, score)`; drop citations that do not exist; if none remain, force `answerable=false` (gate 2). Retries are bounded (max attempts and an overall deadline, honouring `Retry-After` on 429), plus a token-bucket rate limiter for provider RPM. Record `rag_llm_tokens_total{direction}`, `rag_llm_cost_usd_total`, `rag_llm_errors_total{kind}`, `rag_stage_duration_seconds{stage="llm"}`. The token budget and the system prompt wording are **provisional** until `T-P8-06`.

### T-P4-05  Gateway

**IDs:** R07, R09, R10, R11, R19, R42, D06, D13

**Reads:** `ACCEPTANCE` R07.a, R07.b, R10.a, R11.a, R11.b; PLAN §3.2

**Files:** `services/gateway/main.py`, `services/gateway/limiter.py`, `services/gateway/Dockerfile`, `tests/unit/test_gateway.py`

**Depends on:** T-P4-02, T-P4-04

**Done when:**

```
python -m pytest -q tests/unit/test_gateway.py
```

Expected:

```
missing/invalid X-API-Key -> 401; malformed body or over-long question -> 422
top_score < abstain_min_score or no chunks -> abstain without calling generation (gate 1)
queue full -> 503 overloaded + Retry-After (controlled backpressure)
response matches QueryResponse (answer, citations, usage, timings_ms, request_id)
```

`POST /v1/query {question}`: auth, request ID, concurrency limiter (`max_inflight` plus a small bounded queue), then retrieve -> gate 1 -> generate -> gate 2 -> response with per-stage `timings_ms`. Each stage has its own timeout inside an end-to-end deadline. `ABSTAIN_MIN_SCORE` is env-configured; start with a deliberately provisional value found by eye on the 10 sample queries and record the choice in `reports/notes/tau-provisional.md`; `T-P8-06` replaces it with a calibrated value. Optional Redis caching stays behind a flag, off by default (B1). Metrics: `rag_abstentions_total{gate}`, `rag_inflight_requests`, `rag_rejected_total{reason}` plus the generic HTTP metrics. Log processing time, retrieved `doc_ids`, outcome, and errors with no raw query text by default (R11.b).

### T-P4-06  Sample-query smoke test

**IDs:** R13, R10

**Reads:** `ACCEPTANCE` R13.a, R13.b; assignment §4.1

**Files:** `eval/dataset/sample_queries.jsonl`, `tools/smoke_queries.py`, `tests/integration/test_sample_queries.py`

**Depends on:** T-P4-05

**Done when:**

```
docker compose --profile mock up -d --build
python tools/smoke_queries.py --gateway http://localhost:8000
```

Expected:

```
10/10 sample queries behave as labelled (answer-with-citation or abstain)
spacecraft: abstained, no citations; Bitcoin: abstained, no citations
```

`sample_queries.jsonl` holds the 10 assignment queries with an expected label `answer | abstain`. The tool supports `--request-id <id>` (sent as `X-Request-ID`, used by `T-P5-04`) and `--only <n>` (run a single query). Run once against the mock LLM (pipeline wiring) and once against the real LLM (actual behaviour); keep the two result files separate. **[human]** Spot-read the three answered-with-citation outputs against the PDFs.

### T-P4-07  Online services in Compose

**IDs:** R14, R17, R21, D19

**Files:** `docker-compose.yml`

**Depends on:** T-P4-05

**Done when:**

```
docker compose up -d --build --scale gateway=2 --scale retrieval=2 --scale generation=2
docker compose ps
```

Expected:

```
gateway, retrieval, embedding, generation (and mock-llm under profile mock) healthy
no service chain deeper than gateway -> retrieval -> embedding (D06)
```

### T-P4-08  M2 - online pipeline milestone

**IDs:** R07-R11, R13

**Depends on:** T-P4-00 through T-P4-07

**Done when:**

```
python -m ruff check . ; python -m pytest -q
python -m pytest -q -m integration
python tools/smoke_queries.py --gateway http://localhost:8000
python tools/trace_check.py --through R13 --strict
```

Expected:

```
lint/test: PASS; smoke: 10/10; R01-R13: all COVERED
```

---

## P5 - Observability

Goal: every §6 metric visible in Grafana; any request traceable by `request_id` in Loki; three alerts proven. Medium detail; refine at `T-P4-00`.

### T-P5-01  S3 spike - monitoring footprint

**IDs:** R22, R24, D11

**Reads:** PLAN §4.1 D11, §6.1 S3, risks 3, 6, 10

**Files:** `deploy/compose/monitoring.yml` (first cut), `reports/spikes/S3.md`

**Depends on:** T-P4-08

**Done when:**

```
docker compose -f deploy/compose/monitoring.yml up -d
python tools/spikes/monitoring_check.py
```

Expected:

```
Prometheus targets discovered via DNS for each replica; Loki receives logs; per-container CPU/RAM: <measured>
monitoring stack RAM footprint: <measured>
```

The S1 host has about 3.5 GiB for Docker. Measure the full-stack footprint (data + app + monitoring) now. If cAdvisor does not work on Docker Desktop/WSL2, use the `docker stats` exporter fallback and record an ADR.

### T-P5-02  Complete instrumentation

**IDs:** R11, R22, R25

**Files:** per-service `metrics.py`, `tests/unit/test_metrics_presence.py`

**Depends on:** T-P5-01

**Done when:**

```
python -m pytest -q tests/unit/test_metrics_presence.py
```

Expected:

```
each service's /metrics exposes its required series (table below)
```

Assignment §6 metric | Series (source)

Throughput, error rate | `rag_http_requests_total` (all services)

End-to-end and P50/P95/P99 | `rag_http_request_duration_seconds` on `gateway /v1/query` (`histogram_quantile`)

Embedding/retrieval/LLM latency | `rag_stage_duration_seconds{stage}`

CPU and memory | cAdvisor `container_*` (or fallback exporter)

Token consumption, LLM cost | `rag_llm_tokens_total`, `rag_llm_cost_usd_total`

Ingestion throughput | `rag_ingestion_documents_total`, `rag_ingestion_chunks_total`

Qdrant vector count, latency, storage | Qdrant's own `/metrics` plus a small exporter for points per collection and disk use if the native series are not enough (decide in S3)

Histogram buckets must resolve both the sub-second infra path and multi-second real-LLM calls. Labels never include `request_id` or query text.

### T-P5-03  `monitoring.yml` (independent stack)

**IDs:** R14, R22, R23, D10, D11

**Files:** `deploy/compose/monitoring.yml`, `deploy/prometheus/prometheus.yml`, `deploy/prometheus/rules/*.yml`, `deploy/alertmanager/alertmanager.yml`

**Depends on:** T-P5-02

**Done when:**

```
docker run --rm -v ${PWD}/deploy/prometheus:/etc/prometheus --entrypoint promtool prom/prometheus check config /etc/prometheus/prometheus.yml
docker compose -f deploy/compose/monitoring.yml up -d
```

Expected:

```
promtool: SUCCESS
monitoring runs on its own with -f; the root compose also includes it (D10)
```

Pin every image version. Prometheus scrapes with `dns_sd_configs` so new replicas appear without edits. Network `rag_obs` only; the stack joins `rag_app` solely to scrape.

### T-P5-04  Loki and Alloy

**IDs:** R24, R26, D11, D12

**Files:** `deploy/loki/*.yml`, `deploy/alloy/config.alloy`

**Depends on:** T-P5-03

**Done when:**

```
python tools/smoke_queries.py --gateway http://localhost --request-id demo-123 --only 1
# Grafana Explore (Loki): {service=~".+"} | json | request_id="demo-123"
```

Expected:

```
the same request_id shows lines from gateway, retrieval, embedding and generation
```

Ship container stdout with Alloy. Loki labels are only `service` and `level` (D12); `request_id` is queried with `| json`. Set a short retention to protect disk.

### T-P5-05  Dashboards as code

**IDs:** R22, R23

**Files:** `deploy/grafana/provisioning/**`, `deploy/grafana/dashboards/*.json`, `reports/observability/dashboard_checklist.md`

**Depends on:** T-P5-04

**Done when:**

```
docker compose -f deploy/compose/monitoring.yml up -d grafana
python tools/check_dashboards.py
```

Expected:

```
dashboards load from provisioning (no manual import); every §6 metric has a panel
```

Dashboards: Overview (throughput, latency P50/P95/P99, error rate), Pipeline stages, Resources (CPU/memory per service), LLM tokens and cost, Ingestion, Qdrant, plus a Logs panel. `dashboard_checklist.md` maps each §6 metric to a panel with a screenshot taken during a real run.

### T-P5-06  Alerts and proof

**IDs:** R27

**Files:** `deploy/prometheus/rules/alerts.yml`, `tools/trigger_alerts.py`, `reports/observability/alerts.md`

**Depends on:** T-P5-05

**Done when:**

```
python tools/trigger_alerts.py --alert HighLatencyP95
python tools/trigger_alerts.py --alert HighErrorRate
python tools/trigger_alerts.py --alert ServiceDown
```

Expected:

```
each alert reaches Firing in Prometheus/Alertmanager, then resolves; timestamps recorded
```

Alerts: `HighLatencyP95`, `HighErrorRate`, `ServiceDown` (optionally `LLMErrorRate`). Thresholds are **provisional** until baselines exist (start from the PLAN §5 targets); the triggers use `mock-llm` slow/error modes and stopping a container.

### T-P5-07  M-obs milestone

**IDs:** R22-R27

**Depends on:** T-P5-01 through T-P5-06

**Done when:**

```
python tools/trace_check.py --only R22,R23,R24,R25,R26,R27
```

Expected:

```
all R22-R27 sub-criteria are COVERED
dashboard_checklist.md complete; alerts.md has three proven alerts
```

---

## P6 - Scaling and load balancing

Goal: `docker compose up --build -d` brings up everything; each stateless tier scales with `--scale`; traffic demonstrably spreads across replicas. Medium detail.

### T-P6-00  Acceptance criteria for R29-R43

**IDs:** R29-R43, D24, D25

**Files:** `docs/ACCEPTANCE_R29-R43.md`

**Depends on:** T-P5-07

**Done when:**

```
python tools/trace_check.py --only R29,R30,R31,R32,R33,R34,R35,R36,R37,R38,R39,R40,R41,R42,R43
```

Expected:

```
all new sub-criteria listed (MISSING is fine at this stage; none are undefined)
```

Cover evaluation, experiments, load testing and the F1-F7 reliability scenarios (the targets in PLAN §5 become explicit pass criteria here).

### T-P6-01  Traefik edge and network segmentation

**IDs:** R14, R15, R20, D08, D10

**Files:** `docker-compose.yml`, `deploy/traefik/*`, `docker-compose.dev.yml`

**Depends on:** T-P6-00

**Done when:**

```
docker compose up -d --build
docker compose ps --format json | python tools/check_published_ports.py
```

Expected:

```
only traefik (and grafana, for the Live URL) publish host ports
```

Traefik's Docker provider auto-discovers `gateway` and `ingestion-api` replicas by label. Remove host ports from Qdrant, Postgres, RabbitMQ and Redis in the main file and move them to `docker-compose.dev.yml` for local debugging. Segmentation per PLAN §3.4: `rag_app`, `rag_data`, `rag_obs`. Verify the Docker socket mount works on Docker Desktop (Windows); if not, use the file provider with a static replica list and record an ADR.

### T-P6-02  Resource limits and bring-up order

**IDs:** R19, R21, D19

**Files:** `docker-compose.yml`, `deploy/compose/app.env.example`, `Makefile`, `tools/up.py`

**Depends on:** T-P6-01

**Done when:**

```
python tools/up.py --wait
```

Expected:

```
all healthchecks green; depends_on uses service_healthy; time to healthy: <measured>
host CPU/RAM and per-container limits written to reports/delivery/host.md
```

Fixed per-container CPU and memory limits via the shared anchor, `restart: unless-stopped` only where it is safe, and `depends_on: condition: service_healthy` for the data tier. The memory budget from S3 decides whether 4 replicas of every tier fit on this host; record the maximum feasible configuration honestly.

### T-P6-03  Scaling verification per tier

**IDs:** R14, R15

**Files:** `tools/scale_check.py`, `reports/scaling/scale_check.md`

**Depends on:** T-P6-02

**Done when:**

```
python tools/scale_check.py --tier gateway --replicas 1,2,4 --requests 200
python tools/scale_check.py --tier embedding --replicas 1,2,4 --requests 200
```

Expected:

```
per-replica request counts (from a served-by header or per-replica metrics): roughly even
each tier scaled independently of the others
```

Run for `gateway`, `retrieval`, `embedding`, `generation`, `ingestion-api` and `ingestion-worker` (worker: messages consumed per worker). Add an `X-Served-By` response header on every service for this check.

### T-P6-04  S4 spike - Live URL

**IDs:** R46, D21

**Files:** `deploy/compose/tunnel.yml` (profile `tunnel`), `reports/spikes/S4.md`

**Depends on:** T-P6-02

**Done when:**

```
docker compose --profile tunnel up -d tunnel
```

Expected:

```
Grafana reachable from a device outside the local network (e.g. phone on mobile data)
```

Cloudflare Tunnel exposing Grafana (read-only viewer) and Swagger. Decide how the key and the Grafana login are handled so nothing secret is public. If the demo host cannot stay up until grading, use the fallback (small cloud VM) and record an ADR. **[human]** Confirm the Live URL expectations with the instructor (PLAN §13.4).

### T-P6-05  M3 - clean-clone bring-up

**IDs:** R14, R15, R21

**Depends on:** T-P6-01 through T-P6-04

**Done when:**

```
git clone <repo> $env:TEMP\rag-clean ; cd $env:TEMP\rag-clean
Copy-Item .env.example .env   # fill keys
docker compose up --build -d
python tools/scale_check.py --tier gateway --replicas 1,4 --requests 100
```

Expected:

```
everything healthy from a clean clone; scale 1 -> 4 works
```

---

## P7 - Reliability and fault tolerance

Goal: evidence for F1-F7 (PLAN §10) and for "online stays available during ingestion". Each script writes `reports/reliability/Fx.md` from observed output; failures are documented honestly, not hidden.

### T-P7-01  Chaos harness

**IDs:** R19, R37-R43

**Files:** `tests/chaos/harness.py`, `tests/chaos/__init__.py`

**Depends on:** T-P6-05

**Done when:**

```
python -m pytest -q tests/chaos/test_harness_selftest.py
```

Expected:

```
harness: background load, container kill/stop/start, timeline capture, report writer all work against a no-op scenario
```

Reusable pieces: a steady load generator (N users, fixed seed), container control via `docker compose`, a timeline recorder (timestamp, event, ok/err counters per second), a Prometheus snapshot helper, and a Markdown report writer producing `what was injected / timeline / observed metrics and log lines / verdict`.

### T-P7-02  F1 - embedding replica fails

**IDs:** R37, R19

**Files:** `tests/chaos/test_f1_embedding_replica.py`, `reports/reliability/F1.md`

**Depends on:** T-P7-01

**Done when:**

```
python -m pytest -q -m chaos tests/chaos/test_f1_embedding_replica.py
```

Expected:

```
errors <= in-flight at kill time; traffic continues; replica quarantined, re-admitted after restart
```

Run 3 replicas, 10 users, `docker kill` one replica.

### T-P7-03  F2 - Qdrant node fails

**IDs:** R38, R16

**Files:** `tests/chaos/test_f2_qdrant_node.py`, `reports/reliability/F2.md`

**Depends on:** T-P7-01

**Done when:**

```
python -m pytest -q -m chaos tests/chaos/test_f2_qdrant_node.py
```

Expected:

```
queries keep succeeding with qdrant-node2 stopped; cluster back to 3 peers and 2 replicas/shard after restart; point count unchanged
```

Reuses the S1 method on the full stack. Also test ingestion while a node is down and record whether `write_consistency_factor=1` lets writes proceed (state the consistency trade-off in the report).

### T-P7-04  F3 - LLM unavailable

**IDs:** R39, R19

**Files:** `tests/chaos/test_f3_llm_down.py`, `reports/reliability/F3.md`

**Depends on:** T-P7-01

**Done when:**

```
python -m pytest -q -m chaos tests/chaos/test_f3_llm_down.py
```

Expected:

```
<= 3 attempts per request; response within deadline; 503 llm_unavailable with request_id
```

Flip `mock-llm` to `error`, then `blackhole`, then `rate_limit`; check `rag_llm_errors_total` and logs.

### T-P7-05  F4 and F5 on the full stack

**IDs:** R40, R41, R05, R06

**Files:** `tests/chaos/test_f4_invalid_doc.py`, `tests/chaos/test_f5_duplicate_doc.py`, `reports/reliability/F4.md`, `reports/reliability/F5.md`

**Depends on:** T-P7-01, T-P3-10

**Done when:**

```
python -m pytest -q -m chaos tests/chaos/test_f4_invalid_doc.py tests/chaos/test_f5_duplicate_doc.py
```

Expected:

```
failed rows with reasons; workers not restarted; next valid doc indexes; duplicates add no points
```

Same cases as `T-P3-10` but through Traefik with 2 API replicas and 2 workers, including two concurrent uploads hitting different API replicas.

### T-P7-06  F6 - high load and backpressure

**IDs:** R42, R19

**Files:** `tests/chaos/test_f6_overload.py`, `reports/reliability/F6.md`

**Depends on:** T-P7-01

**Done when:**

```
python -m pytest -q -m chaos tests/chaos/test_f6_overload.py
```

Expected:

```
100 users, 1 replica, small limiter: controlled 429/503 only (no 500s, no crashes); latency recovers after load drops
```

### T-P7-07  F7 - context unavailable

**IDs:** R43, R10

**Files:** `tests/chaos/test_f7_abstention.py`, `reports/reliability/F7.md`

**Depends on:** T-P7-01

**Done when:**

```
python -m pytest -q -m chaos tests/chaos/test_f7_abstention.py
```

Expected:

```
abstain rate on unanswerable/irrelevant set and on an empty-filter query: <measured> (target >= 0.80)
```

Until the final dataset exists (`T-P8-01`) use `sample_queries.jsonl` plus the dev split; re-run once P8 lands and overwrite `F7.md`.

### T-P7-08  Availability during ingestion (R04, R18)

**IDs:** R04, R18

**Files:** `tools/load_during_ingest.py`, `data/ingestion_load/` (generated, ignored), `reports/reliability/ingest_under_load.md`

**Depends on:** T-P7-01

**Done when:**

```
python tools/load_during_ingest.py --users 25 --docs 20
```

Expected:

```
online P95 idle: <measured>; during ingestion of 20 documents: <measured>; degradation: <measured> (target <= +25%)
```

The snapshot has only 5 PDFs, so generate 20+ distinct load-test PDFs (for example page-range extracts) and ingest them with `metadata.target_collection = policies__load_test` so they never enter `policies_live`. Run the same 25-user load with and without ingestion.

### T-P7-09  P7 milestone

**IDs:** R37-R43, R04, R18

**Depends on:** T-P7-02 through T-P7-08

**Done when:**

```
Get-ChildItem reports/reliability/F*.md | Select-Object Name
python tools/trace_check.py --only R37,R38,R39,R40,R41,R42,R43
```

Expected:

```
F1-F7 evidence present; each report states PASS or an honest documented gap
```

---

## P8 - Evaluation

Goal: an automated pipeline that scores quality and abstention on the 50-question benchmark. Coarse detail; refine at `T-P8-00`. The dataset work (`T-P8-01`) is a human track and should start **now**, in parallel with P3-P7.

### T-P8-00  Refine P8-P10 and write acceptance (R29-R36)

**IDs:** R29-R36, D25

**Files:** `docs/ACCEPTANCE_R29-R43.md` (refine), this file (refine P8-P10)

**Depends on:** T-P4-08

**Done when:** the criteria for evaluation, experiments and load testing are precise enough to write tests from (reviewed by the group).

### T-P8-01  [human] Finalize the evaluation dataset

**IDs:** R12, R30, R31

**Reads:** `eval/dataset/InsuranceRAG_Evaluation_Benchmark_FINAL_REVIEWED.md`, PLAN §8.1

**Files:** `eval/convert_benchmark.py`, `eval/dataset/questions.jsonl`, `eval/dataset/dev_questions.jsonl`, `eval/validate_dataset.py`

**Depends on:** none (start immediately)

**Done when:**

```
python eval/convert_benchmark.py
python eval/validate_dataset.py
```

Expected:

```
dataset: PASS; 50 questions; category minimums met
every answerable record has a verbatim quote that occurs on the cited PDF page
no PENDING_HUMAN_VERIFICATION anywhere; verified_by and verified_at present
dev split: 10 questions, none shared with the 50
```

State today: `questions.jsonl` and `dev_questions.jsonl` still contain scaffold placeholders; the verified content lives only in the Markdown benchmark, and it still has records marked "Partially verified" or "Needs manual verification". Steps:

1. **[human]** Finish verifying every non-"Verified" record against the PDF and write the verbatim supporting quote.
2. Check that the 10 assignment sample queries (flooding, theft conditions, spacecraft, Bitcoin, claim documents, and so on) are actually in the 50; a search of the Markdown found no spacecraft, Bitcoin or flooding question. Add them if they are missing, keeping the category counts.
3. `convert_benchmark.py` produces the JSONL with `id, category, question, answer, reference_contexts[{doc, page, quote}], verified_by, verified_at`.
4. Extend `validate_dataset.py` to reject placeholders and to confirm each quote occurs on the cited page (whitespace-normalised) using the parser from `T-P3-01`. Add unit tests under `tests/unit/test_eval_dataset.py`.
5. Write 10 new dev questions (unanswerable and irrelevant included) used only for tau calibration.

### T-P8-02  S5 spike - Ragas adapter and judge cost

**IDs:** R29, D17, D05

**Files:** `eval/ragas_adapter.py`, `reports/spikes/S5.md`, `requirements-eval.txt`

**Depends on:** T-P4-08

**Done when:**

```
python eval/ragas_adapter.py --smoke 5
```

Expected:

```
5 questions scored on Faithfulness, Answer Relevancy, Context Precision, Context Recall, Answer Correctness
cost per question: <measured>; library versions pinned
```

Wrap Ragas behind an adapter so API churn is isolated. The judge LLM must differ from the generator (D05). Use the local BGE model for any embedding the metrics need so judging does not add embedding cost. Cache judge outputs on disk by input hash. If Ragas is not workable, implement equivalent LLM-judge metrics (the assignment allows "or equivalent") and record an ADR.

### T-P8-03  Evaluation runner and `eval-worker`

**IDs:** R29, R47, §5 "Evaluation: parallel workers"

**Files:** `eval/run_eval.py`, `services/eval-worker/Dockerfile`, `docker-compose.yml` (profile `eval`)

**Depends on:** T-P8-01, T-P8-02

**Done when:**

```
docker compose --profile eval up -d --scale eval-worker=3
python eval/run_eval.py --config E0 --workers 3
```

Expected:

```
eval/results/E0/raw_responses.jsonl: one record per question (answer, citations, retrieved contexts, timings_ms, usage)
run is resumable and idempotent; questions sharded across workers
```

Calls the gateway like a real client. Latency comes from the response `timings_ms` and Prometheus, not from the script's wall clock (assignment §7).

### T-P8-04  Quality scoring

**IDs:** R29, D17

**Files:** `eval/score.py`, `eval/results/E0/metrics.json`, `eval/results/E0/per_question.csv`

**Depends on:** T-P8-03

**Done when:**

```
python eval/score.py --run E0
```

Expected:

```
Faithfulness, Relevancy, Context Precision, Context Recall, Answer Correctness: <measured> (answerable categories only)
latency mean/P50/P95: <measured>
```

### T-P8-05  Abstention scoring

**IDs:** R31, R10, D13

**Files:** `eval/score_abstention.py`, `eval/results/E0/abstention.json`

**Depends on:** T-P8-03

**Done when:**

```
python eval/score_abstention.py --run E0
```

Expected:

```
unanswerable and irrelevant reported separately: abstention recall, hallucination rate
false-abstain rate on answerable; abstention precision (targets: recall >= 0.80, false-abstain <= 0.15)
```

### T-P8-06  Tau calibration on the dev split

**IDs:** R10, D13, risk 8

**Files:** `eval/calibrate_tau.py`, `docs/adr/001-abstention-threshold.md`

**Depends on:** T-P8-01

**Done when:**

```
python eval/calibrate_tau.py --dev eval/dataset/dev_questions.jsonl
```

Expected:

```
score distributions for answerable vs unanswerable/irrelevant dev questions; chosen tau: <measured>
```

Retrieval-only (no LLM cost). Choose tau on the dev split only, then set `ABSTAIN_MIN_SCORE` and remove `reports/notes/tau-provisional.md`. The 50 test questions are never used to tune tau or prompt wording.

### T-P8-07  P8 baseline milestone

**IDs:** R29-R31, R47

**Depends on:** T-P8-03 through T-P8-06

**Done when:**

```
python eval/run_eval.py --config E0 --workers 3 ; python eval/score.py --run E0 ; python eval/score_abstention.py --run E0
python tools/trace_check.py --only R29,R30,R31
```

Expected:

```
baseline metrics, abstention report and per-question results committed under eval/results/E0/
```

Re-run `T-P7-07` (F7) on the real dataset and replace `F7.md`.

---

## P9 - Experiments

Goal: at least three parameters varied, a real results table, and an honest trade-off discussion. Coarse detail.

### T-P9-01  Config matrix and index builds

**IDs:** R32, D03, D14

**Files:** `eval/configs.yaml`, `eval/run_matrix.py`

**Depends on:** T-P8-07

**Done when:**

```
python tools/reindex.py --chunk-size 256 --overlap 10 --no-swap
python tools/reindex.py --chunk-size 512 --overlap 0  --no-swap
python tools/reindex.py --chunk-size 512 --overlap 20 --no-swap
```

Expected:

```
three extra collections built (policies__c256_o10, c512_o0, c512_o20) with index build time and size recorded; policies_live untouched
```

`configs.yaml` encodes PLAN §8.3: E0 baseline (512/10%/k=5, three repeats), E1 256, E2 0% overlap, E3 20% overlap, E4 k=3, E5 k=10, and E6 reranking if B2 exists. `run_matrix.py` runs each config through the gateway using the `collection` and `top_k` options (`ALLOW_EVAL_OPTIONS=true`, eval-only). Chunk size 1,024 stays excluded (D03) unless the instructor or a long-context embedder changes that; record this in the report.

### T-P9-02  Run the matrix and collect cost and resources

**IDs:** R32

**Files:** `eval/results/summary.csv`, `eval/results/<run>/*`

**Depends on:** T-P9-01

**Done when:**

```
python eval/run_matrix.py --configs E0,E1,E2,E3,E4,E5 --repeats-e0 3
```

Expected:

```
summary.csv: faithfulness, relevancy, precision, recall, correctness, avg latency, tokens/query, USD per 1k queries, index points, disk, build time, CPU-seconds/query: <measured>
E0 mean and standard deviation from 3 repeats
```

One factor at a time from the baseline keeps judge cost bounded. Differences smaller than the E0 standard deviation must not be presented as findings.

### T-P9-03  Trade-off analysis

**IDs:** R32

**Files:** `eval/plot_experiments.py`, `reports/experiments.md`

**Depends on:** T-P9-02

**Done when:**

```
python eval/plot_experiments.py ; Select-String -Path reports/experiments.md -Pattern "summary.csv"
```

Expected:

```
every table and plot in experiments.md is generated from summary.csv
```

**[human]** Write the discussion (quality vs latency vs resource use vs cost, per parameter). The assignment's §7.2 table is illustrative only; never copy its numbers.

---

## P10 - Load testing and scalability

Goal: 1/2/4 replicas against 1/10/25/50/100 users on the mock LLM, plus a limited real-LLM subset reported separately. Coarse detail; start after M3 (P6), independent of P8/P9.

### T-P10-01  Locust scenario

**IDs:** R33, D18

**Files:** `loadtest/locustfile.py`, `loadtest/queries.jsonl`

**Depends on:** T-P6-05, T-P4-03

**Done when:**

```
locust -f loadtest/locustfile.py --headless -u 10 -r 5 -t 60s --host http://localhost --csv loadtest/results/smoke
```

Expected:

```
requests succeed with a valid key; think time 1-3 s; fixed seed
```

Query sample comes from the evaluation questions (answerable and some abstain cases) with a fixed seed so every run sees the same mix. Cache off.

### T-P10-02  Matrix runner

**IDs:** R33, R34, D18, D19

**Files:** `loadtest/run_matrix.py`, `loadtest/results/mock/<N>r_<U>u/*`

**Depends on:** T-P10-01

**Done when:**

```
python loadtest/run_matrix.py --llm mock --replicas 1,2,4 --users 1,10,25,50,100
```

Expected:

```
15 runs: scale all stateless tiers (gateway, retrieval, embedding, generation) -> wait healthy -> 30 s warm-up (discarded) -> 120 s measured
per run: throughput, avg and P95 latency, error rate (excluding intentional 429/503), CPU and memory per service from Prometheus
```

The script is resumable (skips completed runs) because 15 runs plus scaling take a long time. Stop if the host starts swapping and record the largest configuration that fit.

### T-P10-03  Ablation: scale one tier

**IDs:** R34

**Files:** `loadtest/results/ablation/*`

**Depends on:** T-P10-02

**Done when:**

```
python loadtest/run_matrix.py --ablation embedding --users 50 --replicas 1,2,4
```

Expected:

```
scaling only embedding shows the tier-level effect at 50 users
```

### T-P10-04  Real-LLM subset and rate limits

**IDs:** R36

**Files:** `loadtest/results/real/*`, `reports/load/llm_rate_limits.md`

**Depends on:** T-P10-02

**Done when:**

```
python loadtest/run_matrix.py --llm real --replicas 1,2 --users 1,10
```

Expected:

```
real end-to-end results in their own table; 429 counts and provider RPM/TPM limits observed: <measured>
```

Add 25 users only if the provider limits allow. Never merge these numbers with the mock-LLM table.

### T-P10-05  Analysis and graphs

**IDs:** R34, R35, R36

**Files:** `loadtest/plot.py`, `reports/load/analysis.md`, `reports/load/*.png`

**Depends on:** T-P10-02 through T-P10-04

**Done when:**

```
python loadtest/plot.py
```

Expected:

```
graphs from measured CSVs: throughput vs users, P95 vs users, error rate vs users, CPU per service, speedup (RPS(N)/RPS(1)) and efficiency (speedup/N)
analysis.md: bottleneck per scenario; host spec and the shared-host caveat stated
```

Compare against the PLAN §5 targets and report misses honestly. **[human]** Write the bottleneck interpretation.

---

## P11 - Documentation and delivery

Goal: everything the assignment's §10 asks for. Coarse detail.

### T-P11-00  Acceptance checklist for R44-R48

**IDs:** R44-R48

**Files:** `docs/ACCEPTANCE_R44-R48.md`

**Depends on:** T-P10-05

**Done when:** each submission item (repo, README, Live URL, load/eval scripts and results, report, demo) has a checkable criterion.

### T-P11-01  Architecture diagram

**IDs:** R44

**Files:** `docs/architecture.md`, `docs/architecture.svg`

**Depends on:** T-P6-05

**Done when:**

```
Test-Path docs/architecture.svg
```

Expected:

```
True; diagram matches what is actually in docker-compose.yml (update PLAN §3 if the code diverged)
```

### T-P11-02  README rewrite

**IDs:** R45

**Files:** `README.md`, `tools/render_eval_readme.py`

**Depends on:** T-P8-07, T-P10-05

**Done when:**

```
python tools/render_eval_readme.py --check
```

Expected:

```
README contains: overview, architecture, prerequisites, one-command deploy, API docs with curl examples, repo layout, results summary, troubleshooting
all 50 evaluation questions with reference answers and source references (generated from questions.jsonl, not hand-copied)
no mention of the legacy terminal chatbot
```

### T-P11-03  Clean-clone verification

**IDs:** R21, R44

**Files:** `tools/clean_clone_check.py`, `reports/delivery/clean_clone.md`

**Depends on:** T-P11-02

**Done when:**

```
python tools/clean_clone_check.py
```

Expected:

```
fresh clone + .env -> docker compose up --build -d -> healthy -> bulk ingest -> 10 sample queries correct; total time: <measured>
```

### T-P11-04  Live URL and demo runbook

**IDs:** R46, R48

**Files:** `docs/DEMO.md`, `deploy/compose/tunnel.yml`

**Depends on:** T-P6-04, T-P11-03

**Done when:** the Live URL (Grafana dashboards and Loki logs) opens from an outside network, and the URL is in the README.

`DEMO.md` is a rehearsed 10-minute script: ask answerable and abstaining queries, show citations, scale a tier live, kill an embedding replica, show Grafana panels and a Loki trace by `request_id`, show evaluation and load-test results. Rehearse it twice and note anything that failed.

### T-P11-05  Technical report

**IDs:** R48

**Files:** `reports/technical_report.md` (+ PDF export)

**Depends on:** T-P9-03, T-P10-05, T-P7-09

**Done when:**

```
python tools/check_report_numbers.py reports/technical_report.md
```

Expected:

```
every number in the report maps to a committed artifact (eval/results, loadtest/results, reports/*)
```

**[human]** Sections: architecture and decisions (with ADRs), experiments, load and reliability results, bottlenecks, limitations (single host, free-tier LLM limits, 512-token embedding limit), improvements. Confirm the format and length requirements first (PLAN §13.5).

### T-P11-06  Final Definition-of-Done sweep

**IDs:** R20, R26, PLAN §12

**Depends on:** all above

**Done when:**

```
python -m ruff check . ; python -m pytest -q
python tools/trace_check.py --strict
gitleaks detect --no-banner
python tools/redaction_check.py
```

Expected:

```
no MISSING or PARTIAL sub-criteria; no secrets in repo or logs
PLAN §12 checklist ticked, each item pointing to its evidence
S1-S5 each confirmed or replaced by an ADR
```

---

## P12 - Bonus (only after P11 is safe)

Each bonus has an on/off flag, a test, and an evidence artifact. Ordered by value for effort. Scope each one with a `T-P12-Bx-00` note before building.

Task | Feature | Evidence

T-P12-B1 | Redis caching: embedding and retrieval cache, hit-rate metric, `CACHE_ENABLED` flag | load test with cache on vs off (separate table)

T-P12-B2 | Hybrid dense + sparse search (the reserved `sparse` vector, fused in Qdrant) and a reranker; experiment E6 | E6 row in `summary.csv` with its latency cost

T-P12-B6 | CI: lint/test on every push; evaluation regression gate comparing against committed baseline thresholds (retrieval-only metrics if CI has no LLM key) | a failing run on a deliberately degraded config

T-P12-B5 | OpenTelemetry + Tempo tracing across gateway -> retrieval -> embedding -> generation | one trace screenshot

T-P12-B7 | Document versioning API on top of D16 (list versions, roll back) | integration test

T-P12-B4 | Kubernetes manifests + HPA (only if time remains) | `kubectl` scale evidence

---

## Requirement coverage

Every requirement has an owning task. (R01-R13 are covered by `IMPLEMENTATION.md` P0/P1 and the P3/P4 tasks above.)

Requirement | Tasks

R01, R02, R03 | T-P3-01, T-P3-02, T-P3-03, T-P3-05, T-P2-04

R04 | T-P3-05, T-P3-09, T-P7-08

R05, R06 | T-P3-04, T-P3-06, T-P3-07, T-P3-10, T-P7-05

R07, R08, R09 | T-P4-02, T-P4-04, T-P4-05

R10 | T-P4-04, T-P4-05, T-P8-05, T-P8-06, T-P7-07

R11 | T-P4-05, T-P5-02

R12 | T-P3-09, T-P8-01

R13 | T-P4-06

R14, R15 | T-P2-03, T-P3-08, T-P4-07, T-P6-01, T-P6-03

R16 | T-P1 (done), T-P7-03

R17 | T-P3-06, T-P3-07, T-P4-07

R18 | T-P3-08, T-P7-08

R19 | T-P4-01, T-P4-04, T-P6-02, T-P7-02 to T-P7-06

R20 | T-P2-00, T-P6-01, T-P11-06

R21 | T-P6-02, T-P6-05, T-P11-03

R22, R23, R24, R25 | T-P5-01 to T-P5-05

R26 | T-P2-01, T-P5-04, T-P11-06

R27 | T-P5-06

R28 | T-P12-B5

R29, R30, R31 | T-P8-01 to T-P8-07

R32 | T-P9-01 to T-P9-03

R33, R34, R35, R36 | T-P10-01 to T-P10-05

R37, R38, R39, R40, R41, R42, R43 | T-P7-02 to T-P7-07

R44, R45, R46, R47, R48 | T-P11-01 to T-P11-06

B1-B7 | T-P12-B1 to B7 (B3 and basic B7 already in core)

## Suggested order and parallel tracks

Critical path: P2 -> P3 -> P4 -> P6 -> P10 -> P11. Run these in parallel from day one:

- **Data track (human):** `T-P8-01` (finish and verify the dataset; add the missing sample queries). It gates all of P8.
- **Observability track:** `T-P5-01` (S3) can start as soon as two services expose `/metrics`.
- **Load-test scripting:** `T-P10-01` can be written against `mock-llm` as soon as the gateway exists.

Suggested first five tasks: `T-P2-00`, `T-P2-01`, `T-P8-01` (in parallel), `T-P2-02`, `T-P2-03`.

## Open items that change these tasks

1. Deadline and group size (rescales P9, P10 and the bonus scope; if time is short, trim the load matrix and the experiment grid before trimming reliability evidence).
2. LLM provider, keys and quotas (affects S5 judge cost and the real-LLM load subset).
3. Instructor confirmation that excluding 1,024-token chunks (D03) is acceptable.
4. Demo host specs and whether the Live URL must stay up until grading (S4).
5. Report format and length requirements.
6. Host RAM: S1 recorded about 3.5 GiB available to Docker. Whether 3 Qdrant nodes, four replicas of each tier and the monitoring stack fit is decided by `T-P5-01`/`T-P6-02`; be ready to lower replica counts or move monitoring to a second machine and document it.