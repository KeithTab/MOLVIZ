"""Inspect the artist's optional cover project, opened with Blender scripts disabled."""

import json
import sys
import tempfile
from pathlib import Path

import bpy
import numpy as np

scene = bpy.context.scene
camera = scene.camera
render = scene.render
lights = [o for o in scene.objects if o.type == "LIGHT" and not o.hide_render]
record = {
    "saved_in": list(bpy.data.version),
    "resolution": [render.resolution_x, render.resolution_y],
    "scale_percent": render.resolution_percentage,
    "engine_on_open": scene.render.engine,
    "camera_type": camera.data.type,
    "lens_mm": camera.data.lens,
    "sensor_fit": camera.data.sensor_fit,
    "sensor_mm": camera.data.sensor_width,
    "dof": camera.data.dof.use_dof,
    "fstop": camera.data.dof.aperture_fstop,
    "focus_object": camera.data.dof.focus_object.name
    if camera.data.dof.focus_object
    else None,
    "camera_overlays": len(camera.data.background_images),
    "lights": [
        {"type": o.data.type, "energy": o.data.energy, "color": list(o.data.color)}
        for o in lights
    ],
    "object_types": {
        t: sum(o.type == t for o in scene.objects)
        for t in sorted({o.type for o in scene.objects})
    },
    "materials": [m.name for m in bpy.data.materials],
    "geometry_node_operations": sorted(
        {
            node.bl_idname
            for group in bpy.data.node_groups
            if group.bl_idname == "GeometryNodeTree"
            for node in group.nodes
        }
    ),
}
# A proof at the saved aspect ratio measures the actual cover composition.
with tempfile.TemporaryDirectory() as folder:
    scene.render.resolution_percentage = 10
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 12
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = str(Path(folder) / "proof.png")
    bpy.ops.render.render(write_still=True)
    image = bpy.data.images.load(scene.render.filepath)
    image.colorspace_settings.name = "Non-Color"
    w, h = image.size
    rgba = np.empty((h, w, 4), dtype=np.float32)
    image.pixels.foreach_get(rgba.ravel())
    y, x = np.ogrid[:h, :w]
    radius2 = (x / w - 0.5) ** 2 + (y / h - 0.5) ** 2
    luma = rgba[:, :, :3] @ np.array([0.2126, 0.7152, 0.0722])
    record["proof"] = {
        "dimensions": [w, h],
        "samples": 12,
        "center_to_edge_luma": float(
            luma[radius2 < 0.22**2].mean() / luma[radius2 > 0.45**2].mean()
        ),
    }
Path(sys.argv[-1]).write_text(json.dumps(record, indent=2) + "\n", encoding="utf8")
