---
type: stage
id: 03_render
status: pending
---

# 03_render — render and check

One job: run the deterministic renderer and technical QC.

## Inputs

- Working (this run): `../02_edit/output/edit-manifest.md`,
  `../_media/manifest.jsonl`.
- Reference (every run): `../../../../../factory/` (exact paths only).

Do NOT load: source binaries directly; scripts resolve manifest asset ids.

## Process

1. If the edit manifest is missing, stop and say what is missing.
2. Run from the workspace root:
   `python3 _tools/render.py owners/{owner}/projects/{project}/deliverables/{slug} --version v01 --asset <asset_id> --name <output-name>`
   If editing in an NLE/DAW instead: materialize readable work media with
   `python3 _tools/materialize.py owners/{owner}/projects/{project}/deliverables/{slug} --job edit --asset <asset_id>`
   (reflink first, then warned symlink fallback; add `--copy` if the NLE/DAW rejects symlinks),
   edit inside `_media/work/edit/project/`, export to
   `_media/work/edit/exports/`, then register the export with
   `python3 _tools/register_render.py owners/{owner}/projects/{project}/deliverables/{slug} --version v01 --file <export> --job edit --name <output-name>`
   (moves the export into the version).
3. Run from the workspace root:
   `python3 _tools/qc_video.py owners/{owner}/projects/{project}/deliverables/{slug} --version v01`
4. If QC fails, stop; do not proceed or hand-edit `check.md`.

## Outputs

- `../_media/renders/v01/` (render file and generated `check.md`)

## Check

`_tools/qc_video.py` writes `status: pass` in `../_media/renders/v01/check.md`.
Any `fail` stops the pipeline.
