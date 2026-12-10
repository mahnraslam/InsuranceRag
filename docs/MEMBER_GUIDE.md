# Team Member Guide

This guide explains how to set up the project, choose a task, implement it, verify it, and submit the work. Use this repository in this order:

1. Read `docs/PLAN.md`.
2. Read `docs/ACCEPTANCE_R01-R13.md`.
3. Read `docs/IMPLEMENTATION.md` for P0/P1 tasks or `docs/IMPLEMENTATION_P2-P12.md` for P2-P12 tasks.
4. Implement only the task assigned to you.
5. Run that task's tagged test red, implement, run green, run trace checks, and commit.

## 1. One-time setup

Open PowerShell in the repository root.

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip install -r requirements-dev.txt
Copy-Item .env.example .env
```

Fill only the variables needed for local work in `.env`. Never paste a real key into a committed file, task output, report, or chat log.

Docker Desktop must be running for P1, Qdrant, Postgres, RabbitMQ, Redis, and integration tasks.

```powershell
docker version
docker compose version
```

If package installation is blocked by your network or company policy, use the Python environment approved by your organization. Do not commit downloaded packages or `.venv`.

## 2. Repository map

- `docs/PLAN.md`: requirements, architecture, decisions, risks, and phases.
- `docs/ACCEPTANCE_R01-R13.md`: testable R01-R13 sub-criteria.
- `docs/IMPLEMENTATION.md`: P0/P1 tasks and their dependencies.
- `docs/IMPLEMENTATION_P2-P12.md`: P2-P12 tasks, with detail refined at phase gates.
- `libs/ragcommon/`: shared schemas, configuration, and logging.
- `services/`: deployable service implementations.
- `deploy/compose/`: Docker Compose configurations.
- `deploy/rabbitmq/`: RabbitMQ queue and DLQ definitions.
- `tests/unit/`: fast component tests.
- `tests/integration/`: service and infrastructure tests.
- `tools/`: trace, secret, dataset, and spike utilities.
- `eval/dataset/`: evaluation question files.
- `eval/validate_dataset.py`: evaluation dataset structure check.
- `reports/spikes/`: spike evidence. Reports are intentionally not committed until there is measured evidence.

### File and folder purpose index

Do not treat `.venv/`, `.pytest_cache/`, `.ruff_cache/`, `__pycache__/`, `.env`, and downloaded runtime data as source files. They are local generated files and must not be committed.

#### Root files

| File | Purpose |
|---|---|
| `README.md` | Public project overview, setup summary, run instructions, and link to this guide. |
| `Makefile` | Thin wrappers for lint and test commands. Windows users may run the equivalent Python commands directly. |
| `pyproject.toml` | Python project metadata, pytest settings, requirement marker registration, Ruff configuration, and package discovery. |
| `requirements.txt` | Runtime dependencies for the application and shared platform code. |
| `requirements-dev.txt` | Development dependencies for tests and linting. |
| `.env.example` | Safe template of environment variables; copy it to `.env` and fill it locally. |
| `.env` | Local secrets and environment settings. It is ignored and must never be committed or logged. |
| `.gitignore` | Excludes secrets, virtual environments, caches, local vector data, reports, and result directories from Git. |
| `.gitleaks.toml` | Gitleaks allowlist/configuration for secret scanning. |
| `.pre-commit-config.yaml` | Local pre-commit hooks for Ruff and repository redaction checks. |

#### Documentation

| File or folder | Purpose |
|---|---|
| `docs/PLAN.md` | Chain-of-authority plan: requirements, architecture, decisions, phases, risks, targets, and workstreams. |
| `docs/ACCEPTANCE_R01-R13.md` | Given/When/Then sub-criteria for R01-R13. Tests use these exact sub-criterion IDs. |
| `docs/IMPLEMENTATION.md` | Ordered implementation tasks for P0 and P1, including IDs, files, dependencies, and runnable completion checks. |
| `docs/IMPLEMENTATION_P2-P12.md` | P2-P12 implementation tasks, dependencies, pass criteria, and phase-gate refinement. |
| `docs/MEMBER_GUIDE.md` | Team setup, architecture, task workflow, Docker commands, commit rules, and completion criteria. |
| `docs/adr/` | Future architecture decision records used only when a provisional or locked decision is formally changed. |

#### Shared library

| File | Purpose |
|---|---|
| `libs/ragcommon/__init__.py` | Marks `ragcommon` as the shared package for schemas and runtime helpers. |
| `libs/ragcommon/config.py` | Loads environment settings for API keys, models, Qdrant, Postgres, RabbitMQ, and log behavior. |
| `libs/ragcommon/schemas.py` | Shared data contracts: health, citations, timings, usage, query responses, document jobs, and serialization. |
| `libs/ragcommon/logging.py` | JSON-friendly structured logging and secret/redaction helpers. |

All services import these files instead of duplicating API models or configuration behavior.

#### Data and evaluation

| File or folder | Purpose |
|---|---|
| `data/manifest.json` | Instructor-approved dataset inventory with URL, SHA-256, size, document type, and snapshot status. |
| `data/policies/.gitkeep` | Keeps the policy-file destination in Git until actual PDFs are populated. |
| `eval/dataset/questions.jsonl` | 50-question evaluation dataset scaffold, organized by required category. |
| `eval/dataset/dev_questions.jsonl` | 10 separate development questions used for threshold and prompt tuning. |
| `eval/validate_dataset.py` | Validates dataset shape, category counts, and the required 50-question/10-dev split. |
| `eval/results/` | Future committed evaluation summaries and experiment measurements. It is ignored until explicit evidence is ready. |

Dataset question records must be human-verified before P8. Placeholder answers must not be treated as final test answers.

#### Infrastructure and services

| File or folder | Purpose |
|---|---|
| `deploy/compose/data.yml` | Docker Compose data plane for Qdrant, Postgres, RabbitMQ, Redis, volumes, networks, and Qdrant initialization. |
| `deploy/compose/.env.example` | Compose-specific safe environment template. |
| `deploy/rabbitmq/rabbitmq.conf` | Loads RabbitMQ definitions from a mounted file. |
| `deploy/rabbitmq/definitions.json` | Declares the ingestion job, retry, and DLQ queues plus RabbitMQ permissions. |
| `services/postgres/init/001_registry.sql` | Creates Postgres document registry fields for SHA-256 dedup, versions, active state, status, and failures. |
| `services/qdrant-init/Dockerfile` | Builds the one-shot Qdrant collection and alias initializer. |
| `services/qdrant-init/main.py` | Creates the default collection, named `dense` vector, shard/replication settings, HNSW configuration, and live alias. |

More service folders are added when later tasks implement them. Every deployable service should contain only code and configuration owned by that service.

#### Tools

| File or folder | Purpose |
|---|---|
| `tools/trace_check.py` | Reads R01-R13 sub-criteria and tagged pytest markers, then reports covered or missing requirements. |
| `tools/redaction_check.py` | Scans tracked work for recognizable API-key and credential patterns. |
| `tools/fetch_dataset.py` | Fetches the approved dataset snapshot and verifies every PDF against the manifest SHA-256. |
| `tools/spikes/qdrant_cluster_check.py` | Checks Qdrant peer count and query availability before and during node loss. |
| `tools/spikes/qdrant_persistence_check.py` | Writes a probe point, restarts Qdrant, and proves persistence. |

#### Tests

| File or folder | Purpose |
|---|---|
| `tests/conftest.py` | Registers pytest markers and rejects requirement IDs that are not in the R01-R13 acceptance file. |
| `tests/test_trace_check.py` | Tests that the trace checker parses and reports R01-R13 sub-criteria. |
| `tests/unit/test_schemas.py` | Tests shared response and citation serialization. |
| `tests/unit/test_config.py` | Tests environment loading and safe configuration defaults. |
| `tests/unit/test_logging.py` | Tests secret redaction and structured logging behavior. |
| `tests/unit/test_redaction.py` | Tests the repository redaction scanner's normal behavior. |
| `tests/unit/test_manifest.py` | Tests the dataset manifest schema. |
| `tests/unit/test_eval_dataset.py` | Tests required evaluation record fields. |
| `tests/integration/test_registry.py` | Tests that the Postgres schema supports deduplication and versioning. |
| `tests/integration/test_ingestion_queue.py` | Tests that RabbitMQ declares job, retry, and DLQ queues. |
| `tests/integration/test_qdrant_cluster.py` | Tests the three-node, persistent-volume cluster definition. |
| `tests/integration/test_dataset_fetch.py` | Tests that the dataset manifest is explicit and structurally present. |

#### Reports and generated evidence

| File or folder | Purpose |
|---|---|
| `reports/spikes/S1.md` | Required record of the Qdrant cluster spike: setup, measurements, node-loss result, RAM/disk footprint, and verdict. |
| `reports/reliability/` | Future fault-injection reports F1-F7. |
| `loadtest/results/` | Future Locust measurements and scaling evidence. |
| `eval/results/` | Future evaluation summaries and experiment tables. |

The legacy terminal demo files previously named `main.py` and `data/demo_policy.txt` are absent from the current worktree. Do not assume they are part of the P0/P1 implementation unless a task explicitly restores or migrates them.

## 3. Architecture overview

The system is divided into **offline ingestion**, **online query**, **data**, and **observability** workloads. Services are independently deployable and scalable.

```mermaid
flowchart LR
    subgraph Offline["Offline ingestion"]
        Operator[Operator or bulk script] -->|POST /v1/documents| IngestionAPI[ingestion-api]
        IngestionAPI <--> Postgres[(Postgres registry)]
        IngestionAPI -->|Save raw file| RawDocs[(raw_docs volume)]
        IngestionAPI -->|Job message| RabbitMQ[[RabbitMQ]]
        RabbitMQ --> Workers[ingestion-worker replicas]
        Workers <--> Postgres
        Workers --> BatchEmbedding[embedding-batch replicas]
    end

    subgraph Online["Online query"]
        Client[API client] --> Traefik[Traefik load balancer]
        Traefik --> Gateway[gateway replicas]
        Gateway --> Retrieval[retrieval replicas]
        Retrieval --> Embedding[embedding replicas]
        Retrieval --> Qdrant[(Qdrant cluster)]
        Gateway --> Generation[generation replicas]
        Generation --> LLM[OpenAI-compatible LLM or mock-LLM]
    end

    BatchEmbedding --> Qdrant

    subgraph Observability["Observability"]
        Services[Application containers] --> Alloy[Alloy log shipper]
        Services --> Prometheus[Prometheus]
        Alloy --> Loki[Loki]
        cAdvisor[cAdvisor] --> Prometheus
        Prometheus --> Grafana[Grafana]
        Loki --> Grafana
        Prometheus --> Alertmanager[Alertmanager]
    end
