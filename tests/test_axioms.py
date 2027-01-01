"""Unit, benchmark, and planted-mutant tests for prompt_cache_lint.axioms (CA-1..CA-4)."""

from __future__ import annotations

import hashlib
import importlib.util
import sys
import tempfile
from pathlib import Path

import prompt_cache_lint.axioms as axioms

AXIOMS_PATH = Path(axioms.__file__).resolve()


def _load_temp_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_ca1_volatile_prefix_and_day_bucket_allowance() -> None:
    clean = axioms.evaluate_ca1(
        "# System Rules\nEffective date: 2026-12-30\nService port: localhost:3000\n"
        "Contrast floor: 4.5:1\n<!-- DYNAMIC_TAIL -->\nNow: 2026-12-30T08:27:26Z (5m ago, pid=8842)"
    )
    assert clean.passed
    assert clean.violations == ()
    assert clean.metrics["day_bucketed_dates_allowed"] >= 1

    bad_iso = axioms.evaluate_ca1("Header 2026-12-30T08:27:26-05:00\n# System Rules")
    assert not bad_iso.passed
    assert bad_iso.violations[0].axiom == "CA-1"
    assert bad_iso.violations[0].kind == "wall_clock_timestamp"

    bad_hhmm = axioms.evaluate_ca1("Status refreshed 09:15 UTC\n# System Rules")
    assert not bad_hhmm.passed
    assert bad_hhmm.violations[0].kind == "wall_clock_timestamp"

    bad_age = axioms.evaluate_ca1("Cache warm 12s ago and synced 2h ago\n# System Rules")
    assert not bad_age.passed
    assert bad_age.violations[0].kind == "relative_age"
    assert len(bad_age.violations) == 2

    bad_pid_port = axioms.evaluate_ca1("Worker pid=44120 bound to 127.0.0.1:52991\n# Rules")
    assert not bad_pid_port.passed
    assert {"volatile_pid", "ephemeral_port"} <= {v.kind for v in bad_pid_port.violations}

    bad_marker = axioms.evaluate_ca1("VOLATILE: ephemeral token\nsession_id=sess_abc123\n# Rules")
    assert not bad_marker.passed
    assert all(v.kind == "volatile_marker" for v in bad_marker.violations)


def test_ca2_nondeterministic_serialization_and_offsets() -> None:
    clean = axioms.evaluate_ca2('{"a":1,"b":2}', '{"a":1,"b":2}')
    assert clean.passed
    assert clean.metrics["shared_prefix_bytes"] == 13
    assert clean.metrics["shared_prefix_ratio"] == 1.0
    assert clean.metrics["first_divergence_offset"] is None

    jitter = axioms.evaluate_ca2('{"a":1,"b":2}', '{"b":2,"a":1}')
    assert not jitter.passed
    assert jitter.violations[0].axiom == "CA-2"
    assert jitter.violations[0].kind == "dict_set_ordering_jitter"
    assert jitter.metrics["first_divergence_offset"] == 2
    assert jitter.metrics["shared_prefix_bytes"] == 2
    assert jitter.metrics["shared_prefix_ratio"] < 0.25

    drift = axioms.evaluate_ca2("prefix_stable_v1", "prefix_stable_v2")
    assert not drift.passed
    assert drift.violations[0].kind == "prefix_byte_drift"
    assert drift.metrics["first_divergence_offset"] == 15
    assert drift.metrics["shared_prefix_bytes"] == 15


def test_ca3_tool_schema_canonical_order_and_cross_run_stability() -> None:
    tools_ok = [
        {
            "description": "A",
            "inputSchema": {"properties": {"x": {"type": "string"}}, "type": "object"},
            "name": "alpha",
        },
        {
            "description": "B",
            "inputSchema": {"properties": {"y": {"type": "integer"}}, "type": "object"},
            "name": "beta",
        },
    ]
    clean = axioms.evaluate_ca3(tools_ok, list(tools_ok))
    assert clean.passed
    assert clean.metrics["first_divergence_offset"] is None
    assert clean.metrics["shared_prefix_ratio"] == 1.0

    unsorted_names = axioms.evaluate_ca3([tools_ok[1], tools_ok[0]])
    assert not unsorted_names.passed
    assert unsorted_names.violations[0].kind == "non_canonical_tool_order"

    unsorted_keys = axioms.evaluate_ca3([{"name": "alpha", "description": "A"}])
    assert not unsorted_keys.passed
    assert unsorted_keys.violations[0].kind == "non_canonical_schema_keys"

    cross_run_drift = axioms.evaluate_ca3(tools_ok, [tools_ok[1], tools_ok[0]])
    assert not cross_run_drift.passed
    assert cross_run_drift.violations[0].kind == "tool_order_drift_across_runs"
    assert cross_run_drift.metrics["first_divergence_offset"] is not None


