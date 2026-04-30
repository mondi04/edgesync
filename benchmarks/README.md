# Benchmarks

This directory contains synthetic `pytest-benchmark` workloads for the main
sync paths.

Run them with:

```bash
pytest benchmarks/ --benchmark-only
```

Included scenarios:

- `bench_push_1k.py`: 1,000-key push/receive fan-out between a mocked Fleet and a mocked Agent.
- `bench_cache_write.py`: 10,000 atomic cache writes against an Agent cache file.
- `bench_100_agents.py`: 100 mocked Agent instances handling the same broadcast payload in one process.

The numbers are machine-dependent. Capture the latest run output alongside the code change you are measuring.