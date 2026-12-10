# ADR 001: OCR scanned policy PDFs during ingestion

Status: Accepted

## Context

The approved five-PDF snapshot contains two PDFs with extractable text and
three image-only scans. `pypdf` returns no text for every page of the Home,
Motor, and Personal Accident policies. P3 requires all five documents to be
indexed, while R01.b and the ingestion failure tests require truly unreadable
scans to fail explicitly.

## Decision

Use `pypdf` for normal text extraction and use RapidOCR with PDFium rendering
only for pages whose extracted text is below the configured minimum. If OCR
also produces insufficient text, raise `ScannedNoTextError` and persist the
failure through the normal ingestion flow.

Keep the OCR engine and rendering library in the Python runtime dependencies;
this avoids an unmanaged host-installed OCR executable and keeps the same
behavior in local and container deployments.

## Consequences

- The three scanned approved policies can be indexed if OCR produces usable
  text; extracted pages retain their original 1-based page numbers.
- OCR increases CPU, memory, image-processing time, and container image size.
- OCR is not used for pages that already have sufficient PDF text.
- Parsing reports must identify OCR pages and human review must confirm the
  extracted wording before relying on it for evaluation answers.
- Invalid, blank, and scans that remain below the threshold still fail with a
  typed permanent error; failures are not silently treated as empty success.

## Evidence

On the checked snapshot, the Domestic Air Travel and Schedule Exclusions PDFs
have extractable text; Home, Motor, and Personal Accident return zero text on
every page using the current `pypdf` parser.
