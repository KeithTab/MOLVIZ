"""Blender-side mesh construction for the AI Studio script namespace."""

from functools import lru_cache
import math

import bmesh
import bpy
import numpy as np

from parts import anchor_width, single_chain, surface_profile, tag


def _vector(point):
    return getattr(point, "xyz", point)


def _radii(radius, count):
    r = np.broadcast_to(np.asarray(radius, dtype=np.float32), (count,))
    if not np.isfinite(r).all() or (r <= 0).any():
        raise ValueError("Use positive finite radii, one per primitive or one shared value.")
    return r[:, None, None]


@lru_cache(maxsize=16)
def _unit(kind, detail):
    """Cache immutable topology for one sphere or one capped, Z-aligned cylinder."""
    bm = bmesh.new()
    try:
        if kind == "sphere":
            bmesh.ops.create_icosphere(bm, subdivisions=detail, radius=1.)
        else:
            bmesh.ops.create_cone(bm, segments=detail, radius1=1., radius2=1.,
                                  depth=1., cap_ends=True, cap_tris=False)
        bm.verts.index_update()
        bm.normal_update()
        points = np.array([v.co[:] for v in bm.verts], dtype=np.float32)
        faces = [[v.index for v in f.verts] for f in bm.faces]
        loops = np.array([i for face in faces for i in face], dtype=np.int32)
        starts = np.cumsum([0] + [len(f) for f in faces[:-1]], dtype=np.int32)
        smooth = np.array([kind == "sphere" or len(f) == 4 and abs(bf.normal.z) < .5
                           for f, bf in zip(faces, bm.faces)], dtype=bool)
        return points, loops, starts, smooth
    finally:
        bm.free()


def _link(name, mesh, material=None):
    if material is not None:
        mesh.materials.append(material)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def _check_size(count, vertices):
    if count * vertices > 8_000_000:
        raise ValueError("Reduce the atom count or primitive detail to stay below eight million vertices.")


def mesh_for_modifier(obj):
    """Keep the editable metaball as the transform parent of a visible mesh copy."""
    if obj.type != "META":
        return obj
    for child in obj.children:
        if child.type == "MESH" and child.get("molviz_metaball_surface"):
            return child
    bpy.context.view_layer.update()
    source = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = bpy.data.meshes.new_from_object(source)
    if not mesh or not mesh.polygons:
        raise ValueError("The metaball has no visible surface. Use add_surface for atomic input.")
    surface = _link(obj.name + " surface", mesh)
    surface["molviz_metaball_surface"] = True
    surface.parent = obj
    obj.hide_render = obj.hide_viewport = True
    return surface


def _batch(name, vertices, template, material):
    """Write contiguous vertex and face buffers once, without per-atom scene updates."""
    count = len(vertices)
    unit, loops, starts, smooth = template
    if not np.isfinite(vertices).all():
        raise ValueError("Check the coordinates passed to the mesh helper.")
    mesh = bpy.data.meshes.new(name)
    mesh.vertices.add(count * len(unit))
    mesh.vertices.foreach_set("co", np.ascontiguousarray(vertices, dtype=np.float32).ravel())
    offsets = np.arange(count, dtype=np.int32)[:, None]
    mesh.loops.add(count * len(loops))
    mesh.loops.foreach_set("vertex_index", (loops + offsets * len(unit)).ravel())
    mesh.polygons.add(count * len(starts))
    mesh.polygons.foreach_set("loop_start", (starts + offsets * len(loops)).ravel())
    mesh.polygons.foreach_set("use_smooth", np.tile(smooth, count))
    mesh.update(calc_edges=True)
    return _link(name, mesh, material)


def add_spheres(name, centers, radius, material, subdivisions=2):
    """One smooth mesh per material. Centers may be atom records or position vectors."""
    if type(subdivisions) is not int or not 1 <= subdivisions <= 4:
        raise ValueError("Use sphere subdivisions from 1 to 4.")
    centers = list(centers)
    coords = np.array([tuple(_vector(c)) for c in centers], dtype=np.float32)
    if not len(coords):
        return None
    template = _unit("sphere", subdivisions)
    _check_size(len(coords), len(template[0]))
    vertices = coords[:, None, :] + template[0] * _radii(radius, len(coords))
    return tag(_batch(name, vertices, template, material), "atoms", single_chain(centers))


