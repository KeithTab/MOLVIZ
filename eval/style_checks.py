"""Measure composition, alpha coverage and section geometry after reopening a render."""

import bpy
import numpy as np
from mathutils import Vector
from pathlib import Path
from tempfile import TemporaryDirectory

STYLE_CHECKS = {
    "design_cover_v1", "chemistry_plate_v1", "biochemistry_section_v1",
    "design_site_macro_v1", "chemistry_shadow_v1", "biochemistry_inner_fold_v1",
    "bj_neighborhood_v1", "bj_ensemble_v1", "bj_bilayer_v1", "bj_dna_v1",
}


def project_control(scene, rgba, checks):
    """Remove only the study's additional geometry and render the same shot again."""
    parts = [obj for obj in scene.objects if obj.get("project_part")]
    original = scene.render.filepath
    try:
        for obj in parts:
            obj.hide_render = True
        with TemporaryDirectory() as directory:
            scene.render.filepath = str(Path(directory) / "control.png")
            bpy.ops.render.render(write_still=True)
            image = bpy.data.images.load(scene.render.filepath)
            try:
                image.colorspace_settings.name = "Non-Color"
                flat = np.empty(rgba.size, dtype=np.float32)
                image.pixels.foreach_get(flat)
                difference = np.abs(flat.reshape(rgba.shape)[:, :, :3] - rgba[:, :, :3]).max(axis=2)
            finally:
                bpy.data.images.remove(image)
    finally:
        scene.render.filepath = original
        for obj in parts:
            obj.hide_render = False
    changed = int((difference > .08).sum())
    return dict(project=checks["project"], changed_pixels=changed), bool(parts and changed > rgba.shape[0]*rgba.shape[1]*.001)


def measure(recipe, checks, rgba, structure):
    scene = bpy.context.scene
    camera = scene.camera
    key = recipe["id"]
    if "project" in recipe["represent"]:
        return project_control(scene, rgba, checks)
    if key == "design_site_macro_v1":
        center = Vector(structure.composition_center(recipe["represent"]))
        ray = camera.matrix_world.to_quaternion() @ Vector((0, 0, -1))
        depth = (center - camera.location).dot(ray)
        axis_error = ((center - camera.location) - depth * ray).length
        h, w = rgba.shape[:2]
        y, x = np.ogrid[:h, :w]
        r2 = (x / w - .5)**2 + (y / h - .5)**2
        # Cyan near the site grades to a warmer outer shell on the light macro backdrop.
        cyan = rgba[:, :, 1] - rgba[:, :, 0]
        separation = float(cyan[r2 < .22**2].mean() - cyan[r2 > .45**2].mean())
        width = 36 * depth / camera.data.lens
        metrics = {"site_axis_error_angstrom": axis_error, "site_width_angstrom": width,
                   "center_to_edge_cyan_difference": separation}
        return metrics, bool(axis_error < .002 and abs(width - recipe["camera"]["site_width"]) < .002
                             and checks["cropped_by_view"] and separation > .04)
    if key == "chemistry_shadow_v1":
        alpha = rgba[:, :, 3]
        penumbra = float(((alpha > .04) & (alpha < .95)).mean())
        clear = float((alpha < .01).mean())
        return {"partial_alpha_fraction": penumbra, "clear_fraction": clear}, bool(
            scene.render.film_transparent and .02 < penumbra < .85 and clear > .05)
    if key == "biochemistry_inner_fold_v1":
        graph = bpy.context.evaluated_depsgraph_get()
        roles = []
        for atom in structure.residues.values():
            hit, _, _, _, obj, _ = scene.ray_cast(graph, camera.location,
                                                   (Vector(atom.xyz) - camera.location).normalized())
            if hit:
                roles.append(obj.get("role"))
        ribbon, shell = roles.count("cartoon"), roles.count("surface")
        return {"first_hit_cartoon": ribbon, "first_hit_surface": shell}, ribbon > 0 and shell > 0
    if key == "chemistry_plate_v1":
        alpha = rgba[:, :, 3]
        opaque = alpha > 0.99
        clear = alpha < 0.01
        edge = opaque & (rgba[:, :, :3].mean(axis=2) < 0.25)
        metrics = {"clear_fraction": float(clear.mean()), "opaque_fraction": float(opaque.mean()),
                   "dark_pixels": int(edge.sum())}
        passed = (scene.render.film_transparent and scene.render.use_freestyle and
                  scene.render.image_settings.color_mode == "RGBA" and
                  0.15 < clear.mean() < 0.98 and opaque.mean() > 0.02 and edge.sum() > 20)
        return metrics, bool(passed)

    rep = recipe["represent"]
    ligand = [Vector(a.xyz) for a in structure.ligand_atoms(rep["ligand"], rep.get("ligand_atom"))]
    if key == "design_cover_v1":
        direction = camera.matrix_world.to_quaternion() @ Vector((0, 0, -1))
        focus = (sum(ligand, Vector()) / len(ligand) if ligand
                 else Vector(structure.composition_center(recipe["represent"])))
        depth = direction.dot(focus - camera.location)
        clearance = 1 - checks["framing_xy"][1][1]
        focus_error = abs(depth - camera.data.dof.focus_distance)
        metrics = {"top_clear_fraction": clearance, "focus_error_angstrom": focus_error}
        passed = (rgba.shape[0] > rgba.shape[1] and clearance >= recipe["camera"]["headroom"]
                  and camera.data.dof.use_dof and focus_error < 0.2)
    elif key == "biochemistry_section_v1":
        caps = sum(1 for obj in scene.objects if obj.get("role") == "surface"
                   for face in obj.data.polygons if
                   obj.data.materials[face.material_index].name == "Section face")
        depsgraph = bpy.context.evaluated_depsgraph_get()
        visible = 0
        for atom in ligand:
            hit, _, _, _, obj, _ = scene.ray_cast(depsgraph, camera.location,
                                                  (atom - camera.location).normalized())
            if hit and obj.get("target") == recipe["represent"]["ligand"]:
                visible += 1
        metrics = {"cap_faces": caps, "ligand_first_hit_rays": visible, "ligand_rays": len(ligand)}
        passed = caps > 0 and (visible > len(ligand) // 2 if ligand else checks["ligand_atoms"] == 0)
    else:
        raise ValueError(f"No composition checks for {key}")
    return metrics, bool(passed)
