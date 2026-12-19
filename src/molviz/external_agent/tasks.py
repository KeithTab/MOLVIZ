"""Supervise Blender work without holding a tool call open for the full render."""

import json
import os
import re
import signal
import subprocess
import sys
import threading

from molviz.ai_studio.projects.archive import stamp
from molviz.ai_studio.projects.inputs import write
from molviz.desktop.jobs import process_stamp
from molviz.paths import IN_CHECKOUT, PACKAGE

from .projects import check_export, exclusive, find


def status(job, state):
    budget = state["settings"]["calls"]
    result = dict(project_id=job.folder.name, status=job.record["status"], stage=state["stage"],
                  previews=[v["id"] for v in state["versions"]],
                  attempts_left=budget - state["external"]["attempts"],
                  can_review=state["settings"]["review"], camera_locked=bool(state["settings"]["camera"]),
                  approval_required=state["settings"].get("preview_only", True),
                  approved_version=job.record.get("approved_version"),
                  details_left=max(0, 3 - state["external"].get("details", 0)) if state["settings"]["review"] else 0)
    if result["status"] == "Failed":
        result["error"] = job.record.get("error") or "Render failed."
    if state.get("final"):
        result.update(exported_version=state["final"]["version"], output=str(job.outputs / "final"),
                      files=["render.png", "scene.blend", "program.py", "scene.json", "provenance.json"])
    return result


class Tasks:
    def __init__(self, workspace, project_id=None, blender=None):
        self.workspace = workspace
        self.project_id = project_id
        self.blender = blender
        self.lock = threading.Lock()
        self.active = None

    def authorize(self, project_id):
        if self.project_id is not None and project_id != self.project_id:
            raise ValueError("This connection is restricted to the project launched in AI Studio.")

    def find(self, project_id):
        self.authorize(project_id)
        return find(self.workspace, project_id)

    def poll(self):
        if self.active and self.active[1].poll() is not None:
            self.active = None

    def inspect(self, project_id, wait=0):
        self.authorize(project_id)
        with self.lock:
            self.poll()
            process = self.active[1] if self.active and self.active[0] == project_id else None
        if process and wait:
            try:
                process.wait(timeout=wait)
            except subprocess.TimeoutExpired:
                pass
        return status(*find(self.workspace, project_id))

    def start(self, project_id, action, version=None, script=None):
        self.authorize(project_id)
        with self.lock, exclusive(self.workspace, project_id) as (job, state, fd):
            self.poll()
            if self.active or job.record["status"] == "Running":
                raise ValueError("A render is already running. Check molviz_status.")
            if state.get("final"):
                raise ValueError("This project has already been exported. Prepare a new project for changes.")
            base = action == "preview" and version == "source" and state["external"].get("starting_scene")
            if version is not None and not base and (not re.fullmatch("v[0-9]{2}", version)
                                                     or version not in [v["id"] for v in state["versions"]]):
                raise ValueError("Choose an existing preview version.")
            if action == "preview":
                if not script or not script.strip() or len(script.encode()) > 60000:
                    raise ValueError("Submit one Blender Python script of up to 60 KB.")
                external = state["external"]
                if external["attempts"] >= state["settings"]["calls"]:
                    raise ValueError("No preview attempts left. Export an existing version or start a new project.")
                external["attempts"] += 1
                job.record.pop("approved_version", None)
                job.record.pop("approved_scene", None)
            elif action != "export" or not version:
                raise ValueError("Choose a preview version to export.")
            else:
                check_export(job, state, version)

            state["stage"] = "queued"
            write(job.outputs / "session.json", state)
            command = [sys.executable, "-I", "-m", "molviz.external_agent.worker", str(job.folder)]
            env = os.environ.copy()
            if self.blender:
                env["MOLVIZ_BLENDER"] = self.blender
            if IN_CHECKOUT:
                command[1] = "-P"
                env["PYTHONPATH"] = str(PACKAGE.parent)
            with (job.folder / "console.log").open("ab") as log:
                process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=log, stderr=log,
                                           start_new_session=True, pass_fds=(fd,), env=env)
            self.active = (project_id, process)
            # The child waits for this message before updating the job record.
            with process.stdin as pipe:
                job.record.pop("recovered", None)
                job.save("Running", pid=process.pid, process_stamp=process_stamp(process.pid), error=None)
                pipe.write(json.dumps(dict(action=action, version=version, script=script or "")).encode())
            return dict(project_id=project_id, status="Running", next="Poll molviz_status with wait_seconds=3.")

    def cancel(self, project_id=None):
        if project_id is not None:
            self.authorize(project_id)
        with self.lock:
            self.poll()
            if self.active and project_id in (None, self.active[0]):
                identifier, process = self.active
                process.terminate()
                try:
                    process.wait(timeout=4)
                except subprocess.TimeoutExpired:
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    process.wait()
                self.active = None
                with exclusive(self.workspace, identifier) as (job, state, _):
                    if (job.record.get("pid") == process.pid and not state.get("final")
                            and job.record["status"] not in ("Waiting", "Completed")):
                        job.record.pop("recovered", None)
                        state["stage"] = "cancelled"
                        state["events"].append(dict(stage="cancelled", message="Render cancelled by the external agent.",
                                                    time=stamp()))
                        write(job.outputs / "session.json", state)
                        job.save("Cancelled", error=None)
                    return status(job, state)
            if project_id is not None:
                raise ValueError("This connection has no active render for that project.")
