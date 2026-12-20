"""Snapshot inputs and persist version history for both CLI and desktop jobs."""

from pathlib import Path
import shutil
import time

from molviz.reference.transfer import resolve
from ..generation.quality import phase, report
from ..recovery.rejected import rejected_text
from ..validation.policy import STEP, validate
from .archive import checked, previous, read_session, stamp
from .inputs import options, revision_views, selection, sha256, snapshot, write
from .requests import load_references, validate_request


class Project:
    def __init__(self, out, request):
        self.folder = Path(out).resolve()
        self.data = self.folder / ".coordinates.json"
        self.start = time.monotonic()
        self.base = None
        self.request = request
        if request is None:
            # Resume only the immutable snapshot from a desktop or CLI handoff.
            self.state = read_session(self.folder)
            if "external" not in self.state:
                raise ValueError("This project was not prepared for an external agent.")
            self.settings = options(self.state["settings"])
            checked(self.folder, self.data.name, self.state["input"]["data_sha256"])
            return
        self.folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        if any(self.folder.iterdir()):
            raise ValueError("Choose a new empty project folder. Existing versions are preserved.")
        self.settings = validate_request(request)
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
            raise TimeoutError("The task time limit was reached. Completed versions are available in Projects.")
        return seconds

    def inherit_appearance(self, folder, prior):
        """Keep the original comparison targets for local revisions without reopening user files."""
        archived = []
        for i, ref in enumerate(prior.get("references", [])[:3], 1):
            name = f"reference-{i}.png"
            try:
                if ref.get("file") != name:
                    raise ValueError
                image = checked(folder, name, ref["thumbnail_sha256"])
            except (ValueError, KeyError, OSError):
                self.event("notice", "An archived reference is unavailable. Skipping that comparison.")
                continue
            dest = f"reference-{len(archived) + 1}.png"
            shutil.copyfile(image, self.folder / dest)
            archived.append(dict(ref, file=dest))
        self.state.update(references=archived, style=resolve(archived))
        self.thumbs = []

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
            self.inherit_appearance(folder, old)
            self.event("ready", "Using the original coordinates. Retrying locally without a model request.")
            return
        if state["action"] not in ("create", "quick"):
            parent = request["origin"]
            old, chosen, self.base = previous(parent["output"], parent["version"])
            state["parent"] = dict(job=parent.get("job"), version=chosen["id"], title=old["brief"][:120])
            if state["action"] != "reuse":
                state["history"] = (old["history"] + [
                    dict(brief=old["brief"], version=chosen["id"], summary=chosen["title"])])[-6:]
                source = checked(self.base.parent, ".coordinates.json", old["input"]["data_sha256"])
                shutil.copyfile(source, self.data)
                state["input"] = old["input"]
                if state["action"] == "adjust":
                    self.settings.update(camera=old["settings"]["camera"],
                                         resolution=old["settings"]["resolution"], preview_only=True)
                if state["action"] == "export" and self.settings["camera"] is None:
                    self.settings["camera"] = old["settings"]["camera"]
        if state["action"] in ("adjust", "export"):
            self.settings["form"] = old["settings"].get("form", "auto")
            for key in ("reveal", "ink"):
                self.settings[key] = old["settings"].get(key, False)
            self.inherit_appearance(self.base.parent, old)
            self.event("ready", "Using the selected snapshot and its archived comparisons.")
            return
        state["references"], self.thumbs = load_references(request.get("references", []), self.folder)
        state["style"] = resolve(state["references"])
        if state["action"] in ("create", "reuse", "quick"):
            path = Path(request["input"]).expanduser().resolve(strict=True)
            state["input"] = snapshot(path, selection(request), self.data, expected=request.get("version"),
                                      resolution=self.settings["resolution"], framing=state["style"]["framing"])
        else:
            state["input"]["summary"]["views"] = revision_views(
                state["input"], self.data, self.settings["resolution"], state["style"]["framing"])
        chains = state["input"].get("chains")
        if chains is not None and set(state["style"]["chains"]) - set(chains):
            raise ValueError("A reference targets a missing chain. Choose a chain in the current selection.")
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
        version["quality"] = report(self.state, folder, summary)
        if self.state["settings"]["review"] and self.state["action"] in ("create", "refine"):
            version["review_phase"] = phase(len(self.state["versions"]) + 1, self.settings["rounds"])
        self.state["versions"].append(version)
        self.event("preview", f"Version {folder.name[1:]} ready on {summary['backend']}.",
                   version=folder.name)
        return version
