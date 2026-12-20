"""Create local handoffs and restrict the server to a single named snapshot."""

from contextlib import contextmanager
import fcntl
import os
from pathlib import Path
import re
import shutil
import sys

from molviz.ai_studio.execution.runner import isolation_tool
from molviz.ai_studio.projects.archive import checked, previous, read, read_session
from molviz.ai_studio.projects.project import Project
from molviz.desktop.jobs import Job, prepare, recover_status


def _save_start(project):
    """Store the selected editable scene locally. The MCP client receives no prior script or image."""
    origin = project.request["origin"]
    old, version, base = previous(origin["output"], origin["version"])
    if old["input"]["data_sha256"] != project.state["input"]["data_sha256"]:
        raise ValueError("The selected project changed. Prepare it again.")
    folder = project.folder / ".start"
    folder.mkdir(mode=0o700)
    for name in ("scene.blend", "program.py"):
        shutil.copyfile(base / name, folder / name)
    project.state["external"]["starting_scene"] = {
        "scene_sha256": version["scene_sha256"], "program_sha256": version["program_sha256"],
        "parts": version["details"].get("geometry", {}).get("parts"),
    }
    starting_scene(project)


def starting_scene(project):
    source = project.state["external"].get("starting_scene")
    folder = project.folder / ".start"
    if not source or folder.is_symlink():
        raise ValueError("No editable starting scene was authorized for this project.")
    checked(folder, "scene.blend", source["scene_sha256"])
    checked(folder, "program.py", source["program_sha256"])
    return folder


def handoff(workspace, request):
    """Only a local user can prepare inputs and grant image permissions."""
    if request.get("action") not in ("create", "refine"):
        raise ValueError("Use a new structure or a saved AI Studio version.")
    if request.get("use_scene") and request["action"] != "refine":
        raise ValueError("Select a saved preview to provide a starting scene.")
    isolation_tool()
    request = {"preview_only": True, **request}
    job = prepare(workspace, {"request": request, "external": True})
    try:
        project = Project(job.outputs, request)
        project.load()
        project.state.update(external=dict(attempts=0), planner=None, critic=None)
        if request.get("use_scene") is True:
            _save_start(project)
        project.event("waiting", "Ready for an external agent. Copy the project ID to your MCP client.")
        job.save("Waiting", structure=project.state["input"]["name"])
    except Exception:
        job.save("Failed", error="Could not snapshot the selected input or references.")
        raise
    return job.folder.name


def find(workspace, project_id):
    if not isinstance(project_id, str) or not re.fullmatch(r"mcp-[0-9a-f]{32}", project_id):
        raise ValueError("Use the project ID from AI Studio → External agent.")
    folder = workspace / project_id
    try:
        if any(p.is_symlink() for p in (folder, folder / "job.json", folder / "output")):
            raise ValueError
        job = Job(folder, read(folder / "job.json"))
        if job.record.get("workflow") != "ai" or job.record.get("operation") != "external":
            raise ValueError
        state = read_session(job.outputs)
        if "external" not in state or job.record.get("revoked"):
            raise ValueError
        recover_status(job)
        return job, state
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        raise ValueError("Project unavailable. Check the workspace, project ID and access in AI Studio.") from None


@contextmanager
def exclusive(workspace, project_id):
    """Inherit this lock in the renderer, including when the MCP host disconnects."""
    job, _ = find(workspace, project_id)
    fd = os.open(job.folder, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError("This project is busy. Check molviz_status.") from None
        # Re-read after acquiring the lock in case another process just finished.
        job, state = find(workspace, project_id)
        yield job, state, fd
    finally:
        os.close(fd)


def approve(workspace, project_id, version):
    """Only the local desktop and CLI can authorize an exact version for export."""
    with exclusive(workspace, project_id) as (job, state, _):
        if state.get("final") or job.record["status"] == "Running":
            raise ValueError("Choose a completed preview from an open project.")
        _, chosen, _ = previous(job.outputs, version)
        job.save(job.record["status"], approved_version=chosen["id"],
                 approved_scene=chosen["scene_sha256"])


def check_export(job, state, version):
    if state["settings"].get("preview_only", True):
        chosen = next((v for v in state["versions"] if v["id"] == version), None)
        if (not chosen or job.record.get("approved_version") != version
                or job.record.get("approved_scene") != chosen["scene_sha256"]):
            raise ValueError("Local approval required. Ask the user to review and approve this version in AI Studio.")


def revoke(workspace, project_id):
    with exclusive(workspace, project_id) as (job, _, _):
        status = job.record["status"]
        job.save("Closed" if status == "Waiting" else status, revoked=True)


def server_command(workspace):
    """Build a shell-quoted command for the exact desktop runtime and workspace."""
    import shlex
    from molviz.paths import IN_CHECKOUT
    app = os.environ.get("APPIMAGE")
    launcher = [app, "--cli"] if app and not IN_CHECKOUT else [sys.executable, "-m", "molviz.cli"]
    return shlex.join(["codex", "mcp", "add", "molviz", "--", *launcher, "mcp", "serve",
                       "--workspace", str(Path(workspace).resolve())])
