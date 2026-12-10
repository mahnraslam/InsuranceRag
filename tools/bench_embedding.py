from __future__ import annotations

import argparse
import contextlib
import io
import json
import math
import os
import platform
import subprocess
import sys
import time
import unicodedata
from collections import Counter
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pypdf import PdfReader  # noqa: E402
from tokenizers import Tokenizer  # noqa: E402

from services.embedding.config import DEFAULT_DIMENSIONS, DEFAULT_MODEL_NAME  # noqa: E402
from services.embedding.model import FastEmbedder  # noqa: E402

POLICY_DIR = ROOT / "data" / "policies"
CONTENT_TOKENS = 510
CHUNK_OVERLAP = 51


def normalize_pdf_text(text: str) -> str:
    text = unicodedata.normalize("NFKC", text)
    text = text.replace("\x00", " ")
    text = "".join(
        char if char in "\n\r\t" or ord(char) >= 32 else " "
        for char in text
    )
    return text.encode("utf-8", errors="replace").decode("utf-8")


def _emit_pdf_diagnostics(
    path: Path,
    page_number: int,
    stdout_text: str,
    stderr_text: str,
) -> None:
    for label, output, stream in (
        ("stdout", stdout_text, sys.stdout),
        ("stderr", stderr_text, sys.stderr),
    ):
        messages = Counter(line for line in output.splitlines() if line.strip())
        for message, count in messages.items():
            repeated = f" (repeated {count} times)" if count > 1 else ""
            print(
                f"PDF diagnostic [{path.name}, page {page_number}, {label}]: "
                f"{message}{repeated}",
                file=stream,
                flush=True,
            )


def _percentile(values: list[float], percentile: float) -> float:
    ordered = sorted(values)
    index = max(0, math.ceil(percentile * len(ordered)) - 1)
    return ordered[index]


def _policy_chunks(tokenizer: Tokenizer) -> tuple[list[str], int]:
    pdf_paths = sorted(POLICY_DIR.glob("*.pdf"))
    if not pdf_paths:
        raise FileNotFoundError(f"No policy PDFs found in {POLICY_DIR}")

    chunks: list[str] = []
    for pdf_index, path in enumerate(pdf_paths, start=1):
        print(
            f"Extracting policy {pdf_index}/{len(pdf_paths)}: {path.name}",
            flush=True,
        )
        reader = PdfReader(str(path))
        for page_number, page in enumerate(reader.pages, start=1):
            page_stdout = io.StringIO()
            page_stderr = io.StringIO()
            try:
                with (
                    contextlib.redirect_stdout(page_stdout),
                    contextlib.redirect_stderr(page_stderr),
                ):
                    page_text = page.extract_text() or ""
                    page_text = normalize_pdf_text(page_text)
                    if page_text.strip():
                        token_ids = tokenizer.encode(
                            page_text,
                            add_special_tokens=False,
                        ).ids
                    else:
                        token_ids = []
            except Exception as exc:
                _emit_pdf_diagnostics(
                    path,
                    page_number,
                    page_stdout.getvalue(),
                    page_stderr.getvalue(),
                )
                raise RuntimeError(
                    f"PDF tokenization failed: {path.name}, page {page_number}: "
                    f"{type(exc).__name__}: {exc}"
                ) from exc
            _emit_pdf_diagnostics(
                path,
                page_number,
                page_stdout.getvalue(),
                page_stderr.getvalue(),
            )
            if not token_ids:
                continue

            start = 0
            while start < len(token_ids):
                token_chunk = token_ids[start : start + CONTENT_TOKENS]
                if len(token_chunk) >= 64:
                    chunks.append(tokenizer.decode(token_chunk, skip_special_tokens=True))
                if start + CONTENT_TOKENS >= len(token_ids):
                    break
                start += CONTENT_TOKENS - CHUNK_OVERLAP
    return chunks, len(pdf_paths)


def _find_tokenizer(cache_dir: Path) -> Path:
    tokenizer_files = sorted(cache_dir.rglob("tokenizer.json"))
    matching_files = [
        path for path in tokenizer_files if "bge-small-en-v1.5" in str(path).lower()
    ]
    if len(matching_files) == 1:
        return matching_files[0]
    if len(tokenizer_files) == 1:
        return tokenizer_files[0]
    raise FileNotFoundError(
        "Could not uniquely identify the BGE tokenizer. "
        f"Found: {[str(path) for path in tokenizer_files]}"
    )


