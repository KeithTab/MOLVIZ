"""Continuous, segment-preserving molecular ribbons with source-indexed faces."""

import math
import re

import numpy as np


def _normalize(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def _path(centers, codes, steps, interpolate=False):
    """Cubic backbone interpolation. A small smoothing pass softens beta pleats."""
    p = np.asarray(centers, dtype=float).copy()
    if not interpolate:
        factors = np.array([{"E": .24, "H": .045}.get(c, .1) for c in codes])
        p[1:-1] += factors[1:-1, None] * (p[2:] + p[:-2] - 2 * p[1:-1])
    t = np.arange((len(p) - 1) * steps + 1) / steps
    left = np.minimum(len(p) - 2, t.astype(int))
    f = (t - left)[:, None]
    slope = np.gradient(p, axis=0)
    if interpolate:
        # BioFig smooth_path uses duplicated end knots for each independent track.
        slope[[0, -1]] *= .5
    path = ((1 - f)**2 * ((1 + 2 * f) * p[left] + f * slope[left])
            + f**2 * ((3 - 2 * f) * p[left + 1] + (f - 1) * slope[left + 1]))
    return t, path


def _frame(path, t, codes, centers):
    tangent = _normalize(np.gradient(path, axis=0))
    indices = np.arange(len(centers))
    # A four-residue chord approximates the local helix axis. For strands use
    # a consistent sign for the binormal of the unsmoothed pleats.
    chord = centers[np.minimum(indices + 2, indices[-1])] - centers[np.maximum(indices - 2, 0)]
    cross = np.cross(np.gradient(centers, axis=0), np.gradient(np.gradient(centers, axis=0), axis=0))
    hints = np.where((np.array(list(codes)) == "H")[:, None], chord, cross)
    hints = _normalize(hints)
    for i in range(1, len(hints)):
        if hints[i] @ hints[i - 1] < 0:
            hints[i] *= -1
    guide = np.column_stack([np.interp(t, indices, col) for col in hints.T])
    guide -= tangent * np.sum(guide * tangent, axis=1, keepdims=True)
    guide = _normalize(guide)
    align = np.interp(t, indices, [.42 if c in "HE" else 0 for c in codes])
    normal = np.empty_like(path)
    previous = np.eye(3)[np.argmin(abs(tangent[0]))]
    for i, forward in enumerate(tangent):
        if np.linalg.norm(forward) < .5:
            forward = tangent[i] = tangent[i - 1] if i else (0., 0., 1.)
        u = previous - forward * (previous @ forward)
        if u @ u < 1e-8:
            u = np.cross(forward, np.eye(3)[np.argmin(abs(forward))])
        u /= math.sqrt(u @ u)
        if align[i] and guide[i] @ guide[i] > .5:
            sign = 1 if u @ guide[i] >= 0 else -1
            weight = align[i] if i else 1.
            u = u * (1 - weight) + sign * guide[i] * weight
            u /= math.sqrt(u @ u)
        normal[i] = previous = u
    return normal, np.cross(tangent, normal)


def sweep(centers, codes, width, thickness, loop_radius, steps, sides, *, interpolate=False):
    """Build rounded rectangular helices, directional beta arrows and circular loops."""
    points = np.asarray(centers, dtype=float)
    if len(points) != len(codes) or len(points) < 2 or not np.isfinite(points).all():
        raise ValueError("Expected one secondary structure code per trace point.")
    t, path = _path(points, codes, steps, interpolate)
    x, y = _frame(path, t, codes, points)
    indices = np.arange(len(points))
    blend = np.interp(t, indices, [float(c in "HE") for c in codes])
    blend = blend**2 * (3 - 2 * blend)
    radius = loop_radius * (1.36 if codes[0] == "N" else 1.)
    rx = radius + (width * .5 - radius) * blend
    ry = radius + (thickness * .5 - radius) * blend
    for match in re.finditer("E{2,}", codes):
        last = match.end() - 1
        mask = (t >= last - 1.1) & (t <= last)
        tip = max(.12, radius * .65)
        rx[mask] = np.interp(t[mask], [last - 1.1, last - .9, last], [width / 2, width * .79, tip])
    theta = np.arange(sides) * math.tau / sides

    def rounded(values):
        return np.sign(values) * np.abs(values) ** (1 - .48 * blend[:, None])

    dx = rounded(np.cos(theta)) * rx[:, None]
    dy = rounded(np.sin(theta)) * ry[:, None]
    vertices = path[:, None] + dx[:, :, None] * x[:, None] + dy[:, :, None] * y[:, None]
    bands = np.rint((t[:-1] + t[1:]) / 2).astype(int)
    return vertices, bands


def _mesh(name, indices, vertices, bands, codes, material, loop_material, edge_material):
    import bpy

    rings, sides, _ = vertices.shape
    count = (rings - 1) * sides
    i = np.arange(count, dtype=np.int32)
    j = i + 1 - ((i + 1) % sides == 0) * sides
    quads = np.column_stack([i, j, j + sides, i + sides])
    starts = np.r_[i * 4, 4 * count, 4 * count + sides].astype(np.int32)
    loops = np.r_[quads.ravel(), np.arange(sides)[::-1], np.arange((rings - 1) * sides, rings * sides)]
    mesh = bpy.data.meshes.new(name)
    mesh.vertices.add(rings * sides)
    mesh.vertices.foreach_set("co", vertices.astype(np.float32).ravel())
    mesh.loops.add(len(loops))
    mesh.loops.foreach_set("vertex_index", loops.astype(np.int32))
    mesh.polygons.add(len(starts))
    mesh.polygons.foreach_set("loop_start", starts)
    smooth = np.ones(count + 2, dtype=bool)
    smooth[-2:] = False
    mesh.polygons.foreach_set("use_smooth", smooth)
    mesh.materials.append(material)
    owners = np.r_[np.repeat(bands, sides), 0, len(indices) - 1]
    structured = np.isin(np.array(list(codes))[owners], ["H", "E"])
    slots = np.zeros(count + 2, dtype=np.int32)
    if loop_material is not None:
        slots[~structured] = len(mesh.materials)
        mesh.materials.append(loop_material)
    if edge_material is not None:
        edge = abs(np.cos((i % sides + .5) * math.tau / sides)) > .9
        slots[:count][edge & structured[:count]] = len(mesh.materials)
        mesh.materials.append(edge_material)
    mesh.polygons.foreach_set("material_index", slots)
    mesh.update(calc_edges=True)
    atom = mesh.attributes.new("molviz_atom_index", "INT", "FACE")
    atom.data.foreach_set("value", np.asarray(indices, dtype=np.int32)[owners])
    # Surface coordinates for procedural grain and length-wise striping.
    uv = mesh.uv_layers.new(name="Ribbon")
    angles = ((i % sides) / sides).astype(np.float32)
    lengths = ((i // sides) / max(1, rings - 1)).astype(np.float32)
    coords = np.zeros((len(loops), 2), dtype=np.float32)
    coords[:count * 4, 0] = np.column_stack([angles, angles + 1/sides, angles + 1/sides, angles]).ravel()
    coords[:count * 4, 1] = np.column_stack([lengths, lengths, lengths + 1/(rings-1), lengths + 1/(rings-1)]).ravel()
    uv.data.foreach_set("uv", coords.ravel())
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def ribbons(payload, points, name, material, chain=None, loop_material=None, edge_material=None,
            width=2.25, thickness=.4, loop_radius=.35, steps=7, sides=12, trace=False):
    from parts import tag

    if (not .1 <= width <= 8 or not .04 <= thickness <= 4 or not .04 <= loop_radius <= 3
            or type(steps) is not int or not 2 <= steps <= 24
            or type(sides) is not int or not 6 <= sides <= 32):
        raise ValueError("Check ribbon dimensions, steps (2–24) and sides (6–32).")
    records = payload.get("secondary", [])
    objects = []
    budget = 0
    for index, (key, ids) in enumerate(payload["traces"]):
        if chain is not None and chain != key:
            continue
        budget += (1 + (len(ids) - 1) * steps) * sides
        if budget > 6_000_000:
            raise ValueError("Use fewer steps or sides for this assembly.")
        codes = records[index]["codes"] if index < len(records) else "C" * len(ids)
        if trace:
            codes = ("N" if payload["atoms"][ids[0]][1] in ("C4'", "C4*") else "C") * len(ids)
        vertices, bands = sweep([points[i] for i in ids], codes, width, thickness, loop_radius,
                                steps, sides, interpolate=trace)
        obj = _mesh(f"{name} · {key} · {index + 1}", ids, vertices, bands, codes, material,
                    loop_material, edge_material)
        obj["molviz_trace"] = index
        if trace:
            obj["molviz_interpolated"] = True
        obj["molviz_steps"] = steps
        obj["molviz_sides"] = sides
        objects.append(tag(obj, "ribbon", key))
    return objects
