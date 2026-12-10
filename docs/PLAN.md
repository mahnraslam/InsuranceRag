# PLAN.md — Insurance Policy RAG with RAGOps

> Spec-driven plan for **MLOps Assignment 03: Building a Scalable RAG System with RAGOps**.
> Companion files: [`ACCEPTANCE_R01-R13.md`](./ACCEPTANCE_R01-R13.md) (testable sub-criteria), [`IMPLEMENTATION.md`](./IMPLEMENTATION.md) (P0/P1 tasks), [`IMPLEMENTATION_P2-P12.md`](./IMPLEMENTATION_P2-P12.md) (remaining phase tasks).
> Chain of authority: **Assignment → PLAN.md → ACCEPTANCE → IMPLEMENTATION*.md → code + tests.**

Status: `DRAFT v2` · Decisions in §4 are **LOCKED** unless listed as **PROVISIONAL** in §4.1. Change a locked decision only through an ADR (§0).

---

## 0. How this plan is used

1. **Every task cites requirement IDs** (`R01`…`R48`, `B1`…`B7`). A task with no ID is out of scope.
2. **Every requirement has a verification** (unit `U`, integration `I`, fault `F`, load `L`, eval `E`, manual artifact `M`). A requirement is "done" only when its verification passes and the evidence is committed under `reports/`.
3. **Locked decisions are not re-litigated.** To change one: add `docs/adr/NNN-title.md` (context, decision, consequences), then update §4 here and any affected task in `IMPLEMENTATION.md`.
4. **No fabricated numbers.** The table in assignment §7.2 is illustrative. Every figure in the report comes from a committed measurement artifact (`eval/results/`, `loadtest/results/`, `reports/reliability/`).
5. **Order of work follows §6.** Anything that blocks a later phase (Qdrant cluster, shared library, evaluation dataset) starts first.
6. **Requirements are verified through sub-criteria.** For R01–R13, `ACCEPTANCE_R01-R13.md` defines Given/When/Then sub-criteria (`R10.a`, `R10.b`, …). Each test carries `@pytest.mark.req("R10.a")`; `tools/trace_check.py` reports each sub-criterion as covered / partial / missing (D24). Acceptance criteria for a phase are written **before** that phase starts (D25); later requirements stay coarse until their phase is next.
7. **Provisional decisions have a spike gate.** The decisions in §4.1 are risky or unproven; each is confirmed by a time-boxed spike (§6.1) before dependent work builds on it. A failed spike produces an ADR and a fallback, not a silent workaround.
8. **When reality contradicts the spec, fix the spec first:** ADR → PLAN → ACCEPTANCE → IMPLEMENTATION → code. Never patch code silently.

Status legend used in checklists: `[ ]` todo · `[~]` in progress · `[x]` done and verified.

---

## 1. Goals and non-goals

**Goals** — a production-minded RAG system for insurance policy Q&A that demonstrably has: independent scaling per service, containerized one-command deployment, metrics + dashboards + centralized logs + alerts, automated quality evaluation, load/scalability measurements, and fault-tolerance evidence. The grading focus is *engineering decisions and experimentally demonstrated reliability, scalability, observability and quality* (assignment §12), not UI.

**Non-goals** — polished chat UI (Swagger `/docs` plus a tiny CLI is enough), fine-tuning, multilingual support, Kubernetes (bonus only), auth beyond a static API key.

---

## 2. Requirements and traceability

Verification key: **U** unit · **I** integration · **F** fault script · **L** load run · **E** eval run · **M** manual artifact/inspection.

> R01–R13 are verified through the sub-criteria in `ACCEPTANCE_R01-R13.md`; a row below is done only when all of its sub-criteria pass.

### 2.1 Offline pipeline (assignment §3.1)

| ID | Requirement | Phase | Verified by |
|---|---|---|---|
| R01 | Load/parse PDFs; clean and preprocess text | P3 | U (parser/cleaner), I (sample PDFs) |
| R02 | Chunk documents; embed with an open-source model | P2, P3 | U (chunker), I |
| R03 | Store vectors + metadata (doc ID, page, section) in Qdrant | P1, P3 | I (payload assertions) |
| R04 | Index new documents without interrupting online pipeline | P3, P7 | F4/L (load during ingestion) |
| R05 | Prevent duplicate indexing | P3 | F5, U |
| R06 | Handle and log ingestion failures | P3 | F4 |

### 2.2 Online pipeline (assignment §3.2)

| ID | Requirement | Phase | Verified by |
|---|---|---|---|
| R07 | REST API receives query; query converted to embedding | P4 | I |
| R08 | Retrieve chunks from Qdrant; build prompt from context | P4 | U, I |
| R09 | LLM answer with references to source documents | P4 | I, E |
| R10 | Abstain when information is insufficient | P4, P8 | F7, E (abstention metrics) |
| R11 | Record processing time, errors, retrieval statistics | P5 | M (dashboards), U (metric presence) |

