"""Unit tests for mcupeek.source sketch discovery (uses tmp_path, no hardware)."""

import pytest

from mcupeek.source import find_sketch_dir, list_sources


def _make_sketch(root, name="Blink", files=("Blink.ino", "utils.h")):
    d = root / name
    d.mkdir()
    for f in files:
        (d / f).write_text("// sample\n", encoding="utf-8")
    return d


def test_find_sketch_dir_explicit(tmp_path):
    d = _make_sketch(tmp_path)
    assert find_sketch_dir(str(d)) == d


def test_find_sketch_dir_explicit_missing(tmp_path):
    with pytest.raises(SystemExit):
        find_sketch_dir(str(tmp_path / "nope"))


def test_find_sketch_dir_no_ino(tmp_path):
    empty = tmp_path / "empty"
    empty.mkdir()
    with pytest.raises(SystemExit):
        find_sketch_dir(str(empty))


def test_find_sketch_dir_autodetect_subdir(tmp_path, monkeypatch):
    _make_sketch(tmp_path, "MySketch", ("MySketch.ino",))
    monkeypatch.chdir(tmp_path)
    found = find_sketch_dir(None)
    assert found.name == "MySketch"


def test_find_sketch_dir_autodetect_none(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit):
        find_sketch_dir(None)


def test_primary_matches_folder_name(tmp_path):
    d = _make_sketch(tmp_path, "Blink", ("Other.ino", "Blink.ino"))
    files = list_sources(d)
    assert files[0].name == "Blink.ino"  # folder-name match wins


def test_primary_defaults_alphabetical(tmp_path):
    d = _make_sketch(tmp_path, "Sk", ("Beta.ino", "Alpha.ino"))
    files = list_sources(d)
    assert files[0].name == "Alpha.ino"
    # sources sorted: inos first, then others
    assert [f.name for f in files] == ["Alpha.ino", "Beta.ino"]
