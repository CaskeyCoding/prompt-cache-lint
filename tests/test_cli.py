"""CLI and pre-commit entrypoint tests for prompt-cache-lint."""

from __future__ import annotations

import json
from pathlib import Path

from prompt_cache_lint.cli import main


def test_cli_benchmark_strict_and_json(capsys) -> None:
    rc = main(["--benchmark", "--json", "--strict"])
    assert rc == 0
    rep = json.loads(capsys.readouterr().out)
    assert rep["schema"] == "cache-axioms-benchmark.v1"
    assert rep["scenarios_passed"] == rep["scenarios_total"] == 28


def test_cli_prefix_a_and_prefix_b_exit_codes(tmp_path: Path, capsys) -> None:
    p_a = tmp_path / "a.txt"
    p_b = tmp_path / "b.txt"
    p_a.write_text('{"alpha":1,"beta":2}\n', encoding="utf-8")
    p_b.write_text('{"beta":2,"alpha":1}\n', encoding="utf-8")

    # Advisory mode returns 0 even with a violation.
    rc_advisory = main(["--prefix-a", str(p_a), "--prefix-b", str(p_b), "--json"])
    assert rc_advisory == 0
    assert json.loads(capsys.readouterr().out)["passed"] is False

    # Strict mode returns 1 on violation.
    rc_strict = main(["--prefix-a", str(p_a), "--prefix-b", str(p_b), "--json", "--strict"])
    assert rc_strict == 1
    payload = json.loads(capsys.readouterr().out)
    assert payload["passed"] is False
    assert payload["axioms"]["CA-2"]["metrics"]["first_divergence_offset"] == 2

    # Clean match returns 0 in strict mode.
    p_b.write_text('{"alpha":1,"beta":2}\n', encoding="utf-8")
    rc_ok = main(["--prefix-a", str(p_a), "--prefix-b", str(p_b), "--json", "--strict"])
    assert rc_ok == 0
    assert json.loads(capsys.readouterr().out)["passed"] is True


def test_cli_positional_files_for_precommit_mode(tmp_path: Path, capsys) -> None:
    clean_prompt = tmp_path / "system.md"
    clean_prompt.write_text(
        "# System Rules\nEffective date: 2026-12-30\n<!-- DYNAMIC_TAIL -->\nUpdated 5m ago\n",
        encoding="utf-8",
    )
    canonical_tools = tmp_path / "tools.json"
    canonical_tools.write_text(
        json.dumps(
            [
                {"description": "List files", "name": "list_files"},
                {"description": "Read file", "name": "read_file"},
            ],
            sort_keys=True,
        ),
        encoding="utf-8",
    )

    rc_clean = main(["--strict", "--json", str(clean_prompt), str(canonical_tools)])
    assert rc_clean == 0
    rep_clean = json.loads(capsys.readouterr().out)
    assert rep_clean["passed"] is True
    assert rep_clean["files_checked"] == 2

    dirty_prompt = tmp_path / "dirty.md"
    dirty_prompt.write_text(
        "# System Rules\nGenerated 2026-12-30T10:15:00Z\n",
        encoding="utf-8",
    )
    rc_dirty = main(["--strict", "--json", str(clean_prompt), str(dirty_prompt)])
    assert rc_dirty == 1
    rep_dirty = json.loads(capsys.readouterr().out)
    assert rep_dirty["passed"] is False
    assert rep_dirty["violation_count"] == 1
    assert rep_dirty["violations"][0]["axiom"] == "CA-1"


def test_cli_usage_and_io_errors_exit_two(tmp_path: Path, capsys) -> None:
    assert main([]) == 2
    assert "ERROR:" in capsys.readouterr().err

    missing = tmp_path / "does_not_exist.md"
    assert main(["--strict", str(missing)]) == 2
    assert "ERROR:" in capsys.readouterr().err

    prompt_file = tmp_path / "p.md"
    prompt_file.write_text("# System Rules\n", encoding="utf-8")
    assert main(["--prefix-a", str(prompt_file), str(prompt_file)]) == 2
    assert "ERROR:" in capsys.readouterr().err
