"""Shared molecular geometry for the desktop guide and the Blender compiler."""

import math

from .backend import backend_name, catmull_rom, contour_map, envelope, sweep
from .reference import add, contour_cells, cross, dot, helix_runs, scale, sub, unit

__all__ = [
    "add", "backbone_mesh", "backbone_rings", "backend_name", "catmull_rom",
    "contour_cells", "contour_map", "cross", "dot", "envelope", "helix_runs",
    "scale", "sub", "sweep", "unit",
]


def backbone_rings(atoms, spec, palette_size, chain_index, sides):
    """Build the two possible sections once, then select a section per ring."""
    helix = {i for a, b in helix_runs(atoms, spec["cutoff"]) for i in range(a, b + 1)}
    subdiv = spec["subdiv"]
    path = catmull_rom(atoms, subdiv)
    sections = [[], []]
    radius = spec["loop_radius"]
    for j in range(sides):
        angle = math.tau * j / sides
        x, y = math.cos(angle), math.sin(angle)
        sections[0].append((radius * x, radius * y))
        sections[1].append((
            spec["width"] / 2 * math.copysign(abs(x) ** .52, x),
            spec["thickness"] / 2 * math.copysign(abs(y) ** .52, y),
        ))
    profiles, colors = [], []
    scheme = spec["color"]["scheme"]
    for k in range(len(path)):
        i = min(len(atoms) - 1, (k + subdiv // 2) // subdiv)
        profiles.append(sections[spec["style"] == "ribbon" or i in helix])
        index = {
            "chain": chain_index,
            "uniform": 0,
            "sequence": i * palette_size // len(atoms),
            "secondary": int(i in helix),
        }[scheme]
        colors.append(index % palette_size)
    return path, profiles, colors


def backbone_mesh(atoms, spec, palette_size, chain_index, sides=12):
    """Sweep one continuous backbone with one material index per ring."""
    path, profiles, colors = backbone_rings(atoms, spec, palette_size, chain_index, sides)
    vertices, faces = sweep(path, profiles)
    return vertices, faces, colors
