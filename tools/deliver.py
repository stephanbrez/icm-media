#!/usr/bin/env python3
"""Deliver a passed render version to the owner's immutable delivered shelf.

    python3 _tools/deliver.py DELIVERABLE --version vNN [--date DATE]

Refuses unless _media/renders/vNN/check.md says `status: pass`.
"""
import argparse
import os
import re
import shutil
import sys
from pathlib import Path

from studio_common import (atomic_write_text, read_frontmatter, rel_posix,
                           sha256_file, today)

VERSION_RE = re.compile(r"^v\d{2,}$")


def main(argv=None):
    p = argparse.ArgumentParser(prog="deliver.py", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("deliverable")
    p.add_argument("--version", required=True)
    p.add_argument("--date", default=today())
    args = p.parse_args(argv)
    if not VERSION_RE.fullmatch(args.version):
        print("error: version must match vNN (e.g. v01)", file=sys.stderr)
        return 2
    root = Path.cwd().resolve()
    deliv = (Path(args.deliverable) if Path(args.deliverable).is_absolute()
             else root / args.deliverable).resolve()
    try:
        rel = deliv.relative_to(root)
    except ValueError:
        print("error: deliverable must be inside the workspace root", file=sys.stderr)
        return 2
    parts = rel.parts
    if (len(parts) != 6 or parts[0] != "owners" or parts[2] != "projects"
            or parts[4] != "deliverables"):
        print("error: deliverable must be under owners/<owner>/projects/<project>/deliverables/<slug>",
              file=sys.stderr)
        return 2
    owner, project, slug = parts[1], parts[3], parts[5]

    render_dir = deliv / "_media" / "renders" / args.version
    check = render_dir / "check.md"
    if not check.is_file():
        print(f"error: missing check.md for {args.version}; run qc first", file=sys.stderr)
        return 1
    front = read_frontmatter(check)
    if front.get("status") != "pass":
        print(f"error: check is not pass (status: {front.get('status', 'missing')})",
              file=sys.stderr)
        return 1
    files = sorted(p for p in render_dir.iterdir()
                   if p.is_file() and p.name != "check.md"
                   and not p.name.startswith("."))
    if not files:
        print(f"error: no render files for {args.version}", file=sys.stderr)
        return 1

    dest = root / "owners" / owner / "delivered" / project / slug / args.version
    if dest.exists():
        print(f"error: delivery already exists: {rel_posix(dest, root)}", file=sys.stderr)
        return 1
    dest.mkdir(parents=True)
    try:
        manifest_lines = []
        for f in files:
            target = dest / f.name
            shutil.copyfile(f, target)
            digest = sha256_file(target)
            manifest_lines.append(
                f"- `{f.name}` — sha256:{digest} — {target.stat().st_size} bytes")
        shutil.copyfile(check, dest / "check.md")
        manifest = (
            "---\n"
            "type: delivery\n"
            "status: delivered\n"
            f"owner: {owner}\n"
            f"project: {project}\n"
            f"deliverable: {slug}\n"
            f"version: {args.version}\n"
            f"delivered: {args.date}\n"
            f"source: {rel_posix(deliv, root)}\n"
            "---\n\n"
            f"# Delivery — {slug} {args.version}\n\n"
            f"Source check: `{rel_posix(check, root)}`\n\n"
            "## Files\n\n"
            + "\n".join(manifest_lines) + "\n"
        )
        atomic_write_text(dest / "delivery-manifest.md", manifest)
    except Exception:
        shutil.rmtree(dest, ignore_errors=True)
        raise
    print(rel_posix(dest, root))
    return 0


if __name__ == "__main__":
    sys.exit(main())
