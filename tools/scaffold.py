#!/usr/bin/env python3
"""Scaffold studio workspaces, owners, projects, and deliverables.

Commands:
  scaffold.py init PATH --name NAME [--date YYYY-MM-DD]
  scaffold.py new-owner SLUG [--name NAME] [--description TEXT] [--date DATE]
  scaffold.py new-project OWNER SLUG [--description TEXT] [--date DATE]
  scaffold.py new-deliverable OWNER PROJECT SLUG --pipeline NAME [--description TEXT] [--date DATE]
"""
import argparse
import datetime
import re
import shutil
import sys
from pathlib import Path

SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")


def template_root():
    local = Path(__file__).resolve().parent.parent / "_templates"
    if local.is_dir():
        return local
    return Path(__file__).resolve().parent.parent / "assets" / "templates" / "studio"


def tools_root():
    here = Path(__file__).resolve().parent
    if here.name == "_tools":
        return here.parent.parent / "tools"
    return here


def tokens(**kw):
    return {f"{{{k}}}": str(v) for k, v in kw.items()}


def fill(text, mapping):
    for key, value in mapping.items():
        text = text.replace(key, value)
    return text


def copy_templated(src, dst, mapping):
    dst.mkdir(parents=True, exist_ok=True)
    for item in sorted(src.iterdir()):
        target = dst / item.name
        if item.is_dir():
            copy_templated(item, target, mapping)
        else:
            text = item.read_text(encoding="utf-8")
            target.write_text(fill(text, mapping), encoding="utf-8")


def slug_arg(value):
    if not SLUG_RE.fullmatch(value):
        raise argparse.ArgumentTypeError("must be lowercase kebab-case: a-z, 0-9, dash")
    return value


def today():
    return datetime.date.today().isoformat()


def default_name(slug):
    return " ".join(part.capitalize() for part in slug.split("-"))


def fail(message):
    print(f"error: {message}", file=sys.stderr)
    return 1


def cmd_init(args):
    dest = args.path.resolve()
    if dest.exists() and any(dest.iterdir()):
        return fail(f"destination is not empty: {dest}")
    dest.mkdir(parents=True, exist_ok=True)
    src = template_root()
    mapping = tokens(name=args.name, date=args.date)
    copy_templated(src / "workspace", dest, mapping)
    # Keep templates unfilled so scaffold can substitute later.
    shutil.copytree(src, dest / "_templates")
    tools = dest / "_tools"
    tools.mkdir(exist_ok=True)
    for script in sorted(tools_root().glob("*.py")):
        shutil.copy2(script, tools / script.name)
    (dest / "owners").mkdir(exist_ok=True)
    print(dest)
    return 0


def cmd_owner(args):
    root = Path.cwd()
    if not (root / "_templates").is_dir():
        return fail("run from workspace root (missing _templates)")
    owner = root / "owners" / args.slug
    if owner.exists():
        return fail(f"owner exists: {args.slug}")
    mapping = tokens(slug=args.slug, name=args.name or default_name(args.slug),
                     description=args.description, date=args.date)
    for name in ("factory", "delivered", "archive", "projects"):
        (owner / name).mkdir(parents=True, exist_ok=True)
    (owner / "CONTEXT.md").write_text(
        fill((root / "_templates" / "owner" / "CONTEXT.md").read_text(encoding="utf-8"), mapping),
        encoding="utf-8",
    )
    print(owner.relative_to(root))
    return 0


def cmd_project(args):
    root = Path.cwd()
    owner = root / "owners" / args.owner
    if not owner.is_dir():
        return fail(f"owner not found: {args.owner}")
    project = owner / "projects" / args.slug
    if project.exists():
        return fail(f"project exists: {args.slug}")
    mapping = tokens(slug=args.slug, owner=args.owner,
                     name=default_name(args.slug), description=args.description,
                     date=args.date)
    for name in ("shared", "deliverables", "archive"):
        (project / name).mkdir(parents=True, exist_ok=True)
    for name in ("project/CONTEXT.md", "project/DECISIONS.md"):
        src = root / "_templates" / name
        dst = project / Path(name).name
        dst.write_text(fill(src.read_text(encoding="utf-8"), mapping), encoding="utf-8")
    print(project.relative_to(root))
    return 0


def cmd_deliverable(args):
    root = Path.cwd()
    owner = root / "owners" / args.owner
    if not owner.is_dir():
        return fail(f"owner not found: {args.owner}")
    project = owner / "projects" / args.project
    if not project.is_dir():
        return fail(f"project not found: {args.project}")
    pipeline = root / "_templates" / "pipelines" / args.pipeline
    if not pipeline.is_dir():
        return fail(f"pipeline not found: {args.pipeline}")
    deliv = project / "deliverables" / args.slug
    if deliv.exists():
        return fail(f"deliverable exists: {args.slug}")
    mapping = tokens(slug=args.slug, owner=args.owner, project=args.project,
                     name=default_name(args.slug), description=args.description,
                     date=args.date, pipeline=args.pipeline)
    copy_templated(root / "_templates" / "deliverable", deliv, mapping)
    copy_templated(pipeline, deliv, mapping)
    for name in ("source", "derived", "work", "renders", "batches"):
        (deliv / "_media" / name).mkdir(parents=True, exist_ok=True)
    (deliv / "_archive").mkdir(exist_ok=True)
    for stage in sorted(p for p in deliv.iterdir() if p.is_dir() and re.fullmatch(r"\d{2}_.+", p.name)):
        (stage / "output").mkdir(exist_ok=True)
        (stage / "references").mkdir(exist_ok=True)
    print(deliv.relative_to(root))
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(prog="scaffold.py", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("init", help="create a new studio workspace")
    p.add_argument("path", type=Path)
    p.add_argument("--name", required=True)
    p.add_argument("--date", default=today())
    p.set_defaults(func=cmd_init)

    p = sub.add_parser("new-owner", help="create an owner record")
    p.add_argument("slug", type=slug_arg)
    p.add_argument("--name")
    p.add_argument("--description", default="")
    p.add_argument("--date", default=today())
    p.set_defaults(func=cmd_owner)

    p = sub.add_parser("new-project", help="create a project record under an owner")
    p.add_argument("owner", type=slug_arg)
    p.add_argument("slug", type=slug_arg)
    p.add_argument("--description", default="")
    p.add_argument("--date", default=today())
    p.set_defaults(func=cmd_project)

    p = sub.add_parser("new-deliverable", help="instantiate a deliverable from a pipeline template")
    p.add_argument("owner", type=slug_arg)
    p.add_argument("project", type=slug_arg)
    p.add_argument("slug", type=slug_arg)
    p.add_argument("--pipeline", required=True)
    p.add_argument("--description", default="")
    p.add_argument("--date", default=today())
    p.set_defaults(func=cmd_deliverable)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
