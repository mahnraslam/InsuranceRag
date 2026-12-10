# IMPLEMENTATION.md - Task-Level Build Spec

Status: `P0/P1/P2`

Chain of authority: `PLAN.md -> ACCEPTANCE_R01-R13.md -> IMPLEMENTATION.md -> code + tests`

Task rules:

- A task must cite at least one requirement or decision ID.
- `Done when` is a runnable command with a concrete, observable result.
- Dependencies are ordered; no task starts before its listed dependencies are complete.
- P0 ends with the repository lint/test target green.
- P1 begins with spike S1, which confirms or replaces D04 before cluster-dependent work.
- P2 and later phases are intentionally omitted here; add their tasks after the relevant phase gates and spikes teach us more.

## P0 - Foundations

### T-P0-01  Repository scaffold and build targets

**IDs:** R14, R20, R26, D01, D10, D22

**Reads:** PLAN §§0, 6 P0, 3.4

**Files:** `pyproject.toml`, `Makefile`, `requirements-dev.txt`, `libs/ragcommon/__init__.py`, `tests/conftest.py`, `.gitignore`

**Depends on:** none

**Done when:**

```powershell
make lint test
```

Expected:

```text
lint: PASS
tests: PASS
```

The repository has Python 3.12 tooling, a Makefile thin wrapper, test configuration, and an importable `ragcommon` package. No service implementation is required in this task.

### T-P0-02  Shared schemas and runtime settings

**IDs:** R17, R26, D01, D07, D12, D20

**Reads:** PLAN §§3.1, 3.2, 3.3, 4 D01/D07/D12/D20

**Files:** `libs/ragcommon/schemas.py`, `libs/ragcommon/config.py`, `libs/ragcommon/logging.py`, `tests/unit/test_schemas.py`, `tests/unit/test_config.py`

**Depends on:** T-P0-01

**Done when:**

```powershell
pytest -q tests/unit/test_schemas.py tests/unit/test_config.py
```

Expected:

```text
2 passed
```

Freeze P0 interface shapes for document jobs, query responses, citations, timings, usage, health, and structured-log configuration. Settings must load secrets only from environment and use safe defaults.

### T-P0-03  Pytest requirement marker and trace checker

**IDs:** R01-R13, D24, D25

**Reads:** PLAN §§0 rule 6, 2, 6 P0

**Files:** `tests/conftest.py`, `tools/trace_check.py`, `tests/test_trace_check.py`

**Depends on:** T-P0-01

**Done when:**

```powershell
python tools/trace_check.py
```

At this phase R01-R13 sub-criteria may be `MISSING`, but the command must exit 0 and report every sub-criterion in `ACCEPTANCE_R01-R13.md`.

Each test tagged with `@pytest.mark.req("Rxx.y")` must be discoverable and rejected with a clear error if the requirement ID is unknown.

### T-P0-04  P0/P1 acceptance criteria for R01-R13

**IDs:** R01-R13, D24, D25

**Reads:** PLAN §§2.1-2.3, 8.1, 10

**Files:** `docs/ACCEPTANCE_R01-R13.md`

**Depends on:** T-P0-03

**Done when:**

```powershell
python tools/trace_check.py
```

Expected: one line for every criterion; the status depends on whether a pytest marker exists. At P0, both statuses are valid:

```text
R01.a  MISSING
R02.b  COVERED
...
R09.b  COVERED
...
R13.b  MISSING
sub-criteria: 29
tagged tests: <count>
```

The file defines Given/When/Then sub-criteria for R01-R13. Acceptance criteria for P0/P1 infrastructure are precise now; later-phase criteria remain just coarse until P2/P1 work begins, unless P1 infrastructure makes a criterion testable here.

### T-P0-05  Secret and redaction baseline

**IDs:** R20, R26, D12, D20

**Reads:** PLAN §§4 D12/D20, 11 risks 11

**Files:** `.env.example`, `.gitignore`, `tools/redaction_check.py`, `tests/unit/test_redaction.py`, `.gitleaks.toml`, `.pre-commit-config.yaml`

**Depends on:** T-P0-01, T-P0-02

