"""Direct Blender Python generation, error recovery, visual review and export."""

import re
import shutil
import time

from molviz.reference.analysis import Reference, analyze
from molviz.models import model_description
from .direction import DIRECTOR, REVIEW, review_result
from .quality import compare_versions, detail_point, phase, public_report
from ..projects.inputs import sha256, write
from ..recovery.compatibility import adapt_script, prepare_code
from ..validation.policy import STEP, extract, strip_trailer, validate
from ..projects.archive import read
from ..projects.project import Project
from ..projects.requests import public_profiles
from ..execution.runner import BuildError, build_limits, execute, verify_worker


class BudgetReached(RuntimeError):
    pass


def description(code, fallback):
    for line in code.strip().splitlines()[:3]:
        if line.startswith("#") and line.strip() != "# REBUILD":
            return line.lstrip("# ").strip()[:220] or fallback
    return fallback


def render_settings(options, preview):
    width, height = options["resolution"]
    ratio = min(768 / max(width, height), 1.0) if preview else 1.0
    return dict(resolution=[max(4, round(d * ratio)) for d in (width, height)],
                samples=min(6, options["samples"]) if preview else options["samples"],
                camera=options["camera"], device=options["device"], verify=options["verify"])


def safe_diagnostic(error, code=""):
    """Return short, actionable script diagnostics without local paths or stack dumps."""
    text = (str(error).splitlines() or ["The edit could not be built."])[0][:420]
    if isinstance(error, BuildError) and (match := re.match(r"(\w+(?:Error|Exception)|Exception) on line (\d+)", text)):
        # A script can raise arbitrary text based on local coordinates. Only
        # pass through short identifiers that already occur in its own code.
        known = [word for word in re.findall(r"['\"]([A-Za-z][\w .-]{0,45})['\"]", text)
                 if word in code]
        return match[0] + (". Check " + ", ".join(dict.fromkeys(known)) if known else "")
    text = re.sub(r"[/\\]\S+", "[path]", text)
    text = re.sub(r"(?:[-+]?\d+\.\d+[,\s]*){3,}", "[numbers]", text)
    return text


