"""Run independent, offline AI Studio studies sequentially in a chosen workspace."""

import argparse
from datetime import datetime
import os
from pathlib import Path
import secrets
import threading

from molviz.ai_studio.generation.quick import FORMS
from molviz.ai_studio.projects.requests import cli_references, reference_flags, validate_request
from molviz.reference.analysis import analyze
from molviz.reference.transfer import assignment
from molviz.structures.sources import SOURCE_FORMATS, file_version

from .jobs import Worker, prepare, process_stamp

LIMIT = 64


def _local(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Choose local files for batch studies.")
    path = Path(value).expanduser().resolve()
    if not path.is_file():
        raise ValueError(f"Choose an existing local file. Missing {path.name}.")
    return path


def requests(fields):
    """Pin input identity now and verify it again when each worker reads the file."""
    paths, refs = fields.get("inputs"), fields.get("references", [])
    if not isinstance(paths, list) or not 1 <= len(paths) <= LIMIT:
        raise ValueError(f"Choose 1 to {LIMIT} structures for this batch.")
    if not isinstance(refs, list) or len(refs) > 3:
        raise ValueError("Choose up to three whole-scene references.")
    shared = []
    for item in refs:
        intent = assignment(item)
        if intent["target_chain"]:
            raise ValueError("Use whole-scene references. Chain names can differ across structures.")
        path = _local(item.get("path"))
        image = analyze(path, accents=True, region=item.get("region"))
        digest = image.profile["sha256"]
        if item.get("sha256") and item["sha256"] != digest:
            raise ValueError("A reference changed. Select it again.")
        shared.append(dict(path=str(path), sha256=digest, region=item.get("region"), **intent))
    common = {k: fields[k] for k in ("form", "device", "resolution", "samples", "minutes", "reveal", "ink") if k in fields}
    seen, items = set(), []
    for value in paths:
        path = _local(value)
        kind = SOURCE_FORMATS.get(path.suffix.lower())
        if not kind:
            raise ValueError(f"Unsupported file {path.name}. Choose PDB, mmCIF or MRC.")
        if path in seen:
            raise ValueError(f"Repeated input {path.name}. Choose each structure once.")
        seen.add(path)
        request = dict(input=str(path), action="quick", source=kind, version=list(map(str, file_version(path))),
                       preview_only=fields.get("preview_only", True), references=shared, **common)
        if kind == "map":
            request.update(isovalue=fields.get("isovalue", .65), stride=fields.get("stride", 1))
        validate_request(request)
        items.append(request)
    return items


def _finish(job, state, **kwargs):
    job.save(state, finished=datetime.now().astimezone().isoformat(timespec="seconds"), **kwargs)


class StudyBatch(threading.Thread):
    """One Blender process tree at a time. Successful siblings survive an error or cancellation."""

    def __init__(self, workspace, fields, blender, cache):
        super().__init__(name="MOLVIZ batch", daemon=True)
        self.key = "batch-" + secrets.token_hex(8)
        self.blender, self.cache = blender, cache
        self.jobs, self.worker = [], None
        self.index = 0
        self.lock = threading.Lock()
        self.stopping = False
        self.finished = threading.Event()
        items = requests(fields)
        try:
            for i, request in enumerate(items, 1):
                job = prepare(workspace, "ai", dict(request=request))
                self.jobs.append(job)
                job.save("Queued", batch_id=self.key, position=i, total=len(items),
                         title=f"Study {i} · {job.record['structure']}", pid=os.getpid(),
                         process_stamp=process_stamp(os.getpid()))
        except Exception:
            for job in self.jobs:
                _finish(job, "Cancelled")
            raise

    @property
    def active(self):
        return self.jobs[self.index].folder.name if self.is_alive() else None

    def run(self):
        try:
            self._process()
        finally:
            self.finished.set()

    def _process(self):
        for i, job in enumerate(self.jobs):
            self.index = i
            try:
                with self.lock:
                    if self.stopping:
                        _finish(job, "Cancelled")
                        continue
                    self.worker = Worker(job, self.blender, self.cache)
                self.worker.process.wait()
                self.worker.poll()
            except (OSError, ValueError, RuntimeError) as error:
                _finish(job, "Failed", error=str(error)[:500])
            finally:
                with self.lock:
                    self.worker = None

    def cancel(self):
        with self.lock:
            self.stopping = True
            if self.worker:
                self.worker.cancel()
        self.join()


def main(argv):
    parser = argparse.ArgumentParser(prog="molviz batch", description="Render one local design on independent inputs.")
    parser.add_argument("--input", dest="inputs", nargs="+", required=True, help="Local structure files")
    parser.add_argument("--out", type=Path, required=True, help="Library workspace for the new projects")
    reference_flags(parser)
    parser.add_argument("--form", choices=FORMS, default="auto")
    parser.add_argument("--ink", action="store_true", help="Use illustrated edges in each local study")
    parser.add_argument("--reveal-hetero", dest="reveal", action="store_true",
                        help="Show multi-atom hetero groups through transparent surface windows")
    parser.add_argument("--resolution", type=int, nargs=2, metavar=("WIDTH", "HEIGHT"), default=[1920, 1080])
    parser.add_argument("--device", choices=("auto", "cpu", "cuda", "optix"), default="auto")
    parser.add_argument("--samples", type=int, default=16)
    parser.add_argument("--isovalue", type=float, default=.65, help="Contour level for maps")
    parser.add_argument("--stride", type=int, default=1, help="Grid stride for maps")
    parser.add_argument("--export", dest="preview_only", action="store_false", help="Also render finals")
    args = parser.parse_args(argv)
    fields = dict(vars(args), references=cli_references(args))
    batch = StudyBatch(args.out, fields, os.environ.get("MOLVIZ_BLENDER"), args.out)
    print(f"{batch.key} · {len(batch.jobs)} local studies", flush=True)
    batch.start()
    try:
        # An interrupt during Thread.join can mark the thread stopped before queued jobs are saved.
        batch.finished.wait()
        batch.join()
    except KeyboardInterrupt:
        batch.cancel()
        raise SystemExit(130) from None
    for job in batch.jobs:
        print(job.record["title"], job.record["status"], job.folder)
    if any(j.record["status"] != "Completed" for j in batch.jobs):
        raise SystemExit(1)
