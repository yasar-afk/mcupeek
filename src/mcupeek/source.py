"""`mcupeek source` — discover a local Arduino sketch and display it."""

from __future__ import annotations

import sys
from pathlib import Path

SOURCE_SUFFIXES = {".ino", ".h", ".hpp", ".c", ".cpp"}


def find_sketch_dir(arg: str | None) -> Path:
    """Resolve the sketch directory from an argument or the cwd.

    Raises SystemExit with a friendly message when nothing is found.
    """
    if arg:
        d = Path(arg)
        if not d.is_dir():
            print(f"[ERROR] not a directory: {d}")
            raise SystemExit(1)
        if not list(d.glob("*.ino")):
            found = [p.name for p in d.iterdir() if p.is_file()]
            print(f"[ERROR] no .ino file in {d}")
            print("        files found:", found[:10] or "none")
            raise SystemExit(1)
        return d

    cwd = Path.cwd()
    if list(cwd.glob("*.ino")):
        return cwd
    for sub in sorted(cwd.iterdir()):
        if sub.is_dir() and list(sub.glob("*.ino")):
            return sub
    print(f"[ERROR] no .ino found in {cwd} (or one level below).")
    print("        Pass a sketch directory: mcupeek source path\\to\\sketch")
    raise SystemExit(1)


def list_sources(sketch_dir: Path) -> list[Path]:
    files = [
        p
        for p in sketch_dir.iterdir()
        if p.is_file() and p.suffix.lower() in SOURCE_SUFFIXES
    ]
    inos = sorted([p for p in files if p.suffix.lower() == ".ino"])
    others = sorted(
        [p for p in files if p.suffix.lower() != ".ino"],
        key=lambda p: p.name.lower(),
    )
    # primary = .ino matching folder name, else first alphabetically
    primary = None
    for p in inos:
        if p.stem == sketch_dir.name:
            primary = p
            break
    if primary is None and inos:
        primary = inos[0]
    ordered: list[Path] = []
    if primary is not None:
        ordered.append(primary)
    ordered.extend(p for p in inos if p != primary)
    ordered.extend(others)
    return ordered


def print_file(path: Path, max_lines: int) -> None:
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        print(f"[ERROR] cannot read {path}: {exc}")
        return
    lines = text.splitlines()
    shown = lines[:max_lines]
    print(f"── {path.name} ({len(lines)} lines) ──")
    for i, line in enumerate(shown, 1):
        print(f"{i:>4} | {line}")
    if len(lines) > max_lines:
        print(f"... ({len(lines) - max_lines} more lines — use --max-lines N)")
    print()


def run(args) -> int:
    sketch_dir = find_sketch_dir(args.dir)
    files = list_sources(sketch_dir)
    if not files:
        print(f"[ERROR] no source files (.ino/.h/.hpp/.c/.cpp) in {sketch_dir}")
        return 1

    print(f"Sketch dir: {sketch_dir}")
    for i, p in enumerate(files, 1):
        size = p.stat().st_size
        marker = "   (primary)" if i == 1 and p.suffix.lower() == ".ino" else ""
        print(f"  {i}. {p.name:<28} {size:>8} bytes{marker}")
    print()

    if args.no_content:
        return 0

    targets: list[Path]
    if args.all:
        targets = files
    elif args.file is not None:
        if not (1 <= args.file <= len(files)):
            print(f"[ERROR] --file must be 1..{len(files)}")
            return 1
        targets = [files[args.file - 1]]
    else:
        targets = [files[0]]

    for t in targets:
        print_file(t, args.max_lines)
    return 0
