"""Analysis caching must never hide a changed source tree from architecture checks."""

from pathlib import Path

import pytest

from tests.architecture.analysis import check_all, scan


def source_file(root: Path) -> Path:
    path = root / "media_house" / "modules" / "example" / "domain" / "record.py"
    path.parent.mkdir(parents=True)
    path.write_text("import decimal\n", encoding="utf-8")
    return path


def test_a_same_size_edit_is_checked_on_the_next_scan(tmp_path: Path) -> None:
    path = source_file(tmp_path)
    assert not check_all(scan(tmp_path))
    path.write_text("import sqlite3\n", encoding="utf-8")
    violations = check_all(scan(tmp_path))
    assert any("sqlite3" in violation for violation in violations)


def test_additions_and_deletions_are_visible_between_scans(tmp_path: Path) -> None:
    path = source_file(tmp_path)
    first = scan(tmp_path)
    added = path.with_name("other.py")
    added.write_text("import sqlite3\n", encoding="utf-8")
    assert len(scan(tmp_path)) == len(first) + 1
    path.unlink()
    added.unlink()
    assert scan(tmp_path) == {}


def test_callers_cannot_change_a_later_scan_by_mutating_its_mapping(tmp_path: Path) -> None:
    source_file(tmp_path)
    first = scan(tmp_path)
    expected_names = set(first)
    first.clear()
    assert set(scan(tmp_path)) == expected_names


def test_new_syntax_errors_are_not_hidden_by_previous_success(tmp_path: Path) -> None:
    path = source_file(tmp_path)
    assert scan(tmp_path)
    path.write_text("def broken(\n", encoding="utf-8")
    with pytest.raises(SyntaxError) as error:
        scan(tmp_path)
    assert error.value.filename == str(path)
