#!/usr/bin/env python3
"""Materialize readable work copies of source assets for NLE/DAW editing.

    python3 _tools/materialize.py DELIVERABLE --job JOB [--asset ASSET_ID ...]

Reflinks selected (default: all) source objects into
_media/work/<job>/media/<batch>/<original_path>, creates project/ and exports/,
and writes deterministic aliases.jsonl mapping asset_id -> source and work path.
Reflink is tried first; if the filesystem cannot reflink it falls back to a
relative symlink with a warning. Pass --copy to use full copies explicitly.
Existing work files are never overwritten; identical copies are skipped.
"""
import argparse
import json
import sys
from pathlib import Path

from studio_common import (SLUG_RE, atomic_write_text, materialize_work_file,
                           read_manifest, rel_posix, sha256_file)


def load_aliases(path):
    if not path.is_file():
        return {}
    rows = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            row = json.loads(line)
            rows[row["asset_id"]] = row
    return rows


def write_aliases(path, rows):
    lines = [json.dumps(rows[k], sort_keys=True, separators=(",", ":"),
                        ensure_ascii=False) for k in sorted(rows)]
    atomic_write_text(path, "\n".join(lines) + ("\n" if lines else ""))


def main(argv=None):
    p = argparse.ArgumentParser(prog="materialize.py", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("deliverable")
    p.add_argument("--job", required=True)
    p.add_argument("--asset", action="append", dest="assets", default=[])
    p.add_argument("--copy", action="store_true",
                   help="use full copies instead of reflink/symlink fallback")
    args = p.parse_args(argv)

    if not SLUG_RE.fullmatch(args.job):
        print("error: job must be lowercase kebab-case", file=sys.stderr)
        return 2
    root = Path.cwd().resolve()
    deliv = (Path(args.deliverable) if Path(args.deliverable).is_absolute()
             else root / args.deliverable).resolve()
    try:
        deliv.relative_to(root)
    except ValueError:
        print("error: deliverable must be inside the workspace root", file=sys.stderr)
        return 2
    if not (deliv / "_media" / "source").is_dir():
        print(f"error: not a deliverable media store: {deliv}", file=sys.stderr)
        return 2

    rows = read_manifest(deliv)
    sources = {r["asset_id"]: r for r in rows if r.get("role") == "source"}
    if args.assets:
        selected = []
        for aid in args.assets:
            if aid not in sources:
                print(f"error: source asset not in manifest: {aid}", file=sys.stderr)
                return 2
            selected.append(sources[aid])
    else:
        selected = [sources[k] for k in sorted(sources)]
    if not selected:
        print("error: no source assets in manifest", file=sys.stderr)
        return 2

    job_dir = deliv / "_media" / "work" / args.job
    media_dir = job_dir / "media"
    (job_dir / "project").mkdir(parents=True, exist_ok=True)
    (job_dir / "exports").mkdir(parents=True, exist_ok=True)
    aliases_path = job_dir / "aliases.jsonl"
    aliases = load_aliases(aliases_path)

    for row in selected:
        src = (root / row["path"]).resolve()
        if not src.is_file():
            print(f"error: source object missing: {row['path']}", file=sys.stderr)
            return 2
        digest = row["object"].split(":", 1)[1]
        batch = row["batch"]
        original = row["original_path"]
        target = (media_dir / batch / original).resolve()
        try:
            target.relative_to(media_dir.resolve())
        except ValueError:
            print(f"error: unsafe original path: {original}", file=sys.stderr)
            return 2
        if target.exists():
            if sha256_file(target) != digest:
                print(f"error: existing work copy differs from source: {rel_posix(target, root)}",
                      file=sys.stderr)
                return 1
        else:
            try:
                method = materialize_work_file(src, target, allow_copy=args.copy)
            except RuntimeError as exc:
                print(f"error: {exc}", file=sys.stderr)
                return 1
            if method == "symlink":
                print(
                    f"warning: reflink unavailable; using symlink for "
                    f"{rel_posix(target, root)} (source is read-only; pass --copy "
                    "if the NLE/DAW rejects symlinks)",
                    file=sys.stderr,
                )
            if sha256_file(target) != digest:
                target.unlink(missing_ok=True)
                print(f"error: hash mismatch after work copy: {original}", file=sys.stderr)
                return 1
        aliases[row["asset_id"]] = {
            "asset_id": row["asset_id"],
            "kind": row.get("kind", ""),
            "batch": batch,
            "original_path": original,
            "source_object": row["object"],
            "source_path": row["path"],
            "work_path": rel_posix(target, root),
        }
    write_aliases(aliases_path, aliases)
    print(rel_posix(job_dir, root))
    return 0


if __name__ == "__main__":
    sys.exit(main())
