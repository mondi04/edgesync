# Performance

The benchmark suite is intentionally synthetic: it exercises the code paths we care about without requiring a live broker.

## What is measured

- 1,000-key push/receive throughput with a mocked Fleet and Agent.
- 10,000 atomic cache writes for the Agent cache path.
- 100-agent broadcast fan-out using `unittest.mock` in a single process.

## How to run

```bash
pytest benchmarks/ --benchmark-only
```

For JSON output that is easy to archive, add `--benchmark-json=benchmarks/results.json`.

## Notes

- The benchmark results vary by machine, Python version, and storage latency.
- The cache-write benchmark is the closest indicator of p99 write latency because it keeps each write atomic and isolated.
- Use the results as a regression check, not as an absolute throughput guarantee.