def add_bonds(name, pairs, radius, material, segments=12):
    """One mesh of capped cylinders joining explicit endpoint pairs."""
    if type(segments) is not int or not 3 <= segments <= 64:
        raise ValueError("Use 3 to 64 segments per bond.")
    endpoints = np.array([(tuple(_vector(a)), tuple(_vector(b))) for a, b in pairs], dtype=np.float32)
    if not len(endpoints):
        return None
    delta = endpoints[:, 1] - endpoints[:, 0]
    lengths = np.linalg.norm(delta, axis=1)
    mask = lengths > 1e-6
    if not mask.any():
        return None
    z = delta[mask] / lengths[mask, None]
    helper = np.zeros_like(z)
    helper[:, 2] = 1
    helper[np.abs(z[:, 2]) > .9] = (0, 1, 0)
    x = np.cross(helper, z)
    x /= np.linalg.norm(x, axis=1, keepdims=True)
    y = np.cross(z, x)
    template = _unit("bond", segments)
    _check_size(len(x), len(template[0]))
    axes = np.stack((x, y, delta[mask]), axis=1)
    axes[:, :2] *= _radii(radius, len(endpoints))[mask]
    vertices = template[0] @ axes + endpoints[mask].mean(axis=1)[:, None, :]
    return tag(_batch(name, vertices, template, material), "bonds")


def add_surface(name, centers, material, spacing=.75, sigma=1.05, level=.5, relief=0.):
    """A smooth, approximate Gaussian envelope of selected atomic positions."""
    from geometry.backend import EnvelopeBudgetError, backend_name, envelope

    centers = list(centers)
    points = [tuple(_vector(c)) for c in centers]
    if not points:
        return None
    adapted = anchor_width(centers) if sigma is None else None
    if sigma is None:
        sigma = adapted or 1.08
    if not (.25 <= spacing <= 8 and .1 <= sigma <= 8 and 0 < level <= 20):
        raise ValueError("Use spacing 0.25–8, sigma 0.1–8 and a positive surface level up to 20.")
    while True:
        width, threshold = surface_profile(sigma, level, spacing, relief, sparse=adapted is not None)
        try:
            vertices, faces = envelope(points, spacing, width, threshold)
            break
        except EnvelopeBudgetError:
            if spacing >= 8:
                raise
            spacing = min(8., math.ceil(spacing * 130) / 100)
    if not faces:
        raise ValueError("No surface for this selection. Lower the level or choose a finer spacing.")
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.polygons.foreach_set("use_smooth", np.ones(len(faces), dtype=bool))
    obj = _link(name, mesh, material)
    tag(obj, "surface", single_chain(centers))
    if adapted:
        obj["molviz_anchor_width"] = adapted
    if width < sigma:
        obj["molviz_relief"] = float(relief)
    obj["molviz_envelope"] = [float(spacing), float(width), float(threshold)]
    print(f"[MOLVIZ] Gaussian envelope ({backend_name()}), {spacing:g} Å grid, {len(faces)} faces", flush=True)
    return obj


def add_uv_sphere(*, radius=1., location=(0, 0, 0), segments=32, ring_count=16):
    """Direct data equivalent for a simple standalone UV sphere with its own editable mesh."""
    if not (3 <= segments <= 128 and 3 <= ring_count <= 128 and math.isfinite(radius) and radius > 0):
        raise ValueError("Use a positive UV sphere radius and 3 to 128 segments and rings.")
    bm = bmesh.new()
    try:
        # The operator normally creates this layer before assigning UV coordinates.
        bm.loops.layers.uv.new("UVMap")
        bmesh.ops.create_uvsphere(bm, u_segments=segments, v_segments=ring_count, radius=radius,
                                 calc_uvs=True)
        mesh = bpy.data.meshes.new("Sphere")
        bm.to_mesh(mesh)
    finally:
        bm.free()
    obj = _link("Sphere", mesh)
    obj.location = location
    return obj
