import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from helpers import run_ws, scaffold_project

DELIV = "owners/acme/projects/launch-film/deliverables/ep1"


def manifest(ws):
    p = ws / DELIV / "_media" / "manifest.jsonl"
    return [json.loads(line) for line in p.read_text().splitlines() if line.strip()]


class IngestTests(unittest.TestCase):
    def test_ingest_single_file_is_content_addressed_and_idempotent(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = scaffold_project(tmp)
            src = Path(tmp) / "client" / "brief.txt"
            src.parent.mkdir()
            data = b"hello media\n"
            src.write_bytes(data)
            digest = hashlib.sha256(data).hexdigest()
            args = (DELIV, "--batch", "acme-upload", "--input", str(src),
                    "--kind", "other", "--origin", "client email",
                    "--license", "owned", "--received", "2026-12-20")
            run_ws(ws, "ingest.py", *args)

            obj = ws / DELIV / "_media" / "source" / "sha256" / digest[:2] / f"{digest}.txt"
            self.assertTrue(obj.is_file())
            self.assertEqual(obj.read_bytes(), data)
            self.assertFalse(obj.stat().st_mode & 0o222)
            rows = manifest(ws)
            self.assertEqual(len(rows), 1)
            row = rows[0]
            self.assertEqual(row["role"], "source")
            self.assertEqual(row["object"], f"sha256:{digest}")
            self.assertEqual(row["path"], str(obj.relative_to(ws)))
            self.assertEqual(row["kind"], "other")
            self.assertEqual(row["batch"], "acme-upload")
            self.assertEqual(row["original_name"], "brief.txt")
            self.assertEqual(row["license"], "owned")
            self.assertEqual(row["status"], "available")
            self.assertEqual(row["size"], len(data))
            self.assertTrue(row["asset_id"].startswith("ast_"))
            batch = (ws / DELIV / "_media" / "batches" / "acme-upload.md").read_text()
            self.assertIn("license: owned", batch)
            self.assertIn("origin: client email", batch)

            before = (ws / DELIV / "_media" / "manifest.jsonl").read_text()
            run_ws(ws, "ingest.py", *args)
            after = (ws / DELIV / "_media" / "manifest.jsonl").read_text()
            self.assertEqual(before, after)

    def test_directory_ingest_preserves_paths_and_dedupes_objects(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = scaffold_project(tmp)
            src = Path(tmp) / "card"
            (src / "A").mkdir(parents=True)
            (src / "B").mkdir()
            (src / "A" / "one.txt").write_bytes(b"same")
            (src / "B" / "two.txt").write_bytes(b"same")
            run_ws(ws, "ingest.py", DELIV, "--batch", "card-a",
                   "--input", str(src), "--kind", "other",
                   "--origin", "camera A", "--license", "owned",
                   "--received", "2026-12-20")
            rows = manifest(ws)
            self.assertEqual(len(rows), 2)
            self.assertEqual({r["original_path"] for r in rows}, {"A/one.txt", "B/two.txt"})
            self.assertEqual(len({r["asset_id"] for r in rows}), 2)
            self.assertEqual(len({r["path"] for r in rows}), 1)
            objects = [p for p in (ws / DELIV / "_media" / "source").rglob("*") if p.is_file()]
            self.assertEqual(len(objects), 1)

    def test_missing_license_fails_and_writes_no_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = scaffold_project(tmp)
            src = Path(tmp) / "x.txt"
            src.write_text("x")
            proc = run_ws(ws, "ingest.py", DELIV, "--batch", "b1",
                          "--input", str(src), "--kind", "other",
                          "--origin", "x", "--received", "2026-12-20", check=False)
            self.assertNotEqual(proc.returncode, 0)
            self.assertFalse((ws / DELIV / "_media" / "manifest.jsonl").exists())

    def test_invalid_kind_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = scaffold_project(tmp)
            src = Path(tmp) / "x.txt"
            src.write_text("x")
            proc = run_ws(ws, "ingest.py", DELIV, "--batch", "b1",
                          "--input", str(src), "--kind", "video",
                          "--origin", "x", "--license", "owned",
                          "--received", "2026-12-20", check=False)
            self.assertNotEqual(proc.returncode, 0)


if __name__ == "__main__":
    unittest.main()
