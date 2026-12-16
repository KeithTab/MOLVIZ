"""Run inside a Blender process with the exported scene open."""

from hashlib import sha256
import json
import sys
from pathlib import Path

import bpy

if not __package__:  # Blender runs this file directly.
    sys.path.append(str(Path(__file__).resolve().parents[2]))

from molviz.local_studio.compiler import Recipe
from molviz.structures import load_recipe_structure
from molviz.evaluation.validators import validate_scene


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
    if "design" in r:
        out = Path(bpy.data.filepath).parent
        authored = Recipe.load(out / "recipe.json")
        assert authored["design"] == r["design"]
        src = (out / "design.py").read_bytes()
        embedded = bpy.data.texts["design.py"]
        assert not embedded.use_module and embedded.as_string().encode("utf8") == src
        provenance = json.loads((out / "provenance.json").read_bytes())
        program = provenance["program"]
        assert program == dict(filename="design.py", sha256=sha256(src).hexdigest(), auto_run=False)
        assert provenance["authored_recipe"]["sha256"] == sha256((out / "recipe.json").read_bytes()).hexdigest()
        for name, light in manifest["lights"].items():
            obj = scene.objects[name]
            assert obj.data.energy == light["energy"] and list(obj.location) == light["position"]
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
    from molviz.rendering.renderer import run_background

    run_background(main)
