"""Bounded proximity checks on evaluated geometry. Only aggregate counts leave Blender."""

from bisect import insort
import math
from typing import NamedTuple

DISTANCE = 4.0
POLYMER_PARTS = {"surface", "ribbon", "bases", "atoms"}


class MeshSample(NamedTuple):
    obj: object
    kind: str
    chain: str | None
    vertices: list
    triangles: int


def chain_meshes(keys, meshes):
    """Restrict proximity to the source chain only if the displayed parts allow it."""
    if not keys:
        return None
    groups = {key: [] for key in keys}
    for mesh in meshes:
        if mesh.kind == "hetero":
            continue
        if mesh.kind not in POLYMER_PARTS or mesh.chain not in groups:
            # An untagged object or joint surface may cover several chains.
            return None
        groups[mesh.chain].append(mesh)
    return list(groups.values())


class ChainSummary:
    """Count every chain. Keep the 64 lowest fractions and stable source indices."""

    def __init__(self):
        self.rows = []
        self.count = self.unmatched = self.partial = 0

    def add(self, kind, nearby, tested):
        insort(self.rows, (nearby / tested, self.count, kind, nearby, tested))
        if len(self.rows) > 64:
            self.rows.pop()
        self.count += 1
        self.unmatched += nearby == 0
        self.partial += 0 < nearby < tested

    def report(self):
        rows = [dict(index=i, kind=kind, nearby=nearby, tested=tested)
                for _, i, kind, nearby, tested in sorted(self.rows, key=lambda r: r[1])]
        return dict(chains=rows, chain_count=self.count, unmatched_chains=self.unmatched,
                    partial_chains=self.partial)


def vertex_tree(meshes):
    from mathutils import kdtree

    size = sum(len(m.vertices) for m in meshes)
    if not size:
        return None
    tree = kdtree.KDTree(size)
    i = 0
    for mesh in meshes:
        for point in mesh.vertices:
            tree.insert(point, i)
            i += 1
    tree.balance()
    return tree


class FaceChecks:
    """Recheck misses on the actual faces without building an unbounded number of spatial indices."""

    def __init__(self, deps):
        self.deps = deps
        self.triangles_left = 2_000_000
        self.checks_left = 4096
        self.limited = False
        self.confirmed = 0
        self.queries = 0

    def confirm(self, sites, meshes):
        pending = list(sites)
        for mesh in meshes:
            if not pending:
                break
            if not self.checks_left:
                self.limited = True
                break
            if mesh.obj.type != "MESH":
                continue
            if mesh.triangles > self.triangles_left:
                self.limited = True
                continue
            world = mesh.obj.matrix_world
            try:
                inverse = world.inverted()
            except ValueError:
                continue
            self.triangles_left -= mesh.triangles
            unmatched = []
            for i, point in enumerate(pending):
                if not self.checks_left:
                    self.limited = True
                    unmatched.extend(pending[i:])
                    break
                self.checks_left -= 1
                self.queries += 1
                found, location, _, _ = mesh.obj.closest_point_on_mesh(inverse @ point, depsgraph=self.deps)
                # Positions from Blender are local to the object. An edit may scale or move it.
                if found and math.dist(point, world @ location) <= DISTANCE:
                    continue
                unmatched.append(point)
            pending = unmatched
        matched = len(sites) - len(pending)
        self.confirmed += matched
        return matched
