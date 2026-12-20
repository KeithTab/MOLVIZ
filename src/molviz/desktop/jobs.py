"""Save AI Studio projects and supervise their worker processes."""

import json
import os
import secrets
import shutil
import signal
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from tempfile import mkdtemp

from molviz.paths import IN_CHECKOUT, PACKAGE
from molviz.models import model_clients


def write_json(path, data):
    path.write_text(
        json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


@dataclass
class Job:
    folder: Path
    record: dict

    def save(self, state, **extra):
        self.record.update(status=state, **extra)
        temp = self.folder / ".job.tmp"
        write_json(temp, self.record)
        temp.replace(self.folder / "job.json")

    @property
    def outputs(self):
        return self.folder / "output"

    def artifacts(self):
        return sorted(
            p
            for p in self.outputs.rglob("*")
            if p.is_file()
            and not any(
                part.startswith(".") for part in p.relative_to(self.outputs).parts
            )
        )


def process_stamp(pid):
    """Differentiate a live job from a PID reused after a desktop restart."""
    if type(pid) is not int or pid <= 0:
        return None
    try:
        fields = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[-1].split()
        return fields[19] if fields[0] != "Z" else None
    except (OSError, IndexError):
        return None


def recover_status(job):
    """Infer an interrupted AI job's status without changing its files on disk."""
    record = job.record
    if record["workflow"] != "ai" or record["status"] not in ("Running", "Queued"):
        return
    stamp = process_stamp(record.get("pid"))
    if stamp and stamp == (record.get("process_stamp") or stamp):
        return
    if record["status"] == "Queued":
        record.update(status="Cancelled", recovered=True, error="This queued task never started.")
        return
    try:
        state = json.loads((job.outputs / "session.json").read_bytes())
        if state.get("stage") == "failed" and state.get("events"):
            message = state["events"][-1].get("message")
            if isinstance(message, str) and message:
                record.update(status="Failed", recovered=True, error=message[:600])
                return
        if state.get("stage") == "ready_for_review" and state.get("selected") and (
                job.outputs / state["selected"] / "render.png").is_file():
            record.update(status="Completed", recovered=True)
            return
        if state.get("stage") == "done" and all(
            (job.outputs / "final" / name).is_file()
            for name in ("scene.blend", "render.png", "program.py", "provenance.json")
        ):
            record.update(status="Completed", recovered=True)
            return
    except (ValueError, AttributeError, OSError):
        pass
    record.update(status="Failed", recovered=True,
                  error="The worker was interrupted. Open the last completed version to continue.")


def read_job(folder):
    """Leave unknown or older non-AI workspace entries untouched."""
    path = folder / "job.json"
    try:
        if folder.is_symlink() or path.is_symlink() or (folder / "output").is_symlink():
            return None
        record = json.loads(path.read_bytes())
        if (not isinstance(record, dict) or record.get("workflow") != "ai"
                or not all(isinstance(record.get(k), str) for k in ("status", "title", "started"))):
            return None
        job = Job(folder, record)
        recover_status(job)
        return job
    except (OSError, KeyError, ValueError, TypeError):
        return None


def history(workspace):
    jobs = (read_job(path.parent) for path in workspace.glob("*/job.json"))
    return sorted(filter(None, jobs), key=lambda job: job.record["started"], reverse=True)


def prepare(workspace, fields):
    """Validate before creating a directory. Never store credentials with a project."""
    from molviz.ai_studio.projects.requests import validate_request

    request = fields["request"]
    validate_request(request)
    models = fields.get("models")
    if models is not None:
        model_clients(models, resolve=False)
    action = request["action"]
    title = request.get("brief", "").strip().split("\n")[0][:90] or {
        "adjust": "Material edit", "restyle": "New local preview", "quick": "Local preview",
        "create": "Design from reference", "refine": "Refine version",
        "reuse": "Apply saved style", "export": "Render selected version",
        "recover": "Local recovery · " + request.get("origin", {}).get("file", ""),
    }[action]
    now = datetime.now().astimezone()
    workspace = Path(workspace).expanduser().resolve()
    workspace.mkdir(parents=True, exist_ok=True)
    external = fields.get("external", False)
    if external:
        folder = workspace / ("mcp-" + secrets.token_hex(16))
        folder.mkdir(mode=0o700)
    else:
        folder = Path(mkdtemp(prefix=f"{now:%Y%m%d-%H%M%S}-ai-", dir=workspace))
    job = Job(folder, dict(
        workflow="ai", title=title, started=now.isoformat(timespec="microseconds"),
        operation="external" if external else action,
        structure=fields.get("structure") or Path(request.get("input") or "").name,
    ))
    try:
        path = folder / "request.json"
        write_json(path, request)
        args = ["ai", "--request", str(path)]
        if models is not None:
            file = folder / "models.json"
            write_json(file, models)
            args += ["--model-config", str(file)]
        job.outputs.mkdir()
        args += ["--out", str(job.outputs)]
        job.save("Prepared", arguments=[] if external else args)
    except Exception:
        shutil.rmtree(folder)
        raise
    return job


class Worker:
    """A separate process tree with an on-disk log that the UI tails."""

    def __init__(self, job, blender, cache, *, model_keys=None):
        self.job = job
        env = dict(
            os.environ,
            PYTHONUTF8="1",
            PYTHONIOENCODING="utf-8",
            PYTHONUNBUFFERED="1",
            MOLVIZ_CACHE=str(cache),
        )
        if blender:
            env["MOLVIZ_BLENDER"] = blender
        if IN_CHECKOUT:
            env["PYTHONPATH"] = str(PACKAGE.parent)
        command = [sys.executable, "-P" if IN_CHECKOUT else "-I", "-m", "molviz", *job.record["arguments"]]
        if model_keys:
            command.append("--model-keys-stdin")
        self.cancelled = False
        with (job.folder / "console.log").open("wb") as stream:
            try:
                self.process = subprocess.Popen(
                    command,
                    stdin=subprocess.PIPE if model_keys else subprocess.DEVNULL,
                    stdout=stream,
                    stderr=subprocess.STDOUT,
                    env=env,
                    start_new_session=True,
                )
            except OSError as exc:
                job.save("Failed", error=str(exc))
                raise
        if model_keys:
            try:
                with self.process.stdin as channel:
                    channel.write(json.dumps(model_keys).encode("utf-8"))
            except BrokenPipeError:
                pass  # Startup failures are reported in the worker log and by poll().
        job.save("Running", pid=self.process.pid, process_stamp=process_stamp(self.process.pid))

    def cancel(self):
        if self.process.poll() is not None:
            return
        try:
            os.killpg(self.process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        self.cancelled = True

    def poll(self):
        code = self.process.poll()
        if code is not None:
            state = (
                "Cancelled"
                if self.cancelled
                else ("Completed" if code == 0 else "Failed")
            )
            self.job.save(
                state,
                exit_code=code,
                finished=datetime.now().astimezone().isoformat(timespec="seconds"),
            )
        return code
