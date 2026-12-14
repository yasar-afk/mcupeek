"""`mcupeek flash read|write` — esptool subprocess wrappers.

read  = never modifies the board (no confirmation needed)
write = requires an explicit --yes (can brick the board if wrong)
"""

from __future__ import annotations

import time
from datetime import datetime
from pathlib import Path

from .probe import format_size, parse_chip_info, parse_flash_size, run_esptool


def _detect_size_and_mac(port: str) -> tuple[int | None, str | None]:
    rc, out = run_esptool(["--port", port, "flash-id"], timeout=30)
    if rc != 0:
        return None, None
    info = parse_chip_info(out)
    return info.get("flash_size"), info.get("mac")


def _parse_size_arg(text: str) -> int:
    """Accept '4MB', '0x100000', '1048576'."""
    t = text.strip().lower()
    if t.startswith("0x"):
        return int(t, 16)
    if t.endswith("mb"):
        return int(float(t[:-2]) * 1024 * 1024)
    if t.endswith("kb"):
        return int(float(t[:-2]) * 1024)
    return int(t)


def cmd_read(args) -> int:
    port = args.port
    if not port:
        from . import ports

        port = ports.find_port(None)

    size: int | None = None
    mac: str | None = None

    if args.size:
        size = _parse_size_arg(args.size)
        print(f"[flash] using --size {args.size} ({format_size(size)})")
    else:
        print("[flash] detecting flash size via esptool flash-id ...")
        detected, mac = _detect_size_and_mac(port)
        if detected is None:
            print("[ERROR] could not detect flash size (esptool failed).")
            print("        Pass --size explicitly (e.g. --size 4MB).")
            return 1
        size = detected
        print(f"[flash] detected flash size: {format_size(size)}")

    address = int(args.address, 0)
    if args.output:
        out_path = Path(args.output)
    else:
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        mac_part = (mac or "unknown").replace(":", "")
        out_path = Path(f"mcupeek-flash-{mac_part}-{stamp}.bin")

    end = address + size
    print(
        f"[read] {address:#010x} .. {end:#010x} ({format_size(size)}) -> {out_path}"
    )
    print("[read] reading does NOT modify the device.")
    t0 = time.monotonic()
    rc, out = run_esptool(
        [
            "--port",
            port,
            "read-flash",
            hex(address),
            hex(size),
            str(out_path),
        ],
        timeout=600,
    )
    if rc != 0:
        print("[ERROR] read-flash failed:")
        print(out)
        return 1
    elapsed = time.monotonic() - t0
    actual = out_path.stat().st_size if out_path.exists() else 0
    print(f"[read] done in {elapsed:.1f}s, {actual} bytes -> {out_path}")
    return 0


def cmd_write(args) -> int:
    firmware = Path(args.firmware)
    if not firmware.is_file():
        print(f"[ERROR] firmware file not found: {firmware}")
        return 1

    address = int(args.address, 0)
    size = firmware.stat().st_size

    if not args.yes:
        print("[WRITE REFUSED] this will overwrite flash on your board:")
        print(f"    port    : {args.port or '(auto)'}")
        print(f"    address : {address:#010x}")
        print(f"    file    : {firmware} ({size} bytes)")
        print(
            "Re-run with --yes to write. A wrong address/firmware can brick "
            "your board."
        )
        return 2

    from . import ports

    port = args.port
    if not port:
        port = ports.find_port(None)

    print(f"[write] WARNING: writing {address:#010x} with {firmware.name} "
          f"({size} bytes) on {port}")
    print("[write] keep the board powered and do not unplug the USB cable.")

    if args.erase:
        print("[write] erase-flash ...")
        rc, out = run_esptool(["--port", port, "erase-flash"], timeout=120)
        if rc != 0:
            print("[ERROR] erase-flash failed:")
            print(out)
            return 1

    rc, out = run_esptool(
        ["--port", port, "write-flash", hex(address), str(firmware)],
        timeout=300,
    )
    if rc != 0:
        print("[ERROR] write-flash failed:")
        print(out)
        if "could not open" in out.lower() or "Access is denied" in out:
            print(
                "Hint: close mcupeek monitor / Arduino Serial Monitor — "
                "only one program can hold a COM port."
            )
        return 1
    print("[write] done. Device will reset.")
    return 0


def run(args) -> int:
    if args.action == "read":
        return cmd_read(args)
    if args.action == "write":
        return cmd_write(args)
    print("[ERROR] unknown flash action")
    return 1
