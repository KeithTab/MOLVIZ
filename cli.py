"""MOLVIZ host and Blender entry point."""

import argparse
import fcntl
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from config import Recipe, adapt_to_structure, resolved


def blender_bin():
    override = os.environ.get("MOLVIZ_BLENDER")
    if override:
        return override
    data_home = Path(os.getenv("XDG_DATA_HOME") or Path.home() / ".local/share")
    for candidate in (
        ROOT / ".tools/blender-5.3.0-linux-x64/blender",
        data_home / "MOLVIZ/blender-5.3/blender",
        Path("/opt/blender-5.3.0-linux-x64/blender"),
    ):
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return str(candidate)
    return shutil.which("blender-5.3") or shutil.which("blender") or "blender"


def source_kind(value, override, default):
    if override:
        return override
    if Path(value).is_file():
        return {".cif": "mmcif", ".mmcif": "mmcif", ".map": "map", ".mrc": "map"}.get(
            Path(value).suffix.lower(), "pdb"
        )
    return default


def source(value, embedded, kind, cache=None):
    path = Path(value)
    if path.is_file():
        return path.resolve()
    if kind == "map":
        cached = ROOT / "assets" / path.name
        if path.name == value and cached.is_file():
            return cached
        if not re.fullmatch(r"EMD-[0-9]{4,8}", value.upper()):
            raise ValueError(
                f"Supply an existing .mrc/.map file or an EMDB accession (received {value})."
            )
    elif not re.fullmatch("[0-9][A-Za-z0-9]{3}", value):
        raise ValueError(
            f"Missing PDB {value}; provide an existing file or a four-character ID"
        )
    suffix = {"map": ".mrc", "mmcif": ".cif", "pdb": ".pdb"}[kind]
    path = ROOT / "assets" / (value.upper() + suffix)
    if not path.exists():
        path = Path(cache or os.getenv("MOLVIZ_CACHE", path.parent)) / path.name
    if not path.exists():
        python = os.environ.get("MOLVIZ_PYTHON") or (
            (shutil.which("python3") or shutil.which("python"))
            if embedded
            else sys.executable
        )
        subprocess.run(
            [python, str(ROOT / "acquire.py"), value, str(path.parent), kind],
            check=True,
        )
    return path


def main(argv=None):
    embedded = importlib.util.find_spec("bpy") is not None and Path(
        sys.argv[0]
    ).stem.lower().startswith("blender")
    if argv is None:
        argv = (
            sys.argv[sys.argv.index("--") + 1 :]
            if embedded and "--" in sys.argv
            else sys.argv[1:]
        )
    if argv and argv[0] in ("agent", "mine", "compose"):
        if embedded:
            raise ValueError("Run planning and mining on the host.")
        tool = {"agent": "agent/loop.py", "mine": "mining/text.py",
                "compose": "agent/draft.py"}[argv[0]]
        subprocess.run([sys.executable, str(ROOT / tool), *argv[1:]], check=True)
        return
    parser = argparse.ArgumentParser(prog="molviz")
    sub = parser.add_subparsers(dest="command", required=True)
    render = sub.add_parser("render")
    render.add_argument("--recipe", required=True)
    render.add_argument("--pdb")
    render.add_argument(
        "--source",
        choices=["pdb", "mmcif", "map"],
        help="Accession format, or infer from a local filename",
    )
    render.add_argument(
        "--device",
        choices=["auto", "cpu", "cuda", "optix"],
        help="Cycles compute backend",
    )
    render.add_argument("--out", type=Path, default=Path("out"))
    render.add_argument("--preview", action="store_true")
    evaluation = sub.add_parser("eval")
    evaluation.add_argument(
        "--suite",
        choices=["briefs_v1", "composition_v2", "first_pass", "agent_briefs"],
        default="briefs_v1",
    )
    evaluation.add_argument("--out", type=Path, default=Path("out/eval_report.json"))
    evaluation.add_argument(
        "--reviews", type=Path, help="Image-keyed first-pass scorecards"
    )
    evaluation.add_argument(
        "--briefs", type=Path, help="Custom first-pass assignments (JSON)"
    )
    evaluation.add_argument(
        "--human-reviews", type=Path, help="Paired human scorecards for calibration"
    )
    for name in ("agent", "mine", "compose"):
        sub.add_parser(name)
    sub.add_parser("studio", help="Open the native desktop workbench")
    args = parser.parse_args(argv)
    if args.command == "studio":
        if embedded:
            raise ValueError("Launch Studio with the host Python environment.")
        from molviz.desktop.native import run as studio

        return studio()
    if args.command == "eval":
        if args.suite == "composition_v2":
            from eval.composition_suite import run_composition_suite

            run_composition_suite(ROOT, blender_bin(), args.out)
            return
        if args.suite == "agent_briefs":
            from eval.agent_suite import run_agent_suite

            run_agent_suite(ROOT, args.out)
            return
        if args.suite == "first_pass":
            from eval.review import run_first_pass

            run_first_pass(
                ROOT,
                blender_bin(),
                args.out,
                args.reviews,
                args.human_reviews,
                args.briefs,
            )
            return
        from eval.suite import run_suite

        run_suite(ROOT, blender_bin(), args.out)
        return
    if args.command != "render":
        parser.error(f"Unknown command {args.command}")
    authored = Recipe.load(args.recipe)
    recipe = resolved(authored)
    value = args.pdb or recipe["data"]["id"]
    kind = source_kind(value, args.source, recipe["data"]["source"])
    path = source(value, embedded, kind)
    if not embedded:
        command = [
            blender_bin(),
            "-b",
            "--factory-startup",
            "--python-exit-code",
            "1",
            "--python",
            str(ROOT / "cli.py"),
            "--",
            *argv,
            "--pdb",
            str(path),
        ]
        env = dict(os.environ, MOLVIZ_PYTHON=sys.executable)
        if recipe["render"]["engine"] == "eevee":
            from desktop.blender_gl import graphics_command

            command, env = graphics_command(command, env)
        subprocess.run(command, check=True, env=env)
        return
    from data import load_recipe_structure
    from render import configure, export
    from represent import build_structure
    from annotate import apply_annotations
    from stage import build_stage
    from eval.validators import validate_scene

    recipe["data"].update(id=path.name if kind == "map" else path.stem, source=kind)
    recipe["render"]["device"] = args.device or recipe["render"].get("device", "auto")
    Recipe(recipe).validate()
    authored["data"].update(id=recipe["data"]["id"], source=kind)
    if args.device:
        authored["render"]["device"] = args.device
    if args.preview:
        width, height = recipe["render"]["resolution"]
        ratio = min(640 / width, 360 / height, 1)
        recipe["render"]["resolution"] = [
            max(1, round(n * ratio)) for n in (width, height)
        ]
    structure = load_recipe_structure(path, recipe)
    recipe, adaptations = adapt_to_structure(recipe, structure)
    for note in adaptations:
        print(f"[MOLVIZ] {note}", flush=True)
    configure(recipe)
    objects = build_structure(structure, recipe)
    apply_annotations(objects, structure, recipe)
    if "design" in recipe:
        from composition.build import build_design

        for note in build_design(objects, structure, recipe):
            adaptations.append(note)
            print(f"[MOLVIZ] {note}", flush=True)
    build_stage(objects, recipe, structure)
    checks = validate_scene(structure, recipe)
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out) as temp:
        stage = Path(temp)
        export(stage, recipe, path, structure, checks, args.preview, adaptations, authored)
        publish(stage, out)
    detail = (
        "density contour" if structure.density else f"{checks['residues']} residues"
    )
    if checks.get("project", {}).get("dna_sugars"):
        detail += f", {checks['project']['dna_sugars']} DNA sugars"
    print(f"[MOLVIZ] Wrote {out} ({detail})", flush=True)