### 2.3 Dataset (assignment §4)

| ID | Requirement | Phase | Verified by |
|---|---|---|---|
| R12 | Insurance QA covering coverage, exclusions, eligibility, claims; same instructor-approved snapshot | P0 | M (manifest + hashes) |
| R13 | The 10 sample queries (§4.1) behave correctly, incl. spacecraft and Bitcoin abstentions | P4, P8 | I (smoke), E |

### 2.4 Containerization and scalability (assignment §5)

| ID | Requirement | Phase | Verified by |
|---|---|---|---|
| R14 | Each component independently containerized, deployable, scalable (ingestion, embedding, Qdrant, retrieval, generation, gateway, monitoring, evaluation) | P1–P6, P8 | I (`up --scale`) |
| R15 | Horizontal scaling and load balancing across replicas | P6 | I, L |
| R16 | Persistent Qdrant storage; sharding + replication | P1 | I, F2 |
| R17 | Service communication via REST or queue | P3, P4 | I |
| R18 | Offline/online workload separation; online available during ingestion | P3, P7 | L + F |
| R19 | Health checks, timeouts, bounded retries, graceful failure | P4, P6, P7 | F1–F3, F6 |
| R20 | Secure API key management (env/secrets) | P0, P6 | M (gitleaks, redaction test) |
| R21 | Whole system via Docker Compose (`docker compose up --build -d`) | P6, P11 | M (clean-clone run) |

### 2.5 Monitoring and logging (assignment §6)

| ID | Requirement | Phase | Verified by |
|---|---|---|---|
| R22 | Prometheus metrics: throughput, e2e latency, P50/P95/P99, per-stage latency, error rate, CPU/mem, tokens, ingestion throughput, Qdrant stats, LLM cost | P5 | M (dashboard checklist §5 of IMPLEMENTATION) |
| R23 | Grafana dashboards (provisioned as code) | P5 | M |
| R24 | Loki centralized logs | P5 | M (LogQL by request_id) |
| R25 | Ingestion, embedding, retrieval, generation all instrumented | P5 | U/M |
| R26 | Structured logs: timestamp, service, request ID, durations, errors, retrieved doc IDs, LLM failures; no credentials | P0, P5 | U (redaction), M |
| R27 | ≥3 alerts: high latency, high error rate, service unavailable | P5 | F (trigger each) |
| R28 | *(optional)* OpenTelemetry + Tempo tracing | P12 | — |

### 2.6 Evaluation (assignment §7)

| ID | Requirement | Phase | Verified by |
|---|---|---|---|
| R29 | Automated Ragas (or equivalent): Answer Relevancy, Faithfulness, Context Precision, Context Recall, Answer Correctness; latency from instrumentation | P8 | E |
| R30 | ≥50 questions with verified reference answers + source refs, with the §7.1 category minimums | P0→P8 | U (dataset validator) |
| R31 | Abstention evaluated separately for unanswerable and irrelevant | P8 | E |
| R32 | ≥3 experiment parameters; quality/latency/resource/cost trade-off discussion; real measured table | P9 | E |

### 2.7 Load testing and reliability (assignment §8–9)

| ID | Requirement | Phase | Verified by |
|---|---|---|---|
| R33 | Locust/k6: 1/2/4 replicas × {1,10,25,50,100} users | P10 | L |
| R34 | Report throughput, avg/P95 latency, error rate, CPU/mem, bottlenecks, scaling gains | P10 | L |
| R35 | Comparative graphs from actual measurements | P10 | M |
| R36 | Document LLM rate limits; mock-LLM results reported separately from real e2e | P10 | M |
| R37 | Embedding replica fails → route to available replicas | P7 | F1 |
| R38 | Qdrant node fails → retrieval continues | P7 | F2 |
| R39 | LLM unavailable → bounded retries, graceful error | P7 | F3 |
| R40 | Invalid document → logged, ingestion survives | P7 | F4 |
| R41 | Duplicate document → no duplicate indexing | P7 | F5 |
| R42 | High concurrent load → load balancing / controlled backpressure | P7 | F6 |
| R43 | Relevant context unavailable → abstain | P7 | F7 |

### 2.8 Submission (assignment §10)