**Done when:**

```powershell
python tools/redaction_check.py --root . && pytest -q tests/unit/test_redaction.py
```

Expected:

```text
redaction: PASS
1 passed
```

No real key or secret may appear in tracked files or structured-log output.

### T-P0-06  Dataset manifest and fetch verification

**IDs:** R12, R30, D23

**Reads:** PLAN §§4 D23, 8.1

**Files:** `data/manifest.json`, `tools/fetch_dataset.py`, `tests/unit/test_manifest.py`

**Depends on:** T-P0-01

**Done when:**

```powershell
python tools/fetch_dataset.py --manifest data/manifest.json --verify-only
```

Expected:

```text
manifest: PASS
N PDF(s) verified
```

The manifest records each instructor-approved document URL, SHA-256, size, and document type. The no-network verifier may validate an already-fetched snapshot.

### T-P0-07  Dataset snapshot and fetch script

**IDs:** R12, R30, D23

**Reads:** PLAN §§4 D23, 8.1, 13 open item 1

**Files:** `data/manifest.json`, `tools/fetch_dataset.py`, `data/policies/.gitkeep`, `tests/integration/test_dataset_fetch.py`

**Depends on:** T-P0-06

**Done when:**

```powershell
python tools/fetch_dataset.py --manifest data/manifest.json && python tools/fetch_dataset.py --manifest data/manifest.json --verify-only
```

Expected:

```text
fetch: PASS
manifest: PASS
all hashes match
```

This task fetches only the confirmed/instructor-approved snapshot. Until the exact snapshot is confirmed, it must fail clearly rather than silently substituting another dataset.

### T-P0-08  Structured logging baseline

**IDs:** R26, D12

**Reads:** PLAN §§4 D12, 2.5 R26

**Files:** `libs/ragcommon/logging.py`, `tests/unit/test_logging.py`

**Depends on:** T-P0-02, T-P0-05

**Done when:**

```powershell
pytest -q tests/unit/test_logging.py
```

Expected:

```text
1 passed
```

Logs must be JSON, include timestamp/service/request ID where available, include durations/errors without credentials, and leave raw query text disabled by default.

### T-P0-09  Evaluation question draft scaffold

**IDs:** R30, R31, R32

**Reads:** PLAN §§8.1-8.3

**Files:** `eval/dataset/questions.jsonl`, `eval/dataset/dev_questions.jsonl`, `eval/validate_dataset.py`, `tests/unit/test_eval_dataset.py`

**Depends on:** T-P0-06

**Done when:**

```powershell
python eval/validate_dataset.py --dataset eval/dataset/questions.jsonl --dev eval/dataset/dev_questions.jsonl
```

Expected:

```text
dataset: PASS
50 questions
10 dev questions
categories: PASS
```

P0 creates the schema, category placeholders, human-review fields, and dev/test split. Reference-answer verification and final completeness are P8 work.

### T-P0-10  P0 green milestone

**IDs:** R12, R20, R26, R30, D24, D25

**Reads:** PLAN §6 P0 exit criteria

**Files:** `Makefile`, `pyproject.toml`, `tests/`, `tools/`, `docs/ACCEPTANCE_R01-R13.md`

**Depends on:** T-P0-03 through T-P0-09

**Done when:**

```powershell
make lint test && python tools/trace_check.py && python tools/fetch_dataset.py --manifest data/manifest.json --verify-only
```

Expected:

```text
All checks pass; trace_check exits 0 and lists all 29 R01-R13 sub-criteria.
The dataset verifier reports 5 PDF(s) verified.
```

Stop here if the P0 command is not green; P1 may not be started.

## P1 - Data Platform

### T-P1-01  S1 - Qdrant cluster spike

**IDs:** R16, R38, D04

**Reads:** PLAN §§4.1 D04, 6.1 S1, 11 risks 3/9

**Files:** `deploy/compose/data.yml`, `tools/spikes/qdrant_cluster_check.py`, `reports/spikes/S1.md`

**Depends on:** T-P0-10

**Done when:**

