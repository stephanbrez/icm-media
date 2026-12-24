import tempfile
import unittest
from pathlib import Path

from helpers import init_workspace, run_tool, run_ws, scaffold_project


class ScaffoldTests(unittest.TestCase):
    def test_init_creates_workspace_and_copies_tools(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = init_workspace(tmp, name="Birch Studio", date="2026-12-20")
            self.assertTrue((ws / "AGENTS.md").is_file())
            self.assertTrue((ws / "CONTEXT.md").is_file())
            self.assertTrue((ws / "_meta" / "schema.md").is_file())
            self.assertTrue((ws / "_meta" / "tools.md").is_file())
            agents = (ws / "AGENTS.md").read_text()
            self.assertIn("_meta/tools.md", agents)
            for tool in ("scaffold.py", "ingest.py", "index.py", "validate.py",
                         "render.py", "register_render.py", "materialize.py",
                         "qc_video.py", "deliver.py", "studio_common.py"):
                self.assertTrue((ws / "_tools" / tool).is_file(), tool)
            self.assertTrue((ws / "_templates" / "pipelines" / "video-edit").is_dir())
            text = (ws / "AGENTS.md").read_text()
            self.assertIn("Birch Studio", text)
            self.assertRegex((ws / "_meta" / "schema.md").read_text(), "Manifest")

    def test_new_owner_writes_record_and_shelves(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = init_workspace(tmp)
            run_ws(ws, "scaffold.py", "new-owner", "acme-media",
                   "--name", "Acme Media", "--description", "Client",
                   "--date", "2026-12-20")
            owner = ws / "owners" / "acme-media"
            ctx = (owner / "CONTEXT.md").read_text()
            self.assertIn("type: owner", ctx)
            self.assertIn("id: acme-media", ctx)
            self.assertIn("description: Client", ctx)
            for name in ("factory", "delivered", "archive", "projects"):
                self.assertTrue((owner / name).is_dir(), name)

    def test_duplicate_owner_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = init_workspace(tmp)
            args = ("new-owner", "acme-media", "--name", "Acme Media",
                    "--description", "Client", "--date", "2026-12-20")
            run_ws(ws, "scaffold.py", *args)
            proc = run_ws(ws, "scaffold.py", *args, check=False)
            self.assertNotEqual(proc.returncode, 0)

    def test_project_requires_owner(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = init_workspace(tmp)
            proc = run_ws(ws, "scaffold.py", "new-project", "missing", "p1",
                          "--description", "x", "--date", "2026-12-20",
                          check=False)
            self.assertNotEqual(proc.returncode, 0)

    def test_new_project_and_deliverable_instantiate_pipeline(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = scaffold_project(tmp)
            project = ws / "owners" / "acme" / "projects" / "launch-film"
            self.assertIn("type: project", (project / "CONTEXT.md").read_text())
            self.assertTrue((project / "DECISIONS.md").is_file())
            self.assertTrue((project / "deliverables").is_dir())

            deliv = project / "deliverables" / "ep1"
            ctx = (deliv / "CONTEXT.md").read_text()
            self.assertIn("type: deliverable", ctx)
            self.assertIn("pipeline: video-edit", ctx)
            self.assertIn("owners/acme/projects/launch-film/deliverables/ep1", ctx)
            for name in ("AGENTS.md", "_media/CONTEXT.md", "_archive"):
                self.assertTrue((deliv / name).exists(), name)
            for name in ("source", "derived", "work", "renders", "batches"):
                self.assertTrue((deliv / "_media" / name).is_dir(), name)
            for stage in ("01_plan", "02_edit", "03_render", "04_deliver"):
                self.assertTrue((deliv / stage / "CONTEXT.md").is_file(), stage)
                self.assertTrue((deliv / stage / "output").is_dir(), stage)
                self.assertTrue((deliv / stage / "references").is_dir(), stage)
            stage_text = (deliv / "03_render" / "CONTEXT.md").read_text()
            self.assertNotIn("{owner}", stage_text)
            self.assertIn("owners/acme/projects/launch-film/deliverables/ep1", stage_text)

    def test_unknown_pipeline_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = init_workspace(tmp)
            run_ws(ws, "scaffold.py", "new-owner", "acme", "--name", "Acme",
                   "--description", "x", "--date", "2026-12-20")
            run_ws(ws, "scaffold.py", "new-project", "acme", "p1",
                   "--description", "x", "--date", "2026-12-20")
            proc = run_ws(ws, "scaffold.py", "new-deliverable", "acme", "p1", "d1",
                          "--pipeline", "nope", "--description", "x",
                          "--date", "2026-12-20", check=False)
            self.assertNotEqual(proc.returncode, 0)
            self.assertFalse((ws / "owners" / "acme" / "projects" / "p1" /
                              "deliverables" / "d1").exists())


if __name__ == "__main__":
    unittest.main()
