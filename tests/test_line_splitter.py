"""Unit tests for mcupeek.ports.LineSplitter."""

from mcupeek.ports import LineSplitter


def test_basic_lines():
    s = LineSplitter()
    assert s.feed(b"a\nb\r\n") == ["a", "b"]


def test_split_across_chunks():
    s = LineSplitter()
    assert s.feed(b"par") == []
    assert s.feed(b"tial\n") == ["partial"]


def test_empty_lines_skipped():
    s = LineSplitter()
    assert s.feed(b"\n\n  \n") == ["  "]  # whitespace-only kept, truly empty dropped


def test_drain_partial():
    s = LineSplitter()
    assert s.feed(b"hello") == []
    assert s.drain_partial() == "hello"
    assert s.drain_partial() is None  # buffer cleared


def test_drain_partial_empty():
    assert LineSplitter().drain_partial() is None


def test_bad_utf8_replaced():
    s = LineSplitter()
    lines = s.feed(b"\xff\xfe\n")
    assert len(lines) == 1
    assert "�" in lines[0]


def test_crlf_normalized():
    s = LineSplitter()
    assert s.feed(b"line1\r\nline2\r\n") == ["line1", "line2"]


def test_multiple_lines_one_chunk():
    s = LineSplitter()
    assert s.feed(b"1\n2\n3\n") == ["1", "2", "3"]
