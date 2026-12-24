---
type: stage
id: 01_plan
status: pending
---

# 01_plan — define the piece

One job: turn the brief and references into a production plan.

## Inputs

- Working (this run): `../CONTEXT.md`, `../_media/manifest.jsonl`.
- Reference (every run): `../../../../../factory/` (exact paths only).
- Reference (every run): `../../../shared/` (exact paths only).

Do NOT load: source binaries, other deliverables, unused renders, whole factory.

## Process

1. If a named input is missing or empty, stop and say which.
2. Read the manifest, not the media files.
3. Write a short plan: message, structure, asset ids needed, constraints.

## Outputs

- `output/plan.md`

## Check

A person reads the plan and confirms the message, scope, and constraints before
editing starts. Write the verdict in `output/check.md` (`pass` or `fail: <why>`).