| ID | Requirement | Phase | Verified by |
|---|---|---|---|
| R44 | GitHub repo: source, architecture diagram, Dockerfiles, Compose config | P11 | M |
| R45 | README: install/deploy, API docs, dataset + eval questions with reference answers | P11 | M |
| R46 | Live URL for Grafana dashboards + centralized logs | P11 | M |
| R47 | Load-test scripts/results; RAG evaluation scripts/results | P8–P10 | M |
| R48 | Technical report (architecture, experiments, bottlenecks, limitations, improvements) + live demo | P11 | M |

### 2.9 Bonus (assignment §11)

| ID | Feature | Phase |
|---|---|---|
| B1 | Redis embedding / retrieval / semantic caching | P12 |
| B2 | Hybrid dense+sparse search; reranking | P12 |
| B3 | Asynchronous ingestion via RabbitMQ (**in core scope**, D07) | P3 |
| B4 | Kubernetes + HPA | P12 (only if time) |
| B5 | OpenTelemetry + Grafana Tempo | P12 |
| B6 | CI/CD with automated RAG evaluation + regression detection | P12 |
| B7 | Document versioning + incremental indexing (**basic form in core**, D16) | P3 / P12 |

---

## 3. Architecture

```mermaid
flowchart LR
  subgraph Offline["Offline pipeline (ingestion)"]
    OP[Operator / bulk script] -->|POST /v1/documents| IA[ingestion-api]
    IA --> RAW[(raw_docs volume)]
    IA <--> PG[(Postgres registry)]
    IA -->|job message| MQ[[RabbitMQ]]
    MQ --> IW["ingestion-worker xN"]
    IW <--> PG
    IW --> EB["embedding-batch xN"]
  end

  subgraph Online["Online pipeline (query)"]
    C[Client] --> TR[Traefik LB]
    TR --> GW["gateway xN"]
    GW --> RT["retrieval xN"]
    RT --> EM["embedding xN"]
    GW --> GN["generation xN"]
    GN --> LLM[(LLM API / mock-llm)]
    GW -.optional cache.-> RD[(Redis)]
  end

  IW --> Q
  RT --> Q
  Q[("Qdrant cluster: 3 nodes, 3 shards, RF=2")]

  subgraph Obs["Observability (independent stack)"]
    PR[Prometheus] --> GF[Grafana]
    LK[Loki] --> GF
    AL[Alloy log shipper] --> LK
    CA[cAdvisor] --> PR
    AM[Alertmanager]
    PR --> AM
  end
```

### 3.1 Services

| Service | Role | Scale unit | Port (internal) |
|---|---|---|---|
| `traefik` | Edge load balancer, auto-discovers gateway/ingestion-api replicas | 1 | 80, 8082 (metrics) |
| `gateway` | Public query API; orchestrates retrieve → abstain gate → generate; auth, backpressure, caching | replicas | 8000 |
| `retrieval` | Query embedding call, Qdrant search, optional rerank | replicas | 8000 |
| `embedding` | Online embedding inference (query path) | replicas | 8000 |
| `embedding-batch` | Same image, dedicated to ingestion (workload isolation) | replicas | 8000 |
| `generation` | Prompt construction, LLM call, retries, rate limiting, token/cost accounting | replicas | 8000 |
| `ingestion-api` | Upload endpoint; dedup claim; enqueue | replicas | 8000 |
| `ingestion-worker` | Parse → clean → chunk → embed → upsert; failure handling | workers | 8000 (metrics only) |
| `qdrant-node1..3` | Vector DB cluster (persistent volumes) | nodes | 6333 / 6334 / 6335 |
| `postgres` | Ingestion registry (dedup, versions, status) | 1 | 5432 |
| `rabbitmq` | Ingestion job queue + DLQ | 1 | 5672, 15692 |
| `redis` | Cache (bonus) | 1 | 6379 |
| `mock-llm` | Simulated LLM for infrastructure load tests (profile `mock`) | 1 | 8080 |
| `eval-worker` | Parallel evaluation workers (profile `eval`) | workers | — |
| `prometheus`, `alertmanager`, `grafana`, `loki`, `alloy`, `cadvisor`, `qdrant-exporter` | Monitoring stack (separate Compose file) | 1 each | various |

### 3.2 Online request lifecycle

1. Client → Traefik → `gateway` (`X-API-Key` checked; `X-Request-ID` created or accepted).
2. Gateway concurrency limiter: queue full → `503 overloaded` + `Retry-After` (controlled backpressure).
3. Gateway → `retrieval` → `embedding` (query prefix) → Qdrant (`active=true` filter) → optional rerank.
4. **Abstention gate 1:** no chunks or `top_score < τ` → abstain immediately (no LLM call, no cost).
5. Gateway → `generation` → LLM with numbered context; JSON output `{answerable, answer, citations}`.
6. **Abstention gate 2:** `answerable=false` or no valid citation → abstain.
7. Response: answer, citations (doc, page, section, snippet, score), usage, per-stage timings, request ID.

