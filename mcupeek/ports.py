"""Serial port discovery, opening, and line reading.

All serial ports in mcupeek are opened through :func:`open_port` so the
hard-won CH340 timeout fix lives in exactly one place.
"""

from __future__ import annotations

import sys
import time
from dataclasses import dataclass
from typing import Optional

try:
    import serial
    from serial.tools import list_ports
except ImportError:  # pragma: no cover
    print("[ERROR] pyserial is not installed. Fix: pip install pyserial", file=sys.stderr)
    raise SystemExit(1)

# CH340 (0x1a86), CP210x (0x10c4), FTDI (0x0403), Espressif native USB (0x303A)
KNOWN_VIDS = (0x1A86, 0x10C4, 0x0403, 0x303A)
_FUZZY_KEYWORDS = ("USB", "SERIAL", "CH340", "CP210", "UART")


@dataclass
class PortInfo:
    device: str
    description: str
    vid: Optional[int] = None
    pid: Optional[int] = None
    manufacturer: Optional[str] = None
    serial_number: Optional[str] = None

    @property
    def is_known_board(self) -> bool:
        return self.vid in KNOWN_VIDS

    @property
    def matches_fuzzy(self) -> bool:
        blob = f"{self.description} {self.device} {self.manufacturer or ''}".upper()
        return any(k in blob for k in _FUZZY_KEYWORDS)


def list_port_infos() -> list[PortInfo]:
    infos = []
    for p in list_ports.comports():
        infos.append(
            PortInfo(
                device=p.device,
                description=p.description or "",
                vid=p.vid,
                pid=p.pid,
                manufacturer=p.manufacturer,
                serial_number=p.serial_number,
            )
        )
    return infos


def rank_ports(infos: list[PortInfo]) -> list[PortInfo]:
    """Known-VID boards first, then fuzzy matches, then the rest."""

    def key(info: PortInfo):
        if info.is_known_board:
            rank = 0
        elif info.matches_fuzzy:
            rank = 1
        else:
            rank = 2
        return (rank, info.device)

    return sorted(infos, key=key)


def find_port(spec: Optional[str]) -> str:
    """Resolve a port name, or auto-pick the best candidate.

    Raises SystemExit with a friendly message when nothing matches.
    """
    if spec:
        return spec.upper() if spec.upper().startswith("COM") else spec
    ranked = rank_ports(list_port_infos())
    for info in ranked:
        if info.is_known_board or info.matches_fuzzy:
            print(f"[PORT] auto-detected: {info.device} ({info.description})")
            return info.device
    print("[ERROR] No serial port found. Is the board plugged in? Or pass --port COMx.")
    print("       Ports seen:", [i.device for i in ranked] or "none")
    raise SystemExit(1)


def open_port(port: str, baud: int) -> "serial.Serial":
    """Open a port with the CH340-safe timeouts and flush boot garbage.

    timeout=0.15 + inter_byte_timeout=0.1: the CH340 driver can extend the
    total read timeout while bytes keep trickling (e.g. a dot every 250 ms
    never lets a plain timeout=0.3 fire, so read() blocks for 8+ seconds).
    The 100 ms inter-byte timeout returns the read in the gap between bytes.
    """
    try:
        ser = serial.Serial(port, baud, timeout=0.15, inter_byte_timeout=0.1)
    except FileNotFoundError:
        print(f"[ERROR] port {port} not found — is the board plugged in?", file=sys.stderr)
        raise SystemExit(1)
    except serial.SerialException as exc:
        print(f"[ERROR] cannot open {port}: {exc}", file=sys.stderr)
        print(
            "       Another program may hold the port (Arduino Serial Monitor, "
            "another terminal). Close it and retry.",
            file=sys.stderr,
        )
        raise SystemExit(1)
    time.sleep(0.3)
    ser.reset_input_buffer()  # drop auto-reset boot garbage
    return ser


class LineSplitter:
    """Accumulate bytes and yield complete lines (with partial-line support)."""

    def __init__(self) -> None:
        self._buf = b""

    def feed(self, chunk: bytes) -> list[str]:
        """Return complete lines contained in chunk + previous buffer."""
        self._buf += chunk
        lines: list[str] = []
        while b"\n" in self._buf:
            raw, self._buf = self._buf.split(b"\n", 1)
            line = raw.decode("utf-8", errors="replace").strip("\r")
            if line:
                lines.append(line)
        return lines

    def drain_partial(self) -> Optional[str]:
        """Return the pending no-newline buffer (for idle-flush), if any."""
        line = self._buf.decode("utf-8", errors="replace").strip("\r").strip()
        self._buf = b""
        return line or None


def read_lines(ser: "serial.Serial", duration: float) -> list[str]:
    """Read the port for `duration` seconds and return every complete line.

    Partial lines that never get a newline are flushed after 0.6 s of
    silence (some firmwares never emit '\\n').
    """
    splitter = LineSplitter()
    lines: list[str] = []
    deadline = time.monotonic() + duration
    last_data = time.monotonic()
    while time.monotonic() < deadline:
        chunk = ser.read(256)
        if chunk:
            last_data = time.monotonic()
            lines.extend(splitter.feed(chunk))
        elif (time.monotonic() - last_data) > 0.6:
            partial = splitter.drain_partial()
            if partial:
                lines.append(partial)
                last_data = time.monotonic()
    # end of window: collect whatever is pending
    partial = splitter.drain_partial()
    if partial:
        lines.append(partial)
    return lines
