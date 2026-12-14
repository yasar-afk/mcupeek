"""Unit tests for esptool output parsers (fixture = real captured COM3 output)."""

from mcupeek.probe import (
    esptool_failed,
    format_size,
    parse_chip_info,
    parse_flash_size,
)
from mcupeek.flash import _parse_size_arg

# Real esptool v5.7 output captured from the ModemCU v3 (ESP8266, COM3).
CHIP_ID_OUT = """\
esptool v5.7.0
Serial port COM3:
Connecting....
Chip is ESP8266EX
Features: Wi-Fi
Crystal is 26MHz
MAC: bc:dd:c2:fe:d5:e6
Uploading stub...
Running stub...
Stub running.
Chip ID: 0x00fed5e6
Hard resetting via RTS pin...
"""

FLASH_ID_OUT = """\
esptool v5.7.0
Serial port COM3:
Connecting....
Chip is ESP8266EX
Features: Wi-Fi
Crystal is 26MHz
MAC: bc:dd:c2:fe:d5:e6
Uploading stub...
Running stub...
Stub running.
Manufacturer: 68
Device: 4016
Detected flash size: 4MB
Hard resetting via RTS pin...
"""


def test_parse_flash_size_mb():
    assert parse_flash_size("Detected flash size: 4MB") == 4 * 1024 * 1024


def test_parse_flash_size_kb():
    assert parse_flash_size("Detected flash size: 256KB") == 256 * 1024


def test_parse_flash_size_missing():
    assert parse_flash_size("nothing here") is None


def test_parse_chip_info_from_chip_id_output():
    info = parse_chip_info(CHIP_ID_OUT)
    assert info["chip_type"] == "ESP8266EX"
    assert info["mac"] == "bc:dd:c2:fe:d5:e6"
    assert info["chip_id"] == "0x00fed5e6"
    assert info["features"] == "Wi-Fi"


def test_parse_chip_info_from_flash_id_output():
    info = parse_chip_info(FLASH_ID_OUT)
    assert info["flash_size"] == 4 * 1024 * 1024
    assert info["manufacturer"] == 68
    assert info["device"] == 4016
    assert info["mac"] == "bc:dd:c2:fe:d5:e6"


def test_parse_chip_info_chip_type_variant():
    # some esptool versions print "Chip type: ..." instead of "Chip is ..."
    text = "Chip type: ESP32-S3\nMAC: aa:bb:cc:dd:ee:ff\n"
    info = parse_chip_info(text)
    assert info["chip_type"] == "ESP32-S3"
    assert info["mac"] == "aa:bb:cc:dd:ee:ff"


def test_esptool_failed_detection():
    assert esptool_failed("ERROR: A fatal error occurred: Failed to connect")
    assert esptool_failed("No serial data received")
    assert not esptool_failed(CHIP_ID_OUT)


def test_format_size():
    assert format_size(4 * 1024 * 1024) == "4MB"
    assert format_size(256 * 1024) == "256KB"
    assert format_size(1234) == "1234B"


def test_parse_size_arg_formats():
    assert _parse_size_arg("4MB") == 4 * 1024 * 1024
    assert _parse_size_arg("0x1000") == 4096
    assert _parse_size_arg("4096") == 4096
    assert _parse_size_arg("256kb") == 256 * 1024
