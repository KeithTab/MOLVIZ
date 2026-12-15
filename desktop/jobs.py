"""Prepare reproducible desktop jobs and supervise the existing CLI."""

import json
import os
import signal
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from tempfile import mkdtemp

from molviz.agent.provider import model_clients
from molviz.cli import ROOT
from molviz.config import Recipe

TITLES = {
    "render": "Render studio",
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
            "run-*/final/scene.json",
            "candidate-*/scene.json",
        ):
            path = next(self.outputs.glob(pattern), None)
            if path:
                return path
        return None


def history(workspace):
    jobs = []
    if workspace.is_dir():
        for path in workspace.glob("*/job.json"):
            try:
                record = json.loads(path.read_bytes())
                if record["workflow"] in TITLES and all(
                    isinstance(record.get(k), str) for k in ("status", "title", "started")
                ):
                    jobs.append(Job(path.parent, record))
            except (OSError, KeyError, ValueError, TypeError):
                continue
    return sorted(jobs, key=lambda job: job.record["started"], reverse=True)


def prepare(workspace, workflow, fields):
    """Validate the form and snapshot all editable recipe/model parameters."""
    workspace = Path(workspace).expanduser().resolve()
    args = [workflow]
    recipe = models = None
    if workflow == "render":
        recipe = Recipe(fields["recipe"])
        recipe.validate()
        title = recipe["id"]
        optional(args, "--pdb", fields.get("input"))
        optional(args, "--source", fields.get("source"))
        optional(args, "--device", fields.get("device"))
        if fields.get("preview"):
            args.append("--preview")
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
            from molviz.agent.reference import analyze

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
    folder = Path(mkdtemp(prefix=f"{now:%Y%m%d-%H%M%S}-{workflow}-", dir=workspace))
    job = Job(
        folder,
        dict(workflow=workflow, title=title, started=now.isoformat(timespec="microseconds")),
    )
    try:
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
        job.save("Prepared", arguments=args)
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
        command = [sys.executable, str(ROOT / "cli.py"), *job.record["arguments"]]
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
        job.save("Running", pid=self.process.pid)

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
