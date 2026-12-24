# {name} — studio method

Hierarchy: **owner → project → deliverable → stages**.

- Owner: durable client/entity context. `factory/` is the stable reference shelf;
  `delivered/` holds immutable approved masters; `projects/` holds engagements.
- Project: an engagement record with `CONTEXT.md`, `DECISIONS.md`, and
  `deliverables/`.
- Deliverable: an ICM workspace. Numbered folders are stages in execution
  order; each stage has a contract (`CONTEXT.md`), `references/`, and `output/`.
  Media lives in `_media/`, not in stage folders.

## One rule

If an operation has one correct result given its inputs, it is a script.
Agents handle judgment, ambiguity, and creative decisions only.

Scripts own ingest, indices, validation, rendering, QC, and delivery. Agents
never hash, copy, rename, probe, transcode, edit manifests, or hand-write
checks. Exact commands and flags: [_meta/tools.md](_meta/tools.md).

## Store layout

- `_media/source/sha256/<prefix>/<hash><ext>` — immutable content-addressed originals.
- `_media/derived/` — regenerable proxies and transforms.
- `_media/work/` — mutable editables and tool-friendly working copies.
- `_media/renders/vNN/` — versioned review renders with `check.md`.
- `_media/batches/` — provenance/rights records.
- `_media/manifest.jsonl` — generated index of logical assets and renders.

## Lifecycle

Record status lives in frontmatter (`active`, `parked`, `done`, `archived`).
Archive by moving to `_archive/` and recording status; there are no GO/STOP
folders. Delivery copies a passed render to owner `delivered/` with a manifest.

Generated files (`_index.md`, `_media/manifest.jsonl`) are rebuilt by script,
never edited by hand.
