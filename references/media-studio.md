# Media studio — agent-first production workspaces

Read this when building or working in a media studio, client production
portfolio, or any workspace where binary media is produced by stages. It
extends the invariants in `SKILL.md` and the contract format in `core.md`.

## The rule that decides everything

**If an operation has one correct result given its inputs, it is a script.**
Agents handle judgment, ambiguity, and creative decisions only.

Scripts own ingest, content addressing, indexing, validation, rendering,
technical QC, and delivery. Agents never hash, copy, rename, probe, transcode,
edit manifests, or hand-write checks. A stage whose job is mechanical names the
exact command; the command is the stage.

## Hierarchy

`owner → project → deliverable → stages`

- **Owner** is a durable client/entity record. Its `factory/` is the stable L3
  reference shelf (brand, fonts, music, SFX, design systems, specs). Its
  `delivered/` is the immutable published shelf.
- **Project** is an engagement record (`CONTEXT.md`, `DECISIONS.md`) with a
  `shared/` shelf and `deliverables/`.
- **Deliverable** is a full ICM workspace: `AGENTS.md`, `CONTEXT.md`, numbered
  stages in execution order, and a media store `_media/`.

There are no GO/STOP folders and no numbered type bands. Status lives in
frontmatter (`active`, `parked`, `done`, `archived`). Numbers mean execution
order only inside a deliverable.

## Target tree

```
workspace/
├─ AGENTS.md                  L0 routing entry
├─ CONTEXT.md                 studio method, vocabulary, lifecycle
├─ _meta/schema.md            types, statuses, asset kinds, manifest/check schemas
├─ _templates/                copied starters: owner, project, deliverable, pipelines
├─ _tools/                    deterministic commands copied by scaffold init
└─ owners/
   ├─ _index.md               generated
   └─ <owner>/
      ├─ CONTEXT.md           owner record
      ├─ _index.md            generated projects catalog
      ├─ factory/             L3 stable reference
      ├─ delivered/           immutable masters by project/deliverable/version
      ├─ archive/
      └─ projects/
         └─ <project>/
            ├─ CONTEXT.md     project record, Next/Blocked
            ├─ DECISIONS.md   append-only why log
            ├─ _index.md      generated deliverables catalog
            ├─ shared/        project factory/working assets
            └─ deliverables/
               └─ <deliverable>/
                  ├─ AGENTS.md
                  ├─ CONTEXT.md          deliverable contract
                  ├─ _index.md           generated stage catalog
                  ├─ 01_<stage>/         CONTEXT.md, references/, output/
                  ├─ 02_<stage>/ ...
                  ├─ _media/
                  │  ├─ CONTEXT.md
                  │  ├─ manifest.jsonl   generated source + render index
                  │  ├─ source/sha256/<prefix>/<hash><ext>
                  │  ├─ derived/         regenerable proxies/transforms
                  │  ├─ work/<job>/       readable media/, project/, exports/, aliases.jsonl
                  │  ├─ renders/vNN/     review renders + check.md
                  │  ├─ batches/         provenance/rights records
                  │  └─ _index.md        generated summary
                  └─ _archive/
```

## Media store rules

- **Provenance and lifecycle are folders; content metadata is the manifest.**
- `source/` is content-addressed by SHA-256 and immutable. Filenames,
  ingest batches, kinds, license, and original paths live in the manifest/batch
  records, not in directory taxonomy. Agents query `manifest.jsonl`; they never
  crawl `source/`.
- `derived/` is regenerable; safe to delete/rebuild.
- `work/<job>/` is mutable and tool-friendly: `media/<batch>/<original_path>`
  holds readable work media, `project/` holds NLE/DAW editables, `exports/`
  holds exports for registration, and `aliases.jsonl` maps `asset_id` to source
  and work paths. Materialization tries **reflink** first; if the filesystem
  cannot reflink (e.g. ext4) it warns and falls back to a relative **symlink**
  to the content-addressed source (zero extra storage). Source objects are
  stored read-only (`0444`), so an app writing through the symlink fails instead
  of corrupting the store. Pass `--copy` when an NLE/DAW resolves or rejects
  symlinks and you explicitly accept duplicated blocks. Never import from
  `source/` directly; never let tools write sidecars into `source/`.
  `register_render.py` moves exports into `renders/vNN/`, so there is no second
  copy of the render.
- `renders/vNN/` is versioned and immutable. One version per review round;
  `check.md` sits beside its renders.
- `batches/<id>.md` records origin, received date, license, restrictions, notes.
  Rights/license come from a person or explicit CLI metadata, never invented by
  an agent.
- Logical asset ids are deterministic: `ast_<12hex>` from batch + original
  relative path; `rnd_<12hex>` from deliverable path + version + output name.
  Object paths come from content hash. Same bytes dedupe automatically.

## Deliverable contract and stages

Every stage `CONTEXT.md` has `## Inputs`, `## Process`, `## Outputs`, `## Check`
and a `Do NOT load:` line. Inputs are exact backticked paths split working vs
reference; binary assets are referenced by manifest `asset_id`. Stage `output/`
holds text/interchange artifacts (plan, script, edit manifest, notes,
delivery manifest), never copies of media. Review renders go to
`_media/renders/vNN/` and checks are written beside them.

The starter `video-edit` pipeline:

1. `01_plan` — judgment: write `output/plan.md`; human check.
2. `02_edit` — judgment: write `output/edit-manifest.md` (asset ids, order,
   trims, output name, transform args).
