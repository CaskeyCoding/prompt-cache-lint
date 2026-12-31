# prompt-cache-lint

[![CI](https://github.com/CaskeyCoding/prompt-cache-lint/actions/workflows/ci.yml/badge.svg)](https://github.com/CaskeyCoding/prompt-cache-lint/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

Zero-runtime-dependency Python CLI and `pre-commit` hook that catches silent
LLM prompt-cache invalidations before they ship.

Requires Python 3.11+ and uses only the Python standard library.

## Axioms (CA-1..CA-4)

- **CA-1 (`volatile_prefix`):** Flags wall-clock timestamps with time-of-day
  (`HH:MM`, ISO `T08:27:26Z`, epoch timestamps), relative ages (`5m ago`,
  `12s ago`), PIDs or ephemeral ports (`32768..65535`), and explicit volatile
  markers (`VOLATILE:`, `request_id=...`, UUIDv4) inside static prefix regions
  ahead of the dynamic tail boundary. Allows day-bucketed `YYYY-MM-DD` dates
  and well-known service ports (such as `localhost:3000`).
- **CA-2 (`nondeterministic_serialization`):** Compares two consecutive prefix
  renderings, distinguishing dict/set ordering jitter from content byte drift
  and reporting `shared_prefix_bytes`, `shared_prefix_ratio`, and
  `first_divergence_offset`.
- **CA-3 (`tool_schema_drift`):** Verifies JSON tool and MCP schema arrays use
  canonical sorted tool names, canonical sorted object keys at every depth, no
  duplicate tool names, and byte-identical serialization across runs.
- **CA-4 (`tail_isolation`):** Verifies dynamic per-turn context blocks
  (`additionalContext`, live recall digests, turn state) appear strictly after
  the static prefix boundary rather than interleaved ahead of static rules or
  tool schemas.

## Quickstart (`uvx`)

Run with zero local install via `uvx`:

```bash
# Run the built-in 28-scenario benchmark (CA-1..CA-4)
uvx --from git+https://github.com/CaskeyCoding/prompt-cache-lint prompt-cache-lint --benchmark --strict

# Lint static prompt files or canonical tool schema arrays directly
uvx --from git+https://github.com/CaskeyCoding/prompt-cache-lint prompt-cache-lint --strict prompts/system.md prompts/tools.json

# Compare two rendered prefixes for CA-2 serialization stability
uvx --from git+https://github.com/CaskeyCoding/prompt-cache-lint prompt-cache-lint --prefix-a run1.txt --prefix-b run2.txt --strict --json

# Check a structured JSON bundle covering CA-1..CA-4
uvx --from git+https://github.com/CaskeyCoding/prompt-cache-lint prompt-cache-lint --bundle prompt_bundle.json --strict
```

Exit codes: `0` clean (or advisory mode without `--strict`), `1` violation
under `--strict`, `2` usage or I/O error.

## Pre-commit hook

Add to `.pre-commit-config.yaml`:

```yaml
repos:
  - repo: https://github.com/CaskeyCoding/prompt-cache-lint
    rev: v0.1.0
    hooks:
      - id: prompt-cache-lint
        files: ^prompts/.*\.(md|txt|json)$
```

## GitHub Actions

```yaml
name: Prompt Cache Lint
on: [pull_request]

jobs:
  prompt-cache-lint:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/setup-uv@v6
      - run: |
          uvx --from git+https://github.com/CaskeyCoding/prompt-cache-lint \
            prompt-cache-lint --strict prompts/system.md prompts/tools.json
```

## Running tests locally

```bash
python -m pytest -q tests
```

## License

MIT License (see `LICENSE`).
