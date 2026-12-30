"""Zero-dependency deterministic linter for LLM prompt-cache prefix stability (CA-1..CA-4)."""

from __future__ import annotations

from prompt_cache_lint.axioms import (
    BENCHMARK_SCHEMA_VERSION,
    SCHEMA_VERSION,
    AxiomResult,
    CacheAxiomOptions,
    Violation,
    compute_prefix_overlap,
    evaluate_bundle,
    evaluate_ca1,
    evaluate_ca2,
    evaluate_ca3,
    evaluate_ca4,
    format_benchmark,
    format_report,
    run_benchmark,
)

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "AxiomResult",
    "BENCHMARK_SCHEMA_VERSION",
    "CacheAxiomOptions",
    "SCHEMA_VERSION",
    "Violation",
    "compute_prefix_overlap",
    "evaluate_bundle",
    "evaluate_ca1",
    "evaluate_ca2",
    "evaluate_ca3",
    "evaluate_ca4",
    "format_benchmark",
    "format_report",
    "run_benchmark",
]