def _embedding_limits() -> dict[str, object]:
    result = subprocess.run(
        ["docker", "compose", "config", "--format", "json"],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    config = json.loads(result.stdout)
    limits = config["services"]["embedding"]["deploy"]["resources"]["limits"]
    return {"cpus": limits["cpus"], "memory_bytes": limits["memory"]}


def _run(batch_sizes: list[int], text_count: int, output: Path) -> None:
    cache_dir = Path(
        os.getenv("FASTEMBED_CACHE_PATH", str(Path.home() / ".cache" / "fastembed"))
    )
    embedder = FastEmbedder(
        model_name=DEFAULT_MODEL_NAME,
        dimensions=DEFAULT_DIMENSIONS,
        cache_dir=str(cache_dir),
        threads=1,
    )
    tokenizer_path = _find_tokenizer(cache_dir)
    chunks, pdf_count = _policy_chunks(Tokenizer.from_file(str(tokenizer_path)))
    if not chunks:
        raise ValueError("No usable policy text chunks were extracted")
    samples = [chunks[index % len(chunks)] for index in range(text_count)]
    print(
        f"Prepared {len(samples)} texts from {len(chunks)} unique policy chunks; "
        "warming up FastEmbed.",
        flush=True,
    )
    embedder.warmup()
    print("FastEmbed warmup complete.", flush=True)

    results: list[dict[str, float | int]] = []
    for batch_size in batch_sizes:
        latencies: list[float] = []
        started = time.perf_counter()
        batch_count = math.ceil(len(samples) / batch_size)
        for batch_index, offset in enumerate(range(0, len(samples), batch_size), start=1):
            batch = samples[offset : offset + batch_size]
            print(
                f"batch_size={batch_size} batch={batch_index}/{batch_count} "
                f"texts={offset + 1}-{offset + len(batch)}/{len(samples)} starting",
                flush=True,
            )
            call_started = time.perf_counter()
            vectors = embedder.embed(batch, input_type="document")
            call_duration = time.perf_counter() - call_started
            latencies.append(call_duration)
            if len(vectors) != len(batch):
                raise RuntimeError("Embedding response count did not match input batch")
            print(
                f"batch_size={batch_size} batch={batch_index}/{batch_count} "
                f"complete duration_ms={call_duration * 1000.0:.3f}",
                flush=True,
            )
        elapsed = time.perf_counter() - started
        results.append(
            {
                "batch_size": batch_size,
                "texts": len(samples),
                "calls": len(latencies),
                "texts_per_second": len(samples) / elapsed,
                "p50_ms": median(latencies) * 1000.0,
                "p95_ms": _percentile(latencies, 0.95) * 1000.0,
            }
        )

    limits = _embedding_limits()
    report_lines = [
        "# Embedding throughput benchmark",
        "",
        f"- Model: `{DEFAULT_MODEL_NAME}` ({DEFAULT_DIMENSIONS} dimensions)",
        f"- Input: {len(samples)} timed texts from {len(chunks)} unique real policy chunks "
        f"across {pdf_count} PDFs",
        f"- Chunking: {CONTENT_TOKENS} tokenizer tokens, {CHUNK_OVERLAP}-token overlap",
        "- Runtime: local host, FastEmbed inference configured for one thread",
        f"- Host OS/processor: {platform.platform()} / {platform.processor() or 'unknown'}",
        f"- Host logical CPUs: {os.cpu_count() or 'unknown'}",
        f"- Declared embedding container limits: {limits['cpus']} CPU / "
        f"{limits['memory_bytes']} bytes memory",
        "",
        (
            "| Batch size | Texts | Calls | Texts/sec | P50 call latency (ms) | "
            "P95 call latency (ms) |"
        ),
        "|---:|---:|---:|---:|---:|---:|",
    ]
    for row in results:
        report_lines.append(
            f"| {row['batch_size']} | {row['texts']} | {row['calls']} | "
            f"{row['texts_per_second']:.3f} | {row['p50_ms']:.3f} | {row['p95_ms']:.3f} |"
        )

    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("\n".join(report_lines) + "\n", encoding="utf-8")
    print(f"benchmark: PASS ({len(samples)} texts, {len(results)} batch sizes)")
    for row in results:
        print(
            f"batch={row['batch_size']} texts/sec={row['texts_per_second']:.3f} "
            f"p50_ms={row['p50_ms']:.3f} p95_ms={row['p95_ms']:.3f}"
        )
    print(f"report: {output.relative_to(ROOT)}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark FastEmbed on policy text chunks.")
    parser.add_argument("--batch-sizes", default="1,8,16,64")
    parser.add_argument("--texts", type=int, default=256)
    parser.add_argument(
        "--out",
        type=Path,
        default=ROOT / "reports" / "benchmarks" / "embedding.md",
    )
    args = parser.parse_args()

    try:
        batch_sizes = [int(value) for value in args.batch_sizes.split(",")]
        if not batch_sizes or any(value <= 0 for value in batch_sizes):
            raise ValueError("Batch sizes must be positive integers")
        if args.texts <= 0:
            raise ValueError("--texts must be a positive integer")
        output = args.out if args.out.is_absolute() else ROOT / args.out
        _run(batch_sizes, args.texts, output)
    except (FileNotFoundError, ValueError, subprocess.CalledProcessError) as exc:
        raise SystemExit(f"benchmark failed: {exc}") from exc


if __name__ == "__main__":
    main()
