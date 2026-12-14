"""`mcupeek info` — four-phase board identity probe.

Phases (each fail-soft — one failure never aborts the rest):
  A. serial-port identity (pyserial)
  B. boot banner via DTR/RTS reset + PING/HELP capability probe
  C. Espressif chip details via esptool subprocess
  D. graceful degradation message for non-ESP boards
"""

from __future__ import annotations

import re
import subprocess
import sys
import time
from typing import Optional

from . import ports

# --------------------------------------------------------------------------
# esptool subprocess helper (shared with flash.py)
# --------------------------------------------------------------------------

_ESPtool_MISSING_HINT = (
    "esptool is not installed — ESP chip detection unavailable.\n"
    "       Fix: pip install 'mcupeek[esp]'  (or: pip install esptool)"
)


def run_esptool(args_list: list[str], timeout: int = 30) -> tuple[int, str]:
    """Run `python -m esptool <args>` and return (returncode, combined output)."""
    cmd = [sys.executable, "-m", "esptool"] + args_list
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
    except FileNotFoundError:
        return 127, _ESPtool_MISSING_HINT
    except subprocess.TimeoutExpired:
        return 124, f"esptool timed out after {timeout}s: {' '.join(cmd)}"
    out = (proc.stdout or "") + (proc.stderr or "")
    if "No module named esptool" in out:
        return 127, _ESPtool_MISSING_HINT
    return proc.returncode, out


# --------------------------------------------------------------------------
# parsers (pure — unit tested against real captured output)
# --------------------------------------------------------------------------

_CHIP_RE = re.compile(r"^(?:Chip type:|Chip is)\s+(\S+)", re.M)
_MAC_RE = re.compile(r"^MAC:\s+([0-9a-fA-F:]{17})", re.M)
_CHIP_ID_RE = re.compile(r"^Chip\s*ID:\s+(0x[0-9a-fA-F]+)", re.M | re.I)
_FLASH_SIZE_RE = re.compile(r"^Detected flash size:\s+(\d+)\s*(KB|MB)", re.M | re.I)
_MFR_RE = re.compile(r"^Manufacturer:\s+(\d+)", re.M)
_DEV_RE = re.compile(r"^Device:\s+(\d+)", re.M)
_FEATURES_RE = re.compile(r"^Features:\s+(.+)", re.M)


def parse_flash_size(text: str) -> Optional[int]:
    """Parse 'Detected flash size: 4MB' → bytes. None if not found."""
    m = _FLASH_SIZE_RE.search(text)
    if not m:
        return None
    value = int(m.group(1))
    unit = m.group(2).upper()
    return value * (1024 * 1024 if unit == "MB" else 1024)


def parse_chip_info(text: str) -> dict:
    """Extract chip type / MAC / chip ID / flash size / manufacturer from esptool output."""
    info: dict = {}
    m = _CHIP_RE.search(text)
    if m:
        info["chip_type"] = m.group(1)
    m = _MAC_RE.search(text)
    if m:
        info["mac"] = m.group(1).lower()
    m = _CHIP_ID_RE.search(text)
    if m:
        info["chip_id"] = m.group(1).lower()
    m = _FEATURES_RE.search(text)
    if m:
        info["features"] = m.group(1).strip()
    size = parse_flash_size(text)
    if size is not None:
        info["flash_size"] = size
    m = _MFR_RE.search(text)
    if m:
        info["manufacturer"] = int(m.group(1))
    m = _DEV_RE.search(text)
    if m:
        info["device"] = int(m.group(1))
    return info


_ESP_FAIL_RE = re.compile(
    r"Failed to connect|No serial data received|Wrong chip id|is not an ESP|"
    r"Unsupported target|A fatal error occurred",
    re.I,
)


def esptool_failed(text: str) -> bool:
    return bool(_ESP_FAIL_RE.search(text))


def format_size(n: int) -> str:
    if n >= 1024 * 1024 and n % (1024 * 1024) == 0:
        return f"{n // (1024 * 1024)}MB"
    if n >= 1024 and n % 1024 == 0:
        return f"{n // 1024}KB"
    return f"{n}B"


# --------------------------------------------------------------------------
# phases
# --------------------------------------------------------------------------


