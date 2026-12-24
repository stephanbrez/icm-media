#!/usr/bin/env python3
"""Register an NLE/DAW export as an immutable render version.

    python3 _tools/register_render.py DELIVERABLE --version vNN \
        --file EXPORT_PATH --name OUTPUT [--job JOB]

Copies the export into _media/renders/vNN/ and adds a generated render row to
the manifest. Existing render files are never overwritten. Run qc_video.py on
the version afterward.
"""
import argparse
import hashlib
import re
import sys
from pathlib import Path

from studio_common import (SLUG_RE, copy_work_file, read_manifest, rel_posix,
                           sha256_file, write_manifest)

VERSION_RE = re.compile(r"^v\d{2,}$")
NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")


def main(argv=None):
    p = argparse.ArgumentParser(prog="register_render.py", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("deliverable")
    p.add_argument("--version", required=True)
    p.add_argument("--file", required=True, type=Path)
    p.add_argument("--name", required=True)
    p.add_argument("--job")
    args = p.parse_args(argv)

    if not VERSION_RE.fullmatch(args.version):
        print("error: version must match vNN (e.g. v01)", file=sys.stderr)
        return 2
    if not NAME_RE.fullmatch(args.name):
        print("error: output name must be a plain safe filename", file=sys.stderr)
        return 2
    if args.job and not SLUG_RE.fullmatch(args.job):
        print("error: job must be lowercase kebab-case", file=sys.stderr)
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
    src = (args.file if args.file.is_absolute() else root / args.file).resolve()
    try:
        rel_src = src.relative_to(root)
    except ValueError:
        print("error: export file must be inside the workspace root", file=sys.stderr)
        return 2
    if not src.is_file():
        print(f"error: export file not found: {args.file}", file=sys.stderr)
        return 2
    if args.job and not (deliv / "_media" / "work" / args.job).is_dir():
        print(f"error: work job not found: {args.job}", file=sys.stderr)
        return 2

    out_dir = deliv / "_media" / "renders" / args.version
    target = out_dir / args.name
    if target.exists():
        print(f"error: render already exists (versions are immutable): {target}", file=sys.stderr)
        return 1
    out_dir.mkdir(parents=True, exist_ok=True)
    copy_work_file(src, target)
    digest = sha256_file(target)
    if digest != sha256_file(src):
        target.unlink(missing_ok=True)
        print("error: hash mismatch after registering export", file=sys.stderr)
        return 1

    rows = read_manifest(deliv)
    aid_seed = f"{rel_posix(deliv, root)}:{args.version}:{args.name}"
    asset_id = "rnd_" + hashlib.sha256(aid_seed.encode("utf-8")).hexdigest()[:12]
    row = {
        "asset_id": asset_id,
        "role": "render",
        "object": f"sha256:{digest}",
        "path": rel_posix(target, root),
        "kind": "render",
        "version": args.version,
        "derived_from": f"work:{args.job}" if args.job else f"file:{rel_posix(src, root)}",
        "exported_from": rel_posix(src, root),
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
