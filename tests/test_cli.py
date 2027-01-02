"""CLI and pre-commit entrypoint tests for prompt-cache-lint."""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tomllib

import prompt_cache_lint
from prompt_cache_lint.cli import HELP_EPILOG, main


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


def test_cli_help_epilog_strictly_on_help(tmp_path: Path, capsys) -> None:
    env = dict(os.environ)
    env["COLUMNS"] = "80"
    src_dir = str(Path(__file__).resolve().parents[1] / "src")
    env["PYTHONPATH"] = src_dir if not env.get("PYTHONPATH") else f"{src_dir}{os.pathsep}{env['PYTHONPATH']}"
    help_proc = subprocess.run(
        [sys.executable, "-m", "prompt_cache_lint", "--help"],
        capture_output=True,
        text=True,
        env=env,
        timeout=10,
    )
    assert help_proc.returncode == 0
    assert help_proc.stderr == ""
    assert HELP_EPILOG in help_proc.stdout.splitlines()

    clean_prompt = tmp_path / "clean.md"
    clean_prompt.write_text("# System Rules\nEffective date: 2026-12-30\n", encoding="utf-8")
    dirty_prompt = tmp_path / "dirty.md"
    dirty_prompt.write_text("# System Rules\nGenerated 2026-12-30T10:15:00Z\n", encoding="utf-8")

    for argv, expected_rc, is_json in (
        (["--strict", str(clean_prompt)], 0, False),
        (["--strict", "--json", str(clean_prompt)], 0, True),
        (["--strict", str(dirty_prompt)], 1, False),
        (["--strict", "--json", str(dirty_prompt)], 1, True),
        (["--benchmark", "--strict"], 0, False),
        (["--benchmark", "--strict", "--json"], 0, True),
    ):
        rc = main(argv)
        captured = capsys.readouterr()
        assert rc == expected_rc
        assert captured.err == ""
        assert "Docs and updates" not in captured.out
        assert "bookmark releases" not in captured.out
        if is_json:
            payload = json.loads(captured.out)
            assert isinstance(payload, dict)


def _parse_inline_yaml_list(manifest: str, key: str) -> list[str]:
    matches = re.findall(
        rf"^\s*{re.escape(key)}:\s*\[([^\]]*)\]\s*$",
        manifest,
        flags=re.MULTILINE,
    )
    assert len(matches) == 1
    return [item.strip() for item in matches[0].split(",") if item.strip()]


def test_pre_commit_hooks_manifest_defaults_to_markdown_and_text() -> None:
    manifest = (Path(__file__).resolve().parents[1] / ".pre-commit-hooks.yaml").read_text(
        encoding="utf-8"
    )
    assert _parse_inline_yaml_list(manifest, "types_or") == ["markdown", "text"]
    assert _parse_inline_yaml_list(manifest, "exclude_types") == ["json"]


def test_readme_pre_commit_snippets_pin_v0_1_2_and_opt_in_clears_exclude_types() -> None:
    readme = (Path(__file__).resolve().parents[1] / "README.md").read_text(encoding="utf-8")
    section_match = re.search(r"^## Pre-commit hook\r?\n(.*?)(?=^## |\Z)", readme, flags=re.MULTILINE | re.DOTALL)
    assert section_match is not None
    snippets = re.findall(r"```yaml\r?\n(.*?)```", section_match.group(1), flags=re.DOTALL)
    assert len(snippets) == 2

    default_snippet, opt_in_snippet = snippets
    assert "rev: v0.1.2" in default_snippet
    assert r"files: ^prompts/.*\.(md|txt)$" in default_snippet

    assert "rev: v0.1.2" in opt_in_snippet
    assert _parse_inline_yaml_list(opt_in_snippet, "types_or") == ["markdown", "text", "json"]
    assert _parse_inline_yaml_list(opt_in_snippet, "exclude_types") == []
    assert r"files: ^(prompts/.*\.(md|txt)|prompts/tools\.json)$" in opt_in_snippet
    assert "rev: v0.1.1" not in readme


def test_package_version_matches_pyproject_and_cli_version() -> None:
    repo_root = Path(__file__).resolve().parents[1]
    pyproject = tomllib.loads((repo_root / "pyproject.toml").read_text(encoding="utf-8"))
    version = pyproject["project"]["version"]
    assert version == prompt_cache_lint.__version__ == "0.1.2"

    env = dict(os.environ)
    src_dir = str(repo_root / "src")
    env["PYTHONPATH"] = src_dir if not env.get("PYTHONPATH") else f"{src_dir}{os.pathsep}{env['PYTHONPATH']}"
    proc = subprocess.run(
        [sys.executable, "-m", "prompt_cache_lint", "--version"],
        capture_output=True,
        text=True,
        env=env,
        timeout=10,
    )
    assert proc.returncode == 0
    assert proc.stderr == ""
    assert proc.stdout.strip() == f"prompt-cache-lint {version}"
