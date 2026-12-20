"""Geometric evidence for the displayed illustration. No chemical or identity inference."""

import math

import bpy
from mathutils import Vector, kdtree

from views import WATER, support_groups
from framing import frame_overflow
from parts import identity, inventory
from proximity import DISTANCE, ChainSummary, FaceChecks, MeshSample, chain_meshes, vertex_tree


def ray(scene, x, y):
    """Visible-camera ray from a normalized top-left pixel position."""
    camera = scene.camera
    data = camera.data
    if data.type not in ("PERSP", "ORTHO"):
        raise ValueError("Use a perspective or orthographic camera for inspection.")
    frame = data.view_frame(scene=scene)
    left, right = min(p.x for p in frame), max(p.x for p in frame)
    bottom, top = min(p.y for p in frame), max(p.y for p in frame)
    p = Vector((left + x * (right - left), top - y * (top - bottom), frame[0].z))
    world = camera.matrix_world.normalized()
    if data.type == "ORTHO":
        start = world @ Vector((p.x, p.y, -data.clip_start))
        return start, -(world.to_3x3().col[2]).normalized()
    direction = world.to_3x3() @ p.normalized()
    return world.translation + direction * (data.clip_start / abs(p.normalized().z)), direction


def first_hit(scene, deps, origin, direction, limit=None):
    """Ignore viewport-only guides. A hit records geometry, not transparency or postprocessing."""
    remaining = scene.camera.data.clip_end if limit is None else limit
    for _ in range(24):
        if remaining <= .0001:
            return None
        hit, position, _, face, obj, _ = scene.ray_cast(deps, origin, direction, distance=remaining)
        if not hit:
            return None
        if not obj.hide_render and obj.visible_camera:
            return obj, face, position
        remaining -= (position - origin).length + .0005
        origin = position + direction * .0005
    return None


def _visibility(scene, deps, atoms):
    from bpy_extras.object_utils import world_to_camera_view

    sites = [a.xyz for a in atoms if a.hetero and a.resname not in WATER and a.element not in ("H", "D")]
    if not sites or scene.camera.data.type not in ("PERSP", "ORTHO"):
        return None
    sampled = sites[::math.ceil(len(sites) / 48)]
    framed = near = blocked = 0
    for site in sampled:
        x, y, z = world_to_camera_view(scene, scene.camera, site)
        if not (0 <= x <= 1 and 0 <= y <= 1 and scene.camera.data.clip_start < z < scene.camera.data.clip_end):
            continue
        framed += 1
        origin, direction = ray(scene, x, 1 - y)
        hit = first_hit(scene, deps, origin, direction, (site - origin).length + 2)
        if hit:
            if (hit[2] - site).length <= 2:
                near += 1
            else:
                blocked += 1
    return dict(sampled=len(sampled), in_frame=framed, first_hit_within_2A=near, occluded=blocked)


def _trace_evidence(obj, mesh, payload, points):
    """Check ring centers after transforms and modifiers. Treat a tag alone as insufficient."""
    trace, step, sides = (obj.get(k) for k in ("molviz_trace", "molviz_steps", "molviz_sides"))
    if (not all(type(v) is int for v in (trace, step, sides)) or not 0 <= trace < len(payload["traces"])
            or not 2 <= step <= 24 or not 6 <= sides <= 32):
        return None
    ids = payload["traces"][trace][1]
    if (1 + (len(ids) - 1) * step) * sides != len(mesh.vertices):
        return None
    import numpy as np

    vertices = np.empty(len(mesh.vertices) * 3, dtype=np.float32)
    mesh.vertices.foreach_get("co", vertices)
    centers = vertices.reshape(-1, sides, 3)[::step].mean(axis=1)
    matrix = np.asarray(obj.matrix_world)
    distances = np.linalg.norm(centers @ matrix[:3, :3].T + matrix[:3, 3] -
                               np.array([points[idx] for idx in ids]), axis=1)
    return trace, int(np.count_nonzero(distances <= 2.5)), len(ids)


