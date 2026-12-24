---
type: stage
id: 02_edit
status: pending
---

# 02_edit — decide the edit

One job: turn the approved plan into a concrete, machine-readable edit intent.

## Inputs

- Working (this run): `../01_plan/output/plan.md`, `../_media/manifest.jsonl`.
- Reference (every run): `../../../../../factory/` (exact paths only).

Do NOT load: source binaries in bulk, whole manifest media, other deliverables.

## Process

1. If `../01_plan/output/plan.md` is missing or its check failed, stop.
2. Select exact asset ids and write the edit manifest: order, trims, output
   name, and any transform arguments.
3. Keep the manifest text-only; never copy or rename media.

## Outputs

- `output/edit-manifest.md`

## Check

The next deterministic render step must be able to run from this manifest
without asking a question. A person spot-checks asset ids and trims.