```

### Offline ingestion path

An operator sends a PDF to `ingestion-api`. The API calculates the SHA-256 content hash and claims the document atomically in Postgres, preventing concurrent or retried uploads from creating duplicate registry records. The raw file is stored in the `raw_docs` volume, and a job is published to RabbitMQ.

An `ingestion-worker` receives the job and:

1. parses the PDF;
2. cleans text and removes or handles unusable pages;
3. detects sections;
4. chunks text without crossing section boundaries;
5. adds document title and section context;
6. calls `embedding-batch`;
7. writes deterministic point IDs and metadata to Qdrant;
8. marks the document indexed in Postgres;
9. supersedes older versions and acknowledges the RabbitMQ job.

Permanent errors become `failed` document statuses and are logged. Transient errors are retried, then sent to the DLQ after the retry limit.

### Online query path

The public request flows through this route:

```text
Client
  -> Traefik
  -> gateway
  -> retrieval
  -> embedding
  -> Qdrant
  -> generation
  -> LLM
  -> gateway
  -> Client
```

The gateway owns orchestration and authentication. It creates or accepts a request ID, checks backpressure, calls retrieval, and applies the first abstention gate. The retrieval service asks an embedding replica for a query vector, searches active Qdrant chunks, and builds candidate context.

The gateway calls generation only when retrieved context is sufficiently relevant. Generation builds a numbered prompt and sends it to the OpenAI-compatible LLM or mock-LLM. It also parses citations and enforces the second abstention gate: responses marked unanswerable or lacking a valid citation become abstentions.

The response contains the answer, citations, usage, per-stage timings, and request ID.

### Data platform

- Qdrant has three nodes, three shards, and replication factor two.
- Dense search uses the named `dense` vector; the named sparse vector is reserved for future hybrid search and uses Qdrant's IDF modifier.
- The `policies_live` alias points to the active collection. Reindexing can prepare a replacement collection and switch aliases atomically.
- Postgres is the ingestion registry. It stores deduplication hashes, document versions, status, and failure details.
- RabbitMQ carries ingestion jobs and provides retry and DLQ queues.
- Redis is reserved for optional caching.
- Raw PDFs use the shared `raw_docs` volume.

The online and offline pipelines share Qdrant but use separate embedding services. Batch embedding serves ingestion; online embedding serves query retrieval. This prevents ingestion CPU work from exhausting the online query tier.

### Service and network boundaries

Docker Compose separates workloads into networks:

- `rag_app`: public-facing and application services;
- `rag_data`: Qdrant, Postgres, RabbitMQ, and Redis;
- `rag_obs`: Prometheus, Grafana, Loki, Alloy, cAdvisor, and related monitoring services.

Only Traefik and, for the live demo, Grafana publish externally. Internal services communicate by Docker DNS and service name. Traefik load-balances public replicas, while the shared resilient client handles replica failover inside service tiers.

### Observability

Prometheus collects application metrics and container CPU/memory metrics. Grafana provides provisioned dashboards and alerts. Alloy ships JSON logs to Loki.

Logs are structured and contain:

- timestamp;
- service name;
- request ID;
- stage duration;
- error details;
- retrieved document IDs;
- LLM failure details.

Credentials and raw query text are not logged by default.

### Critical design decisions

- Python 3.12 and FastAPI/Docker replicas provide independent service scaling.
- BGE-small-en-v1.5 produces 384-dimensional normalized vectors.
- Chunk sizes are limited to 256 or 512 tokens.
- RabbitMQ provides asynchronous ingestion with retries and a DLQ.
- Traefik provides public load balancing.
- Gateway orchestration keeps service call chains shallow.
- The Qdrant live alias supports atomic blue/green-style reindexing.
- Two abstention gates reduce LLM cost and prevent unsupported answers.
- Mock-LLM runs are kept separate from real provider measurements.

For exact locked decisions and rationales, read `docs/PLAN.md` section 4 and provisional decisions in section 4.1.

## 4. Select work

Open `docs/IMPLEMENTATION.md` and choose a task whose dependencies are complete. P0 tasks come first. P1 begins only after the P0 milestone is green.

Before editing:

1. State the task ID in a branch name:

```powershell
git switch -c task/T-P0-03
```

2. Read every requirement and decision ID listed under the task.
3. Read the files assigned to that task.
4. Check whether another member has changed them.
5. Do not edit files owned by a task you are not assigned.

Task files may conflict if they list the same files. Coordinate in the team chat and merge only after rebasing.

## 5. Implement using red-green-trace

For every testable task:

1. Add or update the tagged test first.
2. Run the smallest relevant test and confirm it fails.
3. Implement only the behavior required by that task.
4. Run the test and confirm it passes.
5. Run `tools/trace_check.py`.
6. Run the repository lint/test commands.
7. Commit the evidence and code together.

Example:

```powershell
python -m pytest -q tests/unit/test_config.py
python -m ruff check .
python -m pytest -q
python tools/trace_check.py
```

Tag requirement tests on the test function or class:

```python
import pytest


