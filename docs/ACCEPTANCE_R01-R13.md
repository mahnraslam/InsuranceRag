# ACCEPTANCE R01-R13

Sub-criteria are mechanically checked by `tools/trace_check.py`. Test markers use `@pytest.mark.req("Rxx.y")`.

## R01 - Load and parse PDFs

- R01.a Given a text PDF, when parsed, then text and page boundaries are returned.
- R01.b Given an encrypted, empty, corrupt, or scanned-no-text PDF, when parsed, then the failure is logged and no crash occurs.
- R01.c Given a PDF, when text is cleaned, then headers, footers, and whitespace noise are removed without losing page/section provenance.

## R02 - Chunk and embed documents

- R02.a Given cleaned text, when chunked, then chunks stay within section boundaries and do not exceed the configured token budget.
- R02.b Given chunk text, when embedded, then vectors have 384 dimensions and use the configured normalized BGE query/document form.
- R02.c Given 256-token and 512-token configurations, when requested, then chunks are created with 0/10/20 percent overlap as configured.

## R03 - Store vectors and metadata

- R03.a Given a chunk, when indexed, then the payload contains doc ID, page, section, and active status.
- R03.b Given a point, when queried, then the named `dense` vector is available and metadata assertions pass.

## R04 - Non-interrupting indexing

- R04.a Given online traffic and ingestion, when indexing begins, then query availability remains healthy.
- R04.b Given a new collection, when reindexing completes, then the live alias switches atomically.

## R05 - Duplicate prevention

- R05.a Given the same SHA-256 twice, when uploaded concurrently or sequentially, then only one registry claim is created.
- R05.b Given the same content with a renamed filename, when uploaded, then no additional Qdrant points are created.

## R06 - Ingestion failure handling

- R06.a Given an invalid document, when ingestion fails, then status and reason are persisted and a structured error is logged.
- R06.b Given a transient embedding failure, when retries are exhausted, then the job reaches DLQ and the worker continues.

## R07 - REST query and embedding

- R07.a Given a valid JSON query, when `/v1/query` is called, then an embedding request is made and a response is returned.
- R07.b Given a missing API key or malformed query, when called, then authentication/input validation fails clearly.

## R08 - Retrieval and prompt context

- R08.a Given a query embedding, when Qdrant is searched, then active chunks are returned with scores and metadata.
- R08.b Given retrieved chunks, when the prompt is built, then context is numbered and has a bounded token budget.

## R09 - Answer with citations

- R09.a Given relevant context, when the generator responds, then the answer contains one or more valid citations.
- R09.b Given a citation, when inspected, then it resolves to document, page, section, and snippet.

## R10 - Abstention

- R10.a Given no context or a top score below tau, when queried, then the system abstains without calling the LLM.
- R10.b Given an LLM response marked unanswerable or without a valid citation, when checked, then the system abstains.
- R10.c Given the dev split, when tau is calibrated, then measured abstention recall and false-abstain rates are reported.

## R11 - Processing telemetry

- R11.a Given a query, when complete, then processing time and per-stage timings are present.
- R11.b Given a query, when complete, then error/retrieval/usage information is recorded without credentials or raw query text.

## R12 - Dataset snapshot

- R12.a Given `data/manifest.json`, when fetched or verified, then URLs and SHA-256 hashes match the instructor-approved snapshot.
- R12.b Given the snapshot, when inventory is produced, then document count, size, and type are recorded.

## R13 - Sample query behavior

- R13.a Given each of the 10 sample queries, when smoked, then the expected answer or abstention label is produced.
- R13.b Given the spacecraft and Bitcoin questions, when queried, then both abstain and do not invent a citation.