def test_ca4_tail_isolation_blocks_and_text_markers() -> None:
    clean_blocks = axioms.evaluate_ca4(
        [
            {"id": "rules", "kind": "system_rules", "content": "Always verify."},
            {"id": "tools", "kind": "tool_schemas", "content": "[]"},
            {"id": "cut", "kind": "cache_breakpoint", "content": ""},
            {"id": "recall", "kind": "recall_digest", "content": "Recent memory."},
            {"id": "ctx", "kind": "additionalContext", "content": "Turn metadata."},
        ]
    )
    assert clean_blocks.passed

    interleaved = axioms.evaluate_ca4(
        [
            {"id": "rules", "kind": "system_rules", "content": "Always verify."},
            {"id": "ctx", "kind": "additionalContext", "content": "Turn metadata."},
            {"id": "tools", "kind": "tool_schemas", "content": "[]"},
        ]
    )
    assert not interleaved.passed
    assert interleaved.violations[0].axiom == "CA-4"
    assert interleaved.violations[0].kind == "dynamic_before_static_anchor"

    before_boundary = axioms.evaluate_ca4(
        [
            {"id": "rules", "kind": "system_rules", "content": "Rules."},
            {"id": "recall", "kind": "live_recall", "content": "Digest."},
            {"id": "cut", "kind": "static_boundary", "content": ""},
        ]
    )
    assert not before_boundary.passed
    assert before_boundary.violations[0].kind == "dynamic_before_boundary"


def test_ca4_recognizes_only_generic_dynamic_markers() -> None:
    """Pin the generic names so a project-specific alias cannot return unnoticed."""
    headings = ("Live Recall", "Recall Digest", "Turn Context", "Dynamic Context")
    tags = ("additionalContext", "additional_context", "recall_digest", "live_recall", "dynamic_context")
    markers = [f"# {h}" for h in headings] + [f"<{t}>" for t in tags] + ["additionalContext: x"]
    for marker in markers:
        res = axioms.evaluate_ca4(f"{marker}\nnote\n# System Rules\nBe brief.\n")
        assert [v.kind for v in res.violations] == ["dynamic_before_static_anchor"], marker

    # Exact sets: adding any project-specific heading or block kind fails here.
    pattern = axioms._TEXT_DYNAMIC_MARKER_RE.pattern
    assert pattern.rsplit("(?:", 1)[1].split(")", 1)[0].split("|") == list(headings)
    assert axioms.DYNAMIC_KINDS == {
        "additionalcontext",
        "additional_context",
        "recall_digest",
        "live_recall",
        "turn_context",
        "dynamic",
        "dynamic_tail",
        "dynamic_context",
        "ephemeral",
        "user_turn",
        "session_state",
    }

    # A project-named recall heading or kind gets no special treatment.
    assert axioms.evaluate_ca4("# Acme Notes recall\nnote\n# System Rules\nBe brief.\n").passed
    assert axioms.evaluate_ca4(
        [{"id": "a", "kind": "acme_notes_recall"}, {"id": "b", "kind": "system_rules"}]
    ).passed


def test_benchmark_28_scenarios_100pct_recall_0pct_fp() -> None:
    rep = axioms.run_benchmark()
    assert rep["schema"] == "cache-axioms-benchmark.v1"
    assert rep["scenarios_total"] == 28
    assert rep["scenarios_passed"] == 28
    assert rep["recall"] == 1.0
    assert rep["false_positive_rate"] == 0.0
    assert rep["false_negatives"] == 0
    assert rep["false_positives"] == 0


def test_four_axiom_weakening_mutants_are_caught() -> None:
    orig_bytes = AXIOMS_PATH.read_bytes()
    orig_hash = hashlib.sha256(orig_bytes).hexdigest()
    orig_text = orig_bytes.decode("utf-8")

    mutants = (
        (
            "mutant_ca1_disable_relative_age",
            "enforce_relative_age: bool = True",
            "enforce_relative_age: bool = False",
        ),
        (
            "mutant_ca2_disable_prefix_determinism",
            "enforce_prefix_determinism: bool = True",
            "enforce_prefix_determinism: bool = False",
        ),
        (
            "mutant_ca3_disable_cross_run_tools",
            "enforce_cross_run_tools: bool = True",
            "enforce_cross_run_tools: bool = False",
        ),
        (
            "mutant_ca4_disable_tail_isolation",
            "enforce_tail_isolation: bool = True",
            "enforce_tail_isolation: bool = False",
        ),
    )

    with tempfile.TemporaryDirectory() as td:
        for name, target, replacement in mutants:
            assert target in orig_text, f"mutant anchor missing for {name}"
            mutated_path = Path(td) / f"{name}.py"
            mutated_path.write_text(orig_text.replace(target, replacement, 1), encoding="utf-8")
            mod = _load_temp_module(mutated_path, f"test_pcl_{name}")
            rep = mod.run_benchmark()
            assert rep["false_negatives"] > 0, f"mutant {name} survived benchmark"

    assert hashlib.sha256(AXIOMS_PATH.read_bytes()).hexdigest() == orig_hash
