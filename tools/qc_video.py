#!/usr/bin/env python3
"""Technical QC for a render version; writes check.md beside the renders.

    python3 _tools/qc_video.py DELIVERABLE --version vNN [--date DATE] \
        [--min-duration SECONDS] [--max-duration SECONDS]
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

from studio_common import atomic_write_text, today

VERSION_RE = re.compile(r"^v\d{2,}$")


def check_version(deliv, version, date, min_dur, max_dur):
    out_dir = deliv / "_media" / "renders" / version
    if not out_dir.is_dir():
        return None, f"render version not found: {version}"
    files = sorted(p for p in out_dir.iterdir()
                   if p.is_file() and p.name != "check.md"
                   and not p.name.startswith("."))
    lines = []
    failed = False
    if not files:
        lines.append("- fail: no render files in version")
        failed = True
    for path in files:
        if not shutil.which("ffprobe"):
            lines.append(f"- fail: {path.name} — ffprobe not found")
            failed = True
            continue
        proc = subprocess.run(
            ["ffprobe", "-v", "error", "-print_format", "json",
             "-show_format", "-show_streams", str(path)],
            text=True, capture_output=True,
        )
        if proc.returncode != 0:
            lines.append(f"- fail: {path.name} — ffprobe could not read file")
            failed = True
            continue
        try:
            data = json.loads(proc.stdout)
        except ValueError:
            lines.append(f"- fail: {path.name} — ffprobe JSON invalid")
            failed = True
            continue
        vstreams = [s for s in data.get("streams", [])
                    if s.get("codec_type") == "video"]
        if not vstreams:
            lines.append(f"- fail: {path.name} — no video stream")
            failed = True
            continue
        stream = vstreams[0]
        width, height = stream.get("width"), stream.get("height")
        codec = stream.get("codec_name", "unknown")
        dur_raw = (data.get("format", {}).get("duration")
                   or stream.get("duration"))
        try:
            duration = float(dur_raw)
        except (TypeError, ValueError):
            duration = None
        if duration is None or duration <= 0:
            lines.append(f"- fail: {path.name} — invalid duration '{dur_raw}'")
            failed = True
            continue
        if min_dur is not None and duration < min_dur:
            lines.append(f"- fail: {path.name} — duration {duration:.3f}s below minimum {min_dur}s")
            failed = True
            continue
        if max_dur is not None and duration > max_dur:
            lines.append(f"- fail: {path.name} — duration {duration:.3f}s above maximum {max_dur}s")
            failed = True
            continue
        lines.append(
            f"- pass: {path.name} — {codec} video {width}x{height}, {duration:.3f}s")
    text = "\n".join(lines)
    return (not failed), text


def main(argv=None):
    p = argparse.ArgumentParser(prog="qc_video.py", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("deliverable")
    p.add_argument("--version", required=True)
    p.add_argument("--date", default=today())
    p.add_argument("--min-duration", type=float)
    p.add_argument("--max-duration", type=float)
    args = p.parse_args(argv)
    if not VERSION_RE.fullmatch(args.version):
        print("error: version must match vNN (e.g. v01)", file=sys.stderr)
        return 2
    root = Path.cwd().resolve()
    deliv = (Path(args.deliverable) if Path(args.deliverable).is_absolute()
             else root / args.deliverable).resolve()
    try:
        deliv.relative_to(root)
    except ValueError:
        print("error: deliverable must be inside the workspace root", file=sys.stderr)
        return 2
    if not (deliv / "_media").is_dir():
        print(f"error: not a deliverable: {deliv}", file=sys.stderr)
        return 2
    ok, text = check_version(deliv, args.version, args.date,
                             args.min_duration, args.max_duration)
    if ok is None:
        print(f"error: {text}", file=sys.stderr)
        return 2
    out_dir = deliv / "_media" / "renders" / args.version
    status = "pass" if ok else "fail"
    body = (
        "---\n"
        f"status: {status}\n"
        "checker: qc_video.py\n"
        f"target: {args.version}\n"
        f"checked: {args.date}\n"
        "---\n\n"
        f"# QC — {args.version}\n\n"
        f"{text}\n"
    )
    atomic_write_text(out_dir / "check.md", body)
    print(f"{status}: {out_dir / 'check.md'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
