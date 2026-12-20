"""BioFig atom_group geometry shared by the 3D guide and isolated Blender worker."""

from collections import defaultdict

import numpy as np

ELEMENT = {
    "N": "#337DC6", "S": "#E9B540", "P": "#F38938", "O": "#D74945", "H": "#F0F1EA",
    "C": "#495868", "FE": "#A44A28", "F": "#76BD79", "CL": "#43A464", "BR": "#974428",
    "I": "#8856B0", "MG": "#73BA6B", "ZN": "#85728B", "CU": "#C07947",
    "D": "#F0F1EA", "T": "#F0F1EA", "CA": "#93BE72", "NA": "#9272B5", "K": "#805CA4",
}
BASE = {"A": "#EBB552", "G": "#BD6359", "T": "#3E87C0", "U": "#7688B1", "C": "#4FA787"}
SINGLE_RADIUS, ROD_RADIUS, ROD_SPACING = .115, .075, .205


def atom_radius(element, connected=True, space_fill=False):
    """Display radii in Å. The filled representation uses softened atomic radii."""
    element = element.upper()
    if element in ("D", "T"):
        element = "H"
    if space_fill:
        return .86 * {"C": 1.7, "O": 1.52, "N": 1.55, "S": 1.8, "P": 1.8, "H": 1.2,
                      "F": 1.47, "CL": 1.75, "BR": 1.85, "I": 1.98}.get(element, 1.6)
    r = {"H": .19, "FE": .59, "ZN": .56, "P": .44, "S": .43}.get(element, .35)
    return r if connected else max(.52, r)


def _offset(points, neighbors, i, j, camera=None):
    """Choose a stable molecular plane. Resolve an edge-on projection in display space."""
    axis = points[j] - points[i]
    axis /= np.linalg.norm(axis)
    options = []
    for k in sorted((neighbors[i] | neighbors[j]) - {i, j}):
        v = points[k] - points[i]
        options.append(v - np.dot(v, axis) * axis)
    side = max(options, key=lambda v: v @ v, default=np.zeros(3))
    if camera is not None:
        screen = np.cross(axis, camera)
        if np.linalg.norm(screen) > .01:
            screen /= np.linalg.norm(screen)
            if abs(side @ screen) < .68 * np.linalg.norm(side) or side @ side < 1e-6:
                side = screen if screen @ side >= 0 else -screen
    if side @ side < 1e-6:
        side = np.cross(axis, np.eye(3)[np.argmin(abs(axis))])
    return side * (ROD_SPACING / np.linalg.norm(side))


def ball_sticks(atoms, bonds, orders=(), *, space_fill=False, camera=None):
    """Return grouped centers and half-rods. Only edges present in the input are used."""
    atoms = {a.serial: a for a in atoms}
    points = {i: np.asarray(tuple(a.xyz), dtype=float) for i, a in atoms.items()}
    edges, neighbors = [], defaultdict(set)
    if not space_fill:
        for n, (i, j) in enumerate(bonds):
            if i not in atoms or j not in atoms or i == j:
                continue
            if np.linalg.norm(points[i] - points[j]) < 1e-6:
                continue
            neighbors[i].add(j)
            neighbors[j].add(i)
            order = (orders[n] or 1) if orders else 1
            if order not in (1, 2, 3, 4):
                raise ValueError("Unknown display bond type.")
            edges.append((i, j, order))
    balls, rods = defaultdict(list), defaultdict(list)
    for i, a in atoms.items():
        balls[a.element.upper()].append((a, atom_radius(a.element, bool(neighbors[i]), space_fill)))
    for i, j, order in edges:
        # Aromatic flag 4 is a solid line plus a dashed line, never four cylinders.
        count = 2 if order == 4 else order
        offset = _offset(points, neighbors, i, j, camera) if count > 1 else 0.
        for k in range(count):
            delta = (k - (count - 1) * .5) * offset
            middle = (points[i] + points[j]) * .5 + delta
            for end in (i, j):
                group = rods[atoms[end].element.upper(), order]
                start = points[end] + delta
                if order == 4 and k == 1:
                    d = middle - start
                    group.extend((start + lo * d, start + hi * d) for lo, hi in ((.2, .54), (.78, 1.)))
                else:
                    group.append((start, middle))
    return balls, rods
