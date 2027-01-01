"""The README commands that use examples/ must keep their documented results."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from prompt_cache_lint.cli import main

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def test_clean_examples_pass_and_timestamp_example_fails() -> None:
    assert main(["--strict", str(EXAMPLES / "after-run1.md"), str(EXAMPLES / "tools.json")]) == 0
    assert main(["--strict", "--bundle", str(EXAMPLES / "bundle.json")]) == 0
    assert main(["--strict", str(EXAMPLES / "before-run1.md")]) == 1


@pytest.mark.parametrize(("name", "shared", "size"), [("before", 40, 578), ("after", 595, 601)])
def test_readme_shared_prefix_figures(name: str, shared: int, size: int, capsys) -> None:
    a, b = (str(EXAMPLES / f"{name}-run{i}.md") for i in (1, 2))
    assert main(["--prefix-a", a, "--prefix-b", b, "--strict", "--json"]) == 1
    metrics = json.loads(capsys.readouterr().out)["axioms"]["CA-2"]["metrics"]
    assert (metrics["shared_prefix_bytes"], metrics["len_a_bytes"]) == (shared, size)
