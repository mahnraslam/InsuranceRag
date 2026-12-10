# Embedding throughput benchmark

- Model: `BAAI/bge-small-en-v1.5` (384 dimensions)
- Input: 8 timed texts from 60 unique real policy chunks across 5 PDFs
- Chunking: 510 tokenizer tokens, 51-token overlap
- Runtime: local host, FastEmbed inference configured for one thread
- Host OS/processor: Windows-11-10.0.26300-SP0 / AMD64 Family 25 Model 80 Stepping 0, AuthenticAMD
- Host logical CPUs: 12
- Declared embedding container limits: 1 CPU / 1073741824 bytes memory

| Batch size | Texts | Calls | Texts/sec | P50 call latency (ms) | P95 call latency (ms) |
|---:|---:|---:|---:|---:|---:|
| 1 | 8 | 8 | 2.385 | 374.316 | 768.987 |
