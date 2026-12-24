import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from helpers import run_ws, scaffold_project

DELIV = "owners/acme/projects/launch-film/deliverables/ep1"


def make_video(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([
        "ffmpeg", "-hide_banner", "-loglevel", "error",
        "-f", "lavfi", "-i", "color=c=blue:s=64x48:d=1",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-y", str(path),
    ], check=True)


def ingest_video(ws, tmp):
    src = Path(tmp) / "card" / "DCIM" / "100" / "C0001.mp4"
    make_video(src)
    run_ws(ws, "ingest.py", DELIV, "--batch", "card-a", "--input", str(src.parents[2]),
           "--kind", "footage", "--origin", "camera A", "--license", "owned",
           "--received", "2026-12-20")
    manifest = ws / DELIV / "_media" / "manifest.jsonl"
    return json.loads(manifest.read_text().splitlines()[0])


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),
                     "ffmpeg/ffprobe required")
class WorkMaterializeTests(unittest.TestCase):
    def test_materialize_creates_readable_work_copy_and_aliases(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = scaffold_project(tmp)
            row = ingest_video(ws, tmp)
            run_ws(ws, "materialize.py", DELIV, "--job", "edit",
                   "--asset", row["asset_id"], "--copy")
            work = ws / DELIV / "_media" / "work" / "edit"
            copy = work / "media" / "card-a" / "DCIM" / "100" / "C0001.mp4"
            self.assertTrue(copy.is_file())
            self.assertEqual(copy.read_bytes(),
                             (ws / row["path"]).read_bytes())
            self.assertTrue((work / "project").is_dir())
            aliases = [json.loads(l) for l in
                       (work / "aliases.jsonl").read_text().splitlines()]
            self.assertEqual(len(aliases), 1)
            a = aliases[0]
            self.assertEqual(a["asset_id"], row["asset_id"])
            self.assertEqual(a["batch"], "card-a")
            self.assertEqual(a["original_path"], "DCIM/100/C0001.mp4")
            self.assertEqual(a["work_path"],
                             f"{DELIV}/_media/work/edit/media/card-a/DCIM/100/C0001.mp4")
            self.assertTrue((work / "exports").is_dir())

            before = (work / "aliases.jsonl").read_text()
            run_ws(ws, "materialize.py", DELIV, "--job", "edit",
                   "--asset", row["asset_id"], "--copy")
            self.assertEqual(before, (work / "aliases.jsonl").read_text())

            # A changed work copy is never silently overwritten.
            copy.write_bytes(b"edited in place")
            proc = run_ws(ws, "materialize.py", DELIV, "--job", "edit",
                          "--asset", row["asset_id"], "--copy", check=False)
            self.assertNotEqual(proc.returncode, 0)

    def test_materialize_unknown_asset_and_bad_job_fail(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = scaffold_project(tmp)
            row = ingest_video(ws, tmp)
            proc = run_ws(ws, "materialize.py", DELIV, "--job", "edit",
                          "--asset", "ast_000000000000", check=False)
            self.assertNotEqual(proc.returncode, 0)
            proc = run_ws(ws, "materialize.py", DELIV, "--job", "Bad Job",
                          "--asset", row["asset_id"], check=False)
            self.assertNotEqual(proc.returncode, 0)

    def test_materialize_all_assets_when_no_asset_given(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = scaffold_project(tmp)
            row = ingest_video(ws, tmp)
            run_ws(ws, "materialize.py", DELIV, "--job", "edit", "--copy")
            aliases = [json.loads(l) for l in
                       (ws / DELIV / "_media" / "work" / "edit" / "aliases.jsonl")
                       .read_text().splitlines()]
            self.assertEqual([a["asset_id"] for a in aliases], [row["asset_id"]])

    def test_materialize_falls_back_to_symlink_with_warning_when_no_reflink(self):
        with tempfile.TemporaryDirectory() as tmp:
            probe = Path(tmp) / "a"
            probe.write_bytes(b"x")
            cp = shutil.which("cp")
            supports = False
            if cp:
                r = subprocess.run([cp, "--reflink=always", str(probe),
                                    str(Path(tmp) / "b")], capture_output=True)
                supports = r.returncode == 0
            if supports:
                self.skipTest("filesystem supports reflink; symlink fallback not exercised")
            ws = scaffold_project(tmp)
            row = ingest_video(ws, tmp)
            proc = run_ws(ws, "materialize.py", DELIV, "--job", "edit",
                          "--asset", row["asset_id"])
            self.assertIn("symlink", proc.stderr.lower())
            target = (ws / DELIV / "_media" / "work" / "edit" / "media" /
                      "card-a" / "DCIM" / "100" / "C0001.mp4")
            self.assertTrue(target.is_symlink())
            self.assertEqual(target.read_bytes(), (ws / row["path"]).read_bytes())
            self.assertFalse((ws / row["path"]).stat().st_mode & 0o222)
            if os.geteuid() != 0:
                with self.assertRaises(PermissionError):
                    target.write_bytes(b"edit through symlink")

    def test_register_nle_export_flows_through_qc_and_delivery(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = scaffold_project(tmp)
            row = ingest_video(ws, tmp)
            run_ws(ws, "materialize.py", DELIV, "--job", "edit", "--copy")
            work = ws / DELIV / "_media" / "work" / "edit"
            export = work / "exports" / "launch-cut.mp4"
            shutil.copyfile(work / "media" / "card-a" / "DCIM" / "100" / "C0001.mp4",
                            export)
            expected = export.read_bytes()
            run_ws(ws, "register_render.py", DELIV, "--version", "v01",
                   "--file", str(export), "--job", "edit", "--name", "launch-cut.mp4")
            render = ws / DELIV / "_media" / "renders" / "v01" / "launch-cut.mp4"
            self.assertTrue(render.is_file())
            self.assertEqual(render.read_bytes(), expected)
            rows = [json.loads(l) for l in
                    (ws / DELIV / "_media" / "manifest.jsonl").read_text().splitlines()]
            render_row = next(r for r in rows if r["role"] == "render")
            self.assertEqual(render_row["derived_from"], "work:edit")
            self.assertEqual(render_row["exported_from"],
                             f"{DELIV}/_media/work/edit/exports/launch-cut.mp4")
            self.assertFalse(export.exists())
            shutil.copyfile(render, export)
            proc = run_ws(ws, "register_render.py", DELIV, "--version", "v01",
                          "--file", str(export), "--job", "edit",
                          "--name", "launch-cut.mp4", check=False)
            self.assertNotEqual(proc.returncode, 0)
            self.assertTrue(export.exists())

            run_ws(ws, "qc_video.py", DELIV, "--version", "v01",
                   "--date", "2026-12-20")
            run_ws(ws, "deliver.py", DELIV, "--version", "v01",
                   "--date", "2026-12-20")
            run_ws(ws, "index.py")
            run_ws(ws, "validate.py", "--deep")
            delivered = ws / "owners" / "acme" / "delivered" / "launch-film" / "ep1" / "v01"
            self.assertTrue((delivered / "launch-cut.mp4").is_file())


if __name__ == "__main__":
    unittest.main()
