"""Live serial monitor: timestamped lines, 1 s status panel, typed commands."""

from __future__ import annotations

import json
import sys
import threading
import time
from datetime import datetime
from typing import Optional

from . import ports

try:
    import serial
except ImportError:  # pragma: no cover
    print("[ERROR] pyserial is not installed. Fix: pip install pyserial", file=sys.stderr)
    raise SystemExit(1)


def now_str() -> str:
    return datetime.now().strftime("%H:%M:%S.%f")[:-3]


class MonitorState:
    """Thread-shared counters for the status panel."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.port = "?"
        self.rx_lines = 0
        self.tx_cmds = 0
        self.json_count = 0
        self.last_rx_ts = 0.0
        self.last_rx_line = ""
        self.last_send_ts = 0.0
        self.last_send_cmd = ""
        self.json_summary: Optional[str] = None
        self.error: Optional[str] = None

    def rx(self, line: str) -> None:
        with self.lock:
            self.rx_lines += 1
            self.last_rx_ts = time.monotonic()
            self.last_rx_line = line if len(line) <= 70 else line[:67] + "..."
            payload = _json_payload(line)
            if payload is not None:
                self.json_count += 1
                self.json_summary = _summarize_json(payload)

    def tx(self, cmd: str) -> None:
        with self.lock:
            self.tx_cmds += 1
            self.last_send_ts = time.monotonic()
            self.last_send_cmd = cmd

    def panel_line(self) -> str:
        with self.lock:
            t = time.monotonic()
            rx_age = f"{t - self.last_rx_ts:.1f}s ago" if self.last_rx_ts else "no data"
            tx_age = f"{t - self.last_send_ts:.1f}s ago" if self.last_send_ts else "-"
            extra = f"\n         json: {self.json_summary}" if self.json_summary else ""
            return (
                f"[PANEL ] {now_str()} | port={self.port} | "
                f"rx={self.rx_lines} (json={self.json_count}) tx={self.tx_cmds} | "
                f"last rx: {rx_age} | last cmd: '{self.last_send_cmd}' ({tx_age})\n"
                f"         last line: {self.last_rx_line or '-'}{extra}"
            )


def _json_payload(line: str) -> Optional[object]:
    """Return the parsed JSON if the line (or its tail) looks like JSON."""
    s = line.strip()
    if s.startswith("{") or s.startswith("["):
        try:
            return json.loads(s)
        except json.JSONDecodeError:
            return None
    # prefixed frames like: TLM {...}
    idx = s.find("{")
    if idx > 0:
        try:
            return json.loads(s[idx:])
        except json.JSONDecodeError:
            return None
    return None


def _summarize_json(payload: object) -> str:
    if isinstance(payload, dict):
        # prefer a nested "sys" object when present (telemetry-style frames)
        src = payload.get("sys") if isinstance(payload.get("sys"), dict) else payload
        parts = []
        for key in ("ip", "rssi", "heap", "uptime_s", "http_ok", "http_fail"):
            if key in src:
                parts.append(f"{key}={src[key]}")
        if not parts:
            items = list(payload.items())[:4]
            parts = [f"{k}={v}" for k, v in items]
        return " ".join(str(p) for p in parts)
    return str(payload)[:80]


def reader_loop(
    ser: "serial.Serial", state: MonitorState, log_file=None, raw: bool = False
) -> None:
    splitter = ports.LineSplitter()
    last_data = time.monotonic()
    while True:
        try:
            chunk = ser.read(256)
            if chunk:
                last_data = time.monotonic()
                for line in splitter.feed(chunk):
                    state.rx(line)
                    _emit(line if raw else f"[{now_str()}] << {line}", log_file)
            elif (time.monotonic() - last_data) > 0.6:
                partial = splitter.drain_partial()
                if partial:
                    state.rx(partial)
                    _emit(
                        partial if raw else f"[{now_str()}] << {partial}",
                        log_file,
                    )
                    last_data = time.monotonic()
        except serial.SerialException as exc:
            state.error = f"port closed: {exc}"
            _emit(
                f"[{now_str()}] [ERROR] {state.error} — device unplugged? "
                "retrying in 5 s",
                log_file,
            )
            time.sleep(5)
            try:
                ser.open()
                state.error = None
                _emit(f"[{now_str()}] port reopened: {ser.port}", log_file)
            except Exception as exc2:  # noqa: BLE001
                _emit(f"[{now_str()}] reopen failed ({exc2})", log_file)
                time.sleep(3)
        except Exception as exc:  # noqa: BLE001
            _emit(f"[{now_str()}] [ERROR] read: {exc}", log_file)
            time.sleep(1)


def input_loop(
    ser: "serial.Serial", state: MonitorState, log_file=None, raw: bool = False
) -> None:
    if not raw:
        print()
        print("=" * 72)
        print(" Type a command and press ENTER (e.g. PING, STATUS, HELP)")
        print(" Exit: Ctrl+C — any text is sent to the device as-is")
        print("=" * 72, flush=True)
    while True:
        try:
            cmd = input()
        except EOFError:
            break
        cmd = cmd.strip()
        if not cmd:
            continue
        try:
            ser.write((cmd + "\n").encode("utf-8"))
            ser.flush()
            state.tx(cmd)
            _emit(cmd if raw else f"[{now_str()}] >> {cmd}", log_file)
        except Exception as exc:  # noqa: BLE001
            _emit(
                f"send failed: {exc}" if raw else f"[{now_str()}] [ERROR] send failed: {exc}",
                log_file,
            )


def _emit(text: str, log_file) -> None:
    print(text, flush=True)
    if log_file is not None:
        log_file.write(text + "\n")
        log_file.flush()


def run(args) -> int:
    port = ports.find_port(args.port)
    print(f"[PORT] opening {port} ({args.baud})...")
    ser = ports.open_port(port, args.baud)

    state = MonitorState()
    state.port = port

    log_file = None
    if getattr(args, "log", None):
        log_file = open(args.log, "a", encoding="utf-8")

    threading.Thread(
        target=reader_loop, args=(ser, state, log_file, args.raw), daemon=True
    ).start()
    threading.Thread(
        target=input_loop, args=(ser, state, log_file, args.raw), daemon=True
    ).start()

    print()
    print("=== mcupeek live monitor ===")
    print(f"Port: {port} @ {args.baud} | type PING and press ENTER to test.")
    show_panel = not args.no_panel and not args.raw
    if show_panel:
        print("Panel refreshes every second. Exit: Ctrl+C\n")
    else:
        print("Panel disabled. Exit: Ctrl+C\n")

    try:
        while True:
            if show_panel:
                print(f"[{now_str()}] {state.panel_line()}", flush=True)
            time.sleep(1.0)
    except KeyboardInterrupt:
        print("\n[EXIT] monitor closed.")
    finally:
        try:
            ser.close()
        except Exception:  # noqa: BLE001
            pass
        if log_file is not None:
            log_file.close()
    return 0
