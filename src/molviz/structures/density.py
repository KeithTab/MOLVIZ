"""Read and validate MRC/CCP4 volumes and their selected contours."""

import math

from molviz.geometry import contour_map, sub
from .selection import Structure


def _map_reader():
    """Prefer Studio's locked reader even if a separate Blender ships another version."""
    import os
    import sys

    site = os.environ.get("MOLVIZ_MAP_SITE")
    if site:
        sys.path.insert(0, site)
    try:
        import mrcfile
    except ModuleNotFoundError as exc:
        if exc.name != "mrcfile":
            raise
        raise ValueError("Install the Blender map reader with bash setup.sh.") from exc
    finally:
        if site:
            sys.path.remove(site)
    if mrcfile.__version__ != "1.4.3":
        raise ValueError("Install mrcfile 1.4.3 using the Blender map lock.")
    return mrcfile


def load_map(path, spec):
    """Contour an orthogonal MRC grid in its deposited physical coordinate system."""
    mrcfile = _map_reader()
    level = spec["isovalue"]
    stride = spec["stride"]
    with mrcfile.mmap(str(path), mode="r") as handle:
        h = handle.header
        order = tuple(int(i) - 1 for i in (h.mapc, h.mapr, h.maps))
        space = tuple(float(handle.voxel_size[k]) for k in "xyz")
        angles = [float(h.cellb[k]) for k in ("alpha", "beta", "gamma")]
        if (
            sorted(order) != [0, 1, 2]
            or not all(math.isfinite(n) and n > 0 for n in space)
            or not all(abs(a - 90) < 1e-3 for a in angles)
        ):
            raise ValueError(
                "Supply an orthogonal MRC grid with positive voxel spacing and distinct mapped axes."
            )
        origin = list(map(float, (h.origin.x, h.origin.y, h.origin.z)))
        if any(not math.isfinite(x) for x in origin):
            raise ValueError("Nonfinite MRC origin.")
        if not any(origin):
            for storage_axis, start in enumerate((h.nxstart, h.nystart, h.nzstart)):
                axis = order[storage_axis]
                origin[axis] = int(start) * space[axis]
        if handle.data.ndim != 3 or handle.data.dtype.kind not in "fiu":
            raise ValueError("Supply one scalar 3D MRC volume.")
        grid = handle.data[::stride, ::stride, ::stride]
        if any(n < 2 for n in grid.shape) or grid.size > 256**3:
            raise ValueError(
                "Adjust data.stride so the sampled grid has 2 or more points per axis and at most 256³ points."
            )
        low, high = float(grid.min()), float(grid.max())
        if not math.isfinite(low) or not math.isfinite(high) or not low < level < high:
            raise ValueError(
                f"Choose an isovalue strictly inside the finite sampled data range [{low}, {high}]."
            )
        verts, faces = contour_map(grid, level, origin, space, order, stride)
        if not faces:
            raise ValueError(
                "This contour has no non-degenerate triangles. Adjust the level."
            )
        axes = list(zip(*verts))
        center = tuple((min(a) + max(a)) / 2 for a in axes)
        bounds = (
            sub(tuple(map(min, axes)), center),
            sub(tuple(map(max, axes)), center),
        )
        info = dict(
            shape_zyx=list(grid.shape),
            axes_crs=list(order),
            voxel_size=space,
            origin_xyz=origin,
            range=[low, high],
            isovalue=level,
            stride=stride,
        )
    return Structure(
        [],
        {},
        (),
        [],
        bounds,
        center,
        density=([sub(v, center) for v in verts], faces, info),
    )
