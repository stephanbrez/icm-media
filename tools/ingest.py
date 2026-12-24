#!/usr/bin/env python3
"""Deterministically ingest a file or directory into a deliverable's media store.

    python3 _tools/ingest.py DELIVERABLE --batch BATCH --input PATH --kind KIND \
        [--origin TEXT] [--license TEXT] [--restrictions TEXT] [--received DATE] [--notes TEXT]

Source objects are content-addressed under _media/source/sha256/. A new batch
requires --origin and --license; an existing batch keeps its recorded metadata.
Generated manifest and batch record are never hand-edited.
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from studio_common import (KINDS, SLUG_RE, atomic_write_text, parse_frontmatter,
                           read_manifest, rel_posix, sha256_file, today,
                           write_manifest)


def probe(path):
    """Return compact, deterministic technical metadata when ffprobe can read it."""
    if not shutil.which("ffprobe"):
        return {}
    proc = subprocess.run(
        ["ffprobe", "-v", "error", "-print_format", "json",
         "-show_format", "-show_streams", str(path)],
        text=True, capture_output=True,
    )
    if proc.returncode != 0:
        return {}
    try:
        data = json.loads(proc.stdout)
    except ValueError:
        return {}
    out = {}
    fmt = data.get("format") or {}
    for key in ("format_name", "duration", "bit_rate"):
        if key in fmt:
            out[key] = fmt[key]
    streams = []
    for s in data.get("streams") or []:
        item = {}
        for key in ("codec_type", "codec_name", "width", "height",
                    "avg_frame_rate", "sample_rate", "channels"):
            if key in s:
                item[key] = s[key]
        if item:
            streams.append(item)
    if streams:
        out["streams"] = streams
    return out


def read_batch(path):
    if not path.is_file():
        return None
    front, body = parse_frontmatter(path.read_text(encoding="utf-8"))
    front["_body"] = body
    return front


def batch_text(batch, origin, license_, restrictions, received, notes):
    lines = [
        "---",
        f"batch: {batch}",
        f"origin: {origin}",
        f"received: {received}",
        f"license: {license_}",
    ]
    if restrictions:
        lines.append(f"restrictions: {restrictions}")
    lines.extend(["---", "", f"# Batch {batch}", "", notes or "No notes.", ""])
    return "\n".join(lines)


def main(argv=None):
    p = argparse.ArgumentParser(prog="ingest.py", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("deliverable", help="deliverable folder relative to workspace root")
    p.add_argument("--batch", required=True)
    p.add_argument("--input", required=True, type=Path)
    p.add_argument("--kind", required=True, choices=sorted(KINDS))
    p.add_argument("--origin")
    p.add_argument("--license", dest="license_")
    p.add_argument("--restrictions", default="")
    p.add_argument("--received", default=today())
    p.add_argument("--notes", default="")
    args = p.parse_args(argv)

    if not SLUG_RE.fullmatch(args.batch):
        print("error: batch must be lowercase kebab-case", file=sys.stderr)
        return 2

    root = Path.cwd().resolve()
    deliv_in = Path(args.deliverable)
    deliv = (deliv_in if deliv_in.is_absolute() else root / deliv_in).resolve()
    try:
        deliv.relative_to(root)
    except ValueError:
        print("error: deliverable must be inside the workspace root", file=sys.stderr)
        return 2
    if not (deliv / "_media" / "source").is_dir():
        print(f"error: not a deliverable media store: {deliv}", file=sys.stderr)
        return 2

    src = args.input.resolve()
    if not src.exists():
        print(f"error: input not found: {src}", file=sys.stderr)
        return 2
    if src.is_file():
        files = [(src, src.name)]
    elif src.is_dir():
        files = []
        for f in sorted(src.rglob("*")):
            if f.is_file():
                files.append((f, f.relative_to(src).as_posix()))
        if not files:
            print("error: input directory has no files", file=sys.stderr)
            return 2
    else:
        print("error: input must be a file or directory", file=sys.stderr)
        return 2

    batch_path = deliv / "_media" / "batches" / f"{args.batch}.md"
    existing = read_batch(batch_path)
    if existing is None:
        if not args.origin or not args.license_:
            print("error: a new batch requires --origin and --license", file=sys.stderr)
            return 2
        origin, license_ = args.origin, args.license_
        restrictions = args.restrictions
        received = args.received
    else:
        origin = existing.get("origin", "")
        license_ = existing.get("license", "")
        restrictions = existing.get("restrictions", "")
        received = existing.get("received", args.received)
        if not license_:
            print("error: existing batch record has no license", file=sys.stderr)
            return 2

    rows_by_id = {row["asset_id"]: row for row in read_manifest(deliv)}
    new_rows = []
    for file_path, original_rel in files:
        digest = sha256_file(file_path)
        ext = file_path.suffix.lower()
        hash_dir = deliv / "_media" / "source" / "sha256" / digest[:2]
        existing_objects = sorted(hash_dir.glob(f"{digest}.*")) if hash_dir.is_dir() else []
        if existing_objects:
            obj = existing_objects[0]
        else:
            obj = hash_dir / f"{digest}{ext}"
            hash_dir.mkdir(parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(dir=str(hash_dir), prefix=".tmp-")
            os.close(fd)
            try:
                shutil.copyfile(file_path, tmp)
                if sha256_file(tmp) != digest:
                    raise RuntimeError(f"hash mismatch after copy: {file_path}")
                os.replace(tmp, obj)
            finally:
                if os.path.exists(tmp):
                    os.unlink(tmp)
        os.chmod(obj, 0o444)  # source is immutable; symlinks cannot write through
        asset_id = "ast_" + hashlib.sha256(
            f"{args.batch}:{original_rel}".encode("utf-8")).hexdigest()[:12]
        row = {
            "asset_id": asset_id,
            "role": "source",
            "object": f"sha256:{digest}",
            "path": rel_posix(obj, root),
            "kind": args.kind,
            "batch": args.batch,
            "original_name": Path(original_rel).name,
            "original_path": original_rel,
            "size": file_path.stat().st_size,
            "license": license_,
            "status": "available",
            "technical": probe(obj),
        }
        rows_by_id[asset_id] = row
        new_rows.append(row)

    if existing is None:
        atomic_write_text(batch_path, batch_text(
            args.batch, origin, license_, restrictions, received, args.notes))
    write_manifest(deliv, list(rows_by_id.values()))
    print(f"ingested {len(new_rows)} asset(s) into {rel_posix(deliv, root)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
