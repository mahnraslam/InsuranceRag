# Embedding throughput benchmark

- Model: `BAAI/bge-small-en-v1.5` (384 dimensions)
- Input: 256 timed texts from 60 unique real policy chunks across 5 PDFs
- Chunking: 510 tokenizer tokens, 51-token overlap
- PDF extraction diagnostics: 709 unexpected escaped-string warnings
- Runtime: local host, FastEmbed inference configured for one thread
- Host OS/processor: Windows-10-10.0.19045-SP0 / Intel64 Family 6 Model 142 Stepping 12, GenuineIntel
- Host logical CPUs: 8
- Declared embedding container limits: 1 CPU / 1073741824 bytes memory

| Batch size | Texts | Calls | Texts/sec | P50 call latency (ms) | P95 call latency (ms) |
|---:|---:|---:|---:|---:|---:|
| 1 | 256 | 256 | 4.442 | 209.360 | 452.648 |
| 8 | 256 | 32 | 2.342 | 3207.216 | 4439.172 |
| 16 | 256 | 16 | 2.067 | 8289.350 | 9094.655 |
| 64 | 256 | 4 | 2.294 | 28613.233 | 29100.245 |
