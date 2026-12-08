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

import numpy as np

from molviz.agent.catalog import list_models
from molviz.agent.provider import PROVIDERS, ModelService, model_clients
from molviz.cli import ROOT, blender_bin, source, source_kind
from molviz.config import (
    PROJECT_LIBRARIES,
    Recipe,
    adapt_to_structure,
    preset_groups,
    resolved,
)
from molviz.project_geometry import membrane_layout
from .jobs import Worker, history, prepare
from .molecule import Molecule
from .view_camera import Camera

LIBRARIES = {"Basic modeling": preset_groups(), **PROJECT_LIBRARIES}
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


def open_desktop_file(path):
    env = os.environ.copy()
    # Desktop handlers belong to the host and use its GTK and dynamic libraries.
    for key, value in json.loads(env.pop("MOLVIZ_HOST_DESKTOP_ENV", "{}")).items():
        if value is None:
            env.pop(key, None)
        else:
            env[key] = value
    subprocess.Popen(["xdg-open", str(path)], start_new_session=True, env=env)


def structure_title(path):
    if path.suffix.lower() in (".pdb", ".ent"):
        with path.open(errors="replace") as stream:
            for line in stream:
                if line.startswith("ATOM"):
                    break
                if line.startswith("COMPND") and "MOLECULE:" in line:
                    return line.split("MOLECULE:", 1)[1].strip().strip(";").title()
    return path.stem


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
        self.worker = None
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
        recipes = {
            k: Recipe.load(k)
            for groups in LIBRARIES.values()
            for group in groups.values()
            for k in group
        }
        thumbs = {
            p.stem: stored_bytes(p, "image/png")
            for p in (ROOT / "eval/golden").glob("*.png")
            if p.stem in recipes
        }
        return dict(
            libraries=LIBRARIES,
            recipes=recipes,
            thumbnails=thumbs,
            settings=self.public_settings(),
            model_endpoints={name: base for name, (_, base, _) in PROVIDERS.items()},
            blender=blender_bin(),
            note=str(ROOT / "docs/tutorials/IMPORT_METHOD.md"),
        )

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
                self.worker
                and self.worker.poll() is None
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

    def structure(self, value, recipe, kind=None):
        recipe = resolved(Recipe(recipe))
        value = value or recipe["data"]["id"]
        kind = source_kind(value, kind, recipe["data"]["source"])
        if kind == "map":
            return dict(
                map=True,
                name=Path(value).name,
                title="Density map",
                kind=kind,
                path=value,
            )
        path = source(value, False, kind, self.cache)
        spec = dict(recipe["data"], source=kind)
        stamp = path.stat()
        key = (
            path,
            stamp.st_dev,
            stamp.st_ino,
            stamp.st_mtime_ns,
            stamp.st_size,
            spec["model"],
            spec["chain"],
            spec["altloc"],
            kind,
        )
        with self.lock:
            if key != self.molecule_key:
                self.molecule = Molecule(path, spec)
                self.molecule_key = key
            mol = self.molecule
        dna_only = not mol.structure.residues and bool(mol.dna)
        if dna_only and recipe["represent"].get("project") != "dna_rails":
            recipe = resolved(Recipe.load("bj_dna_v1"))
        effective, notes = adapt_to_structure(recipe, mol.structure)
        points = mol.mesh.vertices
        if effective["represent"].get("project") == "schematic_bilayer":
            x, y, z, spacing = membrane_layout(mol.structure)
            points = np.vstack(
                (
                    points,
                    [
                        [x + i * spacing, y + j * spacing, z + k * spacing]
                        for i in (-4.1, 4.1)
                        for j in (-1.75, 1.75)
                        for k in (-2.85, 0.35)
                    ],
                )
            )
        w, h = effective["render"]["resolution"]
        cam = Camera(effective["camera"], points, w / h)
        if "site_width" in effective["camera"] and "view" not in effective["camera"]:
            cam.target = np.array(
                mol.structure.composition_center(effective["represent"])
            )
            cam.distance = effective["camera"]["site_width"] * cam.lens / 36
        cam.apply(effective)
        chains = list(dict.fromkeys(a.chain for a in mol.anchors))
        return dict(
            path=str(path),
            name=path.name,
            title=structure_title(path),
            kind=kind,
            dnaOnly=dna_only,
            model=spec["model"],
            residues=len(mol.structure.residues),
            sugars=len(mol.dna),
            atoms=len(mol.structure.atoms),
            chains=chains,
            notes=notes,
            version=list(map(str, mol.version)),
            camera=effective["camera"],
            resolution=[w, h],
            anchors=mol.points.round(4).tolist(),
            anchorNames=[
                f"{a.resname} {a.seq}{a.insertion} · {a.chain}" for a in mol.anchors
            ],
            mesh=dict(
                vertices=packed(mol.mesh.vertices),
                normals=packed(mol.mesh.normals),
                colors=packed(mol.mesh.colors),
                indices=packed(mol.mesh.indices),
            ),
        )

    def recipe(self, recipe=None, path=None, save=False):
        result = Recipe(recipe) if recipe is not None else Recipe.load(path)
        result.validate()
        if save:
            result.save(Path(path))
        return result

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

    def start(self, workflow, fields, version=None):
        with self.lock:
            if self.worker and self.worker.poll() is None:
                raise ValueError("A job is already running.")
            if version:
                stat = Path(fields["input"]).stat()
                if list(version) != list(
                    map(str, (stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns))
                ):
                    raise ValueError(
                        "The structure changed on disk. Import it again before rendering."
                    )
            keys = None
            if workflow == "agent":
                models = fields.get("models", self.settings["models"])
                fields = {**fields, "models": models}
                if models == self.settings["models"]:
                    keys = self._model_keys
            job = prepare(self.workspace, workflow, fields)
            self.worker = Worker(job, self.settings["blender"], self.cache, model_keys=keys)
            return job.folder.name

    def status(self):
        with self.lock:
            if self.worker and self.worker.poll() is not None:
                self.worker = None
            active = self.worker.job.folder.name if self.worker else None
            return dict(
                active=active,
                jobs=[
                    dict(id=j.folder.name, **j.record) for j in history(self.workspace)
                ],
            )

    def cancel(self):
        with self.lock:
            if self.worker:
                self.worker.cancel()
                self.worker.process.wait()
                self.worker.poll()
                self.worker = None

    def inspect(self, job, artifact=None, action=None):
        match = next((j for j in history(self.workspace) if j.folder.name == job), None)
        if not match:
            raise ValueError("Choose a job from this workspace.")
        files = {
            p.relative_to(match.outputs).as_posix(): p
            for p in match.artifacts()
            if p.resolve().is_relative_to(match.outputs.resolve())
        }
        if action == "folder":
            open_desktop_file(match.folder)
            return {}
        if artifact is not None:
            path = files[artifact]
            if action == "blender" and path.suffix == ".blend":
                subprocess.Popen(
                    [self.settings["blender"] or blender_bin(), str(path)],
                    start_new_session=True,
                )
                return {}
            if action == "open" and path.suffix in (
                ".png",
                ".json",
                ".jsonl",
                ".txt",
                ".md",
                ".log",
            ):
                open_desktop_file(path)
                return {}
            if path.suffix == ".png":
                return dict(image=stored_bytes(path, "image/png"))
            if path.suffix in (".json", ".jsonl", ".txt", ".md", ".log"):
                with path.open(errors="replace") as stream:
                    return dict(text=stream.read(120000))
            return dict(text=f"{path.name} · {path.stat().st_size:,} bytes")
        log = match.folder / "console.log"
        tail = ""
        if log.exists():
            with log.open("rb") as stream:
                stream.seek(max(0, log.stat().st_size - 16000))
                tail = stream.read().decode(errors="replace")
        return dict(files=list(files), log=tail, record=match.record)
