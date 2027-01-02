# Changelog

## 0.1.2 (2027-01-02)

### Added

- GitHub Actions workflow (`.github/workflows/publish-pypi.yml`) and `MANIFEST.in`
  to build verified distributions and publish releases to PyPI via OIDC Trusted
  Publishing.

### Fixed

- Pre-commit hook manifest (`.pre-commit-hooks.yaml`) narrows `types_or` to
  `[markdown, text]` (#5) and sets `exclude_types: [json]` (#6) so `pre-commit`
  (which also tags `.json` files as `text`) skips ordinary JSON files such as
  `package.json`, `tsconfig.json`, and JSON Schemas by default instead of exiting
  with code 2.

## 0.1.1 (2027-01-01)

### Added

- `examples/` with sample prompts, a tool-schema array and a bundle, so every
  README command runs from a clone. A test covers them.
- This changelog.

### Changed

- README: install, first run, captured output, a measured example and limits
  now come first. The test instructions install the package before running
  pytest.
- CA-4 no longer recognizes one project-specific recall heading and its two
  block kinds. Use `# Live Recall`, `# Recall Digest`, `live_recall` or
  `recall_digest` instead.

## 0.1.0 (2026-12-30)

- First release: CA-1 to CA-4 checks, CLI, pre-commit hook and a 28-scenario
  self-test.