def _phase_port_identity(port: str) -> Optional[ports.PortInfo]:
    print("── Port ─────────────────────────────────────────")
    for info in ports.list_port_infos():
        if info.device.upper() == port.upper():
            print(f"device       : {info.device}")
            print(f"description : {info.description}")
            vid = f"{info.vid:04x}" if info.vid is not None else "?"
            pid = f"{info.pid:04x}" if info.pid is not None else "?"
            print(f"VID:PID      : {vid}:{pid}")
            print(f"manufacturer : {info.manufacturer or '?'}")
            print(f"serial no    : {info.serial_number or '?'}")
            print()
            return info
    print(f"{port} not found in port list (still trying to open it)")
    print()
    return None


def _phase_banner_and_probe(port: str, baud: int) -> None:
    print("── Boot banner (DTR/RTS reset, 2.5 s) ───────────")
    ser = ports.open_port(port, baud)
    try:
        # classic auto-reset dance (works for ESP and AVR auto-reset)
        ser.dtr = False
        ser.rts = True
        time.sleep(0.1)
        ser.rts = False
        ser.dtr = False
        time.sleep(0.05)
        ser.reset_input_buffer()
        banner = ports.read_lines(ser, 2.5)
        if banner:
            for line in banner:
                print(line)
        else:
            print("(no output captured — board may not auto-reset)")
        print()

        time.sleep(1.0)  # let the application boot
        print("── Firmware capability probe ────────────────────")
        ser.reset_input_buffer()
        ser.write(b"PING\n")
        ser.flush()
        replies = ports.read_lines(ser, 1.0)
        pong = next((r for r in replies if "PONG" in r.upper()), None)
        if pong:
            print(f"PING -> {pong}                          OK")
        else:
            print("PING -> no reply                        (silent firmware)")

        ser.reset_input_buffer()
        ser.write(b"HELP\n")
        ser.flush()
        help_lines = ports.read_lines(ser, 1.0)
        if help_lines:
            first = help_lines[0]
            print(f"HELP -> {len(help_lines)} line(s): {first[:60]}")
        else:
            print("HELP -> no reply")

        # any streaming JSON observed during the banner window?
        jsonish = [
            l
            for l in banner + replies + help_lines
            if ("{" in l and "}" in l)
        ]
        if jsonish:
            print(f"streaming  : JSON-bearing lines observed ({len(jsonish)})")
        print()
    finally:
        try:
            ser.close()
        except Exception:  # noqa: BLE001
            pass


def _phase_esptool(port: str) -> None:
    print("── Espressif chip (esptool) ─────────────────────")
    rc, out = run_esptool(["--port", port, "chip-id"], timeout=30)
    if rc == 127:
        print(_ESPtool_MISSING_HINT)
        print()
        return
    if rc != 0 or esptool_failed(out):
        print("esptool could not identify a chip — normal for non-ESP boards")
        print("(AVR/STM32/etc. don't speak the ESP ROM protocol).")
        print("Tip: use `mcupeek monitor` + HELP/STATUS to interrogate it.")
        print()
        return
    info = parse_chip_info(out)
    # flash-id adds size/manufacturer (and a second chance at MAC)
    rc2, out2 = run_esptool(["--port", port, "flash-id"], timeout=30)
    if rc2 == 0:
        info.update({k: v for k, v in parse_chip_info(out2).items() if v is not None})
    if "chip_type" in info:
        print(f"chip type : {info['chip_type']}")
    if "features" in info:
        print(f"features  : {info['features']}")
    if "chip_id" in info:
        print(f"chip ID   : {info['chip_id']}")
    if "mac" in info:
        print(f"MAC       : {info['mac']}")
    if "flash_size" in info:
        extra = ""
        if "manufacturer" in info:
            extra = f" (manufacturer={info['manufacturer']}"
            if "device" in info:
                extra += f" device={info['device']}"
            extra += ")"
        print(f"flash     : {format_size(info['flash_size'])}{extra}")
    if not info:
        print("(esptool ran but no known fields matched its output)")
    print()


def run(args) -> int:
    port = ports.find_port(args.port)
    _phase_port_identity(port)
    try:
        _phase_banner_and_probe(port, args.baud)
    except SystemExit:
        raise
    except Exception as exc:  # noqa: BLE001
        print(f"(banner/probe failed: {exc})")
        print()
    _phase_esptool(port)
    return 0
