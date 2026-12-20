"""Local services shared by the Tauri webview and the Blender job runner."""

import base64
import configparser
import json
import os
import re
import shutil
import subprocess
import threading
from pathlib import Path
from tempfile import NamedTemporaryFile

from molviz.paths import TAURI_CONFIG
from molviz.models.catalog import list_models
from molviz.models import PROVIDERS, ModelService, model_clients
from molviz.rendering.installation import blender_bin
from molviz.structures.sources import file_version, source, source_kind
from molviz.reference.analysis import analyze
from .blender_gl import graphics_command
from .jobs import Worker, history, prepare
from .projects import ai_fields, device_status, export_file, find_job, star, stars, thumbnail
from .molecule import Molecule

EMPTY_MODELS = {"planner": None, "critic": None}


def legacy_string(value):
    """Decode the string escaping used in the original Studio.conf."""
    if value.startswith('"') and value.endswith('"'):
        value = value[1:-1]
    if value.startswith("@@"):
        value = value[1:]
    escapes = {"n": "\n", "t": "\t", "r": "\r", "\\": "\\", '"': '"'}

    def decode(match):
        code = match[1]
        return chr(int(code[1:], 16)) if code.startswith("x") else escapes[code]

    value = re.sub(r'\\(x[0-9a-fA-F]{1,4}|[ntr\\"])', decode, value)
    return value.encode("utf-16-le", "surrogatepass").decode("utf-16-le")


def defaults(legacy_path):
    settings = dict(
        workspace=str(Path.home() / "Documents" / "MOLVIZ"),
        blender="",
        models=EMPTY_MODELS.copy(),
    )
    old = configparser.ConfigParser(interpolation=None)
    try:
        old.read(legacy_path, encoding="utf-8")
    except (configparser.Error, UnicodeError):
        return settings
    for key in settings:
        if old.has_option("General", key):
            try:
                value = legacy_string(old["General"][key])
                if key == "models":
                    models = json.loads(value)
                    if isinstance(models, dict):
                        settings[key] = {**EMPTY_MODELS, **models}
                else:
                    settings[key] = value
            except ValueError:
                continue
    return settings


def stored_bytes(path, mime):
    return (
        "data:"
        + mime
        + ";base64,"
        + base64.b64encode(path.read_bytes()).decode("ascii")
    )


def packed(array):
    return base64.b64encode(array.tobytes()).decode("ascii")


def guide_mesh(mesh):
    return dict(vertices=packed(mesh.vertices), normals=packed(mesh.normals),
                colors=packed(mesh.colors), indices=packed(mesh.indices))


def open_desktop_file(path):
    env = os.environ.copy()
    # Desktop handlers belong to the host and use its GTK and dynamic libraries.
    for key, value in json.loads(env.pop("MOLVIZ_HOST_DESKTOP_ENV", "{}")).items():
        if value is None:
            env.pop(key, None)
        else:
            env[key] = value
    subprocess.Popen(["xdg-open", str(path)], start_new_session=True, env=env)


def structure_title(path, info):
    if info["map"]:
        return "Density map"
    if info.get("conformer"):
        return "Small molecule"
    # A COMPND name can describe just one strand or part of its sequence.
    if info["sugars"]:
        return "Polymer complex" if info["residues"] else "Nucleic acid"
    if path.suffix.lower() in (".pdb", ".ent"):
        with path.open(errors="replace") as stream:
            for line in stream:
                if line.startswith(("ATOM", "HETATM")):
                    break
                if line.startswith("COMPND") and "MOLECULE:" in line:
                    name, end, _ = line.split("MOLECULE:", 1)[1].partition(";")
                    if end and name.strip():
                        return name.strip().title()
                    break
    return "Structure"


