"""Prepare reproducible desktop jobs and supervise the existing CLI."""

import json
import os
import secrets
import signal
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from tempfile import mkdtemp

from molviz.paths import PACKAGE
from molviz.models import model_clients
from molviz.local_studio.compiler import Recipe

TITLES = {
    "render": "Local Studio",
    "ai": "AI Studio",
    "agent": "Brief planner",
    "mine": "Method mining",
    "eval": "Evaluation",
}
SUITES = {
    "briefs_v1": "Recipe regression",
    "composition_v2": "Composition regression",
    "first_pass": "First-pass review",
    "agent_briefs": "Bilingual retrieval",
}


def write_json(path, data):
    path.write_text(
        json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


def optional(args, flag, value):
    if value:
        args.extend([flag, str(value)])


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

    def scene(self):
        for pattern in (
            "scene.json",
            "final/scene.json",
            "run-*/final/scene.json",
            "candidate-*/scene.json",
        ):
            path = next(self.outputs.glob(pattern), None)
            if path:
                return path
        return None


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
        record.update(status="Cancelled", recovered=True, error="The batch stopped before this job began.")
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


def history(workspace):
    jobs = []
    if workspace.is_dir():
        for path in workspace.glob("*/job.json"):
            try:
                if path.is_symlink() or path.parent.is_symlink() or (path.parent / "output").is_symlink():
                    continue
                record = json.loads(path.read_bytes())
                if record["workflow"] in TITLES and all(
                    isinstance(record.get(k), str) for k in ("status", "title", "started")
                ):
                    job = Job(path.parent, record)
                    recover_status(job)
                    jobs.append(job)
            except (OSError, KeyError, ValueError, TypeError):
                continue
    return sorted(jobs, key=lambda job: job.record["started"], reverse=True)


def prepare(workspace, workflow, fields):
    """Validate the form and snapshot all editable recipe/model parameters."""
    workspace = Path(workspace).expanduser().resolve()
    args = [workflow]
    recipe = models = request = None
    if workflow == "render":
        recipe = Recipe(fields["recipe"])
        recipe.validate()
        title = recipe["id"]
        optional(args, "--pdb", fields.get("input"))
        optional(args, "--source", fields.get("source"))
        optional(args, "--device", fields.get("device"))
        if fields.get("preview"):
            args.append("--preview")
    elif workflow == "ai":
        from molviz.ai_studio.projects.requests import validate_request

        request = fields["request"]
        validate_request(request)
        models = fields.get("models")
        title = request.get("brief", "").strip().split("\n")[0][:90] or {
            "adjust": "Local material edit", "restyle": "New local study", "quick": "Local study", "create": "Design from reference", "refine": "Refine version",
            "reuse": "Apply saved style", "export": "Render selected version",
            "recover": "Local recovery · " + request.get("origin", {}).get("file", ""),
        }[request["action"]]
    elif workflow == "agent":
        brief = fields["brief"].strip()
        reference = fields.get("reference")
        if not brief and not reference:
            raise ValueError("Enter a figure brief or choose a reference image.")
        title = brief.splitlines()[0][:75] if brief else "Style from " + Path(reference).name
        args += ["--brief", brief, "--max-rounds", str(fields["rounds"])]
        optional(args, "--pdb", fields.get("input"))
        optional(args, "--source", fields.get("source"))
        models = fields[
            "models"
        ]  # An empty role configuration explicitly selects local rules.
        if fields.get("compose") or reference:
            args.append("--compose")
        if reference:
            from molviz.reference.analysis import analyze

            fingerprint = analyze(reference).profile["sha256"]
            if fields.get("fingerprint") and fields["fingerprint"] != fingerprint:
                raise ValueError("Select the reference image again. Its contents changed.")
            args.extend(["--reference", str(Path(reference).resolve()), "--reference-sha256",
                         fingerprint, "--strength", str(fields.get("strength", 1))])
        if fields.get("send_reference"):
            if not reference or not models.get("planner") or not fields.get("fingerprint"):
                raise ValueError("Choose a reference and a planner before sharing a thumbnail.")
            args.append("--send-reference")
    elif workflow == "mine":
        from molviz.mining.text import method_source

        method_source(fields["url"])
        note = Path(fields["note"]).expanduser()
        if not note.is_file():
            raise ValueError("Select an existing method note.")
        title = note.stem
        args += ["--text", str(note.resolve()), "--source-url", fields["url"]]
        recipe = Recipe.load(fields["template"])
        optional(args, "--pdb", fields.get("input"))
    elif workflow == "eval":
        suite = fields["suite"]
        title = SUITES[suite]
        args += ["--suite", suite]
        if suite == "first_pass":
            if fields.get("human-reviews") and not fields.get("reviews"):
                raise ValueError("Select primary scorecards for paired human review.")
            for key in ("briefs", "reviews", "human-reviews"):
                if fields.get(key) and not Path(fields[key]).is_file():
                    raise ValueError(f"Select an existing file for {key}.")
                optional(args, "--" + key, fields.get(key))
    else:
        raise ValueError(f"Unknown workflow {workflow}")

    now = datetime.now().astimezone()
    workspace.mkdir(parents=True, exist_ok=True)
    external = workflow == "ai" and fields.get("external", False)
    if external:
        folder = workspace / ("mcp-" + secrets.token_hex(16))
        folder.mkdir(mode=0o700)
    else:
        folder = Path(mkdtemp(prefix=f"{now:%Y%m%d-%H%M%S}-{workflow}-", dir=workspace))
    job = Job(
        folder,
        dict(workflow=workflow, title=title, started=now.isoformat(timespec="microseconds")),
    )
    try:
        if request is not None:
            path = folder / "request.json"
            write_json(path, request)
            args += ["--request", str(path)]
            job.record["operation"] = "external" if external else request["action"]
            job.record["structure"] = Path(request.get("input", "")).name
        if recipe is not None:
            file = folder / "recipe.json"
            recipe.save(file)
            args += ["--recipe" if workflow == "render" else "--template", str(file)]
        if models is not None:
            model_clients(models, resolve=False)
            file = folder / "models.json"
            write_json(file, models)
            args += ["--model-config", str(file)]
        job.outputs.mkdir()
        dest = job.outputs / "report.json" if workflow == "eval" else job.outputs
        args += ["--out", str(dest)]
        job.save("Prepared", arguments=[] if external else args)
    except Exception:
        import shutil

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
            MOLVIZ_PYTHON=sys.executable,
        )
        if blender:
            env["MOLVIZ_BLENDER"] = blender
        command = [sys.executable, str(PACKAGE / "cli.py"), *job.record["arguments"]]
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