class Session:
    def __init__(self, project, executable, planner, critic):
        self.p = project
        self.executable = executable
        self.planner = planner
        self.critic = critic
        self.state = project.state
        self.opts = project.settings

    def charge(self):
        seconds = self.p.remaining()
        if self.state["calls"] >= self.opts["calls"]:
            raise BudgetReached("Model call limit reached.")
        self.state["calls"] += 1
        purpose = self.state["stage"]
        self.state.setdefault("requests", []).append({
            "number": self.state["calls"], "purpose": purpose if purpose in ("script", "review") else "catalog",
        })
        client = self.critic if purpose == "review" else self.planner if purpose == "script" else None
        effort = getattr(client, "reasoning_effort", None)
        if effort:
            self.state["requests"][-1]["reasoning_effort"] = effort
        self.p.save()
        # An active stream can use the remaining project budget. Reading stalls
        # have a separate socket timeout in the provider.
        if getattr(client, "stream", False):
            return seconds
        return min(600 if effort in ("low", "high", "max") else 240, seconds)

    def query(self, client, operation, prompt, context, images):
        before = self.state["calls"]
        start = time.monotonic()

        def receiving():
            self.state["receiving"] = True
            self.p.save()

        options = {"before_send": self.charge}
        if getattr(client, "stream", False):
            options["on_progress"] = receiving
        try:
            return operation(prompt, context, images, **options)
        finally:
            self.state.pop("receiving", None)
            tokens = getattr(client, "last_tokens", None)
            if self.state["calls"] > before:
                if self.state["calls"] == before + 1:
                    self.state["requests"][-1]["seconds"] = round(time.monotonic() - start, 1)
                if type(tokens) is int:
                    self.state["requests"][-1]["tokens"] = tokens
                    self.state["reported_tokens"] = self.state.get("reported_tokens", 0) + tokens
                self.p.save()

    def build(self, folder, code, base):
        folder.mkdir(exist_ok=True)
        program = folder / "edit.py"
        program.write_text(code)
        opts = render_settings(self.opts, True)
        opts.update(output_size=self.opts["resolution"], framing=self.state.get("style", {}).get("framing"))
        cpu, wall = build_limits(self.state["input"]["summary"])
        self.p.event("build", f"Building the scene in Blender with a {cpu} CPU-second limit.", cpu_limit=cpu)
        execute(self.executable, self.p.data, dict(opts, build_cpu=cpu), folder, program=program,
                scene=base / "scene.blend" if base else None, seconds=min(wall, self.p.remaining()))
        self.p.event("render", "Rendering a preview and checking the scene")
        scene = folder / ".constructed.blend"
        try:
            return execute(self.executable, self.p.data, opts, folder,
                           scene=scene, render=True, seconds=self.p.remaining())
        finally:
            scene.unlink(missing_ok=True)

    def context(self, base, feedback):
        summary = self.state["input"]["summary"]
        visible = dict(brief=self.state["brief"], selection=summary,
                       resolution=self.opts["resolution"], locked=bool(self.opts["camera"]),
                       key_light_watts_example=round(32 * summary["radius"] ** 2),
                       reference_measurements=public_profiles(self.state["references"]),
                       start="edit" if base else "new")
        if self.opts["review"]:
            visible["review_phase"] = phase(len(self.state["versions"]) + 1, self.opts["rounds"])
        if base:
            prior = (base / "program.py").read_text()
            last = read(base / "scene.json")
            def labels(names):
                return [name for name in names if name in prior]

            visible.update(parts=last["geometry"].get("parts"), previous_program=prior[-22000:], previous_objects=labels(last["geometry"]["objects"]),
                           previous_materials=labels(last["materials"]), previous_lights=labels(last["lights"]),
                           conversation=self.state["history"][-3:])
            if self.opts["review"]:
                visible["previous_appearance"] = public_profiles(
                    [dict(profile=analyze(base / "render.png", accents=True).profile)])[0]
        if feedback:
            visible["visual_feedback"] = feedback
        return visible

    def prepare(self, raw):
        code = extract(raw)
        if strip_trailer(raw) != raw.strip():
            self.p.event("cleanup", "Removed a trailing model marker before Python validation.")
        code, notes = adapt_script(code)
        code, count = prepare_code(code, self.state["input"]["summary"]["atoms"])
        for note in notes:
            self.p.event("adapt", note)
        if count:
            self.p.event("optimize", "Switched repeated UV spheres to direct mesh construction.",
                         optimized_sites=count)
        return code

    def generate(self, base, feedback):
        index = len(self.state["versions"]) + 1
        target = self.p.folder / f"v{index:02}"
        context = self.context(base, feedback)
        images = self.p.thumbs if self.opts["share"] and index == 1 else []
        failed = {}
        while True:
            self.p.event("script", f"Writing Blender Python for version {index:02}")
            raw = self.query(self.planner, self.planner.script, DIRECTOR, context, images)
            images = []  # Do not resend pixels when correcting a script.
            signature = raw.strip() if isinstance(raw, str) else ""
            if signature in failed:
                raise BuildError(f"{failed[signature]} The same failed script was returned again. Stopping retries.")
            try:
                code = self.prepare(raw)
                source = None if code.startswith("# REBUILD\n") else base
                summary = self.build(target, code, source)
                title = description(code, "Edited scene" if source else "New scene")
                program = ((source / "program.py").read_text() + STEP if source else "") + code
                return self.p.record_version(target, title, program, summary)
            except ValueError as error:
                # Preserve the model's proposed text for the Code panel, never as a runnable file.
                rejected = self.p.folder / f"rejected-{self.state['calls']:02}.txt"
                rejected.write_text(raw[:60000])
                self.state.setdefault("rejected", {})[rejected.name] = sha256(rejected)
                if target.exists():
                    # Never leave a rejected scene or executable in the version directory.
                    for log in target.glob("*.log"):
                        if log.is_file() and not log.is_symlink():
                            log.rename(rejected.with_suffix("." + log.name))
                    shutil.rmtree(target)
                note = safe_diagnostic(error, raw)
                if self.state["calls"] >= self.opts["calls"]:
                    raise BuildError(note) from None
                failed[signature] = note
                self.p.remaining()
                self.p.event("repair", f"Correcting script. {note}", attempt=len(failed))
                context.update(rejected_edit=raw[:24000], error=note,
                               correction="Return one compact corrected script. The failed edit was rolled back.")
                context.pop("error_lines", None)
                match = re.search(r"\bline (\d+)", note, re.I)
                if match:
                    line = int(match[1]) - 1
                    context["error_lines"] = raw.splitlines()[max(0, line - 2):line + 3]

    def review(self, version):
        self.p.event("review", f"Reviewing version {version['id'][1:]} against the brief")
        preview = analyze(self.p.folder / version["id"] / "render.png", accents=True)
        images = (self.p.thumbs if self.opts["share"] else []) + [preview]
        context = dict(brief=self.state["brief"], locked=bool(self.opts["camera"]),
                       design=version["title"], selection=self.state["input"]["summary"],
                       review_phase=version.get("review_phase"), evidence=public_report(version, True),
                       reference_measurements=public_profiles(self.state["references"]),
                       rendered_measurements=public_profiles([dict(profile=preview.profile)])[0],
                       reference_image_count=len(images) - 1, preview_image="last")
        if len(self.state["versions"]) > 1:
            context["changes"] = compare_versions(self.state["versions"][-2], version)
        if (self.opts["detail_review"] and len(self.state["versions"]) == self.opts["rounds"]
                and max(self.opts["resolution"]) > 768 and self.p.remaining() > 30):
            from ..projects.review import inspect_scene
            try:
                # Stay within the same image-review request and time allowance.
                point = detail_point(preview, self.opts["resolution"])
                box, png = inspect_scene(self.p.folder, version["id"], self.executable, point,
                                         detail=True, seconds=min(75, self.p.remaining() - 15))
            except (OSError, RuntimeError, ValueError):
                self.p.event("notice", "No detail crop available. Reviewing the full preview only.")
            else:
                images.insert(-1, Reference({}, png))
                context["detail_crop"] = dict(pixels=box, resolution=self.opts["resolution"])
                version["detail_crop"] = box
            self.p.event("review", "Reviewing the full preview" + (" and a native-size detail" if "detail_crop" in context else ""))
        answer = self.query(self.critic, self.critic.ask, REVIEW, context, images)
        score, feedback, stop = review_result(answer)
        version.update(score=score, feedback=feedback)
        self.p.event("rated", feedback, version=version["id"], score=score)
        return feedback, stop

    def direct(self):
        if self.planner is None:
            raise ValueError("Choose the AI Studio planner in Model services.")
        if self.opts["review"] and self.critic is None:
            raise ValueError("Choose an image critic or turn off visual review.")
        base, feedback = self.p.base, ""
        for _ in range(self.opts["rounds"] if self.opts["review"] else 1):
            try:
                version = self.generate(base, feedback)
                if not self.opts["review"]:
                    break
                if self.state["calls"] >= self.opts["calls"]:
                    self.p.event("notice", "The call limit left no request for visual review.")
                    break
                feedback, stop = self.review(version)
                if stop or self.state["calls"] >= self.opts["calls"]:
                    break
                versions = self.state["versions"]
                digest = version["quality"].get("preview_digest") or version["image_sha256"]
                if (len(versions) > 1 and version["score"] <= versions[-2]["score"]
                        and digest == (versions[-2]["quality"].get("preview_digest") or versions[-2]["image_sha256"])):
                    self.p.event("notice", "Repeated preview without improvement. Keeping the best version.")
                    break
                if len(versions) >= 3 and all(v["score"] < max(p["score"] for p in versions[:-2])
                                              for v in versions[-2:]):
                    self.p.event("notice", "Two lower ratings in a row. Keeping the best version.")
                    break
                base = self.p.folder / version["id"]
            except (ValueError, BudgetReached) as error:
                if not self.state["versions"]:
                    raise
                self.p.event("notice", f"Keeping the best completed version. {error}")
                break
        return max(self.state["versions"], key=lambda item: item["score"] or 0)

    def local(self):
        folder = self.p.folder / "v01"
        if self.state["action"] == "adjust":
            from ..projects.review import adjustment

            edit = self.prepare(adjustment(self.p.request["change"]))
            prior = (self.p.base / "program.py").read_text()
            self.p.event("edit", "Editing the saved scene locally. The original version is preserved.")
            summary = self.build(folder, edit, self.p.base)
            return self.p.record_version(folder, description(edit, "Local edit"), prior + STEP + edit, summary)
        if self.state["action"] in ("quick", "restyle"):
            from .quick import quick_script

            self.p.event("design", "Building a local study from the selected appearance channels.")
            program = self.prepare(quick_script(self.state, self.opts["form"]))
            summary = self.build(folder, program, None)
            return self.p.record_version(folder, description(program, "Local study"), program, summary)
        if self.state["action"] == "recover":
            self.p.event("validate", "Rechecking the selected text with the current script policy.")
            program = self.prepare(self.p.rejected)
            summary = self.build(folder, program, None)
            return self.p.record_version(folder, description(program, "Recovered design"), program, summary)
        folder.mkdir()
        program = (self.p.base / "program.py").read_text()
        if self.state["action"] == "reuse":
            for part in program.split(STEP):
                validate(part)
            summary = self.build(folder, program, None)
            title = "Saved script applied to current coordinates"
        else:
            original = read(self.p.base.parent / "session.json")["settings"]
            preview = render_settings(self.opts, True)
            if preview != render_settings(original, True):
                self.p.event("render", "Rendering the selected scene with the new output settings")
                summary = execute(self.executable, self.p.data, preview, folder, render=True,
                                  scene=self.p.base / "scene.blend", seconds=self.p.remaining())
            else:
                for name in ("scene.blend", "scene.json", "render.png"):
                    shutil.copyfile(self.p.base / name, folder / name)
                summary = read(folder / "scene.json")
            title = "Selected Blender version"
        return self.p.record_version(folder, title, program, summary)

    def run(self, resolve_models=None):
        self.p.load()
        if self.state["action"] in ("create", "refine"):
            verify_worker(self.executable, self.p.remaining(), self.opts["device"])
            if resolve_models:
                self.planner, self.critic = resolve_models(self.charge)
        self.state.update(planner=model_description(self.planner), critic=model_description(self.critic))
        choice = self.direct() if self.state["action"] in ("create", "refine") else self.local()
        if self.opts["preview_only"] and self.state["action"] != "export":
            self.state["selected"] = choice["id"]
            self.p.event("ready_for_review", "Preview saved. Review it before rendering at output resolution.")
            return self.p.folder / choice["id"]
        return self.export(choice)

    def export(self, choice):
        """Render one reviewed version without calling a planner or running its script again."""
        version = choice["id"]
        self.state["selected"] = version
        self.p.event("export", f"Rendering version {version[1:]} at output resolution")
        base = self.p.folder / version
        if sha256(base / "scene.blend") != choice["scene_sha256"]:
            raise ValueError("The selected version changed during the run.")
        folder = self.p.folder / "final"
        info = execute(self.executable, self.p.data, render_settings(self.opts, False), folder,
                       render=True, scene=base / "scene.blend", seconds=self.p.remaining())
        shutil.copyfile(base / "program.py", folder / "program.py")
        self.state["final"] = dict(version=version, details=info,
                                   scene_sha256=sha256(folder / "scene.blend"))
        write(folder / "provenance.json", dict(
            source=self.state["input"], program_sha256=choice["program_sha256"],
            preview_report=choice.get("quality"),
            **({"agent": "external-mcp"} if "external" in self.state else {}),
            models={role: self.state[role] for role in ("planner", "critic")},
            calls=self.state["calls"], requests=self.state.get("requests", []), settings=self.opts,
            image_sha256=sha256(folder / "render.png"), parent=self.state.get("parent"), **self.state["final"]))
        self.p.event("done", f"Exported PNG, editable Blender scene and Python on {info['backend']}.")
        return folder


def run_project(output, request, executable, planner=None, critic=None, *, resolve_models=None):
    project = Project(output, request)
    try:
        return Session(project, executable, planner, critic).run(resolve_models)
    except (ValueError, OSError, RuntimeError, KeyError, TypeError) as exc:
        project.event("failed", (str(exc) or type(exc).__name__)[:540])
        raise
