"""mcupeek command-line interface."""

from __future__ import annotations

import argparse
import json
import sys
import time

from . import __version__, ports


def _add_serial_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("--port", default=None, help="serial port (default: auto-detect)")
    p.add_argument("--baud", type=int, default=115200, help="baud rate (default: 115200)")


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="mcupeek",
        description=(
            "Peek into any Arduino/ESP board over USB serial: "
            "monitor, chip info, flash dump, sketch source."
        ),
    )
    ap.add_argument("--version", action="version", version=f"mcupeek {__version__}")
    sub = ap.add_subparsers(dest="command", required=True)

    p = sub.add_parser("ports", help="list serial ports")
    p.set_defaults(func=cmd_ports)

    p = sub.add_parser("monitor", help="live serial terminal with status panel")
    _add_serial_args(p)
    p.add_argument("--no-panel", action="store_true", help="disable the 1 s status panel")
    p.add_argument("--log", default=None, metavar="FILE", help="mirror all output to FILE")
    p.add_argument("--raw", action="store_true", help="no timestamps/panel, pure passthrough")
    p.set_defaults(func=_run_monitor)

    p = sub.add_parser("send", help="send one command and print the reply")
    _add_serial_args(p)
    p.add_argument("cmd", help="command to send (e.g. PING)")
    p.add_argument("--wait", type=float, default=1.0, help="seconds to collect a reply (default 1.0)")
    p.add_argument("--repeat", type=int, default=1, help="send the command N times (default 1)")
    p.add_argument("--interval", type=float, default=0.5, help="seconds between repeats")
    p.add_argument("--json", action="store_true", help="pretty-print JSON replies")
    p.add_argument("--raw", action="store_true", help="print replies only (no >> / << prefixes)")
    p.set_defaults(func=cmd_send)

    p = sub.add_parser("info", help="board identity: port, boot banner, chip, capability probe")
    _add_serial_args(p)
    p.set_defaults(func=_run_info)

    p = sub.add_parser("flash", help="read/write flash via esptool (ESP boards)")
    fsub = p.add_subparsers(dest="action", required=True)

    fr = fsub.add_parser("read", help="dump flash to a .bin file (read-only)")
    _add_serial_args(fr)
    fr.add_argument("--address", default="0x0", help="start address (default 0x0)")
    fr.add_argument("--size", default=None, help="size: 4MB | 0x100000 | bytes (default: auto)")
    fr.add_argument("-o", "--output", default=None, help="output file (default: auto-named)")
    fr.set_defaults(func=_run_flash)

    fw = fsub.add_parser("write", help="write a firmware binary (requires --yes)")
    _add_serial_args(fw)
    fw.add_argument("firmware", help="path to .bin firmware")
    fw.add_argument("--address", default="0x0", help="flash address (default 0x0)")
    fw.add_argument("--yes", action="store_true", help="confirm the write (required)")
    fw.add_argument("--erase", action="store_true", help="erase-flash before writing")
    fw.set_defaults(func=_run_flash)

    p = sub.add_parser("source", help="list and display local sketch source files")
    p.add_argument("dir", nargs="?", default=None, help="sketch directory (default: auto)")
    p.add_argument("--file", type=int, default=None, metavar="N", help="print file #N")
    p.add_argument("--all", action="store_true", help="print every source file")
    p.add_argument("--no-content", action="store_true", help="listing only")
    p.add_argument("--max-lines", type=int, default=300, help="line cap (default 300)")
    p.set_defaults(func=_run_source)

    p = sub.add_parser("upload", help="compile+upload via arduino-cli (if installed)")
    p.add_argument("dir", help="sketch directory")
    p.add_argument("--fqbn", required=True, help="board FQBN, e.g. esp8266:esp8266:nodemcuv2")
    p.add_argument("--port", default=None, help="serial port (default: auto-detect)")
    p.add_argument("--compile-only", action="store_true", help="build only, do not flash")
    p.add_argument("--verify", action="store_true", help="verify after upload (-t)")
    p.add_argument("--cli", default=None, help="path to arduino-cli")
    p.add_argument("--verbose", action="store_true", help="verbose arduino-cli output")
    p.set_defaults(func=_run_upload)

    return ap


# ---------------------------------------------------------------- subcommands


def cmd_ports(args) -> int:
    infos = ports.rank_ports(ports.list_port_infos())
    if not infos:
        print("No serial ports found.")
        return 1
    auto = None
    for info in infos:
        if info.is_known_board or info.matches_fuzzy:
            auto = info.device
            break
    for info in infos:
        vid = f"{info.vid:04x}" if info.vid is not None else "----"
        pid = f"{info.pid:04x}" if info.pid is not None else "----"
        mark = "  <- auto-pick" if info.device == auto else ""
        print(
            f"  {info.device:<8} {info.description[:38]:<38} "
            f"VID={vid} PID={pid}{mark}"
        )
    if auto:
        print(f"{len(infos)} port(s); auto-select would use {auto}")
    else:
        print(f"{len(infos)} port(s); no auto-pick candidate — pass --port")
    return 0


def cmd_send(args) -> int:
    port = ports.find_port(args.port)
    ser = ports.open_port(port, args.baud)
    try:
        for i in range(args.repeat):
            if i:
                time.sleep(args.interval)
            if not args.raw:
                print(f">> {args.cmd}")
            ser.write((args.cmd + "\n").encode("utf-8"))
            ser.flush()
            lines = ports.read_lines(ser, args.wait)
            for line in lines:
                if args.raw:
                    print(line)
                elif args.json:
                    payload = _maybe_json(line)
                    if payload is not None:
                        print(json.dumps(payload, indent=2, ensure_ascii=False))
                    else:
                        print(f"<< {line}")
                else:
                    print(f"<< {line}")
        return 0
    finally:
        try:
            ser.close()
        except Exception:  # noqa: BLE001
            pass


def _maybe_json(line: str):
    s = line.strip()
    idx = s.find("{")
    if idx < 0:
        return None
    try:
        return json.loads(s[idx:])
    except json.JSONDecodeError:
        return None


def _run_monitor(args) -> int:
    from . import monitor

    return monitor.run(args)


def _run_info(args) -> int:
    from . import probe

    return probe.run(args)


def _run_flash(args) -> int:
    from . import flash

    return flash.run(args)


def _run_source(args) -> int:
    from . import source

    return source.run(args)


def _run_upload(args) -> int:
    from . import upload

    return upload.run(args)


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except KeyboardInterrupt:
        print("\n[EXIT]")
        return 130


if __name__ == "__main__":
    sys.exit(main())