### 3.3 Offline flow

Upload → SHA-256 → atomic claim in Postgres (`INSERT … ON CONFLICT DO NOTHING`) → file saved → message published → worker: parse → clean → section detection → chunk → embed (`embedding-batch`, bounded retries) → deterministic-ID upsert to Qdrant → mark indexed → supersede older version → ack. Permanent errors (corrupt/encrypted/empty PDF) → `failed`, logged, acked. Transient errors → delayed retry (max 3) → DLQ.

### 3.4 Network segmentation

`rag_app` (services + Traefik), `rag_data` (Qdrant, Postgres, RabbitMQ, Redis), `rag_obs` (monitoring). Only Traefik (and Grafana for the Live URL) publish host ports.

---

## 4. Decisions (locked unless listed in §4.1)

| ID | Decision | Rationale |
|---|---|---|
| D01 | Python 3.12, FastAPI, `uvicorn` with **1 worker per container**; scale by replicas | Replicas are the scaling unit under test; avoids Prometheus multiprocess mode |
| D02 | Embeddings: `BAAI/bge-small-en-v1.5` (384-d, cosine, normalized, query instruction prefix), served by our own `embedding` service on CPU, model baked into the image | Open-source, small, fast on CPU, good retrieval quality |
| D03 | Chunk-size experiment grid is **{256, 512}**; 1,024 is excluded | BGE-small truncates at 512 tokens; a 1,024 chunk would be silently cut. Stretch: re-run with a long-context embedder |
| D04 | Qdrant: 3-node cluster, `shard_number=3`, `replication_factor=2`, `write_consistency_factor=1`, named vector `dense` plus reserved `sparse` (IDF), HNSW m=16 / ef_construct=128. One collection per chunk config (`policies__c{size}_o{overlap}`) behind alias `policies_live` | Every shard has a replica on a different node → any single node can fail; alias gives atomic blue/green reindex; reserving sparse avoids re-creation for hybrid |
| D05 | LLM access through an **OpenAI-compatible client**, provider/model from env (default Groq; Gemini compatible). Judge LLM for evaluation ≠ generator LLM | Provider-agnostic, mockable, avoids self-preference bias in evaluation |
| D06 | Gateway orchestrates (retrieval, then generation); no service chain deeper than gateway → retrieval → embedding | Simple failure domains; clear latency attribution |
| D07 | Sync REST (JSON) between online services; **RabbitMQ** for ingestion jobs (ack, retry queue, DLQ) | Natural multi-worker ingestion; earns bonus B3 |
| D08 | Edge LB: **Traefik** (docker provider). Internal tiers: shared `ResilientClient` = DNS round-robin over replica IPs + per-replica cooldown + bounded retries to a *different* replica | Docker DNS + keepalive pins connections; client-side resolution makes replica failover observable and testable |
| D09 | Ingestion state/dedup/versions in **Postgres**; raw files in shared named volume `raw_docs` | Atomic claims across workers; auditability |
| D10 | Compose split into `docker-compose.yml` (app) + `include:`d `deploy/compose/data.yml` and `monitoring.yml`; each file runnable alone with `-f` | "Monitoring stack: independent deployment" while preserving the single required command |
| D11 | Observability: `prometheus-client`; Prometheus `dns_sd_configs` (auto-discovers replicas); Grafana provisioned from files; Loki + **Grafana Alloy** (Promtail is end-of-life); cAdvisor; Alertmanager | Standard stack; dashboards/alerts as code |
| D12 | Logs: `structlog` JSON to stdout; Loki labels only `service`, `level` (request_id queried via `| json`); raw query text **not** logged by default (`LOG_QUERY_TEXT=false`); key-based redaction | Low label cardinality; no sensitive data |
| D13 | Abstention = two gates (retrieval score threshold τ calibrated on a dev split; LLM `answerable` flag) + mandatory valid citation | Saves LLM cost on irrelevant queries; catches in-domain-but-unanswerable (spacecraft) |
| D14 | Chunking: structure-aware, token-based (embedding tokenizer), never crosses section boundaries, sentence-packed with overlap. Default 512 tokens / 10%. Embedded text = `"{doc_title} > {section}\n{text}"` | Accurate page/section metadata; contextual header improves recall |
| D15 | Dedup: SHA-256 content hash with atomic DB claim; deterministic Qdrant point IDs (`uuid5(doc_key:sha256:chunk_index)`) → idempotent upserts | Safe under concurrent workers and redelivered messages |
| D16 | Light versioning: `doc_key` + `doc_version`; `active` payload flag; retrieval filters `active=true` | Prevents stale + new text both being served; full versioning API is bonus |
| D17 | Evaluation: Ragas pinned behind an adapter module; Ragas metrics on answerable questions only; abstention scored separately with its own metrics | Isolates library API churn; fair treatment of abstain cases |
| D18 | Load test: Locust, think time 1–3 s, 30 s warm-up + 120 s measured per run, fixed seed. Scale **all stateless tiers together** (gateway, retrieval, embedding, generation) for the 1/2/4 comparison, plus a one-tier ablation. Infra matrix uses `mock-llm`; real-LLM runs are a limited, separately reported subset | Clean comparison; honest separation of infra vs real e2e |
| D19 | Fixed per-container CPU/memory limits in Compose so replicas add capacity; host core count and limits are reported | Makes single-host scaling results interpretable |
| D20 | Secrets only via `.env` / environment (never baked, never logged); `.env.example` committed; `gitleaks` pre-commit | R20, R26 |
| D21 | Live URL: Cloudflare Tunnel from the demo host (Grafana + Swagger); fallback: small cloud VM | No inbound ports, free; fallback if host cannot stay up |
| D22 | Orchestration scripts (load matrix, chaos, experiments) in **Python**, Makefile as thin wrapper | Cross-platform (Windows users run via WSL2) |
| D23 | Dataset: UBL policy-wording PDFs from the instructor-approved snapshot; `data/manifest.json` (URL, SHA-256, size, doc_type) committed; fetch script verifies hashes | R12 reproducibility |
| D24 | Requirement sub-criteria live in `ACCEPTANCE_*.md`; tests are tagged `@pytest.mark.req("Rxx.y")`; `tools/trace_check.py` reports coverage | Makes spec→test traceability mechanical instead of promised |
| D25 | Spec precision is just-in-time: acceptance criteria are written one phase ahead; provisional decisions are confirmed by a spike before dependent work | Avoids over-specifying what is not yet learned |
| D26 | Use RapidOCR with PDFium only for pages with insufficient `pypdf` text; scans still below threshold fail as `ScannedNoTextError` | Index the approved scanned policy PDFs while retaining explicit failure handling |

