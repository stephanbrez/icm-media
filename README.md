# icm-media

Agent-first media studio edition of
[icm-architect](https://github.com/RinDig/icm-architect) (MIT).

An [Agent Skills](https://agentskills.io) folder and deterministic toolset for
media production workspaces where:

- Folder structure is the agent architecture: owners → projects → deliverables
  → numbered pipeline stages.
- Media metadata lives in a generated manifest; originals are immutable,
  content-addressed objects in `_media/source/sha256/`.
- Every mechanical step is a script (`tools/` copied into workspace `_tools/`):
  ingest, indexing, validation, rendering, QC, delivery.
- Agents handle judgment only: planning, scripts, edit intent, review notes —
  never hashing, copying, renaming, probing, transcoding, manifest/index edits,
  or hand-written checks.
- Checks gate transitions; delivery refuses unless the version's `check.md`
  says `pass`.

## Quickstart

```bash
# From this repo, create a self-contained workspace and copy tools/templates in.
python3 tools/scaffold.py init ./my-studio --name "My Studio"

cd my-studio
python3 _tools/scaffold.py new-owner acme --name "Acme" --description "Client"
python3 _tools/scaffold.py new-project acme launch-film --description "Launch film"
python3 _tools/scaffold.py new-deliverable acme launch-film ep1 \
  --pipeline video-edit --description "Episode one"

# Deterministic ingest (camera/upload → content-addressed store + manifest)
python3 _tools/ingest.py owners/acme/projects/launch-film/deliverables/ep1 \
  --batch card-a --input /path/to/camera/card --kind footage \
  --origin "Camera A" --license "owned" --received 2026-12-20

python3 _tools/index.py
python3 _tools/validate.py --deep

# Render path A — deterministic CLI ffmpeg render into an immutable version
python3 _tools/render.py owners/acme/projects/launch-film/deliverables/ep1 \
  --version v01 --asset <asset_id> --name cut.mp4

# Render path B — NLE/DAW: materialize readable work media, edit, export, register
# Materialize tries reflink, then warns and symlinks; add --copy if NLE rejects symlinks.
python3 _tools/materialize.py owners/acme/projects/launch-film/deliverables/ep1 \
  --job edit
# edit inside _media/work/edit/project/, export to _media/work/edit/exports/
python3 _tools/register_render.py owners/acme/projects/launch-film/deliverables/ep1 \
  --version v01 --file owners/acme/projects/launch-film/deliverables/ep1/_media/work/edit/exports/cut.mp4 \
  --job edit --name cut.mp4

# Common finish: technical QC then gate-checked delivery (both paths)
python3 _tools/qc_video.py owners/acme/projects/launch-film/deliverables/ep1 \
  --version v01
python3 _tools/deliver.py owners/acme/projects/launch-film/deliverables/ep1 \
  --version v01
```

Every command supports `--help`. Inside a workspace, the workspace `AGENTS.md`
routes to `_meta/tools.md` (a copied command catalog) and
`_meta/schema.md`; deliverable stage contracts name their exact commands.

## Install as a skill

Keep the folder named `icm-media`. Put it in your agent's skills directory
(e.g. `~/.agents/skills/icm-media/` for Codex/Gemini CLI,
`~/.claude/skills/icm-media/` for Claude Code), then ask the agent to use
"icm-media" or read `SKILL.md`.

## What's inside

- `SKILL.md`: method and routing; read `references/media-studio.md` first for
  media workspaces.
- `references/media-studio.md`: studio tree, media store rules, manifest/check
  schemas, deterministic commands, agent-vs-script boundary, walk test.
- `references/core.md`, `references/forms.md`, `references/system-map.md`,
  `references/bundle-from-sources.md`: inherited ICM method references.
  Restructure mode is inherited too; `references/media-studio.md` overrides its
  manual migration steps with the deterministic ingest/materialize/register/
  validate flow for existing media folders.
- `assets/templates/studio/`: workspace, owner, project, deliverable and
  pipeline (`video-edit`) templates, including the workspace-local
  `_meta/tools.md` command catalog and `_meta/schema.md`.
- `tools/`: deterministic Python 3 standard-library tools copied into a
  workspace's `_tools/` by `scaffold.py init`: `scaffold.py`, `ingest.py`,
  `index.py`, `validate.py`, `materialize.py`, `render.py`,
  `register_render.py`, `qc_video.py`, `deliver.py` (+ `studio_common.py`).
  `ffmpeg`/`ffprobe` are used only by render/QC. Run any with `--help`.
- `scripts/`: inherited generic ICM scripts (`links.py`, `quotes.py`, `viz.py`,
  `index.py`); the studio toolset lives in `tools/`.
- `tests/`: stdlib `unittest` suite; run `python3 -m unittest discover -s tests`.

## Licence and upstream

MIT, like upstream. Upstream remote:
`https://github.com/RinDig/icm-architect`. This fork adds the media studio form
and deterministic tooling; generic ICM docs remain compatible where they do
not conflict with `references/media-studio.md`.
