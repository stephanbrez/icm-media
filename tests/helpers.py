import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
TOOLS = REPO / "tools"


def run_tool(script, *args, cwd=None, check=True):
    """Run a repo tool, default cwd repo root."""
    proc = subprocess.run(
        [sys.executable, str(TOOLS / script), *map(str, args)],
        cwd=str(cwd or REPO),
        text=True,
        capture_output=True,
    )
    if check and proc.returncode != 0:
        raise AssertionError(
            f"{script} exited {proc.returncode}\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
        )
    return proc


def run_ws(ws, script, *args, check=True):
    """Run a tool copied into a workspace's _tools, from the workspace root."""
    proc = subprocess.run(
        [sys.executable, str(Path(ws) / "_tools" / script), *map(str, args)],
        cwd=str(ws),
        text=True,
        capture_output=True,
    )
    if check and proc.returncode != 0:
        raise AssertionError(
            f"{script} exited {proc.returncode}\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
        )
    return proc


def init_workspace(tmp_path, name="Test Studio", date="2026-12-20"):
    ws = Path(tmp_path) / "studio"
    run_tool("scaffold.py", "init", ws, "--name", name, "--date", date)
    return ws


def scaffold_project(tmp_path, date="2026-12-20"):
    ws = init_workspace(tmp_path, date=date)
    run_ws(ws, "scaffold.py", "new-owner", "acme", "--name", "Acme Media",
           "--description", "Test client", "--date", date)
    run_ws(ws, "scaffold.py", "new-project", "acme", "launch-film",
           "--description", "Launch film", "--date", date)
    run_ws(ws, "scaffold.py", "new-deliverable", "acme", "launch-film", "ep1",
           "--pipeline", "video-edit", "--description", "Episode one",
           "--date", date)
    return ws
