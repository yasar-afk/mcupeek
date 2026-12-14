"""Unit tests for mcupeek.ports port discovery/ranking (no hardware)."""

import pytest

from mcupeek.ports import PortInfo, find_port, list_port_infos, rank_ports


def _p(device, desc, vid=None, manufacturer=None):
    return PortInfo(
        device=device,
        description=desc,
        vid=vid,
        pid=0x7523 if vid else None,
        manufacturer=manufacturer,
    )


def test_known_vid_ranks_first():
    ports = [
        _p("COM5", "Intel AMT SOL", vid=0x8086),
        _p("COM3", "CH340 Serial COM3", vid=0x1A86),
        _p("COM7", "USB-SERIAL CH340"),
    ]
    ranked = rank_ports(ports)
    assert ranked[0].device == "COM3"  # known VID beats everything
    assert ranked[1].device == "COM7"  # fuzzy beats unknown VID
    assert ranked[2].device == "COM5"


def test_fuzzy_matches_usb_serial_keywords():
    ports = [_p("COM9", "USB-SERIAL Adapter")]
    ranked = rank_ports(ports)
    assert ranked[0].matches_fuzzy


def test_empty_list_ranked():
    assert rank_ports([]) == []


def test_find_port_explicit_passthrough():
    assert find_port("com3") == "COM3"
    assert find_port("COM12") == "COM12"


def test_find_port_autopick(monkeypatch):
    fake = [_p("COM5", "Intel", vid=0x8086), _p("COM3", "CH340", vid=0x1A86)]
    monkeypatch.setattr("mcupeek.ports.list_port_infos", lambda: fake)
    assert find_port(None) == "COM3"


def test_find_port_no_candidates_exits(monkeypatch):
    monkeypatch.setattr("mcupeek.ports.list_port_infos", lambda: [])
    with pytest.raises(SystemExit):
        find_port(None)


def test_list_port_infos_smoke(monkeypatch):
    # should not crash even with zero real ports
    assert isinstance(list_port_infos(), list)