@contextmanager
def publication_lock(out):
    lock = os.open(out, os.O_RDONLY | os.O_DIRECTORY)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield
    finally:
        os.close(lock)


def publish(stage, out):
    with publication_lock(out):
        _publish_locked(stage, out)


def _publish_locked(stage, out):
    files = sorted(stage.iterdir(), key=lambda p: p.name == "scene.json")
    backup = stage / "previous"
    backup.mkdir()
    published = []
    try:
        previous_manifest = out / "scene.json"
        provenance = out / "provenance.json"
        prior = {}
        if previous_manifest.is_file() and provenance.is_file():
            prior = json.loads(provenance.read_bytes())
        # A user may edit a program or a recipe next to its .blend. Retire only
        # unmodified files owned by the previous export, with the same rollback
        # guarantee as the rendered image.
        for key, name in (("program", "design.py"), ("authored_recipe", "recipe.json")):
            target, new = out / name, stage / name
            if not target.is_file():
                continue
            digest = hashlib.sha256(target.read_bytes()).hexdigest()
            if prior.get(key, {}).get("sha256") == digest:
                if not new.exists():
                    os.replace(target, backup / name)
                    published.append(target)
            elif new.exists() and hashlib.sha256(new.read_bytes()).hexdigest() != digest:
                raise ValueError(f"Keeping local edits to {name}. Choose a separate output directory.")
        if previous_manifest.is_file() and not (stage / "render.png").exists():
            old = json.loads(previous_manifest.read_text())
            previous_image = out / "render.png"
            if old.get("image") == "render.png" and previous_image.is_file():
                os.replace(previous_image, backup / previous_image.name)
                published.append(previous_image)
        for file in files:
            target = out / file.name
            if target.exists():
                if not target.is_file():
                    raise ValueError(f"Expected an output file at {target}")
                try:
                    os.link(target, backup / file.name)
                except OSError:
                    shutil.copy2(target, backup / file.name)
            os.replace(file, target)
            published.append(target)
    except BaseException:
        for target in reversed(published):
            old = backup / target.name
            if old.exists():
                os.replace(old, target)
            else:
                target.unlink()
        raise


def run():
    try:
        main()
    except (ValueError, OSError, RuntimeError, subprocess.CalledProcessError) as err:
        message = str(err)
        if isinstance(err, FileNotFoundError) and err.filename == blender_bin():
            message = ("Blender 5.3 was not found. Choose Blender executable in Workspace settings, "
                       "set MOLVIZ_BLENDER or use the standalone AppImage.")
        print(f"[MOLVIZ] {message}", file=sys.stderr, flush=True)
        raise SystemExit(1) from err


if __name__ == "__main__":
    if "bpy" in sys.modules and sys.modules["bpy"].app.background:
        from render import run_background

        run_background(run)
    run()
