# `_media` — asset store

Do NOT load binaries in bulk. Query generated `manifest.jsonl` (or
`_index.md`) and resolve exact paths for the assets the stage names.

- `source/sha256/` — immutable content-addressed originals. Written only by
  `_tools/ingest.py`.
- `derived/` — regenerable proxies/transforms; safe to delete and rebuild.
- `work/` — mutable editables and tool-friendly working copies.
- `renders/vNN/` — versioned review renders; each version gets `check.md`.
- `batches/` — provenance and rights records.

Never edit, rename, or move source objects. Never let a tool write into
`source/`; import through `work/`.
