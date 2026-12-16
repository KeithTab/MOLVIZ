"""Compile and publish a validated recipe inside Blender."""

from pathlib import Path
import tempfile

from molviz.rendering.artifacts import publish
from .adaptation import adapt_to_structure
from .recipe import Recipe


def compile_scene(args, path, kind, authored, recipe):
    from molviz.structures import load_recipe_structure
    from molviz.rendering.renderer import configure, export
    from molviz.rendering.representations import build_structure
    from molviz.rendering.annotations import apply_annotations
    from molviz.rendering.camera import build_stage
    from molviz.evaluation.validators import validate_scene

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
        from molviz.local_studio.composition.build import build_design

        for note in build_design(objects, structure, recipe):
            adaptations.append(note)
            print(f"[MOLVIZ] {note}", flush=True)
        # The exported recipe and Blender replay program must use the same
        # successful grid as the audited mesh. Do not rewrite the source file.
        authored["design"]["layers"] = recipe["design"]["layers"]
        authored.validate()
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
