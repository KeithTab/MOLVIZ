"""Source-aware defaults and selectors for helper-built Blender parts."""

from collections import Counter
import math
from statistics import median

KINDS = ("ribbon", "bases", "atoms", "bonds", "surface", "hetero", "density")


def anchor_width(centers):
    """Choose a Gaussian width from intact trace spacing for anchor-only selections."""
    gaps, last = [], None
    for atom in centers:
        name = getattr(atom, "name", None)
        if name not in ("CA", "C4'", "C4*") or getattr(atom, "hetero", True):
            return None
        if (last is not None and (atom.chain, atom.segment) == (last.chain, last.segment)
                and (name == "CA") == (last.name == "CA")):
            distance = math.dist(atom.xyz, last.xyz)
            if .01 < distance <= (4.6 if name == "CA" else 9.):
                gaps.append(distance)
        last = atom
    # At half a typical step, the two adjacent kernels overlap at their midpoint.
    return round(min(2.2, max(1.08, median(gaps) / 2)), 3) if gaps else None


def surface_profile(sigma, level, spacing, relief, *, sparse=False):
    """Sharpen fine features while preserving the radius of an isolated Gaussian."""
    if not 0 <= relief <= 1:
        raise ValueError("Choose surface relief from 0 to 1.")
    if sparse or not relief or level >= 1 or sigma <= spacing:
        return sigma, level
    # For a single atom, r² = -2 sigma² log(level). Never sharpen below a grid step.
    width = max(spacing, sigma * (1 - .4 * relief))
    return width, level ** ((sigma / width) ** 2)


def single_chain(atoms):
    """Remember a source chain only when every center carries the same label."""
    chain = None
    for atom in atoms:
        key = getattr(atom, "chain", None)
        if not isinstance(key, str) or chain is not None and chain != key:
            return None
        chain = key
    return chain


def tag(obj, kind, chain=None):
    if obj is not None:
        obj["molviz_part"] = kind
        if chain is not None:
            obj["molviz_chain"] = chain
    return obj


def identity(obj):
    kind = obj.get("molviz_part")
    chain = obj.get("molviz_chain")
    return (kind if isinstance(kind, str) and kind in KINDS else "custom",
            chain if isinstance(chain, str) and chain.isprintable() and len(chain) <= 128 else None)


def scene_parts(kind=None, chain=None):
    """Select components across trace gaps and automatic Blender object renaming."""
    import bpy

    if kind is not None and kind not in KINDS:
        raise ValueError("Choose a helper part type such as ribbon, surface, atoms or hetero.")
    objects = []
    for obj in bpy.context.scene.objects:
        if obj.type != "MESH" or obj.hide_render or not obj.visible_camera:
            continue
        role, key = identity(obj)
        if (role in KINDS and (kind is None or kind == role) and (chain is None or chain == key)):
            objects.append(obj)
    return objects


def inventory(objects, atoms):
    """Bounded component counts, without passing file, object or chain names to a model."""
    indices = {key: i for i, key in enumerate(dict.fromkeys(a.chain for a in atoms if not a.hetero))}
    counts = Counter()
    for obj in objects:
        role, key = identity(obj)
        counts[role, indices.get(key), len(obj.material_slots)] += 1
    return dict(groups=[dict(kind=kind, chain_index=index, material_slots=slots, objects=count)
                        for (kind, index, slots), count in counts.most_common(96)],
                truncated=len(counts) > 96)
