import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from helpers import run_ws, scaffold_project
from studio_common_test import parse_frontmatter

DELIV = "owners/acme/projects/launch-film/deliverables/ep1"


def make_video(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([
        "ffmpeg", "-hide_banner", "-loglevel", "error",
        "-f", "lavfi", "-i", "color=c=blue:s=64x48:d=1",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-y", str(path),
    ], check=True)


def ingest_video(ws, tmp):
    src = Path(tmp) / "card" / "cam1.mp4"
    make_video(src)
    run_ws(ws, "ingest.py", DELIV, "--batch", "card-a", "--input", str(src),
           "--kind", "footage", "--origin", "camera A", "--license", "owned",
           "--received", "2026-12-20")
    manifest = ws / DELIV / "_media" / "manifest.jsonl"
    row = json.loads(manifest.read_text().splitlines()[0])
    return row


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),
                     "ffmpeg/ffprobe required")
class MediaPipelineTests(unittest.TestCase):
    def test_render_qc_index_validate_flow(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = scaffold_project(tmp)
            row = ingest_video(ws, tmp)
            run_ws(ws, "render.py", DELIV, "--version", "v01",
                   "--asset", row["asset_id"], "--name", "cut.mp4")
            render = ws / DELIV / "_media" / "renders" / "v01" / "cut.mp4"
            self.assertTrue(render.is_file())
            rows = [json.loads(l) for l in
                    (ws / DELIV / "_media" / "manifest.jsonl").read_text().splitlines()]
            renders = [r for r in rows if r["role"] == "render"]
            self.assertEqual(len(renders), 1)
            r = renders[0]
            self.assertTrue(r["asset_id"].startswith("rnd_"))
            self.assertEqual(r["derived_from"], row["asset_id"])
            self.assertEqual(r["version"], "v01")
            self.assertEqual(r["path"],
                             f"{DELIV}/_media/renders/v01/cut.mp4")
            # Version output is immutable: rendering same target again fails.
            proc = run_ws(ws, "render.py", DELIV, "--version", "v01",
                          "--asset", row["asset_id"], "--name", "cut.mp4",
                          check=False)
            self.assertNotEqual(proc.returncode, 0)

            proc = run_ws(ws, "qc_video.py", DELIV, "--version", "v01",
                          "--date", "2026-12-20")
            check = ws / DELIV / "_media" / "renders" / "v01" / "check.md"
            text = check.read_text()
            self.assertIn("status: pass", text)
            self.assertIn("checker: qc_video.py", text)
            self.assertIn("checked: 2026-12-20", text)

            run_ws(ws, "index.py")
            run_ws(ws, "validate.py", "--deep")
            media_idx = (ws / DELIV / "_media" / "_index.md").read_text()
            self.assertIn("renders/v01/cut.mp4", media_idx)

    def test_qc_fails_on_corrupt_render_and_min_duration(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = scaffold_project(tmp)
            row = ingest_video(ws, tmp)
            run_ws(ws, "render.py", DELIV, "--version", "v01",
                   "--asset", row["asset_id"], "--name", "cut.mp4")
            proc = run_ws(ws, "qc_video.py", DELIV, "--version", "v01",
                          "--min-duration", "5", "--date", "2026-12-20",
                          check=False)
            self.assertNotEqual(proc.returncode, 0)
            text = (ws / DELIV / "_media" / "renders" / "v01" / "check.md").read_text()
            self.assertIn("status: fail", text)
            self.assertIn("duration", text)

            bad_dir = ws / DELIV / "_media" / "renders" / "v02"
            bad_dir.mkdir()
            (bad_dir / "broken.mp4").write_bytes(b"not a video")
            proc = run_ws(ws, "qc_video.py", DELIV, "--version", "v02",
                          "--date", "2026-12-20", check=False)
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("status: fail", (bad_dir / "check.md").read_text())

    def test_deliver_refuses_failed_or_missing_check_and_delivers_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = scaffold_project(tmp)
            row = ingest_video(ws, tmp)
            run_ws(ws, "render.py", DELIV, "--version", "v01",
                   "--asset", row["asset_id"], "--name", "cut.mp4")
            delivered = ws / "owners" / "acme" / "delivered" / "launch-film" / "ep1" / "v01"
            proc = run_ws(ws, "deliver.py", DELIV, "--version", "v01",
                          "--date", "2026-12-20", check=False)
            self.assertNotEqual(proc.returncode, 0)
            self.assertFalse(delivered.exists())

            run_ws(ws, "qc_video.py", DELIV, "--version", "v01",
                   "--date", "2026-12-20")
            run_ws(ws, "deliver.py", DELIV, "--version", "v01",
                   "--date", "2026-12-20")
            self.assertTrue((delivered / "cut.mp4").is_file())
            self.assertEqual((delivered / "cut.mp4").read_bytes(),
                             (ws / DELIV / "_media" / "renders" / "v01" / "cut.mp4").read_bytes())
            manifest = (delivered / "delivery-manifest.md").read_text()
            self.assertIn("status: delivered", manifest)
            self.assertIn("sha256:", manifest)
            self.assertIn(DELIV, manifest)
            proc = run_ws(ws, "deliver.py", DELIV, "--version", "v01",
                          "--date", "2026-12-20", check=False)
            self.assertNotEqual(proc.returncode, 0)


if __name__ == "__main__":
    unittest.main()
