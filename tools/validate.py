#!/usr/bin/env python3
"""Validate studio records, contracts, links, and manifest.

    python3 _tools/validate.py [ROOT] [--deep]

Exit 1 with one error line per problem; `--deep` verifies object hashes.
"""
import argparse
import json
import re
import sys
import urllib.parse
from pathlib import Path

from studio_common import (KINDS, STAGE_RE, SLUG_RE, parse_frontmatter,
                           sha256_file)

STATUSES = {"active", "parked", "done", "archived"}
STAGE_STATUSES = {"pending", "active", "done", "blocked"}
LINK_RE = re.compile(r"\[[^\]]*\]\((<[^>]+>|[^)\s]+)\)")
BACKTICK_RE = re.compile(r"`([^`]+)`")
SKIP_DIRS = {"_templates", "_tools", "_archive", ".git", "__pycache__"}


def check_fields(record, path, required, errors):
    for key in required:
        if key not in record:
            errors.append(f"{path}: missing frontmatter key '{key}'")


def validate_records(root, errors):
    owners_dir = root / "owners"
    if not owners_dir.is_dir():
        errors.append(f"{root}: missing owners/ directory")
        return
    for owner in sorted(p for p in owners_dir.iterdir() if p.is_dir()):
        ctx = owner / "CONTEXT.md"
        if not ctx.is_file():
            errors.append(f"{owner}: missing CONTEXT.md")
            continue
        rec, _ = parse_frontmatter(ctx.read_text(encoding="utf-8"))
        check_fields(rec, ctx, ["type", "id", "status", "updated", "description"], errors)
        if rec.get("type") != "owner":
            errors.append(f"{ctx}: type must be owner")
        if rec.get("id") != owner.name or not SLUG_RE.fullmatch(owner.name):
            errors.append(f"{ctx}: id must match owner slug")
        if rec.get("status") not in STATUSES:
            errors.append(f"{ctx}: invalid status '{rec.get('status')}'")
        projects_dir = owner / "projects"
        if not projects_dir.is_dir():
            continue
        for project in sorted(p for p in projects_dir.iterdir() if p.is_dir()):
            pctx = project / "CONTEXT.md"
            if not pctx.is_file():
                errors.append(f"{project}: missing CONTEXT.md")
                continue
            rec, _ = parse_frontmatter(pctx.read_text(encoding="utf-8"))
            check_fields(rec, pctx, ["type", "id", "owner", "status", "updated",
                                     "description"], errors)
            if rec.get("type") != "project":
                errors.append(f"{pctx}: type must be project")
            if rec.get("id") != project.name:
                errors.append(f"{pctx}: id must match project slug")
            if rec.get("owner") != owner.name:
                errors.append(f"{pctx}: owner must be {owner.name}")
            if rec.get("status") not in STATUSES:
                errors.append(f"{pctx}: invalid status '{rec.get('status')}'")
            delivs_dir = project / "deliverables"
            if not delivs_dir.is_dir():
                continue
            for deliv in sorted(p for p in delivs_dir.iterdir() if p.is_dir()):
                validate_deliverable(deliv, owner.name, project.name, errors)


def validate_contract(path, errors):
    text = path.read_text(encoding="utf-8")
    rec, body = parse_frontmatter(text)
    check_fields(rec, path, ["type", "id", "status"], errors)
    if rec.get("type") != "stage":
        errors.append(f"{path}: type must be stage")
    if rec.get("id") != path.parent.name:
        errors.append(f"{path}: id must match stage folder")
    if rec.get("status") not in STAGE_STATUSES:
        errors.append(f"{path}: invalid stage status '{rec.get('status')}'")
    for heading in ("## Inputs", "## Process", "## Outputs", "## Check"):
        if heading not in body:
            errors.append(f"{path}: missing section '{heading}'")
    if "Do NOT load" not in body:
        errors.append(f"{path}: missing 'Do NOT load' line")
    lines = body.splitlines()
    in_inputs = False
    for raw in lines:
        if raw.strip() == "## Inputs":
            in_inputs = True
            continue
        if in_inputs and raw.startswith("## "):
            break
        if not in_inputs:
            continue
        if ("Reference" in raw or "Project shared" in raw) and raw.lstrip().startswith("-"):
            for tick in BACKTICK_RE.findall(raw):
                if not tick or tick.startswith("http") or "<" in tick or "{" in tick:
                    continue
                target = (path.parent / urllib.parse.unquote(tick)).resolve()
                if not target.exists():
                    errors.append(f"{path}: reference path missing: {tick}")


