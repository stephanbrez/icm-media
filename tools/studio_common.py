#!/usr/bin/env python3
"""Shared stdlib helpers for studio tools."""
import datetime
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

KINDS = {"footage", "audio", "music", "sfx", "still", "graphic", "design",
         "caption", "render", "other"}
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
STAGE_RE = re.compile(r"^\d{2}_.+")


def today():
    return datetime.date.today().isoformat()


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_frontmatter(text):
    """Parse simple key: value YAML frontmatter; return (dict, body)."""
    if text.startswith("---"):
        end = text.find("\n---", 3)
        if end != -1:
            front = text[3:end]
            body = text[end + 4:]
            data = {}
            for line in front.splitlines():
                if not line.strip() or line.lstrip().startswith("#"):
                    continue
                if ":" in line:
                    key, value = line.split(":", 1)
                    value = value.strip()
                    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
                        value = value[1:-1]
                    data[key.strip()] = value
            return data, body.lstrip("\n")
    return {}, text


def read_frontmatter(path):
    return parse_frontmatter(Path(path).read_text(encoding="utf-8"))[0]


def atomic_write_text(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".tmp-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def read_manifest(deliverable):
    path = Path(deliverable) / "_media" / "manifest.jsonl"
    if not path.exists():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


def write_manifest(deliverable, rows):
    path = Path(deliverable) / "_media" / "manifest.jsonl"
    lines = []
    for row in sorted(rows, key=lambda r: r["asset_id"]):
        lines.append(json.dumps(row, sort_keys=True, separators=(",", ":"),
                                ensure_ascii=False))
    atomic_write_text(path, "\n".join(lines) + ("\n" if lines else ""))


def rel_posix(path, root):
    return Path(os.path.relpath(Path(path), Path(root))).as_posix()


def materialize_work_file(src, dst, allow_copy=False):
    """Place src at dst by reflink, or fall back to a relative symlink.

    allow_copy=True opts into a full copy instead. Returns the method used:
    'reflink', 'symlink', or 'copy'. Source objects are read-only so writes
    through a symlink fail instead of corrupting the store.
    """
    dst.parent.mkdir(parents=True, exist_ok=True)
    src = Path(src).resolve()
    if allow_copy:
        fd, tmp = tempfile.mkstemp(dir=str(dst.parent), prefix=".tmp-")
        os.close(fd)
        try:
            shutil.copyfile(src, tmp)
            os.replace(tmp, dst)
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)
        return "copy"

    if shutil.which("cp"):
        fd, tmp = tempfile.mkstemp(dir=str(dst.parent), prefix=".tmp-")
        os.close(fd)
        try:
            proc = subprocess.run(
                ["cp", "--reflink=always", "--", str(src), tmp],
                text=True, capture_output=True,
            )
            if proc.returncode == 0:
                os.replace(tmp, dst)
                return "reflink"
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)

    fd, tmp = tempfile.mkstemp(dir=str(dst.parent), prefix=".tmp-link-")
    os.close(fd)
    os.unlink(tmp)
    try:
        os.symlink(os.path.relpath(src, Path(dst).parent.resolve()), tmp)
        os.replace(tmp, dst)
        return "symlink"
    except OSError as exc:
        if os.path.lexists(tmp):
            os.unlink(tmp)
        raise RuntimeError(
            f"reflink and symlink both failed ({exc}); pass --copy to duplicate storage")