```powershell
docker compose -f deploy/compose/data.yml up -d qdrant-node1 qdrant-node2 qdrant-node3
python tools/spikes/qdrant_cluster_check.py
docker stop insurance-rag-qdrant-node2
python tools/spikes/qdrant_cluster_check.py --expect-node-loss
docker start insurance-rag-qdrant-node2
```

Expected:

```text
peers: 3
shards: 3
replication_factor: 2
node-loss query: PASS
RAM footprint: <measured>
```

Write `reports/spikes/S1.md` with host specs, RAM, cluster peer/shard state, node-loss timeline, and verdict. If D04 fails, add an ADR before proceeding instead of silently changing cluster settings.

### T-P1-02  Data-plane Compose network and volumes

**IDs:** R14, R16, R21, D09, D10

**Reads:** PLAN §§3.4, 4 D09/D10

**Files:** `deploy/compose/data.yml`, `deploy/compose/.env.example`

**Depends on:** T-P1-01

**Done when:**

```powershell
docker compose -f deploy/compose/data.yml config
docker compose -f deploy/compose/data.yml up -d
docker compose -f deploy/compose/data.yml ps
```

Expected:

```text
config: PASS
all declared data services: running/healthy
```

Create only the data-plane services and persistent named volumes needed here: Qdrant nodes, Postgres, RabbitMQ, and Redis. Segment network access according to PLAN §3.4.

### T-P1-03  Qdrant collection, alias, and shard initialization

**IDs:** R03, R16, D04, D16

**Reads:** PLAN §§3.3, 4 D04/D16

**Files:** `services/qdrant-init/Dockerfile`, `services/qdrant-init/main.py`, `deploy/compose/data.yml`, `tests/integration/test_qdrant_cluster.py`

**Depends on:** T-P1-01

**Done when:**

```powershell
docker compose -f deploy/compose/data.yml run --rm qdrant-init
pytest -q tests/integration/test_qdrant_cluster.py
```

Expected:

```text
collection: PASS
alias policies_live: PASS
shards: 3
replicas: 2
```

Reserve the named `dense` vector and `sparse` payload/vector slot, configure HNSW `m=16` / `ef_construct=128`, and initialize the live collection/alias contract.

### T-P1-04  Postgres registry schema

**IDs:** R05, D09, D15, D16

**Reads:** PLAN §§3.3, 4 D09/D15/D16

**Files:** `services/postgres/init/001_registry.sql`, `deploy/compose/data.yml`, `tests/integration/test_registry.py`

**Depends on:** T-P1-02

**Done when:**

```powershell
docker compose -f deploy/compose/data.yml up -d postgres
pytest -q tests/integration/test_registry.py
```

Expected:

```text
atomic SHA-256 claim: PASS
duplicate claim: PASS
document-version schema: PASS
1 row per claim: PASS
```

Registry fields support SHA-256 dedup, `doc_key`, `doc_version`, status, active supersession, and ingestion failure reasons.

### T-P1-05  RabbitMQ queue, retry, and DLQ setup

**IDs:** R06, R17, D07

**Reads:** PLAN §§3.3, 4 D07

**Files:** `deploy/compose/data.yml`, `deploy/rabbitmq/definitions.json`, `deploy/rabbitmq/rabbitmq.conf`, `tests/integration/test_ingestion_queue.py`

**Depends on:** T-P1-02

**Done when:**

```powershell
docker compose -f deploy/compose/data.yml up -d rabbitmq
pytest -q tests/integration/test_ingestion_queue.py
```

Expected:

```text
job queue: PASS
retry queue: PASS
DLQ: PASS
```

Configure bounded redelivery and a dead-letter route; permanent vs transient failure behavior is implemented in P3, but queue semantics are proven here.

### T-P1-06  Qdrant persistence and restart test

**IDs:** R16, R38

**Reads:** PLAN §§4 D04, 10 F2

**Files:** `tools/spikes/qdrant_persistence_check.py`, `tests/integration/test_qdrant_cluster.py`, `reports/spikes/S1.md`

**Depends on:** T-P1-03

**Done when:**

```powershell
python tools/spikes/qdrant_persistence_check.py
```

