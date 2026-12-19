"""One preview or export per subprocess. Blender still runs inside AI Studio isolation."""

import json
from pathlib import Path
import signal
import sys
from tempfile import TemporaryDirectory

from molviz.ai_studio.generation.session import Session, description, safe_diagnostic
from molviz.ai_studio.projects.archive import previous, read
from molviz.ai_studio.projects.project import Project
from molviz.ai_studio.validation.policy import STEP
from molviz.desktop.jobs import Job
from molviz.rendering.installation import blender_bin
from .projects import check_export, starting_scene


def preview(session, script, base_version):
    project = session.p
    name = f"v{len(project.state['versions']) + 1:02}"
    folder = project.folder / name
    code = session.prepare(script)
    source = None
    program = code
    if base_version and not code.startswith("# REBUILD\n"):
        if base_version == "source":
            source = starting_scene(project)
        else:
            _, _, source = previous(project.folder, base_version)
        program = (source / "program.py").read_text() + STEP + code
    if len(program.encode()) > 480000:
        raise ValueError("Start a fresh script without a base version.")
    # A cancelled process must not occupy the next version number.
    with TemporaryDirectory(prefix=".pending-", dir=project.folder.parent) as scratch:
        staged = Path(scratch) / name
        summary = session.build(staged, code, source)
        staged.rename(folder)
    project.state["selected"] = name
    project.record_version(folder, description(code, "External agent preview"), program, summary)
    project.event("waiting", f"Preview {name} ready. Review the image or export this version.")


def run(folder, task):
    job = Job(folder, read(folder / "job.json"))
    project = None
    try:
        project = Project(job.outputs, None)
        session = Session(project, blender_bin(), None, None)
        if task["action"] == "preview":
            preview(session, task["script"], task.get("version"))
            job.save("Waiting", error=None)
        elif task["action"] == "export":
            _, choice, _ = previous(job.outputs, task["version"])
            check_export(job, project.state, choice["id"])
            session.export(choice)
            job.save("Completed", error=None)
        else:
            raise ValueError("Unsupported external action.")
    except Exception as exc:
        diagnostic = safe_diagnostic(exc, task.get("script", ""))
        if project:
            project.event("failed", diagnostic)
        job.save("Failed", error=diagnostic)
        raise


def stop(signum, frame):
    # Unwind subprocess.run and the temporary staging directories on cancellation.
    raise SystemExit(128 + signum)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, stop)
    run(Path(sys.argv[1]), json.load(sys.stdin))