### 4.1 Provisional decisions (confirm by spike — §6.1)

| Decision | Why provisional | Spike | Fallback if the spike fails |
|---|---|---|---|
| D04 Qdrant 3 nodes, 3 shards, RF=2 | Single-host RAM; failover subtleties (Risks 3, 9) | S1 | 2 nodes / RF=2, or 3 nodes with lower memory limits; record in an ADR |
| D08 custom `ResilientClient` | Custom code that must itself be tested | S2 | Traefik as internal LB per tier + simple bounded-retry client; ADR |
| D11 monitoring stack as specified | RAM footprint; config and cAdvisor issues on Windows/WSL2 (Risks 3, 6, 10) | S3 | `docker stats` exporter; shorter retention; run monitoring separately |
| D21 Cloudflare Tunnel Live URL | Depends on host availability and instructor's Live URL expectations | S4 | Small cloud VM |
| D17 Ragas behind adapter | API churn and judge cost (Risk 5) | S5 | Equivalent custom LLM-judge metrics (assignment allows "or equivalent") |

All other decisions in this section are locked.

---

## 5. Targets (goals, not claims — report actuals even if missed)

| Metric | Target | Condition |
|---|---|---|
| Overhead excluding LLM, P95 | ≤ 1.0 s | 25 users, 2 replicas, mock LLM |
| Error rate (excluding intentional 429/503 backpressure) | < 1 % | ≤ 50 users, ≥ 2 replicas |
| Online P95 degradation during ingestion | ≤ +25 % vs idle | 25 users while ingesting ≥ 20 documents |
| Abstention recall (unanswerable + irrelevant) | ≥ 0.80 | evaluation set |
| False-abstain rate on answerable questions | ≤ 0.15 | evaluation set |
| Failover (embedding replica / Qdrant node) | 0 user-visible errors beyond in-flight requests at kill time | F1, F2 |
| Clean bring-up | `docker compose up --build -d` healthy from clean clone | P11 |

---

## 6. Phases and milestones

Effort is in relative person-days for planning; adjust to group size and deadline.

