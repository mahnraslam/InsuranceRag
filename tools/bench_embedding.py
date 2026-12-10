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


def _percentile(values: list[float], percentile: float) -> float:
    ordered = sorted(values)
    index = max(0, math.ceil(percentile * len(ordered)) - 1)
    return ordered[index]


def _policy_chunks(tokenizer: Tokenizer) -> tuple[list[str], int, int]:
    pdf_paths = sorted(POLICY_DIR.glob("*.pdf"))
    if not pdf_paths:
        raise FileNotFoundError(f"No policy PDFs found in {POLICY_DIR}")

    chunks: list[str] = []
    extraction_output = io.StringIO()
    with contextlib.redirect_stderr(extraction_output):
        for path in pdf_paths:
            reader = PdfReader(str(path))
            for page in reader.pages:
                page_text = page.extract_text() or ""
                page_text = page_text.encode("utf-8", errors="replace").decode("utf-8")
                token_ids = tokenizer.encode(page_text, add_special_tokens=False).ids
                start = 0
                while start < len(token_ids):
                    token_chunk = token_ids[start : start + CONTENT_TOKENS]
                    if len(token_chunk) >= 64:
                        chunks.append(tokenizer.decode(token_chunk, skip_special_tokens=True))
                    if start + CONTENT_TOKENS >= len(token_ids):
                        break
                    start += CONTENT_TOKENS - CHUNK_OVERLAP
    warning_count = extraction_output.getvalue().count("Unexpected escaped string")
    return chunks, len(pdf_paths), warning_count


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
    tokenizer_path = next(cache_dir.rglob("tokenizer.json"), None)
    if tokenizer_path is None:
        raise FileNotFoundError(f"FastEmbed tokenizer was not found under {cache_dir}")

    chunks, pdf_count, extraction_warning_count = _policy_chunks(
        Tokenizer.from_file(str(tokenizer_path))
    )
    if not chunks:
        raise ValueError("No usable policy text chunks were extracted")
    samples = [chunks[index % len(chunks)] for index in range(text_count)]
    embedder.warmup()

    results: list[dict[str, float | int]] = []
    for batch_size in batch_sizes:
        latencies: list[float] = []
        started = time.perf_counter()
        for offset in range(0, len(samples), batch_size):
            batch = samples[offset : offset + batch_size]
            call_started = time.perf_counter()
            vectors = embedder.embed(batch, input_type="document")
            latencies.append(time.perf_counter() - call_started)
            if len(vectors) != len(batch):
                raise RuntimeError("Embedding response count did not match input batch")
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
        f"- PDF extraction diagnostics: {extraction_warning_count} unexpected escaped-string "
        "warnings",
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
