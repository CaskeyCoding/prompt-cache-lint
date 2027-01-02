# prompt-cache-lint

[![CI](https://github.com/CaskeyCoding/prompt-cache-lint/actions/workflows/ci.yml/badge.svg)](https://github.com/CaskeyCoding/prompt-cache-lint/actions/workflows/ci.yml)
[![Release: v0.1.0](https://img.shields.io/github/v/release/CaskeyCoding/prompt-cache-lint)](https://github.com/CaskeyCoding/prompt-cache-lint/releases/tag/v0.1.0)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

If you build on an LLM API with prompt caching, text that changes near the top
of your prompt can make each request miss the cache; this linter flags
timestamps and other changing values in prompt files before you ship them.

It catches unstable JSON key order in two cases only: in a tool-schema array
file, or when you give it two renders to compare. Unsorted JSON inside a prompt
`.md` file passes, and a JSON object that is not a
[bundle](#more-commands) exits with code 2.

```console
$ prompt-cache-lint --strict system.md
cache_axioms (cache-axioms.v1): passed=False axioms=CA-1,CA-4 violations=1
  [CA-1/wall_clock_timestamp] @25: ISO timestamp with time-of-day in static prefix: 2026-12-30T10:15:00Z
$ echo $?
1
```

## Install

Needs Python 3.11 or later and git. There are no runtime dependencies.

See the [Solo-Fleet Engineering Guide](https://caskeycoding.com/guides/solo-fleet) for how deterministic prompt-cache linting fits into multi-agent CI workflows.

```bash
python -m pip install git+https://github.com/CaskeyCoding/prompt-cache-lint
```

## First run

Paste this into bash (Git Bash on Windows). It writes the two-line prompt used
above and lints it:

```bash
printf '# System Rules\nGenerated 2026-12-30T10:15:00Z\n' > system.md
prompt-cache-lint --strict system.md
```

To fix it, move the changing line below a `<!-- DYNAMIC_TAIL -->` marker. The
linter treats everything above the marker as the static prefix, and the whole
file as static when there is no marker.

## Why it matters

Anthropic's cache key is a cumulative hash of the prompt up to the breakpoint,
so [changing any block at or before the breakpoint produces a different
hash](https://platform.claude.com/docs/en/build-with-claude/prompt-caching).

Two renders of the same sample prompt, one minute apart, share this many
leading bytes:

| Timestamp position | Shared leading bytes | Share of the file |
|---|---|---|
| Line 2 (`examples/before-run*.md`) | 40 of 578 | 6.9% |
| After the marker (`examples/after-run*.md`) | 595 of 601 | 99.0% |

The sample is a short prompt written for this repo, measured with
`--prefix-a/--prefix-b` on Windows 11 with Python 3.11. The count depends only
on the files. It measures bytes, not provider cache hits, tokens or cost.

## More commands

Run these from a clone of this repo; they use the files in `examples/`.

```bash
# Lint prompt files and tool-schema arrays together
prompt-cache-lint --strict examples/after-run1.md examples/tools.json

# Compare two renders of one prompt (exits 1: the timestamp differs)
prompt-cache-lint --prefix-a examples/before-run1.md --prefix-b examples/before-run2.md --strict --json

# Check a JSON bundle covering all four rules
prompt-cache-lint --bundle examples/bundle.json --strict

# Run the built-in self-test
prompt-cache-lint --benchmark --strict
```

With [uv](https://docs.astral.sh/uv/) you can skip the install: put
`uvx --from git+https://github.com/CaskeyCoding/prompt-cache-lint` in front of
any command.

Exit codes: `0` clean (or violations found without `--strict`), `1` violation
under `--strict`, `2` usage or I/O error.

If this tool is useful in your workflow, star [CaskeyCoding/prompt-cache-lint](https://github.com/CaskeyCoding/prompt-cache-lint) on GitHub to bookmark updates.

## Rules (CA-1 to CA-4)

- **CA-1 (`volatile_prefix`):** flags times of day, labelled epoch timestamps,
  relative ages (`5m ago`), PIDs, ephemeral ports (`32768..65535`), UUIDv4
  values and markers such as `VOLATILE:` or `request_id=...` in the static
  prefix. An epoch value needs a label: `timestamp: 1767100000` is flagged,
  `Generated 1767100000` is not. Plain `YYYY-MM-DD` dates and ports such as
  `localhost:3000` are allowed.
- **CA-2 (`nondeterministic_serialization`):** compares two renders, separates
  ordering jitter from content drift, and reports `shared_prefix_bytes`,
  `shared_prefix_ratio` and `first_divergence_offset`.
- **CA-3 (`tool_schema_drift`):** requires tool arrays with sorted, unique
  names and sorted object keys at every depth. Given two runs, it also requires
  identical bytes.
- **CA-4 (`tail_isolation`):** requires per-turn context to come after the static
  rules and tool schemas. In plain text it recognizes `additionalContext:`, the
  headings `Live Recall`, `Recall Digest`, `Turn Context` and `Dynamic Context`,
  and the tags `<additionalContext>`, `<additional_context>`, `<recall_digest>`,
  `<live_recall>` and `<dynamic_context>`.

## Limits

- It reads files and never calls a provider, so a clean result does not prove
  a cache hit.
- CA-1 matches patterns. A fixed time such as `Office hours start at 09:00` is
  flagged too, and the CLI has no ignore option.
- In plain text, CA-4 recognizes a fixed set of headings and tags, such as
  `# System Rules` and `additionalContext:`. Other headings are not checked.
- CA-2 compares whole files and ignores the tail marker. Pass it only the
  static part when you want a pass or fail result.
- The `--benchmark` self-test runs 28 scenarios written for this tool. It is
  a regression check, not an accuracy figure for your prompts.

## Pre-commit hook

Because `pre-commit` also tags `.json` files as `text`, the hook manifest on `main` (and in the next release) pairs `types_or: [markdown, text]` with `exclude_types: [json]` to skip JSON by default. Scoping `files` to `^prompts/.*\.(md|txt)$` in `.pre-commit-config.yaml` (including when pinned to `rev: v0.1.1`) restricts checks to Markdown and plain-text prompt files so `package.json`, `tsconfig.json`, `prompts/config.json`, and JSON Schemas do not fail with exit code 2:

```yaml
repos:
  - repo: https://github.com/CaskeyCoding/prompt-cache-lint
    rev: v0.1.1
    hooks:
      - id: prompt-cache-lint
        files: ^prompts/.*\.(md|txt)$
```

To also lint dedicated tool-schema `.json` files across both `rev: v0.1.1` and `main` (or the next release), override `exclude_types: []` (keeping `types_or: [markdown, text, json]` for explicit clarity) and match those paths with `files`:

```yaml
repos:
  - repo: https://github.com/CaskeyCoding/prompt-cache-lint
    rev: v0.1.1
    hooks:
      - id: prompt-cache-lint
        types_or: [markdown, text, json]
        exclude_types: []
        files: ^(prompts/.*\.(md|txt)|prompts/tools\.json)$
```

## GitHub Actions

Replace the two paths with your own files:

```yaml
name: Prompt Cache Lint
on: [pull_request]

jobs:
  prompt-cache-lint:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.13"
      - run: python -m pip install git+https://github.com/CaskeyCoding/prompt-cache-lint
      - run: prompt-cache-lint --strict prompts/system.md prompts/tools.json
```

## Running tests locally

```bash
python -m pip install -e . pytest
python -m pytest -q tests
```

CI runs the suite on Ubuntu and Windows with Python 3.11, 3.12 and 3.13.

## License

MIT License (see `LICENSE`).
