"""Run inside a Blender process with the exported scene open."""

import json
import sys
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from data import load_recipe_structure
from eval.validators import validate_scene


def check(path, corrupt=False):
    scene = bpy.context.scene
    manifest = json.loads(Path(bpy.data.filepath).with_name("scene.json").read_text())
    r = manifest["recipe"]
    structure = load_recipe_structure(path, r)
    assert validate_scene(structure, r) == manifest["checks"]
    assert not bpy.utils.blend_paths(absolute=True), "Unexpected external dependency"
    image = bpy.data.images.load(
        str(Path(bpy.data.filepath).with_name(manifest["image"]))
    )
    assert list(image.size) == r["render"]["resolution"]
    if not corrupt:
        return
    protein = next(o for o in scene.objects if o.get("role") == "cartoon")
    for target, key, invalid in [
        (scene, "angstrom_per_unit", 10),
        (protein, "role", "decoration"),
        (protein, "ca_ids", "[]"),
    ]:
        original = target[key]
        target[key] = invalid
        try:
            validate_scene(structure, r)
        except ValueError as error:
            print(f"[MOLVIZ] Rejected {key}: {error}", flush=True)
        else:
            raise ValueError(f"Validator failed to detect altered {key}")
        finally:
            target[key] = original


def main():
    corrupt = "--verify" not in sys.argv
    check(Path(sys.argv[-1]), corrupt)
    print(
        "[MOLVIZ] Reopen, dimensions and assets passed"
        + ("; three corruptions rejected" if corrupt else ""),
        flush=True,
    )


if __name__ == "__main__":
    from render import run_background

    run_background(main)
