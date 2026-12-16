"""Run matched Blender controls for the three molecular adaptations and report only measurements."""

import json
import sys
import tempfile
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from molviz.paths import STRUCTURES
from molviz.rendering.annotations import apply_annotations
from molviz.local_studio.compiler import Recipe, adapt_to_structure, resolved
from molviz.structures import load_structure
from molviz.evaluation.compare import pixels
from molviz.evaluation.validators import validate_scene
from molviz.rendering.renderer import configure, run_background
from molviz.rendering.representations import build_structure
from molviz.rendering.camera import build_stage


def compile_scene(key, change=None):
    r = resolved(Recipe.load(key))
    if change:
        change(r)
    r["render"]["resolution"] = [round(x * 0.225) for x in r["render"]["resolution"]]
    s = load_structure(STRUCTURES / (r["data"]["id"] + ".pdb"), r["data"])
    r, _ = adapt_to_structure(r, s)
    configure(r)
    objects = build_structure(s, r)
    apply_annotations(objects, s, r)
    build_stage(objects, r, s)
    checks = validate_scene(s, r)
    return s, checks


def ligand_rays(s):
    scene = bpy.context.scene
    eye = scene.camera.location
    depsgraph = bpy.context.evaluated_depsgraph_get()
    atoms = [a for a in s.atoms if a.hetero and a.resname == "HEM"]
    visible = 0
    for a in atoms:
        hit, _, _, _, obj, _ = scene.ray_cast(depsgraph, eye, (Vector(a.xyz) - eye).normalized())
        if hit and obj.get("target") == "HEM":
            visible += 1
    return visible


def run():
    baseline = compile_scene("design_cover_v1", lambda r: r["camera"].update(headroom=0))[1]
    composed = compile_scene("design_cover_v1")[1]
    clearance = [round(1 - c["framing_xy"][1][1], 4) for c in (baseline, composed)]

    s, _ = compile_scene("biochemistry_section_v1")
    section = ligand_rays(s)
    for obj in bpy.context.scene.objects:
        if obj.get("source_geometry"):
            obj.data = obj["source_geometry"]
    bpy.context.view_layer.update()
    intact = ligand_rays(s)

    compile_scene("chemistry_plate_v1")
    scene = bpy.context.scene
    images = []
    with tempfile.TemporaryDirectory() as work:
        for line in (False, True):
            scene.render.use_freestyle = line
            path = Path(work) / f"plate-{int(line)}.png"
            scene.render.filepath = str(path)
            bpy.ops.render.render(write_still=True)
            images.append(pixels(path))
    plain, outlined = images
    border = (outlined[:, :, 3] > plain[:, :, 3] + 0.2)
    result = {"cover_top_clear_fraction": clearance, "heme_first_hit_rays": [intact, section],
              "outline_added_pixels": int(np.count_nonzero(border)),
              "plate_dimensions": list(plain.shape[:2][::-1])}
    result["passed"] = (clearance[1] - clearance[0] > 0.08 and section > intact
                        and result["outline_added_pixels"] > 100)
    print(json.dumps(result), flush=True)
    if not result["passed"]:
        raise ValueError("Inspect composition, external outline and ligand exposure controls")


if __name__ == "__main__":
    run_background(run)
