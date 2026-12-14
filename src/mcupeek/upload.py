"""`mcupeek upload` — thin wrapper around arduino-cli compile + upload."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def find_arduino_cli(override: str | None = None) -> str | None:
    if override:
        return override if Path(override).is_file() else None
    local = Path(os.environ.get("LOCALAPPDATA", "")) / "arduino-cli" / "arduino-cli.exe"
    if local.is_file():
        return str(local)
    return shutil.which("arduino-cli")


def run(args) -> int:
    sketch = Path(args.dir)
    if not sketch.is_dir():
        print(f"[ERROR] sketch directory not found: {sketch}")
        return 1

    cli = find_arduino_cli(args.cli)
    if not cli:
        print("[ERROR] arduino-cli not found.")
        print("        Install it or pass --cli PATH.")
        print("        (mcupeek upload is optional — monitor/info/flash work without it.)")
        return 1

    if not args.fqbn:
        print("[ERROR] --fqbn is required (board auto-detection is unreliable).")
        print("        Example: --fqbn esp8266:esp8266:nodemcuv2")
        print("        List boards with: arduino-cli board listall | findstr /i esp")
        return 1

    port = args.port
    if not port:
        from . import ports

        port = ports.find_port(None)

    print(f"[arduino-cli] {cli}")
    print(f"[compile] sketch: {sketch}  fqbn: {args.fqbn}")

    with tempfile.TemporaryDirectory(prefix="mcupeek-build-") as tmp:
        compile_cmd = [
            cli,
            "compile",
            "-b",
            args.fqbn,
            "--output-dir",
            tmp,
            str(sketch),
        ]
        if args.verbose:
            compile_cmd.insert(1, "-v")
        rc = subprocess.run(compile_cmd).returncode
        if rc != 0:
            print("[ERROR] compile failed (see output above).")
            return 1

    if args.compile_only:
        print("[compile] OK — skipped upload (--compile-only).")
        return 0

    print(f"[upload] port {port} ...")
    upload_cmd = [cli, "upload", "-p", port, "-b", args.fqbn, str(sketch)]
    if args.verify:
        upload_cmd.insert(-1, "-t")
    if args.verbose:
        upload_cmd.insert(1, "-v")
    rc = subprocess.run(upload_cmd).returncode
    if rc != 0:
        print("[ERROR] upload failed (see output above).")
        print(
            "        Hint: close mcupeek monitor / Serial Monitor — only one "
            "program can hold a COM port."
        )
        return 1
    print("[upload] done.")
    return 0
