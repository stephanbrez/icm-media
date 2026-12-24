---
type: deliverable
id: {slug}
owner: {owner}
project: {project}
pipeline: video-edit
status: active
updated: {date}
description: {description}
---

# {slug} — {description}

Workspace path: `owners/{owner}/projects/{project}/deliverables/{slug}`.

## Outcome

Produce one approved, checked video render and deliver it to the owner's
`delivered/` shelf.

## Done when

A version under `_media/renders/vNN/` has `check.md` with `status: pass` and
has been delivered by `_tools/deliver.py`.

## Inputs

- Working (this run): `_media/manifest.jsonl` and the stage output folders.
- Reference (every run): `../../../../factory/` (brand, specs, design systems).
- Project shared: `../../shared/` (only exact paths named by a stage).

Do NOT load: source binaries in bulk, other deliverables, unused renders, or
the whole factory.

## Stages

| Stage | Job |
|---|---|
| `01_plan` | Decide what the piece is; write the plan/script |
| `02_edit` | Decide asset use and edit intent; write edit manifest |
| `03_render` | Run deterministic render and technical QC |
| `04_deliver` | Copy the passed render to owner delivered shelf |

## Check

Technical: `_tools/qc_video.py` must write `status: pass` in the render
version's `check.md`. Creative: a person reviews the render before delivery.