def _support(atoms, points, meshes, verified, deps):
    by_chain = support_groups(atoms)
    keys = dict.fromkeys(a.chain for a in atoms if not a.hetero)
    scoped = chain_meshes(keys, meshes)
    shared = vertex_tree(meshes) if scoped is None else None
    faces = FaceChecks(deps)
    supported = tested = 0
    chains = ChainSummary()
    visible = [a.xyz for a in atoms if not a.hetero or a.resname not in WATER] if not by_chain else []
    groups = by_chain or [("atoms", visible) if visible else ("contour", points)]
    kind = "mixed" if len({name for name, _ in groups}) > 1 else groups[0][0]
    budget = max(1, 16000 // len(groups))
    for index, (method, group) in enumerate(groups):
        subset = group[::max(1, math.ceil(len(group) / budget))]
        tree = shared if scoped is None else vertex_tree(scoped[index])
        misses = [p for p in subset if tree is None or tree.find(p)[2] > DISTANCE]
        count = len(subset) - len(misses)
        if misses and scoped is not None:
            count += faces.confirm(misses, scoped[index])
        elif misses and not by_chain:
            count += faces.confirm(misses, [m for m in meshes if m.kind in ("density", "hetero", "surface", "atoms")])
        tested += len(subset)
        supported += count
        if by_chain:
            chains.add(method, count, len(subset))
    return dict(kind=kind, tested=tested, nearby=supported, chain_scoped=scoped is not None,
                face_queries=faces.queries, face_hits=faces.confirmed, face_limited=faces.limited,
                **chains.report(), verified_traces=len(verified),
                trace_points=sum(n for _, n in verified.values()),
                aligned_trace_points=sum(k for k, _ in verified.values()))


def geometry_check(scene, payload, atoms, points, verify):
    """Sample in both directions, keeping labels and object names local."""
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    if len(scene.objects) > 40000:
        raise ValueError("Batch geometry into fewer than 40,000 objects.")
    objects = [o for o in scene.objects if not o.hide_render and o.visible_camera and
               o.type in {"MESH", "CURVE", "SURFACE", "META", "FONT", "CURVES"}]
    tree = None
    if verify:
        tree = kdtree.KDTree(len(points))
        for index, point in enumerate(points):
            tree.insert(point, index)
        tree.balance()
    total = sampled = near = 0
    names, meshes, verified = [], [], {}
    per_object = max(4, min(32768, 110000 // max(1, len(objects))))
    for obj in objects:
        evaluated = obj.evaluated_get(deps)
        mesh = evaluated.to_mesh()
        try:
            if not mesh or not mesh.polygons:
                continue
            count = len(mesh.vertices)
            total += count
            if total > 8000000:
                raise ValueError("Reduce generated geometry below eight million evaluated vertices.")
            if len(names) < 40:
                names.append(obj.name[:70])
            if verify and (evidence := _trace_evidence(evaluated, mesh, payload, points)):
                index, aligned, tested = evidence
                verified[index] = max(verified.get(index, (0, 0)), (aligned, tested))
            transform = evaluated.matrix_world
            positions = []
            for i in range(0, count, max(1, math.ceil(count / per_object))):
                point = transform @ mesh.vertices[i].co
                if not all(math.isfinite(c) for c in point):
                    raise ValueError("Nonfinite geometry.")
                sampled += 1
                if verify:
                    positions.append(point)
                    if tree.find(point)[2] <= DISTANCE:
                        near += 1
            if verify:
                triangles = len(mesh.loops) - 2 * len(mesh.polygons)
                meshes.append(MeshSample(evaluated, *identity(obj), positions, triangles))
        finally:
            evaluated.to_mesh_clear()
    if not total:
        raise ValueError("No visible faces. Give curves thickness and realize Geometry Nodes instances.")
    if verify and near < min(3, sampled):
        raise ValueError("Visible geometry does not overlap the input. Use the centered coordinates.")
    evidence = dict(vertices=total, samples=sampled, near_source=near if verify else None, objects=names,
                    parts=inventory(objects, atoms),
                    adaptive_surfaces=sum(bool(o.get("molviz_anchor_width")) for o in objects),
                    detailed_surfaces=sum(bool(o.get("molviz_relief")) for o in objects),
                    section=any(o.get("molviz_section_edges") for o in objects),
                    base_plates=sum(n for o in objects if type(n := o.get("molviz_base_count")) is int
                                    and 0 < n <= len(atoms)),
                    cutaway=any(o.get("molviz_windows") for o in objects))
    if verify:
        camera = scene.camera
        if camera.data.type in ("PERSP", "ORTHO"):
            evidence["outside_frame"] = frame_overflow(
                [v for sample in meshes if sample.kind != "custom" for v in sample.vertices],
                camera.matrix_world.normalized().inverted(), camera.data.view_frame(scene=scene),
                perspective=camera.data.type == "PERSP",
            )
        evidence.update(support=_support(atoms, points, meshes, verified, deps),
                        hetero_sightlines=_visibility(scene, deps, atoms))
    return evidence