| Phase | Goal | Key outputs | Exit criteria | Depends on | Effort |
|---|---|---|---|---|---|
| **P0** Foundations | Repo, tooling, shared library, dataset snapshot; start eval-question drafting | scaffold, `ragcommon`, manifest, `.env.example`, `ACCEPTANCE_R01-R13.md`, `tools/trace_check.py`, pytest `req` marker | `make lint test` green; PDFs fetched with verified hashes; `trace_check` runs and lists R01–R13 sub-criteria | — | 2.5 |
| **P1** Data platform | Qdrant 3-node cluster, Postgres, RabbitMQ, Redis; collection + alias init | `deploy/compose/data.yml`, `qdrant-init` | Cluster shows 3 peers; each shard on 2 nodes; data survives restart | P0 | 1.5 |
| **P2** Embedding service | Own embedding service, two deployments (online/batch) | `services/embedding` | `/embed` correct dims; unit + throughput benchmark committed | P0 | 1 |
| **P3** Offline pipeline | Parse/clean/chunk/embed/index with dedup, failure handling, versioning | `ingestion-api`, `ingestion-worker`, bulk script | Dataset fully indexed; F4/F5 pass locally | P1, P2 | 4 |
| **P4** Online pipeline | Retrieval, generation, gateway, abstention, mock LLM | 3 services + `mock-llm` | 10 sample queries return cited answers / correct abstentions | P1–P3 | 4 |
| **P5** Observability | Metrics, dashboards, Loki, alerts | `deploy/compose/monitoring.yml`, dashboards JSON | All §6 metrics visible; request_id traceable in Loki; 3 alerts fire on demand | P4 | 3 |
| **P6** Scaling & LB | Compose app file, Traefik, limits, backpressure, one-command bring-up | `docker-compose.yml` | `--scale` works per tier; traffic spreads across replicas | P4, P5 | 2 |
| **P7** Reliability | Chaos harness + F1–F7 evidence | `tests/chaos/`, `reports/reliability/` | All 7 scenarios pass or are honestly documented | P6 | 2.5 |
| **P8** Evaluation | Final dataset, runner, Ragas adapter, abstention scoring, τ calibration | `eval/` | Baseline eval produces all metrics + abstention report | P4 (data work from P0) | 4 |
| **P9** Experiments | Config matrix runs + trade-off analysis | `eval/results/` | Real results table (≥3 parameters) | P8 | 2.5 |
| **P10** Load testing | Locust matrix, plots, bottleneck analysis | `loadtest/` | 15 mock runs + limited real-LLM runs + graphs | P6 | 3 |
| **P11** Docs & delivery | README, diagram, report, Live URL, demo | README, report, tunnel | Clean-clone verification; Live URL up | all | 3 |
| **P12** Bonus | B1, B2, B5, B6 (then B4/B7 if time) | per feature | Each bonus has an on/off flag and an evidence artifact | P6+ | optional |

**Critical path:** P0 → P1 → P2 → P3 → P4 → P6 → P10 → P11. The evaluation *dataset* (manual, slow) is on a parallel track from day 1 and gates P8.

**Milestone gates (stop-and-check):**
- **M1** end of P3: dataset indexed in the cluster, duplicate/invalid upload behave.
- **M2** end of P4: all 10 sample queries correct.
- **M3** end of P6: clean-clone `up --build -d`, scale 1→4 works.
- **M4** end of P9/P10: all measurements committed; only writing remains.

### 6.1 Spike gates (time-boxed, ≤ ½ day each; evidence in `reports/spikes/Sx.md`)

| Spike | When | Question | Pass criteria |
|---|---|---|---|
| S1 | start of P1 | Does the 3-node Qdrant cluster fit and fail over on this host? | Cluster has 3 peers; each shard on 2 nodes; one node stopped under query load → queries still succeed; RAM footprint recorded |
| S2 | start of P4 | Does `ResilientClient` route around a dead embedding replica? | 3 replicas, one killed → no errors beyond in-flight requests; replica recovers when restarted |
| S3 | start of P5 | Does the monitoring stack run beside the app? | Prometheus discovers replicas; Loki receives logs; cAdvisor (or fallback) gives per-container CPU/RAM; footprint recorded |
| S4 | during P6 | Is the Live URL feasible from the demo host? | Grafana reachable through the tunnel from outside the network |
| S5 | start of P8 | Does the Ragas adapter work with the chosen judge LLM at acceptable cost? | 5 questions scored on all five metrics; cost per question recorded; versions pinned |

---

## 7. Suggested workstream split (for a group)

| Stream | Owns | Phases |
|---|---|---|
| A — Platform/Observability | Compose, Qdrant cluster, monitoring, alerts, Live URL | P1, P5, P6, P11 |
| B — Offline pipeline | Parsing, chunking, ingestion, dedup, versioning | P3 |
| C — Online pipeline | Embedding, retrieval, generation, gateway, abstention | P2, P4 |
| D — Data & Evaluation | Dataset, questions, Ragas, experiments | P0 (data), P8, P9 |
| E — Scale & Reliability | Load tests, chaos scripts, report analysis | P7, P10 |

Interface contracts between streams are the schemas in `libs/ragcommon/schemas.py` (IMPLEMENTATION §3.2); freeze them at the end of P0.

