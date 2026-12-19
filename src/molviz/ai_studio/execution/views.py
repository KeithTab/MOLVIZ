"""Coordinate-derived camera choices shared by Studio and isolated Blender.

Only descriptive metadata leaves the host. Camera targets, rotations and
distances stay local. Contact and ligand views are geometric suggestions only.
"""

from collections import defaultdict
from itertools import product
import math

import numpy as np

LABELS = {
    "overall": "Full subject",
    "reference": "Reference framing",
    "cover": "Cover with title space",
    "macro": "Central detail",
    "interface": "Chain contact",
    "ligand": "Hetero group",
}
CROPS = {"ligand", "interface", "macro"}
WATER = {"WAT", "HOH", "DOD"}
ANCHORS = {"CA", "C4'", "C4*"}


def support_groups(atoms):
    """Choose anchors per chain, with an atom fallback that preserves chain_ids order."""
    sites, anchors = defaultdict(list), defaultdict(list)
    for atom in atoms:
        if atom.hetero:
            continue
        sites[atom.chain].append(atom.xyz)
        if atom.name in ANCHORS:
            anchors[atom.chain].append(atom.xyz)
    return [(("backbone", anchors[key]) if key in anchors else ("atoms", points))
            for key, points in sites.items()]


def _unit(v):
    return v / max(1e-12, np.linalg.norm(v))


def _orient(back, up):
    z = _unit(back)
    x = np.cross(up, z)
    if np.linalg.norm(x) < 1e-7:
        x = np.cross(np.eye(3)[np.argmin(abs(z))], z)
    x = _unit(x)
    return np.column_stack((x, np.cross(z, x), z))


def _basis(xyz, aspect):
    centered = xyz - xyz.mean(axis=0)
    values, axes = np.linalg.eigh(centered.T @ centered)
    if values[2] < 1e-10:
        return np.eye(3)
    # Resolve the undetermined spin of a straight chain and the sign of each axis.
    major = axes[:, 2]
    middle = axes[:, 1] if values[1] > 1e-8 * values[2] else np.eye(3)[np.argmin(abs(major))]
    back = _unit(np.cross(major, middle))
    up = middle if aspect >= 1 else major
    return _orient(back if back[np.argmax(abs(back))] >= 0 else -back,
                   up if up[np.argmax(abs(up))] >= 0 else -up)


def _pose(rotation, target, distance, lens):
    return dict(direction=rotation[:, 2].tolist(), lens=lens,
                view=dict(target=target.tolist(), up=rotation[:, 1].tolist(), distance=float(distance)))


def _fit(xyz, rotation, aspect, pad, fill=.87, title=False):
    p = xyz @ rotation
    center = (p.min(axis=0) + p.max(axis=0)) * .5
    p -= center
    lens = 70.
    # Reserve a band at the top without cutting off the opposite edge.
    if title:
        center[1] += .26 * (abs(p[:, 1]).max() + pad)
        p[:, 1] -= .26 * (abs(p[:, 1]).max() + pad)
    extent = np.maximum(abs(p[:, 0]) + pad, (abs(p[:, 1]) + pad) * aspect)
    distance = np.max(p[:, 2] + pad + extent * lens / (18 * fill))
    return _pose(rotation, rotation @ center, max(1, distance), lens)


def _match(points, axes, target):
    """Choose a roll and modest tilt by projected silhouette aspect, never infer a pose from pixels."""
    best = float("inf")
    result = axes
    for tilt in (0., .38, -.38, .78, -.78):
        basis = _orient(axes[:, 2] + axes[:, 0] * tilt, axes[:, 1])
        for i in range(12):
            a = i * math.pi / 12
            rot = _orient(basis[:, 2], math.sin(a) * basis[:, 0] + math.cos(a) * basis[:, 1])
            width, height = np.ptp(points @ rot[:, :2], axis=0) + 2
            loss = abs(math.log(width / height / target)) + .06 * abs(tilt)
            if loss < best:
                best, result = loss, rot
    return result


