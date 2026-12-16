"""Two Design workflows, studied in temporary Blender scenes with original geometry."""

import json
import math
import random
import struct
import sys
import tempfile
from bisect import bisect_left
from itertools import accumulate
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from controls import compile_scene, pixels, run_background
from molviz.rendering.materials import material
from molviz.rendering.representations import mesh_object


def flower_mesh():
    # Each petal is a separate cupped, pointed surface in one shared instance mesh.
    verts, faces = [], []
    for i in range(5):
        angle = i * math.tau / 5
        c, s = math.cos(angle), math.sin(angle)
        for u, v, z in [
            (0, 0, 0),
            (0.75, -0.42, 0.13),
            (0.88, 0, 0.04),
            (1.34, 0, 0.39),
            (0.75, 0.42, 0.13),
        ]:
            verts.append((c * u - s * v, s * u + c * v, z))
        k = i * 5
        faces.extend(
            [
                (k, k + 1, k + 2),
                (k + 1, k + 3, k + 2),
                (k + 2, k + 3, k + 4),
                (k, k + 2, k + 4),
            ]
        )
    master = mesh_object(
        "Original five-petal motif",
        verts,
        faces,
        "study",
        [material("Coral", "#EF956E")],
    )
    data = master.data
    bpy.data.objects.remove(master, do_unlink=True)
    return data


def blooming(tmp):
    compile_scene("hero_v1")
    scene = bpy.context.scene
    surfaces = [o.data for o in scene.objects if o.get("role") == "cartoon"]
    triangles = []
    for mesh in surfaces:
        mesh.calc_loop_triangles()
        triangles.extend(
            (
                tri.area,
                tri.normal.copy(),
                [mesh.vertices[i].co.copy() for i in tri.vertices],
            )
            for tri in mesh.loop_triangles
            if tri.area > 0
        )
    cdf = list(accumulate(row[0] for row in triangles))
    petals = flower_mesh()
    rng = random.Random(41)
    for i in range(220):
        _, normal, (a, b, c) = triangles[bisect_left(cdf, rng.random() * cdf[-1])]
        u, v = rng.random(), rng.random()
        if u + v > 1:
            u, v = 1 - u, 1 - v
        item = bpy.data.objects.new(f"Bloom {i + 1}", petals)
        scene.collection.objects.link(item)
        item.location = a + u * (b - a) + v * (c - a)
        item.rotation_euler = normal.to_track_quat("Z", "Y").to_euler()
        size = rng.uniform(0.52, 1.0)
        for frame, scale in [(1, 0.01), (36, size)]:
            item.scale = (scale,) * 3
            item.keyframe_insert(data_path="scale", frame=frame)
    scene.camera.data.dof.use_dof = True
    scene.camera.data.dof.aperture_fstop = 1.4
    renders = []
    for frame in (1, 36):
        scene.frame_set(frame)
        path = tmp / f"bloom-{frame}.png"
        scene.render.filepath = str(path)
        bpy.ops.render.render(write_still=True)
        renders.append(pixels(path))
    changed = np.max(np.abs(renders[1][:, :, :3] - renders[0][:, :, :3]), axis=2) > 0.08
    return {
        "instances": 220,
        "shared_meshes": 1,
        "growth_changed_pixels": int(changed.sum()),
    }


def presentation(tmp):
    structure, _ = compile_scene("pocket_cpk_v1")
    bpy.ops.object.select_all(action="DESELECT")
    selected = [
        o
        for o in bpy.context.scene.objects
        if o.get("target") == "HEM" or o.get("bond")
    ]
    for obj in selected:
        obj.select_set(True)
    expected = np.array([v.co[:] for obj in selected for v in obj.data.vertices])
    file = tmp / "molecule.glb"
    bpy.ops.export_scene.gltf(
        filepath=str(file),
        export_format="GLB",
        use_selection=True,
        export_cameras=False,
        export_lights=False,
    )
    blob = file.read_bytes()
    length, kind = struct.unpack_from("<I4s", blob, 12)
    assert blob[:4] == b"glTF" and kind == b"JSON"
    metadata = json.loads(blob[20 : 20 + length])
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(file))
    objects = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    coords = np.array(
        [(o.matrix_world @ v.co)[:] for o in objects for v in o.data.vertices]
    )
    error = max(
        np.abs(np.min(coords, axis=0) - expected.min(axis=0)).max(),
        np.abs(np.max(coords, axis=0) - expected.max(axis=0)).max(),
    )
    assert len(objects) == len(selected) and error < 0.001
    return {
        "source_atoms": sum(a.resname == "HEM" for a in structure.atoms),
        "meshes": len(objects),
        "materials": len(metadata["materials"]),
        "bounds_error_angstrom": float(error),
    }


def main():
    with tempfile.TemporaryDirectory() as work:
        tmp = Path(work)
        result = {"blooming": blooming(tmp), "presentation": presentation(tmp)}
    assert result["blooming"]["growth_changed_pixels"] > 100
    print(json.dumps(result), flush=True)


if __name__ == "__main__":
    run_background(main)
