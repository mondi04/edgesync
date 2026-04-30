# Contributing to edgesync

Thanks for helping improve edgesync. Keep changes small, validated, and easy to review.

## Workflow

1. Branch from `develop` for feature work or `fix/*` for bug fixes.
2. Make one logical change per commit.
3. Run the validation commands before opening a PR.
4. Update the changelog when you change user-facing behavior.

## Validation

Use the same checks the CI pipeline runs:

```bash
ruff check src/ tests/
python -m mypy src/edgesync/
pytest tests/ -v --tb=short
```

Run the benchmark suite when your change affects sync throughput, cache writes, or broker fan-out:

```bash
pytest benchmarks/ --benchmark-only
```

## Commit Messages

Use a short conventional commit subject, for example:

```text
feat(fleet): add broker failover
fix(agent): reject stale payloads
docs: expand performance guide
```

## Releases

Releases are created from `develop` with `scripts/bump_version.sh` and the release workflow in `.github/workflows/release.yml`.

## Questions

If anything in the workflow is unclear, open an issue or leave a note in the PR description.