---

## 8. Evaluation plan

### 8.1 Dataset (≥ 50 + dev split)

| Category | Min | Notes |
|---|---|---|
| Simple factual | 15 | single clause lookups across motor/home/travel |
| Complex and conditional | 10 | "if X and Y, is Z covered, under what conditions" |
| Cross-document reasoning | 10 | needs ≥ 2 policies (e.g., domestic vs international travel) |
| Exclusions and limitations | 5 | |
| Unanswerable | 5 | in-domain but not in documents (e.g., spacecraft) |
| Irrelevant | 5 | out-of-domain (e.g., Bitcoin price) |
| **Total** | **50** | The 10 sample queries are included |

Plus a **dev split of ~10 extra questions** (not in the 50) used only to calibrate τ and prompt wording, so abstention is not tuned on the test questions.

**Annotation workflow:** draft with an LLM if useful → a human verifies every reference answer against the PDF → each record stores `reference_contexts` (doc, page, verbatim quote), `verified_by`, `verified_at`. A validator script checks category counts, schema, and that each quote actually occurs in the cited PDF page.

### 8.2 Metrics

- **Ragas** (answerable categories only): Faithfulness, Answer Relevancy, Context Precision, Context Recall, Answer Correctness.
- **Latency:** from application instrumentation (response `timings_ms` + Prometheus histograms), not wall-clock of the eval script.
- **Abstention (separate table, unanswerable vs irrelevant reported independently):** abstention recall, hallucination rate (= 1 − recall), false-abstain rate on answerable, abstention precision.
- **Cost/resource per config:** tokens in/out per query, estimated USD per 1k queries, index size (points, disk), index build time, average CPU-seconds per query.

### 8.3 Experiment matrix (≥ 3 parameters — R32)

| Run | Chunk | Overlap | Top-k | Rerank | Index |
|---|---|---|---|---|---|
| E0 baseline (3 repeats → noise estimate) | 512 | 10 % | 5 | off | `c512_o10` |
| E1 | 256 | 10 % | 5 | off | `c256_o10` |
| E2 | 512 | 0 % | 5 | off | `c512_o0` |
| E3 | 512 | 20 % | 5 | off | `c512_o20` |
| E4 | 512 | 10 % | 3 | off | reuse E0 |
| E5 | 512 | 10 % | 10 | off | reuse E0 |
| E6 (bonus B2) | 512 | 10 % | 5 | on | reuse E0 |

One-factor-at-a-time from the baseline keeps LLM judge cost bounded. Report mean ± sd for E0 so differences smaller than judge noise are not over-interpreted. The report table is filled **only** from `eval/results/summary.csv`.

---

## 9. Load-test plan

- **Matrix:** replicas {1, 2, 4} × users {1, 10, 25, 50, 100} = 15 runs, mock LLM, cache off.
- **Per run:** restart/scale → wait healthy → 30 s warm-up (discarded) → 120 s measured. Fixed query sample seed. Locust CSV + Prometheus range queries for CPU/memory per service.
- **Reported:** throughput (RPS), avg and P95 latency, error rate, CPU/memory per service, bottleneck per scenario, speedup (`RPS(N)/RPS(1)`) and efficiency (`speedup/N`).
- **Graphs:** throughput vs users (per replica count), P95 vs users, error rate vs users, CPU per service, speedup curve.
- **Ablation:** scale only `embedding` (expected bottleneck on CPU) at 50 users to show tier-level effect.
- **Real LLM subset:** 1 and 10 users (25 if rate limits allow), replicas 1 and 2; document provider RPM/TPM limits observed and 429 counts. Reported in a separate table.
- **Caveat to state in the report:** all replicas share one host; scaling plateaus at the host's cores.

## 10. Reliability-test plan

| ID | Scenario | Injection | Pass criteria |
|---|---|---|---|
| F1 | Embedding replica fails | `docker kill` one of 3 replicas under 10-user load | ≤ in-flight errors at kill time; traffic continues; replica quarantined then recovers when restarted |
| F2 | Qdrant node fails | `docker stop qdrant-node2` under load | Queries keep succeeding; cluster recovers after restart; no data loss |
| F3 | LLM unavailable | `mock-llm` in `down`/blackhole mode | ≤ 3 attempts per request, response within deadline, `503 llm_unavailable` with request ID (+ sources) |
| F4 | Invalid document | truncated PDF, non-PDF, encrypted, empty, scanned-no-text | Status `failed` with reason, worker not restarted, next valid doc indexes |
| F5 | Duplicate document | same file twice, renamed copy, two concurrent uploads | One registry row; Qdrant point count unchanged |
| F6 | High load | 100 users, 1 replica, small limiter | Controlled 429/503, no 500s/crashes, recovers when load drops |
| F7 | Context unavailable | unanswerable/irrelevant set + empty-filter query | Abstain rate meets §5 target |