class Workbench:
    def __init__(self, config_dir=None):
        config_dir = Path(
            config_dir or os.getenv("XDG_CONFIG_HOME", Path.home() / ".config")
        )
        self.settings_file = config_dir / "MOLVIZ" / "workbench.json"
        self.settings = (
            json.loads(self.settings_file.read_bytes())
            if self.settings_file.is_file()
            else defaults(self.settings_file.with_name("Studio.conf"))
        )
        self._model_keys = self.settings.pop("model_keys", {})
        self.cache = (
            Path(os.getenv("XDG_CACHE_HOME", Path.home() / ".cache"))
            / "MOLVIZ/Studio/structures"
        )
        self.worker = self.agent = self.exports = None
        self.lock = threading.RLock()
        self.molecule = None
        self.molecule_key = None

    @property
    def workspace(self):
        return Path(self.settings["workspace"]).expanduser().resolve()

    def public_settings(self):
        with self.lock:
            models = {
                role: {**spec, "has_api_key": True} if role in self._model_keys and spec else spec
                for role, spec in self.settings["models"].items()
            }
            return {**self.settings, "models": models}

    def _model_preferences(self, models):
        # Return portable role configurations and the private keys to save atomically.
        if not isinstance(models, dict):
            raise ValueError("Supply model settings by role.")
        roles, keys = {}, {}
        for role, spec in models.items():
            if not isinstance(spec, dict):
                roles[role] = spec
                continue
            spec = dict(spec)
            typed = spec.pop("api_key", "")
            keep = spec.pop("has_api_key", False)
            if not isinstance(typed, str):
                raise ValueError("Enter an API key as text.")
            if key := typed.strip():
                keys[role] = key
                spec.pop("api_key_env", None)
            elif keep and role in self._model_keys:
                old = self.settings["models"][role]
                provider = spec.get("provider", "compatible")
                if provider == old.get("provider", "compatible") and provider in PROVIDERS:
                    base = PROVIDERS[provider][1]
                    if (spec.get("endpoint") or base) == (old.get("endpoint") or base):
                        keys[role] = self._model_keys[role]
            roles[role] = spec
        model_clients(roles, api_keys=keys, resolve=False)
        return roles, keys

    def bootstrap(self):
        return dict(
            settings=self.public_settings(),
            model_endpoints={name: base for name, (_, base, _) in PROVIDERS.items()},
            blender=blender_bin(),
            version=json.loads(TAURI_CONFIG.read_bytes())["version"],
        )

    def hardware(self):
        return device_status(self.settings["blender"] or blender_bin())

    def favorite(self, job, enabled, version="project"):
        with self.lock:
            return star(find_job(self.workspace, job), version, enabled)

    def preferences(self, workspace, blender, models):
        if not workspace.strip() or (
            Path(workspace).expanduser().exists()
            and not Path(workspace).expanduser().is_dir()
        ):
            raise ValueError("Choose a workspace directory.")
        if blender and not shutil.which(blender):
            raise ValueError("Choose an executable Blender file.")
        folder = self.settings_file.parent
        folder.mkdir(parents=True, exist_ok=True)
        settings = dict(
            workspace=str(Path(workspace).expanduser().resolve()),
            blender=blender,
            models=models,
        )
        with self.lock:
            if (
                self._active()
                and self.workspace != Path(settings["workspace"])
            ):
                raise ValueError(
                    "Finish or cancel the active job before switching workspaces."
                )
            settings["models"], keys = self._model_preferences(models)
            with NamedTemporaryFile(mode="w", dir=folder, delete=False) as dest:
                json.dump({**settings, "model_keys": keys}, dest, indent=2)
            os.replace(dest.name, self.settings_file)
            self.settings = settings
            self._model_keys = keys
            return self.public_settings()

    def _molecule(self, path, spec):
        with self.lock:
            version = file_version(path)
            key = (path, version, spec["model"], spec["chain"], spec["altloc"], spec["source"])
            if key != self.molecule_key:
                molecule = Molecule(path, spec)
                if molecule.version != version:
                    raise ValueError("The structure changed during import. Reload the file.")
                self.molecule = molecule
                self.molecule_key = key
            return self.molecule

    def ai_guide(self, value, selection, resolution, kind=None, framing=None, form=None):
        from molviz.ai_studio.projects.inputs import options, selection as atom_selection, load_selected
        from .projects import source_guide

        kind = source_kind(value, kind, selection.get("source", "pdb"))
        spec = atom_selection(dict(selection, source=kind))
        resolution = options(dict(resolution=resolution))["resolution"]
        path = source(value, kind, self.cache)
        if kind == "map":
            version = file_version(path)
            density = load_selected(path, spec).density
            if version != file_version(path):
                raise ValueError("The map changed. Import it again.")
            mesh, info = source_guide(resolution, density=density, framing=framing)
        else:
            mol = self._molecule(path, spec)
            version = mol.version
            mesh, info = source_guide(resolution, molecule=mol, framing=framing, form=form)
        return dict(mesh=guide_mesh(mesh), **info, path=str(path), kind=kind,
                    name=path.name, title=structure_title(path, info),
                    version=list(map(str, version)))

    def reference(self, path, accents=False, region=None):
        analysis = analyze(path, accents=accents, region=region)
        return dict(profile=analysis.profile,
                    image="data:image/png;base64," + base64.b64encode(analysis.thumbnail).decode("ascii"))

    def model_config(self, path):
        models = json.loads(Path(path).read_bytes())
        model_clients(models, resolve=False)
        return {**EMPTY_MODELS, **models}

    def model_catalog(self, role, provider, endpoint=None, api_key=None, use_saved=False):
        if role not in EMPTY_MODELS or provider not in PROVIDERS:
            raise ValueError("Select a model role and provider.")
        base = (endpoint or PROVIDERS[provider][1]).rstrip("/")
        key_env = None
        with self.lock:
            old = self.settings["models"].get(role) or {}
            same = (old.get("provider", "compatible") == provider and
                    (old.get("endpoint") or PROVIDERS[provider][1]).rstrip("/") == base)
            if same and use_saved:
                api_key = api_key or self._model_keys.get(role)
                key_env = old.get("api_key_env")
        service = ModelService(base, provider=provider, api_key=(api_key or "").strip() or None,
                               api_key_env=key_env)
        return list_models(service, role)

    def _active(self):
        if self.worker and self.worker.poll() is not None:
            self.worker = None
        if self.worker:
            return self.worker.job.folder.name
        if self.exports:
            self.exports.poll()
            if self.exports.active:
                return self.exports.active[0]
        if self.agent and self.agent.process.poll() is None:
            return self.agent.project_id
        return None

    def mcp_setup(self, revoke_id=None, launch_id=None, export_id=None, version=None):
        from molviz.external_agent.codex import CodexRun, executable
        from molviz.external_agent.projects import approve, revoke, server_command
        from molviz.external_agent.tasks import Tasks

        with self.lock:
            if sum(p is not None for p in (launch_id, export_id, revoke_id)) > 1:
                raise ValueError("Choose one external project action.")
            if revoke_id is not None:
                if self.agent and self.agent.project_id == revoke_id:
                    self.agent.stop()
                revoke(self.workspace, revoke_id)
            if launch_id is not None or export_id is not None:
                if self._active():
                    raise ValueError("A Studio task is already running.")
                if launch_id is not None:
                    self.agent = CodexRun(self.workspace, launch_id, self.settings["blender"])
                else:
                    approve(self.workspace, export_id, version)
                    self.exports = Tasks(self.workspace, export_id, self.settings["blender"])
                    self.exports.start(export_id, "export", version)
            return dict(command=server_command(self.workspace), codex=bool(executable()))

    def start(self, workflow, fields, version=None):
        if workflow not in ("ai", "external"):
            raise ValueError("Choose an AI Studio project or an external handoff.")
        with self.lock:
            if self._active():
                raise ValueError("A job is already running.")
            if version and list(version) != list(map(str, file_version(Path(fields["input"])))):
                raise ValueError("The structure changed on disk. Import it again before rendering.")
            external = workflow == "external"
            data = ai_fields(self.workspace, fields, version, self.settings["models"], external=external)
            if external:
                from molviz.external_agent.projects import handoff

                return handoff(self.workspace, data["request"])
            job = prepare(self.workspace, data)
            keys = self._model_keys if data["models"] else None
            self.worker = Worker(job, self.settings["blender"], self.cache, model_keys=keys)
            return job.folder.name

    def activity(self):
        """Read the live process state without scanning the project history."""
        with self.lock:
            return self._active()

    def status(self):
        with self.lock:
            active = self._active()
            return dict(
                active=active,
                jobs=[
                    dict(j.record, id=j.folder.name, stars=stars(j)) for j in history(self.workspace)
                ],
            )

    def cancel(self):
        with self.lock:
            if self.agent:
                self.agent.stop()
            if self.exports:
                self.exports.cancel()
            if self.worker:
                self.worker.cancel()
                self.worker.process.wait()
                self.worker.poll()
                self.worker = None

    def inspect(self, job, artifact=None, action=None, destination=None,
                resolution=None, point=None, framing=None, form=None):
        match = find_job(self.workspace, job)
        if action in ("pick", "detail"):
            from molviz.ai_studio.projects.review import inspect_scene
            result = inspect_scene(match.outputs, artifact, self.settings["blender"] or blender_bin(),
                                   point, detail=action == "detail")
            if action == "pick":
                return result
            box, png = result
            return dict(border=box, image="data:image/png;base64," + base64.b64encode(png).decode("ascii"))
        if action == "guide":
            from molviz.ai_studio.projects.inputs import options
            from .projects import project_guide

            if resolution is not None:
                options(dict(resolution=resolution))
            mesh, info = project_guide(match, artifact, resolution, framing, form)
            return dict(mesh=guide_mesh(mesh), **info)
        if action == "thumbnail":
            return dict(image=thumbnail(match))
        if action == "folder":
            open_desktop_file(match.folder)
            return {}
        files = {
            p.relative_to(match.outputs).as_posix(): p
            for p in match.artifacts()
            if p.resolve().is_relative_to(match.outputs.resolve())
        }
        if artifact is not None:
            if artifact not in files:
                raise ValueError("Choose an existing project file.")
            path = files[artifact]
            if action == "export":
                return dict(path=export_file(path, destination))
            if action == "reference" and path.suffix == ".png":
                return dict(path=str(path), **self.reference(path, accents=path.name.startswith("reference-")))
            if action == "blender" and path.suffix == ".blend":
                command, env = graphics_command(
                    [self.settings["blender"] or blender_bin(), "--disable-autoexec", str(path)],
                    os.environ.copy()
                )
                subprocess.Popen(command, env=env, start_new_session=True)
                return {}
            if action is not None:
                raise ValueError("Choose a supported AI Studio file action.")
            if path.suffix == ".png":
                return dict(image=stored_bytes(path, "image/png"))
            if path.suffix in (".json", ".jsonl", ".txt", ".md", ".log", ".py"):
                if re.fullmatch(r"rejected-\d{2}\.txt", artifact):
                    from molviz.ai_studio.recovery.rejected import rejected_text
                    try:
                        _, text, digest = rejected_text(match.outputs, artifact)
                        return dict(text=text, recovery_sha256=digest)
                    except (ValueError, OSError, KeyError, TypeError):
                        pass  # A partial or modified script stays available as read-only text.
                with path.open(errors="replace") as stream:
                    result = dict(text=stream.read(480000 if path.suffix == ".py" else 120000))
                return result
            return dict(text=f"{path.name} · {path.stat().st_size:,} bytes")
        if action is not None:
            raise ValueError("Choose a supported AI Studio project action.")
        info = dict(files=list(files), record=match.record)
        if "session.json" in files:
            info["session"] = json.loads(files["session.json"].read_bytes())
            if info["session"].get("external") and not match.record.get("revoked"):
                from molviz.external_agent.codex import instructions
                info["instructions"] = instructions(job, info["session"]["settings"])
            if self.agent and self.agent.project_id == job:
                info["codex"] = self.agent.status(self.workspace)
        if match.record["status"] == "Failed":
            # Read only the tail of a failed worker's log.
            log = match.folder / "console.log"
            tail = ""
            if log.is_file() and not log.is_symlink():
                with log.open("rb") as stream:
                    stream.seek(max(0, log.stat().st_size - 16000))
                    tail = stream.read().decode(errors="replace")
            messages = [line.removeprefix("[MOLVIZ] ") for line in tail.splitlines()
                        if line.startswith("[MOLVIZ] ") and not line.startswith("[MOLVIZ] Command ")]
            if match.record.get("recovered") and match.record.get("error"):
                info["error"] = match.record["error"]
            elif messages:
                info["error"] = messages[-1][:600]
            else:
                info["error"] = match.record.get("error", "The worker exited early. Open the console log for details.")
        return info
