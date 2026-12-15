"""Portable geometry primitives shared with exported Blender design programs."""

import math
from itertools import groupby, product


def add(a, b):
    return tuple(x + y for x, y in zip(a, b))


def sub(a, b):
    return tuple(x - y for x, y in zip(a, b))


def scale(v, n):
    return tuple(x * n for x in v)


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def cross(a, b):
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def unit(v):
    length = math.sqrt(dot(v, v))
    if length < 1e-9:
        raise ValueError("Degenerate backbone tangent; inspect coincident coordinates")
    return scale(v, 1 / length)


def helix_runs(points, cutoff):
    """Inclusive runs inferred from consecutive short i to i+3 CA distances."""
    hits = [
        i
        for i in range(len(points) - 3)
        if math.dist(points[i], points[i + 3]) < cutoff
    ]
    runs = []
    for _, group in groupby(enumerate(hits), key=lambda pair: pair[1] - pair[0]):
        span = [idx for _, idx in group]
        if len(span) >= 3:
            start, end = span[0], span[-1] + 3
            if runs and start <= runs[-1][1]:
                runs[-1] = runs[-1][0], end
            else:
                runs.append((start, end))
    return runs


def catmull_rom(points, subdiv):
    out = []
    for i in range(len(points) - 1):
        p, a, b, q = (
            points[max(0, min(len(points) - 1, j))] for j in (i - 1, i, i + 1, i + 2)
        )
        for j in range(subdiv):
            t = j / subdiv
            out.append(
                tuple(
                    0.5
                    * (
                        2 * y
                        + (-x + z) * t
                        + (2 * x - 5 * y + 4 * z - w) * t * t
                        + (-x + 3 * y - 3 * z + w) * t**3
                    )
                    for x, y, z, w in zip(p, a, b, q)
                )
            )
    return out + [points[-1]]


def sweep(points, profiles):
    """Parallel transport with discrete minimal rotation between adjacent tangents."""
    verts, faces = [], []
    sides = len(profiles[0])
    old = None
    for i, (point, profile) in enumerate(zip(points, profiles)):
        tangent = unit(sub(points[min(i + 1, len(points) - 1)], points[max(0, i - 1)]))
        if old is None:
            axis = min(
                ((1, 0, 0), (0, 1, 0), (0, 0, 1)), key=lambda v: abs(dot(v, tangent))
            )
            u = unit(cross(tangent, axis))
        else:
            k = cross(old, tangent)
            d = dot(old, tangent)
            if d > -0.99999:
                u = add(add(u, cross(k, u)), scale(cross(k, cross(k, u)), 1 / (1 + d)))
            u = unit(sub(u, scale(tangent, dot(u, tangent))))
        old = tangent
        v = cross(tangent, u)
        verts.extend(add(point, add(scale(u, x), scale(v, y))) for x, y in profile)
        if i:
            base = i * sides
            for j in range(sides):
                h = (j + 1) % sides
                faces.append((base - sides + j, base - sides + h, base + h, base + j))
    faces.extend(
        [tuple(reversed(range(sides))), tuple(range(len(verts) - sides, len(verts)))]
    )
    return verts, faces


CELL_CORNERS = (
    (0, 0, 0),
    (0, 0, 1),
    (0, 1, 0),
    (0, 1, 1),
    (1, 0, 0),
    (1, 0, 1),
    (1, 1, 0),
    (1, 1, 1),
)