3. `03_render` — deterministic: run `_tools/render.py`, or for NLE/DAW work
   `_tools/materialize.py` → edit in `_media/work/<job>/project/` → export to
   `exports/` → `_tools/register_render.py`; then `_tools/qc_video.py`; any fail
   stops.
4. `04_deliver` — deterministic: `_tools/deliver.py` refuses unless
   `check.md` says `status: pass`; copies masters, check, and
   `delivery-manifest.md` to owner `delivered/`.

## Deterministic tools

`scaffold.py init PATH --name NAME` creates a workspace and copies all tools to
`_tools/`, templates to `_templates/`, and a workspace-local copy of this
command catalog to `_meta/tools.md` (routed from the workspace and deliverable
`AGENTS.md` files so a cold agent can discover every command without the skill).
All further commands run from the workspace root; every command supports
`--help`.

| Command | Job |
|---|---|
| `python3 _tools/scaffold.py new-owner SLUG --name NAME --description TEXT` | create owner record + shelves |
| `python3 _tools/scaffold.py new-project OWNER SLUG --description TEXT` | create project record |
| `python3 _tools/scaffold.py new-deliverable OWNER PROJECT SLUG --pipeline video-edit --description TEXT` | instantiate deliverable + stages |
| `python3 _tools/ingest.py DELIVERABLE --batch ID --input PATH --kind KIND --origin TEXT --license TEXT [--received DATE]` | content-addressed ingest + manifest/batch |
| `python3 _tools/index.py` | regenerate all `_index.md` and media summary |
| `python3 _tools/validate.py [--deep]` | records, contracts, links, manifest, optional hashes |
| `python3 _tools/render.py DELIVERABLE --version vNN --asset ASSET_ID --name OUT [--arg ...]` | deterministic ffmpeg render into immutable version |
| `python3 _tools/materialize.py DELIVERABLE --job JOB [--asset ASSET_ID ...] [--copy]` | readable work media by reflink → warned symlink fallback (`--copy` opts into full copy), `project/`, `exports/`, `aliases.jsonl` |
| `python3 _tools/register_render.py DELIVERABLE --version vNN --file EXPORT --name OUT [--job JOB]` | move an NLE/DAW export into immutable render version + manifest (no duplicate copy) |
| `python3 _tools/qc_video.py DELIVERABLE --version vNN [--min-duration S] [--max-duration S]` | probe video, write `check.md` |
| `python3 _tools/deliver.py DELIVERABLE --version vNN` | gate-checked immutable delivery + manifest |

Tools are idempotent where applicable, write generated files atomically, use
stable sorted output, exit nonzero on failure, and require no agent reasoning.

## Restructuring / adopting an existing media folder

Restructure mode applies: inventory read-only, classify files
(catalog / contract / factory / product / dead), find referrers, propose a
mapping, get approval, then migrate and validate. It is agent-guided and
approval-gated; for media, its manual copy/verify/remove steps are replaced by
deterministic tools:

1. **Inventory only.** Do not move, delete, or hash-copy media by hand. Identify
   source media vs editables vs renders vs factory assets and the likely
   owner/project/deliverable boundaries.
2. **Propose before touching.** Present the target studio tree and mapping;
   preserve the old tree until the migration is verified. Rights/license come
   from a person or existing records, never inferred by an agent.
3. **Create the studio and records deterministically.** From this skill's folder
   run `python3 tools/scaffold.py init <new-studio-path> --name NAME`. It copies
   the tools into `<new-studio-path>/_tools/` and the command catalog into
   `_meta/tools.md`. From then on run every command from the new workspace root
   (same table as Deterministic tools above; `python3 _tools/<tool>.py --help`).
   Create records with `_tools/scaffold.py new-owner/new-project/
   new-deliverable`; import existing source media with `_tools/ingest.py`
   (content-addressed, hashed, deduped, probed, batch metadata).
4. **Adopt editables and outputs through tools.** `_tools/materialize.py`
   creates readable work shelves (`_media/work/<job>/media`, `project/`,
   `exports/`). Copy approved existing project files into
   `_media/work/<job>/project/` as part of the migration. Stage exports in
   `_media/work/<job>/exports/` and run `_tools/register_render.py` to move them
   into immutable `_media/renders/vNN/`; `_tools/qc_video.py` writes `check.md`;
   `_tools/deliver.py` copies only passed versions to owner `delivered/`.
   Unchecked legacy outputs are marked unverified, never silently passed.
5. **Verify and retire.** Run `_tools/index.py` and `_tools/validate.py --deep`;
   remove old paths only after parity is confirmed and the approval gate allows
   it.

## Walk test (this variant)

A cold agent dropped at the workspace root or a deliverable, with no memory:

1. Open root `AGENTS.md` or deliverable `AGENTS.md`. Can it route in one read?
2. Open the deliverable `CONTEXT.md`: is the outcome, done-when, input, stage
   table, and check clear?
3. Can it state stage status from files/checks without crawling media?
4. Does `python3 _tools/validate.py` pass and do generated indexes resolve?
5. Can it name the exact deterministic command for each mechanical step?
6. Does one stage contract plus its named inputs stay under about 8,000 tokens
   (manifests/contracts, not binaries)?

## Failure modes

- Filing source media by hand or by ingest batch instead of content-addressed
  objects + manifest.
- Agent editing `manifest.jsonl`, `_index.md`, or `check.md` instead of running
  the tool.
- Copying media into stage `output/` instead of referencing manifest assets.
- Hand-authoring license/rights or filling gaps with guesses.
- Handing an NLE/DAW a source object path so it writes sidecars into `source/`.
- Creating speculative stage folders or pipelines nobody repeats.
- Two homes for state (e.g. status in a directory move and in frontmatter).
