"""Snapshot inputs and persist version history for both CLI and desktop jobs."""

from pathlib import Path
import shutil
import time

from ..recovery.rejected import rejected_text
from ..validation.policy import STEP, validate
from .archive import checked, previous, stamp
from .inputs import selection, sha256, snapshot, write
from .requests import load_references, validate_request


class Project:
    def __init__(self, out, request):
        self.folder = Path(out).resolve()
        self.folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        if any(self.folder.iterdir()):
            raise ValueError("Choose a new empty project folder. Existing versions are preserved.")
        self.request = request
        self.settings = validate_request(request)
        self.data = self.folder / ".coordinates.json"
        self.start = time.monotonic()
        self.base = None
        self.state = dict(schema=1, engine="blender-python", action=request.get("action", "create"),
                          started=stamp(), brief=request.get("brief", "").strip(), calls=0,
                          settings=self.settings, events=[], versions=[], history=[])
        self.event("input", "Reading the selected structure")

    def event(self, stage, message, **extra):
        self.state["stage"] = stage
        entry = dict(stage=stage, message=message, time=stamp(), **extra)
        self.state["events"].append(entry)
        print("[MOLVIZ] " + message, flush=True)
        self.save()

    def save(self):
        self.state["elapsed"] = round(time.monotonic() - self.start, 1)
        write(self.folder / "session.json", self.state)

    def remaining(self):
        seconds = self.settings["minutes"] * 60 - (time.monotonic() - self.start)
        if seconds <= 0:
            raise TimeoutError("The task time limit was reached. Completed versions are available in Library.")
        return seconds

    def load(self):
        request, state = self.request, self.state
        if state["action"] == "recover":
            parent = request["origin"]
            folder = Path(parent["output"]).resolve()
            old, self.rejected, digest = rejected_text(folder, parent["file"])
            if digest != parent["sha256"]:
                raise ValueError("The selected script changed. Review it again before retrying.")
            source = checked(folder, ".coordinates.json", old["input"]["data_sha256"])
            shutil.copyfile(source, self.data)
            state.update(input=old["input"], brief=old["brief"], references=[])
            state["parent"] = dict(job=parent.get("job"), file=parent["file"], sha256=digest)
            if self.settings["camera"] is None:
                self.settings["camera"] = old["settings"]["camera"]
            for i, ref in enumerate(old.get("references", [])[:3], 1):
                name = f"reference-{i}.png"
                if ref.get("file") == name and (folder / name).is_file():
                    shutil.copyfile(checked(folder, name, ref["thumbnail_sha256"]), self.folder / name)
                    state["references"].append(ref)
            self.event("ready", "Using the original coordinates. Retrying locally without a model request.")
            return
        if state["action"] != "create":
            parent = request["origin"]
            old, chosen, self.base = previous(parent["output"], parent["version"])
            state["parent"] = dict(job=parent.get("job"), version=chosen["id"], title=old["brief"][:120])
            if state["action"] != "reuse":
                state["history"] = (old["history"] + [
                    dict(brief=old["brief"], version=chosen["id"], summary=chosen["title"])])[-6:]
                source = checked(self.base.parent, ".coordinates.json", old["input"]["data_sha256"])
                shutil.copyfile(source, self.data)
                state["input"] = old["input"]
                if state["action"] == "export" and self.settings["camera"] is None:
                    self.settings["camera"] = old["settings"]["camera"]
        if state["action"] in ("create", "reuse"):
            path = Path(request["input"]).expanduser().resolve(strict=True)
            if request.get("version"):
                stat = path.stat()
                if list(map(str, (stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns))) != request["version"]:
                    raise ValueError("The structure changed. Import it again.")
            state["input"] = snapshot(path, selection(request), self.data)
        state["references"], self.thumbs = load_references(request.get("references", []), self.folder)
        self.event("ready", "Structure verified. Coordinates stay local.")

    def record_version(self, folder, description, script, summary):
        if len(script.encode()) > 480000:
            raise ValueError("This project has reached its revision size limit. Start a new design.")
        for piece in script.split(STEP):
            validate(piece)
        (folder / "program.py").write_text(script)
        version = dict(id=folder.name, title=description[:220], details=summary, score=None,
                       program_sha256=sha256(folder / "program.py"),
                       scene_sha256=sha256(folder / "scene.blend"),
                       image_sha256=sha256(folder / "render.png"),
                       details_sha256=sha256(folder / "scene.json"), created=stamp())
        self.state["versions"].append(version)
        self.event("preview", f"Version {folder.name[1:]} ready on {summary['backend']}.",
                   version=folder.name)
        return version
