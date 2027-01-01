# Changelog

## 0.1.1 (unreleased)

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