@pytest.mark.req("R09.b")
def test_citation_contains_source_metadata():
    ...
```

The marker ID must exist in `docs/ACCEPTANCE_R01-R13.md`. Unknown IDs cause collection to fail.

## 6. P0 workflow

P0 is complete only when these commands pass:

```powershell
python -m ruff check .
python -m pytest -q
python tools/trace_check.py
python tools/fetch_dataset.py --manifest data/manifest.json --verify-only
python eval/validate_dataset.py --dataset eval/dataset/questions.jsonl --dev eval/dataset/dev_questions.jsonl
```

On Windows where `make` is unavailable, run the equivalent Python commands above. Do not report P0 complete if only `make lint test` works on one member's machine.

Dataset status:

- The UBL policy-wording PDFs listed in `data/manifest.json` are downloaded to `data/policies/`.
- The manifest currently records five product lines and SHA-256 hashes.
- Before relying on it for instructor grading, confirm that this exact UBL snapshot was approved.

## 7. P1 workflow

P1 starts with `T-P1-01`, S1. Do not build Qdrant-dependent P1 work until S1 has a recorded result.

Start the data stack:

```powershell
docker compose -p insurance-rag-dev -f deploy/compose/data.yml config
docker compose -p insurance-rag-dev -f deploy/compose/data.yml up -d
docker compose -p insurance-rag-dev -f deploy/compose/data.yml ps
```

Run the Qdrant spike:

```powershell
docker compose -p insurance-rag-dev -f deploy/compose/data.yml up -d qdrant-node1 qdrant-node2 qdrant-node3
python tools/spikes/qdrant_cluster_check.py
docker compose -p insurance-rag-dev -f deploy/compose/data.yml stop qdrant-node2
python tools/spikes/qdrant_cluster_check.py --expect-node-loss
docker compose -p insurance-rag-dev -f deploy/compose/data.yml start qdrant-node2
```

Record host specs, RAM, peer count, shard count, replication factor, node-loss timeline, and verdict in `reports/spikes/S1.md`.

If D04 fails:

1. Do not silently change cluster settings.
2. Stop the P1 work.
3. Add `docs/adr/NNN-title.md`.
4. Update the relevant plan and task text.
5. Implement the approved replacement.

P1 tests:

```powershell
docker compose -p insurance-rag-dev -f deploy/compose/data.yml run --rm qdrant-init
python -m pytest -q tests/integration/test_registry.py
python -m pytest -q tests/integration/test_ingestion_queue.py
python -m pytest -q tests/integration/test_qdrant_cluster.py
```

Stop the stack when finished:

```powershell
docker compose -p insurance-rag-dev -f deploy/compose/data.yml down
```

Use `down -v` only when intentionally deleting local test data; this removes persistent volumes. The project name isolates the data stack from other Compose projects.

## 8. P3 offline ingestion workflow

The root `docker-compose.yml` includes the data services and adds the embedding
and ingestion tiers. Keep the ingestion API private by default. For local bulk
uploads, set a non-empty `API_KEY` in the root `.env` and opt into the loopback
port override:

```powershell
docker compose -f docker-compose.yml -f deploy/compose/dev.yml up -d --build --scale ingestion-worker=2
docker compose -f docker-compose.yml -f deploy/compose/dev.yml ps
python tools/ingest_bulk.py --manifest data/manifest.json --api http://localhost:8000
python tools/reindex.py --chunk-size 512 --overlap 10 --dry-run
```

`ingest_bulk.py` verifies manifest hashes before uploading and writes
`reports/ingestion/inventory.md` after the documents reach a terminal status.
The host-side API port override supports one API replica; scale the API only
when it is behind an internal load balancer. To run the destructive-free
reindex build (which creates a new collection and atomically swaps
`policies_live`), execute it in a container that has the shared raw-doc volume:

```powershell
docker compose exec ingestion-worker python tools/reindex.py --chunk-size 512 --overlap 10
```

Do not delete the previous Qdrant collection after an alias swap.

## 9. Commit and handoff

Before committing:

```powershell
python -m ruff check .
python -m pytest -q
python tools/redaction_check.py --root .
git --no-pager diff --stat
git --no-pager diff
```

Never commit `.env`, real keys, reports containing secrets, local virtual environments, or downloaded Qdrant data.

Commit format:

```text
T-P0-03: add requirement marker and trace checker