Expected:

```text
before restart: 1 point
after restart: 1 point
cluster peers: 3
persistence: PASS
```

Write and read a probe point, restart the cluster, verify it remains readable, and record measured disk usage in the S1 spike report.

### T-P1-07  P1 data-platform milestone

**IDs:** R03, R05, R16, R17, D04, D07, D09

**Reads:** PLAN §6 P1 exit criteria

**Files:** `deploy/compose/data.yml`, `services/qdrant-init/`, `services/postgres/init/`, `deploy/rabbitmq/`, `tests/integration/`, `reports/spikes/S1.md`

**Depends on:** T-P1-02 through T-P1-06

**Done when:**

```powershell
docker compose -f deploy/compose/data.yml config
docker compose -f deploy/compose/data.yml up -d
pytest -q tests/integration/test_registry.py tests/integration/test_ingestion_queue.py tests/integration/test_qdrant_cluster.py
make lint test
```

Expected:

```text
cluster peers: 3
all shards have replication_factor: 2
registry: PASS
queues: PASS
lint/test: PASS
```

Stop and replace D04 through an ADR if S1 did not prove the 3-node design. Do not proceed to P2/P3 until this milestone is green.

## P2 - Embedding Service

### T-P2-01  Embedding service config, schemas, and FastEmbed wrapper

**IDs:** R02, R14, R18, R26, D01, D02, D12

**Reads:** PLAN §§3.1, 4 D01/D02/D12, `ACCEPTANCE_R01-R13.md` R02.b

**Files:** `services/embedding/__init__.py`, `services/embedding/config.py`, `services/embedding/schemas.py`, `services/embedding/model.py`

**Depends on:** T-P0-08

**Done when:**

```powershell
pytest -q tests/unit/test_embedding_service.py -k "config or schema or model"
```

Expected:

```text
unit tests for embedding config, validation schemas, and model wrapper: PASS
```

Configure `BAAI/bge-small-en-v1.5` (384-d, cosine, L2-normalized), query-only instruction prefix, document mode without prefix, and deployment-mode settings (`embedding` vs `embedding-batch`).

### T-P2-02  Embedding FastAPI app, endpoints, logging, and error handling

**IDs:** R02, R11, R14, R17, R19, R26, D01, D02, D12

**Reads:** PLAN §§3.1, 3.2, 4 D01/D02/D12, 6 P2

**Files:** `services/embedding/main.py`, `tests/unit/test_embedding_service.py`

**Depends on:** T-P2-01

**Done when:**

```powershell
pytest -q tests/unit/test_embedding_service.py
```

Expected:

```text
all embedding unit tests: PASS
```

Expose `GET /health` (readiness-gated on model startup/warm-up) and `POST /embed` (`query` and `document` modes, batch support, validation for empty/blank/oversized inputs, `X-Request-ID` propagation, structured JSON logs with `LOG_QUERY_TEXT=false` by default).

### T-P2-03  Embedding container image with baked model

**IDs:** R14, R18, D01, D02

**Reads:** PLAN §§3.1, 4 D01/D02

**Files:** `services/embedding/Dockerfile`

**Depends on:** T-P2-02

**Done when:**

```powershell
docker build -f services/embedding/Dockerfile -t insurance-rag-embedding:local .
```

Expected:

```text
image builds with BAAI/bge-small-en-v1.5 pre-baked into FASTEMBED_CACHE_PATH and runs 1 uvicorn worker
```

### T-P2-04  P2 real-model verification and milestone

**IDs:** R02, R14, R18, D02

**Reads:** PLAN §6 P2 exit criteria, `ACCEPTANCE_R01-R13.md` R02.b

**Files:** `tests/integration/test_embedding_model.py`, `pyproject.toml`

**Depends on:** T-P2-02

**Done when:**

```powershell
make lint
pytest -q tests/unit/test_embedding_service.py
RUN_REAL_MODEL_TESTS=1 pytest -q -m integration tests/integration/test_embedding_model.py
```

Expected:

```text
ruff: PASS
unit tests: PASS
R02.b real-model 384-d normalized query/document tests: PASS
```