def _contact(anchors):
    """A bounded spatial hash of cross-chain backbone neighbors within 8 Å."""
    if len({a.chain for a in anchors}) < 2:
        return None
    cells = defaultdict(list)
    counts = defaultdict(int)
    sites = defaultdict(list)
    offsets = tuple(product((-1, 0, 1), repeat=3))
    for atom in anchors[::max(1, math.ceil(len(anchors) / 50000))]:
        pos = atom.xyz
        ix, iy, iz = key = tuple(math.floor(v / 8) for v in pos)
        for x, y, z in offsets:
            for other in cells.get((ix + x, iy + y, iz + z), ()):
                if other.chain == atom.chain or not .01 < math.dist(other.xyz, pos) <= 8:
                    continue
                pair = tuple(sorted((atom.chain, other.chain)))
                counts[pair] += 1
                if len(sites[pair]) < 512:
                    sites[pair].append([(a + b) * .5 for a, b in zip(other.xyz, pos)])
        if len(cells[key]) < 32:
            cells[key].append(atom)
    if not counts:
        return None
    points = np.array(sites[max(counts, key=counts.get)])
    center = np.median(points, axis=0)
    return points[np.argmin(np.sum((points - center) ** 2, axis=1))]


def _focus(sample, axes, target, radius, aspect):
    """Look toward the chosen detail through a less crowded hemisphere."""
    relative = sample - target
    dirs = [axes[:, 2], -axes[:, 2]]
    radial = target - sample.mean(axis=0)
    if np.linalg.norm(radial) > .01:
        dirs.append(_unit(radial))
    for a in (0, 1):
        for i in (-1, 1):
            for j in (-1, 1):
                dirs.append(_unit(i * axes[:, a] + j * axes[:, 2]))
    ranges = np.sum(relative ** 2, axis=1)

    def obstruction(direction):
        depth = relative @ direction
        return int(np.count_nonzero((depth > radius * .6) & (ranges - depth**2 < (.47 * radius)**2)))

    rotation = _orient(min(dirs, key=obstruction), axes[:, 1])
    lens = 66.
    distance = radius * max(1, aspect) * lens / (18 * .8)
    return _pose(rotation, target, distance, lens)


def suggestions(atoms, contour, aspect, framing=None):
    visible = [a for a in atoms if not (a.hetero and a.resname in WATER)]
    points = np.asarray([a.xyz for a in visible] if visible else contour, dtype=float).reshape(-1, 3)
    if not len(points):
        return {}
    sample = points[::max(1, math.ceil(len(points) / 6000))]
    axes = _basis(sample, aspect)
    pad = 2.1 if visible else .2
    overall = _fit(points, axes, aspect, pad)
    views = {"overall": overall}
    if framing and .001 < framing.get("aspect", 0) < 1000 and .3 <= framing.get("fill", 0) <= .99:
        matched = _match(sample, axes, framing["aspect"])
        views["reference"] = _fit(points, matched, aspect, pad, framing["fill"])
    views["cover"] = _fit(points, axes, aspect, pad, .84, title=True)
    anchors = [a for a in visible if not a.hetero and a.name in ANCHORS]
    half_span = float(np.ptp(points @ axes, axis=0).max()) / 2
    if half_span > 4:
        candidates = np.array([a.xyz for a in anchors]) if anchors else sample
        mid = np.median(candidates, axis=0)
        target = candidates[np.argmin(np.sum((candidates - mid)**2, axis=1))]
        views["macro"] = _focus(sample, axes, target, max(5., half_span * .5), aspect)
    contact = _contact(anchors)
    if contact is not None:
        views["interface"] = _focus(sample, axes, contact, min(16., max(9., half_span * .54)), aspect)
    groups = defaultdict(list)
    for a in visible:
        if a.hetero and a.element.upper() not in ("H", "D"):
            groups[a.chain, a.segment, a.seq, a.insertion, a.resname].append(a.xyz)
    largest = max(groups.values(), key=len, default=[])
    if len(largest) >= 2:
        target = np.mean(largest, axis=0)
        size = max(np.linalg.norm(largest - target, axis=1)) + 4.
        views["ligand"] = _focus(sample, axes, target, max(8., size), aspect)
    return views


def describe(views):
    return [dict(id=key, title=LABELS[key], close_up=key in CROPS) for key in views]