Co-authored-by: Copilot <223556219+Copilot@users.noreply.github.com>
```

The trailer is required for AI-assisted implementation commits.

Push and open a pull request. The PR description must include:

- Task ID
- Requirement/decision IDs
- What changed
- Tests run and exact results
- Remaining blocker
- Docker or manual steps needed by the reviewer

## 9. Definition of a completed task

A task is complete only if all of these are true:

- Every listed requirement or decision ID was considered.
- No files outside the task's scope changed unexpectedly.
- The test is tagged with the correct `@pytest.mark.req(...)` marker.
- The task's exact `Done when` command passes.
- `ruff` passes.
- The full test suite passes.
- `trace_check.py` is run and its result is recorded.
- The relevant evidence file is committed.
- No secret or credential appears in source or logs.
- The task's dependent member can start work from the committed result.

## 10. When to stop and ask

Stop and ask the team lead instead of improvising if:

- the dataset snapshot is not confirmed;
- a provisional decision fails its spike;
- a plan or acceptance rule contradicts reality;
- you need a secret or provider key;
- an assigned task has a missing dependency;
- Docker memory or disk limits prevent a required test;
- you discover unrelated code that must be changed.

For spec changes, the required chain is:

```text
ADR -> PLAN -> ACCEPTANCE -> IMPLEMENTATION -> code + tests
```