def contour_cells(grid, cells, level, origin, space, order, stride, face_budget=None):
    """Triangulate crossing cells in physical units, sharing coincident edge vertices."""
    verts, faces, edges = [], [], {}
    tetrahedra = (
        (0, 1, 3, 7),
        (0, 3, 2, 7),
        (0, 2, 6, 7),
        (0, 6, 4, 7),
        (0, 4, 5, 7),
        (0, 5, 1, 7),
    )
    for cell in cells:
        indices = [
            tuple(int(a + b) for a, b in zip(cell, delta)) for delta in CELL_CORNERS
        ]
        values = [float(grid[idx]) for idx in indices]
        coords = []
        for idx in indices:
            xyz = origin.copy()
            for storage_axis, n in enumerate(reversed(idx)):
                axis = order[storage_axis]
                xyz[axis] += n * stride * space[axis]
            coords.append(tuple(xyz))

        def vertex(i, j):
            key = tuple(sorted((indices[i], indices[j])))
            if values[i] == level:
                key = (indices[i], indices[i])
            elif values[j] == level:
                key = (indices[j], indices[j])
            if key not in edges:
                factor = (level - values[i]) / (values[j] - values[i])
                edges[key] = len(verts)
                verts.append(
                    add(coords[i], scale(sub(coords[j], coords[i]), factor))
                )
            return edges[key]

        for tet in tetrahedra:
            upper = [i for i in tet if values[i] >= level]
            lower = [i for i in tet if values[i] < level]
            if not upper or not lower:
                continue
            if len(upper) == 2:
                a, b = upper
                c, d = lower
                poly = [vertex(a, c), vertex(a, d), vertex(b, d), vertex(b, c)]
            else:
                one, three = (upper, lower) if len(upper) == 1 else (lower, upper)
                poly = [vertex(one[0], j) for j in three]
            outward = sub(coords[lower[0]], coords[upper[0]])
            for j in range(1, len(poly) - 1):
                a, b, c = poly[0], poly[j], poly[j + 1]
                n = cross(sub(verts[b], verts[a]), sub(verts[c], verts[a]))
                if dot(n, n) > 1e-20:
                    if face_budget and len(faces) >= face_budget:
                        raise ValueError("Envelope is too detailed. Increase spacing or narrow the selection.")
                    faces.append((a, b, c) if dot(n, outward) > 0 else (a, c, b))
    return verts, faces


class Field(dict):
    def __missing__(self, index):
        return 0.0


def crossing_cells(inside):
    """The four cells sharing each grid edge with a transition contain the surface."""
    cells = set()
    for point in inside:
        for axis in range(3):
            for sign in (-1, 1):
                adjacent = list(point)
                adjacent[axis] += sign
                if tuple(adjacent) in inside:
                    continue
                offsets = [[k - 1, k] for k in point]
                offsets[axis] = [min(point[axis], adjacent[axis])]
                cells.update(product(*offsets))
        if len(cells) > 65000:
            raise ValueError("Envelope has too many crossings. Increase spacing or select fewer residues.")
    return sorted(cells)


def envelope(points, spacing, sigma, level):
    """Sum truncated, unit-height, isotropic Gaussians in a sparse grid.

    This is a visual approximation from atom positions, without experimental
    density values, probe radii, bond inference or changes to source positions.
    """
    support = 3.5 * sigma
    samples = math.ceil(2 * support / spacing) + 1
    if len(points) * samples**3 > 18_000_000:
        raise ValueError("Envelope exceeds the sampling budget. Increase spacing or narrow the selection.")

    def weights(x):
        low, high = math.ceil((x - support) / spacing), math.floor((x + support) / spacing)
        return [(i, math.exp(-.5 * ((i * spacing - x) / sigma) ** 2)) for i in range(low, high + 1)]

    field = Field()
    for point in points:
        xs, ys, zs = map(weights, point)
        for z, wz in zs:
            for y, wy in ys:
                w = wz * wy
                for x, wx in xs:
                    field[z, y, x] += w * wx
        if len(field) > 800_000:
            raise ValueError("Envelope grid is too large. Increase spacing or select fewer residues.")
    cells = crossing_cells({idx for idx, v in field.items() if v >= level})
    return contour_cells(field, cells, level, [0., 0., 0.], [spacing] * 3, (0, 1, 2), 1,
                         face_budget=380_000)
