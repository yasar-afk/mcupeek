"""Unit tests for the mcupeek argparse CLI (no hardware, no serial)."""

import pytest

from mcupeek.cli import build_parser


def test_version_flag():
    ap = build_parser()
    with pytest.raises(SystemExit) as exc:
        ap.parse_args(["--version"])
    assert exc.value.code == 0


def test_unknown_subcommand_exits():
    ap = build_parser()
    with pytest.raises(SystemExit):
        ap.parse_args(["frobnicate"])


def test_no_subcommand_exits():
    ap = build_parser()
    with pytest.raises(SystemExit):
        ap.parse_args([])


def test_monitor_defaults():
    ap = build_parser()
    args = ap.parse_args(["monitor"])
    assert args.port is None
    assert args.baud == 115200
    assert args.no_panel is False
    assert args.raw is False
    assert args.log is None


def test_send_args():
    ap = build_parser()
    args = ap.parse_args(["send", "PING", "--wait", "2.5", "--repeat", "3"])
    assert args.cmd == "PING"
    assert args.wait == 2.5
    assert args.repeat == 3
    assert args.baud == 115200


def test_flash_read_args():
    ap = build_parser()
    args = ap.parse_args(
        ["flash", "read", "--size", "4MB", "--address", "0x1000", "-o", "x.bin"]
    )
    assert args.action == "read"
    assert args.size == "4MB"
    assert args.address == "0x1000"
    assert args.output == "x.bin"


def test_flash_write_requires_firmware_positional():
    ap = build_parser()
    args = ap.parse_args(["flash", "write", "fw.bin", "--yes"])
    assert args.action == "write"
    assert args.firmware == "fw.bin"
    assert args.yes is True


def test_flash_missing_action_exits():
    ap = build_parser()
    with pytest.raises(SystemExit):
        ap.parse_args(["flash"])


def test_upload_requires_fqbn():
    ap = build_parser()
    with pytest.raises(SystemExit):
        ap.parse_args(["upload", "some/dir"])


def test_upload_args():
    ap = build_parser()
    args = ap.parse_args(
        ["upload", "dir", "--fqbn", "esp8266:esp8266:nodemcuv2", "--compile-only"]
    )
    assert args.fqbn == "esp8266:esp8266:nodemcuv2"
    assert args.compile_only is True


def test_source_args():
    ap = build_parser()
    args = ap.parse_args(["source", "--file", "2", "--max-lines", "50"])
    assert args.dir is None
    assert args.file == 2
    assert args.max_lines == 50
