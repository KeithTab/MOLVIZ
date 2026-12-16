"""Select the optional CPython stable-ABI kernels once per interpreter."""

from array import array
from importlib import import_module
from itertools import chain
import os
from struct import iter_unpack

from . import reference


def _load():
    mode = os.getenv("MOLVIZ_GEOMETRY", "auto").lower()
    if mode not in {"python", "auto", "native"}:
        raise ValueError("MOLVIZ_GEOMETRY accepts auto, python or native.")
    if mode != "python":
        try:
            return import_module("._mesh", __package__)
        except ImportError:
            if mode == "native":
                raise


_native = _load()


def backend_name():
    return "native" if _native else "python"


def _pack(rows, width):
    if any(len(row) != width for row in rows):
        raise ValueError(f"Expected {width} coordinates per point.")
    return array("d", chain.from_iterable(rows))


def catmull_rom(points, subdiv):
    if not _native:
        return reference.catmull_rom(points, subdiv)
    path = _native.spline(_pack(points, 3), subdiv)
    return list(iter_unpack("=ddd", path))


def _sweep_buffers(points, profiles):
    if not profiles or len(profiles) != len(points):
        raise ValueError("Expected one cross-section per point.")
    sides = len(profiles[0])
    sections = array("d")
    previous = None
    for ring in profiles:
        if ring is not previous:
            if len(ring) != sides:
                raise ValueError("Inconsistent cross-section size.")
            packed = _pack(ring, 2)
            previous = ring
        sections.extend(packed)
    return _native.sweep(_pack(points, 3), sections, sides)


def sweep(points, profiles):
    if not _native:
        return reference.sweep(points, profiles)
    vertices, quads = _sweep_buffers(points, profiles)
    verts = list(iter_unpack("=ddd", vertices))
    faces = list(iter_unpack("=IIII", quads))
    sides = len(profiles[0])
    faces.extend([tuple(reversed(range(sides))), tuple(range(len(verts) - sides, len(verts)))])
    return verts, faces


def sweep_arrays(points, profiles):
    """Return vertices and side quads as arrays for the guide. Caps are separate."""
    import numpy as np

    if not _native:
        verts, faces = reference.sweep(points, profiles)
        return np.asarray(verts), np.asarray(faces[:-2], dtype=np.uint32)
    vertices, quads = _sweep_buffers(points, profiles)
    return np.frombuffer(vertices, "=f8").reshape(-1, 3), np.frombuffer(quads, "=u4").reshape(-1, 4)


def _surface(buffers):
    vertices, faces = buffers
    return list(iter_unpack("=ddd", vertices)), list(iter_unpack("=III", faces))


class EnvelopeBudgetError(ValueError):
    """The same atom selection may fit on a coarser Gaussian grid."""


def envelope(points, spacing, sigma, level):
    try:
        if not _native:
            return reference.envelope(points, spacing, sigma, level)
        return _surface(_native.envelope(_pack(points, 3), spacing, sigma, level))
    except ValueError as error:
        # The stable-ABI kernel and the portable implementation share these
        # diagnostics. Never retry an invalid coordinate or an invalid grid.
        if str(error).startswith((
            "Envelope exceeds the sampling budget.", "Envelope grid is too large.",
            "Envelope has too many crossings.", "Envelope is too detailed.",
        )):
            raise EnvelopeBudgetError(str(error)) from error
        raise


def contour_map(grid, level, origin, space, order, stride):
    """Preserve storage-axis order and the physical transform of the sampled grid."""
    if _native:
        import numpy as np

        # Keep native-endian float32 MRC memory maps in place. Preserve full
        # precision for wider integer and float formats. MRC readers can retain
        # explicit endian markers even after conversion. Normalize the buffer
        # format with a view only after ascontiguousarray has converted the data.
        dtype = "=f4" if np.can_cast(grid.dtype, "=f4", casting="safe") else "=f8"
        return _surface(_native.volume(
            np.ascontiguousarray(grid, dtype=dtype).view(dtype), grid.shape, level,
            tuple(origin), tuple(space), tuple(order), stride,
        ))
    inside = grid >= level
    mask = inside[:-1, :-1, :-1].copy()
    mask.fill(False)
    for z, y, x in reference.CELL_CORNERS[1:]:
        mask |= (
            inside[z:z + mask.shape[0], y:y + mask.shape[1], x:x + mask.shape[2]]
            != inside[:-1, :-1, :-1]
        )
    if int(mask.sum()) > 1_000_000:
        raise ValueError("The contour exceeds the mesh budget. Increase data.stride or change the isovalue.")
    return reference.contour_cells(grid, zip(*mask.nonzero()), level, origin, space, order, stride)