def validate_deliverable(deliv, owner, project, errors):
    ctx = deliv / "CONTEXT.md"
    if not ctx.is_file():
        errors.append(f"{deliv}: missing CONTEXT.md")
        return
    rec, _ = parse_frontmatter(ctx.read_text(encoding="utf-8"))
    check_fields(rec, ctx, ["type", "id", "owner", "project", "pipeline",
                            "status", "updated", "description"], errors)
    if rec.get("type") != "deliverable":
        errors.append(f"{ctx}: type must be deliverable")
    if rec.get("id") != deliv.name:
        errors.append(f"{ctx}: id must match deliverable slug")
    if rec.get("owner") != owner:
        errors.append(f"{ctx}: owner must be {owner}")
    if rec.get("project") != project:
        errors.append(f"{ctx}: project must be {project}")
    if rec.get("status") not in STATUSES:
        errors.append(f"{ctx}: invalid status '{rec.get('status')}'")
    if not (deliv / "_media").is_dir():
        errors.append(f"{deliv}: missing _media/ store")
    for stage in sorted(p for p in deliv.iterdir()
                        if p.is_dir() and STAGE_RE.fullmatch(p.name)):
        sctx = stage / "CONTEXT.md"
        if not sctx.is_file():
            errors.append(f"{stage}: missing CONTEXT.md")
        else:
            validate_contract(sctx, errors)
    validate_manifest(deliv, errors)


def validate_manifest(deliv, errors):
    path = deliv / "_media" / "manifest.jsonl"
    if not path.exists():
        return
    seen = set()
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except ValueError as exc:
            errors.append(f"{path}:{n}: invalid JSON: {exc}")
            continue
        for key in ("asset_id", "role", "object", "path", "kind", "size", "status"):
            if key not in row:
                errors.append(f"{path}:{n}: missing key '{key}'")
        aid = row.get("asset_id", "")
        if not (aid.startswith("ast_") or aid.startswith("rnd_")) or len(aid) < 8:
            errors.append(f"{path}:{n}: invalid asset_id '{aid}'")
        if aid in seen:
            errors.append(f"{path}:{n}: duplicate asset_id '{aid}'")
        seen.add(aid)
        if row.get("kind") not in KINDS:
            errors.append(f"{path}:{n}: invalid kind '{row.get('kind')}'")
        if row.get("role") == "render":
            for key in ("version", "derived_from"):
                if not row.get(key):
                    errors.append(f"{path}:{n}: render missing key '{key}'")
        obj = row.get("object", "")
        if not re.fullmatch(r"sha256:[0-9a-f]{64}", obj):
            errors.append(f"{path}:{n}: invalid object '{obj}'")
        # paths are workspace-relative; find workspace root by walking up to owners/
        root = next((p for p in deliv.parents if p.name == "owners"), None)
        if root is None:
            errors.append(f"{path}:{n}: cannot locate workspace root")
            continue
        target = root.parent / row.get("path", "")
        if not target.is_file():
            errors.append(f"{path}:{n}: object file missing: {row.get('path')}")
        elif obj.startswith("sha256:"):
            digest = obj.split(":", 1)[1]
            if row.get("role") == "source":
                if f"/source/sha256/{digest[:2]}/{digest}" not in row.get("path", ""):
                    errors.append(f"{path}:{n}: source path is not content-addressed")
                if not row.get("license"):
                    errors.append(f"{path}:{n}: source asset missing license")
                batch = deliv / "_media" / "batches" / f"{row.get('batch', '')}.md"
                if not row.get("batch") or not batch.is_file():
                    errors.append(f"{path}:{n}: batch record missing: {row.get('batch')}")
            if DEEP:
                if sha256_file(target) != digest:
                    errors.append(f"{path}:{n}: hash mismatch: {row.get('path')}")


DEEP = False


def validate_links(root, errors):
    for md in sorted(root.rglob("*.md")):
        if any(part in SKIP_DIRS for part in md.relative_to(root).parts):
            continue
        text = md.read_text(encoding="utf-8")
        for target in LINK_RE.findall(text):
            raw = target[1:-1] if target.startswith("<") else target
            if re.match(r"^[a-z]+:", raw) or raw.startswith("#"):
                continue
            if "<" in raw or "{" in raw:
                continue
            path = (md.parent / urllib.parse.unquote(raw.split("#")[0])).resolve()
            if not path.exists():
                errors.append(f"{md}: link missing: {raw}")


def main(argv=None):
    global DEEP
    parser = argparse.ArgumentParser(prog="validate.py")
    parser.add_argument("root", nargs="?", type=Path, default=Path.cwd())
    parser.add_argument("--deep", action="store_true")
    args = parser.parse_args(argv)
    DEEP = args.deep
    root = args.root.resolve()
    errors = []
    validate_records(root, errors)
    validate_links(root, errors)
    if errors:
        for err in errors:
            print(f"error: {err}", file=sys.stderr)
        return 1
    print(f"ok: {root}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
