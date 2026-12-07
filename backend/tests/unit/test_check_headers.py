# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Verify declaration checks distinguish dependency inputs from generated locks."""

import runpy
from pathlib import Path

import pytest

CHECKER = runpy.run_path(
    str(Path(__file__).resolve().parents[3] / ".github" / "scripts" / "check_headers.py")
)


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("backend/requirements.in", True),
        ("backend/requirements-dev.in", True),
        ("backend/requirements.txt", False),
        ("backend/requirements-dev.txt", False),
    ],
)
def test_dependency_inputs_are_checked_but_generated_locks_are_exempt(
    path: str, expected: bool
) -> None:
    assert CHECKER["is_source_file"](path) is expected


def test_missing_input_declaration_fails_but_headerless_lock_is_ignored(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "requirements.in").write_text("fastapi==1.0\n", encoding="utf-8")
    (tmp_path / "requirements.txt").write_text("fastapi==1.0\n", encoding="utf-8")
    checker_globals = CHECKER["main"].__globals__
    monkeypatch.setitem(checker_globals, "REPO_ROOT", tmp_path)
    monkeypatch.setitem(
        checker_globals, "list_repository_files", lambda _: ["requirements.in", "requirements.txt"]
    )

    assert CHECKER["main"]([]) == 1
    output = capsys.readouterr().out
    assert "requirements.in:" in output
    assert "requirements.txt:" not in output
