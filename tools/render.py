#!/usr/bin/env python3
"""Deterministically render a manifest asset into _media/renders/vNN/.

    python3 _tools/render.py DELIVERABLE --version vNN --asset ASSET_ID \
        --name OUTPUT [--arg FFMPEG_ARG ...]

Versions are immutable: existing output files are never overwritten.
Default ffmpeg args are `-c copy`; pass --arg values to override.
"""
import argparse
import hashlib
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from studio_common import (atomic_write_text, read_manifest, rel_posix,
                           sha256_file, write_manifest)

VERSION_RE = re.compile(r"^v\d{2,}$")
NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")


def main(argv=None):
    p = argparse.ArgumentParser(prog="render.py", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("deliverable")
    p.add_argument("--version", required=True)
    p.add_argument("--asset", required=True)
    p.add_argument("--name", required=True)
    p.add_argument("--arg", action="append", dest="ffargs", default=[])
    args = p.parse_args(argv)

    if not VERSION_RE.fullmatch(args.version):
        print("error: version must match vNN (e.g. v01)", file=sys.stderr)
        return 2
    if not NAME_RE.fullmatch(args.name):
        print("error: output name must be a plain safe filename", file=sys.stderr)
        return 2
    if not shutil.which("ffmpeg"):
        print("error: ffmpeg not found", file=sys.stderr)
        return 2

    root = Path.cwd().resolve()
    deliv = (Path(args.deliverable) if Path(args.deliverable).is_absolute()
             else root / args.deliverable).resolve()
    try:
        rel_deliv = deliv.relative_to(root)
    except ValueError:
        print("error: deliverable must be inside the workspace root", file=sys.stderr)
        return 2
    if not (deliv / "_media").is_dir():
        print(f"error: not a deliverable: {deliv}", file=sys.stderr)
        return 2

    rows = read_manifest(deliv)
    asset = next((r for r in rows if r["asset_id"] == args.asset), None)
    if asset is None:
        print(f"error: asset not in manifest: {args.asset}", file=sys.stderr)
        return 2
    src = (root / asset["path"]).resolve()
    if not src.is_file():
        print(f"error: asset file missing: {asset['path']}", file=sys.stderr)
        return 2

    out_dir = deliv / "_media" / "renders" / args.version
    target = out_dir / args.name
    if target.exists():
        print(f"error: render already exists (versions are immutable): {target}", file=sys.stderr)
        return 1
    out_dir.mkdir(parents=True, exist_ok=True)
    tmp = out_dir / f".tmp-{args.name}"
    if tmp.exists():
        tmp.unlink()
    ffargs = args.ffargs if args.ffargs else ["-c", "copy"]
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", str(src),
           *ffargs, "-y", str(tmp)]
    proc = subprocess.run(cmd, text=True, capture_output=True)
    if proc.returncode != 0:
        if tmp.exists():
            tmp.unlink()
        print(f"error: ffmpeg failed:\n{proc.stderr.strip()}", file=sys.stderr)
        return 1
    os.replace(tmp, target)

    digest = sha256_file(target)
    aid_seed = f"{rel_posix(deliv, root)}:{args.version}:{args.name}"
    asset_id = "rnd_" + hashlib.sha256(aid_seed.encode("utf-8")).hexdigest()[:12]
    row = {
        "asset_id": asset_id,
        "role": "render",
        "object": f"sha256:{digest}",
        "path": rel_posix(target, root),
        "kind": "render",
        "version": args.version,
        "derived_from": asset["asset_id"],
        "size": target.stat().st_size,
        "status": "review",
    }
    by_id = {r["asset_id"]: r for r in rows}
    by_id[asset_id] = row
    write_manifest(deliv, list(by_id.values()))
    print(rel_posix(target, root))
    return 0


if __name__ == "__main__":
    sys.exit(main())