Each script writes `reports/reliability/Fx.md` (what was injected, timeline, observed metrics/log lines, verdict).

---

## 11. Risks and mitigations

| # | Risk | Mitigation |
|---|---|---|
| 1 | Single-host CPU limits flatten scaling curves | Fixed per-container limits (D19); report host spec; optional run on larger VM |
| 2 | LLM rate limits / free-tier quotas | Mock LLM for infra tests; bounded concurrency + token bucket; cache judge calls; budget runs (§8.3) |
| 3 | RAM pressure (3 Qdrant nodes + replicas + monitoring) | Memory limits; measure real footprint in P6; run monitoring separately if needed |
| 4 | PDF parsing quality (tables, headers/footers, multi-column) | Inspect samples early (P3); header/footer stripping; table extraction; parser tests on real pages |
| 5 | Ragas API/version churn and judge cost | Pin version, isolate in adapter, cache judge outputs, bounded concurrency |
| 6 | cAdvisor problems on Windows/WSL2 | Fallback `docker stats` exporter script |
| 7 | Dataset snapshot not frozen / changes | Manifest with SHA-256; confirm snapshot with instructor (§13) |
| 8 | Abstention threshold overfit | Dev split separate from test set |
| 9 | Qdrant failover subtleties (Raft quorum, replica state) | Test failover in P1, before building on it |
| 10 | Alloy/Loki/Prometheus config errors | Pin image versions; validate configs in P5 early |
| 11 | Secret leakage (repo or logs) | `.env` ignored, gitleaks, redaction unit test, `LOG_QUERY_TEXT=false` |
| 12 | Embedding max length (512) vs chunk size | D03 grid; token-count assertion in ingestion |
| 13 | Group coordination | Workstreams (§7); schema freeze end of P0 |

---

## 12. Definition of Done (maps to assignment §10)

- [ ] `docker compose up --build -d` from a clean clone brings every service healthy (R21)
- [ ] Dataset snapshot ingested; counts and manifest recorded (R12)
- [ ] 10 sample queries correct, incl. both abstentions (R13)
- [ ] Each tier scales independently with `--scale`; traffic distribution shown (R14, R15)
- [ ] Qdrant cluster: persistent volumes, 3 shards × RF 2, failover shown (R16, F2)
- [ ] All §6 metrics on Grafana; logs in Loki traceable by request ID; ≥ 3 alerts proven (R22–R27)
- [ ] Evaluation: ≥ 50 verified questions, all Ragas metrics, abstention report (R29–R31)
- [ ] Experiments: ≥ 3 parameters, real table, trade-off discussion (R32)
- [ ] Load tests: 15-run matrix, graphs, rate limits documented, mock vs real separated (R33–R36)
- [ ] F1–F7 evidence committed (R37–R43)
- [ ] README (install, API, dataset + questions + references), architecture diagram, report (R44, R45, R48)
- [ ] Live URL reachable, demo rehearsed (R46)
- [ ] No secrets in repo or logs (R20, R26)
- [ ] `tools/trace_check.py`: no MISSING or PARTIAL sub-criteria for R01–R13; every later requirement has a passing test or a committed evidence file (D24)
- [ ] Every provisional decision in §4.1 is confirmed or replaced through an ADR, with S1–S5 evidence in `reports/spikes/`

## 13. Open items needing external input

1. Instructor-approved **dataset snapshot** (assignment lists UBL policy wordings as a *candidate*): confirm exact set/URLs.
2. Group size and **deadline** (to rescale §6 effort and workstreams).
3. LLM provider, keys and quotas available to the group (affects judge cost and real-LLM load runs).
4. Demo host specs (cores/RAM) and whether the Live URL must stay up until grading.
5. Report format/length requirements.
6. Confirm the parameters proposed in `ACCEPTANCE_R01-R13.md` (question length limit, default top-k, prompt token budget, visibility window, no-section label) and the abstention gate labels.
7. Confirm with the instructor that excluding 1,024-token chunks (D03) is acceptable; assignment §7.2 lists chunk size 1,024 as one possible parameter, and D03 justifies the exclusion.

---

## 14. Change log

- **v2** (2026-11-30) — Added `ACCEPTANCE_R01-R13.md` to the chain of authority; added §0 rules 6–8 (sub-criteria, spike gates, spec-first changes); added D24–D25 and §4.1 provisional decisions; added §6.1 spike gates S1–S5; P0 now delivers the trace tooling (effort 2 → 2.5); extended Definition of Done and open items.
- **v1** — Initial draft.
