---
type: stage
id: 04_deliver
status: pending
---

# 04_deliver — deliver the approved version

One job: copy a passed render into the owner's immutable delivered shelf.

## Inputs

- Working (this run): `../_media/renders/v01/check.md`,
  `../_media/renders/v01/` render files.
- Reference (every run): `../CONTEXT.md`.

Do NOT load: other versions, other deliverables, whole factory.

## Process

1. Confirm a person approved the creative review.
2. Run from the workspace root:
   `python3 _tools/deliver.py owners/{owner}/projects/{project}/deliverables/{slug} --version v01`
3. If the command refuses, stop; fix the cause and rerun.

## Outputs

- `owners/{owner}/delivered/{project}/{slug}/v01/` (masters, check, delivery manifest)

## Check

`_tools/deliver.py` exits 0 only when the version's `check.md` says `pass` and
writes the delivery manifest with checksums. It writes nothing on refusal.
